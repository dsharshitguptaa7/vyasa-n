"""
Manual Ph.D. Process Tracking services:
- Manual timeline milestones & externally completed stage records (RAC/Committee, Dean Scrutiny, VC e-Office)
- Thesis dispatch, independent 3-slot external expert tracking, & VIVA recording
- Authority information sharing (Dean <-> Assistant Dean instructions/updates & Manager process notes)
"""
from datetime import date, datetime, timezone
from typing import Any, Dict, List, Optional, Tuple
import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.core.timezone import now_ist, today_ist
from app.modules.sama_veda.phd.dependencies import (
    PhdActorContext,
    RequestAuditMeta,
    assert_candidate_scope,
)
from app.modules.sama_veda.phd.exceptions import (
    PhdConflictError,
    PhdNotFoundError,
    PhdPermissionError,
    PhdStageGuardError,
    PhdValidationError,
)
from app.modules.sama_veda.phd.models.candidate import (
    PhdCandidate,
    PhdCandidateDocument,
    PhdCandidateStageHistory,
)
from app.modules.sama_veda.phd.models.directive import PhdDirective, PhdDirectiveMessage
from app.modules.sama_veda.phd.models.enums import (
    PhdDirectiveMessageType,
    PhdDirectiveStatus,
    PhdEvaluationReportStatus,
    PhdStageEventCategory,
    PhdStep1ApprovalDecision,
    PhdStep1Status,
    PhdStep2Status,
    PhdStepDomain,
    PhdVcEofficeStatus,
    PhdWorkflowStage,
)
from app.modules.sama_veda.phd.models.evaluation import (
    PhdExpertAssignment,
    PhdExpertEvaluation,
    PhdVivaSchedule,
)
from app.modules.sama_veda.phd.models.step1 import (
    PhdCommitteeReview,
    PhdStep1Approval,
    PhdVcEofficeRecord,
)
from app.modules.sama_veda.phd.schemas.tracking import (
    PhdCommitteeReviewCreate,
    PhdDeanRecordCreate,
    PhdExpertAssignmentCreate,
    PhdExpertEvaluationOut,
    PhdExpertReportUpdate,
    PhdExpertSlotOut,
    PhdInstructionCreate,
    PhdInstructionReplyCreate,
    PhdManagerNoteCreate,
    PhdManualStageUpdateCreate,
    PhdThesisDispatchCreate,
    PhdVcEofficeOutcomeUpdate,
    PhdVcEofficeRecordCreate,
    PhdVivaRecordCreate,
)
from app.modules.sama_veda.phd.services.routing_adapter import PhdRoutingAdapter


DEFAULT_OVERDUE_THRESHOLD_DAYS = 15


def _audit(db: Session, **kwargs) -> None:
    from app.services.audit_service import CentralAuditService

    CentralAuditService.log(db, commit=False, **kwargs)


def _validate_candidate_doc(
    db: Session, candidate_id: uuid.UUID, doc_id: Optional[uuid.UUID]
) -> Optional[uuid.UUID]:
    if doc_id is None:
        return None
    found = db.scalar(
        select(PhdCandidateDocument.id).where(
            PhdCandidateDocument.id == doc_id,
            PhdCandidateDocument.candidate_id == candidate_id,
        )
    )
    if found is None:
        raise PhdValidationError(
            f"Document '{doc_id}' does not belong to Ph.D. candidate '{candidate_id}'."
        )
    return found


def _sync_sub_statuses(candidate: PhdCandidate, target_stage: str) -> None:
    """Keeps step1_status and step2_status consistent with the manually recorded stage."""
    step1_map = {
        PhdWorkflowStage.QC_DRAFT.value: PhdStep1Status.NOT_SUBMITTED.value,
        PhdWorkflowStage.SUBMITTED_TO_DEAN.value: PhdStep1Status.SUBMITTED_TO_DEAN.value,
        PhdWorkflowStage.RETURNED_BY_DEAN.value: PhdStep1Status.RETURNED_BY_DEAN.value,
        PhdWorkflowStage.REJECTED_BY_DEAN.value: PhdStep1Status.REJECTED_BY_DEAN.value,
        PhdWorkflowStage.DEAN_APPROVED.value: PhdStep1Status.DEAN_APPROVED.value,
        PhdWorkflowStage.VC_EOFFICE_PENDING.value: PhdStep1Status.VC_EOFFICE_PENDING.value,
        PhdWorkflowStage.VC_RETURNED.value: PhdStep1Status.VC_RETURNED.value,
        PhdWorkflowStage.VC_REJECTED.value: PhdStep1Status.VC_REJECTED.value,
        PhdWorkflowStage.VC_APPROVED.value: PhdStep1Status.VC_APPROVED.value,
    }
    if target_stage in step1_map:
        candidate.step1_status = step1_map[target_stage]
        if target_stage == PhdWorkflowStage.QC_DRAFT.value and candidate.step2_status != PhdStep2Status.NOT_STARTED.value:
            candidate.step2_status = PhdStep2Status.NOT_STARTED.value
    elif target_stage == PhdWorkflowStage.REPORTS_PENDING.value:
        if candidate.step1_status == PhdStep1Status.NOT_SUBMITTED.value:
            candidate.step1_status = PhdStep1Status.VC_APPROVED.value
        candidate.step2_status = PhdStep2Status.REPORTS_IN_PROGRESS.value
    elif target_stage == PhdWorkflowStage.READY_FOR_VIVA.value:
        if candidate.step1_status == PhdStep1Status.NOT_SUBMITTED.value:
            candidate.step1_status = PhdStep1Status.VC_APPROVED.value
        candidate.step2_status = PhdStep2Status.READY_FOR_VIVA.value
    elif target_stage == PhdWorkflowStage.CLOSED.value:
        candidate.step2_status = PhdStep2Status.VIVA_SCHEDULED.value


def _step_domain_for_stage(stage: str) -> str:
    if stage in {PhdWorkflowStage.QC_DRAFT.value}:
        return PhdStepDomain.ONBOARDING.value
    if stage in {
        PhdWorkflowStage.SUBMITTED_TO_DEAN.value,
        PhdWorkflowStage.RETURNED_BY_DEAN.value,
        PhdWorkflowStage.REJECTED_BY_DEAN.value,
        PhdWorkflowStage.DEAN_APPROVED.value,
    }:
        return PhdStepDomain.STEP1_DEAN.value
    if stage in {
        PhdWorkflowStage.VC_EOFFICE_PENDING.value,
        PhdWorkflowStage.VC_RETURNED.value,
        PhdWorkflowStage.VC_REJECTED.value,
        PhdWorkflowStage.VC_APPROVED.value,
    }:
        return PhdStepDomain.STEP1_VC_EOFFICE.value
    if stage == PhdWorkflowStage.REPORTS_PENDING.value:
        return PhdStepDomain.STEP2_DISPATCH.value
    if stage == PhdWorkflowStage.READY_FOR_VIVA.value:
        return PhdStepDomain.STEP2_REPORT.value
    if stage == PhdWorkflowStage.CLOSED.value:
        return PhdStepDomain.VIVA_CLOSURE.value
    return PhdStepDomain.CANCELLATION.value


def compute_days_pending(dispatch_date: date, thesis_sent_date: Optional[date] = None) -> int:
    anchor = dispatch_date or thesis_sent_date or today_ist()
    return max(0, (today_ist() - anchor).days)


