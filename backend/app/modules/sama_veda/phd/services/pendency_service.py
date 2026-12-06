"""
Pendency Calculation & Dashboard Service for SAMIKSHA Ph.D. Process Tracking.
Computes stage pendency, individual 3-slot expert pendency, overdue counts, and
recently updated records strictly from persisted dates and statuses (Asia/Kolkata).
"""
from datetime import datetime, timezone
from typing import Dict, List
import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.timezone import IST, today_ist
from app.modules.atharva_veda.nivaran.models.authority import NivaranAuthority
from app.modules.atharva_veda.nivaran.models.taxonomy import Subject, SubjectCluster
from app.modules.sama_veda.phd.dependencies import PhdActorContext
from app.modules.sama_veda.phd.models.candidate import PhdCandidate, PhdCandidateStageHistory
from app.modules.sama_veda.phd.models.enums import (
    PhdEvaluationReportStatus,
    PhdWorkflowStage,
)
from app.modules.sama_veda.phd.models.evaluation import (
    PhdExpertAssignment,
    PhdExpertEvaluation,
)
from app.modules.sama_veda.phd.schemas.tracking import (
    PhdCandidatePendencyItem,
    PhdExpertReportOverview,
    PhdMonthlyActivityItem,
    PhdPendingExpertItem,
    PhdPendencyDashboardOut,
    PhdRecentlyUpdatedItem,
)
from app.modules.sama_veda.phd.services.tracking_service import (
    DEFAULT_OVERDUE_THRESHOLD_DAYS,
    compute_days_pending,
)


