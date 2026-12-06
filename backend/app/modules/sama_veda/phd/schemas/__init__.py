"""Pydantic v2 API schemas for SAMIKSHA Ph.D. Process Management."""
from app.modules.sama_veda.phd.schemas.common import PhdPaginatedResponse, PhdRoutingSubjectOut
from app.modules.sama_veda.phd.schemas.registry import (
    PhdResearchCentreCreate,
    PhdResearchCentreOut,
    PhdResearchCentreUpdate,
    PhdSupervisorCreate,
    PhdSupervisorOut,
    PhdSupervisorUpdate,
)
from app.modules.sama_veda.phd.schemas.candidate import (
    PhdCandidateCreate,
    PhdCandidateDetailOut,
    PhdCandidateSummaryOut,
    PhdCandidateUpdate,
    PhdStageHistoryOut,
)
from app.modules.sama_veda.phd.schemas.document import PhdDocumentOut
from app.modules.sama_veda.phd.schemas.tracking import (
    PhdCommitteeReviewCreate,
    PhdCommitteeReviewOut,
    PhdDeanRecordCreate,
    PhdDeanRecordOut,
    PhdExpertAssignmentCreate,
    PhdExpertSlotOut,
    PhdExpertReportUpdate,
    PhdInstructionCreate,
    PhdInstructionOut,
    PhdInstructionReplyCreate,
    PhdManagerNoteCreate,
    PhdManualStageUpdateCreate,
    PhdPendencyDashboardOut,
    PhdThesisDispatchCreate,
    PhdVcEofficeOutcomeUpdate,
    PhdVcEofficeRecordCreate,
    PhdVcEofficeRecordOut,
    PhdVivaRecordCreate,
    PhdVivaScheduleOut,
)

__all__ = [
    "PhdPaginatedResponse",
    "PhdRoutingSubjectOut",
    "PhdResearchCentreCreate",
    "PhdResearchCentreUpdate",
    "PhdResearchCentreOut",
    "PhdSupervisorCreate",
    "PhdSupervisorUpdate",
    "PhdSupervisorOut",
    "PhdCandidateCreate",
    "PhdCandidateUpdate",
    "PhdCandidateSummaryOut",
    "PhdCandidateDetailOut",
    "PhdStageHistoryOut",
    "PhdDocumentOut",
]