def build_expert_slots_out(
    db: Session,
    candidate_id: uuid.UUID,
    *,
    thesis_sent_date: Optional[date] = None,
    overdue_threshold_days: int = DEFAULT_OVERDUE_THRESHOLD_DAYS,
) -> List[PhdExpertSlotOut]:
    assignments = list(
        db.scalars(
            select(PhdExpertAssignment)
            .where(PhdExpertAssignment.candidate_id == candidate_id)
            .order_by(
                PhdExpertAssignment.slot_number.asc(),
                PhdExpertAssignment.is_current.desc(),
                PhdExpertAssignment.assignment_sequence.desc(),
            )
        ).all()
    )
    if not assignments:
        return []

    evals = list(
        db.scalars(
            select(PhdExpertEvaluation).where(PhdExpertEvaluation.candidate_id == candidate_id)
        ).all()
    )
    eval_by_assignment = {ev.expert_assignment_id: ev for ev in evals}

    out: List[PhdExpertSlotOut] = []
    for asgn in assignments:
        ev = eval_by_assignment.get(asgn.id)
        days_pending: Optional[int] = None
        is_overdue = False
        if asgn.is_current and ev is not None and ev.report_status == PhdEvaluationReportStatus.PENDING.value:
            days_pending = compute_days_pending(asgn.dispatch_date, thesis_sent_date)
            is_overdue = days_pending > overdue_threshold_days

        out.append(
            PhdExpertSlotOut(
                id=asgn.id,
                candidate_id=asgn.candidate_id,
                slot_number=asgn.slot_number,
                assignment_sequence=asgn.assignment_sequence,
                is_current=asgn.is_current,
                expert_name=asgn.expert_name,
                expert_designation=asgn.expert_designation,
                expert_institution=asgn.expert_institution,
                expert_email=asgn.expert_email,
                expert_phone=asgn.expert_phone,
                expert_specialization=asgn.expert_specialization,
                expert_category=asgn.expert_category,
                dispatch_date=asgn.dispatch_date,
                dispatch_reference=asgn.dispatch_reference,
                dispatch_document_id=asgn.dispatch_document_id,
                assigned_at=asgn.assigned_at,
                replaced_at=asgn.replaced_at,
                replacement_reason=asgn.replacement_reason,
                replaced_by_assignment_id=asgn.replaced_by_assignment_id,
                evaluation=PhdExpertEvaluationOut.model_validate(ev) if ev is not None else None,
                days_pending=days_pending,
                is_overdue=is_overdue,
            )
        )
    return out


def get_candidate_tracking_bundle(db: Session, candidate: PhdCandidate) -> Dict[str, Any]:
    """Loads all timeline, Step 1, Step 2 expert, VIVA, and authority instruction records cleanly."""
    reviews = list(
        db.scalars(
            select(PhdCommitteeReview)
            .where(PhdCommitteeReview.candidate_id == candidate.id)
            .order_by(PhdCommitteeReview.review_cycle_number.asc())
        ).all()
    )
    dean_records = list(
        db.scalars(
            select(PhdStep1Approval)
            .where(PhdStep1Approval.candidate_id == candidate.id)
            .order_by(PhdStep1Approval.round_number.asc())
        ).all()
    )
    vc_records = list(
        db.scalars(
            select(PhdVcEofficeRecord)
            .where(PhdVcEofficeRecord.candidate_id == candidate.id)
            .order_by(PhdVcEofficeRecord.eoffice_round_number.asc())
        ).all()
    )
    expert_slots = build_expert_slots_out(
        db, candidate.id, thesis_sent_date=candidate.thesis_sent_date
    )
    vivas = list(
        db.scalars(
            select(PhdVivaSchedule)
            .where(PhdVivaSchedule.candidate_id == candidate.id)
            .order_by(PhdVivaSchedule.reschedule_sequence.desc())
        ).all()
    )
    instructions = list(
        db.scalars(
            select(PhdDirective)
            .options(selectinload(PhdDirective.messages))
            .where(PhdDirective.candidate_id == candidate.id)
            .order_by(PhdDirective.last_activity_at.desc())
        )
        .unique()
        .all()
    )
    return {
        "committee_reviews": reviews,
        "dean_records": dean_records,
        "vc_eoffice_records": vc_records,
        "expert_slots": expert_slots,
        "viva_schedules": vivas,
        "instructions": instructions,
    }


