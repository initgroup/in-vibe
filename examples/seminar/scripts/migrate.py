"""Apply pending, numbered PostgreSQL migrations in one transaction."""

import re
from hashlib import sha256

import psycopg

from src.config import ROOT, Settings
from src.db import connection_options


def migration_files():
    files = list((ROOT / "migrations").glob("*.sql"))
    numbered = {}
    for path in files:
        match = re.fullmatch(r"(\d{3,})_[a-z][a-z0-9_]*\.sql", path.name)
        if not match:
            raise RuntimeError(f"마이그레이션 파일 이름을 확인하세요: {path.name}")
        version = int(match[1])
        if version in numbered:
            raise RuntimeError(f"마이그레이션 번호가 겹칩니다: {numbered[version].name}, {path.name}")
        numbered[version] = path
    if not numbered:
        raise RuntimeError("설치 SQL 파일을 찾지 못했습니다.")
    return [numbered[version] for version in sorted(numbered)]


def migrate(settings, schema="public"):
    files = migration_files()
    installed = []
    with psycopg.connect(**settings.connection_kwargs(), options=connection_options(schema)) as conn:
        # Keep the same lock as earlier starter releases, including during upgrade.
        conn.execute("SELECT pg_advisory_xact_lock(711280461)")
        if conn.execute("SELECT current_schema()").fetchone()[0] != schema:
            raise RuntimeError(f"대상 스키마가 없거나 접근할 수 없습니다: {schema}")
        conn.execute("""CREATE TABLE IF NOT EXISTS schema_migrations (
            name text PRIMARY KEY, checksum text NOT NULL, applied_at timestamptz NOT NULL DEFAULT now()
        )""")
        applied = dict(conn.execute("SELECT name, checksum FROM schema_migrations").fetchall())
        if set(applied) != {path.name for path in files[:len(applied)]}:
            raise RuntimeError("DB의 적용 이력과 SQL 파일의 순서가 다릅니다. 기존 마이그레이션을 복원하세요.")
        if not applied:
            existing = conn.execute("SELECT to_regclass('seminars'), to_regclass('bookings')").fetchone()
            if any(existing):
                raise RuntimeError(
                    "기존 업무 테이블의 마이그레이션 이력이 없습니다. 대상 DB와 백업 이력을 확인하세요."
                )
        for path in files:
            # read_text normalizes LF/CRLF exactly as the existing 001 ledger did.
            sql_text = path.read_text(encoding="utf-8")
            checksum = sha256(sql_text.encode("utf-8")).hexdigest()
            if path.name in applied:
                if applied[path.name] != checksum:
                    raise RuntimeError(f"이미 적용된 SQL이 바뀌었습니다: {path.name}")
                continue
            conn.execute(sql_text)
            conn.execute("INSERT INTO schema_migrations (name, checksum) VALUES (%s, %s)",
                         (path.name, checksum))
            installed.append(path.name)
    return installed


if __name__ == "__main__":
    installed = migrate(Settings.load())
    print("적용 완료: " + ", ".join(installed) if installed else "이미 최신 스키마입니다.")
