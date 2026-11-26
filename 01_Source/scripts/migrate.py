from hashlib import sha256

import psycopg

from app.config import ROOT, Settings
from app.db import connection_options


def migrate(settings, schema="public"):
    with psycopg.connect(**settings.connection_kwargs(), options=connection_options(schema)) as conn:
        # Serialize installers on this database. All pending files share an atomic transaction.
        conn.execute("SELECT pg_advisory_xact_lock(711280461)")
        conn.execute("""CREATE TABLE IF NOT EXISTS schema_migrations (
            name text PRIMARY KEY, checksum text NOT NULL, applied_at timestamptz NOT NULL DEFAULT now()
        )""")
        applied = dict(conn.execute("SELECT name, checksum FROM schema_migrations").fetchall())
        files = sorted((ROOT / "migrations").glob("*.sql"))
        paths = {path.name for path in files}
        if not files or set(applied) - paths:
            raise RuntimeError("설치 SQL 파일이 누락되었습니다.")
        for path in files:
            # Stable across Git's LF/CRLF checkouts.
            sql_text = path.read_text(encoding="utf-8")
            checksum = sha256(sql_text.encode("utf-8")).hexdigest()
            if path.name in applied:
                if applied[path.name] != checksum:
                    raise RuntimeError(f"이미 적용된 SQL이 바뀌었습니다: {path.name}")
                continue
            conn.execute(sql_text)
            conn.execute(
                "INSERT INTO schema_migrations (name, checksum) VALUES (%s, %s)", (path.name, checksum)
            )


if __name__ == "__main__":
    migrate(Settings.load())
    print("마이그레이션 완료")