class PhdTimelineService:
    """Service for manual status updates and external timeline record keeping."""

    @staticmethod
    def record_manual_stage_update(
        db: Session,
        candidate_id: uuid.UUID,
        payload: PhdManualStageUpdateCreate,
        actor: PhdActorContext,
        audit_meta: RequestAuditMeta,
    ) -> PhdCandidate:
        if not actor.is_manager:
            raise PhdPermissionError("Only Ph.D. Managers can update candidate process stage records.")

        cand = db.scalar(
            select(PhdCandidate).where(PhdCandidate.id == candidate_id).with_for_update()
        )
        if cand is None:
            raise PhdNotFoundError(f"Ph.D. candidate '{candidate_id}' not found.")

        if cand.version != payload.expected_version:
            raise PhdConflictError(
                f"Version mismatch: expected {payload.expected_version}, current is {cand.version}.",
                code="PHD_VERSION_CONFLICT",
            )

        _validate_candidate_doc(db, cand.id, payload.supporting_document_id)

        old_stage = cand.workflow_stage
        new_stage = payload.target_stage.value
        cand.workflow_stage = new_stage
        _sync_sub_statuses(cand, new_stage)

        now_ts = datetime.now(timezone.utc)
        if new_stage == PhdWorkflowStage.CANCELLED.value:
            cand.is_cancelled = True
            cand.cancelled_at = now_ts
            cand.cancelled_by_user_id = actor.user_id
            cand.cancellation_reason = payload.remarks
        elif old_stage == PhdWorkflowStage.CANCELLED.value and new_stage != PhdWorkflowStage.CANCELLED.value:
            cand.is_cancelled = False
            cand.cancelled_at = None
            cand.cancelled_by_user_id = None
            cand.cancellation_reason = None

        if new_stage == PhdWorkflowStage.CLOSED.value and cand.closed_at is None:
            cand.closed_at = now_ts
            cand.closed_by_user_id = actor.user_id

        if new_stage in {PhdWorkflowStage.CLOSED.value, PhdWorkflowStage.CANCELLED.value} and cand.supervisor_id:
            from app.modules.sama_veda.phd.services.superannuation_policy import sync_faculty_category

            sync_faculty_category(
                db,
                cand.supervisor_id,
                promote_if_active=False,
                demote_if_zero=True,
                actor_user_id=actor.user_id,
                reason=f"Ph.D. candidate moved to {new_stage}",
            )

        cand.version += 1
        cand.updated_by_user_id = actor.user_id

        ev_cat = (
            PhdStageEventCategory.STAGE_TRANSITION.value
            if old_stage != new_stage
            else PhdStageEventCategory.SAME_STAGE_ACTION.value
        )
        hist = PhdCandidateStageHistory(
            candidate_id=cand.id,
            event_category=ev_cat,
            step_domain=_step_domain_for_stage(new_stage),
            from_stage=old_stage,
            to_stage=new_stage,
            action_name="MANUAL_STAGE_RECORDED",
            actor_user_id=actor.user_id,
            actor_authority_id=actor.authority_id,
            actor_role_snapshot=actor.actor_role,
            actor_name_snapshot=actor.display_name,
            remarks=payload.remarks,
            metadata_json={
                "activity_date": payload.activity_date.isoformat() if payload.activity_date else None,
                "reference_number": payload.reference_number,
                "supporting_document_id": (
                    str(payload.supporting_document_id) if payload.supporting_document_id else None
                ),
            },
        )
        db.add(hist)

        _audit(
            db,
            module="SAMA_PHD",
            action="MANUAL_STAGE_RECORDED",
            entity_name="sama_phd_candidates",
            entity_id=cand.id,
            actor_user_id=actor.user_id,
            details={
                "from_stage": old_stage,
                "to_stage": new_stage,
                "reference_number": payload.reference_number,
            },
            ip_address=audit_meta.ip_address,
            user_agent=audit_meta.user_agent,
        )
        db.commit()
        db.refresh(cand)
        return cand

    @staticmethod
    def record_committee_review(
        db: Session,
        candidate_id: uuid.UUID,
        payload: PhdCommitteeReviewCreate,
        actor: PhdActorContext,
        audit_meta: RequestAuditMeta,
    ) -> PhdCommitteeReview:
        if not actor.is_manager:
            raise PhdPermissionError("Only Ph.D. Managers can record committee reviews.")

        cand = db.scalar(
            select(PhdCandidate).where(PhdCandidate.id == candidate_id).with_for_update()
        )
        if cand is None:
            raise PhdNotFoundError(f"Ph.D. candidate '{candidate_id}' not found.")

        _validate_candidate_doc(db, cand.id, payload.supporting_document_id)

        max_cycle = db.scalar(
            select(func.max(PhdCommitteeReview.review_cycle_number)).where(
                PhdCommitteeReview.candidate_id == cand.id
            )
        )
        next_cycle = int(max_cycle or 0) + 1

        review = PhdCommitteeReview(
            candidate_id=cand.id,
            review_cycle_number=next_cycle,
            committee_name=payload.committee_name,
            meeting_date=payload.meeting_date,
            committee_members_json=payload.committee_members_json,
            review_outcome=payload.review_outcome.value,
            remarks=payload.remarks,
            supporting_document_id=payload.supporting_document_id,
            recorded_by_user_id=actor.user_id,
        )
        db.add(review)
        db.flush()

        old_stage = cand.workflow_stage
        new_stage = payload.update_workflow_stage.value if payload.update_workflow_stage else old_stage
        if payload.update_workflow_stage:
            cand.workflow_stage = new_stage
            _sync_sub_statuses(cand, new_stage)
            cand.version += 1
            cand.updated_by_user_id = actor.user_id

        db.add(
            PhdCandidateStageHistory(
                candidate_id=cand.id,
                event_category=(
                    PhdStageEventCategory.STAGE_TRANSITION.value
                    if old_stage != new_stage
                    else PhdStageEventCategory.ADMINISTRATIVE_LOG.value
                ),
                step_domain=PhdStepDomain.STEP1_DEAN.value,
                from_stage=old_stage,
                to_stage=new_stage,
                action_name="COMMITTEE_REVIEW_RECORDED",
                actor_user_id=actor.user_id,
                actor_authority_id=actor.authority_id,
                actor_role_snapshot=actor.actor_role,
                actor_name_snapshot=actor.display_name,
                remarks=f"{payload.committee_name} ({payload.review_outcome.value}): {payload.remarks}",
                metadata_json={
                    "review_id": str(review.id),
                    "cycle": next_cycle,
                    "meeting_date": payload.meeting_date.isoformat(),
                },
            )
        )
        _audit(
            db,
            module="SAMA_PHD",
            action="COMMITTEE_REVIEW_RECORDED",
            entity_name="sama_phd_committee_reviews",
            entity_id=review.id,
            actor_user_id=actor.user_id,
            details={"candidate_id": str(cand.id), "cycle": next_cycle, "outcome": review.review_outcome},
            ip_address=audit_meta.ip_address,
            user_agent=audit_meta.user_agent,
        )
        db.commit()
        db.refresh(review)
        return review

    @classmethod
    def _ensure_committee_review_id(
        cls, db: Session, cand: PhdCandidate, actor: PhdActorContext, explicit_review_id: Optional[uuid.UUID]
    ) -> uuid.UUID:
        if explicit_review_id is not None:
            found = db.scalar(
                select(PhdCommitteeReview.id).where(
                    PhdCommitteeReview.id == explicit_review_id,
                    PhdCommitteeReview.candidate_id == cand.id,
                )
            )
            if found is None:
                raise PhdValidationError("Committee review does not belong to this candidate.")
            return found

        latest = db.scalar(
            select(PhdCommitteeReview.id)
            .where(PhdCommitteeReview.candidate_id == cand.id)
            .order_by(PhdCommitteeReview.review_cycle_number.desc())
        )
        if latest is not None:
            return latest

        baseline = PhdCommitteeReview(
            candidate_id=cand.id,
            review_cycle_number=1,
            committee_name="Pre-PhD University Scrutiny / RAC",
            meeting_date=today_ist(),
            committee_members_json=[],
            review_outcome="RECOMMENDED",
            remarks="Baseline scrutiny record logged during manual timeline entry.",
            recorded_by_user_id=actor.user_id,
        )
        db.add(baseline)
        db.flush()
        return baseline.id

    @classmethod
    def record_dean_scrutiny(
        cls,
        db: Session,
        candidate_id: uuid.UUID,
        payload: PhdDeanRecordCreate,
        actor: PhdActorContext,
        audit_meta: RequestAuditMeta,
    ) -> PhdStep1Approval:
        if not (actor.is_manager or actor.is_dean):
            raise PhdPermissionError("Only Ph.D. Managers or Deans can record Dean scrutiny entries.")

        cand = db.scalar(
            select(PhdCandidate).where(PhdCandidate.id == candidate_id).with_for_update()
        )
        if cand is None:
            raise PhdNotFoundError(f"Ph.D. candidate '{candidate_id}' not found.")

        review_id = cls._ensure_committee_review_id(db, cand, actor, payload.committee_review_id)

        # If any prior PENDING row exists, resolve/close it before inserting a new PENDING row
        # so uq_sama_phd_step1_one_pending is always respected cleanly.
        if payload.decision == PhdStep1ApprovalDecision.PENDING:
            pending_existing = db.scalar(
                select(PhdStep1Approval).where(
                    PhdStep1Approval.candidate_id == cand.id,
                    PhdStep1Approval.decision == PhdStep1ApprovalDecision.PENDING.value,
                )
            )
            if pending_existing is not None:
                raise PhdConflictError(
                    "An active PENDING Dean scrutiny record already exists for this candidate."
                )

        max_round = db.scalar(
            select(func.max(PhdStep1Approval.round_number)).where(
                PhdStep1Approval.candidate_id == cand.id
            )
        )
        next_round = int(max_round or 0) + 1
        now_ts = datetime.now(timezone.utc)

        is_decided = payload.decision != PhdStep1ApprovalDecision.PENDING
        rec = PhdStep1Approval(
            candidate_id=cand.id,
            round_number=next_round,
            committee_review_id=review_id,
            submitted_by_user_id=actor.user_id,
            submitted_by_authority_id=actor.authority_id,
            submission_remarks=payload.submission_remarks,
            decision=payload.decision.value,
            decided_by_user_id=actor.user_id if is_decided else None,
            decided_by_authority_id=actor.authority_id if is_decided else None,
            decided_by_name_snapshot=actor.display_name if is_decided else None,
            decision_remarks=payload.decision_remarks,
            decided_at=now_ts if is_decided else None,
        )
        db.add(rec)
        db.flush()

        stage_by_decision = {
            PhdStep1ApprovalDecision.PENDING.value: PhdWorkflowStage.SUBMITTED_TO_DEAN.value,
            PhdStep1ApprovalDecision.APPROVED.value: PhdWorkflowStage.DEAN_APPROVED.value,
            PhdStep1ApprovalDecision.RETURNED.value: PhdWorkflowStage.RETURNED_BY_DEAN.value,
            PhdStep1ApprovalDecision.REJECTED.value: PhdWorkflowStage.REJECTED_BY_DEAN.value,
        }
        old_stage = cand.workflow_stage
        new_stage = stage_by_decision[payload.decision.value]
        cand.workflow_stage = new_stage
        _sync_sub_statuses(cand, new_stage)
        cand.version += 1
        cand.updated_by_user_id = actor.user_id

        db.add(
            PhdCandidateStageHistory(
                candidate_id=cand.id,
                event_category=(
                    PhdStageEventCategory.STAGE_TRANSITION.value
                    if old_stage != new_stage
                    else PhdStageEventCategory.SAME_STAGE_ACTION.value
                ),
                step_domain=PhdStepDomain.STEP1_DEAN.value,
                from_stage=old_stage,
                to_stage=new_stage,
                action_name=f"DEAN_SCRUTINY_{payload.decision.value}",
                actor_user_id=actor.user_id,
                actor_authority_id=actor.authority_id,
                actor_role_snapshot=actor.actor_role,
                actor_name_snapshot=actor.display_name,
                remarks=payload.decision_remarks or payload.submission_remarks,
                metadata_json={
                    "round_number": next_round,
                    "activity_date": payload.activity_date.isoformat() if payload.activity_date else None,
                },
            )
        )
        _audit(
            db,
            module="SAMA_PHD",
            action=f"DEAN_SCRUTINY_{payload.decision.value}",
            entity_name="sama_phd_step1_approvals",
            entity_id=rec.id,
            actor_user_id=actor.user_id,
            details={"candidate_id": str(cand.id), "round_number": next_round},
            ip_address=audit_meta.ip_address,
            user_agent=audit_meta.user_agent,
        )
        db.commit()
        db.refresh(rec)
        return rec

    @classmethod
    def _ensure_step1_approval_id(
        cls, db: Session, cand: PhdCandidate, actor: PhdActorContext, explicit_id: Optional[uuid.UUID]
    ) -> uuid.UUID:
        if explicit_id is not None:
            found = db.scalar(
                select(PhdStep1Approval.id).where(
                    PhdStep1Approval.id == explicit_id,
                    PhdStep1Approval.candidate_id == cand.id,
                )
            )
            if found is None:
                raise PhdValidationError("Step 1 Dean record does not belong to this candidate.")
            return found

        latest = db.scalar(
            select(PhdStep1Approval.id)
            .where(PhdStep1Approval.candidate_id == cand.id)
            .order_by(PhdStep1Approval.round_number.desc())
        )
        if latest is not None:
            return latest

        review_id = cls._ensure_committee_review_id(db, cand, actor, None)
        baseline = PhdStep1Approval(
            candidate_id=cand.id,
            round_number=1,
            committee_review_id=review_id,
            submitted_by_user_id=actor.user_id,
            submitted_by_authority_id=actor.authority_id,
            submission_remarks="Baseline Dean clearance recorded prior to VC e-Office entry.",
            decision=PhdStep1ApprovalDecision.APPROVED.value,
            decided_by_user_id=actor.user_id,
            decided_by_authority_id=actor.authority_id,
            decided_by_name_snapshot=actor.display_name,
            decision_remarks="Recorded offline Dean approval.",
            decided_at=datetime.now(timezone.utc),
        )
        db.add(baseline)
        db.flush()
        return baseline.id

    @classmethod
    def record_vc_eoffice(
        cls,
        db: Session,
        candidate_id: uuid.UUID,
        payload: PhdVcEofficeRecordCreate,
        actor: PhdActorContext,
        audit_meta: RequestAuditMeta,
    ) -> PhdVcEofficeRecord:
        if not (actor.is_manager or actor.is_dean):
            raise PhdPermissionError("Only Ph.D. Managers or Deans can record VC e-Office file entries.")

        if payload.vc_status == PhdVcEofficeStatus.VC_APPROVED and payload.proof_document_id is None:
            raise PhdValidationError(
                "A proof document is required when recording VC_APPROVED in VC e-Office."
            )
        if payload.vc_status != PhdVcEofficeStatus.VC_EOFFICE_PENDING and payload.vc_decision_date is None:
            raise PhdValidationError(
                "vc_decision_date is required when recording a completed VC e-Office decision."
            )

        cand = db.scalar(
            select(PhdCandidate).where(PhdCandidate.id == candidate_id).with_for_update()
        )
        if cand is None:
            raise PhdNotFoundError(f"Ph.D. candidate '{candidate_id}' not found.")

        _validate_candidate_doc(db, cand.id, payload.proof_document_id)
        step1_id = cls._ensure_step1_approval_id(db, cand, actor, payload.step1_approval_id)

        # Flip prior current e-Office round to False before inserting new current round
        prev_current = db.scalar(
            select(PhdVcEofficeRecord).where(
                PhdVcEofficeRecord.candidate_id == cand.id,
                PhdVcEofficeRecord.is_current.is_(True),
            )
        )
        if prev_current is not None:
            prev_current.is_current = False
            db.flush()

        max_round = db.scalar(
            select(func.max(PhdVcEofficeRecord.eoffice_round_number)).where(
                PhdVcEofficeRecord.candidate_id == cand.id
            )
        )
        next_round = int(max_round or 0) + 1
        now_ts = datetime.now(timezone.utc)
        is_decided = payload.vc_status != PhdVcEofficeStatus.VC_EOFFICE_PENDING

        rec = PhdVcEofficeRecord(
            candidate_id=cand.id,
            eoffice_round_number=next_round,
            is_current=True,
            step1_approval_id=step1_id,
            eoffice_file_number=payload.eoffice_file_number,
            sent_to_vc_date=payload.sent_to_vc_date,
            initiation_remarks=payload.initiation_remarks,
            initiated_by_user_id=actor.user_id,
            initiated_by_role_snapshot=actor.actor_role,
            initiated_by_name_snapshot=actor.display_name,
            vc_status=payload.vc_status.value,
            vc_decision_date=payload.vc_decision_date if is_decided else None,
            decision_remarks=payload.decision_remarks if is_decided else None,
            proof_document_id=payload.proof_document_id,
            decided_recorded_by_user_id=actor.user_id if is_decided else None,
            decided_recorded_by_role_snapshot=actor.actor_role if is_decided else None,
            decided_recorded_by_name_snapshot=actor.display_name if is_decided else None,
            decided_recorded_at=now_ts if is_decided else None,
        )
        db.add(rec)
        db.flush()

        old_stage = cand.workflow_stage
        new_stage = payload.vc_status.value
        cand.workflow_stage = new_stage
        _sync_sub_statuses(cand, new_stage)
        cand.version += 1
        cand.updated_by_user_id = actor.user_id

        db.add(
            PhdCandidateStageHistory(
                candidate_id=cand.id,
                event_category=(
                    PhdStageEventCategory.STAGE_TRANSITION.value
                    if old_stage != new_stage
                    else PhdStageEventCategory.SAME_STAGE_ACTION.value
                ),
                step_domain=PhdStepDomain.STEP1_VC_EOFFICE.value,
                from_stage=old_stage,
                to_stage=new_stage,
                action_name=f"VC_EOFFICE_{payload.vc_status.value}",
                actor_user_id=actor.user_id,
                actor_authority_id=actor.authority_id,
                actor_role_snapshot=actor.actor_role,
                actor_name_snapshot=actor.display_name,
                remarks=payload.decision_remarks or payload.initiation_remarks,
                metadata_json={
                    "eoffice_round_number": next_round,
                    "eoffice_file_number": payload.eoffice_file_number,
                    "sent_to_vc_date": payload.sent_to_vc_date.isoformat(),
                },
            )
        )
        _audit(
            db,
            module="SAMA_PHD",
            action=f"VC_EOFFICE_{payload.vc_status.value}",
            entity_name="sama_phd_vc_eoffice_records",
            entity_id=rec.id,
            actor_user_id=actor.user_id,
            details={"candidate_id": str(cand.id), "round": next_round, "file_no": payload.eoffice_file_number},
            ip_address=audit_meta.ip_address,
            user_agent=audit_meta.user_agent,
        )
        db.commit()
        db.refresh(rec)
        return rec

    @staticmethod
    def update_vc_eoffice_outcome(
        db: Session,
        candidate_id: uuid.UUID,
        round_id: uuid.UUID,
        payload: PhdVcEofficeOutcomeUpdate,
        actor: PhdActorContext,
        audit_meta: RequestAuditMeta,
    ) -> PhdVcEofficeRecord:
        if not (actor.is_manager or actor.is_dean):
            raise PhdPermissionError("Only Ph.D. Managers or Deans can record VC e-Office outcomes.")
        if payload.vc_status == PhdVcEofficeStatus.VC_EOFFICE_PENDING:
            raise PhdValidationError("Outcome must be VC_APPROVED, VC_RETURNED, or VC_REJECTED.")
        if payload.vc_status == PhdVcEofficeStatus.VC_APPROVED and payload.proof_document_id is None:
            raise PhdValidationError(
                "A proof document is required when recording VC_APPROVED in VC e-Office."
            )

        cand = db.scalar(
            select(PhdCandidate).where(PhdCandidate.id == candidate_id).with_for_update()
        )
        if cand is None:
            raise PhdNotFoundError(f"Ph.D. candidate '{candidate_id}' not found.")

        rec = db.scalar(
            select(PhdVcEofficeRecord).where(
                PhdVcEofficeRecord.id == round_id,
                PhdVcEofficeRecord.candidate_id == cand.id,
            )
        )
        if rec is None:
            raise PhdNotFoundError(f"VC e-Office round '{round_id}' not found for candidate.")
        if rec.vc_status != PhdVcEofficeStatus.VC_EOFFICE_PENDING.value:
            raise PhdConflictError(
                f"VC e-Office round #{rec.eoffice_round_number} already recorded final status '{rec.vc_status}'. Record a new round if returned."
            )

        _validate_candidate_doc(db, cand.id, payload.proof_document_id)

        now_ts = datetime.now(timezone.utc)
        rec.vc_status = payload.vc_status.value
        rec.vc_decision_date = payload.vc_decision_date
        rec.decision_remarks = payload.decision_remarks
        rec.proof_document_id = payload.proof_document_id
        rec.decided_recorded_by_user_id = actor.user_id
        rec.decided_recorded_by_role_snapshot = actor.actor_role
        rec.decided_recorded_by_name_snapshot = actor.display_name
        rec.decided_recorded_at = now_ts

        old_stage = cand.workflow_stage
        new_stage = payload.vc_status.value
        cand.workflow_stage = new_stage
        _sync_sub_statuses(cand, new_stage)
        cand.version += 1
        cand.updated_by_user_id = actor.user_id

        db.add(
            PhdCandidateStageHistory(
                candidate_id=cand.id,
                event_category=(
                    PhdStageEventCategory.STAGE_TRANSITION.value
                    if old_stage != new_stage
                    else PhdStageEventCategory.SAME_STAGE_ACTION.value
                ),
                step_domain=PhdStepDomain.STEP1_VC_EOFFICE.value,
                from_stage=old_stage,
                to_stage=new_stage,
                action_name=f"VC_EOFFICE_{payload.vc_status.value}",
                actor_user_id=actor.user_id,
                actor_authority_id=actor.authority_id,
                actor_role_snapshot=actor.actor_role,
                actor_name_snapshot=actor.display_name,
                remarks=payload.decision_remarks,
                metadata_json={
                    "eoffice_round_number": rec.eoffice_round_number,
                    "eoffice_file_number": rec.eoffice_file_number,
                    "vc_decision_date": payload.vc_decision_date.isoformat(),
                },
            )
        )
        _audit(
            db,
            module="SAMA_PHD",
            action=f"VC_EOFFICE_{payload.vc_status.value}",
            entity_name="sama_phd_vc_eoffice_records",
            entity_id=rec.id,
            actor_user_id=actor.user_id,
            details={"candidate_id": str(cand.id), "round": rec.eoffice_round_number},
            ip_address=audit_meta.ip_address,
            user_agent=audit_meta.user_agent,
        )
        db.commit()
        db.refresh(rec)
        return rec


