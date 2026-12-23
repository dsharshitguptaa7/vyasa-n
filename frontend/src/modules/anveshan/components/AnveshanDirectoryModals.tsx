import React, { useEffect, useState } from 'react';
import { Badge, Button, EmptyState, Modal } from '@vyasa/ui';
import { anveshanService } from '../services/anveshanService';
import { PublicVisibilitySettingsSection } from './PublicVisibilitySettingsSection';
import { ScopusProfileFormSection } from './ScopusProfileFormSection';
import { MultiSubjectSelector } from './MultiSubjectSelector';
import { ScholarScopusDetail } from '../types/scopus';
import {
  AnveshanSupervisorDetail,
  PhdResearchCentre,
  PhdResearchCentreDetail,
  PhdResearchCentreType,
  PhdRoutingSubject,
  PhdSupervisor,
  SCHOLAR_STATUS_LABELS,
  SupervisorScholarItem,
} from '../types/anveshan';

export const CENTRE_TYPE_LABELS: Record<PhdResearchCentreType, string> = {
  UNIVERSITY_DEPARTMENT: 'University Department',
  AFFILIATED_COLLEGE_CENTRE: 'Affiliated College Centre',
  OTHER: 'Other',
};

function getErrorMessage(err: unknown, fallback = 'Action failed. Please try again.'): string {
  if (typeof err === 'object' && err !== null) {
    const anyErr = err as {
      message?: string;
      response?: { data?: { detail?: unknown; message?: unknown } };
    };
    const detail = anyErr.response?.data?.detail;
    if (typeof detail === 'string' && detail.trim()) return detail;
    if (typeof anyErr.response?.data?.message === 'string' && anyErr.response.data.message.trim()) {
      return anyErr.response.data.message;
    }
    if (typeof anyErr.message === 'string' && anyErr.message.trim()) return anyErr.message;
  }
  return fallback;
}

function formatDateDisplay(value?: string | null): string {
  if (!value) return '—';
  const parsed = new Date(`${value}T00:00:00`);
  if (Number.isNaN(parsed.getTime())) return value;
  return parsed.toLocaleDateString('en-IN', {
    day: '2-digit',
    month: 'short',
    year: 'numeric',
  });
}

function calculateClientSuperannuation(dob: string): string {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(dob)) return '';
  const [yStr, mStr, dStr] = dob.split('-');
  const y = Number(yStr) + 62;
  const m = Number(mStr);
  const d = Number(dStr);
  const isLeap = (y % 4 === 0 && y % 100 !== 0) || y % 400 === 0;
  const maxDay =
    m === 2 ? (isLeap ? 29 : 28) : [4, 6, 9, 11].includes(m) ? 30 : 31;
  return `${String(y).padStart(4, '0')}-${String(m).padStart(2, '0')}-${String(
    Math.min(d, maxDay)
  ).padStart(2, '0')}`;
}

function validatePhone(raw: string, required = true): string | null {
  const cleaned = raw.trim();
  if (!cleaned) return required ? 'Contact number is required.' : null;
  if (!/^[0-9+\-\s()]+$/.test(cleaned)) {
    return 'Contact number may only contain digits, spaces, +, -, or parentheses.';
  }
  const digits = cleaned.replace(/\D/g, '');
  if (digits.length < 10 || digits.length > 15) {
    return 'Contact number must contain 10 to 15 digits.';
  }
  return null;
}

interface SupervisorFormModalProps {
  isOpen: boolean;
  editingSupervisor: PhdSupervisor | null;
  defaultCentreId?: string;
  defaultCategory?: 'SUPERVISOR' | 'FACULTY_RESEARCHER';
  allowCategorySelect?: boolean;
  centres: PhdResearchCentre[];
  subjects: PhdRoutingSubject[];
  onClose: () => void;
  onSaved: (msg: string) => Promise<void>;
}

