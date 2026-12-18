"""Replenishment calculations in integer units and paise."""
from dataclasses import dataclass
from inventory_tools.metrics import stock_status

MAX_QUANTITY = 100_000_000


@dataclass(frozen=True)
class Replenishment:
    on_hand: int
    incoming: int
    minimum: int
    target: int
    pack: int
    cost: int
    suggested: int
    cost_total: int
    projected: int
    reason: str


def plan(stock, incoming, minimum, target, pack, cost):
    values = (stock, incoming, minimum, target, pack, cost)
    if any(type(value) is not int or value < 0 for value in values):
        raise ValueError("Planning inputs must be nonnegative integers")
    if pack < 1 or target < minimum:
        raise ValueError("Invalid pack size or target")
    position = stock_status(stock, minimum, target, incoming)["position"]
    if stock > minimum:
        quantity, reason = 0, "Healthy"
    elif position >= target:
        quantity, reason = 0, "Covered"
    else:
        gap = target - position
        quantity = ((gap + pack - 1) // pack) * pack
        reason = "Critical" if stock == 0 else "Low stock"
    if quantity > MAX_QUANTITY:
        raise ValueError("Recommended purchase exceeds quantity limit")
    return Replenishment(stock, incoming, minimum, target, pack, cost,
                         quantity, quantity * cost, position + quantity, reason)


def allocate_budget(items, budget, pack=1):
    """Allocate complete packs in shortage order, without overspending."""
    if type(budget) is not int or budget < 0:
        raise ValueError("Budget must be nonnegative")
    if type(pack) is not int or pack <= 0:
        raise ValueError("Pack must be positive")
    items = sorted(items, key=lambda p: (p["stock"], p["sku"], p["id"]))
    remaining = budget
    result = []
    for product in items:
        rec = plan(product["stock"], product["incoming"], product["minimum"],
                   product["target"], pack, product["cost"])
        quantity = 0
        if product["supplier_id"] and rec.suggested:
            if rec.cost == 0:
                quantity = rec.suggested
            else:
                quantity = min(rec.suggested // pack, remaining // (pack * rec.cost)) * pack
        spend = quantity * rec.cost
        remaining -= spend
        result.append(dict(product, suggested=rec.suggested, allocated=quantity,
                           spend=spend, remaining_gap=max(0, rec.target-rec.on_hand-rec.incoming-quantity),
                           reason=rec.reason))
    return result, remaining


def create_budget_orders(connection, products, budget, pack=1):
    """Caller owns the write transaction; products must be read within it."""
    items, remaining = allocate_budget(products, budget, pack)
    created = []
    for item in items:
        quantity = item["allocated"]
        if not quantity:
            continue
        cursor = connection.execute(
            "INSERT INTO orders(product_id,supplier_id,quantity,cost) VALUES(?,?,?,?)",
            (item["id"], item["supplier_id"], quantity, item["cost"]),
        )
        created.append(cursor.lastrowid)
    return created, remaining
