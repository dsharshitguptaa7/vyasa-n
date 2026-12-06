"""
Database-free schema, PostgreSQL DDL, and Alembic migration contract tests for
SAMIKSHA Ph.D. Process Management (`sama_phd_*`).
"""
import importlib.util
from pathlib import Path
from unittest.mock import MagicMock, patch
import uuid

from alembic.config import Config
from alembic.script import ScriptDirectory
import pytest
from sqlalchemy.dialects import postgresql
from sqlalchemy.schema import CreateIndex, CreateTable

import app.models  # noqa: F401 - ensures full ORM metadata registration
from app.models.base import Base
from app.modules.sama_veda.phd.models import (
    PhdCandidate,
    PhdCandidateDocument,
    PhdCandidateStageHistory,
    PhdCommitteeReview,
    PhdDirective,
    PhdDirectiveMessage,
    PhdExpertAssignment,
    PhdExpertEvaluation,
    PhdReminderAttempt,
    PhdReminderEvent,
    PhdResearchCentre,
    PhdStep1Approval,
    PhdSupervisor,
    PhdVcEofficeRecord,
    PhdVivaSchedule,
)


EXPECTED_PHD_TABLES = {
    "sama_phd_research_centres",
    "sama_phd_supervisors",
    "sama_phd_candidates",
    "sama_phd_candidate_stage_history",
    "sama_phd_documents",
    "sama_phd_committee_reviews",
    "sama_phd_step1_approvals",
    "sama_phd_vc_eoffice_records",
    "sama_phd_expert_assignments",
    "sama_phd_expert_evaluations",
    "sama_phd_reminder_events",
    "sama_phd_reminder_attempts",
    "sama_phd_viva_schedules",
    "sama_phd_directives",
    "sama_phd_directive_messages",
}

DEFERRED_POLICY_CONDITIONAL_TABLES = {
    "sama_phd_subject_correction_requests",
    "sama_phd_viva_date_override_requests",
}

MIGRATION_PATH = (
    Path(__file__).resolve().parents[1]
    / "alembic"
    / "versions"
    / "8b29c54e1040_sama_veda_phd_foundation.py"
)


def _load_migration_module():
    spec = importlib.util.spec_from_file_location("phd_foundation_mig", MIGRATION_PATH)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_exactly_15_core_phd_tables_registered_and_policy_tables_deferred():
    registered = {t for t in Base.metadata.tables.keys() if t.startswith("sama_phd_")}
    assert registered == EXPECTED_PHD_TABLES
    assert registered.isdisjoint(DEFERRED_POLICY_CONDITIONAL_TABLES)


def test_sama_cms_and_phd_rag_models_coexist_without_collision():
    # Regression guard: phd_rag defines PhdDocument('phd_admission_documents') on Base;
    # SAMIKSHA Ph.D. uses PhdCandidateDocument('sama_phd_documents') without collision.
    assert "phd_admission_documents" in Base.metadata.tables
    assert "sama_phd_documents" in Base.metadata.tables
    assert PhdCandidateDocument.__tablename__ == "sama_phd_documents"


def test_postgresql_ddl_compiles_cleanly_for_all_15_phd_tables():
    pg = postgresql.dialect()
    for table_name in sorted(EXPECTED_PHD_TABLES):
        table = Base.metadata.tables[table_name]
        ddl = str(CreateTable(table).compile(dialect=pg))
        assert f"CREATE TABLE {table_name}" in ddl
        for idx in table.indexes:
            idx_ddl = str(CreateIndex(idx).compile(dialect=pg))
            assert idx.name in idx_ddl


def test_internal_only_candidate_constraints_and_circular_fk():
    cand_tbl = PhdCandidate.__table__
    assert cand_tbl.c.vyasa_user_id.nullable is True
    assert cand_tbl.c.applicant_profile_id.nullable is True
    assert cand_tbl.c.subject_id.nullable is False

    fks = {fk.name: fk for fk in cand_tbl.foreign_keys if fk.name}
    assert "fk_sama_phd_cand_dispatch_doc" in fks
    assert fks["fk_sama_phd_cand_dispatch_doc"].use_alter is True

    idx_names = {ix.name for ix in cand_tbl.indexes}
    assert {
        "uq_sama_phd_cand_reg_no_norm",
        "ix_sama_phd_cand_subject_stage",
        "ix_sama_phd_cand_stage_created",
        "ix_sama_phd_cand_batch",
        "ix_sama_phd_cand_thesis_sent",
    }.issubset(idx_names)

    ck_names = {c.name for c in cand_tbl.constraints if c.name}
    assert {
        "ck_sama_phd_cand_research_mode",
        "ck_sama_phd_cand_workflow_stage",
        "ck_sama_phd_cand_step1_status",
        "ck_sama_phd_cand_step2_status",
        "ck_sama_phd_cand_cancel_meta",
    }.issubset(ck_names)


