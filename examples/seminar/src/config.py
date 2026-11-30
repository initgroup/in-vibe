import os
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import urlsplit

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]


@dataclass(frozen=True)
class Settings:
    host: str
    port: int
    database: str
    user: str
    password: str = field(repr=False)
    pool_min: int
    pool_max: int
    origin: str
    staff_key: str = field(default="", repr=False)

    @classmethod
    def load(cls):
        load_dotenv(ROOT / ".env", override=False)
        cfg = cls(
            host=os.getenv("PGHOST", "127.0.0.1"),
            port=int(os.getenv("PGPORT", "5432")),
            database=os.getenv("PGDATABASE", "init_seminar"),
            user=os.getenv("PGUSER", "seminar"),
            password=os.getenv("PGPASSWORD", ""),
            pool_min=int(os.getenv("DB_POOL_MIN", "1")),
            pool_max=int(os.getenv("DB_POOL_MAX", "4")),
            origin=os.getenv("APP_ORIGIN", "http://127.0.0.1:8000").rstrip("/"),
            staff_key=os.getenv("SEMINAR_STAFF_KEY", ""),
        )
        if not cfg.password or not 1 <= cfg.pool_min <= cfg.pool_max:
            raise ValueError("PGPASSWORD와 1 ≤ DB_POOL_MIN ≤ DB_POOL_MAX 설정을 확인하세요.")
        if cfg.staff_key and (
            len(cfg.staff_key) < 32 or not cfg.staff_key.isascii() or not cfg.staff_key.isprintable()
            or any(char.isspace() for char in cfg.staff_key)
        ):
            raise ValueError("SEMINAR_STAFF_KEY에는 최소 32자의 임의 ASCII 문자열을 사용하세요.")
        origin = urlsplit(cfg.origin)
        if (
            origin.scheme not in {"http", "https"}
            or not origin.hostname
            or origin.path
            or origin.query
            or origin.fragment
            or origin.username
        ):
            raise ValueError("APP_ORIGIN에는 실제 브라우저 접속 origin을 지정하세요.")
        if cfg.staff_key and origin.scheme == "http" and origin.hostname not in {
            "127.0.0.1", "::1", "localhost"
        }:
            raise ValueError("운영자 인증은 루프백 개발 주소 또는 HTTPS에서 사용하세요.")
        return cfg

    def connection_kwargs(self):
        return dict(
            host=self.host,
            port=self.port,
            dbname=self.database,
            user=self.user,
            password=self.password,
            connect_timeout=5,
            application_name="init_seminar",
        )
