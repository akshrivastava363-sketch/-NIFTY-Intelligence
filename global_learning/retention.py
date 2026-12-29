"""Delete expired anonymous contributions and short-lived abuse-throttle records."""
from __future__ import annotations
import os
import sys

def main() -> int:
    dsn=os.getenv("GLOBAL_LEARNING_DATABASE_URL") or os.getenv("DATABASE_URL")
    if not dsn:
        print("Global-learning database not configured; retention cleanup skipped.")
        return 0
    try:
        import psycopg
    except ImportError:
        print("psycopg is required for retention cleanup.",file=sys.stderr)
        return 1
    with psycopg.connect(dsn,connect_timeout=8) as conn:
        with conn.cursor() as cur:
            cur.execute("DELETE FROM global_market_contributions WHERE retention_until < now()")
            contributions=cur.rowcount
            cur.execute("DELETE FROM global_contribution_rate_limits WHERE expires_at < now()")
            throttles=cur.rowcount
    print(f"Retention cleanup deleted {contributions} expired contributions and {throttles} expired throttle tokens.")
    return 0

if __name__=="__main__":
    raise SystemExit(main())
