import re

from app.config import Settings


def connection_options(schema="public"):
    # Test schemas are generated internally; never construct this from request parameters.
    if not re.fullmatch(r"[a-z][a-z0-9_]{0,62}", schema):
        raise ValueError("Invalid schema")
    return f"-c search_path={schema} -c statement_timeout=8000 -c lock_timeout=5000"


def make_pool(settings: Settings, schema="public"):
    from psycopg.rows import dict_row
    from psycopg_pool import ConnectionPool

    return ConnectionPool(
        conninfo="",
        kwargs={
            **settings.connection_kwargs(),
            "row_factory": dict_row,
            "options": connection_options(schema),
        },
        min_size=settings.pool_min,
        max_size=settings.pool_max,
        open=False,
        timeout=5,
        max_waiting=20,
        check=ConnectionPool.check_connection,
    )
