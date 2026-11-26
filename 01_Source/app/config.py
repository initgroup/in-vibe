import os
from dataclasses import dataclass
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
    password: str
    pool_min: int
    pool_max: int
    origin: str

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
        )
        if not cfg.password or not 1 <= cfg.pool_min <= cfg.pool_max:
            raise ValueError("PGPASSWORD와 1 ≤ DB_POOL_MIN ≤ DB_POOL_MAX 설정을 확인하세요.")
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