export const SupervisorFormModal: React.FC<SupervisorFormModalProps> = ({
  isOpen,
  editingSupervisor,
  defaultCentreId,
  defaultCategory = 'SUPERVISOR',
  allowCategorySelect = false,
  centres,
  subjects,
  onClose,
  onSaved,
}) => {
  const [form, setForm] = useState({
    faculty_category: defaultCategory as 'SUPERVISOR' | 'FACULTY_RESEARCHER',
    full_name: '',
    designation: '',
    employee_or_faculty_code: '',
    date_of_birth: '',
    date_of_superannuation: '',
    superannuation_override_reason: '',
    phone: '',
    email: '',
    subject_id: '',
    subject_ids: [] as string[],
    research_centre_id: '',
    campus_or_college: '',
    academic_qualifications: '',
    research_expertise: '',
    research_interests: '',
    photo_url: '',
    is_active: true,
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
    if (!isOpen) return;
    setErrMsg(null);
    setScopusOkMsg(null);
    setScopusDetail(null);
    let cancelled = false;
    if (editingSupervisor) {
      const seedScopus =
        editingSupervisor.verified_scopus_id || editingSupervisor.pending_scopus_id || '';
      const seedVerified = editingSupervisor.scopus_verification_status === 'VERIFIED';
      setScopusId(seedScopus);
      setInitialScopusId(seedScopus);
      setVerifyScopusImmediately(false);
      setIsScopusPublic(false);
      setForm({
        faculty_category:
          editingSupervisor.faculty_category === 'FACULTY_RESEARCHER'
            ? 'FACULTY_RESEARCHER'
            : 'SUPERVISOR',
        full_name: editingSupervisor.full_name || '',
        designation: editingSupervisor.designation || '',
        employee_or_faculty_code: editingSupervisor.employee_or_faculty_code || '',
        date_of_birth: editingSupervisor.date_of_birth || '',
        date_of_superannuation:
          editingSupervisor.effective_superannuation_date ||
          editingSupervisor.date_of_superannuation ||
          '',
        superannuation_override_reason: editingSupervisor.superannuation_override_reason || '',
        phone: editingSupervisor.phone || '',
        email: editingSupervisor.email || '',
        subject_id: editingSupervisor.subject_id || '',
        subject_ids:
          editingSupervisor.subject_ids && editingSupervisor.subject_ids.length > 0
            ? editingSupervisor.subject_ids
            : editingSupervisor.subject_id
            ? [editingSupervisor.subject_id]
            : [],
        research_centre_id: editingSupervisor.research_centre_id || '',
        campus_or_college:
          editingSupervisor.campus_or_college || editingSupervisor.research_centre_campus || '',
        academic_qualifications: editingSupervisor.academic_qualifications || '',
        research_expertise: editingSupervisor.research_expertise || '',
        research_interests: editingSupervisor.research_interests || '',
        photo_url: editingSupervisor.photo_url || '',
        is_active: editingSupervisor.is_active,
      });
      if (typeof anveshanService.getSupervisorScopus === 'function') {
        anveshanService
          .getSupervisorScopus(editingSupervisor.id)
          .then((sc) => {
            if (cancelled || !sc) return;
            setScopusDetail(sc);
            const loadedId =
              sc.verified_scopus_id ||
              sc.pending_review_scopus_id ||
              sc.candidate_submitted_scopus_id ||
              '';
            if (loadedId) {
              setScopusId(loadedId);
              setInitialScopusId(loadedId);
            }
            const isVerified = sc.verification_status === 'VERIFIED';
            setIsScopusPublic(Boolean(isVerified && sc.is_public_enabled));
          })
          .catch(() => {
            if (!cancelled && seedVerified) {
              setIsScopusPublic(false);
            }
          });
      }
    } else {
      setScopusId('');
      setInitialScopusId('');
      setVerifyScopusImmediately(false);
      setIsScopusPublic(false);
      const preCentre = defaultCentreId
        ? centres.find((c) => c.id === defaultCentreId)
        : undefined;
      setForm({
        faculty_category: defaultCategory,
        full_name: '',
        designation: '',
        employee_or_faculty_code: '',
        date_of_birth: '',
        date_of_superannuation: '',
        superannuation_override_reason: '',
        phone: '',
        email: '',
        subject_id: '',
        subject_ids: [],
        research_centre_id: defaultCentreId || '',
        campus_or_college: preCentre?.city_or_campus || '',
        academic_qualifications: '',
        research_expertise: '',
        research_interests: '',
        photo_url: '',
        is_active: true,
      });
    }
    return () => {
      cancelled = true;
    };
  }, [isOpen, editingSupervisor, defaultCentreId, defaultCategory, centres]);

  const handleCentreSelect = (centreId: string) => {
    const selected = centres.find((c) => c.id === centreId);
    setForm((prev) => ({
      ...prev,
      research_centre_id: centreId,
      campus_or_college:
        !prev.campus_or_college.trim() && selected?.city_or_campus
          ? selected.city_or_campus
          : prev.campus_or_college,
    }));
  };

  const isPhoneRequired = form.faculty_category !== 'FACULTY_RESEARCHER';

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setErrMsg(null);

    if (form.full_name.trim().length < 2) {
      setErrMsg('Full name must be at least 2 characters.');
      return;
    }
    const phoneError = validatePhone(form.phone, isPhoneRequired);
    if (phoneError) {
      setErrMsg(phoneError);
      return;
    }
    const todayStr = new Date().toISOString().slice(0, 10);
    if (form.date_of_birth && form.date_of_birth > todayStr) {
      setErrMsg('Date of birth cannot be in the future.');
      return;
    }
    if (
      form.date_of_birth &&
      form.date_of_superannuation &&
      form.date_of_superannuation <= form.date_of_birth
    ) {
      setErrMsg('Date of superannuation must be after date of birth.');
      return;
    }

    const trimmedScopus = scopusId.trim();
    if (trimmedScopus && !/^\d{8,12}$/.test(trimmedScopus)) {
      setErrMsg('Scopus Author ID must be an 8 to 12-digit numeric identifier.');
      return;
    }

    const calculatedSup = calculateClientSuperannuation(form.date_of_birth);
    setSaving(true);
    try {
      const payload = {
        faculty_category: form.faculty_category,
        full_name: form.full_name.trim(),
        designation: form.designation.trim() || null,
        employee_or_faculty_code: form.employee_or_faculty_code.trim() || null,
        date_of_birth: form.date_of_birth || null,
        date_of_superannuation: form.date_of_superannuation || null,
        superannuation_override_reason:
          form.date_of_superannuation &&
          calculatedSup &&
          form.date_of_superannuation !== calculatedSup
            ? form.superannuation_override_reason.trim() || null
            : null,
        phone: form.phone.trim() || null,
        email: form.email.trim() || null,
        subject_id: form.subject_id || null,
        subject_ids: form.subject_ids,
        research_centre_id: form.research_centre_id || null,
        campus_or_college: form.campus_or_college.trim() || null,
        academic_qualifications: form.academic_qualifications.trim() || null,
        research_expertise: form.research_expertise.trim() || null,
        research_interests: form.research_interests.trim() || null,
        photo_url: form.photo_url.trim() || null,
      };
      let targetSupId = editingSupervisor?.id;
      if (editingSupervisor) {
        await anveshanService.updateSupervisor(editingSupervisor.id, {
          ...payload,
          is_active: form.is_active,
        });
      } else {
        const created = await anveshanService.createSupervisor(payload);
        targetSupId = created?.id;
      }

      const scopusChanged = trimmedScopus !== initialScopusId.trim();
      const alreadyVerifiedSame =
        scopusDetail?.verification_status === 'VERIFIED' && !scopusChanged;
      const requestedVerify = verifyScopusImmediately && !alreadyVerifiedSame;
      const toggledPublic =
        alreadyVerifiedSame && isScopusPublic !== Boolean(scopusDetail?.is_public_enabled);

      if (
        trimmedScopus &&
        targetSupId &&
        typeof anveshanService.linkSupervisorScopus === 'function' &&
        (!editingSupervisor || scopusChanged || requestedVerify || toggledPublic)
      ) {
        await anveshanService.linkSupervisorScopus(targetSupId, {
          scopus_author_id: trimmedScopus,
          verify_immediately: verifyScopusImmediately || alreadyVerifiedSame,
          is_public_enabled: isScopusPublic,
        });
      }

      await onSaved(
        editingSupervisor
          ? 'Supervisor profile updated.'
          : trimmedScopus
          ? 'Supervisor and Scopus Research Profile added to directory.'
          : 'Supervisor added to directory.'
      );
      onClose();
    } catch (err: unknown) {
      setErrMsg(err instanceof Error ? err.message : 'Unable to save supervisor.');
    } finally {
      setSaving(false);
    }
  };

  const handleSaveScopusOnly = async () => {
    if (!editingSupervisor || typeof anveshanService.linkSupervisorScopus !== 'function') return;
    const trimmedScopus = scopusId.trim();
    if (!/^\d{8,12}$/.test(trimmedScopus)) {
      setErrMsg('Scopus Author ID must be an 8 to 12-digit numeric identifier.');
      return;
    }
    setSavingScopusOnly(true);
    setErrMsg(null);
    setScopusOkMsg(null);
    try {
      const updated = await anveshanService.linkSupervisorScopus(editingSupervisor.id, {
        scopus_author_id: trimmedScopus,
        verify_immediately: verifyScopusImmediately,
        is_public_enabled: isScopusPublic,
      });
      setScopusDetail(updated);
      setInitialScopusId(trimmedScopus);
      setScopusOkMsg(`Scopus Author ID ${trimmedScopus} saved (${updated.verification_status}).`);
      await onSaved(`Scopus Author ID ${trimmedScopus} saved for ${editingSupervisor.full_name}.`);
    } catch (err: any) {
      setErrMsg(err?.response?.data?.message || err?.message || 'Unable to save Scopus Author ID.');
    } finally {
      setSavingScopusOnly(false);
    }
  };

  return (
    <Modal
      isOpen={isOpen}
      onClose={onClose}
      title={
        editingSupervisor
          ? form.faculty_category === 'FACULTY_RESEARCHER'
            ? 'Edit Faculty Researcher Profile'
            : 'Edit Supervisor Profile'
          : defaultCategory === 'FACULTY_RESEARCHER'
          ? 'Add Faculty Researcher'
          : 'Add Ph.D. Supervisor'
      }
      className="vyasa-modal--lg"
      footer={
        <>
          <Button type="button" variant="outline" onClick={onClose} disabled={saving}>
            Cancel
          </Button>
          <Button type="submit" form="phd-supervisor-form" variant="primary" isLoading={saving}>
            {editingSupervisor
              ? 'Save Changes'
              : form.faculty_category === 'FACULTY_RESEARCHER'
              ? 'Save Faculty Researcher'
              : 'Save Supervisor'}
          </Button>
        </>
      }
    >
      <form id="phd-supervisor-form" onSubmit={handleSubmit} className="phd-modal-form">
        {errMsg && <div className="phd-banner-error">{errMsg}</div>}

        <div className="phd-form-section">
          <h4 className="phd-form-section__title">Identity &amp; Service Details</h4>
          <div className="phd-form-grid">
            <div className="phd-field">
              <label htmlFor="sup-full-name">Full Name *</label>
              <input
                id="sup-full-name"
                required
                className="phd-input"
                placeholder="e.g. Prof. Meena Iyer"
                value={form.full_name}
                onChange={(e) => setForm({ ...form, full_name: e.target.value })}
              />
            </div>
            <div className="phd-field">
              <label htmlFor="sup-designation">Designation</label>
              <input
                id="sup-designation"
                className="phd-input"
                placeholder="e.g. Professor / Associate Professor"
                value={form.designation}
                onChange={(e) => setForm({ ...form, designation: e.target.value })}
              />
            </div>
            <div className="phd-field">
              <label htmlFor="sup-emp-code">Employee / Teacher Code</label>
              <input
                id="sup-emp-code"
                className="phd-input"
                placeholder="e.g. FAC-CS-101"
                value={form.employee_or_faculty_code}
                onChange={(e) => setForm({ ...form, employee_or_faculty_code: e.target.value })}
              />
            </div>
            <div className="phd-field">
              <label htmlFor="sup-dob">Date of Birth</label>
              <input
                id="sup-dob"
                type="date"
                max={new Date().toISOString().slice(0, 10)}
                className="phd-input"
                value={form.date_of_birth}
                onChange={(e) => {
                  const nextDob = e.target.value;
                  const calc = calculateClientSuperannuation(nextDob);
                  const prevCalc = calculateClientSuperannuation(form.date_of_birth);
                  setForm((prev) => ({
                    ...prev,
                    date_of_birth: nextDob,
                    date_of_superannuation:
                      !prev.date_of_superannuation || prev.date_of_superannuation === prevCalc
                        ? calc
                        : prev.date_of_superannuation,
                  }));
                }}
              />
            </div>
            <div className="phd-field">
              <label htmlFor="sup-superannuation">Date of Superannuation</label>
              <input
                id="sup-superannuation"
                type="date"
                className="phd-input"
                value={form.date_of_superannuation}
                onChange={(e) => setForm({ ...form, date_of_superannuation: e.target.value })}
              />
              {form.date_of_birth && (
                <div style={{ fontSize: '0.74rem', color: '#475569', marginTop: '0.2rem' }}>
                  Auto-calculated (Age 62):{' '}
                  <strong>{calculateClientSuperannuation(form.date_of_birth) || '—'}</strong>
                </div>
              )}
            </div>
            {allowCategorySelect && (
              <div className="phd-field">
                <label htmlFor="sup-faculty-category">Faculty Category</label>
                <select
                  id="sup-faculty-category"
                  className="phd-select"
                  value={form.faculty_category}
                  onChange={(e) =>
                    setForm({
                      ...form,
                      faculty_category: e.target.value as 'SUPERVISOR' | 'FACULTY_RESEARCHER',
                    })
                  }
                >
                  <option value="SUPERVISOR">Supervisor</option>
                  <option value="FACULTY_RESEARCHER">Faculty Researcher</option>
                </select>
              </div>
            )}
            {form.date_of_birth &&
              form.date_of_superannuation &&
              form.date_of_superannuation !== calculateClientSuperannuation(form.date_of_birth) && (
                <div className="phd-field phd-field--full">
                  <label htmlFor="sup-override-reason">Superannuation Override Reason</label>
                  <input
                    id="sup-override-reason"
                    className="phd-input"
                    placeholder="Reason why effective superannuation differs from DOB + 62 years"
                    value={form.superannuation_override_reason}
                    onChange={(e) =>
                      setForm({ ...form, superannuation_override_reason: e.target.value })
                    }
                  />
                </div>
              )}
            {editingSupervisor && (
              <div className="phd-field">
                <label htmlFor="sup-status">Directory Status</label>
                <select
                  id="sup-status"
                  className="phd-select"
                  value={form.is_active ? 'active' : 'inactive'}
                  onChange={(e) => setForm({ ...form, is_active: e.target.value === 'active' })}
                >
                  <option value="active">Active</option>
                  <option value="inactive">Inactive</option>
                </select>
              </div>
            )}
          </div>
        </div>

        <div className="phd-form-section">
          <h4 className="phd-form-section__title">Contact &amp; Academic Affiliation</h4>
          <div className="phd-form-grid">
            <div className="phd-field">
              <label htmlFor="sup-phone">
                {isPhoneRequired ? 'Contact Number *' : 'Contact Number (Optional)'}
              </label>
              <input
                id="sup-phone"
                required={isPhoneRequired}
                className="phd-input"
                placeholder="e.g. +91 9876543210"
                value={form.phone}
                onChange={(e) => setForm({ ...form, phone: e.target.value })}
              />
            </div>
            <div className="phd-field">
              <label htmlFor="sup-email">Email</label>
              <input
                id="sup-email"
                type="email"
                className="phd-input"
                placeholder="faculty@university.ac.in"
                value={form.email}
                onChange={(e) => setForm({ ...form, email: e.target.value })}
              />
            </div>
            <div className="phd-field phd-field--full">
              <MultiSubjectSelector
                id="sup-subject"
                label="Academic Subjects"
                subjects={subjects.map((s) => ({ id: s.subject_id, name: s.subject_name }))}
                selectedIds={form.subject_ids}
                primaryId={form.subject_id}
                onChange={(nextIds, nextPrimary) =>
                  setForm((prev) => ({
                    ...prev,
                    subject_ids: nextIds,
                    subject_id: nextPrimary,
                  }))
                }
              />
            </div>
            <div className="phd-field">
              <label htmlFor="sup-centre">Research Centre</label>
              <select
                id="sup-centre"
                className="phd-select"
                value={form.research_centre_id}
                onChange={(e) => handleCentreSelect(e.target.value)}
              >
                <option value="">Unassigned / Optional</option>
                {centres
                  .filter((c) => c.is_active || c.id === form.research_centre_id)
                  .map((c) => (
                    <option key={c.id} value={c.id}>
                      {c.name}
                      {c.city_or_campus ? ` (${c.city_or_campus})` : ''}
                    </option>
                  ))}
              </select>
            </div>
            <div className="phd-field phd-field--full">
              <label htmlFor="sup-campus">Campus / College</label>
              <input
                id="sup-campus"
                className="phd-input"
                placeholder="University campus or affiliated college name"
                value={form.campus_or_college}
                onChange={(e) => setForm({ ...form, campus_or_college: e.target.value })}
              />
            </div>
            <div className="phd-field">
              <label htmlFor="sup-qualifications">Academic Qualifications</label>
              <input
                id="sup-qualifications"
                className="phd-input"
                placeholder="e.g. Ph.D., M.Tech., NET"
                value={form.academic_qualifications}
                onChange={(e) => setForm({ ...form, academic_qualifications: e.target.value })}
              />
            </div>
            <div className="phd-field">
              <label htmlFor="sup-photo-url">Profile Photograph URL</label>
              <input
                id="sup-photo-url"
                className="phd-input"
                placeholder="https://... or /uploads/..."
                value={form.photo_url}
                onChange={(e) => setForm({ ...form, photo_url: e.target.value })}
              />
            </div>
            <div className="phd-field">
              <label htmlFor="sup-expertise">Research Expertise</label>
              <textarea
                id="sup-expertise"
                rows={2}
                className="phd-textarea"
                placeholder="Core methodological or domain expertise"
                value={form.research_expertise}
                onChange={(e) => setForm({ ...form, research_expertise: e.target.value })}
              />
            </div>
            <div className="phd-field">
              <label htmlFor="sup-interests">Research Interests</label>
              <textarea
                id="sup-interests"
                rows={2}
                className="phd-textarea"
                placeholder="Current research themes and focus areas"
                value={form.research_interests}
                onChange={(e) => setForm({ ...form, research_interests: e.target.value })}
              />
            </div>
          </div>
        </div>

        {scopusOkMsg && <div className="phd-banner-info">{scopusOkMsg}</div>}
        <ScopusProfileFormSection
          targetType={form.faculty_category}
          targetId={editingSupervisor?.id}
          scopusAuthorId={scopusId}
          onChangeScopusAuthorId={setScopusId}
          verifyImmediately={verifyScopusImmediately}
          onChangeVerifyImmediately={setVerifyScopusImmediately}
          isPublicEnabled={isScopusPublic}
          onChangeIsPublicEnabled={setIsScopusPublic}
          existingStatus={
            scopusDetail?.verification_status || editingSupervisor?.scopus_verification_status
          }
          existingVerifiedId={
            scopusDetail?.verified_scopus_id || editingSupervisor?.verified_scopus_id
          }
          existingPendingId={
            scopusDetail?.pending_review_scopus_id || editingSupervisor?.pending_scopus_id
          }
          sharedAcrossDirectories={
            scopusDetail?.shared_with_scholar ?? editingSupervisor?.scopus_shared_with_scholar
          }
          onSaveScopusOnly={editingSupervisor ? handleSaveScopusOnly : undefined}
          savingScopusOnly={savingScopusOnly}
        />
      </form>
    </Modal>
  );
};