def test_partial_unique_and_composite_fk_invariants():
    doc_tbl = PhdCandidateDocument.__table__
    assert "uq_sama_phd_doc_one_current_per_group" in {ix.name for ix in doc_tbl.indexes}
    assert "uq_sama_phd_doc_cand_id" in {c.name for c in doc_tbl.constraints}

    vce_tbl = PhdVcEofficeRecord.__table__
    vce_cks = {c.name for c in vce_tbl.constraints if c.name}
    assert {"ck_sama_phd_vce_outcome_consistency", "ck_sama_phd_vce_approved_proof", "uq_sama_phd_vce_round"}.issubset(
        vce_cks
    )
    assert "uq_sama_phd_vce_one_current" in {ix.name for ix in vce_tbl.indexes}

    exp_tbl = PhdExpertAssignment.__table__
    assert "uq_sama_phd_exp_one_current_per_slot" in {ix.name for ix in exp_tbl.indexes}
    assert "ck_sama_phd_exp_current_replaced_sync" in {c.name for c in exp_tbl.constraints if c.name}

    viva_tbl = PhdVivaSchedule.__table__
    viva_cks = {c.name for c in viva_tbl.constraints if c.name}
    assert {"ck_sama_phd_viva_3_reports", "ck_sama_phd_viva_resched_chain"}.issubset(viva_cks)
    assert "uq_sama_phd_viva_one_current" in {ix.name for ix in viva_tbl.indexes}

    rem_tbl = PhdReminderEvent.__table__
    assert "ck_sama_phd_rem_evt_gt15" in {c.name for c in rem_tbl.constraints if c.name}
    assert "uq_sama_phd_rem_evt_eval_date" in {c.name for c in rem_tbl.constraints}

    hist_tbl = PhdCandidateStageHistory.__table__
    assert "ck_sama_phd_hist_stage_diff" in {c.name for c in hist_tbl.constraints if c.name}

    # Verify composite cross-candidate FKs prevent mismatched candidate references
    step1_fks = {c.name for c in PhdStep1Approval.__table__.constraints if c.name}
    assert "fk_sama_phd_step1_comm_review" in step1_fks
    eval_fks = {c.name for c in PhdExpertEvaluation.__table__.constraints if c.name}
    assert {"fk_sama_phd_eval_assignment", "fk_sama_phd_eval_report_doc", "fk_sama_phd_eval_late_doc"}.issubset(
        eval_fks
    )
    dir_msg_fks = {c.name for c in PhdDirectiveMessage.__table__.constraints if c.name}
    assert {"fk_sama_phd_dir_msg_directive", "fk_sama_phd_dir_msg_attachment"}.issubset(dir_msg_fks)
    comm_fks = {c.name for c in PhdCommitteeReview.__table__.constraints if c.name}
    assert "fk_sama_phd_comm_supp_doc" in comm_fks
    assert PhdResearchCentre.__table__.c.is_active.default.arg is True
    assert PhdSupervisor.__table__.c.is_active.default.arg is True
    assert PhdSupervisor.__table__.c.date_of_birth.nullable is True
    assert PhdSupervisor.__table__.c.date_of_superannuation.nullable is True
    assert PhdSupervisor.__table__.c.campus_or_college.nullable is True
    assert "ck_sama_phd_sup_dates_order" in {c.name for c in PhdSupervisor.__table__.constraints if c.name}
    assert PhdDirective.__table__.c.directive_code.unique is True
    assert PhdReminderAttempt.__table__.c.attempt_number.nullable is False


def test_alembic_script_directory_has_single_head_8b29c54e1046():
    alembic_ini = Path(__file__).resolve().parents[1] / "alembic.ini"
    cfg = Config(str(alembic_ini))
    cfg.set_main_option("script_location", str(Path(__file__).resolve().parents[1] / "alembic"))
    script = ScriptDirectory.from_config(cfg)
    heads = script.get_heads()
    assert heads == ["8b29c54e1046"]


