"""Read-only reports using existing product and movement tables."""


def ledger(connection):
    rows = connection.execute("""
        SELECT p.id,p.sku,p.name,p.stock,COALESCE(SUM(m.quantity),0) ledger,
               COUNT(m.id) transactions
        FROM products p LEFT JOIN movements m ON m.product_id=p.id
        GROUP BY p.id ORDER BY p.sku
    """)
    return sorted((dict(row, difference=row["stock"] - row["ledger"]) for row in rows),
                  key=lambda row: (-abs(row["difference"]), row["sku"]))


def demand(connection, days):
    if days not in (7, 30, 90):
        raise ValueError("Unsupported window")
    rows = connection.execute("""
        SELECT p.id,p.sku,p.name,p.stock,
               COALESCE(SUM(CASE WHEN m.quantity<0
                 AND m.reason NOT LIKE 'Physical count:%' THEN -m.quantity ELSE 0 END),0) used
        FROM products p LEFT JOIN movements m ON m.product_id=p.id
             AND m.created>=datetime('now',?) AND m.created<=datetime('now')
        GROUP BY p.id ORDER BY used DESC,p.sku
    """, (f"-{days} days",))
    return [dict(row, daily=row["used"]/days,
                 coverage=row["stock"]*days/row["used"] if row["used"] else None) for row in rows]


def procurement(connection):
    return connection.execute("""
        SELECT s.name, COUNT(o.id) orders,
            COALESCE(SUM(CASE WHEN o.status='Pending' THEN o.quantity ELSE 0 END),0) incoming,
            COALESCE(SUM(CASE WHEN o.status='Received' THEN o.quantity*o.cost ELSE 0 END),0) spend,
            COALESCE(SUM(CASE WHEN o.status='Cancelled' THEN 1 ELSE 0 END),0) cancelled
        FROM suppliers s LEFT JOIN orders o ON o.supplier_id=s.id
        GROUP BY s.id ORDER BY s.name
    """).fetchall()