class PhdPendencyService:
    """Computes live Ph.D. pendency telemetry respecting Assistant Dean cluster scoping."""

    @staticmethod
    def get_pendency_dashboard(
        db: Session,
        actor: PhdActorContext,
        *,
        overdue_threshold_days: int = DEFAULT_OVERDUE_THRESHOLD_DAYS,
    ) -> PhdPendencyDashboardOut:
        stage_counts: Dict[str, int] = {stage.value: 0 for stage in PhdWorkflowStage}

        if actor.is_assistant_dean and not actor.assigned_cluster_ids:
            return PhdPendencyDashboardOut(
                total_registered=0,
                in_progress_count=0,
                closed_count=0,
                cancelled_count=0,
                awaiting_expert_reports_count=0,
                overdue_expert_reports_count=0,
                overdue_threshold_days=overdue_threshold_days,
                stage_counts=stage_counts,
                pending_expert_evaluations=[],
                active_candidate_pendencies=[],
                recently_updated=[],
            )

        stmt = (
            select(PhdCandidate)
            .join(Subject, PhdCandidate.subject_id == Subject.id)
            .options(
                joinedload(PhdCandidate.subject)
                .joinedload(Subject.cluster)
                .joinedload(SubjectCluster.assistant_dean)
            )
        )
        if actor.is_assistant_dean:
            stmt = stmt.join(SubjectCluster, Subject.subject_cluster_id == SubjectCluster.id).where(
                SubjectCluster.id.in_(actor.assigned_cluster_ids),
                SubjectCluster.is_active.is_(True),
            )

        candidates = list(db.scalars(stmt.order_by(PhdCandidate.updated_at.desc())).unique().all())
        cand_by_id: Dict[uuid.UUID, PhdCandidate] = {c.id: c for c in candidates}

        for cand in candidates:
            stage_counts[cand.workflow_stage] = stage_counts.get(cand.workflow_stage, 0) + 1

        total_registered = len(candidates)
        closed_count = stage_counts.get(PhdWorkflowStage.CLOSED.value, 0)
        cancelled_count = stage_counts.get(PhdWorkflowStage.CANCELLED.value, 0)
        in_progress_count = total_registered - closed_count - cancelled_count

        # Fetch all expert assignments, evaluations, and history for scoped candidates in batched queries
        received_counts: Dict[uuid.UUID, int] = {}
        pending_counts: Dict[uuid.UUID, int] = {}
        pending_experts: List[PhdPendingExpertItem] = []
        active_assigned_count = 0
        active_reports_received_count = 0
        active_reports_awaited_count = 0
        replaced_experts_count = 0
        monthly_map: Dict[str, Dict[str, int]] = {}

        def _month_key(dt: datetime | None) -> str | None:
            if dt is None:
                return None
            aware = dt if dt.tzinfo is not None else dt.replace(tzinfo=timezone.utc)
            return aware.astimezone(IST).strftime("%Y-%m")

        for cand in candidates:
            mk = _month_key(cand.created_at)
            if mk:
                bucket = monthly_map.setdefault(mk, {"new_registrations": 0, "progress_updates": 0})
                bucket["new_registrations"] += 1

        if cand_by_id:
            cand_ids = list(cand_by_id.keys())
            all_assignments = list(
                db.scalars(
                    select(PhdExpertAssignment).where(
                        PhdExpertAssignment.candidate_id.in_(cand_ids)
                    )
                ).all()
            )
            current_assignments = [a for a in all_assignments if a.is_current]
            replaced_experts_count = sum(1 for a in all_assignments if not a.is_current)
            active_assigned_count = len(current_assignments)

            current_evals = list(
                db.scalars(
                    select(PhdExpertEvaluation).where(
                        PhdExpertEvaluation.candidate_id.in_(cand_ids),
                        PhdExpertEvaluation.expert_assignment_id.in_(
                            [a.id for a in current_assignments] or [uuid.UUID(int=0)]
                        ),
                    )
                ).all()
            )
            eval_map = {ev.expert_assignment_id: ev for ev in current_evals}

            for asgn in current_assignments:
                cand = cand_by_id.get(asgn.candidate_id)
                if cand is None:
                    continue
                ev = eval_map.get(asgn.id)
                status_val = (
                    ev.report_status if ev is not None else PhdEvaluationReportStatus.PENDING.value
                )
                if status_val == PhdEvaluationReportStatus.RECEIVED.value:
                    active_reports_received_count += 1
                elif status_val == PhdEvaluationReportStatus.PENDING.value:
                    active_reports_awaited_count += 1

                if cand.workflow_stage in {
                    PhdWorkflowStage.CLOSED.value,
                    PhdWorkflowStage.CANCELLED.value,
                }:
                    continue
                if status_val == PhdEvaluationReportStatus.RECEIVED.value:
                    received_counts[cand.id] = received_counts.get(cand.id, 0) + 1
                elif status_val == PhdEvaluationReportStatus.PENDING.value:
                    pending_counts[cand.id] = pending_counts.get(cand.id, 0) + 1
                    days_pending = compute_days_pending(asgn.dispatch_date, cand.thesis_sent_date)
                    pending_experts.append(
                        PhdPendingExpertItem(
                            candidate_id=cand.id,
                            case_code=cand.case_code,
                            registration_number=cand.registration_number,
                            candidate_name=cand.candidate_name,
                            subject_name=cand.subject_name_snapshot,
                            expert_assignment_id=asgn.id,
                            slot_number=asgn.slot_number,
                            expert_name=asgn.expert_name,
                            expert_institution=asgn.expert_institution,
                            dispatch_date=asgn.dispatch_date,
                            thesis_sent_date=cand.thesis_sent_date,
                            days_pending=days_pending,
                            is_overdue=days_pending > overdue_threshold_days,
                        )
                    )

            history_rows = list(
                db.scalars(
                    select(PhdCandidateStageHistory).where(
                        PhdCandidateStageHistory.candidate_id.in_(cand_ids)
                    )
                ).all()
            )
            for h in history_rows:
                mk = _month_key(getattr(h, "created_at", None))
                if mk:
                    bucket = monthly_map.setdefault(mk, {"new_registrations": 0, "progress_updates": 0})
                    bucket["progress_updates"] += 1

        pending_experts.sort(key=lambda item: (-item.days_pending, item.case_code, item.slot_number))

        today = today_ist()
        active_pendencies: List[PhdCandidatePendencyItem] = []
        for cand in candidates:
            if cand.workflow_stage in {
                PhdWorkflowStage.CLOSED.value,
                PhdWorkflowStage.CANCELLED.value,
            }:
                continue
            ref_dt = cand.updated_at or cand.created_at or datetime.now(timezone.utc)
            days_since_update = max(0, (today - ref_dt.date()).days) if hasattr(ref_dt, "date") else 0
            subj = getattr(cand, "subject", None)
            cl = getattr(subj, "cluster", None) if subj is not None else None
            ad = getattr(cl, "assistant_dean", None) if cl is not None else None

            active_pendencies.append(
                PhdCandidatePendencyItem(
                    candidate_id=cand.id,
                    case_code=cand.case_code,
                    registration_number=cand.registration_number,
                    candidate_name=cand.candidate_name,
                    subject_name=cand.subject_name_snapshot,
                    cluster_name=cl.name if cl else None,
                    assistant_dean_name=ad.name_snapshot if ad else None,
                    workflow_stage=cand.workflow_stage,
                    days_since_last_update=days_since_update,
                    reports_received_count=received_counts.get(cand.id, 0),
                    reports_pending_count=pending_counts.get(cand.id, 0),
                    updated_at=ref_dt,
                )
            )

        active_pendencies.sort(key=lambda x: (-x.days_since_last_update, x.case_code))

        recently_updated = [
            PhdRecentlyUpdatedItem(
                candidate_id=c.id,
                case_code=c.case_code,
                registration_number=c.registration_number,
                candidate_name=c.candidate_name,
                subject_name=c.subject_name_snapshot,
                workflow_stage=c.workflow_stage,
                updated_at=c.updated_at or c.created_at or datetime.now(timezone.utc),
            )
            for c in candidates[:10]
        ]

        awaiting_expert_reports_count = len(
            {item.candidate_id for item in pending_experts}
            | {
                c.id
                for c in candidates
                if c.workflow_stage == PhdWorkflowStage.REPORTS_PENDING.value
            }
        )
        overdue_expert_reports_count = sum(1 for item in pending_experts if item.is_overdue)

        monthly_activity: List[PhdMonthlyActivityItem] = []
        for mk in sorted(monthly_map.keys())[-12:]:
            dt_obj = datetime.strptime(mk, "%Y-%m")
            monthly_activity.append(
                PhdMonthlyActivityItem(
                    month=mk,
                    label=dt_obj.strftime("%b %Y"),
                    new_registrations=monthly_map[mk]["new_registrations"],
                    progress_updates=monthly_map[mk]["progress_updates"],
                )
            )

        return PhdPendencyDashboardOut(
            total_registered=total_registered,
            in_progress_count=in_progress_count,
            closed_count=closed_count,
            cancelled_count=cancelled_count,
            awaiting_expert_reports_count=awaiting_expert_reports_count,
            overdue_expert_reports_count=overdue_expert_reports_count,
            overdue_threshold_days=overdue_threshold_days,
            stage_counts=stage_counts,
            pending_expert_evaluations=pending_experts,
            active_candidate_pendencies=active_pendencies,
            recently_updated=recently_updated,
            expert_reports_overview=PhdExpertReportOverview(
                active_assigned_count=active_assigned_count,
                active_reports_received_count=active_reports_received_count,
                active_reports_awaited_count=active_reports_awaited_count,
                replaced_experts_count=replaced_experts_count,
            ),
            monthly_activity=monthly_activity,
        )
