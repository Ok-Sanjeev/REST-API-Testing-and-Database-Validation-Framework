"""PostgreSQL database client for backend record and integrity validation."""

import psycopg2
from psycopg2.extras import RealDictCursor


class PostgresClient:
    """Helper for executing SQL queries and integrity checks against PostgreSQL."""

    def __init__(self, dsn: str) -> None:
        self.dsn = dsn

    def execute_file(self, filepath: str) -> None:
        with open(filepath, "r", encoding="utf-8") as f:
            sql = f.read()
        with psycopg2.connect(self.dsn) as conn:
            with conn.cursor() as cur:
                cur.execute(sql)
            conn.commit()

    def fetch_one(self, query: str, params: tuple = ()) -> dict | None:
        with psycopg2.connect(self.dsn, cursor_factory=RealDictCursor) as conn:
            with conn.cursor() as cur:
                cur.execute(query, params)
                row = cur.fetchone()
                return dict(row) if row else None

    def fetch_all(self, query: str, params: tuple = ()) -> list[dict]:
        with psycopg2.connect(self.dsn, cursor_factory=RealDictCursor) as conn:
            with conn.cursor() as cur:
                cur.execute(query, params)
                return [dict(r) for r in cur.fetchall()]

    def execute(self, query: str, params: tuple = ()) -> None:
        with psycopg2.connect(self.dsn) as conn:
            with conn.cursor() as cur:
                cur.execute(query, params)
            conn.commit()
