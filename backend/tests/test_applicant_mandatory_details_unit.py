import uuid
import pytest
from pydantic import ValidationError

from app.schemas.auth import ApplicantRegisterRequest, ApplicantRegistrationResponse
from app.modules.atharva_veda.nivaran.schemas.grievance import (
    GrievanceDetailResponse,
    StudentApplicantInfo,
)


def test_registration_schema_valid_payload():
    """Verify valid registration with all mandatory fields passes."""
    subject_id = uuid.uuid4()
    payload = {
        "full_name": "Dr. Ankit Kumar Trivedi",
        "email": "ankit.trivedi@csjmu.ac.in",
        "password": "SecurePassword123",
        "phone": "+91 9876543210",
        "phd_registration_number": "CSJMU/PHD/2024/042",
        "university_roll_number": "240150042",
        "department": "Department of Physics",
        "subject_id": subject_id,
    }
    req = ApplicantRegisterRequest(**payload)
    assert req.full_name == "Dr. Ankit Kumar Trivedi"
    assert req.email == "ankit.trivedi@csjmu.ac.in"
    # Cleaned 10-digit mobile number
    assert req.phone == "9876543210"
    assert req.phd_registration_number == "CSJMU/PHD/2024/042"
    assert req.university_roll_number == "240150042"


def test_registration_schema_missing_mobile_rejected():
    """Verify registration cannot proceed without a mobile number."""
    subject_id = uuid.uuid4()
    payload = {
        "full_name": "Dr. Ankit Kumar Trivedi",
        "email": "ankit.trivedi@csjmu.ac.in",
        "password": "SecurePassword123",
        "phd_registration_number": "CSJMU/PHD/2024/042",
        "university_roll_number": "240150042",
        "subject_id": subject_id,
    }
    with pytest.raises(ValidationError) as exc_info:
        ApplicantRegisterRequest(**payload)
    errors = str(exc_info.value)
    assert "phone" in errors or "Mobile number is required" in errors


def test_registration_schema_whitespace_mobile_rejected():
    """Verify whitespace-only mobile number is rejected."""
    subject_id = uuid.uuid4()
    payload = {
        "full_name": "Dr. Ankit Kumar Trivedi",
        "email": "ankit.trivedi@csjmu.ac.in",
        "password": "SecurePassword123",
        "phone": "   ",
        "phd_registration_number": "CSJMU/PHD/2024/042",
        "university_roll_number": "240150042",
        "subject_id": subject_id,
    }
    with pytest.raises(ValidationError) as exc_info:
        ApplicantRegisterRequest(**payload)
    assert "Mobile number is required" in str(exc_info.value)


def test_registration_schema_invalid_mobile_rejected():
    """Verify invalid mobile numbers (non-10-digit, invalid prefix) are rejected."""
    subject_id = uuid.uuid4()
    # Invalid: 5 digits
    with pytest.raises(ValidationError):
        ApplicantRegisterRequest(
            full_name="Scholar User",
            email="scholar@csjmu.ac.in",
            password="SecurePassword123",
            phone="12345",
            phd_registration_number="PHD/2026/001",
            university_roll_number="240150023",
            subject_id=subject_id,
        )

    # Invalid: 10 digits starting with 1 (Indian mobile numbers start with 6, 7, 8, or 9)
    with pytest.raises(ValidationError):
        ApplicantRegisterRequest(
            full_name="Scholar User",
            email="scholar@csjmu.ac.in",
            password="SecurePassword123",
            phone="1234567890",
            phd_registration_number="PHD/2026/001",
            university_roll_number="240150023",
            subject_id=subject_id,
        )


def test_registration_schema_missing_phd_registration_rejected():
    """Verify registration cannot proceed without a PhD registration number."""
    subject_id = uuid.uuid4()
    payload = {
        "full_name": "Dr. Ankit Kumar Trivedi",
        "email": "ankit.trivedi@csjmu.ac.in",
        "password": "SecurePassword123",
        "phone": "9876543210",
        "university_roll_number": "240150042",
        "subject_id": subject_id,
    }
    with pytest.raises(ValidationError):
        ApplicantRegisterRequest(**payload)

    # Whitespace only
    payload["phd_registration_number"] = "   "
    with pytest.raises(ValidationError) as exc_info:
        ApplicantRegisterRequest(**payload)
    assert "PhD registration number is required" in str(exc_info.value)


