import math
from typing import Any


MAX_CHART_CATEGORIES = 12
METRIC_NAME_HINTS = (
    "count",
    "total",
    "sum",
    "average",
    "avg",
    "quantity",
    "price",
    "amount",
    "revenue",
)


def build_chart_data(result: dict[str, Any]) -> dict[str, Any] | None:
    columns = result.get("columns")
    rows = result.get("rows")
    if not isinstance(columns, list) or not isinstance(rows, list) or len(rows) < 2:
        return None

    category_column = next(
        (
            column
            for column in columns
            if isinstance(column, str)
            and _has_distinct_string_values(column, rows)
        ),
        None,
    )
    if category_column is None:
        return None

    numeric_columns = [
        column
        for column in columns
        if isinstance(column, str) and _has_nonnegative_numeric_values(column, rows)
    ]
    if not numeric_columns:
        return None

    value_column = max(
        numeric_columns,
        key=lambda column: sum(
            hint in column.lower() for hint in METRIC_NAME_HINTS
        ),
    )
    points = [
        (row[category_column], row[value_column])
        for row in rows
    ]
    if not any(value > 0 for _, value in points):
        return None

    points.sort(key=lambda point: point[1], reverse=True)
    total_categories = len(points)
    points = points[:MAX_CHART_CATEGORIES]

    return {
        "category_column": category_column,
        "value_column": value_column,
        "labels": [label for label, _ in points],
        "values": [value for _, value in points],
        "total_categories": total_categories,
        "truncated": total_categories > MAX_CHART_CATEGORIES,
    }


def _has_distinct_string_values(
    column: str,
    rows: list[dict[str, Any]],
) -> bool:
    values = [row.get(column) for row in rows]
    return (
        all(isinstance(value, str) and value for value in values)
        and len(set(values)) == len(values)
    )


def _has_nonnegative_numeric_values(
    column: str,
    rows: list[dict[str, Any]],
) -> bool:
    values = [row.get(column) for row in rows]
    return all(
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(value)
        and value >= 0
        for value in values
    )
