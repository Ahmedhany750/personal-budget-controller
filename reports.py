"""Period boundaries, chart data, and a conservative cash estimate."""
from calendar import monthrange
from collections import defaultdict
from datetime import date, timedelta


def period_bounds(anchor, period):
    if period == "Day":
        return anchor, anchor
    if period == "Week":
        start = anchor - timedelta(days=anchor.weekday())
        return start, date.fromordinal(min(date.max.toordinal(), start.toordinal() + 6))
    if period == "Month":
        return anchor.replace(day=1), anchor.replace(day=monthrange(anchor.year, anchor.month)[1])
    if period == "Year":
        return date(anchor.year, 1, 1), date(anchor.year, 12, 31)
    raise ValueError("Unknown report period.")


def chart_buckets(rows, start, end, period):
    days = (end - start).days + 1
    if period == "Year":
        labels = [date(start.year, month, 1).strftime("%b") for month in range(1, 13)]
    elif period == "Month":
        labels = [f"{day}-{min(day + 6, days)}" for day in range(1, days + 1, 7)]
    elif period == "Week":
        labels = [(start + timedelta(days=index)).strftime("%a") for index in range(days)]
    else:
        labels = [start.strftime("%a")]
    totals = defaultdict(lambda: [0, 0])
    for row in rows:
        if row["held"] or ("needs_review" in row.keys() and row["needs_review"]):
            continue
        day = date.fromisoformat(row["date"])
        if not start <= day <= end:
            continue
        index = day.month - 1 if period == "Year" else (day - start).days
        if period == "Month":
            index //= 7
        amount = row["amount"]
        totals[index][amount < 0] += abs(amount)
    return [(label, *totals[i]) for i, label in enumerate(labels)]


def available_money(personal_balance, budget_remaining, outstanding_costs, emergency_gap):
    return max(0, personal_balance - budget_remaining - outstanding_costs - emergency_gap)
