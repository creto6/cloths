import json
import re


def normalize_demand_velocity(value):
    if not value:
        return 0.0
    match = re.search(r"([\d\.]+)\s*units\s*/\s*week", value.lower())
    if match:
        return float(match.group(1))
    match = re.search(r"([\d\.]+)\s*units\s*/\s*day", value.lower())
    if match:
        return float(match.group(1)) * 7
    match = re.search(r"([\d\.]+)", value)
    if match:
        return float(match.group(1))
    return 0.0


def build_ranked_output(products, top_n=10):
    ranked = sorted(
        products,
        key=lambda item: (
            normalize_demand_velocity(item.get("demand_velocity")),
            item.get("units_sold") or 0,
        ),
        reverse=True,
    )
    return ranked[:top_n]


def format_json(products):
    output = []
    for item in products:
        output.append(
            {
                "product": item.get("product_name"),
                "source": item.get("source"),
                "category": item.get("category"),
                "units_sold": item.get("units_sold"),
                "avg_price": f"₹{int(item.get('avg_price'))}" if item.get("avg_price") is not None else None,
                "sellers": item.get("sellers"),
                "demand_velocity": item.get("demand_velocity"),
                "image_url": item.get("image_url"),
            }
        )
    return json.dumps(output, indent=2, ensure_ascii=False)


def format_table(products):
    rows = []
    head = [
        "Rank",
        "Product",
        "Source",
        "Category",
        "Units Sold",
        "Avg Price",
        "Sellers",
        "Demand Velocity",
    ]
    rows.append(head)
    for idx, item in enumerate(products, start=1):
        rows.append(
            [
                idx,
                item.get("product_name"),
                item.get("source"),
                item.get("category"),
                item.get("units_sold"),
                f"₹{int(item.get('avg_price'))}" if item.get("avg_price") is not None else "N/A",
                item.get("sellers"),
                item.get("demand_velocity"),
            ]
        )
    width = [max(len(str(cell)) for cell in column) for column in zip(*rows)]
    lines = []
    for row in rows:
        line = " | ".join(str(cell).ljust(width[idx]) for idx, cell in enumerate(row))
        lines.append(line)
        if row == head:
            lines.append("-+-".join("-" * width[idx] for idx in range(len(width))))
    return "\n".join(lines)
