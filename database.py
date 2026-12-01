from __future__ import annotations

import os
from contextlib import contextmanager
from typing import Iterator

import pandas as pd
import psycopg2
from psycopg2 import sql
from psycopg2.extras import execute_values


TABLE_NAME = "retail_sales_orders"
STATE_TABLE_NAME = "retail_sales_app_state"


def get_database_config() -> dict[str, str | int]:
    return {
        "host": os.getenv("PGHOST", "localhost"),
        "port": int(os.getenv("PGPORT", "5432")),
        "database": os.getenv("PGDATABASE", "sales"),
        "user": os.getenv("PGUSER", "postgres"),
        "password": os.getenv("PGPASSWORD", ""),
    }


@contextmanager
def connection(config: dict[str, str | int]) -> Iterator[psycopg2.extensions.connection]:
    conn = psycopg2.connect(**config, connect_timeout=5)
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def initialize_database(config: dict[str, str | int]) -> None:
    """Create the configured database if absent, then ensure the orders table exists."""
    try:
        psycopg2.connect(**config, connect_timeout=5).close()
    except psycopg2.OperationalError as error:
        if error.pgcode != "3D000":
            raise
        admin_config = {**config, "database": "postgres"}
        admin = psycopg2.connect(**admin_config, connect_timeout=5)
        try:
            admin.autocommit = True
            with admin.cursor() as cursor:
                cursor.execute(
                    "SELECT 1 FROM pg_database WHERE datname = %s",
                    (config["database"],),
                )
                if cursor.fetchone() is None:
                    cursor.execute(
                        sql.SQL("CREATE DATABASE {}").format(
                            sql.Identifier(str(config["database"]))
                        )
                    )
        finally:
            admin.close()

    with connection(config) as conn:
        with conn.cursor() as cursor:
            cursor.execute(
                sql.SQL(
                    """
                    CREATE TABLE IF NOT EXISTS {} (
                        order_id TEXT PRIMARY KEY,
                        order_date DATE NOT NULL,
                        product_name TEXT NOT NULL,
                        category TEXT NOT NULL,
                        subcategory TEXT NOT NULL,
                        sales_channel TEXT NOT NULL,
                        city TEXT NOT NULL,
                        quantity NUMERIC NOT NULL CHECK (quantity > 0),
                        unit_price_inr NUMERIC NOT NULL CHECK (unit_price_inr >= 0),
                        discount_rate NUMERIC NOT NULL CHECK (discount_rate BETWEEN 0 AND 1),
                        gross_revenue NUMERIC NOT NULL,
                        discount_amount NUMERIC NOT NULL,
                        net_revenue NUMERIC NOT NULL,
                        payment_mode TEXT NOT NULL,
                        source_file TEXT NOT NULL,
                        loaded_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
                    )
                    """
                ).format(sql.Identifier(TABLE_NAME))
            )
            cursor.execute(
                sql.SQL("CREATE INDEX IF NOT EXISTS {} ON {} (order_date)").format(
                    sql.Identifier("idx_retail_sales_orders_date"),
                    sql.Identifier(TABLE_NAME),
                )
            )
            cursor.execute(
                sql.SQL("CREATE INDEX IF NOT EXISTS {} ON {} (category)").format(
                    sql.Identifier("idx_retail_sales_orders_category"),
                    sql.Identifier(TABLE_NAME),
                )
            )
            cursor.execute(
                sql.SQL(
                    """
                    CREATE TABLE IF NOT EXISTS {} (
                        state_id SMALLINT PRIMARY KEY CHECK (state_id = 1),
                        sample_data_disabled BOOLEAN NOT NULL DEFAULT FALSE
                    )
                    """
                ).format(sql.Identifier(STATE_TABLE_NAME))
            )
            cursor.execute(
                sql.SQL(
                    "INSERT INTO {} (state_id) VALUES (1) ON CONFLICT (state_id) DO NOTHING"
                ).format(sql.Identifier(STATE_TABLE_NAME))
            )


def insert_sales(config: dict[str, str | int], sales: pd.DataFrame) -> int:
    if sales.empty:
        return 0
    values = list(sales.itertuples(index=False, name=None))
    insert_query = sql.SQL(
        """
        INSERT INTO {} (
            order_id, order_date, product_name, category, subcategory,
            sales_channel, city, quantity, unit_price_inr, discount_rate,
            gross_revenue, discount_amount, net_revenue, payment_mode, source_file
        ) VALUES %s
        ON CONFLICT (order_id) DO NOTHING
        """
    ).format(sql.Identifier(TABLE_NAME))
    with connection(config) as conn:
        with conn.cursor() as cursor:
            execute_values(cursor, insert_query.as_string(conn), values)
            return cursor.rowcount


def count_sales(config: dict[str, str | int]) -> int:
    with connection(config) as conn:
        with conn.cursor() as cursor:
            cursor.execute(
                sql.SQL("SELECT COUNT(*) FROM {}").format(sql.Identifier(TABLE_NAME))
            )
            return int(cursor.fetchone()[0])


def clear_sales(config: dict[str, str | int]) -> int:
    """Delete all sales and prevent the sample dataset from being loaded again."""
    with connection(config) as conn:
        with conn.cursor() as cursor:
            cursor.execute(sql.SQL("DELETE FROM {}").format(sql.Identifier(TABLE_NAME)))
            deleted = cursor.rowcount
            cursor.execute(
                sql.SQL(
                    "UPDATE {} SET sample_data_disabled = TRUE WHERE state_id = 1"
                ).format(
                    sql.Identifier(STATE_TABLE_NAME)
                )
            )
            return deleted


def sample_data_is_disabled(config: dict[str, str | int]) -> bool:
    with connection(config) as conn:
        with conn.cursor() as cursor:
            cursor.execute(
                sql.SQL(
                    "SELECT sample_data_disabled FROM {} WHERE state_id = 1"
                ).format(sql.Identifier(STATE_TABLE_NAME))
            )
            result = cursor.fetchone()
            if result is None:
                raise RuntimeError("Sales database state has not been initialized.")
            return bool(result[0])
