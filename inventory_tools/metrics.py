"""Inventory risk indicators with explicit integer arithmetic."""


def stock_status(stock, minimum, target, incoming):
    if any(type(n) is not int or n < 0 for n in (stock, minimum, target, incoming)):
        raise ValueError("Stock inputs must be nonnegative integers")
    if minimum > target:
        raise ValueError("Minimum exceeds target")
    position = stock + incoming
    return {
        "status": "Empty" if not stock else "Low" if stock <= minimum else "Healthy",
        "position": position,
        "shortfall": max(0, target-position),
        "excess": max(0, position-target),
        "covered": position >= target,
    }


def count_difference(recorded, counted, cost):
    if any(type(n) is not int or n < 0 for n in (recorded, counted, cost)):
        raise ValueError("Invalid stock count")
    delta = counted - recorded
    return {"delta": delta, "absolute": abs(delta), "value": delta*cost,
            "direction": "Gain" if delta > 0 else "Loss" if delta < 0 else "Match"}
