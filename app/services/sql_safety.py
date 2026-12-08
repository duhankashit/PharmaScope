import sqlglot
from sqlglot import exp
from sqlglot.errors import ParseError, TokenError

ALLOWED_TABLES = {
    "patients",
    "physicians",
    "drugs",
    "prescriptions",
    "prescription_items",
}
ALLOWED_ANONYMOUS_FUNCTIONS = {
    "abs",
    "coalesce",
    "concat",
    "date_part",
    "date_trunc",
    "greatest",
    "least",
    "length",
    "lower",
    "nullif",
    "round",
    "trim",
    "upper",
}
FORBIDDEN_EXPRESSIONS = {
    "Command",
    "Copy",
    "Create",
    "Delete",
    "Drop",
    "Insert",
    "Into",
    "Lock",
    "Merge",
    "Update",
}


class UnsafeQueryError(ValueError):
    pass


def validate_and_limit_query(sql: str, max_rows: int) -> str:
    try:
        statements = sqlglot.parse(sql, read="postgres")
    except (ParseError, TokenError) as exc:
        raise UnsafeQueryError(
            "The generated SQL is invalid. Please try rephrasing your question."
        ) from exc

    if len(statements) != 1 or not isinstance(statements[0], exp.Select):
        raise UnsafeQueryError("Only one read-only SELECT query is allowed")

    query = statements[0]
    if any(type(node).__name__ in FORBIDDEN_EXPRESSIONS for node in query.walk()):
        raise UnsafeQueryError("The query contains a disallowed SQL operation")

    cte_names = {
        cte.alias_or_name.lower()
        for cte in query.find_all(exp.CTE)
    }
    found_allowed_table = False
    for table in query.find_all(exp.Table):
        table_name = table.name.lower()
        schema_name = table.db.lower()
        if table.catalog or schema_name not in {"", "pharma"}:
            raise UnsafeQueryError("Queries may only read from the pharma schema")
        if table_name in ALLOWED_TABLES:
            found_allowed_table = True
        elif table_name not in cte_names:
            raise UnsafeQueryError(f"Table '{table.name}' is not allowed")

    if not found_allowed_table:
        raise UnsafeQueryError("Queries must read from an allowed pharma table")

    for function in query.find_all(exp.Anonymous):
        if function.name.lower() not in ALLOWED_ANONYMOUS_FUNCTIONS:
            raise UnsafeQueryError(f"Function '{function.name}' is not allowed")

    limit = query.args.get("limit")
    if limit is None:
        query.set("limit", exp.Limit(expression=exp.Literal.number(max_rows)))
    else:
        limit_value = limit.expression
        if (
            not isinstance(limit_value, exp.Literal)
            or not limit_value.is_number
            or not limit_value.this.isdigit()
        ):
            raise UnsafeQueryError("The query LIMIT must be a positive integer")
        if int(limit_value.this) < 1:
            raise UnsafeQueryError("The query LIMIT must be a positive integer")
        if int(limit_value.this) > max_rows:
            limit.set("expression", exp.Literal.number(max_rows))

    return query.sql(dialect="postgres")
