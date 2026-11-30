"""PostgreSQL acceptance tests may only use the explicitly named local test target."""

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
KEYS = ("TEST_PGHOST", "TEST_PGPORT", "TEST_PGDATABASE", "TEST_PGUSER", "TEST_PGPASSWORD")
ROUTE_OVERRIDES = ("PGHOSTADDR", "PGOPTIONS", "PGSERVICE", "PGSERVICEFILE")


class TestDatabaseUnavailable(RuntimeError):
    """Messages are fixed strings suitable for public status reports."""


def require_test_database(env=None, env_path=None):
    env = os.environ if env is None else env
    if any(env.get(key) for key in ROUTE_OVERRIDES):
        raise TestDatabaseUnavailable("libpq_route_override")
    file_values = {}
    path = ROOT / ".env" if env_path is None else Path(env_path)
    if not all(key in env for key in KEYS) and path.is_file():
        try:
            from dotenv import dotenv_values
        except ImportError:
            raise TestDatabaseUnavailable("dotenv_dependency_missing") from None
        file_values = dotenv_values(path, interpolate=False)
    host, port, database, user, password = [env.get(k, file_values.get(k)) for k in KEYS]
    if not all((host, port, database, user, password)):
        raise TestDatabaseUnavailable("explicit_test_db_settings_required")
    if host not in {"127.0.0.1", "::1"} or database != "seminar_test" or user != "seminar_test":
        raise TestDatabaseUnavailable("dedicated_loopback_test_target_required")
    if len(port) > 5 or not port.isascii() or not port.isdecimal() or not 1 <= int(port) <= 65535:
        raise TestDatabaseUnavailable("invalid_test_port")
    return dict(host=host, port=int(port), database=database, user=user, password=password)


def database_ready(target):
    import psycopg

    try:
        with psycopg.connect(
            host=target["host"],
            port=target["port"],
            dbname=target["database"],
            user=target["user"],
            password=target["password"],
            connect_timeout=3,
            options="-c statement_timeout=3000",
        ) as conn:
            identity = conn.execute("SELECT current_database(), current_user").fetchone()
    except psycopg.Error:
        raise TestDatabaseUnavailable("test_db_connection_unavailable") from None
    if identity != ("seminar_test", "seminar_test"):
        raise TestDatabaseUnavailable("unexpected_test_db_identity")