class PhdExpertTrackingService:
    """Service for Thesis Dispatch, independent 3-expert tracking, report updates, and VIVA recording."""

    @classmethod
    def _upsert_slot_internal(
        cls,
        db: Session,
        cand: PhdCandidate,
        exp: PhdExpertAssignmentCreate,
        actor: PhdActorContext,
    ) -> PhdExpertAssignment:
        _validate_candidate_doc(db, cand.id, exp.dispatch_document_id)

        current_asgn = db.scalar(
            select(PhdExpertAssignment).where(
                PhdExpertAssignment.candidate_id == cand.id,
                PhdExpertAssignment.slot_number == exp.slot_number,
                PhdExpertAssignment.is_current.is_(True),
            )
        )
        now_ts = datetime.now(timezone.utc)
        next_seq = 1
        if current_asgn is not None:
            next_seq = current_asgn.assignment_sequence + 1
            current_asgn.is_current = False
            current_asgn.replaced_at = now_ts
            current_asgn.replaced_by_user_id = actor.user_id
            current_asgn.replacement_reason = (
                exp.replacement_reason or f"Expert replaced in slot {exp.slot_number}"
            )
            prev_eval = db.scalar(
                select(PhdExpertEvaluation).where(
                    PhdExpertEvaluation.expert_assignment_id == current_asgn.id
                )
            )
            if prev_eval is not None and prev_eval.report_status != PhdEvaluationReportStatus.RECEIVED.value:
                prev_eval.report_status = PhdEvaluationReportStatus.SUPERSEDED_BY_REPLACEMENT.value
                prev_eval.superseded_at = now_ts
            db.flush()

        new_asgn = PhdExpertAssignment(
            candidate_id=cand.id,
            slot_number=exp.slot_number,
            assignment_sequence=next_seq,
            is_current=True,
            expert_name=exp.expert_name,
            expert_designation=exp.expert_designation,
            expert_institution=exp.expert_institution,
            expert_email=str(exp.expert_email),
            expert_phone=exp.expert_phone,
            expert_specialization=exp.expert_specialization,
            expert_category=exp.expert_category,
            dispatch_date=exp.dispatch_date,
            dispatch_reference=exp.dispatch_reference,
            dispatch_document_id=exp.dispatch_document_id,
            assigned_by_user_id=actor.user_id,
        )
        db.add(new_asgn)
        db.flush()

        if current_asgn is not None:
            current_asgn.replaced_by_assignment_id = new_asgn.id

        new_eval = PhdExpertEvaluation(
            candidate_id=cand.id,
            expert_assignment_id=new_asgn.id,
            report_status=PhdEvaluationReportStatus.PENDING.value,
            report_version=0,
        )
        db.add(new_eval)
        db.flush()
        return new_asgn

    @classmethod
    def _sync_report_readiness_stage(cls, db: Session, cand: PhdCandidate) -> Tuple[str, str]:
        """Auto-syncs REPORTS_PENDING <-> READY_FOR_VIVA from 3 active slot report statuses."""
        old_stage = cand.workflow_stage
        if old_stage in {PhdWorkflowStage.CLOSED.value, PhdWorkflowStage.CANCELLED.value}:
            return old_stage, old_stage

        active_evals = list(
            db.scalars(
                select(PhdExpertEvaluation)
                .join(
                    PhdExpertAssignment,
                    PhdExpertEvaluation.expert_assignment_id == PhdExpertAssignment.id,
                )
                .where(
                    PhdExpertAssignment.candidate_id == cand.id,
                    PhdExpertAssignment.is_current.is_(True),
                )
            ).all()
        )
        received_cnt = sum(
            1 for ev in active_evals if ev.report_status == PhdEvaluationReportStatus.RECEIVED.value
        )
        if len(active_evals) == 3 and received_cnt == 3:
            cand.workflow_stage = PhdWorkflowStage.READY_FOR_VIVA.value
            cand.step2_status = PhdStep2Status.READY_FOR_VIVA.value
        elif cand.thesis_sent_date is not None or len(active_evals) > 0:
            cand.workflow_stage = PhdWorkflowStage.REPORTS_PENDING.value
            cand.step2_status = PhdStep2Status.REPORTS_IN_PROGRESS.value
        return old_stage, cand.workflow_stage

    @classmethod
    def record_thesis_dispatch(
        cls,
        db: Session,
        candidate_id: uuid.UUID,
        payload: PhdThesisDispatchCreate,
        actor: PhdActorContext,
        audit_meta: RequestAuditMeta,
    ) -> PhdCandidate:
        if not actor.is_manager:
            raise PhdPermissionError("Only Ph.D. Managers can record thesis dispatch details.")

        cand = db.scalar(
            select(PhdCandidate).where(PhdCandidate.id == candidate_id).with_for_update()
        )
        if cand is None:
            raise PhdNotFoundError(f"Ph.D. candidate '{candidate_id}' not found.")
        if cand.workflow_stage == PhdWorkflowStage.CANCELLED.value:
            raise PhdStageGuardError("Cannot record thesis dispatch on a CANCELLED candidate.")

        _validate_candidate_doc(db, cand.id, payload.thesis_dispatch_document_id)

        slots_seen = [e.slot_number for e in payload.experts]
        if len(slots_seen) != len(set(slots_seen)):
            raise PhdValidationError("Duplicate slot_number supplied in dispatch experts list.")

        cand.thesis_sent_date = payload.thesis_sent_date
        cand.thesis_dispatch_reference = payload.thesis_dispatch_reference
        cand.thesis_dispatch_remarks = payload.thesis_dispatch_remarks
        cand.thesis_dispatch_document_id = payload.thesis_dispatch_document_id

        for exp in payload.experts:
            cls._upsert_slot_internal(db, cand, exp, actor)

        old_stage, new_stage = cls._sync_report_readiness_stage(db, cand)
        cand.version += 1
        cand.updated_by_user_id = actor.user_id

        db.add(
            PhdCandidateStageHistory(
                candidate_id=cand.id,
                event_category=(
                    PhdStageEventCategory.STAGE_TRANSITION.value
                    if old_stage != new_stage
                    else PhdStageEventCategory.SAME_STAGE_ACTION.value
                ),
                step_domain=PhdStepDomain.STEP2_DISPATCH.value,
                from_stage=old_stage,
                to_stage=new_stage,
                action_name="STEP2_THESIS_DISPATCHED",
                actor_user_id=actor.user_id,
                actor_authority_id=actor.authority_id,
                actor_role_snapshot=actor.actor_role,
                actor_name_snapshot=actor.display_name,
                remarks=payload.thesis_dispatch_remarks or f"Thesis dispatched on {payload.thesis_sent_date}.",
                metadata_json={
                    "thesis_sent_date": payload.thesis_sent_date.isoformat(),
                    "dispatch_reference": payload.thesis_dispatch_reference,
                    "experts_recorded": len(payload.experts),
                },
            )
        )
        _audit(
            db,
            module="SAMA_PHD",
            action="STEP2_THESIS_DISPATCHED",
            entity_name="sama_phd_candidates",
            entity_id=cand.id,
            actor_user_id=actor.user_id,
            details={"thesis_sent_date": payload.thesis_sent_date.isoformat(), "slots": slots_seen},
            ip_address=audit_meta.ip_address,
            user_agent=audit_meta.user_agent,
        )
        db.commit()
        db.refresh(cand)
        return cand

    @classmethod
    def assign_or_replace_expert(
        cls,
        db: Session,
        candidate_id: uuid.UUID,
        payload: PhdExpertAssignmentCreate,
        actor: PhdActorContext,
        audit_meta: RequestAuditMeta,
    ) -> PhdExpertAssignment:
        if not actor.is_manager:
            raise PhdPermissionError("Only Ph.D. Managers can assign or replace external experts.")

        cand = db.scalar(
            select(PhdCandidate).where(PhdCandidate.id == candidate_id).with_for_update()
        )
        if cand is None:
            raise PhdNotFoundError(f"Ph.D. candidate '{candidate_id}' not found.")
        if cand.workflow_stage in {PhdWorkflowStage.CLOSED.value, PhdWorkflowStage.CANCELLED.value}:
            raise PhdStageGuardError(f"Cannot modify expert panel in stage '{cand.workflow_stage}'.")

        new_asgn = cls._upsert_slot_internal(db, cand, payload, actor)
        old_stage, new_stage = cls._sync_report_readiness_stage(db, cand)
        cand.version += 1
        cand.updated_by_user_id = actor.user_id

        action_name = "EXPERT_ASSIGNED" if new_asgn.assignment_sequence == 1 else "EXPERT_REPLACED"
        db.add(
            PhdCandidateStageHistory(
                candidate_id=cand.id,
                event_category=(
                    PhdStageEventCategory.STAGE_TRANSITION.value
                    if old_stage != new_stage
                    else PhdStageEventCategory.ADMINISTRATIVE_LOG.value
                ),
                step_domain=PhdStepDomain.STEP2_EXPERT.value,
                from_stage=old_stage,
                to_stage=new_stage,
                action_name=action_name,
                actor_user_id=actor.user_id,
                actor_authority_id=actor.authority_id,
                actor_role_snapshot=actor.actor_role,
                actor_name_snapshot=actor.display_name,
                remarks=payload.replacement_reason
                or f"Slot {payload.slot_number} assigned to {payload.expert_name} ({payload.expert_institution}).",
                metadata_json={
                    "slot_number": payload.slot_number,
                    "sequence": new_asgn.assignment_sequence,
                    "expert_name": new_asgn.expert_name,
                },
            )
        )
        _audit(
            db,
            module="SAMA_PHD",
            action=action_name,
            entity_name="sama_phd_expert_assignments",
            entity_id=new_asgn.id,
            actor_user_id=actor.user_id,
            details={"candidate_id": str(cand.id), "slot": payload.slot_number, "seq": new_asgn.assignment_sequence},
            ip_address=audit_meta.ip_address,
            user_agent=audit_meta.user_agent,
        )
        db.commit()
        db.refresh(new_asgn)
        return new_asgn

    @classmethod
    def update_expert_report(
        cls,
        db: Session,
        candidate_id: uuid.UUID,
        assignment_id: uuid.UUID,
        payload: PhdExpertReportUpdate,
        actor: PhdActorContext,
        audit_meta: RequestAuditMeta,
    ) -> PhdExpertEvaluation:
        if not actor.is_manager:
            raise PhdPermissionError("Only Ph.D. Managers can update expert evaluation reports.")

        cand = db.scalar(
            select(PhdCandidate).where(PhdCandidate.id == candidate_id).with_for_update()
        )
        if cand is None:
            raise PhdNotFoundError(f"Ph.D. candidate '{candidate_id}' not found.")
        if cand.workflow_stage == PhdWorkflowStage.CANCELLED.value:
            raise PhdStageGuardError("Cannot update reports on a CANCELLED candidate.")

        asgn = db.scalar(
            select(PhdExpertAssignment).where(
                PhdExpertAssignment.id == assignment_id,
                PhdExpertAssignment.candidate_id == cand.id,
            )
        )
        if asgn is None:
            raise PhdNotFoundError(f"Expert assignment '{assignment_id}' not found for candidate.")

        ev = db.scalar(
            select(PhdExpertEvaluation).where(
                PhdExpertEvaluation.expert_assignment_id == asgn.id,
                PhdExpertEvaluation.candidate_id == cand.id,
            )
        )
        if ev is None:
            ev = PhdExpertEvaluation(
                candidate_id=cand.id,
                expert_assignment_id=asgn.id,
                report_status=PhdEvaluationReportStatus.PENDING.value,
                report_version=0,
            )
            db.add(ev)
            db.flush()

        _validate_candidate_doc(db, cand.id, payload.report_document_id)
        _validate_candidate_doc(db, cand.id, payload.late_report_document_id)

        now_ts = datetime.now(timezone.utc)
        # Replaced historical expert late report update
        if not asgn.is_current:
            if payload.late_report_received_date or payload.late_report_document_id or payload.late_report_remarks:
                ev.late_report_received_date = payload.late_report_received_date or ev.late_report_received_date
                ev.late_report_document_id = payload.late_report_document_id or ev.late_report_document_id
                ev.late_report_remarks = payload.late_report_remarks or payload.remarks or ev.late_report_remarks
                ev.late_report_recorded_by_user_id = actor.user_id
                ev.late_report_recorded_at = now_ts
                act = "LATE_EXPERT_REPORT_RECORDED"
            else:
                raise PhdValidationError(
                    "Provide late_report_received_date, late_report_document_id, or late_report_remarks for a replaced expert."
                )
        else:
            if payload.report_status == PhdEvaluationReportStatus.RECEIVED and payload.report_received_date is None:
                raise PhdValidationError("report_received_date is required when marking report_status as RECEIVED.")

            ev.report_status = payload.report_status.value
            if payload.report_status == PhdEvaluationReportStatus.RECEIVED:
                if ev.first_report_received_date is None:
                    ev.first_report_received_date = payload.report_received_date
                ev.report_received_date = payload.report_received_date
                ev.report_version = max(1, (ev.report_version or 0) + 1)
                ev.recommendation = payload.recommendation.value if payload.recommendation else ev.recommendation
                ev.remarks = payload.remarks if payload.remarks is not None else ev.remarks
                ev.last_correction_reason = payload.correction_reason or ev.last_correction_reason
                ev.report_document_id = payload.report_document_id or ev.report_document_id
                ev.recorded_by_user_id = actor.user_id
                ev.recorded_at = now_ts
                act = "EXPERT_REPORT_RECEIVED"
            else:
                ev.report_received_date = None
                ev.recommendation = None
                ev.remarks = payload.remarks
                ev.last_correction_reason = payload.correction_reason
                act = "EXPERT_REPORT_RESET_PENDING"

        old_stage, new_stage = cls._sync_report_readiness_stage(db, cand)
        cand.version += 1
        cand.updated_by_user_id = actor.user_id

        db.add(
            PhdCandidateStageHistory(
                candidate_id=cand.id,
                event_category=(
                    PhdStageEventCategory.STAGE_TRANSITION.value
                    if old_stage != new_stage
                    else PhdStageEventCategory.SAME_STAGE_ACTION.value
                ),
                step_domain=PhdStepDomain.STEP2_REPORT.value,
                from_stage=old_stage,
                to_stage=new_stage,
                action_name=act,
                actor_user_id=actor.user_id,
                actor_authority_id=actor.authority_id,
                actor_role_snapshot=actor.actor_role,
                actor_name_snapshot=actor.display_name,
                remarks=payload.remarks or f"Slot {asgn.slot_number} ({asgn.expert_name}): {ev.report_status}",
                metadata_json={
                    "slot_number": asgn.slot_number,
                    "expert_assignment_id": str(asgn.id),
                    "report_status": ev.report_status,
                },
            )
        )
        _audit(
            db,
            module="SAMA_PHD",
            action=act,
            entity_name="sama_phd_expert_evaluations",
            entity_id=ev.id,
            actor_user_id=actor.user_id,
            details={"candidate_id": str(cand.id), "slot": asgn.slot_number, "status": ev.report_status},
            ip_address=audit_meta.ip_address,
            user_agent=audit_meta.user_agent,
        )
        db.commit()
        db.refresh(ev)
        return ev

    @staticmethod
    def record_viva(
        db: Session,
        candidate_id: uuid.UUID,
        payload: PhdVivaRecordCreate,
        actor: PhdActorContext,
        audit_meta: RequestAuditMeta,
    ) -> PhdVivaSchedule:
        if not actor.is_manager:
            raise PhdPermissionError("Only Ph.D. Managers can record VIVA scheduling details.")

        cand = db.scalar(
            select(PhdCandidate).where(PhdCandidate.id == candidate_id).with_for_update()
        )
        if cand is None:
            raise PhdNotFoundError(f"Ph.D. candidate '{candidate_id}' not found.")
        if cand.workflow_stage == PhdWorkflowStage.CANCELLED.value:
            raise PhdStageGuardError("Cannot record VIVA scheduling on a CANCELLED candidate.")

        _validate_candidate_doc(db, cand.id, payload.supporting_document_id)

        active_asgns = list(
            db.scalars(
                select(PhdExpertAssignment).where(
                    PhdExpertAssignment.candidate_id == cand.id,
                    PhdExpertAssignment.is_current.is_(True),
                )
            ).all()
        )
        active_ids = {a.id for a in active_asgns}
        if payload.selected_expert_assignment_id not in active_ids:
            raise PhdValidationError(
                "Selected expert must be one of the candidate's current external experts."
            )

        active_evals = list(
            db.scalars(
                select(PhdExpertEvaluation).where(
                    PhdExpertEvaluation.candidate_id == cand.id,
                    PhdExpertEvaluation.expert_assignment_id.in_(active_ids),
                )
            ).all()
        )
        if len(active_asgns) < 3 or sum(
            1 for ev in active_evals if ev.report_status == PhdEvaluationReportStatus.RECEIVED.value
        ) < 3:
            raise PhdStageGuardError(
                "All 3 current external expert reports must be marked RECEIVED before recording VIVA."
            )

        selected_expert = next(a for a in active_asgns if a.id == payload.selected_expert_assignment_id)

        prev_current = db.scalar(
            select(PhdVivaSchedule).where(
                PhdVivaSchedule.candidate_id == cand.id,
                PhdVivaSchedule.is_current.is_(True),
            )
        )
        next_seq = 1
        prev_id: Optional[uuid.UUID] = None
        if prev_current is not None:
            if not payload.change_reason:
                raise PhdValidationError(
                    "change_reason is required when recording an updated/rescheduled VIVA date."
                )
            next_seq = prev_current.reschedule_sequence + 1
            prev_id = prev_current.id
            prev_current.is_current = False
            db.flush()

        sched = PhdVivaSchedule(
            candidate_id=cand.id,
            reschedule_sequence=next_seq,
            is_current=True,
            previous_schedule_id=prev_id,
            selected_expert_assignment_id=selected_expert.id,
            selected_expert_name_snapshot=selected_expert.expert_name,
            selected_expert_institution_snapshot=selected_expert.expert_institution,
            viva_date=payload.viva_date,
            viva_venue_or_mode=payload.viva_venue_or_mode,
            remarks=payload.remarks,
            change_reason=payload.change_reason if next_seq > 1 else None,
            supporting_document_id=payload.supporting_document_id,
            all_three_reports_verified=True,
            scheduled_by_user_id=actor.user_id,
            scheduled_by_role_snapshot=actor.actor_role,
        )
        db.add(sched)
        db.flush()

        old_stage = cand.workflow_stage
        cand.workflow_stage = PhdWorkflowStage.CLOSED.value
        cand.step2_status = PhdStep2Status.VIVA_SCHEDULED.value
        if cand.closed_at is None:
            cand.closed_at = datetime.now(timezone.utc)
            cand.closed_by_user_id = actor.user_id
        if cand.supervisor_id:
            from app.modules.sama_veda.phd.services.superannuation_policy import sync_faculty_category

            sync_faculty_category(
                db,
                cand.supervisor_id,
                promote_if_active=False,
                demote_if_zero=True,
                actor_user_id=actor.user_id,
                reason="Ph.D. candidate closed via VIVA scheduling",
            )
        cand.version += 1
        cand.updated_by_user_id = actor.user_id

        action_name = "VIVA_SCHEDULED" if next_seq == 1 else "VIVA_RESCHEDULED"
        db.add(
            PhdCandidateStageHistory(
                candidate_id=cand.id,
                event_category=(
                    PhdStageEventCategory.STAGE_TRANSITION.value
                    if old_stage != PhdWorkflowStage.CLOSED.value
                    else PhdStageEventCategory.SAME_STAGE_ACTION.value
                ),
                step_domain=PhdStepDomain.VIVA_CLOSURE.value,
                from_stage=old_stage,
                to_stage=PhdWorkflowStage.CLOSED.value,
                action_name=action_name,
                actor_user_id=actor.user_id,
                actor_authority_id=actor.authority_id,
                actor_role_snapshot=actor.actor_role,
                actor_name_snapshot=actor.display_name,
                remarks=payload.change_reason or payload.remarks or f"VIVA recorded for {payload.viva_date}.",
                metadata_json={
                    "viva_schedule_id": str(sched.id),
                    "reschedule_sequence": next_seq,
                    "viva_date": payload.viva_date.isoformat(),
                    "selected_expert": selected_expert.expert_name,
                },
            )
        )
        _audit(
            db,
            module="SAMA_PHD",
            action=action_name,
            entity_name="sama_phd_viva_schedules",
            entity_id=sched.id,
            actor_user_id=actor.user_id,
            details={"candidate_id": str(cand.id), "viva_date": payload.viva_date.isoformat()},
            ip_address=audit_meta.ip_address,
            user_agent=audit_meta.user_agent,
        )
        db.commit()
        db.refresh(sched)
        return sched