interface CentreFormModalProps {
  isOpen: boolean;
  editingCentre: PhdResearchCentre | null;
  onClose: () => void;
  onSaved: (msg: string) => Promise<void>;
}

export const CentreFormModal: React.FC<CentreFormModalProps> = ({
  isOpen,
  editingCentre,
  onClose,
  onSaved,
}) => {
  const [form, setForm] = useState({
    name: '',
    centre_code: '',
    centre_type: 'UNIVERSITY_DEPARTMENT' as PhdResearchCentreType,
    city_or_campus: '',
    is_active: true,
  });
  const [saving, setSaving] = useState(false);
  const [errMsg, setErrMsg] = useState<string | null>(null);

  useEffect(() => {
    if (!isOpen) return;
    setErrMsg(null);
    if (editingCentre) {
      setForm({
        name: editingCentre.name || '',
        centre_code: editingCentre.centre_code || '',
        centre_type: editingCentre.centre_type,
        city_or_campus: editingCentre.city_or_campus || '',
        is_active: editingCentre.is_active,
      });
    } else {
      setForm({
        name: '',
        centre_code: '',
        centre_type: 'UNIVERSITY_DEPARTMENT',
        city_or_campus: '',
        is_active: true,
      });
    }
  }, [isOpen, editingCentre]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setErrMsg(null);
    if (form.name.trim().length < 2) {
      setErrMsg('Research centre name must be at least 2 characters.');
      return;
    }

    setSaving(true);
    try {
      if (editingCentre) {
        await anveshanService.updateResearchCentre(editingCentre.id, {
          name: form.name.trim(),
          centre_code: form.centre_code.trim() || null,
          centre_type: form.centre_type,
          city_or_campus: form.city_or_campus.trim() || null,
          is_active: form.is_active,
        });
        await onSaved('Research centre updated.');
      } else {
        await anveshanService.createResearchCentre({
          name: form.name.trim(),
          centre_code: form.centre_code.trim() || null,
          centre_type: form.centre_type,
          city_or_campus: form.city_or_campus.trim() || null,
        });
        await onSaved('Research centre added to directory.');
      }
      onClose();
    } catch (err: unknown) {
      setErrMsg(err instanceof Error ? err.message : 'Unable to save research centre.');
    } finally {
      setSaving(false);
    }
  };

  return (
    <Modal
      isOpen={isOpen}
      onClose={onClose}
      title={editingCentre ? 'Edit Research Centre' : 'Add Research Centre'}
      footer={
        <>
          <Button type="button" variant="outline" onClick={onClose} disabled={saving}>
            Cancel
          </Button>
          <Button type="submit" form="phd-centre-form" variant="primary" isLoading={saving}>
            {editingCentre ? 'Save Changes' : 'Save Research Centre'}
          </Button>
        </>
      }
    >
      <form id="phd-centre-form" onSubmit={handleSubmit} className="phd-modal-form">
        {errMsg && <div className="phd-banner-error">{errMsg}</div>}
        <div className="phd-form-grid">
          <div className="phd-field phd-field--full">
            <label htmlFor="rc-name">Centre Name *</label>
            <input
              id="rc-name"
              required
              className="phd-input"
              placeholder="e.g. School of Engineering & Technology"
              value={form.name}
              onChange={(e) => setForm({ ...form, name: e.target.value })}
            />
          </div>
          <div className="phd-field">
            <label htmlFor="rc-code">Centre Code</label>
            <input
              id="rc-code"
              className="phd-input"
              placeholder="e.g. RC-UIET"
              value={form.centre_code}
              onChange={(e) => setForm({ ...form, centre_code: e.target.value })}
            />
          </div>
          <div className="phd-field">
            <label htmlFor="rc-type">Centre Type</label>
            <select
              id="rc-type"
              className="phd-select"
              value={form.centre_type}
              onChange={(e) =>
                setForm({ ...form, centre_type: e.target.value as PhdResearchCentreType })
              }
            >
              <option value="UNIVERSITY_DEPARTMENT">University Department</option>
              <option value="AFFILIATED_COLLEGE_CENTRE">Affiliated College Centre</option>
              <option value="OTHER">Other</option>
            </select>
          </div>
          <div className="phd-field phd-field--full">
            <label htmlFor="rc-campus">Campus / College</label>
            <input
              id="rc-campus"
              className="phd-input"
              placeholder="e.g. Main Campus, Kanpur or Affiliated College Name"
              value={form.city_or_campus}
              onChange={(e) => setForm({ ...form, city_or_campus: e.target.value })}
            />
          </div>
          {editingCentre && (
            <div className="phd-field">
              <label htmlFor="rc-status">Status</label>
              <select
                id="rc-status"
                className="phd-select"
                value={form.is_active ? 'active' : 'inactive'}
                onChange={(e) => setForm({ ...form, is_active: e.target.value === 'active' })}
              >
                <option value="active">Active</option>
                <option value="inactive">Inactive</option>
              </select>
            </div>
          )}
        </div>
      </form>
    </Modal>
  );
};

