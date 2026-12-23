import React, { useEffect, useState } from 'react';
import { Badge, Button, Modal } from '@vyasa/ui';
import { anveshanService } from '../services/anveshanService';
import { ScopusProfileFormSection } from './ScopusProfileFormSection';
import { ScholarScopusDetail } from '../types/scopus';
import {
  PhdResearchCentre,
  PhdRoutingSubject,
  PhdSupervisor,
} from '../types/anveshan';
import {
  ResearchScholarDetail,
  ResearchScholarItem,
  SCHOLAR_STATUS_LABELS,
  ScholarResearchStatus,
} from '../types/scholars';

const RESEARCH_STATUS_OPTIONS: ScholarResearchStatus[] = [
  'REGISTERED',
  'COURSEWORK',
  'IN_PROGRESS',
  'THESIS_SUBMITTED',
  'AWARDED',
  'COMPLETED',
  'DISCONTINUED',
];

interface AssignSupervisorModalProps {
  isOpen: boolean;
  scholar: ResearchScholarItem | null;
  supervisors: PhdSupervisor[];
  onClose: () => void;
  onAssigned: (updated: ResearchScholarDetail, msg: string) => Promise<void>;
}

export const AssignSupervisorModal: React.FC<AssignSupervisorModalProps> = ({
  isOpen,
  scholar,
  supervisors,
  onClose,
  onAssigned,
}) => {
  const [supervisorId, setSupervisorId] = useState('');
  const [assignedFrom, setAssignedFrom] = useState('');
  const [coSupervisorName, setCoSupervisorName] = useState('');
  const [changeReason, setChangeReason] = useState('');
  const [saving, setSaving] = useState(false);
  const [errMsg, setErrMsg] = useState<string | null>(null);

  useEffect(() => {
    if (!isOpen || !scholar) return;
    setErrMsg(null);
    setSupervisorId(scholar.supervisor_id || '');
    setAssignedFrom(new Date().toISOString().slice(0, 10));
    setCoSupervisorName(scholar.co_supervisor_name || '');
    setChangeReason('');
  }, [isOpen, scholar]);

  const activeSupervisors = supervisors.filter((s) => s.is_active);
  const isReassignment = Boolean(scholar?.supervisor_id && supervisorId && scholar.supervisor_id !== supervisorId);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!scholar) return;
    if (!supervisorId) {
      setErrMsg('Please select a Research Supervisor.');
      return;
    }
    setSaving(true);
    setErrMsg(null);
    try {
      const updated = await anveshanService.assignScholarSupervisor(scholar.scholar_id, {
        supervisor_id: supervisorId,
        assigned_from: assignedFrom || null,
        co_supervisor_name: coSupervisorName.trim() || null,
        change_reason: changeReason.trim() || null,
      });
      await onAssigned(
        updated,
        isReassignment
          ? `Supervisor reassigned for ${scholar.scholar_name}. Previous supervision record has been preserved.`
          : `Supervisor assigned for ${scholar.scholar_name}.`
      );
      onClose();
    } catch (err: any) {
      setErrMsg(err?.response?.data?.message || err?.message || 'Unable to assign supervisor.');
    } finally {
      setSaving(false);
    }
  };

  return (
    <Modal
      isOpen={isOpen && Boolean(scholar)}
      onClose={onClose}
      title={scholar?.supervisor_id ? 'Change Research Supervisor' : 'Assign Research Supervisor'}
      className="vyasa-modal--md"
      footer={
        <>
          <Button type="button" variant="outline" onClick={onClose} disabled={saving}>
            Cancel
          </Button>
          <Button
            type="submit"
            form="anveshan-assign-supervisor-form"
            variant="primary"
            disabled={saving}
          >
            {saving ? 'Saving...' : scholar?.supervisor_id ? 'Save New Supervisor' : 'Assign Supervisor'}
          </Button>
        </>
      }
    >
      {scholar && (
        <form id="anveshan-assign-supervisor-form" className="phd-modal-form" onSubmit={handleSubmit}>
          <div className="phd-profile-banner">
            <div>
              <strong style={{ color: '#0f2b48' }}>{scholar.scholar_name}</strong>
              <div style={{ fontSize: '0.82rem', color: '#475569', marginTop: '0.15rem' }}>
                {scholar.registration_number || scholar.university_roll_number || 'Unregistered ID'}
                {scholar.subject_name ? ` • ${scholar.subject_name}` : ''}
              </div>
            </div>
            {scholar.supervisor_name && (
              <Badge variant="info" size="sm">
                Current: {scholar.supervisor_name}
              </Badge>
            )}
          </div>

          {scholar.supervisor_id && (
            <div
              role="note"
              style={{
                padding: '0.65rem 0.85rem',
                borderRadius: '8px',
                background: '#f8fafc',
                border: '1px solid #e2e8f0',
                fontSize: '0.84rem',
                color: '#334155',
              }}
            >
              Changing the supervisor keeps the existing supervisor in the scholar&apos;s historical
              supervision record and moves them to Previously Guided Scholars.
            </div>
          )}

          {errMsg && <div className="phd-banner-error">{errMsg}</div>}

          <label className="phd-field">
            <span>Research Supervisor *</span>
            <select
              className="phd-select"
              value={supervisorId}
              onChange={(e) => setSupervisorId(e.target.value)}
              required
            >
              <option value="">Select active supervisor</option>
              {activeSupervisors.map((sup) => (
                <option key={sup.id} value={sup.id}>
                  {sup.full_name}
                  {sup.subject_names && sup.subject_names.length > 0
                    ? ` (${sup.subject_names.join(', ')})`
                    : sup.subject_name
                    ? ` (${sup.subject_name})`
                    : ''}
                  {sup.research_centre_name ? ` — ${sup.research_centre_name}` : ''}
                </option>
              ))}
            </select>
          </label>

          <div className="phd-form-grid">
            <label className="phd-field">
              <span>Effective Date</span>
              <input
                type="date"
                value={assignedFrom}
                onChange={(e) => setAssignedFrom(e.target.value)}
              />
            </label>
            <label className="phd-field">
              <span>Co-Supervisor (Optional)</span>
              <input
                type="text"
                value={coSupervisorName}
                onChange={(e) => setCoSupervisorName(e.target.value)}
                placeholder="Co-supervisor name, if applicable"
              />
            </label>
          </div>

          <label className="phd-field">
            <span>Assignment / Change Note</span>
            <textarea
              rows={2}
              value={changeReason}
              onChange={(e) => setChangeReason(e.target.value)}
              placeholder="Optional note explaining assignment or change of supervisor"
            />
          </label>
        </form>
      )}
    </Modal>
  );
};

