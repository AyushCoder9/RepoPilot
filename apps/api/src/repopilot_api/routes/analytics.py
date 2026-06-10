"""Aggregate analytics for the dashboard overview and analytics pages."""

from typing import Any

from fastapi import APIRouter
from pydantic import BaseModel
from sqlalchemy import func, select

from repopilot_api.deps import DbSession
from repopilot_core.db import ProposedAction, TriageRun
from repopilot_core.db.models import ActionStatus, TriageRunStatus

router = APIRouter(prefix="/api/v1/analytics", tags=["analytics"])


class Overview(BaseModel):
    total_runs: int
    completed_runs: int
    failed_runs: int
    awaiting_review: int
    total_cost_usd: float
    mean_cost_usd: float
    mean_latency_ms: float
    pending_actions: int
    approval_rate_by_type: dict[str, Any]
    classification_distribution: dict[str, int]


@router.get("/overview", response_model=Overview)
async def overview(db: DbSession) -> Overview:
    total = (await db.execute(select(func.count(TriageRun.id)))).scalar_one()
    status_rows = (
        await db.execute(select(TriageRun.status, func.count()).group_by(TriageRun.status))
    ).all()
    by_status: dict[TriageRunStatus, int] = {status: count for status, count in status_rows}
    cost_sum, cost_avg, latency_avg = (
        await db.execute(
            select(
                func.coalesce(func.sum(TriageRun.cost_usd), 0.0),
                func.coalesce(func.avg(TriageRun.cost_usd), 0.0),
                func.coalesce(func.avg(TriageRun.latency_ms), 0.0),
            ).where(TriageRun.status != TriageRunStatus.FAILED)
        )
    ).one()

    pending = (
        await db.execute(
            select(func.count(ProposedAction.id)).where(
                ProposedAction.status == ActionStatus.PENDING
            )
        )
    ).scalar_one()

    # Approval rate per action type — the live precision proxy.
    decisions = (
        await db.execute(
            select(ProposedAction.action_type, ProposedAction.status, func.count())
            .where(
                ProposedAction.status.in_(
                    [ActionStatus.APPROVED, ActionStatus.REJECTED, ActionStatus.EXECUTED]
                )
            )
            .group_by(ProposedAction.action_type, ProposedAction.status)
        )
    ).all()
    rate: dict[str, dict[str, int]] = {}
    for action_type, status, count in decisions:
        bucket = rate.setdefault(action_type.value, {"approved": 0, "rejected": 0})
        if status == ActionStatus.REJECTED:
            bucket["rejected"] += count
        else:
            bucket["approved"] += count
    approval_rate = {
        action_type: {
            **counts,
            "rate": counts["approved"] / (counts["approved"] + counts["rejected"])
            if counts["approved"] + counts["rejected"]
            else None,
        }
        for action_type, counts in rate.items()
    }

    classified = (
        await db.execute(
            select(TriageRun.classification).where(TriageRun.classification.is_not(None))
        )
    ).scalars()
    distribution: dict[str, int] = {}
    for classification in classified:
        label = (classification or {}).get("type", "unknown")
        distribution[label] = distribution.get(label, 0) + 1

    return Overview(
        total_runs=total,
        completed_runs=by_status.get(TriageRunStatus.COMPLETED, 0),
        failed_runs=by_status.get(TriageRunStatus.FAILED, 0),
        awaiting_review=by_status.get(TriageRunStatus.AWAITING_REVIEW, 0),
        total_cost_usd=float(cost_sum),
        mean_cost_usd=float(cost_avg),
        mean_latency_ms=float(latency_avg),
        pending_actions=pending,
        approval_rate_by_type=approval_rate,
        classification_distribution=distribution,
    )
