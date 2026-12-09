"""Export BlindSpot analysis runs, and everything tied to them, from the shared
Supabase project into data/<table>.csv and data/<table>.parquet.

Usage:
    export BLINDSPOT_DB_URL='postgresql://USER:PASSWORD@HOST:5432/postgres'
    .venv/bin/python export.py

The connection is opened read-only. Secret-bearing columns are excluded in the
queries below, so they never leave the database.
"""

from __future__ import annotations

import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import psycopg2

OUT = Path(__file__).parent / "data"

# table name in data/  ->  query. Excluded columns are noted per query.
QUERIES: dict[str, str] = {
    # excluded: claim_token
    "analysis_runs": """
        select id, project_id, environment_id, run_number, engine, status,
               requirement_snapshots, requested_by, queued_at, started_at,
               completed_at, heartbeat_at, cancel_requested, error
        from blindspot.analysis_runs order by queued_at""",
    # excluded: encrypted_envelope, token_hash, lease_token, live_affinity_cookie
    "dispatches": """
        select id, run_id, job_id, status, attempts, created_at, next_attempt_at,
               lease_until, last_error, last_sequence, cost_session_id,
               finalization, submission_key, request_fingerprint
        from blindspot.dispatches order by created_at""",
    "callbacks": "select * from blindspot.callbacks order by run_id, sequence, position",
    "results": "select * from blindspot.results",
    "result_details": "select * from blindspot.result_details",
    "evidence": "select * from blindspot.evidence order by result_id, captured_at",
    "actions": "select * from blindspot.actions order by result_id, idx",
    "be_ai_usage": "select * from blindspot.ai_usage order by occurred_at",
    "requirements": "select * from blindspot.requirements",
    "acceptance_criteria": "select * from blindspot.acceptance_criteria order by requirement_id, position",
    # excluded: callback_secret; envelope minus credentials and callback_token
    "ai_jobs": """
        select job_id, run_id, status, engine,
               envelope - 'credentials' - 'callback_token' as envelope,
               received_at, started_at, finished_at, error,
               callback_sequence, callback_attempt, costs_closed
        from aiservice.jobs order by received_at""",
    "ai_outbox": """
        select id, job_id, kind, sequence, attempt, attempts, payload,
               next_attempt_at, delivered_at, failed_at, last_error
        from aiservice.outbox order by job_id, sequence""",
    "ai_usage": "select * from aiservice.ai_usage order by created_at",
    "ai_operations": "select * from aiservice.operations order by created_at",
    "ai_operation_usage": "select * from aiservice.operation_usage",
}


def to_frame(cur) -> pd.DataFrame:
    cols = [d.name for d in cur.description]
    rows = cur.fetchall()
    df = pd.DataFrame(rows, columns=cols)
    for c in df.columns:
        # JSON columns arrive as dicts/lists: store them as JSON text so CSV and
        # Parquet hold the same thing and nothing is lossy (json.loads to use).
        if df[c].map(lambda v: isinstance(v, (dict, list))).any():
            df[c] = df[c].map(lambda v: None if v is None else json.dumps(v))
        # Decimal -> float for Parquet/pandas friendliness.
        elif df[c].map(lambda v: type(v).__name__ == "Decimal").any():
            df[c] = df[c].astype(float)
        elif df[c].map(lambda v: type(v).__name__ == "UUID").any():
            df[c] = df[c].map(lambda v: None if v is None else str(v))
    return df


def main() -> int:
    url = os.environ.get("BLINDSPOT_DB_URL")
    if not url:
        print("Set BLINDSPOT_DB_URL first (see the top of this file).", file=sys.stderr)
        return 1
    url = url.replace("postgresql+psycopg2://", "postgresql://")

    OUT.mkdir(exist_ok=True)
    manifest = {"exported_at": datetime.now(timezone.utc).isoformat(), "tables": {}}

    with psycopg2.connect(url) as conn:
        conn.set_session(readonly=True)
        with conn.cursor() as cur:
            for name, sql in QUERIES.items():
                cur.execute(sql)
                df = to_frame(cur)
                df.to_csv(OUT / f"{name}.csv", index=False)
                df.to_parquet(OUT / f"{name}.parquet", index=False)
                manifest["tables"][name] = len(df)
                print(f"{name:22} {len(df):6} rows")

    (OUT / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