interface AddScholarModalProps {
  isOpen: boolean;
  centres: PhdResearchCentre[];
  subjects: PhdRoutingSubject[];
  supervisors: PhdSupervisor[];
  onClose: () => void;
  onCreated: (created: ResearchScholarDetail, msg: string) => Promise<void>;
}

export const AddScholarModal: React.FC<AddScholarModalProps> = ({
  isOpen,
  centres,
  subjects,
  supervisors,
  onClose,
  onCreated,
}) => {
  const [form, setForm] = useState({
    full_name: '',
    registration_number: '',
    university_roll_number: '',
    email: '',
    contact_number: '',
    subject_id: '',
    department: '',
    research_centre_id: '',
    campus_or_college: '',
    supervisor_id: '',
    co_supervisor_name: '',
    batch: '',
    registration_date: '',
    research_title: '',
    research_area: '',
    profile_photo_url: '',
    research_status: 'REGISTERED' as ScholarResearchStatus,
    award_or_completion_date: '',
  });
  const [scopusId, setScopusId] = useState('');
  const [verifyScopusImmediately, setVerifyScopusImmediately] = useState(false);
  const [isScopusPublic, setIsScopusPublic] = useState(false);
  const [saving, setSaving] = useState(false);
  const [errMsg, setErrMsg] = useState<string | null>(null);

  useEffect(() => {
    if (!isOpen) return;
    setErrMsg(null);
    setScopusId('');
    setVerifyScopusImmediately(false);
    setIsScopusPublic(false);
    setForm({
      full_name: '',
      registration_number: '',
      university_roll_number: '',
      email: '',
      contact_number: '',
      subject_id: '',
      department: '',
      research_centre_id: '',
      campus_or_college: '',
      supervisor_id: '',
      co_supervisor_name: '',
      batch: '',
      registration_date: '',
      research_title: '',
      research_area: '',
      profile_photo_url: '',
      research_status: 'REGISTERED',
      award_or_completion_date: '',
    });
  }, [isOpen]);

  const activeSupervisors = supervisors.filter((s) => s.is_active);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setErrMsg(null);
    if (form.full_name.trim().length < 2) {
      setErrMsg('Scholar full name must be at least 2 characters.');
      return;
    }
    if (
      form.registration_date &&
      form.award_or_completion_date &&
      form.award_or_completion_date < form.registration_date
    ) {
      setErrMsg('Award or completion date cannot be earlier than registration date.');
      return;
    }
    const trimmedScopus = scopusId.trim();
    if (trimmedScopus && !/^\d{8,12}$/.test(trimmedScopus)) {
      setErrMsg('Scopus Author ID must be an 8 to 12-digit numeric identifier.');
      return;
    }
    setSaving(true);
    try {
      const created = await anveshanService.createScholar({
        full_name: form.full_name.trim(),
        registration_number: form.registration_number.trim() || null,
        university_roll_number: form.university_roll_number.trim() || null,
        email: form.email.trim() || null,
        contact_number: form.contact_number.trim() || null,
        subject_id: form.subject_id || null,
        department: form.department.trim() || null,
        research_centre_id: form.research_centre_id || null,
        campus_or_college: form.campus_or_college.trim() || null,
        supervisor_id: form.supervisor_id || null,
        co_supervisor_name: form.co_supervisor_name.trim() || null,
        batch: form.batch.trim() || null,
        registration_date: form.registration_date || null,
        research_title: form.research_title.trim() || null,
        research_area: form.research_area.trim() || null,
        profile_photo_url: form.profile_photo_url.trim() || null,
        research_status: form.research_status,
        award_or_completion_date: form.award_or_completion_date || null,
        scopus_author_id: trimmedScopus || null,
        verify_scopus_immediately: Boolean(trimmedScopus && verifyScopusImmediately),
        is_public_enabled: Boolean(trimmedScopus && verifyScopusImmediately && isScopusPublic),
      });
      await onCreated(created, `Research Scholar ${created.scholar_name} registered.`);
      onClose();
    } catch (err: any) {
      setErrMsg(err?.response?.data?.message || err?.message || 'Unable to register research scholar.');
    } finally {
      setSaving(false);
    }
  };

  return (
    <Modal
      isOpen={isOpen}
      onClose={onClose}
      title="Add Research Scholar"
      className="vyasa-modal--lg"
      footer={
        <>
          <Button type="button" variant="outline" onClick={onClose} disabled={saving}>
            Cancel
          </Button>
          <Button type="submit" form="anveshan-add-scholar-form" variant="primary" isLoading={saving}>
            Register Scholar
          </Button>
        </>
      }
    >
      <form id="anveshan-add-scholar-form" className="phd-modal-form" onSubmit={handleSubmit}>
        {errMsg && <div className="phd-banner-error">{errMsg}</div>}
        <div className="phd-form-grid">
          <label className="phd-field">
            <span>Full Name *</span>
            <input
              type="text"
              required
              value={form.full_name}
              onChange={(e) => setForm({ ...form, full_name: e.target.value })}
              placeholder="e.g. Ananya Verma"
            />
          </label>
          <label className="phd-field">
            <span>Ph.D. Registration Number</span>
            <input
              type="text"
              value={form.registration_number}
              onChange={(e) => setForm({ ...form, registration_number: e.target.value })}
              placeholder="e.g. PHD/2026/204"
            />
          </label>
          <label className="phd-field">
            <span>University Roll Number</span>
            <input
              type="text"
              value={form.university_roll_number}
              onChange={(e) => setForm({ ...form, university_roll_number: e.target.value })}
              placeholder="e.g. 26015009"
            />
          </label>
          <label className="phd-field">
            <span>Email</span>
            <input
              type="email"
              value={form.email}
              onChange={(e) => setForm({ ...form, email: e.target.value })}
              placeholder="scholar@csjmu.ac.in"
            />
          </label>
          <label className="phd-field">
            <span>Contact Number</span>
            <input
              type="text"
              value={form.contact_number}
              onChange={(e) => setForm({ ...form, contact_number: e.target.value })}
              placeholder="+91 98..."
            />
          </label>
          <label className="phd-field">
            <span>Enrollment Status</span>
            <select
              value={form.research_status}
              onChange={(e) => setForm({ ...form, research_status: e.target.value as ScholarResearchStatus })}
            >
              {RESEARCH_STATUS_OPTIONS.map((st) => (
                <option key={st} value={st}>
                  {SCHOLAR_STATUS_LABELS[st] || st}
                </option>
              ))}
            </select>
          </label>
          <label className="phd-field">
            <span>Subject</span>
            <select
              value={form.subject_id}
              onChange={(e) => setForm({ ...form, subject_id: e.target.value })}
            >
              <option value="">Select Subject (Optional)</option>
              {subjects.map((sub) => (
                <option key={sub.subject_id} value={sub.subject_id}>
                  {sub.subject_name}
                </option>
              ))}
            </select>
          </label>
          <label className="phd-field">
            <span>Department</span>
            <input
              type="text"
              value={form.department}
              onChange={(e) => setForm({ ...form, department: e.target.value })}
              placeholder="e.g. Computer Science"
            />
          </label>
          <label className="phd-field">
            <span>Research Centre</span>
            <select
              value={form.research_centre_id}
              onChange={(e) => setForm({ ...form, research_centre_id: e.target.value })}
            >
              <option value="">Select Research Centre</option>
              {centres
                .filter((rc) => rc.is_active)
                .map((rc) => (
                  <option key={rc.id} value={rc.id}>
                    {rc.name}
                  </option>
                ))}
            </select>
          </label>
          <label className="phd-field">
            <span>Campus / College</span>
            <input
              type="text"
              value={form.campus_or_college}
              onChange={(e) => setForm({ ...form, campus_or_college: e.target.value })}
              placeholder="Main Campus or College"
            />
          </label>
          <label className="phd-field">
            <span>Research Supervisor</span>
            <select
              value={form.supervisor_id}
              onChange={(e) => setForm({ ...form, supervisor_id: e.target.value })}
            >
              <option value="">Assign Supervisor (Optional)</option>
              {activeSupervisors.map((sup) => (
                <option key={sup.id} value={sup.id}>
                  {sup.full_name}
                </option>
              ))}
            </select>
          </label>
          <label className="phd-field">
            <span>Co-Supervisor (Optional)</span>
            <input
              type="text"
              value={form.co_supervisor_name}
              onChange={(e) => setForm({ ...form, co_supervisor_name: e.target.value })}
              placeholder="Co-supervisor name"
            />
          </label>
          <label className="phd-field">
            <span>Batch (Optional)</span>
            <input
              type="text"
              value={form.batch}
              onChange={(e) => setForm({ ...form, batch: e.target.value })}
              placeholder="e.g., 2025–2027"
            />
          </label>
          <label className="phd-field">
            <span>Registration Date</span>
            <input
              type="date"
              value={form.registration_date}
              onChange={(e) => setForm({ ...form, registration_date: e.target.value })}
            />
          </label>
          <label className="phd-field">
            <span>Completion / Award Date</span>
            <input
              type="date"
              value={form.award_or_completion_date}
              onChange={(e) => setForm({ ...form, award_or_completion_date: e.target.value })}
            />
          </label>
          <label className="phd-field phd-field--full">
            <span>Research Topic / Title</span>
            <input
              type="text"
              value={form.research_title}
              onChange={(e) => setForm({ ...form, research_title: e.target.value })}
              placeholder="Title of doctoral / research work"
            />
          </label>
          <label className="phd-field phd-field--full">
            <span>Research Area / Specialization</span>
            <textarea
              rows={2}
              value={form.research_area}
              onChange={(e) => setForm({ ...form, research_area: e.target.value })}
              placeholder="Broad research area or keywords"
            />
          </label>
        </div>

        <ScopusProfileFormSection
          targetType="SCHOLAR"
          scopusAuthorId={scopusId}
          onChangeScopusAuthorId={setScopusId}
          verifyImmediately={verifyScopusImmediately}
          onChangeVerifyImmediately={setVerifyScopusImmediately}
          isPublicEnabled={isScopusPublic}
          onChangeIsPublicEnabled={setIsScopusPublic}
        />
      </form>
    </Modal>
  );
};

