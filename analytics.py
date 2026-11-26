from datetime import date
from typing import Any

import pandas as pd
import psycopg2
from psycopg2 import sql

import database


FILTER_COLUMNS = {
    "categories": "category",
    "cities": "city",
    "payment_modes": "payment_mode",
    "sales_channels": "sales_channel",
}


def _where_clause(filters: dict[str, Any]) -> tuple[sql.SQL, list[Any]]:
    conditions = []
    params: list[Any] = []
    if filters.get("start_date") is not None:
        conditions.append(sql.SQL("order_date >= %s"))
        params.append(filters["start_date"])
    if filters.get("end_date") is not None:
        conditions.append(sql.SQL("order_date <= %s"))
        params.append(filters["end_date"])
    for filter_name, column_name in FILTER_COLUMNS.items():
        values = filters.get(filter_name) or []
        if values:
            conditions.append(
                sql.SQL("{} = ANY(%s)").format(sql.Identifier(column_name))
            )
            params.append(values)
    if not conditions:
        return sql.SQL("TRUE"), params
    return sql.SQL(" AND ").join(conditions), params


def _query(
    config: dict[str, str | int],
    query: sql.Composable,
    params: list[Any] | None = None,
) -> pd.DataFrame:
    with database.connection(config) as conn:
        with conn.cursor() as cursor:
            cursor.execute(query, params or [])
            rows = cursor.fetchall()
            columns = [column.name for column in cursor.description]
    return pd.DataFrame(rows, columns=columns)


def get_filter_options(config: dict[str, str | int]) -> dict[str, Any]:
    table = sql.Identifier(database.TABLE_NAME)
    query = sql.SQL(
        """
        SELECT MIN(order_date) AS min_date, MAX(order_date) AS max_date,
               ARRAY(SELECT DISTINCT category FROM {table} ORDER BY category) AS categories,
               ARRAY(SELECT DISTINCT city FROM {table} ORDER BY city) AS cities,
               ARRAY(SELECT DISTINCT payment_mode FROM {table} ORDER BY payment_mode) AS payment_modes,
               ARRAY(SELECT DISTINCT sales_channel FROM {table} ORDER BY sales_channel) AS sales_channels
        FROM {table}
        """
    ).format(table=table)
    result = _query(config, query).iloc[0].to_dict()
    min_date = result["min_date"]
    max_date = result["max_date"]
    return {
        "dates": (min_date, max_date) if min_date and max_date else (),
        "categories": result["categories"] or [],
        "cities": result["cities"] or [],
        "payment_modes": result["payment_modes"] or [],
        "sales_channels": result["sales_channels"] or [],
    }


def get_summary(
    config: dict[str, str | int], filters: dict[str, Any]
) -> dict[str, float | int]:
    where, params = _where_clause(filters)
    query = sql.SQL(
        """
        SELECT COALESCE(SUM(net_revenue), 0) AS total_revenue,
               COUNT(DISTINCT order_id) AS total_orders,
               COALESCE(SUM(quantity), 0) AS total_units,
               COALESCE(SUM(net_revenue) / NULLIF(COUNT(DISTINCT order_id), 0), 0)
                   AS average_order_value
        FROM {} WHERE {}
        """
    ).format(sql.Identifier(database.TABLE_NAME), where)
    result = _query(config, query, params).iloc[0].to_dict()
    return {
        "total_revenue": float(result["total_revenue"]),
        "total_orders": int(result["total_orders"]),
        "total_units": float(result["total_units"]),
        "average_order_value": float(result["average_order_value"]),
    }


def _aggregate(
    config: dict[str, str | int],
    filters: dict[str, Any],
    select: sql.SQL,
    group_by: sql.SQL,
    order_by: sql.SQL,
    limit: int | None = None,
) -> pd.DataFrame:
    where, params = _where_clause(filters)
    limit_clause = sql.SQL(" LIMIT %s") if limit is not None else sql.SQL("")
    if limit is not None:
        params.append(limit)
    query = sql.SQL("SELECT {} FROM {} WHERE {} GROUP BY {} ORDER BY {}{}").format(
        select,
        sql.Identifier(database.TABLE_NAME),
        where,
        group_by,
        order_by,
        limit_clause,
    )
    return _query(config, query, params)


def get_monthly_revenue(config: dict[str, str | int], filters: dict[str, Any]) -> pd.DataFrame:
    month = sql.SQL("DATE_TRUNC('month', order_date)")
    return _aggregate(
        config,
        filters,
        sql.SQL("{} AS month, SUM(net_revenue) AS revenue").format(month),
        month,
        month,
    )


def get_revenue_by_category(
    config: dict[str, str | int], filters: dict[str, Any]
) -> pd.DataFrame:
    category = sql.Identifier("category")
    return _aggregate(
        config,
        filters,
        sql.SQL("{}, SUM(net_revenue) AS revenue").format(category),
        category,
        sql.SQL("revenue DESC"),
    )


def get_top_products(config: dict[str, str | int], filters: dict[str, Any]) -> pd.DataFrame:
    product = sql.Identifier("product_name")
    return _aggregate(
        config,
        filters,
        sql.SQL("{}, SUM(quantity) AS units, SUM(net_revenue) AS revenue").format(product),
        product,
        sql.SQL("units DESC, revenue DESC"),
        limit=10,
    )


def get_sales_by_payment_mode(
    config: dict[str, str | int], filters: dict[str, Any]
) -> pd.DataFrame:
    payment = sql.Identifier("payment_mode")
    return _aggregate(
        config,
        filters,
        sql.SQL("{}, SUM(net_revenue) AS revenue").format(payment),
        payment,
        sql.SQL("revenue DESC"),
    )


def get_revenue_by_city(config: dict[str, str | int], filters: dict[str, Any]) -> pd.DataFrame:
    city = sql.Identifier("city")
    return _aggregate(
        config,
        filters,
        sql.SQL("{}, SUM(net_revenue) AS revenue").format(city),
        city,
        sql.SQL("revenue DESC"),
    )


def get_revenue_by_channel(
    config: dict[str, str | int], filters: dict[str, Any]
) -> pd.DataFrame:
    channel = sql.Identifier("sales_channel")
    return _aggregate(
        config,
        filters,
        sql.SQL("{}, SUM(net_revenue) AS revenue").format(channel),
        channel,
        sql.SQL("revenue DESC"),
    )


def get_sales_records(
    config: dict[str, str | int], filters: dict[str, Any]
) -> pd.DataFrame:
    where, params = _where_clause(filters)
    query = sql.SQL(
        """
        SELECT order_id, order_date, product_name, category, subcategory,
               sales_channel, city, quantity, unit_price_inr, discount_rate,
               gross_revenue, discount_amount, net_revenue, payment_mode,
               source_file
        FROM {} WHERE {} ORDER BY order_date DESC, order_id
        """
    ).format(sql.Identifier(database.TABLE_NAME), where)
    return _query(config, query, params)
