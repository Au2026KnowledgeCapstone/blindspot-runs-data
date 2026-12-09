# BlindSpot runs data

A snapshot of every analysis run from the shared Supabase project, for analysis
outside the product. Local only, with no remote. Re-run `export.py` to refresh.

## Refresh

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt   # first time only
export BLINDSPOT_DB_URL='postgresql://USER:PASSWORD@HOST:5432/postgres'
.venv/bin/python export.py
```

The connection is read-only. `data/manifest.json` records when the export ran
and the row count for each table.

## Files (`data/`, each as `.csv` and `.parquet`)

| File | One row per | Source |
|---|---|---|
| analysis_runs | run | blindspot.analysis_runs |
| dispatches | run handed to aiservice | blindspot.dispatches |
| callbacks | progress/usage event received back | blindspot.callbacks |
| results | requirement verdict within a run | blindspot.results |
| result_details | result (full outcome JSON) | blindspot.result_details |
| evidence | screenshot/artifact for a result | blindspot.evidence |
| actions | browser step taken for a result | blindspot.actions |
| be_ai_usage | AI call, as BE recorded it | blindspot.ai_usage |
| requirements / acceptance_criteria | requirement / criterion | blindspot.* |
| ai_jobs | job as aiservice saw it | aiservice.jobs |
| ai_outbox | event aiservice sent (or tried to) | aiservice.outbox |
| ai_usage | AI call, as aiservice recorded it | aiservice.ai_usage |
| ai_operations / ai_operation_usage | non-run operation (imports etc.) | aiservice.* |

JSON columns are stored as JSON text. Use `json.loads` or `pd.json_normalize` on them.

## Join keys

- `analysis_runs.id` = `dispatches.run_id` = `callbacks.run_id` =
  `results.analysis_run_id` = `be_ai_usage.analysis_run_id` = `ai_jobs.run_id`
- `dispatches.job_id` = `ai_jobs.job_id` = `ai_outbox.job_id` = `ai_usage.job_id`
- `results.id` = `result_details.result_id` = `evidence.result_id` = `actions.result_id`
- `results.requirement_id` = `requirements.id` = `acceptance_criteria.requirement_id`

## Left out on purpose

Secrets never leave the database: `analysis_runs.claim_token`,
`dispatches.encrypted_envelope/token_hash/lease_token/live_affinity_cookie`,
`ai_jobs.callback_secret`, and the `credentials` and `callback_token` keys inside
`ai_jobs.envelope`. Evidence files themselves (the screenshots) are not
included, only their `storage_key`.
