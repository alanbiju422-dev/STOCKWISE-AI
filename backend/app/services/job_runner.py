"""Tracked Job Runner for Daily Briefings & Due-Forecast Evaluations (Phase I / DEF-06).

Provides idempotent execution, duplicate-same-day prevention, bounded transient retry,
collision-safe force keys, and structured failure logging persisted in `job_run_logs`.
Honesty note: Render Free Web Services sleep after ~15 minutes of inactivity and do not support
reliable in-process cron loops. Invoke these endpoints either manually from the Daily Briefing UI
or via an external cron trigger (e.g., GitHub Actions / Render Cron Job) using `X-Stockwise-Token`.
"""

from datetime import datetime, timezone
import logging
from typing import Any, Dict, List
import uuid

from sqlalchemy.orm import Session

from app.models.intelligence import JobRunLog
from app.services.backtest_engine import run_walk_forward_backtest_and_calibration
from app.services.daily_briefing import generate_daily_briefing
from app.services.forecast_engine import evaluate_due_forecasts

logger = logging.getLogger("stockwise.jobs")

SUPPORTED_JOBS = {"daily_briefing", "evaluate_due_forecasts", "walk_forward_backtest"}
DEFAULT_MAX_ATTEMPTS = 2


def _utc_iso(dt: datetime) -> str:
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc).isoformat()


def run_tracked_job(
    db: Session,
    job_name: str,
    force: bool = False,
    max_attempts: int = DEFAULT_MAX_ATTEMPTS,
) -> Dict[str, Any]:
    """Execute a tracked job once per UTC date (unless force=True) with bounded retry & failure logging."""
    normalized = (job_name or "").strip().lower()
    if normalized not in SUPPORTED_JOBS:
        raise ValueError(f"Unsupported job '{job_name}'. Supported: {', '.join(sorted(SUPPORTED_JOBS))}.")

    now = datetime.now(timezone.utc)
    base_key = now.strftime("%Y-%m-%d")
    # Append a short random hex suffix when force=True so rapid retries within 1 second never collide (DEF-06)
    run_key = f"{base_key}-force-{now.strftime('%H%M%S')}-{uuid.uuid4().hex[:6]}" if force else base_key

    existing = (
        db.query(JobRunLog)
        .filter(
            JobRunLog.job_name == normalized,
            JobRunLog.run_key == base_key,
            JobRunLog.status == "SUCCESS",
        )
        .first()
    )
    if existing and not force:
        return {
            "id": existing.id,
            "job_name": normalized,
            "run_key": base_key,
            "status": "SKIPPED_DUPLICATE",
            "summary": (
                f"Job '{normalized}' already completed successfully for {base_key} UTC "
                f"(run #{existing.id}). Pass force=true to execute an explicit override."
            ),
            "error_message": None,
            "started_at": _utc_iso(existing.started_at),
            "completed_at": _utc_iso(existing.completed_at),
        }

    started = now
    attempts_limit = max(1, min(int(max_attempts), 3))
    error_msg = None
    summary = ""
    status = "FAILED"

    for attempt in range(1, attempts_limit + 1):
        try:
            if normalized == "daily_briefing":
                briefing = generate_daily_briefing(db=db, force_refresh=True)
                summary = f"Generated Daily Briefing #{briefing['id']} for {briefing['briefing_date']}."
            elif normalized == "walk_forward_backtest":
                bt = run_walk_forward_backtest_and_calibration(
                    db=db,
                    lookback_range="5Y",
                    force_refresh=False,
                    persist=True,
                )
                summary = (
                    f"Completed walk-forward backtest run #{bt.get('id')} "
                    f"({bt.get('total_observations', 0)} obs; calibrated={bt.get('is_calibrated')})."
                )
            else:
                count = evaluate_due_forecasts(db=db)
                summary = f"Evaluated {count} due forecast(s) against historical due-date closing prices."
            if attempt > 1:
                summary += f" (Succeeded on retry attempt {attempt}/{attempts_limit}.)"
            status = "SUCCESS"
            error_msg = None
            break
        except Exception as exc:
            logger.error(
                "Tracked job '%s' attempt %d/%d failed (%s)",
                normalized,
                attempt,
                attempts_limit,
                exc.__class__.__name__,
            )
            # The job may have failed after a database statement (for example, a
            # uniqueness violation). SQLAlchemy then marks the transaction as
            # inactive; retrying without rollback reuses a poisoned Session and
            # can make both the retry and the failure audit insert fail.
            rollback_ok = True
            try:
                db.rollback()
            except Exception as rollback_exc:
                logger.error(
                    "Rollback after tracked job '%s' failed (%s); stopping retries.",
                    normalized,
                    rollback_exc.__class__.__name__,
                )
                attempts_limit = attempt
                rollback_ok = False
            status = "FAILED"
            error_msg = f"Job execution failed after {attempt}/{attempts_limit} attempt(s) ({exc.__class__.__name__})."
            summary = f"Job '{normalized}' failed after {attempt} attempt(s)."
            if not rollback_ok:
                break

    completed = datetime.now(timezone.utc)
    prior = (
        db.query(JobRunLog)
        .filter(JobRunLog.job_name == normalized, JobRunLog.run_key == run_key)
        .first()
    )
    if prior:
        prior.status = status
        prior.summary = summary
        prior.error_message = error_msg
        prior.started_at = started
        prior.completed_at = completed
        row = prior
    else:
        row = JobRunLog(
            job_name=normalized,
            run_key=run_key,
            status=status,
            summary=summary,
            error_message=error_msg,
            started_at=started,
            completed_at=completed,
        )
        db.add(row)
    db.commit()
    db.refresh(row)

    return {
        "id": row.id,
        "job_name": row.job_name,
        "run_key": row.run_key,
        "status": row.status,
        "summary": row.summary,
        "error_message": row.error_message,
        "started_at": _utc_iso(row.started_at),
        "completed_at": _utc_iso(row.completed_at),
    }


def list_job_runs(db: Session, limit: int = 25) -> List[Dict[str, Any]]:
    rows = (
        db.query(JobRunLog)
        .order_by(JobRunLog.completed_at.desc(), JobRunLog.id.desc())
        .limit(limit)
        .all()
    )
    return [
        {
            "id": r.id,
            "job_name": r.job_name,
            "run_key": r.run_key,
            "status": r.status,
            "summary": r.summary,
            "error_message": r.error_message,
            "started_at": _utc_iso(r.started_at),
            "completed_at": _utc_iso(r.completed_at),
        }
        for r in rows
    ]
