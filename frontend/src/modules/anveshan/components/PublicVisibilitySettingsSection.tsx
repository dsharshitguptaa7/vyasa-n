import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import { Badge, Button, EmptyState } from '@vyasa/ui';
import { config } from '../../../config';
import { anveshanService } from '../services/anveshanService';
import {
  ManagerPublicSettings,
  ManagerSupervisorGovernance,
} from '../types/publicRepository';
import '../pages/anveshanPublicRepository.css';

export type GovernanceSectionId =
  | 'overview'
  | 'background'
  | 'research'
  | 'identifiers'
  | 'publications'
  | 'supervision'
  | 'projects'
  | 'ip'
  | 'awards'
  | 'cv';

interface PublicVisibilitySettingsSectionProps {
  targetType: 'SUPERVISOR' | 'FACULTY_RESEARCHER' | 'SCHOLAR';
  targetId: string;
  canManage: boolean;
  onUpdated?: (settings: ManagerPublicSettings) => void;
}

const GOVERNANCE_SECTIONS: Array<{ id: GovernanceSectionId; num: string; label: string }> = [
  { id: 'overview', num: '01', label: 'Overview' },
  { id: 'background', num: '02', label: 'Academic Background' },
  { id: 'research', num: '03', label: 'Research & Specialization' },
  { id: 'identifiers', num: '04', label: 'Research Identifiers' },
  { id: 'publications', num: '05', label: 'Publications' },
  { id: 'supervision', num: '06', label: 'Ph.D. Supervision' },
  { id: 'projects', num: '07', label: 'Projects & Grants' },
  { id: 'ip', num: '08', label: 'Patents & Consultancy' },
  { id: 'awards', num: '09', label: 'Awards & Memberships' },
  { id: 'cv', num: '10', label: 'CV & Documents' },
];