class PhdInformationSharingService:
    """Service for authority instructions (Dean <-> Assistant Dean) and Manager timeline notes."""

    @staticmethod
    def _notify_instruction_awareness(
        db: Session,
        *,
        event_type: str,
        recipient_user_ids: List[uuid.UUID],
        candidate: PhdCandidate,
        directive: PhdDirective,
        actor_name: str,
    ) -> None:
        if not recipient_user_ids:
            return
        try:
            from app.schemas.notification import NotificationEventPayload
            from app.services.notifications.engine import engine as notification_engine

            notification_engine.process_event(
                db,
                NotificationEventPayload(
                    event_id=f"samiksha-phd-{directive.id}-{uuid.uuid4().hex[:8]}",
                    source_pillar="SAMIKSHA_PHD",
                    event_type=event_type,
                    entity_type="phd_candidate",
                    entity_id=str(candidate.id),
                    recipient_user_ids=recipient_user_ids,
                    metadata={
                        "case_code": candidate.case_code,
                        "candidate_name": candidate.candidate_name,
                        "directive_code": directive.directive_code,
                        "subject_title": directive.subject_title,
                        "actor_name": actor_name,
                        "candidate_id": str(candidate.id),
                    },
                ),
            )
        except Exception:
            # Post-commit awareness notifications must never roll back or break record keeping
            pass

    @classmethod
    def issue_instruction(
        cls,
        db: Session,
        candidate_id: uuid.UUID,
        payload: PhdInstructionCreate,
        actor: PhdActorContext,
        audit_meta: RequestAuditMeta,
    ) -> PhdDirective:
        if not actor.is_dean or actor.authority_id is None:
            raise PhdPermissionError("Only Deans can record formal Ph.D. authority instructions.")

        cand = db.scalar(select(PhdCandidate).where(PhdCandidate.id == candidate_id))
        if cand is None:
            raise PhdNotFoundError(f"Ph.D. candidate '{candidate_id}' not found.")

        _validate_candidate_doc(db, cand.id, payload.attachment_document_id)
        routing = PhdRoutingAdapter.resolve_subject_routing(db, cand.subject_id)

        dir_code = f"PHD-INS-{now_ist().year}-{uuid.uuid4().hex[:8].upper()}"
        directive = PhdDirective(
            directive_code=dir_code,
            candidate_id=cand.id,
            subject_title=payload.subject_title,
            priority=payload.priority.value,
            status=PhdDirectiveStatus.OPEN.value,
            initiated_by_user_id=actor.user_id,
            initiated_by_authority_id=actor.authority_id,
            initiated_by_name_snapshot=actor.display_name,
            target_authority_id_snapshot=routing.assistant_dean_authority_id,
            target_name_snapshot=routing.assistant_dean_name,
        )
        db.add(directive)
        db.flush()

        msg = PhdDirectiveMessage(
            candidate_id=cand.id,
            directive_id=directive.id,
            sequence_no=1,
            message_type=PhdDirectiveMessageType.DIRECTIVE_ISSUED.value,
            sender_user_id=actor.user_id,
            sender_authority_id=actor.authority_id,
            sender_role_snapshot="DEAN",
            sender_name_snapshot=actor.display_name,
            body=payload.body,
            attachment_document_id=payload.attachment_document_id,
        )
        db.add(msg)

        db.add(
            PhdCandidateStageHistory(
                candidate_id=cand.id,
                event_category=PhdStageEventCategory.ADMINISTRATIVE_LOG.value,
                step_domain=PhdStepDomain.ONBOARDING.value,
                from_stage=cand.workflow_stage,
                to_stage=cand.workflow_stage,
                action_name="DEAN_INSTRUCTION_RECORDED",
                actor_user_id=actor.user_id,
                actor_authority_id=actor.authority_id,
                actor_role_snapshot=actor.actor_role,
                actor_name_snapshot=actor.display_name,
                remarks=f"{payload.subject_title}: {payload.body}",
                metadata_json={"directive_id": str(directive.id), "directive_code": dir_code},
            )
        )
        _audit(
            db,
            module="SAMA_PHD",
            action="DEAN_INSTRUCTION_RECORDED",
            entity_name="sama_phd_directives",
            entity_id=directive.id,
            actor_user_id=actor.user_id,
            details={"candidate_id": str(cand.id), "directive_code": dir_code},
            ip_address=audit_meta.ip_address,
            user_agent=audit_meta.user_agent,
        )
        db.commit()

        # Reload with messages before best-effort post-commit notification
        reloaded = db.scalar(
            select(PhdDirective)
            .options(selectinload(PhdDirective.messages))
            .where(PhdDirective.id == directive.id)
        )
        if routing.is_routable and routing.assistant_dean_user_id:
            cls._notify_instruction_awareness(
                db,
                event_type="phd.instruction_posted",
                recipient_user_ids=[routing.assistant_dean_user_id],
                candidate=cand,
                directive=reloaded or directive,
                actor_name=actor.display_name,
            )
        return reloaded or directive

    @classmethod
    def add_instruction_reply(
        cls,
        db: Session,
        instruction_id: uuid.UUID,
        payload: PhdInstructionReplyCreate,
        actor: PhdActorContext,
        audit_meta: RequestAuditMeta,
    ) -> PhdDirective:
        if not (actor.is_dean or actor.is_assistant_dean) or actor.authority_id is None:
            raise PhdPermissionError(
                "Only Deans and cluster-assigned Assistant Deans can record replies on formal instructions."
            )

        directive = db.scalar(
            select(PhdDirective).where(PhdDirective.id == instruction_id).with_for_update()
        )
        if directive is None:
            raise PhdNotFoundError(f"Instruction thread '{instruction_id}' not found.")

        cand = db.scalar(select(PhdCandidate).where(PhdCandidate.id == directive.candidate_id))
        if cand is None:
            raise PhdNotFoundError("Parent Ph.D. candidate not found.")

        assert_candidate_scope(actor, cand, db)
        _validate_candidate_doc(db, cand.id, payload.attachment_document_id)

        max_seq = db.scalar(
            select(func.max(PhdDirectiveMessage.sequence_no)).where(
                PhdDirectiveMessage.directive_id == directive.id
            )
        )
        next_seq = int(max_seq or 0) + 1
        now_ts = datetime.now(timezone.utc)

        if actor.is_assistant_dean:
            msg_type = PhdDirectiveMessageType.ASSISTANT_DEAN_RESPONSE.value
            sender_role = "ASSISTANT_DEAN"
            if directive.status != PhdDirectiveStatus.CLOSED.value:
                directive.status = PhdDirectiveStatus.RESPONDED.value
        else:
            sender_role = "DEAN"
            if payload.status_update == PhdDirectiveStatus.CLOSED:
                msg_type = PhdDirectiveMessageType.DIRECTIVE_CLOSED.value
                directive.status = PhdDirectiveStatus.CLOSED.value
                directive.closed_at = now_ts
                directive.closed_by_user_id = actor.user_id
                directive.closure_remarks = payload.body
            else:
                msg_type = PhdDirectiveMessageType.DEAN_FOLLOWUP.value
                if payload.status_update is not None:
                    directive.status = payload.status_update.value
                elif directive.status == PhdDirectiveStatus.CLOSED.value:
                    directive.status = PhdDirectiveStatus.UNDER_REVIEW.value

        directive.last_activity_at = now_ts

        msg = PhdDirectiveMessage(
            candidate_id=cand.id,
            directive_id=directive.id,
            sequence_no=next_seq,
            message_type=msg_type,
            sender_user_id=actor.user_id,
            sender_authority_id=actor.authority_id,
            sender_role_snapshot=sender_role,
            sender_name_snapshot=actor.display_name,
            body=payload.body,
            attachment_document_id=payload.attachment_document_id,
        )
        db.add(msg)

        _audit(
            db,
            module="SAMA_PHD",
            action=msg_type,
            entity_name="sama_phd_directive_messages",
            entity_id=directive.id,
            actor_user_id=actor.user_id,
            details={"directive_code": directive.directive_code, "sequence_no": next_seq},
            ip_address=audit_meta.ip_address,
            user_agent=audit_meta.user_agent,
        )
        db.commit()

        reloaded = db.scalar(
            select(PhdDirective)
            .options(selectinload(PhdDirective.messages))
            .where(PhdDirective.id == directive.id)
        )
        if actor.is_assistant_dean:
            deans = PhdRoutingAdapter.resolve_active_deans(db)
            cls._notify_instruction_awareness(
                db,
                event_type="phd.instruction_responded",
                recipient_user_ids=[d.vyasa_user_id for d in deans if d.vyasa_user_id],
                candidate=cand,
                directive=reloaded or directive,
                actor_name=actor.display_name,
            )
        return reloaded or directive

    @staticmethod
    def record_manager_note(
        db: Session,
        candidate_id: uuid.UUID,
        payload: PhdManagerNoteCreate,
        actor: PhdActorContext,
        audit_meta: RequestAuditMeta,
    ) -> PhdCandidateStageHistory:
        if not actor.is_manager:
            raise PhdPermissionError("Only Ph.D. Managers can record manager process notes.")

        cand = db.scalar(select(PhdCandidate).where(PhdCandidate.id == candidate_id))
        if cand is None:
            raise PhdNotFoundError(f"Ph.D. candidate '{candidate_id}' not found.")

        _validate_candidate_doc(db, cand.id, payload.supporting_document_id)

        entry = PhdCandidateStageHistory(
            candidate_id=cand.id,
            event_category=PhdStageEventCategory.ADMINISTRATIVE_LOG.value,
            step_domain=_step_domain_for_stage(cand.workflow_stage),
            from_stage=cand.workflow_stage,
            to_stage=cand.workflow_stage,
            action_name="MANAGER_PROCESS_UPDATE",
            actor_user_id=actor.user_id,
            actor_authority_id=actor.authority_id,
            actor_role_snapshot=actor.actor_role,
            actor_name_snapshot=actor.display_name,
            remarks=payload.remarks,
            metadata_json={
                "activity_date": payload.activity_date.isoformat() if payload.activity_date else None,
                "reference_number": payload.reference_number,
                "supporting_document_id": (
                    str(payload.supporting_document_id) if payload.supporting_document_id else None
                ),
            },
        )
        db.add(entry)
        cand.updated_by_user_id = actor.user_id

        _audit(
            db,
            module="SAMA_PHD",
            action="MANAGER_PROCESS_UPDATE",
            entity_name="sama_phd_candidates",
            entity_id=cand.id,
            actor_user_id=actor.user_id,
            details={"reference_number": payload.reference_number},
            ip_address=audit_meta.ip_address,
            user_agent=audit_meta.user_agent,
        )
        db.commit()
        db.refresh(entry)
        return entry