def test_registration_schema_missing_university_roll_rejected():
    """Verify registration cannot proceed without a university roll number."""
    subject_id = uuid.uuid4()
    payload = {
        "full_name": "Dr. Ankit Kumar Trivedi",
        "email": "ankit.trivedi@csjmu.ac.in",
        "password": "SecurePassword123",
        "phone": "9876543210",
        "phd_registration_number": "CSJMU/PHD/2024/042",
        "subject_id": subject_id,
    }
    with pytest.raises(ValidationError):
        ApplicantRegisterRequest(**payload)

    # Whitespace only
    payload["university_roll_number"] = "   "
    with pytest.raises(ValidationError) as exc_info:
        ApplicantRegisterRequest(**payload)
    assert "University roll number is required" in str(exc_info.value)


def test_registration_schema_alias_compatibility():
    """Verify backward-compatible aliases for mobile_number and roll_number."""
    subject_id = uuid.uuid4()
    payload = {
        "full_name": "Dr. Ankit Kumar Trivedi",
        "email": "ankit.trivedi@csjmu.ac.in",
        "password": "SecurePassword123",
        "mobile_number": "9876543210",
        "phd_registration_number": "CSJMU/PHD/2024/042",
        "roll_number": "240150042",
        "subject_id": subject_id,
    }
    req = ApplicantRegisterRequest(**payload)
    assert req.phone == "9876543210"
    assert req.university_roll_number == "240150042"


def test_grievance_detail_student_applicant_info_serialization():
    """Verify StudentApplicantInfo and GrievanceDetailResponse serialization."""
    student_info = StudentApplicantInfo(
        full_name="Dr. Ankit Kumar Trivedi",
        email="ankit.trivedi@csjmu.ac.in",
        mobile_number="9876543210",
        phd_registration_number="CSJMU/PHD/2024/042",
        university_roll_number="240150042",
        department="Department of Physics",
        programme="Doctor of Philosophy (Physics)",
        subject_name="Physics",
        subject_cluster_name="Physical Sciences Cluster",
        is_verified=True,
    )
    detail = GrievanceDetailResponse(
        id=uuid.uuid4(),
        grievance_id="CSJMU-2026-00042",
        title="Delayed Results",
        description="Grievance description text exceeding twenty characters.",
        status="SUBMITTED",
        priority="MEDIUM",
        subject_id=uuid.uuid4(),
        subject_name="Physics",
        category_id=uuid.uuid4(),
        category_name="Examination",
        applicant_id=uuid.uuid4(),
        applicant_name="Dr. Ankit Kumar Trivedi",
        applicant_email="ankit.trivedi@csjmu.ac.in",
        applicant_mobile="9876543210",
        applicant_phone="9876543210",
        applicant_phd_registration_number="CSJMU/PHD/2024/042",
        applicant_university_roll_number="240150042",
        applicant_department="Department of Physics",
        applicant_programme="Doctor of Philosophy (Physics)",
        student_info=student_info,
        created_at="2026-11-28T10:00:00Z",
        updated_at="2026-11-28T10:00:00Z",
    )
    assert detail.applicant_name == "Dr. Ankit Kumar Trivedi"
    assert detail.applicant_mobile == "9876543210"
    assert detail.applicant_phd_registration_number == "CSJMU/PHD/2024/042"
    assert detail.applicant_university_roll_number == "240150042"
    assert detail.student_info is not None
    assert detail.student_info.full_name == "Dr. Ankit Kumar Trivedi"
    assert detail.student_info.mobile_number == "9876543210"
    assert detail.student_info.university_roll_number == "240150042"


def test_historical_grievance_without_student_info_handles_gracefully():
    """Verify legacy grievances without student_info do not break schema validation."""
    detail = GrievanceDetailResponse(
        id=uuid.uuid4(),
        grievance_id="CSJMU-2025-00001",
        title="Historical Case",
        description="Grievance description text exceeding twenty characters.",
        status="RESOLVED",
        priority="LOW",
        subject_id=uuid.uuid4(),
        subject_name="Chemistry",
        category_id=uuid.uuid4(),
        category_name="General",
        applicant_id=uuid.uuid4(),
        applicant_name="Historical Scholar",
        applicant_email="historical@csjmu.ac.in",
        created_at="2025-01-01T10:00:00Z",
        updated_at="2025-01-05T10:00:00Z",
    )
    assert detail.student_info is None
    assert detail.applicant_mobile is None
    assert detail.applicant_university_roll_number is None
