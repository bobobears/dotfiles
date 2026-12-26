# Recovering a cron job's failed status (the amber/yellow dot)

Use when a cron job shows amber in the desktop/gateway panel, `hermes cron list`
shows `last_status: delivery_failed` / `error` / `failed`, or `hermes cron incidents`
lists an open incident for it.

## The mechanism (why the dot is there and how it goes away)

- The UI colour is read from the job record's `last_status` — it is **not** a separate
  flag you can clear. `delivery_failed` = the run succeeded, the push failed.
- `hermes cron incidents ack <incident_id>` only acknowledges the incident record; it
  does not touch `last_status`. There is no "clear status" command.
- `last_status` is overwritten by the next **real run whose delivery succeeds** →
  `ok`, and the open incident flips to `resolved` on its own.
- So the fix is always: repair the root cause, then trigger one real run and verify.

## Procedure

1. Read the failure reason:
   - job record `last_delivery_error` / `last_fire_error` / `last_error` in
     `~/.hermes/cron/jobs.json` (also returned by `cronjob_manage` run/resume), or
   - `hermes cron incidents` (shows id, type, first/last seen, error).
2. Fix the root cause. For `iLink sendmessage session not ready: ret=-2 ... prepare
   failed` the peer's `context_token` expired — the user sends the bot any message on
   WeChat, then re-run (no gateway restart needed).
3. Make sure the job is runnable. A paused job is skipped with
   `execution_skipped: "Job is paused/disabled; resume it before running."` →
   `cronjob_manage(action="resume", job_id=...)` (or `hermes cron resume <id>`) first.
4. Trigger a real run:
   - `cronjob_manage(action="run", job_id=...)` returns immediately; the run happens
     asynchronously (good when you are in a chat turn).
   - `hermes cron run <id>` blocks in the foreground until the run **and its delivery**
     finish. An agent job can take 3–5 minutes, so set terminal `timeout` ≥ 300 or run
     it in the background; a 60 s timeout just kills the wrapper.
5. Poll for the outcome (every ~10–15 s):
   - `~/.hermes/cron/jobs.json` → `last_status`, `last_run_at`, `last_delivery_error`;
   - `~/.hermes/cron/executions.db` →
     `SELECT id,status,claimed_at,finished_at FROM executions WHERE job_id='<id>' ORDER BY claimed_at DESC LIMIT 3;`
   - the agent reply is saved at `~/.hermes/cron/output/<job_id>/<timestamp>.md`
     (`## Response` section) — read it to report what the run actually produced.
6. Confirm and report: `last_status: ok`, `last_delivery_error: null`, incident
   `resolved`. Tell the user to refresh the task panel if the dot is still shown.

## Rules

- **Never hand-edit `jobs.json` to set `last_status: ok`.** The dot is a health
  signal; faking it hides a delivery channel that is still broken, and the next real
  run overwrites it anyway. Heal it with a real run or tell the user it is unresolved.
- A manual re-run is **not a replay of the missed run**: the job prompt re-executes
  against the current date, so the target period is whatever the job's own date logic
  computes now. Read which period the produced output covers before reporting it —
  do not restate a date arithmetic you did not verify from the output. If the job
  overwrites a file for a month that was already delivered, say so (same content is
  harmless, a different month is not).
- CLI invocation from the terminal: use the Hermes venv python —
  `~/.hermes/hermes-agent/venv/bin/python ~/.hermes/hermes-agent/hermes_cli/main.py cron <verb> …`.
  A "dependency environment is built for Python 3.14" line on stderr is informational.