interface EndSupervisionModalProps {
  isOpen: boolean;
  scholarId: string;
  scholarName: string;
  onClose: () => void;
  onEnded: (updated: ResearchScholarDetail, msg: string) => Promise<void>;
}

export const EndSupervisionModal: React.FC<EndSupervisionModalProps> = ({
  isOpen,
  scholarId,
  scholarName,
  onClose,
  onEnded,
}) => {
  const [endedAt, setEndedAt] = useState(new Date().toISOString().slice(0, 10));
  const [changeReason, setChangeReason] = useState('');
  const [researchStatus, setResearchStatus] = useState<string>('');
  const [saving, setSaving] = useState(false);
  const [errMsg, setErrMsg] = useState<string | null>(null);

  useEffect(() => {
    if (!isOpen) return;
    setErrMsg(null);
    setEndedAt(new Date().toISOString().slice(0, 10));
    setChangeReason('');
    setResearchStatus('');
  }, [isOpen]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (changeReason.trim().length < 3) {
      setErrMsg('Please provide a clear reason (at least 3 characters) for ending supervision.');
      return;
    }
    setSaving(true);
    setErrMsg(null);
    try {
      const updated = await anveshanService.endScholarSupervision(scholarId, {
        ended_at: endedAt || null,
        change_reason: changeReason.trim(),
        research_status: researchStatus ? (researchStatus as ScholarResearchStatus) : undefined,
      });
      await onEnded(updated, `Supervision ended for ${scholarName}; history preserved.`);
      onClose();
    } catch (err: any) {
      setErrMsg(err?.response?.data?.message || err?.message || 'Unable to end supervision.');
    } finally {
      setSaving(false);
    }
  };

  return (
    <Modal
      isOpen={isOpen}
      onClose={onClose}
      title={`End Active Supervision — ${scholarName}`}
      footer={
        <>
          <Button type="button" variant="outline" onClick={onClose} disabled={saving}>
            Cancel
          </Button>
          <Button type="submit" form="anveshan-end-supervision-form" variant="primary" isLoading={saving}>
            Confirm End Supervision
          </Button>
        </>
      }
    >
      <form id="anveshan-end-supervision-form" className="phd-modal-form" onSubmit={handleSubmit}>
        {errMsg && <div className="phd-banner-error">{errMsg}</div>}
        <p style={{ margin: 0, fontSize: '0.85rem', color: '#475569' }}>
          The supervision assignment will be preserved in historical records. If this is the supervisor&apos;s last active scholar, they will automatically move to Faculty Researchers.
        </p>
        <div className="phd-form-grid">
          <label className="phd-field">
            <span>End Date</span>
            <input type="date" value={endedAt} onChange={(e) => setEndedAt(e.target.value)} />
          </label>
          <label className="phd-field">
            <span>Updated Scholar Status (Optional)</span>
            <select value={researchStatus} onChange={(e) => setResearchStatus(e.target.value)}>
              <option value="">Keep Current Status</option>
              <option value="COMPLETED">Completed</option>
              <option value="AWARDED">Awarded</option>
              <option value="DISCONTINUED">Discontinued</option>
            </select>
          </label>
        </div>
        <label className="phd-field">
          <span>Reason for Ending Supervision *</span>
          <textarea
            rows={2}
            required
            value={changeReason}
            onChange={(e) => setChangeReason(e.target.value)}
            placeholder="e.g. Ph.D. degree awarded / Thesis submitted and tenure concluded"
          />
        </label>
      </form>
    </Modal>
  );
};