export const PublicVisibilitySettingsSection: React.FC<PublicVisibilitySettingsSectionProps> = ({
  targetType,
  targetId,
  canManage,
  onUpdated,
}) => {
  const isFaculty = targetType === 'SUPERVISOR' || targetType === 'FACULTY_RESEARCHER';
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [errMsg, setErrMsg] = useState<string | null>(null);
  const [okMsg, setOkMsg] = useState<string | null>(null);
  const [settings, setSettings] = useState<ManagerPublicSettings | null>(null);
  const [governance, setGovernance] = useState<ManagerSupervisorGovernance | null>(null);
  const [activeSection, setActiveSection] = useState<GovernanceSectionId>('overview');
  const [cvReviewNote, setCvReviewNote] = useState('');
  const [cvBusy, setCvBusy] = useState(false);

  const [form, setForm] = useState({
    is_public_visible: false,
    public_photo_url: '',
    is_photo_public: false,
    academic_qualifications: '',
    is_qualifications_public: false,
    research_interests: '',
    research_expertise: '',
    is_interests_public: false,
    is_co_supervisor_public: false,
    research_achievements: '',
    is_achievements_public: false,
    public_bio: '',
    review_notes: '',
    is_identifiers_public: true,
    is_projects_public: false,
    is_ip_public: false,
    is_awards_public: false,
    is_historical_scholars_public: false,
  });

  const hydrateFromSettings = useCallback((res: ManagerPublicSettings) => {
    setSettings(res);
    setForm({
      is_public_visible: Boolean(res.is_public_visible),
      public_photo_url: res.public_photo_url || '',
      is_photo_public: Boolean(res.is_photo_public),
      academic_qualifications: res.academic_qualifications || '',
      is_qualifications_public: Boolean(res.is_qualifications_public),
      research_interests: res.research_interests || '',
      research_expertise: res.research_expertise || '',
      is_interests_public: Boolean(res.is_interests_public),
      is_co_supervisor_public: Boolean(res.is_co_supervisor_public),
      research_achievements: res.research_achievements || '',
      is_achievements_public: Boolean(res.is_achievements_public),
      public_bio: res.public_bio || '',
      review_notes: res.review_notes || '',
      is_identifiers_public: res.is_identifiers_public !== undefined ? Boolean(res.is_identifiers_public) : true,
      is_projects_public: Boolean(res.is_projects_public),
      is_ip_public: Boolean(res.is_ip_public),
      is_awards_public: Boolean(res.is_awards_public),
      is_historical_scholars_public: Boolean(res.is_historical_scholars_public),
    });
  }, []);

  const loadGovernance = useCallback(async () => {
    setLoading(true);
    setErrMsg(null);
    try {
      if (isFaculty) {
        if (typeof anveshanService.getSupervisorPublicGovernance === 'function') {
          try {
            const gov = await anveshanService.getSupervisorPublicGovernance(targetId);
            if (gov?.settings) {
              setGovernance(gov);
              hydrateFromSettings(gov.settings);
              return;
            }
          } catch {
            // Fall back to getSupervisorPublicSettings if governance endpoint is unavailable
          }
        }
        if (typeof anveshanService.getSupervisorPublicSettings === 'function') {
          const res = await anveshanService.getSupervisorPublicSettings(targetId);
          if (res) hydrateFromSettings(res);
        }
      } else if (typeof anveshanService.getScholarPublicSettings === 'function') {
        const res = await anveshanService.getScholarPublicSettings(targetId);
        if (res) hydrateFromSettings(res);
      }
    } catch {
      // Optional load fallback
    } finally {
      setLoading(false);
    }
  }, [isFaculty, targetId, hydrateFromSettings]);

  useEffect(() => {
    void loadGovernance();
  }, [loadGovernance]);

  const handleSave = async () => {
    if (!canManage) return;
    setSaving(true);
    setErrMsg(null);
    setOkMsg(null);
    try {
      const updateFn = isFaculty
        ? anveshanService.updateSupervisorPublicSettings
        : anveshanService.updateScholarPublicSettings;
      const updated = await updateFn(targetId, {
        is_public_visible: form.is_public_visible,
        public_photo_url: form.public_photo_url.trim() || null,
        is_photo_public: form.is_photo_public,
        academic_qualifications: isFaculty ? form.academic_qualifications.trim() || null : undefined,
        is_qualifications_public: isFaculty ? form.is_qualifications_public : undefined,
        research_interests: isFaculty ? form.research_interests.trim() || null : undefined,
        research_expertise: isFaculty ? form.research_expertise.trim() || null : undefined,
        is_interests_public: isFaculty ? form.is_interests_public : undefined,
        is_co_supervisor_public: targetType === 'SCHOLAR' ? form.is_co_supervisor_public : undefined,
        research_achievements: form.research_achievements.trim() || null,
        is_achievements_public: form.is_achievements_public,
        public_bio: form.public_bio.trim() || null,
        review_notes: form.review_notes.trim() || null,
        is_identifiers_public: isFaculty ? form.is_identifiers_public : undefined,
        is_projects_public: isFaculty ? form.is_projects_public : undefined,
        is_ip_public: isFaculty ? form.is_ip_public : undefined,
        is_awards_public: isFaculty ? form.is_awards_public : undefined,
        is_historical_scholars_public: isFaculty ? form.is_historical_scholars_public : undefined,
      });
      hydrateFromSettings(updated);
      if (isFaculty && typeof anveshanService.getSupervisorPublicGovernance === 'function') {
        try {
          const refreshedGov = await anveshanService.getSupervisorPublicGovernance(targetId);
          if (refreshedGov?.settings) setGovernance(refreshedGov);
        } catch {
          // Non-fatal preview refresh
        }
      }
      setOkMsg(
        updated.is_public_visible
          ? 'Public directory profile enabled and governance settings saved.'
          : 'Public directory visibility disabled. Profile stays internal only.'
      );
      onUpdated?.(updated);
    } catch (err: any) {
      setErrMsg(
        err?.response?.data?.message || err?.message || 'Unable to save public visibility settings.'
      );
    } finally {
      setSaving(false);
    }
  };

  const sectionStatusMap = useMemo<
    Record<GovernanceSectionId, { label: string; variant: 'success' | 'neutral' | 'info' | 'warning' }>
  >(() => {
    const scopusPermitted =
      governance?.scopus_verification_status === 'VERIFIED' && governance?.is_scopus_public_enabled;
    const cvPublic = Boolean(governance?.documents?.cv_is_publicly_accessible);
    return {
      overview: form.is_public_visible
        ? { label: form.is_photo_public ? 'Visible' : 'Partial', variant: form.is_photo_public ? 'success' : 'info' }
        : { label: 'Hidden', variant: 'neutral' },
      background:
        form.is_public_visible && form.is_qualifications_public
          ? { label: 'Visible', variant: 'success' }
          : { label: 'Hidden', variant: 'neutral' },
      research:
        form.is_public_visible && form.is_interests_public
          ? { label: 'Visible', variant: 'success' }
          : { label: 'Hidden', variant: 'neutral' },
      identifiers:
        form.is_public_visible && (form.is_identifiers_public || scopusPermitted)
          ? { label: form.is_identifiers_public ? 'Visible' : 'Scopus Only', variant: 'success' }
          : { label: 'Hidden', variant: 'neutral' },
      publications: form.is_public_visible
        ? { label: scopusPermitted ? 'Scopus + Inst.' : 'Inst. Only', variant: 'info' }
        : { label: 'Hidden', variant: 'neutral' },
      supervision: form.is_public_visible
        ? {
            label: form.is_historical_scholars_public ? 'All Public' : 'Canonical Only',
            variant: form.is_historical_scholars_public ? 'success' : 'info',
          }
        : { label: 'Hidden', variant: 'neutral' },
      projects:
        form.is_public_visible && form.is_projects_public
          ? { label: 'Visible', variant: 'success' }
          : { label: 'Hidden', variant: 'neutral' },
      ip:
        form.is_public_visible && form.is_ip_public
          ? { label: 'Visible', variant: 'success' }
          : { label: 'Hidden', variant: 'neutral' },
      awards:
        form.is_public_visible && (form.is_awards_public || form.is_achievements_public)
          ? {
              label: form.is_awards_public && form.is_achievements_public ? 'Visible' : 'Partial',
              variant: form.is_awards_public && form.is_achievements_public ? 'success' : 'info',
            }
          : { label: 'Hidden', variant: 'neutral' },
      cv:
        form.is_public_visible && cvPublic
          ? { label: 'Approved', variant: 'success' }
          : { label: 'Private', variant: 'neutral' },
    };
  }, [form, governance]);

  const publicUrl = settings?.public_slug
    ? `/anveshan/${isFaculty ? 'supervisors' : 'scholars'}/${settings.public_slug}`
    : null;

  if (!isFaculty) {
    return (
      <div
        className="phd-form-section"
        data-testid={`public-visibility-section-${targetType.toLowerCase()}`}
        style={{
          padding: '0.9rem',
          borderRadius: '8px',
          background: '#f8fafc',
          border: '1px solid #cbd5e1',
        }}
      >
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: '0.5rem', flexWrap: 'wrap', marginBottom: '0.5rem' }}>
          <h4 className="phd-form-section__title" style={{ margin: 0 }}>
            SHODHSETU Public Directory &amp; Privacy Controls
          </h4>
          <div style={{ display: 'flex', gap: '0.4rem', alignItems: 'center' }}>
            <Badge variant={form.is_public_visible ? 'success' : 'neutral'} size="sm">
              {form.is_public_visible ? 'Publicly Visible' : 'Private (Default Hidden)'}
            </Badge>
            {settings?.is_public_visible && publicUrl && (
              <a href={publicUrl} target="_blank" rel="noreferrer" style={{ fontSize: '0.78rem', fontWeight: 600 }}>
                View Public Profile &rarr;
              </a>
            )}
          </div>
        </div>

        <p style={{ fontSize: '0.78rem', color: '#475569', margin: '0 0 0.6rem' }}>
          New or unreviewed profiles remain hidden from public SHODHSETU pages by default. Private mobile numbers, personal emails, DOB, roll/employee codes, and unverified Scopus IDs are never exposed publicly.
        </p>

        {loading ? (
          <div style={{ fontSize: '0.82rem', color: '#64748b' }}>Loading public visibility settings...</div>
        ) : (
          <>
            {errMsg && <div className="phd-banner-error" style={{ marginBottom: '0.5rem' }}>{errMsg}</div>}
            {okMsg && <div className="phd-banner-info" style={{ marginBottom: '0.5rem' }}>{okMsg}</div>}

            <div style={{ display: 'flex', flexDirection: 'column', gap: '0.65rem' }}>
              <label style={{ display: 'flex', alignItems: 'center', gap: '0.45rem', fontSize: '0.86rem', fontWeight: 600 }}>
                <input
                  type="checkbox"
                  checked={form.is_public_visible}
                  disabled={!canManage || saving}
                  onChange={(e) => setForm({ ...form, is_public_visible: e.target.checked })}
                />
                <span>Enable public visibility in SHODHSETU Research Directory</span>
              </label>

              <div className="phd-form-grid">
                <div className="phd-field">
                  <label htmlFor="pub-photo-url-scholar">Approved Photograph URL</label>
                  <input
                    id="pub-photo-url-scholar"
                    className="phd-input"
                    disabled={!canManage || saving}
                    placeholder="https://... or /uploads/..."
                    value={form.public_photo_url}
                    onChange={(e) => setForm({ ...form, public_photo_url: e.target.value })}
                  />
                  <label style={{ display: 'flex', alignItems: 'center', gap: '0.35rem', fontSize: '0.78rem', marginTop: '0.25rem' }}>
                    <input
                      type="checkbox"
                      checked={form.is_photo_public}
                      disabled={!canManage || saving}
                      onChange={(e) => setForm({ ...form, is_photo_public: e.target.checked })}
                    />
                    <span>Approve photograph for public display</span>
                  </label>
                </div>

                <div className="phd-field">
                  <label>Optional Scholar Public Field Controls</label>
                  <label style={{ display: 'flex', alignItems: 'center', gap: '0.35rem', fontSize: '0.82rem', marginTop: '0.4rem' }}>
                    <input
                      type="checkbox"
                      checked={form.is_co_supervisor_public}
                      disabled={!canManage || saving}
                      onChange={(e) => setForm({ ...form, is_co_supervisor_public: e.target.checked })}
                    />
                    <span>Show approved Co-Supervisor on public profile</span>
                  </label>
                </div>
              </div>

              <div className="phd-field">
                <label htmlFor="pub-achievements-scholar">Approved Research Achievements / Awards</label>
                <textarea
                  id="pub-achievements-scholar"
                  rows={2}
                  disabled={!canManage || saving}
                  placeholder="Optional Manager-approved academic achievements, fellowships, or awards"
                  value={form.research_achievements}
                  onChange={(e) => setForm({ ...form, research_achievements: e.target.value })}
                />
                <label style={{ display: 'flex', alignItems: 'center', gap: '0.35rem', fontSize: '0.78rem', marginTop: '0.25rem' }}>
                  <input
                    type="checkbox"
                    checked={form.is_achievements_public}
                    disabled={!canManage || saving}
                    onChange={(e) => setForm({ ...form, is_achievements_public: e.target.checked })}
                  />
                  <span>Show research achievements publicly</span>
                </label>
              </div>

              <div className="phd-form-grid">
                <div className="phd-field">
                  <label htmlFor="pub-bio-scholar">Public Academic Bio</label>
                  <textarea
                    id="pub-bio-scholar"
                    rows={2}
                    disabled={!canManage || saving}
                    placeholder="Concise institutional bio for public profile"
                    value={form.public_bio}
                    onChange={(e) => setForm({ ...form, public_bio: e.target.value })}
                  />
                </div>
                <div className="phd-field">
                  <label htmlFor="pub-notes-scholar">Internal Manager Review Notes</label>
                  <textarea
                    id="pub-notes-scholar"
                    rows={2}
                    disabled={!canManage || saving}
                    placeholder="Internal review remarks (never shown publicly)"
                    value={form.review_notes}
                    onChange={(e) => setForm({ ...form, review_notes: e.target.value })}
                  />
                </div>
              </div>

              {canManage && (
                <div style={{ display: 'flex', justifyContent: 'flex-end', gap: '0.5rem' }}>
                  <Button type="button" variant="primary" size="sm" isLoading={saving} onClick={handleSave}>
                    Save Public Visibility Settings
                  </Button>
                </div>
              )}
            </div>
          </>
        )}
      </div>
    );
  }

  const preview = governance?.public_preview;
  const scopusPermitted =
    governance?.scopus_verification_status === 'VERIFIED' && governance?.is_scopus_public_enabled;

  return (
    <div
      data-testid={`public-visibility-section-${targetType.toLowerCase()}`}
      style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}
    >
      {/* Master Public Visibility & Governance Bar */}
      <div
        style={{
          padding: '1rem 1.15rem',
          borderRadius: '12px',
          background: '#f8fafc',
          border: '1px solid #cbd5e1',
          borderLeft: '4px solid #0f2b48',
          display: 'flex',
          flexDirection: 'column',
          gap: '0.65rem',
        }}
      >
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: '0.75rem', flexWrap: 'wrap' }}>
          <div>
            <h4 className="phd-form-section__title" style={{ margin: 0, color: '#0f2b48' }}>
              Section-wise Public Profile Governance
            </h4>
            <p style={{ margin: '0.2rem 0 0', fontSize: '0.78rem', color: '#475569' }}>
              Control public directory visibility and review section-level exposure for this canonical faculty portfolio.
              {targetType === 'FACULTY_RESEARCHER' && ' Changes apply consistently across Researcher and Supervisor public entry points.'}
            </p>
          </div>
          <div style={{ display: 'flex', gap: '0.5rem', alignItems: 'center', flexWrap: 'wrap' }}>
            <Badge variant={form.is_public_visible ? 'success' : 'neutral'} size="sm">
              {form.is_public_visible ? 'Publicly Visible' : 'Private (Default Hidden)'}
            </Badge>
            {settings?.is_public_visible && publicUrl && (
              <a
                href={publicUrl}
                target="_blank"
                rel="noreferrer"
                style={{ fontSize: '0.78rem', fontWeight: 700, color: '#0f2b48' }}
              >
                View Live Public Profile &rarr;
              </a>
            )}
          </div>
        </div>

        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: '0.75rem', flexWrap: 'wrap' }}>
          <label style={{ display: 'flex', alignItems: 'center', gap: '0.45rem', fontSize: '0.86rem', fontWeight: 700, color: '#0f2b48' }}>
            <input
              type="checkbox"
              checked={form.is_public_visible}
              disabled={!canManage || saving}
              onChange={(e) => setForm({ ...form, is_public_visible: e.target.checked })}
            />
            <span>Enable public visibility in SHODHSETU Research Directory</span>
          </label>

          {canManage && (
            <Button type="button" variant="primary" size="sm" isLoading={saving} onClick={handleSave}>
              Save Public Visibility Settings
            </Button>
          )}
        </div>

        {!form.is_public_visible && (
          <div style={{ fontSize: '0.76rem', color: '#92400e', background: '#fffbeb', border: '1px solid #fde68a', borderRadius: '6px', padding: '0.45rem 0.7rem' }}>
            Master profile visibility is currently disabled. All 10 sections remain hidden from public visitors until enabled.
          </div>
        )}
      </div>

      {errMsg && <div className="phd-banner-error" role="alert">{errMsg}</div>}
      {okMsg && <div className="phd-banner-info">{okMsg}</div>}

      {loading ? (
        <div style={{ fontSize: '0.84rem', color: '#64748b', padding: '1rem 0' }}>
          Loading section-wise governance workspace...
        </div>
      ) : (
        <div className="anveshan-workspace-grid" data-testid="manager-governance-workspace">
          <aside className="anveshan-workspace-sidebar">
            <div className="anveshan-workspace-sidebar-header">10 Governance Sections</div>
            <nav aria-label="Manager Profile Governance Sections">
              <div role="tablist" aria-orientation="vertical" className="anveshan-workspace-nav-list">
                {GOVERNANCE_SECTIONS.map((sec) => {
                  const selected = activeSection === sec.id;
                  const status = sectionStatusMap[sec.id];
                  return (
                    <button
                      key={sec.id}
                      type="button"
                      role="tab"
                      aria-selected={selected}
                      onClick={() => setActiveSection(sec.id)}
                      className={`anveshan-workspace-nav-item ${
                        selected ? 'anveshan-workspace-nav-item--active' : ''
                      }`}
                    >
                      <span className="anveshan-workspace-nav-item-main">
                        <span style={{ fontSize: '0.72rem', opacity: 0.75 }}>{sec.num}</span>
                        <span className="anveshan-workspace-nav-label">{sec.label}</span>
                      </span>
                      <span
                        className="anveshan-workspace-nav-count"
                        style={
                          selected
                            ? undefined
                            : status.variant === 'success'
                              ? { background: '#dcfce7', color: '#166534' }
                              : status.variant === 'info'
                                ? { background: '#dbeafe', color: '#1e40af' }
                                : undefined
                        }
                      >
                        {status.label}
                      </span>
                    </button>
                  );
                })}
              </div>
            </nav>
          </aside>

          <div
            className="anveshan-workspace-content"
            role="tabpanel"
            aria-label={activeSection}
            data-testid={`governance-panel-${activeSection}`}
          >
            {activeSection === 'overview' && (
              <section className="anveshan-portfolio-section-card space-y-4">
                <div className="anveshan-portfolio-section-head">
                  <h4 className="anveshan-portfolio-section-title">01 · Overview Governance</h4>
                  <Badge variant={sectionStatusMap.overview.variant} size="sm">
                    {sectionStatusMap.overview.label}
                  </Badge>
                </div>

                <div className="phd-form-grid">
                  <div className="phd-field">
                    <label htmlFor={`pub-photo-url-${targetType.toLowerCase()}`}>Approved Photograph URL</label>
                    <input
                      id={`pub-photo-url-${targetType.toLowerCase()}`}
                      className="phd-input"
                      disabled={!canManage || saving}
                      placeholder="https://... or /uploads/..."
                      value={form.public_photo_url}
                      onChange={(e) => setForm({ ...form, public_photo_url: e.target.value })}
                    />
                    <label style={{ display: 'flex', alignItems: 'center', gap: '0.35rem', fontSize: '0.78rem', marginTop: '0.3rem' }}>
                      <input
                        type="checkbox"
                        checked={form.is_photo_public}
                        disabled={!canManage || saving}
                        onChange={(e) => setForm({ ...form, is_photo_public: e.target.checked })}
                      />
                      <span>Approve photograph for public display</span>
                    </label>
                  </div>

                  <div className="phd-field">
                    <label>Institutional Affiliation (Read-only)</label>
                    <div style={{ fontSize: '0.82rem', color: '#334155', background: '#f8fafc', padding: '0.55rem 0.7rem', borderRadius: '6px', border: '1px solid #e2e8f0' }}>
                      <div><strong>Designation:</strong> {governance?.designation || '—'}</div>
                      <div><strong>Department:</strong> {governance?.department_or_subject || '—'}</div>
                      <div><strong>Research Centre:</strong> {governance?.research_centre_name || '—'}</div>
                    </div>
                  </div>
                </div>

                <div className="phd-form-grid">
                  <div className="phd-field">
                    <label htmlFor={`pub-bio-${targetType.toLowerCase()}`}>Public Academic Biography</label>
                    <textarea
                      id={`pub-bio-${targetType.toLowerCase()}`}
                      rows={3}
                      disabled={!canManage || saving}
                      placeholder="Concise institutional bio for public profile"
                      value={form.public_bio}
                      onChange={(e) => setForm({ ...form, public_bio: e.target.value })}
                    />
                  </div>
                  <div className="phd-field">
                    <label htmlFor={`pub-notes-${targetType.toLowerCase()}`}>Internal Manager Review Notes</label>
                    <textarea
                      id={`pub-notes-${targetType.toLowerCase()}`}
                      rows={3}
                      disabled={!canManage || saving}
                      placeholder="Internal review remarks (never shown publicly)"
                      value={form.review_notes}
                      onChange={(e) => setForm({ ...form, review_notes: e.target.value })}
                    />
                  </div>
                </div>

                <GovernancePreviewBox
                  title="Public Overview Preview"
                  isMasterPublic={form.is_public_visible}
                  isSectionPublic={form.is_public_visible}
                >
                  <div>
                    <strong>Photo:</strong>{' '}
                    {form.is_photo_public && form.public_photo_url
                      ? `Visible (${form.public_photo_url})`
                      : 'Hidden (Initials avatar shown)'}
                  </div>
                  <div>
                    <strong>Public Bio:</strong> {form.public_bio || 'Not provided'}
                  </div>
                  <div>
                    <strong>Private Contact Details:</strong> Excluded from public view
                  </div>
                </GovernancePreviewBox>
              </section>
            )}

            {activeSection === 'background' && (
              <section className="anveshan-portfolio-section-card space-y-4">
                <div className="anveshan-portfolio-section-head">
                  <h4 className="anveshan-portfolio-section-title">02 · Academic Background Governance</h4>
                  <Badge variant={sectionStatusMap.background.variant} size="sm">
                    {sectionStatusMap.background.label}
                  </Badge>
                </div>

                <div className="phd-field">
                  <label htmlFor="pub-qual-sup">Academic Qualifications (Approved Public)</label>
                  <input
                    id="pub-qual-sup"
                    className="phd-input"
                    disabled={!canManage || saving}
                    placeholder="e.g. Ph.D. (CS, IIT Kanpur), M.Tech."
                    value={form.academic_qualifications}
                    onChange={(e) => setForm({ ...form, academic_qualifications: e.target.value })}
                  />
                  <label style={{ display: 'flex', alignItems: 'center', gap: '0.35rem', fontSize: '0.82rem', marginTop: '0.4rem', fontWeight: 600 }}>
                    <input
                      type="checkbox"
                      checked={form.is_qualifications_public}
                      disabled={!canManage || saving}
                      onChange={(e) => setForm({ ...form, is_qualifications_public: e.target.checked })}
                    />
                    <span>Show academic qualifications publicly</span>
                  </label>
                </div>

                <GovernancePreviewBox
                  title="Public Academic Background Preview"
                  isMasterPublic={form.is_public_visible}
                  isSectionPublic={form.is_qualifications_public}
                >
                  <div>
                    <strong>Qualifications:</strong>{' '}
                    {form.is_qualifications_public
                      ? form.academic_qualifications || 'None entered'
                      : 'Hidden by Manager'}
                  </div>
                </GovernancePreviewBox>
              </section>
            )}

            {activeSection === 'research' && (
              <section className="anveshan-portfolio-section-card space-y-4">
                <div className="anveshan-portfolio-section-head">
                  <h4 className="anveshan-portfolio-section-title">03 · Research &amp; Specialization Governance</h4>
                  <Badge variant={sectionStatusMap.research.variant} size="sm">
                    {sectionStatusMap.research.label}
                  </Badge>
                </div>

                <label style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', fontSize: '0.84rem', fontWeight: 700 }}>
                  <input
                    type="checkbox"
                    checked={form.is_interests_public}
                    disabled={!canManage || saving}
                    onChange={(e) => setForm({ ...form, is_interests_public: e.target.checked })}
                  />
                  <span>Show research areas, interests, and expertise publicly</span>
                </label>

                <div className="phd-form-grid">
                  <div className="phd-field">
                    <label htmlFor="pub-interests-sup">Research Interests</label>
                    <textarea
                      id="pub-interests-sup"
                      rows={3}
                      disabled={!canManage || saving}
                      placeholder="Comma-separated approved research domains"
                      value={form.research_interests}
                      onChange={(e) => setForm({ ...form, research_interests: e.target.value })}
                    />
                  </div>
                  <div className="phd-field">
                    <label htmlFor="pub-expertise-sup">Research Expertise</label>
                    <textarea
                      id="pub-expertise-sup"
                      rows={3}
                      disabled={!canManage || saving}
                      placeholder="Approved specialization & technical expertise"
                      value={form.research_expertise}
                      onChange={(e) => setForm({ ...form, research_expertise: e.target.value })}
                    />
                  </div>
                </div>

                <GovernancePreviewBox
                  title="Public Research & Specialization Preview"
                  isMasterPublic={form.is_public_visible}
                  isSectionPublic={form.is_interests_public}
                >
                  <div>
                    <strong>Primary Research Area:</strong>{' '}
                    {form.is_interests_public ? governance?.primary_research_area || '—' : 'Hidden'}
                  </div>
                  <div>
                    <strong>Research Interests:</strong>{' '}
                    {form.is_interests_public ? form.research_interests || '—' : 'Hidden'}
                  </div>
                  <div>
                    <strong>Research Expertise:</strong>{' '}
                    {form.is_interests_public ? form.research_expertise || '—' : 'Hidden'}
                  </div>
                </GovernancePreviewBox>
              </section>
            )}

            {activeSection === 'identifiers' && (
              <section className="anveshan-portfolio-section-card space-y-4">
                <div className="anveshan-portfolio-section-head">
                  <h4 className="anveshan-portfolio-section-title">04 · Research Identifiers Governance</h4>
                  <Badge variant={sectionStatusMap.identifiers.variant} size="sm">
                    {sectionStatusMap.identifiers.label}
                  </Badge>
                </div>

                <label style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', fontSize: '0.84rem', fontWeight: 700 }}>
                  <input
                    type="checkbox"
                    checked={form.is_identifiers_public}
                    disabled={!canManage || saving}
                    onChange={(e) => setForm({ ...form, is_identifiers_public: e.target.checked })}
                  />
                  <span>Show ORCID, Web of Science ResearcherID, and Google Scholar publicly</span>
                </label>

                <div className="anveshan-portfolio-kv-grid">
                  <div>
                    <div className="anveshan-portfolio-kv-label">Scopus Verification Status</div>
                    <div className="anveshan-portfolio-kv-value">
                      {governance?.scopus_verification_status || 'NOT_LINKED'}{' '}
                      {governance?.verified_scopus_id ? `(${governance.verified_scopus_id})` : ''}
                      {governance?.is_scopus_public_enabled ? ' • Scopus Public Enabled' : ' • Scopus Public Disabled'}
                    </div>
                  </div>
                  <div>
                    <div className="anveshan-portfolio-kv-label">ORCID / WoS / Google Scholar</div>
                    <div className="anveshan-portfolio-kv-value">
                      ORCID: {governance?.orcid || '—'} | WoS: {governance?.wos_researcher_id || '—'}
                    </div>
                  </div>
                </div>

                <GovernancePreviewBox
                  title="Public Research Identifiers Preview"
                  isMasterPublic={form.is_public_visible}
                  isSectionPublic={form.is_identifiers_public || Boolean(scopusPermitted)}
                >
                  <div>
                    <strong>Verified Scopus ID:</strong>{' '}
                    {scopusPermitted && governance?.verified_scopus_id ? governance.verified_scopus_id : 'Hidden / Unverified'}
                  </div>
                  <div>
                    <strong>ORCID / WoS / Scholar:</strong>{' '}
                    {form.is_identifiers_public
                      ? `ORCID: ${governance?.orcid || '—'}, WoS: ${governance?.wos_researcher_id || '—'}`
                      : 'Hidden by Manager'}
                  </div>
                </GovernancePreviewBox>
              </section>
            )}

            {activeSection === 'publications' && (
              <section className="anveshan-portfolio-section-card space-y-4">
                <div className="anveshan-portfolio-section-head">
                  <h4 className="anveshan-portfolio-section-title">05 · Publications Governance</h4>
                  <Badge variant={sectionStatusMap.publications.variant} size="sm">
                    {sectionStatusMap.publications.label}
                  </Badge>
                </div>

                <div className="anveshan-portfolio-kv-grid">
                  <div>
                    <div className="anveshan-portfolio-kv-label">Scopus Indexed Publications</div>
                    <div className="anveshan-portfolio-kv-value">
                      {governance?.publications_counts?.scopus ?? 0} synced ({scopusPermitted ? 'Publicly Permitted' : 'Hidden unless Scopus Verified & Public'})
                    </div>
                  </div>
                  <div>
                    <div className="anveshan-portfolio-kv-label">SAMIKSHA CMS &amp; Manual Entries</div>
                    <div className="anveshan-portfolio-kv-value">
                      SAMIKSHA: {governance?.publications_counts?.samiksha ?? 0} | Manual: {governance?.publications_counts?.manual ?? 0}
                    </div>
                  </div>
                </div>

                <p style={{ fontSize: '0.78rem', color: '#475569', margin: 0 }}>
                  Scopus publications are governed by Scopus Verification &amp; Public Display permission. SAMIKSHA papers appear when published. Manual publications appear whenever master profile visibility is enabled.
                </p>

                <GovernancePreviewBox
                  title="Public Publications Preview"
                  isMasterPublic={form.is_public_visible}
                  isSectionPublic={form.is_public_visible}
                >
                  <div>
                    <strong>Total Publicly Exposed Publications:</strong>{' '}
                    {preview?.publications?.length ?? governance?.publications_counts?.total_public ?? 0}
                  </div>
                </GovernancePreviewBox>
              </section>
            )}

            {activeSection === 'supervision' && (
              <section className="anveshan-portfolio-section-card space-y-4">
                <div className="anveshan-portfolio-section-head">
                  <h4 className="anveshan-portfolio-section-title">06 · Ph.D. Supervision Governance</h4>
                  <Badge variant={sectionStatusMap.supervision.variant} size="sm">
                    {sectionStatusMap.supervision.label}
                  </Badge>
                </div>

                <label style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', fontSize: '0.84rem', fontWeight: 700 }}>
                  <input
                    type="checkbox"
                    checked={form.is_historical_scholars_public}
                    disabled={!canManage || saving}
                    onChange={(e) => setForm({ ...form, is_historical_scholars_public: e.target.checked })}
                  />
                  <span>Show historical / external Ph.D. supervision records publicly</span>
                </label>

                <div className="anveshan-portfolio-kv-grid">
                  <div>
                    <div className="anveshan-portfolio-kv-label">Canonical Institutional Scholars</div>
                    <div className="anveshan-portfolio-kv-value">
                      {governance?.supervision_counts?.public_canonical ?? 0} public of {governance?.supervision_counts?.total_canonical ?? 0} linked (each scholar's own public visibility governs display)
                    </div>
                  </div>
                  <div>
                    <div className="anveshan-portfolio-kv-label">Historical / External Records</div>
                    <div className="anveshan-portfolio-kv-value">
                      {governance?.historical_scholars_count ?? 0} records
                    </div>
                  </div>
                </div>

                <GovernancePreviewBox
                  title="Public Ph.D. Supervision Preview"
                  isMasterPublic={form.is_public_visible}
                  isSectionPublic={form.is_public_visible}
                >
                  <div>
                    <strong>Canonical Scholars Exposed:</strong> {preview?.associated_scholars?.length ?? 0}
                  </div>
                  <div>
                    <strong>Historical / External Scholars Exposed:</strong>{' '}
                    {form.is_historical_scholars_public ? governance?.historical_scholars_count ?? 0 : '0 (Hidden)'}
                  </div>
                </GovernancePreviewBox>
              </section>
            )}

            {activeSection === 'projects' && (
              <section className="anveshan-portfolio-section-card space-y-4">
                <div className="anveshan-portfolio-section-head">
                  <h4 className="anveshan-portfolio-section-title">07 · Projects &amp; Grants Governance</h4>
                  <Badge variant={sectionStatusMap.projects.variant} size="sm">
                    {sectionStatusMap.projects.label}
                  </Badge>
                </div>

                <label style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', fontSize: '0.84rem', fontWeight: 700 }}>
                  <input
                    type="checkbox"
                    checked={form.is_projects_public}
                    disabled={!canManage || saving}
                    onChange={(e) => setForm({ ...form, is_projects_public: e.target.checked })}
                  />
                  <span>Show sponsored projects &amp; grants publicly ({governance?.projects_count ?? 0} records)</span>
                </label>

                <GovernancePreviewBox
                  title="Public Projects & Grants Preview"
                  isMasterPublic={form.is_public_visible}
                  isSectionPublic={form.is_projects_public}
                >
                  <div>
                    <strong>Exposed Projects:</strong>{' '}
                    {form.is_projects_public ? governance?.projects_count ?? 0 : '0 (Hidden by Manager)'}
                  </div>
                </GovernancePreviewBox>
              </section>
            )}

            {activeSection === 'ip' && (
              <section className="anveshan-portfolio-section-card space-y-4">
                <div className="anveshan-portfolio-section-head">
                  <h4 className="anveshan-portfolio-section-title">08 · Patents &amp; Consultancy Governance</h4>
                  <Badge variant={sectionStatusMap.ip.variant} size="sm">
                    {sectionStatusMap.ip.label}
                  </Badge>
                </div>

                <label style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', fontSize: '0.84rem', fontWeight: 700 }}>
                  <input
                    type="checkbox"
                    checked={form.is_ip_public}
                    disabled={!canManage || saving}
                    onChange={(e) => setForm({ ...form, is_ip_public: e.target.checked })}
                  />
                  <span>
                    Show patents ({governance?.patents_count ?? 0}), copyrights ({governance?.copyrights_count ?? 0}), and consultancies ({governance?.consultancies_count ?? 0}) publicly
                  </span>
                </label>

                <GovernancePreviewBox
                  title="Public Patents & Consultancy Preview"
                  isMasterPublic={form.is_public_visible}
                  isSectionPublic={form.is_ip_public}
                >
                  <div>
                    <strong>Exposed IP &amp; Consultancy Records:</strong>{' '}
                    {form.is_ip_public
                      ? (governance?.patents_count ?? 0) +
                        (governance?.copyrights_count ?? 0) +
                        (governance?.consultancies_count ?? 0)
                      : '0 (Hidden by Manager)'}
                  </div>
                </GovernancePreviewBox>
              </section>
            )}

            {activeSection === 'awards' && (
              <section className="anveshan-portfolio-section-card space-y-4">
                <div className="anveshan-portfolio-section-head">
                  <h4 className="anveshan-portfolio-section-title">09 · Awards &amp; Memberships Governance</h4>
                  <Badge variant={sectionStatusMap.awards.variant} size="sm">
                    {sectionStatusMap.awards.label}
                  </Badge>
                </div>

                <label style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', fontSize: '0.84rem', fontWeight: 700 }}>
                  <input
                    type="checkbox"
                    checked={form.is_awards_public}
                    disabled={!canManage || saving}
                    onChange={(e) => setForm({ ...form, is_awards_public: e.target.checked })}
                  />
                  <span>
                    Show awards ({governance?.awards_count ?? 0}), fellowships ({governance?.fellowships_count ?? 0}), memberships ({governance?.memberships_count ?? 0}), and recognitions publicly
                  </span>
                </label>

                <div className="phd-field">
                  <label htmlFor="pub-achievements-sup">Approved Research Achievements Summary</label>
                  <textarea
                    id="pub-achievements-sup"
                    rows={2}
                    disabled={!canManage || saving}
                    placeholder="Optional Manager-approved academic achievements summary"
                    value={form.research_achievements}
                    onChange={(e) => setForm({ ...form, research_achievements: e.target.value })}
                  />
                  <label style={{ display: 'flex', alignItems: 'center', gap: '0.35rem', fontSize: '0.82rem', marginTop: '0.3rem', fontWeight: 600 }}>
                    <input
                      type="checkbox"
                      checked={form.is_achievements_public}
                      disabled={!canManage || saving}
                      onChange={(e) => setForm({ ...form, is_achievements_public: e.target.checked })}
                    />
                    <span>Show research achievements summary publicly</span>
                  </label>
                </div>

                <GovernancePreviewBox
                  title="Public Awards & Memberships Preview"
                  isMasterPublic={form.is_public_visible}
                  isSectionPublic={form.is_awards_public || form.is_achievements_public}
                >
                  <div>
                    <strong>Structured Awards / Fellowships / Memberships:</strong>{' '}
                    {form.is_awards_public
                      ? `${governance?.awards_count ?? 0} awards, ${governance?.fellowships_count ?? 0} fellowships, ${governance?.memberships_count ?? 0} memberships`
                      : 'Hidden by Manager'}
                  </div>
                  <div>
                    <strong>Achievements Summary:</strong>{' '}
                    {form.is_achievements_public ? form.research_achievements || '—' : 'Hidden by Manager'}
                  </div>
                </GovernancePreviewBox>
              </section>
            )}

            {activeSection === 'cv' && (
              <section className="anveshan-portfolio-section-card space-y-4">
                <div className="anveshan-portfolio-section-head">
                  <h4 className="anveshan-portfolio-section-title">10 · CV &amp; Documents Governance</h4>
                  <Badge variant={sectionStatusMap.cv.variant} size="sm">
                    {sectionStatusMap.cv.label}
                  </Badge>
                </div>

                {governance ? (
                  <div className="space-y-4">
                    <div className="anveshan-portfolio-kv-grid">
                      <div>
                        <div className="anveshan-portfolio-kv-label">Academic CV Version &amp; Status</div>
                        <div className="anveshan-portfolio-kv-value">
                          {governance.documents.has_cv_uploaded ? (
                            <>
                              <strong>{governance.documents.cv_latest_filename || 'Academic CV'}</strong>
                              {governance.documents.cv_latest_version_number
                                ? ` (v${governance.documents.cv_latest_version_number})`
                                : ''}{' '}
                              • Review: <strong>{governance.documents.cv_review_status || 'PENDING'}</strong> • Supervisor Opt-in:{' '}
                              <strong>{governance.documents.cv_is_public_opted_in ? 'Yes' : 'No (Private)'}</strong>
                            </>
                          ) : (
                            'No Academic CV uploaded'
                          )}
                        </div>
                      </div>
                      <div>
                        <div className="anveshan-portfolio-kv-label">Private Academic Document Vault</div>
                        <div className="anveshan-portfolio-kv-value">
                          {governance.documents.vault_total_count} vault files ({governance.documents.vault_approved_count} approved) —{' '}
                          <strong>Strictly private (never publicly accessible)</strong>
                        </div>
                      </div>
                    </div>

                    {governance.documents.has_cv_uploaded && canManage && (
                      <div className="rounded border border-slate-200 bg-slate-50 p-3 space-y-2.5">
                        <div className="flex flex-wrap items-center justify-between gap-2">
                          <div className="text-xs font-semibold text-slate-800">
                            Manager Public CV Review &amp; Approval Controls
                          </div>
                          {governance.documents.cv_latest_version_id && (
                            <a
                              href={`${config.apiBaseUrl}/modules/anveshan/documents/versions/${governance.documents.cv_latest_version_id}/download`}
                              target="_blank"
                              rel="noreferrer"
                              className="vyasa-btn vyasa-btn--outline vyasa-btn--sm"
                            >
                              Preview CV (Private)
                            </a>
                          )}
                        </div>

                        {!governance.documents.cv_is_public_opted_in && (
                          <div className="text-xs text-amber-800 bg-amber-50 border border-amber-200 rounded px-2.5 py-1.5">
                            Supervisor has not opted in to public CV display. Public CV approval is enabled only after Supervisor opt-in.
                          </div>
                        )}

                        <div className="phd-field">
                          <label htmlFor="mgr-cv-review-note">Review / Revocation Notes</label>
                          <input
                            id="mgr-cv-review-note"
                            className="phd-input"
                            disabled={cvBusy}
                            placeholder="Approval comment or rejection/revocation reason"
                            value={cvReviewNote}
                            onChange={(e) => setCvReviewNote(e.target.value)}
                          />
                        </div>

                        <div className="flex flex-wrap gap-2">
                          {governance.documents.cv_latest_version_id &&
                            governance.documents.cv_review_status === 'SUBMITTED' && (
                              <>
                                <Button
                                  type="button"
                                  variant="primary"
                                  size="sm"
                                  isLoading={cvBusy}
                                  disabled={cvBusy || !governance.documents.cv_is_public_opted_in}
                                  onClick={async () => {
                                    if (!governance.documents.cv_latest_version_id) return;
                                    setCvBusy(true);
                                    setErrMsg(null);
                                    setOkMsg(null);
                                    try {
                                      await anveshanService.approveDocumentVersion(
                                        governance.documents.cv_latest_version_id,
                                        cvReviewNote.trim() || undefined
                                      );
                                      setOkMsg('Academic CV approved for public display.');
                                      await loadGovernance();
                                    } catch (err: any) {
                                      setErrMsg(err?.message || 'Unable to approve CV.');
                                    } finally {
                                      setCvBusy(false);
                                    }
                                  }}
                                >
                                  Approve Public CV
                                </Button>
                                <Button
                                  type="button"
                                  variant="outline"
                                  size="sm"
                                  disabled={cvBusy || cvReviewNote.trim().length < 3}
                                  onClick={async () => {
                                    if (!governance.documents.cv_latest_version_id) return;
                                    setCvBusy(true);
                                    setErrMsg(null);
                                    setOkMsg(null);
                                    try {
                                      await anveshanService.rejectDocumentVersion(
                                        governance.documents.cv_latest_version_id,
                                        cvReviewNote.trim()
                                      );
                                      setOkMsg('Academic CV rejected.');
                                      await loadGovernance();
                                    } catch (err: any) {
                                      setErrMsg(err?.message || 'Unable to reject CV.');
                                    } finally {
                                      setCvBusy(false);
                                    }
                                  }}
                                >
                                  Reject CV
                                </Button>
                              </>
                            )}

                          {governance.documents.cv_approved_version_id && (
                            <Button
                              type="button"
                              variant="outline"
                              size="sm"
                              disabled={cvBusy}
                              onClick={async () => {
                                if (!governance.documents.cv_approved_version_id) return;
                                setCvBusy(true);
                                setErrMsg(null);
                                setOkMsg(null);
                                try {
                                  await anveshanService.archiveDocumentVersion(
                                    governance.documents.cv_approved_version_id,
                                    cvReviewNote.trim() || 'Public CV approval revoked by Manager.'
                                  );
                                  setOkMsg('Public CV approval revoked. CV is now private.');
                                  await loadGovernance();
                                } catch (err: any) {
                                  setErrMsg(err?.message || 'Unable to revoke CV approval.');
                                } finally {
                                  setCvBusy(false);
                                }
                              }}
                            >
                              Revoke Public CV Approval
                            </Button>
                          )}
                        </div>
                      </div>
                    )}
                  </div>
                ) : (
                  <EmptyState
                    title="Document review summary unavailable"
                    description="Use the Document Review Queue to review submitted Academic CVs."
                  />
                )}

                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '0.5rem' }}>
                  <span style={{ fontSize: '0.78rem', color: '#475569' }}>
                    Public CV access requires Manager approval AND Supervisor public opt-in AND master profile visibility.
                  </span>
                  <Link
                    to="/modules/anveshan/documents/review-queue"
                    style={{ fontSize: '0.8rem', fontWeight: 700, color: '#0f2b48' }}
                  >
                    Open Document Review Queue &rarr;
                  </Link>
                </div>

                <GovernancePreviewBox
                  title="Public CV & Documents Preview"
                  isMasterPublic={form.is_public_visible}
                  isSectionPublic={Boolean(governance?.documents?.cv_is_publicly_accessible)}
                >
                  <div>
                    <strong>Public CV Download:</strong>{' '}
                    {governance?.documents?.cv_is_publicly_accessible
                      ? 'Available for public download (PDF)'
                      : 'Hidden / Not publicly approved'}
                  </div>
                  <div>
                    <strong>Private Vault Documents:</strong> Never exposed publicly
                  </div>
                </GovernancePreviewBox>
              </section>
            )}

            {canManage && (
              <div style={{ display: 'flex', justifyContent: 'flex-end', gap: '0.5rem' }}>
                <Button type="button" variant="primary" size="sm" isLoading={saving} onClick={handleSave}>
                  Save Public Visibility Settings
                </Button>
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
};

function GovernancePreviewBox({
  title,
  isMasterPublic,
  isSectionPublic,
  children,
}: {
  title: string;
  isMasterPublic: boolean;
  isSectionPublic: boolean;
  children: React.ReactNode;
}) {
  const effectiveVisible = isMasterPublic && isSectionPublic;
  return (
    <div
      style={{
        padding: '0.8rem 0.95rem',
        borderRadius: '8px',
        background: effectiveVisible ? '#f0fdf4' : '#f8fafc',
        border: `1px solid ${effectiveVisible ? '#bbf7d0' : '#cbd5e1'}`,
        fontSize: '0.8rem',
        color: '#334155',
        display: 'flex',
        flexDirection: 'column',
        gap: '0.3rem',
      }}
    >
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: '0.5rem' }}>
        <strong style={{ color: '#0f2b48' }}>{title}</strong>
        <Badge variant={effectiveVisible ? 'success' : 'neutral'} size="sm">
          {effectiveVisible ? 'Publicly Visible' : 'Hidden from Public'}
        </Badge>
      </div>
      {children}
    </div>
  );
}
