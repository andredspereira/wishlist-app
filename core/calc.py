"""Savings and planning maths. Pure functions, unit-tested in tests/test_calc.py."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from core.models import ACTIVE_STATUSES, PRIORITIES, parse_date


def remaining(item: dict) -> float:
    return max(0.0, float(item.get("price") or 0) - float(item.get("saved_so_far") or 0))


def months_between(start: date, end: date) -> int:
    """Whole calendar months from start's month to end's month (Dec→Jan = 1)."""
    return (end.year - start.year) * 12 + (end.month - start.month)


@dataclass
class SavingsRow:
    remaining: float
    months_left: int | None     # None = no target date; 0 = due this month / overdue
    per_month: float | None     # None = no date
    overdue: bool
    progress: float             # 0..1


def savings_row(item: dict, today: date) -> SavingsRow:
    price = float(item.get("price") or 0)
    rem = remaining(item)
    progress = 1.0 if price <= 0 else min(1.0, (price - rem) / price)
    target = parse_date(item.get("target_date"))
    if target is None:
        return SavingsRow(rem, None, None, False, progress)
    overdue = target < today
    m = months_between(today, target)
    if overdue or m <= 0:
        # Due this month or already late: whole remainder is needed now.
        return SavingsRow(rem, 0, rem, overdue, progress)
    return SavingsRow(rem, m, rem / m, False, progress)


def active(items: list[dict]) -> list[dict]:
    return [i for i in items if i.get("status") in ACTIVE_STATUSES]


def required_monthly_total(items: list[dict], today: date) -> float:
    return sum((savings_row(i, today).per_month or 0.0) for i in active(items))


def priority_order(items: list[dict], categories_order: dict[str, int] | None = None) -> list[dict]:
    """Must-have first, then rank inside category, then category order."""
    co = categories_order or {}
    pr = {p: n for n, p in enumerate(PRIORITIES)}
    return sorted(items, key=lambda i: (pr.get(i.get("priority"), 9), i.get("rank", 999),
                                        co.get(i.get("category_id"), 999)))


def date_order(items: list[dict]) -> list[dict]:
    far = date(9999, 12, 31)
    return sorted(items, key=lambda i: (parse_date(i.get("target_date")) or far, i.get("rank", 999)))


def add_months(d: date, n: int) -> date:
    y, m = divmod(d.month - 1 + n, 12)
    return date(d.year + y, m + 1, 1)


def affordability_plan(ordered_items: list[dict], monthly_budget: float, today: date,
                       max_months: int = 240) -> list[dict]:
    """Fund items one after another with a fixed monthly budget.

    Money already saved on each item counts towards that item. Each month the budget
    is added to a pool; the next item in order is bought as soon as the pool covers
    what's still missing on it (several items can be bought in the same month).
    Returns [{item, month (date|None), month_index}]; month None = not reachable.
    """
    plan: list[dict] = []
    pool = 0.0
    month = 0
    queue = [i for i in ordered_items]
    if monthly_budget <= 0:
        # Only what's already fully saved can be bought.
        for it in queue:
            ok = remaining(it) <= 0
            plan.append({"item": it, "month": add_months(today, 0) if ok else None,
                         "month_index": 0 if ok else None})
        return plan
    while queue and month <= max_months:
        while queue and remaining(queue[0]) <= pool + 1e-9:
            it = queue.pop(0)
            pool -= remaining(it)
            plan.append({"item": it, "month": add_months(today, month), "month_index": month})
        if not queue:
            break
        month += 1
        pool += monthly_budget
    for it in queue:
        plan.append({"item": it, "month": None, "month_index": None})
    return plan