def test_alembic_migration_8b29c54e1041_adds_supervisor_directory_fields():
    mig_path = (
        Path(__file__).resolve().parents[1]
        / "alembic"
        / "versions"
        / "8b29c54e1041_enhance_sama_phd_supervisor_directory.py"
    )
    spec = importlib.util.spec_from_file_location("phd_sup_dir_mig", mig_path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)

    assert mod.revision == "8b29c54e1041"
    assert mod.down_revision == "8b29c54e1040"

    added_cols: list[str] = []
    created_indexes: list[str] = []
    created_checks: list[str] = []
    dropped_cols: list[str] = []

    class _InspectorUpgrade:
        def get_table_names(self):
            return ["sama_phd_supervisors"]

        def get_columns(self, table_name):
            return [{"name": c} for c in added_cols]

        def get_indexes(self, table_name):
            return [{"name": ix} for ix in created_indexes]

        def get_check_constraints(self, table_name):
            return [{"name": ck} for ck in created_checks]

    class _InspectorDowngrade:
        def get_table_names(self):
            return ["sama_phd_supervisors"]

        def get_columns(self, table_name):
            return [{"name": c} for c in ("date_of_birth", "date_of_superannuation", "campus_or_college") if c not in dropped_cols]

        def get_indexes(self, table_name):
            return [{"name": "ix_sama_phd_sup_campus"}]

        def get_check_constraints(self, table_name):
            return [{"name": "ck_sama_phd_sup_dates_order"}]

    mock_op = MagicMock()
    mock_op.get_bind.return_value = object()
    mock_op.add_column.side_effect = lambda tbl, col: added_cols.append(col.name)
    mock_op.create_index.side_effect = lambda name, *args, **kwargs: created_indexes.append(name)
    mock_op.create_check_constraint.side_effect = lambda name, *args, **kwargs: created_checks.append(name)
    mock_op.drop_column.side_effect = lambda tbl, name: dropped_cols.append(name)

    with patch.object(mod, "op", mock_op), patch.object(mod.sa, "inspect", side_effect=lambda _: _InspectorUpgrade()):
        mod.upgrade()

    assert added_cols == ["date_of_birth", "date_of_superannuation", "campus_or_college"]
    assert created_indexes == ["ix_sama_phd_sup_campus"]
    assert created_checks == ["ck_sama_phd_sup_dates_order"]

    mock_op.reset_mock()
    with patch.object(mod, "op", mock_op), patch.object(mod.sa, "inspect", side_effect=lambda _: _InspectorDowngrade()):
        mod.downgrade()

    assert set(dropped_cols) == {"date_of_birth", "date_of_superannuation", "campus_or_college"}


def test_alembic_migration_upgrade_and_downgrade_dependency_order():
    mod = _load_migration_module()
    assert mod.revision == "8b29c54e1040"
    assert mod.down_revision == "8b29c54e1039"

    created_tables: list[str] = []
    created_fks: list[str] = []
    dropped_fks: list[str] = []
    dropped_tables: list[str] = []

    class _InspectorUpgrade:
        def get_table_names(self):
            return list(created_tables)

        def get_foreign_keys(self, table_name):
            return [{"name": fk} for fk in created_fks] if table_name == "sama_phd_candidates" else []

        def get_indexes(self, table_name):
            return []

    class _InspectorDowngrade:
        def get_table_names(self):
            return [t for t in EXPECTED_PHD_TABLES if t not in dropped_tables]

        def get_foreign_keys(self, table_name):
            if table_name == "sama_phd_candidates" and "fk_sama_phd_cand_dispatch_doc" not in dropped_fks:
                return [{"name": "fk_sama_phd_cand_dispatch_doc"}]
            return []

    mock_op = MagicMock()
    mock_op.get_bind.return_value = object()
    mock_op.create_table.side_effect = lambda name, *args, **kwargs: created_tables.append(name)
    mock_op.create_foreign_key.side_effect = lambda name, *args, **kwargs: created_fks.append(name)
    mock_op.drop_constraint.side_effect = lambda name, *args, **kwargs: dropped_fks.append(name)
    mock_op.drop_table.side_effect = lambda name: dropped_tables.append(name)

    with patch.object(mod, "op", mock_op), patch.object(mod.sa, "inspect", side_effect=lambda _: _InspectorUpgrade()):
        mod.upgrade()

    assert len(created_tables) == 15
    assert set(created_tables) == EXPECTED_PHD_TABLES
    assert created_tables.index("sama_phd_candidates") < created_tables.index("sama_phd_documents")
    assert "fk_sama_phd_cand_dispatch_doc" in created_fks

    mock_op.reset_mock()
    with patch.object(
        mod, "op", mock_op
    ), patch.object(mod.sa, "inspect", side_effect=lambda _: _InspectorDowngrade()):
        mod.downgrade()

    assert dropped_fks == ["fk_sama_phd_cand_dispatch_doc"]
    assert len(dropped_tables) == 15
    assert set(dropped_tables) == EXPECTED_PHD_TABLES
    # Documents must be dropped BEFORE candidates, and candidate_stage_history BEFORE candidates
    assert dropped_tables.index("sama_phd_documents") < dropped_tables.index("sama_phd_candidates")
    assert dropped_tables.index("sama_phd_candidate_stage_history") < dropped_tables.index("sama_phd_candidates")
    assert dropped_tables.index("sama_phd_candidates") < dropped_tables.index("sama_phd_supervisors")
    assert dropped_tables.index("sama_phd_supervisors") < dropped_tables.index("sama_phd_research_centres")