type SupervisorScholarTab = 'current' | 'previous' | 'completed';

interface SupervisorProfileModalProps {
  supervisor: PhdSupervisor | null;
  canManage: boolean;
  onClose: () => void;
  onEdit: (sup: PhdSupervisor) => void;
  onOpenCentre: (centreId: string) => void;
  onOpenScholar?: (scholarId: string) => void;
  onScopusUpdated?: () => void;
}

export const SupervisorProfileModal: React.FC<SupervisorProfileModalProps> = ({
  supervisor,
  canManage,
  onClose,
  onEdit,
  onOpenCentre,
  onOpenScholar,
  onScopusUpdated,
}) => {
  const [detail, setDetail] = useState<AnveshanSupervisorDetail | null>(null);
  const [scopusDetail, setScopusDetail] = useState<ScholarScopusDetail | null>(null);
  const [scopusBusy, setScopusBusy] = useState(false);
  const [scopusFeedback, setScopusFeedback] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [scholarTab, setScholarTab] = useState<SupervisorScholarTab>('current');

  useEffect(() => {
    if (!supervisor) {
      setDetail(null);
      setScopusDetail(null);
      setScopusFeedback(null);
      return;
    }
    setScholarTab('current');
    setDetail(supervisor);
    setScopusFeedback(null);
    let cancelled = false;
    setLoading(true);
    anveshanService
      .getSupervisor(supervisor.id)
      .then((res) => {
        if (!cancelled) setDetail(res);
      })
      .catch(() => {
        // Keep passed supervisor record if detail fetch is unavailable
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    if (typeof anveshanService.getSupervisorScopus === 'function') {
      anveshanService
        .getSupervisorScopus(supervisor.id)
        .then((sc) => {
          if (!cancelled) setScopusDetail(sc);
        })
        .catch(() => {
          // Optional Scopus profile endpoint
        });
    }
    return () => {
      cancelled = true;
    };
  }, [supervisor]);

  const activeSup = detail || supervisor;

  const handleSupervisorScopusSync = async () => {
    if (!activeSup || typeof anveshanService.syncSupervisorScopus !== 'function') return;
    setScopusBusy(true);
    setScopusFeedback(null);
    try {
      const updated = await anveshanService.syncSupervisorScopus(activeSup.id);
      setScopusDetail(updated);
      setScopusFeedback('Scopus metrics refreshed successfully.');
      onScopusUpdated?.();
    } catch (err: any) {
      setScopusFeedback(err?.response?.data?.message || err?.message || 'Unable to refresh Scopus data.');
    } finally {
      setScopusBusy(false);
    }
  };

  const handleSupervisorScopusVerify = async (approve: boolean) => {
    if (!activeSup || typeof anveshanService.verifySupervisorScopus !== 'function') return;
    setScopusBusy(true);
    setScopusFeedback(null);
    try {
      const updated = await anveshanService.verifySupervisorScopus(activeSup.id, {
        approve,
        is_public_enabled: true,
      });
      setScopusDetail(updated);
      setScopusFeedback(approve ? 'Supervisor Scopus Author ID verified.' : 'Pending Scopus ID rejected.');
      onScopusUpdated?.();
    } catch (err: any) {
      setScopusFeedback(err?.response?.data?.message || err?.message || 'Unable to verify Scopus ID.');
    } finally {
      setScopusBusy(false);
    }
  };

  const metrics = activeSup?.scholar_metrics || {
    currently_guided: activeSup?.candidate_count ?? 0,
    previously_guided: 0,
    completed_awarded: 0,
    total_scholars: activeSup?.candidate_count ?? 0,
  };
  const currentList: SupervisorScholarItem[] = detail?.currently_guided_scholars || [];
  const previousList: SupervisorScholarItem[] = detail?.previously_guided_scholars || [];
  const completedList: SupervisorScholarItem[] = detail?.completed_scholars || [];
  const activeScholarRows =
    scholarTab === 'current'
      ? currentList
      : scholarTab === 'previous'
      ? previousList
      : completedList;

  return (
    <Modal
      isOpen={Boolean(supervisor)}
      onClose={onClose}
      title="Supervisor Profile"
      className="vyasa-modal--lg"
      footer={
        <>
          <Button type="button" variant="outline" onClick={onClose}>
            Close
          </Button>
          {canManage && activeSup && (
            <Button
              type="button"
              variant="primary"
              onClick={() => {
                onClose();
                onEdit(activeSup);
              }}
            >
              Edit Supervisor
            </Button>
          )}
        </>
      }
    >
      {activeSup && (
        <div className="phd-modal-form">
          <div className="phd-profile-banner">
            <div>
              <h3 style={{ margin: 0, fontSize: '1.1rem', color: '#0f2b48' }}>
                {activeSup.full_name}
              </h3>
              <div style={{ fontSize: '0.85rem', color: '#475569', marginTop: '0.2rem' }}>
                {activeSup.designation || 'Faculty Supervisor'}
                {activeSup.employee_or_faculty_code
                  ? ` • Code: ${activeSup.employee_or_faculty_code}`
                  : ''}
              </div>
            </div>
            <div style={{ display: 'flex', gap: '0.4rem', alignItems: 'center' }}>
              <Badge variant={activeSup.is_active ? 'success' : 'neutral'} size="sm">
                {activeSup.is_active ? 'Active' : 'Inactive'}
              </Badge>
              {loading && <Badge variant="neutral" size="sm">Syncing...</Badge>}
            </div>
          </div>

          <div className="phd-form-section">
            <h4 className="phd-form-section__title">Academic &amp; Research Centre Affiliation</h4>
            <dl className="phd-meta-dl">
              <div>
                <dt>Subjects</dt>
                <dd>
                  {activeSup.subject_names && activeSup.subject_names.length > 0 ? (
                    <div className="flex flex-wrap gap-1">
                      {activeSup.subject_names.map((sn) => (
                        <Badge
                          key={sn}
                          variant={sn === activeSup.subject_name ? 'primary' : 'neutral'}
                          size="sm"
                        >
                          {sn}
                          {sn === activeSup.subject_name ? ' (Primary)' : ''}
                        </Badge>
                      ))}
                    </div>
                  ) : (
                    activeSup.subject_name || 'Not specified'
                  )}
                </dd>
              </div>
              <div>
                <dt>Campus / College</dt>
                <dd>
                  {activeSup.campus_or_college || activeSup.research_centre_campus || 'Not specified'}
                </dd>
              </div>
              <div>
                <dt>Research Centre</dt>
                <dd>
                  {activeSup.research_centre_id && activeSup.research_centre_name ? (
                    <button
                      type="button"
                      className="phd-link-btn"
                      onClick={() => {
                        onClose();
                        onOpenCentre(activeSup.research_centre_id as string);
                      }}
                    >
                      {activeSup.research_centre_name}
                    </button>
                  ) : (
                    'Unassigned'
                  )}
                </dd>
              </div>
              <div>
                <dt>Linked Ph.D. Candidates</dt>
                <dd>{activeSup.candidate_count ?? 0}</dd>
              </div>
            </dl>
          </div>

          <div className="phd-form-section">
            <h4 className="phd-form-section__title">Contact &amp; Service Dates (Authorized Internal View)</h4>
            <dl className="phd-meta-dl">
              <div>
                <dt>Contact Number</dt>
                <dd>{activeSup.phone || 'Not recorded'}</dd>
              </div>
              <div>
                <dt>Email</dt>
                <dd>{activeSup.email || 'Not recorded'}</dd>
              </div>
              <div>
                <dt>Date of Birth</dt>
                <dd>{formatDateDisplay(activeSup.date_of_birth)}</dd>
              </div>
              <div>
                <dt>Date of Superannuation</dt>
                <dd>{formatDateDisplay(activeSup.date_of_superannuation)}</dd>
              </div>
            </dl>
          </div>

          <div className="phd-form-section" data-testid="supervisor-profile-scopus-section">
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: '0.5rem', flexWrap: 'wrap', marginBottom: '0.45rem' }}>
              <h4 className="phd-form-section__title" style={{ margin: 0 }}>
                Scopus Research Profile (Source: Scopus / Elsevier)
              </h4>
              <div style={{ display: 'flex', gap: '0.35rem', alignItems: 'center', flexWrap: 'wrap' }}>
                <Badge
                  variant={
                    (scopusDetail?.verification_status || activeSup.scopus_verification_status) === 'VERIFIED'
                      ? 'success'
                      : (scopusDetail?.verification_status || activeSup.scopus_verification_status) === 'CONFLICT'
                      ? 'danger'
                      : 'neutral'
                  }
                  size="sm"
                >
                  {scopusDetail?.verification_status || activeSup.scopus_verification_status || 'UNLINKED'}
                </Badge>
                {(scopusDetail?.shared_with_scholar || activeSup.scopus_shared_with_scholar) && (
                  <Badge variant="info" size="sm">
                    Shared with Research Scholars Directory
                  </Badge>
                )}
              </div>
            </div>
            {scopusFeedback && (
              <div className="phd-banner-info" style={{ marginBottom: '0.5rem' }}>
                {scopusFeedback}
              </div>
            )}
            <dl className="phd-meta-dl">
              <div>
                <dt>Verified Scopus Author ID</dt>
                <dd style={{ fontFamily: 'monospace' }}>
                  {scopusDetail?.verified_scopus_id || activeSup.verified_scopus_id || '—'}
                </dd>
              </div>
              <div>
                <dt>Scopus Author Name</dt>
                <dd>{scopusDetail?.scopus_author_name || '—'}</dd>
              </div>
              <div>
                <dt>Documents</dt>
                <dd>{scopusDetail?.total_publications ?? activeSup.scopus_total_publications ?? '—'}</dd>
              </div>
              <div>
                <dt>Citations</dt>
                <dd>{scopusDetail?.total_citations ?? activeSup.scopus_total_citations ?? '—'}</dd>
              </div>
              <div>
                <dt>h-index</dt>
                <dd>{scopusDetail?.h_index ?? activeSup.scopus_h_index ?? '—'}</dd>
              </div>
              <div>
                <dt>Last Synced</dt>
                <dd>
                  {scopusDetail?.last_successful_sync_at
                    ? new Date(scopusDetail.last_successful_sync_at).toLocaleDateString('en-IN')
                    : '—'}
                </dd>
              </div>
            </dl>
            {canManage && (
              <div style={{ display: 'flex', gap: '0.5rem', flexWrap: 'wrap', marginTop: '0.55rem' }}>
                {(scopusDetail?.verification_status || activeSup.scopus_verification_status) === 'VERIFIED' && (
                  <Button
                    type="button"
                    size="sm"
                    variant="outline"
                    onClick={handleSupervisorScopusSync}
                    disabled={scopusBusy}
                  >
                    {scopusBusy ? 'Refreshing...' : 'Refresh Scopus Data'}
                  </Button>
                )}
                {(scopusDetail?.pending_review_scopus_id || activeSup.pending_scopus_id) && (
                  <>
                    <Button
                      type="button"
                      size="sm"
                      variant="primary"
                      onClick={() => handleSupervisorScopusVerify(true)}
                      disabled={scopusBusy}
                    >
                      Approve &amp; Verify Scopus ID
                    </Button>
                    <Button
                      type="button"
                      size="sm"
                      variant="outline"
                      onClick={() => handleSupervisorScopusVerify(false)}
                      disabled={scopusBusy}
                    >
                      Reject Pending ID
                    </Button>
                  </>
                )}
                <Button
                  type="button"
                  size="sm"
                  variant="outline"
                  onClick={() => {
                    onClose();
                    onEdit(activeSup);
                  }}
                >
                  {scopusDetail?.verified_scopus_id || activeSup.verified_scopus_id
                    ? 'Edit Scopus ID'
                    : 'Link Scopus ID'}
                </Button>
              </div>
            )}
          </div>

          {canManage && (
            <PublicVisibilitySettingsSection
              targetType="SUPERVISOR"
              targetId={activeSup.id}
              canManage={canManage}
              onUpdated={() => onScopusUpdated?.()}
            />
          )}

          <div className="phd-form-section">
            <h4 className="phd-form-section__title">Research Scholars Summary</h4>
            <div className="phd-kpi-grid" style={{ marginBottom: '0.85rem', gridTemplateColumns: 'repeat(4, minmax(0, 1fr))' }}>
              <div className="phd-kpi-card phd-kpi-card--teal">
                <div className="phd-kpi-label">Currently Guided Scholars</div>
                <div className="phd-kpi-value">{metrics.currently_guided}</div>
              </div>
              <div className="phd-kpi-card">
                <div className="phd-kpi-label">Previously Guided Scholars</div>
                <div className="phd-kpi-value">{metrics.previously_guided}</div>
              </div>
              <div className="phd-kpi-card phd-kpi-card--gold">
                <div className="phd-kpi-label">Completed / Awarded Scholars</div>
                <div className="phd-kpi-value">{metrics.completed_awarded}</div>
              </div>
              <div className="phd-kpi-card">
                <div className="phd-kpi-label">Total Scholars</div>
                <div className="phd-kpi-value">{metrics.total_scholars}</div>
              </div>
            </div>

            <div style={{ display: 'flex', gap: '0.5rem', flexWrap: 'wrap', marginBottom: '0.75rem' }}>
              <Button
                type="button"
                variant={scholarTab === 'current' ? 'primary' : 'outline'}
                size="sm"
                onClick={() => setScholarTab('current')}
              >
                Currently Guided ({currentList.length})
              </Button>
              <Button
                type="button"
                variant={scholarTab === 'previous' ? 'primary' : 'outline'}
                size="sm"
                onClick={() => setScholarTab('previous')}
              >
                Previously Guided ({previousList.length})
              </Button>
              <Button
                type="button"
                variant={scholarTab === 'completed' ? 'primary' : 'outline'}
                size="sm"
                onClick={() => setScholarTab('completed')}
              >
                Completed / Awarded ({completedList.length})
              </Button>
            </div>

            {activeScholarRows.length === 0 ? (
              <EmptyState
                title="No scholars in this category"
                description="No scholar records matched the selected supervision category."
              />
            ) : (
              <div className="phd-table-scroll">
                <table className="phd-table">
                  <thead>
                    <tr>
                      <th>Scholar</th>
                      <th>Subject &amp; Centre</th>
                      <th>Timeline</th>
                      <th>Status</th>
                    </tr>
                  </thead>
                  <tbody>
                    {activeScholarRows.map((sc, idx) => (
                      <tr key={`${sc.scholar_id}-${idx}`}>
                        <td>
                          {onOpenScholar ? (
                            <button
                              type="button"
                              className="phd-link-btn"
                              onClick={() => {
                                onClose();
                                onOpenScholar(sc.scholar_id);
                              }}
                            >
                              {sc.scholar_name}
                            </button>
                          ) : (
                            <strong>{sc.scholar_name}</strong>
                          )}
                          <div style={{ fontSize: '0.76rem', color: '#64748b' }}>
                            {sc.registration_number || 'Registration pending'}
                          </div>
                        </td>
                        <td>
                          <div>{sc.subject_name || '—'}</div>
                          <div style={{ fontSize: '0.76rem', color: '#64748b' }}>
                            {sc.research_centre_name || '—'}
                          </div>
                        </td>
                        <td>
                          <div>From: {formatDateDisplay(sc.assigned_from)}</div>
                          {sc.ended_at && (
                            <div style={{ fontSize: '0.76rem', color: '#64748b' }}>
                              Until: {formatDateDisplay(sc.ended_at)}
                            </div>
                          )}
                          {sc.award_or_completion_date && (
                            <div style={{ fontSize: '0.76rem', color: '#15803d' }}>
                              Completed: {formatDateDisplay(sc.award_or_completion_date)}
                            </div>
                          )}
                        </td>
                        <td>
                          <Badge variant="info" size="sm">
                            {SCHOLAR_STATUS_LABELS[sc.research_status] || sc.research_status}
                          </Badge>
                          {sc.change_reason && scholarTab === 'previous' && (
                            <div style={{ fontSize: '0.74rem', color: '#64748b', marginTop: '0.2rem' }}>
                              {sc.change_reason}
                            </div>
                          )}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        </div>
      )}
    </Modal>
  );
};

interface ResearchCentreProfileModalProps {
  centre: PhdResearchCentre | null;
  canManage: boolean;
  onClose: () => void;
  onEdit: (centre: PhdResearchCentre) => void;
  onOpenSupervisor: (sup: PhdSupervisor) => void;
  onAddSupervisorToCentre: (centreId: string) => void;
  onOpenScholar?: (scholarId: string) => void;
}

export const ResearchCentreProfileModal: React.FC<ResearchCentreProfileModalProps> = ({
  centre,
  canManage,
  onClose,
  onEdit,
  onOpenSupervisor,
  onAddSupervisorToCentre,
  onOpenScholar,
}) => {
  const [detail, setDetail] = useState<PhdResearchCentreDetail | null>(null);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    if (!centre) {
      setDetail(null);
      return;
    }
    let cancelled = false;
    setLoading(true);
    anveshanService
      .getResearchCentre(centre.id)
      .then((res) => {
        if (!cancelled) setDetail(res);
      })
      .catch(() => {
        if (!cancelled) {
          setDetail({ ...centre, supervisors: [], scholars: [] });
        }
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [centre]);

  const activeCentre = detail || centre;
  const linkedSupervisors = detail?.supervisors || [];
  const linkedScholars = detail?.scholars || [];
  const centreMetrics = detail?.scholar_metrics || activeCentre?.scholar_metrics || {
    total_scholars: activeCentre?.candidate_count ?? 0,
    currently_registered: activeCentre?.candidate_count ?? 0,
    completed_scholars: 0,
    associated_supervisors: activeCentre?.supervisor_count ?? 0,
  };

  return (
    <Modal
      isOpen={Boolean(centre)}
      onClose={onClose}
      title="Research Centre Profile"
      className="vyasa-modal--lg"
      footer={
        <>
          <Button type="button" variant="outline" onClick={onClose}>
            Close
          </Button>
          {canManage && activeCentre && (
            <>
              <Button
                type="button"
                variant="outline"
                onClick={() => {
                  onClose();
                  onAddSupervisorToCentre(activeCentre.id);
                }}
              >
                + Add Supervisor
              </Button>
              <Button
                type="button"
                variant="primary"
                onClick={() => {
                  onClose();
                  onEdit(activeCentre);
                }}
              >
                Edit Centre
              </Button>
            </>
          )}
        </>
      }
    >
      {activeCentre && (
        <div className="phd-modal-form">
          <div className="phd-profile-banner">
            <div>
              <h3 style={{ margin: 0, fontSize: '1.1rem', color: '#0f2b48' }}>
                {activeCentre.name}
              </h3>
              <div style={{ fontSize: '0.85rem', color: '#475569', marginTop: '0.2rem' }}>
                {CENTRE_TYPE_LABELS[activeCentre.centre_type] || activeCentre.centre_type}
                {activeCentre.centre_code ? ` • Code: ${activeCentre.centre_code}` : ''}
              </div>
            </div>
            <Badge variant={activeCentre.is_active ? 'success' : 'neutral'} size="sm">
              {activeCentre.is_active ? 'Active' : 'Inactive'}
            </Badge>
          </div>

          <dl className="phd-meta-dl">
            <div>
              <dt>Campus / College</dt>
              <dd>{activeCentre.city_or_campus || 'Not specified'}</dd>
            </div>
            <div>
              <dt>Total Supervisors</dt>
              <dd>{activeCentre.supervisor_count ?? (detail ? linkedSupervisors.length : centreMetrics.associated_supervisors)}</dd>
            </div>
            <div>
              <dt>Active Supervisors</dt>
              <dd>{activeCentre.active_supervisor_count ?? linkedSupervisors.filter((s) => s.is_active).length}</dd>
            </div>
            <div>
              <dt>Total PhD Candidates</dt>
              <dd>{activeCentre.candidate_count ?? centreMetrics.total_scholars}</dd>
            </div>
            <div>
              <dt>Applicant Profiles Linked</dt>
              <dd>{activeCentre.applicant_profile_count ?? 0}</dd>
            </div>
            <div>
              <dt>Currently Registered Scholars</dt>
              <dd>{centreMetrics.currently_registered}</dd>
            </div>
            <div>
              <dt>Completed Scholars</dt>
              <dd>{centreMetrics.completed_scholars}</dd>
            </div>
          </dl>

          <div className="phd-form-section">
            <h4 className="phd-form-section__title">
              Associated Ph.D. Supervisors ({loading ? '...' : linkedSupervisors.length})
            </h4>

            {loading ? (
              <div style={{ fontSize: '0.86rem', color: '#64748b' }}>
                Loading linked supervisors...
              </div>
            ) : linkedSupervisors.length === 0 ? (
              <EmptyState
                title="No supervisors assigned"
                description="No supervisors are currently linked to this research centre."
              />
            ) : (
              <div className="phd-table-scroll">
                <table className="phd-table">
                  <thead>
                    <tr>
                      <th>Supervisor</th>
                      <th>Code</th>
                      <th>Subject</th>
                      <th>Contact</th>
                      <th>Status</th>
                    </tr>
                  </thead>
                  <tbody>
                    {linkedSupervisors.map((sup) => (
                      <tr key={sup.id}>
                        <td>
                          <button
                            type="button"
                            className="phd-link-btn"
                            onClick={() => {
                              onClose();
                              onOpenSupervisor(sup);
                            }}
                          >
                            {sup.full_name}
                          </button>
                          <div style={{ fontSize: '0.78rem', color: '#64748b' }}>
                            {sup.designation || 'Faculty'}
                          </div>
                        </td>
                        <td>{sup.employee_or_faculty_code || '—'}</td>
                        <td>{sup.subject_name || '—'}</td>
                        <td>
                          <div>{sup.phone || '—'}</div>
                          <div style={{ fontSize: '0.76rem', color: '#64748b' }}>
                            {sup.email || ''}
                          </div>
                        </td>
                        <td>
                          <Badge variant={sup.is_active ? 'success' : 'neutral'} size="sm">
                            {sup.is_active ? 'Active' : 'Inactive'}
                          </Badge>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>

          <div className="phd-form-section">
            <h4 className="phd-form-section__title">
              Associated Research Scholars ({loading ? '...' : linkedScholars.length})
            </h4>
            {loading ? (
              <div style={{ fontSize: '0.86rem', color: '#64748b' }}>
                Loading linked research scholars...
              </div>
            ) : linkedScholars.length === 0 ? (
              <EmptyState
                title="No scholars assigned"
                description="No research scholars are currently linked to this research centre."
              />
            ) : (
              <div className="phd-table-scroll">
                <table className="phd-table">
                  <thead>
                    <tr>
                      <th>Scholar</th>
                      <th>Subject</th>
                      <th>Supervisor</th>
                      <th>Year</th>
                      <th>Status</th>
                    </tr>
                  </thead>
                  <tbody>
                    {linkedScholars.map((sc) => (
                      <tr key={sc.scholar_id}>
                        <td>
                          {onOpenScholar ? (
                            <button
                              type="button"
                              className="phd-link-btn"
                              onClick={() => {
                                onClose();
                                onOpenScholar(sc.scholar_id);
                              }}
                            >
                              {sc.scholar_name}
                            </button>
                          ) : (
                            <strong>{sc.scholar_name}</strong>
                          )}
                          <div style={{ fontSize: '0.76rem', color: '#64748b' }}>
                            {sc.registration_number || 'Registration pending'}
                          </div>
                        </td>
                        <td>{sc.subject_name || '—'}</td>
                        <td>{sc.supervisor_name || 'Unassigned'}</td>
                        <td>{sc.registration_year ?? '—'}</td>
                        <td>
                          <Badge variant="info" size="sm">
                            {SCHOLAR_STATUS_LABELS[sc.research_status] || sc.research_status}
                          </Badge>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        </div>
      )}
    </Modal>
  );
};

export type CentreLifecycleAction = 'deactivate' | 'activate' | 'delete';

interface CentreLifecycleConfirmModalProps {
  centre: PhdResearchCentre | null;
  action: CentreLifecycleAction | null;
  onClose: () => void;
  onSuccess: () => void;
}

export const CentreLifecycleConfirmModal: React.FC<CentreLifecycleConfirmModalProps> = ({
  centre,
  action,
  onClose,
  onSuccess,
}) => {
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    setError(null);
    setSubmitting(false);
  }, [centre, action]);

  if (!centre || !action) return null;

  const supCount = centre.supervisor_count ?? 0;
  const activeSupCount = centre.active_supervisor_count ?? 0;
  const candCount = centre.candidate_count ?? 0;
  const appCount = centre.applicant_profile_count ?? 0;
  const hasReferences = supCount > 0 || candCount > 0 || appCount > 0;

  const title =
    action === 'deactivate'
      ? 'Deactivate Research Centre'
      : action === 'activate'
        ? 'Activate Research Centre'
        : 'Permanently Delete Research Centre';

  const handleConfirm = async () => {
    setSubmitting(true);
    setError(null);
    try {
      if (action === 'deactivate') {
        await anveshanService.setResearchCentreStatus(centre.id, false);
      } else if (action === 'activate') {
        await anveshanService.setResearchCentreStatus(centre.id, true);
      } else {
        await anveshanService.deleteResearchCentre(centre.id);
      }
      onSuccess();
      onClose();
    } catch (err: unknown) {
      setError(getErrorMessage(err));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <Modal
      isOpen={Boolean(centre && action)}
      onClose={onClose}
      title={title}
      footer={
        <>
          <Button variant="outline" size="sm" onClick={onClose} disabled={submitting}>
            Cancel
          </Button>
          {action === 'delete' ? (
            <Button
              variant="saffron"
              size="sm"
              onClick={handleConfirm}
              disabled={submitting || hasReferences}
            >
              {submitting ? 'Deleting...' : 'Confirm Permanent Delete'}
            </Button>
          ) : (
            <Button
              variant={action === 'deactivate' ? 'saffron' : 'primary'}
              size="sm"
              onClick={handleConfirm}
              disabled={submitting}
            >
              {submitting
                ? action === 'deactivate'
                  ? 'Deactivating...'
                  : 'Activating...'
                : action === 'deactivate'
                  ? 'Confirm Deactivate'
                  : 'Confirm Activate'}
            </Button>
          )}
        </>
      }
    >
      <div className="phd-modal-form">
        {error && (
          <div
            role="alert"
            style={{
              padding: '0.75rem 1rem',
              borderRadius: '0.5rem',
              backgroundColor: '#fef2f2',
              border: '1px solid #fecaca',
              color: '#991b1b',
              fontSize: '0.88rem',
            }}
          >
            <strong>Action Could Not Be Completed:</strong> {error}
          </div>
        )}

        <div className="phd-profile-banner">
          <div>
            <h4 style={{ margin: 0, color: '#0f2b48' }}>{centre.name}</h4>
            <div style={{ fontSize: '0.82rem', color: '#475569', marginTop: '0.15rem' }}>
              {CENTRE_TYPE_LABELS[centre.centre_type] || centre.centre_type}
              {centre.centre_code ? ` • Code: ${centre.centre_code}` : ''}
            </div>
          </div>
          <Badge variant={centre.is_active ? 'success' : 'neutral'} size="sm">
            {centre.is_active ? 'Active' : 'Inactive'}
          </Badge>
        </div>

        <dl className="phd-meta-dl">
          <div>
            <dt>Total Supervisors</dt>
            <dd>{supCount}</dd>
          </div>
          <div>
            <dt>Active Supervisors</dt>
            <dd>{activeSupCount}</dd>
          </div>
          <div>
            <dt>Total PhD Candidates</dt>
            <dd>{candCount}</dd>
          </div>
          <div>
            <dt>Applicant Profiles Linked</dt>
            <dd>{appCount}</dd>
          </div>
        </dl>

        {action === 'deactivate' && (
          <div
            style={{
              padding: '0.75rem 1rem',
              borderRadius: '0.5rem',
              backgroundColor: '#fffbeb',
              border: '1px solid #fde68a',
              color: '#92400e',
              fontSize: '0.88rem',
            }}
          >
            <div style={{ fontWeight: 600, marginBottom: '0.2rem' }}>Historical Records Preserved</div>
            Deactivating this research centre sets its status to Inactive and excludes it from new supervisor or scholar selections. It does{' '}
            <strong>not</strong> delete historical records, supervisors, scholars, applicants, or PhD candidates, and preserves all existing relationships.
          </div>
        )}

        {action === 'activate' && (
          <div
            style={{
              padding: '0.75rem 1rem',
              borderRadius: '0.5rem',
              backgroundColor: '#eff6ff',
              border: '1px solid #bfdbfe',
              color: '#1e40af',
              fontSize: '0.88rem',
            }}
          >
            <div style={{ fontWeight: 600, marginBottom: '0.2rem' }}>Restore Active Status</div>
            Activating this research centre restores its Active status and makes it available for new assignments without modifying any linked records.
          </div>
        )}

        {action === 'delete' && hasReferences && (
          <div
            role="alert"
            style={{
              padding: '0.75rem 1rem',
              borderRadius: '0.5rem',
              backgroundColor: '#fef2f2',
              border: '1px solid #fecaca',
              color: '#991b1b',
              fontSize: '0.88rem',
            }}
          >
            <div style={{ fontWeight: 600, marginBottom: '0.2rem' }}>Deletion Blocked — Linked Records Exist</div>
            This research centre is still referenced by existing records and cannot be permanently deleted. Please use <strong>Deactivate</strong> instead to preserve historical associations.
          </div>
        )}

        {action === 'delete' && !hasReferences && (
          <div
            style={{
              padding: '0.75rem 1rem',
              borderRadius: '0.5rem',
              backgroundColor: '#fffbeb',
              border: '1px solid #fde68a',
              color: '#92400e',
              fontSize: '0.88rem',
            }}
          >
            <div style={{ fontWeight: 600, marginBottom: '0.2rem' }}>Permanent Deletion Warning</div>
            This research centre has zero linked supervisors, PhD candidates, or applicant profiles. Permanent deletion will remove this record from the database and cannot be undone.
          </div>
        )}
      </div>
    </Modal>
  );
};
