"""Synchronise the explicitly supported instrument universe to PostgreSQL."""
from __future__ import annotations
import os
import sys
from nifty_intelligence.universe import ASSETS

def main() -> int:
    dsn = os.getenv("GLOBAL_LEARNING_DATABASE_URL") or os.getenv("DATABASE_URL")
    if not dsn:
        print("Global-learning database not configured; universe sync skipped.")
        return 0
    try:
        import psycopg
    except ImportError:
        print("psycopg is required for global-learning universe sync.", file=sys.stderr)
        return 1
    sql = """INSERT INTO global_learning_instruments(symbol,name,market,exchange,category,currency,active,updated_at)
      VALUES(%s,%s,%s,%s,%s,%s,true,now())
      ON CONFLICT(symbol) DO UPDATE SET name=excluded.name,market=excluded.market,exchange=excluded.exchange,
      category=excluded.category,currency=excluded.currency,active=true,updated_at=now()"""
    with psycopg.connect(dsn, connect_timeout=8) as conn:
        with conn.cursor() as cur:
            for asset in ASSETS:
                cur.execute(sql, (asset["symbol"],asset["name"],asset["market"],asset["exchange"],asset["category"],asset["currency"]))
            cur.execute("UPDATE global_learning_instruments SET active=false,updated_at=now() WHERE symbol <> ALL(%s)", ([a["symbol"] for a in ASSETS],))
    print(f"Synchronised {len(ASSETS)} supported instruments.")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
