"""Server settings read from environment variables (never from the request)."""
import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    database_url: str = ""
    api_keys: tuple[str, ...] = ()
    max_upload_mb: int = 50
    max_rows: int = 500_000
    enable_docs: bool = True

    @classmethod
    def from_env(cls, env=None) -> "Settings":
        e = os.environ if env is None else env
        keys = tuple(k.strip() for k in e.get("API_KEYS", "").split(",") if k.strip())
        return cls(database_url=e.get("DATABASE_URL", ""), api_keys=keys,
                   max_upload_mb=int(e.get("MAX_UPLOAD_MB", "50")), max_rows=int(e.get("MAX_ROWS", "500000")),
                   enable_docs=e.get("ENABLE_DOCS", "1") == "1")

    def weak_keys(self) -> list[str]:
        """Keys shorter than 16 characters are easy to guess."""
        return [k for k in self.api_keys if len(k) < 16]
