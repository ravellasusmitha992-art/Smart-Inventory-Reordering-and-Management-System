"""Validate CSV inputs before making atomic inventory changes."""
import csv
import io
from inventory_tools.metrics import count_difference

MAX_ROWS = 1000
MAX_VALUE = 100_000_000
CATALOG_FIELDS = ("sku", "name", "category", "supplier", "minimum", "target", "cost", "stock")
COUNT_FIELDS = ("sku", "counted", "reason")


def integer(text, name):
    if not isinstance(text, str) or not text.strip().isascii() or not text.strip().isdecimal():
        raise ValueError(f"{name} must be a whole nonnegative number")
    if len(text.strip()) > 9:
        raise ValueError(f"{name} exceeds the limit")
    result = int(text.strip())
    if result > MAX_VALUE:
        raise ValueError(f"{name} exceeds the limit")
    return result


def field(text, name, optional=False):
    value = (text or "").strip()
    if (not value and not optional) or len(value) > 200 or "\x00" in value:
        raise ValueError(f"Invalid {name}")
    return value


def parse_csv(content, columns):
    if len(content) > 250_000:
        raise ValueError("CSV exceeds 250,000 characters")
    reader = csv.DictReader(io.StringIO(content.lstrip("\ufeff"), newline=""), strict=True)
    try:
        if tuple(reader.fieldnames or []) != columns:
            raise ValueError("Expected CSV columns: " + ", ".join(columns))
        records = []
        seen = set()
        for row in reader:
            if len(records) >= MAX_ROWS:
                raise ValueError("Maximum 1000 rows per import")
            if None in row or any(value is None for value in row.values()):
                raise ValueError(f"Wrong column count on line {reader.line_num}")
            sku = field(row["sku"], "SKU")
            if sku in seen:
                raise ValueError(f"Duplicate SKU: {sku}")
            seen.add(sku)
            records.append(dict(row, sku=sku))
        if not records:
            raise ValueError("CSV contains no records")
        return records
    except csv.Error as exc:
        raise ValueError("Malformed CSV") from exc


def catalog_records(content):
    rows = parse_csv(content, CATALOG_FIELDS)
    for row in rows:
        for key in ("name", "category", "supplier"):
            row[key] = field(row[key], key, optional=key == "supplier")
        for key in ("minimum", "target", "cost", "stock"):
            row[key] = integer(row[key], key)
        if row["target"] < row["minimum"]:
            raise ValueError(f"Target below minimum for {row['sku']}")
    return rows


def count_records(content):
    rows = parse_csv(content, COUNT_FIELDS)
    for row in rows:
        row["counted"] = integer(row["counted"], "counted")
        row["reason"] = field(row["reason"], "reason")
    return rows


def import_catalog(connection, content):
    records = catalog_records(content)
    suppliers = dict(connection.execute("SELECT name,id FROM suppliers"))
    existing = set(row[0] for row in connection.execute("SELECT sku FROM products"))
    for row in records:
        if row["sku"] in existing:
            raise ValueError(f"SKU already exists: {row['sku']}")
        if row["supplier"] and row["supplier"] not in suppliers:
            raise ValueError(f"Unknown supplier: {row['supplier']}")
    for row in records:
        cursor = connection.execute(
            """INSERT INTO products(sku,name,category,supplier_id,stock,minimum,target,cost)
               VALUES(?,?,?,?,?,?,?,?)""",
            (row["sku"], row["name"], row["category"], suppliers.get(row["supplier"]),
             row["stock"], row["minimum"], row["target"], row["cost"]))
        if row["stock"]:
            connection.execute("INSERT INTO movements(product_id,quantity,reason) VALUES(?,?,?)",
                               (cursor.lastrowid, row["stock"], "Opening stock"))
    return len(records)


def apply_counts(connection, content):
    records = count_records(content)
    products = {row[0]: (row[1], row[2]) for row in connection.execute("SELECT sku,id,stock FROM products")}
    for row in records:
        if row["sku"] not in products:
            raise ValueError(f"Unknown SKU: {row['sku']}")
    changed = 0
    for row in records:
        pid, current = products[row["sku"]]
        delta = count_difference(current, row["counted"], 0)["delta"]
        if delta:
            connection.execute("UPDATE products SET stock=? WHERE id=?", (row["counted"], pid))
            connection.execute("INSERT INTO movements(product_id,quantity,reason) VALUES(?,?,?)",
                               (pid, delta, "Physical count: " + row["reason"]))
            changed += 1
    return changed
