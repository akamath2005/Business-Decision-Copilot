"""CSV validation and business decision calculations."""

import csv
from collections import defaultdict
from datetime import date
from decimal import Decimal, InvalidOperation
from io import StringIO

FIELDS = {"date", "product", "region", "units", "revenue", "cost"}
CENT = Decimal("0.01")


def parse_sales(source):
    reader = csv.DictReader(StringIO(source.lstrip("\ufeff")), strict=True)
    headers = reader.fieldnames or []
    if not FIELDS.issubset(headers) or len(headers) != len(set(headers)):
        raise ValueError("CSV needs unique headers and these columns: date, product, region, units, revenue, cost.")
    rows = []
    for row in reader:
        line = reader.line_num
        if len(rows) >= 20_000:
            raise ValueError("Use a CSV with at most 20,000 data rows.")
        if None in row or any(row[field] is None for field in FIELDS):
            raise ValueError(f"Line {line}: wrong number of columns.")
        try:
            day = date.fromisoformat(row["date"].strip())
            product, region = (row[field].strip() for field in ("product", "region"))
            units = int(row["units"])
            revenue, cost = (Decimal(row[field]) for field in ("revenue", "cost"))
            if not product or not region or max(len(product), len(region)) > 100:
                raise ValueError
            if not 0 <= units <= 1_000_000_000:
                raise ValueError
            if any(not x.is_finite() or not 0 <= x <= 1_000_000_000 or x != x.quantize(CENT) for x in (revenue, cost)):
                raise ValueError
        except (ValueError, InvalidOperation):
            raise ValueError(f"Line {line}: use a valid date, product, region, non-negative whole units and non-negative amounts with up to two decimal places.") from None
        rows.append((day, product, region, units, revenue, cost))
    if not rows:
        raise ValueError("The CSV has no sales rows.")
    return rows


def metrics(revenue, cost, units=None):
    profit = revenue - cost
    result = {
        "revenue": float(revenue.quantize(CENT)),
        "cost": float(cost.quantize(CENT)),
        "profit": float(profit.quantize(CENT)),
        "margin": float((profit / revenue * 100).quantize(CENT)) if revenue else None,
    }
    if units is not None:
        result["units"] = units
    return result


def analyze(rows, filters, scenarios):
    if not isinstance(filters, dict) or not isinstance(scenarios, list) or len(scenarios) != 2:
        raise ValueError("Supply filters and two scenarios.")
    selections = {}
    for index, field in enumerate(("product", "region"), 1):
        selections[field] = sorted({row[index] for row in rows}, key=str.casefold)
        if filters.get(field) not in (*selections[field], None):
            raise ValueError(f"Unknown {field} filter.")
    included = [
        row for row in rows
        if all(filters.get(field) in (None, row[index]) for index, field in enumerate(selections, 1))
    ]
    if not included:
        return {"options": selections, "baseline": None, "rowCount": 0}
    total_revenue = sum(row[4] for row in included)
    total_cost = sum(row[5] for row in included)
    baseline = metrics(total_revenue, total_cost, sum(row[3] for row in included))
    monthly = defaultdict(lambda: [Decimal(0), Decimal(0), 0])
    products = defaultdict(lambda: [Decimal(0), Decimal(0), 0])
    for day, product, _, units, revenue, cost in included:
        for group in (monthly[day.strftime("%Y-%m")], products[product]):
            group[0] += revenue
            group[1] += cost
            group[2] += units

    projections = []
    for scenario in scenarios:
        if not isinstance(scenario, dict):
            raise ValueError("Each scenario needs price, volume and unit cost changes.")
        try:
            changes = [Decimal(str(scenario[field])) for field in ("price", "volume", "cost")]
            if any(not x.is_finite() or not -100 <= x <= 500 for x in changes):
                raise ValueError
        except (KeyError, ValueError, InvalidOperation):
            raise ValueError("Scenario changes must be numbers from −100% to +500%.") from None
        price, volume, cost = (1 + x / 100 for x in changes)
        projection = metrics(total_revenue * price * volume, total_cost * cost * volume)
        projection["profitDelta"] = float(
            Decimal(str(projection["profit"])) - Decimal(str(baseline["profit"]))
        )
        projections.append(projection)

    return {
        "options": selections, "rowCount": len(included), "baseline": baseline,
        "period": [min(row[0] for row in included).isoformat(), max(row[0] for row in included).isoformat()],
        "months": [{"label": label, **metrics(*group)} for label, group in sorted(monthly.items())],
        "products": sorted(
            [{"label": label, **metrics(*group)} for label, group in products.items()],
            key=lambda item: (-item["profit"], item["label"].casefold()),
        ),
        "scenarios": projections,
    }