interface EditScholarModalProps {
  isOpen: boolean;
  scholar: ResearchScholarItem | null;
  centres: PhdResearchCentre[];
  subjects: PhdRoutingSubject[];
  onClose: () => void;
  onSaved: (updated: ResearchScholarDetail, msg: string) => Promise<void>;
}

export const EditScholarModal: React.FC<EditScholarModalProps> = ({
  isOpen,
  scholar,
  centres,
  subjects,
  onClose,
  onSaved,
}) => {
  const [form, setForm] = useState({
    full_name: '',
    email: '',
    contact_number: '',
    registration_number: '',
    university_roll_number: '',
    subject_id: '',
    department: '',
    research_centre_id: '',
    campus_or_college: '',
    co_supervisor_name: '',
    batch: '',
    registration_date: '',
    research_title: '',
    research_area: '',
    profile_photo_url: '',
    research_status: 'REGISTERED' as ScholarResearchStatus,
    award_or_completion_date: '',
    is_active: true,
    edit_reason: '',
  });
  const [saving, setSaving] = useState(false);
  const [savingScopusOnly, setSavingScopusOnly] = useState(false);
  const [errMsg, setErrMsg] = useState<string | null>(null);
  const [scopusOkMsg, setScopusOkMsg] = useState<string | null>(null);
  const [scopusId, setScopusId] = useState('');
  const [initialScopusId, setInitialScopusId] = useState('');
  const [verifyScopusImmediately, setVerifyScopusImmediately] = useState(false);
  const [isScopusPublic, setIsScopusPublic] = useState(false);
  const [scopusDetail, setScopusDetail] = useState<ScholarScopusDetail | null>(null);

  useEffect(() => {
    if (!isOpen || !scholar) return;
    setErrMsg(null);
    setScopusOkMsg(null);
    setScopusDetail(null);
    setScopusId('');
    setInitialScopusId('');
    setVerifyScopusImmediately(false);
    setIsScopusPublic(false);
    let cancelled = false;
    setForm({
      full_name: scholar.scholar_name || '',
      email: scholar.email || '',
      contact_number: scholar.contact_number || '',
      registration_number: scholar.registration_number || '',
      university_roll_number: scholar.university_roll_number || '',
      subject_id: scholar.subject_id || '',
      department: scholar.department || '',
      research_centre_id: scholar.research_centre_id || '',
      campus_or_college: scholar.campus_or_college || '',
      co_supervisor_name: scholar.co_supervisor_name || '',
      batch: scholar.batch || '',
      registration_date: scholar.registration_date || '',
      research_title: scholar.research_title || scholar.research_area || '',
      research_area: scholar.research_area || '',
      profile_photo_url: scholar.profile_photo_url || '',
      research_status: (scholar.research_status as ScholarResearchStatus) || 'REGISTERED',
      award_or_completion_date: scholar.award_or_completion_date || '',
      is_active: scholar.is_active !== false,
      edit_reason: '',
    });
    if (typeof anveshanService.getScholarScopus === 'function') {
      anveshanService
        .getScholarScopus(scholar.scholar_id)
        .then((sc) => {
          if (cancelled || !sc) return;
          setScopusDetail(sc);
          const loadedId =
            sc.verified_scopus_id ||
            sc.pending_review_scopus_id ||
            sc.candidate_submitted_scopus_id ||
            '';
          setScopusId(loadedId);
          setInitialScopusId(loadedId);
          const isVerified = sc.verification_status === 'VERIFIED';
          setIsScopusPublic(Boolean(isVerified && sc.is_public_enabled));
        })
        .catch(() => {
          // Optional Scopus preload
        });
    }
    return () => {
      cancelled = true;
    };
  }, [isOpen, scholar]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!scholar) return;
    if (
      form.registration_date &&
      form.award_or_completion_date &&
      form.award_or_completion_date < form.registration_date
    ) {
      setErrMsg('Award or completion date cannot be earlier than the registration date.');
      return;
    }
    const trimmedScopus = scopusId.trim();
    if (trimmedScopus && !/^\d{8,12}$/.test(trimmedScopus)) {
      setErrMsg('Scopus Author ID must be an 8 to 12-digit numeric identifier.');
      return;
    }
    setSaving(true);
    setErrMsg(null);
    try {
      const updated = await anveshanService.updateScholar(scholar.scholar_id, {
        full_name: form.full_name.trim() || null,
        email: form.email.trim() || null,
        contact_number: form.contact_number.trim() || null,
        registration_number: form.registration_number.trim() || null,
        university_roll_number: form.university_roll_number.trim() || null,
        subject_id: form.subject_id || null,
        department: form.department.trim() || null,
        research_centre_id: form.research_centre_id || null,
        campus_or_college: form.campus_or_college.trim() || null,
        co_supervisor_name: form.co_supervisor_name.trim() || null,
        batch: form.batch.trim() || null,
        registration_date: form.registration_date || null,
        research_title: form.research_title.trim() || null,
        research_area: form.research_area.trim() || null,
        profile_photo_url: form.profile_photo_url.trim() || null,
        research_status: form.research_status,
        award_or_completion_date: form.award_or_completion_date || null,
        is_active: form.is_active,
        edit_reason: form.edit_reason.trim() || null,
      });
      const scopusChanged = trimmedScopus !== initialScopusId.trim();
      const alreadyVerifiedSame =
        scopusDetail?.verification_status === 'VERIFIED' && !scopusChanged;
      const requestedVerify = verifyScopusImmediately && !alreadyVerifiedSame;
      const toggledPublic =
        alreadyVerifiedSame && isScopusPublic !== Boolean(scopusDetail?.is_public_enabled);

      if (
        trimmedScopus &&
        typeof anveshanService.linkScholarScopus === 'function' &&
        (scopusChanged || requestedVerify || toggledPublic)
      ) {
        await anveshanService.linkScholarScopus(scholar.scholar_id, {
          scopus_author_id: trimmedScopus,
          verify_immediately: verifyScopusImmediately || alreadyVerifiedSame,
          is_public_enabled: isScopusPublic,
        });
      }
      await onSaved(updated, `Academic profile updated for ${scholar.scholar_name}.`);
      onClose();
    } catch (err: any) {
      setErrMsg(err?.response?.data?.message || err?.message || 'Unable to update scholar details.');
    } finally {
      setSaving(false);
    }
  };

  const handleSaveScopusOnly = async () => {
    if (!scholar || typeof anveshanService.linkScholarScopus !== 'function') return;
    const trimmedScopus = scopusId.trim();
    if (!/^\d{8,12}$/.test(trimmedScopus)) {
      setErrMsg('Scopus Author ID must be an 8 to 12-digit numeric identifier.');
      return;
    }
    setSavingScopusOnly(true);
    setErrMsg(null);
    setScopusOkMsg(null);
    try {
      const updatedScopus = await anveshanService.linkScholarScopus(scholar.scholar_id, {
        scopus_author_id: trimmedScopus,
        verify_immediately: verifyScopusImmediately,
        is_public_enabled: isScopusPublic,
      });
      setScopusDetail(updatedScopus);
      setInitialScopusId(trimmedScopus);
      setScopusOkMsg(`Scopus Author ID ${trimmedScopus} saved (${updatedScopus.verification_status}).`);
    } catch (err: any) {
      setErrMsg(err?.response?.data?.message || err?.message || 'Unable to save Scopus Author ID.');
    } finally {
      setSavingScopusOnly(false);
    }
  };

  return (
    <Modal
      isOpen={isOpen && Boolean(scholar)}
      onClose={onClose}
      title="Update Scholar Academic Details"
      className="vyasa-modal--lg"
      footer={
        <>
          <Button type="button" variant="outline" onClick={onClose} disabled={saving}>
            Cancel
          </Button>
          <Button type="submit" form="anveshan-edit-scholar-form" variant="primary" disabled={saving}>
            {saving ? 'Saving...' : 'Save Changes'}
          </Button>
        </>
      }
    >
      {scholar && (
        <form id="anveshan-edit-scholar-form" className="phd-modal-form" onSubmit={handleSubmit}>
          {errMsg && <div className="phd-banner-error">{errMsg}</div>}

          <div className="phd-form-grid">
            <label className="phd-field">
              <span>Scholar Full Name</span>
              <input
                type="text"
                value={form.full_name}
                onChange={(e) => setForm({ ...form, full_name: e.target.value })}
                placeholder="Full name"
              />
            </label>
            <label className="phd-field">
              <span>Email</span>
              <input
                type="email"
                value={form.email}
                onChange={(e) => setForm({ ...form, email: e.target.value })}
                placeholder="scholar@university.ac.in"
              />
            </label>
            <label className="phd-field">
              <span>Contact Number</span>
              <input
                type="text"
                value={form.contact_number}
                onChange={(e) => setForm({ ...form, contact_number: e.target.value })}
                placeholder="+91 98..."
              />
            </label>
            <label className="phd-field">
              <span>Directory Status</span>
              <select
                value={form.is_active ? 'active' : 'inactive'}
                onChange={(e) => setForm({ ...form, is_active: e.target.value === 'active' })}
              >
                <option value="active">Active</option>
                <option value="inactive">Inactive</option>
              </select>
            </label>
          </div>

          <div className="phd-form-grid">
            <label className="phd-field">
              <span>Registration / Enrollment Number</span>
              <input
                type="text"
                value={form.registration_number}
                onChange={(e) => setForm({ ...form, registration_number: e.target.value })}
                placeholder="e.g. PHD/2026/101"
              />
            </label>
            <label className="phd-field">
              <span>University Roll Number</span>
              <input
                type="text"
                value={form.university_roll_number}
                onChange={(e) => setForm({ ...form, university_roll_number: e.target.value })}
                placeholder="e.g. 240150101"
              />
            </label>
          </div>

          <div className="phd-form-grid">
            <label className="phd-field">
              <span>Subject</span>
              <select
                value={form.subject_id}
                onChange={(e) => setForm({ ...form, subject_id: e.target.value })}
              >
                <option value="">Select subject</option>
                {subjects.map((sub) => (
                  <option key={sub.subject_id} value={sub.subject_id}>
                    {sub.subject_name}
                  </option>
                ))}
              </select>
            </label>
            <label className="phd-field">
              <span>Department</span>
              <input
                type="text"
                value={form.department}
                onChange={(e) => setForm({ ...form, department: e.target.value })}
                placeholder="Department name"
              />
            </label>
          </div>

          <div className="phd-form-grid">
            <label className="phd-field">
              <span>Research Centre</span>
              <select
                value={form.research_centre_id}
                onChange={(e) => {
                  const nextCentreId = e.target.value;
                  const chosen = centres.find((c) => c.id === nextCentreId);
                  setForm({
                    ...form,
                    research_centre_id: nextCentreId,
                    campus_or_college:
                      form.campus_or_college || chosen?.city_or_campus || '',
                  });
                }}
              >
                <option value="">Unassigned</option>
                {centres
                  .filter((rc) => rc.is_active || rc.id === form.research_centre_id)
                  .map((rc) => (
                    <option key={rc.id} value={rc.id}>
                      {rc.name} ({rc.centre_code}){!rc.is_active ? ' [Inactive]' : ''}
                    </option>
                  ))}
              </select>
            </label>
            <label className="phd-field">
              <span>Campus / College</span>
              <input
                type="text"
                value={form.campus_or_college}
                onChange={(e) => setForm({ ...form, campus_or_college: e.target.value })}
                placeholder="Campus or affiliated college"
              />
            </label>
          </div>

          <div className="phd-form-grid">
            <label className="phd-field">
              <span>Co-Supervisor (Optional)</span>
              <input
                type="text"
                value={form.co_supervisor_name}
                onChange={(e) => setForm({ ...form, co_supervisor_name: e.target.value })}
                placeholder="Co-supervisor name"
              />
            </label>
            <label className="phd-field">
              <span>Batch (Optional)</span>
              <input
                type="text"
                value={form.batch}
                onChange={(e) => setForm({ ...form, batch: e.target.value })}
                placeholder="e.g., 2025–2027"
              />
            </label>
            <label className="phd-field">
              <span>Current Research Status</span>
              <select
                value={form.research_status}
                onChange={(e) =>
                  setForm({ ...form, research_status: e.target.value as ScholarResearchStatus })
                }
              >
                {RESEARCH_STATUS_OPTIONS.map((st) => (
                  <option key={st} value={st}>
                    {SCHOLAR_STATUS_LABELS[st] || st}
                  </option>
                ))}
              </select>
            </label>
          </div>

          <div className="phd-form-grid">
            <label className="phd-field">
              <span>Registration Date</span>
              <input
                type="date"
                value={form.registration_date}
                onChange={(e) => setForm({ ...form, registration_date: e.target.value })}
              />
            </label>
            <label className="phd-field">
              <span>Award / Completion Date</span>
              <input
                type="date"
                value={form.award_or_completion_date}
                onChange={(e) => setForm({ ...form, award_or_completion_date: e.target.value })}
              />
            </label>
          </div>

          <div className="phd-form-grid">
            <label className="phd-field">
              <span>Research Topic / Title</span>
              <input
                type="text"
                value={form.research_title}
                onChange={(e) => setForm({ ...form, research_title: e.target.value })}
                placeholder="Thesis or research topic title"
              />
            </label>
            <label className="phd-field">
              <span>Profile Photo URL</span>
              <input
                type="text"
                value={form.profile_photo_url}
                onChange={(e) => setForm({ ...form, profile_photo_url: e.target.value })}
                placeholder="https://... or /uploads/..."
              />
            </label>
          </div>

          <label className="phd-field">
            <span>Research Area / Topic</span>
            <textarea
              rows={2}
              value={form.research_area}
              onChange={(e) => setForm({ ...form, research_area: e.target.value })}
              placeholder="Approved research topic or area of study"
            />
          </label>

          <label className="phd-field">
            <span>Update Note (Optional)</span>
            <input
              type="text"
              value={form.edit_reason}
              onChange={(e) => setForm({ ...form, edit_reason: e.target.value })}
              placeholder="Reason for academic profile update"
            />
          </label>

          {scopusOkMsg && <div className="phd-banner-info">{scopusOkMsg}</div>}
          <ScopusProfileFormSection
            targetType="SCHOLAR"
            targetId={scholar.scholar_id}
            scopusAuthorId={scopusId}
            onChangeScopusAuthorId={setScopusId}
            verifyImmediately={verifyScopusImmediately}
            onChangeVerifyImmediately={setVerifyScopusImmediately}
            isPublicEnabled={isScopusPublic}
            onChangeIsPublicEnabled={setIsScopusPublic}
            existingStatus={scopusDetail?.verification_status}
            existingVerifiedId={scopusDetail?.verified_scopus_id}
            existingPendingId={
              scopusDetail?.pending_review_scopus_id || scopusDetail?.candidate_submitted_scopus_id
            }
            sharedAcrossDirectories={scopusDetail?.shared_with_supervisor}
            onSaveScopusOnly={handleSaveScopusOnly}
            savingScopusOnly={savingScopusOnly}
          />
        </form>
      )}
    </Modal>
  );
};
