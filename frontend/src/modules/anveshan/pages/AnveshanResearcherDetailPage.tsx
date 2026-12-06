import React, { useCallback, useEffect, useState } from 'react';
import { Link, useNavigate, useParams, useSearchParams } from 'react-router-dom';
import {
  Badge,
  Button,
  Card,
  LoadingState,
  PageContainer,
  SectionHeading,
  TableCard,
} from '@vyasa/ui';
import { useAuth } from '../../../context/AuthContext';
import { SupervisorFormModal } from '../components/AnveshanDirectoryModals';
import {
  AssignSupervisorModal,
  EditScholarModal,
  EndSupervisionModal,
} from '../components/AnveshanScholarModals';
import { PublicVisibilitySettingsSection } from '../components/PublicVisibilitySettingsSection';
import { ScopusProfileFormSection } from '../components/ScopusProfileFormSection';
import { SupervisorSelfServiceAccessPanel } from '../components/SupervisorSelfServiceAccessPanel';
import { SupervisorProfileKeyPanel } from '../components/SupervisorProfileKeyPanel';
import { anveshanService } from '../services/anveshanService';
import {
  PhdResearchCentre,
  PhdRoutingSubject,
  PhdSupervisor,
  ResearcherCategory,
  RESEARCHER_CATEGORY_LABELS,
  ResearcherProfileFull,
  ResearchScholarDetail,
  SCHOLAR_STATUS_LABELS,
} from '../types/anveshan';
import '../../sama-veda/phd/components/phdTracking.css';

type ProfileTabId =
  | 'overview'
  | 'institutional'
  | 'research'
  | 'scopus'
  | 'publications'
  | 'metrics'
  | 'supervision'
  | 'visibility'
  | 'activity';

const PROFILE_TABS: Array<{ id: ProfileTabId; label: string }> = [
  { id: 'overview', label: 'Overview' },
  { id: 'institutional', label: 'Institutional Info' },
  { id: 'research', label: 'Research & Expertise' },
  { id: 'scopus', label: 'Scopus Profile' },
  { id: 'publications', label: 'Publications' },
  { id: 'metrics', label: 'Research Metrics' },
  { id: 'supervision', label: 'Supervision' },
  { id: 'visibility', label: 'Verification & Visibility' },
  { id: 'activity', label: 'Activity / Sync History' },
];

export const AnveshanResearcherDetailPage: React.FC = () => {
  const { category = 'SUPERVISOR', entityId = '' } = useParams<{
    category: string;
    entityId: string;
  }>();
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const { isManager, isSuperAdmin } = useAuth();
  const canManage = Boolean(isManager && !isSuperAdmin);

  const normalizedCat = (category.toUpperCase() as ResearcherCategory) || 'SUPERVISOR';
  const requestedTab = searchParams.get('tab') as ProfileTabId | null;
  const initialTab: ProfileTabId =
    requestedTab && PROFILE_TABS.some((t) => t.id === requestedTab)
      ? requestedTab
      : 'overview';

  const [activeTab, setActiveTab] = useState<ProfileTabId>(initialTab);

  useEffect(() => {
    if (requestedTab && PROFILE_TABS.some((t) => t.id === requestedTab)) {
      setActiveTab(requestedTab);
    }
  }, [requestedTab]);
  const [profile, setProfile] = useState<ResearcherProfileFull | null>(null);
  const [loading, setLoading] = useState(true);
  const [errMsg, setErrMsg] = useState<string | null>(null);
  const [okMsg, setOkMsg] = useState<string | null>(null);

  // Supporting edit data
  const [subjects, setSubjects] = useState<PhdRoutingSubject[]>([]);
  const [centres, setCentres] = useState<PhdResearchCentre[]>([]);
  const [supervisors, setSupervisors] = useState<PhdSupervisor[]>([]);
  const [editingFaculty, setEditingFaculty] = useState<PhdSupervisor | null>(null);
  const [editingScholar, setEditingScholar] = useState<ResearchScholarDetail | null>(null);
  const [assignScholar, setAssignScholar] = useState<ResearchScholarDetail | null>(null);
  const [endSupOpen, setEndSupOpen] = useState(false);

  // Scopus inline edit state
  const [scopusId, setScopusId] = useState('');
  const [verifyScopus, setVerifyScopus] = useState(false);
  const [publicScopus, setPublicScopus] = useState(false);
  const [scopusBusy, setScopusBusy] = useState(false);

  // Superannuation override state
  const [overrideDate, setOverrideDate] = useState('');
  const [overrideReason, setOverrideReason] = useState('');
  const [overrideBusy, setOverrideBusy] = useState(false);

  const loadProfile = useCallback(async () => {
    if (!entityId) return;
    setLoading(true);
    setErrMsg(null);
    try {
      const res = await anveshanService.getResearcherFullProfile(normalizedCat, entityId);
      setProfile(res);
      const sc = res.scopus_profile;
      const loadedId =
        sc?.verified_scopus_id || sc?.pending_review_scopus_id || sc?.candidate_submitted_scopus_id || '';
      setScopusId(loadedId);
      setVerifyScopus(sc?.verification_status === 'VERIFIED');
      setPublicScopus(Boolean(sc?.is_public_enabled));
      const effSup = res.institutional_info?.effective_superannuation_date || '';
      setOverrideDate(effSup);
      setOverrideReason(res.institutional_info?.superannuation_override_reason || '');
    } catch (err: any) {
      setErrMsg(err?.response?.data?.message || err?.message || 'Unable to load researcher profile.');
    } finally {
      setLoading(false);
    }
  }, [normalizedCat, entityId]);

  useEffect(() => {
    void loadProfile();
  }, [loadProfile]);

  useEffect(() => {
    Promise.all([
      anveshanService.listRoutingSubjects(false),
      anveshanService.listResearchCentres({ active_only: false, page_size: 500 }),
      anveshanService.listSupervisors({
        active_only: false,
        include_faculty_researchers: true,
        page_size: 500,
      }),
    ])
      .then(([s, c, sup]) => {
        setSubjects(s || []);
        setCentres(c.items || []);
        setSupervisors(sup.items || []);
      })
      .catch(() => {});
  }, []);

  const handleOpenEdit = async () => {
    if (!profile) return;
    try {
      if (profile.category === 'SCHOLAR') {
        setEditingScholar(await anveshanService.getScholarDetail(profile.entity_id));
      } else {
        setEditingFaculty(await anveshanService.getSupervisor(profile.entity_id));
      }
    } catch (err: any) {
      setErrMsg(err?.message || 'Unable to load edit record.');
    }
  };

  const handleSaveScopus = async () => {
    if (!profile || !canManage) return;
    const trimmed = scopusId.trim();
    if (!/^\d{8,12}$/.test(trimmed)) {
      setErrMsg('Scopus Author ID must be 8 to 12 digits.');
      return;
    }
    setScopusBusy(true);
    setErrMsg(null);
    setOkMsg(null);
    try {
      const payload = {
        scopus_author_id: trimmed,
        verify_immediately: verifyScopus,
        is_public_enabled: publicScopus,
      };
      if (profile.category === 'SCHOLAR') {
        await anveshanService.linkScholarScopus(profile.entity_id, payload);
      } else {
        await anveshanService.linkSupervisorScopus(profile.entity_id, payload);
      }
      setOkMsg(`Scopus profile ${trimmed} saved cleanly.`);
      await loadProfile();
    } catch (err: any) {
      setErrMsg(err?.response?.data?.message || err?.message || 'Unable to save Scopus Author ID.');
    } finally {
      setScopusBusy(false);
    }
  };

  const handleSyncScopus = async () => {
    if (!profile || !canManage) return;
    setScopusBusy(true);
    setErrMsg(null);
    setOkMsg(null);
    try {
      if (profile.category === 'SCHOLAR') {
        await anveshanService.syncScholarScopus(profile.entity_id);
      } else {
        await anveshanService.syncSupervisorScopus(profile.entity_id);
      }
      setOkMsg('Scopus metrics and publications synchronized.');
      await loadProfile();
    } catch (err: any) {
      setErrMsg(err?.response?.data?.message || err?.message || 'Scopus sync failed.');
    } finally {
      setScopusBusy(false);
    }
  };

  const handleOverrideSuperannuation = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!profile || profile.category === 'SCHOLAR') return;
    if (!overrideDate) {
      setErrMsg('Override date is required.');
      return;
    }
    if (overrideReason.trim().length < 3) {
      setErrMsg('Override reason is mandatory (at least 3 characters).');
      return;
    }
    setOverrideBusy(true);
    setErrMsg(null);
    setOkMsg(null);
    try {
      const updated = await anveshanService.overrideFacultySuperannuation(profile.entity_id, {
        override_date: overrideDate,
        reason: overrideReason.trim(),
      });
      setProfile(updated);
      setOkMsg('Superannuation override saved and recorded in audit trail.');
    } catch (err: any) {
      setErrMsg(err?.response?.data?.message || err?.message || 'Unable to override superannuation.');
    } finally {
      setOverrideBusy(false);
    }
  };

  const handleClearOverride = async () => {
    if (!profile || profile.category === 'SCHOLAR') return;
    setOverrideBusy(true);
    setErrMsg(null);
    setOkMsg(null);
    try {
      const updated = await anveshanService.clearFacultySuperannuationOverride(profile.entity_id);
      setProfile(updated);
      setOkMsg('Manual override cleared; 62-year institutional calculation restored.');
    } catch (err: any) {
      setErrMsg(err?.response?.data?.message || err?.message || 'Unable to clear override.');
    } finally {
      setOverrideBusy(false);
    }
  };

  if (loading && !profile) {
    return (
      <PageContainer fluid>
        <div className="phd-module-wrap">
          <LoadingState message="Loading Researcher Profile..." />
        </div>
      </PageContainer>
    );
  }

  if (!profile) {
    return (
      <PageContainer fluid>
        <div className="phd-module-wrap">
          {errMsg && <div className="phd-banner-error" role="alert">{errMsg}</div>}
          <Link to="/modules/anveshan/researchers">
            <Button variant="outline">Back to Researcher Repository</Button>
          </Link>
        </div>
      </PageContainer>
    );
  }

  const inst = profile.institutional_info || {};
  const sc = profile.scopus_profile;
  const supInfo = profile.supervision || {};

  return (
    <PageContainer fluid>
      <div className="phd-module-wrap">
        <div className="phd-hero-row">
          <div>
            <SectionHeading
              eyebrow={`शोधसेतु (SHODHSETU) • ${RESEARCHER_CATEGORY_LABELS[profile.category].toUpperCase()} PROFILE`}
              title={profile.full_name}
              description={`${profile.overview.department_or_subject || 'Department Unassigned'} • ${
                profile.overview.research_centre_name || 'Research Centre Unassigned'
              }`}
            />
            <div style={{ display: 'flex', gap: '0.5rem', flexWrap: 'wrap', marginTop: '0.35rem' }}>
              <Badge
                variant={
                  profile.category === 'SUPERVISOR'
                    ? 'success'
                    : profile.category === 'FACULTY_RESEARCHER'
                    ? 'warning'
                    : 'info'
                }
              >
                {RESEARCHER_CATEGORY_LABELS[profile.category]}
              </Badge>
              <Badge variant={profile.is_active ? 'success' : 'neutral'}>
                {profile.is_active ? 'Active' : 'Inactive'}
              </Badge>
              <Badge variant={sc?.verification_status === 'VERIFIED' ? 'success' : 'neutral'}>
                Scopus: {sc?.verification_status || 'UNLINKED'}
              </Badge>
              <Badge variant={profile.verification_visibility.public_settings.is_public_visible ? 'info' : 'neutral'}>
                {profile.verification_visibility.public_settings.is_public_visible
                  ? 'Public Profile Approved'
                  : 'Internal Only'}
              </Badge>
            </div>
          </div>
          <div className="phd-hero-actions">
            {canManage && (
              <Button variant="primary" size="sm" onClick={() => void handleOpenEdit()}>
                Edit Researcher
              </Button>
            )}
            <Button
              variant="outline"
              size="sm"
              onClick={() => navigate('/modules/anveshan/researchers')}
            >
              Back to Repository
            </Button>
          </div>
        </div>

        {errMsg && <div className="phd-banner-error" role="alert">{errMsg}</div>}
        {okMsg && <div className="phd-banner-info">{okMsg}</div>}

        <div className="phd-tabs-bar" role="tablist" aria-label="Researcher Profile Sections">
          {PROFILE_TABS.map((t) => (
            <button
              key={t.id}
              type="button"
              role="tab"
              aria-selected={activeTab === t.id}
              className={`phd-tab-btn ${activeTab === t.id ? 'is-active' : ''}`}
              onClick={() => setActiveTab(t.id)}
            >
              {t.label}
            </button>
          ))}
        </div>

        {activeTab === 'overview' && (
          <Card title="1. Overview">
            <dl className="phd-meta-dl">
              <div>
                <dt>Category</dt>
                <dd>{RESEARCHER_CATEGORY_LABELS[profile.category]}</dd>
              </div>
              <div>
                <dt>Institutional ID</dt>
                <dd>{profile.overview.institutional_id || '—'}</dd>
              </div>
              <div>
                <dt>Department / Subject</dt>
                <dd>{profile.overview.department_or_subject || '—'}</dd>
              </div>
              <div>
                <dt>Research Centre</dt>
                <dd>{profile.overview.research_centre_name || '—'}</dd>
              </div>
              <div>
                <dt>Campus / College</dt>
                <dd>{profile.overview.campus_or_college || '—'}</dd>
              </div>
              <div>
                <dt>Verified Scopus Author ID</dt>
                <dd style={{ fontFamily: 'monospace' }}>{sc?.verified_scopus_id || 'Not Linked'}</dd>
              </div>
            </dl>
          </Card>
        )}

        {activeTab === 'institutional' && (
          <Card title="2. Institutional Information">
            {profile.category === 'SCHOLAR' ? (
              <dl className="phd-meta-dl">
                <div>
                  <dt>Ph.D. Registration Number</dt>
                  <dd>{inst.registration_number || '—'}</dd>
                </div>
                <div>
                  <dt>University Roll Number</dt>
                  <dd>{inst.university_roll_number || '—'}</dd>
                </div>
                <div>
                  <dt>Academic Status</dt>
                  <dd>{SCHOLAR_STATUS_LABELS[inst.research_status] || inst.research_status || '—'}</dd>
                </div>
                <div>
                  <dt>Registration Date</dt>
                  <dd>{inst.registration_date || '—'}</dd>
                </div>
                <div>
                  <dt>Award / Completion Date</dt>
                  <dd>{inst.award_or_completion_date || '—'}</dd>
                </div>
                <div>
                  <dt>Email</dt>
                  <dd>{inst.email || '—'}</dd>
                </div>
                <div>
                  <dt>Contact Number</dt>
                  <dd>{inst.contact_number || '—'}</dd>
                </div>
                <div>
                  <dt>Ph.D. Process Tracking Case</dt>
                  <dd>{inst.phd_case_code ? `${inst.phd_case_code} (${inst.phd_workflow_stage})` : 'Manual / Directory Record'}</dd>
                </div>
              </dl>
            ) : (
              <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
                {inst.superannuation_review_required && (
                  <div className="phd-banner-error">
                    Superannuation Review Required: Date of Birth changed or is flagged for institutional review while preserving active override rules.
                  </div>
                )}
                <dl className="phd-meta-dl">
                  <div>
                    <dt>Employee / Faculty Code</dt>
                    <dd>{inst.employee_or_faculty_code || '—'}</dd>
                  </div>
                  <div>
                    <dt>Designation</dt>
                    <dd>{inst.designation || '—'}</dd>
                  </div>
                  <div>
                    <dt>Email</dt>
                    <dd>{inst.email || '—'}</dd>
                  </div>
                  <div>
                    <dt>Phone</dt>
                    <dd>{inst.phone || '—'}</dd>
                  </div>
                  <div>
                    <dt>Date of Birth</dt>
                    <dd>{inst.date_of_birth || '—'}</dd>
                  </div>
                  <div>
                    <dt>Auto-Calculated Superannuation (Age 62)</dt>
                    <dd>{inst.calculated_superannuation_date || '—'}</dd>
                  </div>
                  <div>
                    <dt>Effective Superannuation Date</dt>
                    <dd>
                      <strong>{inst.effective_superannuation_date || '—'}</strong>{' '}
                      {inst.is_superannuation_overridden && (
                        <Badge variant="warning" size="sm">
                          Manual Override
                        </Badge>
                      )}
                    </dd>
                  </div>
                  {inst.superannuation_override_reason && (
                    <div>
                      <dt>Override Reason</dt>
                      <dd>{inst.superannuation_override_reason}</dd>
                    </div>
                  )}
                </dl>

                {canManage && (
                  <form
                    onSubmit={handleOverrideSuperannuation}
                    style={{
                      padding: '0.85rem',
                      borderRadius: '8px',
                      border: '1px solid #e2e8f0',
                      background: '#f8fafc',
                    }}
                  >
                    <h4 style={{ margin: '0 0 0.5rem', fontSize: '0.9rem' }}>
                      Manager Superannuation Override Governance
                    </h4>
                    <div className="phd-form-grid">
                      <label className="phd-field">
                        <span>Effective Superannuation Date *</span>
                        <input
                          type="date"
                          required
                          value={overrideDate}
                          onChange={(e) => setOverrideDate(e.target.value)}
                        />
                      </label>
                      <label className="phd-field">
                        <span>Mandatory Override Reason *</span>
                        <input
                          type="text"
                          required
                          value={overrideReason}
                          onChange={(e) => setOverrideReason(e.target.value)}
                          placeholder="e.g. Institutional extension / Retirement adjustment"
                        />
                      </label>
                    </div>
                    <div style={{ display: 'flex', gap: '0.5rem', marginTop: '0.5rem' }}>
                      <Button type="submit" variant="primary" size="sm" isLoading={overrideBusy}>
                        Save Override
                      </Button>
                      {inst.is_superannuation_overridden && (
                        <Button
                          type="button"
                          variant="outline"
                          size="sm"
                          disabled={overrideBusy}
                          onClick={() => void handleClearOverride()}
                        >
                          Restore Age-62 Calculation
                        </Button>
                      )}
                    </div>
                  </form>
                )}

                {inst.superannuation_history && inst.superannuation_history.length > 0 && (
                  <TableCard title="Superannuation Change & Override Audit History">
                    <table className="phd-table">
                      <thead>
                        <tr>
                          <th>Event</th>
                          <th>Calculated Date</th>
                          <th>Effective Date</th>
                          <th>Reason</th>
                          <th>Recorded</th>
                        </tr>
                      </thead>
                      <tbody>
                        {inst.superannuation_history.map((h) => (
                          <tr key={h.id}>
                            <td>{h.event_type}</td>
                            <td>{h.new_calculated_date || '—'}</td>
                            <td>{h.new_effective_date}</td>
                            <td>{h.reason}</td>
                            <td>{h.created_at?.slice(0, 10) || '—'}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </TableCard>
                )}

                {profile.category === 'SUPERVISOR' && (
                  <div style={{ marginTop: 16 }}>
                    <div style={{ marginBottom: 12 }}>
                      <Link
                        to="/modules/anveshan/documents/reviews"
                        className="text-xs font-medium text-indigo-700 hover:underline"
                      >
                        Open Supervisor CV &amp; Document Review Queue →
                      </Link>
                    </div>
                    <SupervisorSelfServiceAccessPanel
                      supervisorId={profile.entity_id}
                      canManage={canManage}
                    />
                    <div style={{ marginTop: 12 }}>
                      <SupervisorProfileKeyPanel
                        supervisorId={profile.entity_id}
                        canManage={canManage}
                      />
                    </div>
                  </div>
                )}
              </div>
            )}
          </Card>
        )}

        {activeTab === 'research' && (
          <Card title="3. Research Interests & Expertise">
            <dl className="phd-meta-dl">
              {profile.research_interests_expertise.research_title && (
                <div>
                  <dt>Research Topic / Title</dt>
                  <dd>{profile.research_interests_expertise.research_title}</dd>
                </div>
              )}
              {profile.research_interests_expertise.research_area && (
                <div>
                  <dt>Research Area</dt>
                  <dd>{profile.research_interests_expertise.research_area}</dd>
                </div>
              )}
              {profile.research_interests_expertise.academic_qualifications && (
                <div>
                  <dt>Academic Qualifications</dt>
                  <dd>{profile.research_interests_expertise.academic_qualifications}</dd>
                </div>
              )}
              {profile.research_interests_expertise.research_expertise && (
                <div>
                  <dt>Research Expertise</dt>
                  <dd>{profile.research_interests_expertise.research_expertise}</dd>
                </div>
              )}
              {profile.research_interests_expertise.research_interests && (
                <div>
                  <dt>Research Interests</dt>
                  <dd>{profile.research_interests_expertise.research_interests}</dd>
                </div>
              )}
              <div>
                <dt>Scopus Subject Areas</dt>
                <dd>
                  {profile.research_interests_expertise.scopus_subject_areas?.length
                    ? profile.research_interests_expertise.scopus_subject_areas.join(', ')
                    : '—'}
                </dd>
              </div>
            </dl>
          </Card>
        )}

        {activeTab === 'scopus' && (
          <Card title="4. Scopus Research Profile">
            {canManage && sc?.verified_scopus_id && (
              <div style={{ display: 'flex', justifyContent: 'flex-end', marginBottom: '0.65rem' }}>
                <Button
                  variant="outline"
                  size="sm"
                  isLoading={scopusBusy}
                  onClick={() => void handleSyncScopus()}
                >
                  Sync Scopus Now
                </Button>
              </div>
            )}
            <ScopusProfileFormSection
              targetType={profile.category}
              targetId={profile.entity_id}
              scopusAuthorId={scopusId}
              onChangeScopusAuthorId={setScopusId}
              verifyImmediately={verifyScopus}
              onChangeVerifyImmediately={setVerifyScopus}
              isPublicEnabled={publicScopus}
              onChangeIsPublicEnabled={setPublicScopus}
              canVerify={canManage}
              existingStatus={sc?.verification_status}
              existingVerifiedId={sc?.verified_scopus_id}
              existingPendingId={sc?.pending_review_scopus_id || sc?.candidate_submitted_scopus_id}
              sharedAcrossDirectories={Boolean(sc?.shared_with_scholar || sc?.shared_with_supervisor)}
              onSaveScopusOnly={canManage ? handleSaveScopus : undefined}
              savingScopusOnly={scopusBusy}
            />
          </Card>
        )}

        {activeTab === 'publications' && (
          <TableCard
            title="5. Publications"
            subtitle={`${profile.publications.length} deduplicated Scopus publication(s) synced`}
            isEmpty={profile.publications.length === 0}
            emptyTitle="No synced Scopus publications yet"
            emptyDescription="Verify Scopus ID and run Sync Scopus Now to populate publications."
          >
            <div className="phd-table-scroll">
              <table className="phd-table">
                <thead>
                  <tr>
                    <th>Title</th>
                    <th>Journal / Source</th>
                    <th>Year</th>
                    <th>Citations</th>
                    <th>DOI / Link</th>
                  </tr>
                </thead>
                <tbody>
                  {profile.publications.map((pub) => (
                    <tr key={pub.id}>
                      <td>{pub.title}</td>
                      <td>{pub.source_title || '—'}</td>
                      <td>{pub.publication_year || '—'}</td>
                      <td>{pub.cited_by_count}</td>
                      <td>
                        {pub.doi ? (
                          <a
                            href={`https://doi.org/${pub.doi}`}
                            target="_blank"
                            rel="noreferrer"
                          >
                            {pub.doi}
                          </a>
                        ) : (
                          '—'
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </TableCard>
        )}

        {activeTab === 'metrics' && (
          <Card title="6. Research Metrics">
            <div className="phd-kpi-grid">
              <div className="phd-kpi-card">
                <div className="phd-kpi-label">Total Publications</div>
                <div className="phd-kpi-value">
                  {profile.research_metrics.total_all_publications ??
                    profile.research_metrics.total_publications ??
                    '—'}
                </div>
              </div>
              <div className="phd-kpi-card">
                <div className="phd-kpi-label">Scopus Indexed Publications</div>
                <div className="phd-kpi-value">
                  {profile.research_metrics.scopus_indexed_publications ??
                    profile.research_metrics.total_publications ??
                    '—'}
                </div>
              </div>
              <div className="phd-kpi-card phd-kpi-card--teal">
                <div className="phd-kpi-label">Total Citations</div>
                <div className="phd-kpi-value">{profile.research_metrics.total_citations ?? '—'}</div>
              </div>
              <div className="phd-kpi-card phd-kpi-card--gold">
                <div className="phd-kpi-label">H-Index</div>
                <div className="phd-kpi-value">
                  {profile.research_metrics.h_index !== null && profile.research_metrics.h_index !== undefined
                    ? profile.research_metrics.h_index
                    : profile.research_metrics.metrics_entitlement_status === 'ENTITLEMENT_RESTRICTED'
                    ? 'Unavailable (Entitlement)'
                    : 'Unavailable'}
                </div>
              </div>
              <div className="phd-kpi-card phd-kpi-card--success">
                <div className="phd-kpi-label">Last Synced</div>
                <div className="phd-kpi-value" style={{ fontSize: '0.92rem' }}>
                  {(profile.research_metrics.last_successful_sync_at ||
                    (profile.scopus_profile?.last_successful_sync_at as string | undefined))
                    ? new Date(
                        (profile.research_metrics.last_successful_sync_at ||
                          profile.scopus_profile?.last_successful_sync_at) as string
                      ).toLocaleDateString('en-IN', {
                        day: '2-digit',
                        month: 'short',
                        year: 'numeric',
                      })
                    : '—'}
                </div>
              </div>
            </div>
            {(profile.research_metrics.attribution || profile.scopus_profile?.last_successful_sync_at) && (
              <p style={{ fontSize: '0.78rem', color: '#64748b', marginTop: '0.75rem' }}>
                {profile.research_metrics.attribution || 'Source: Scopus (Elsevier)'}
                {profile.scopus_profile?.last_successful_sync_at
                  ? ` • Last synchronized: ${new Date(profile.scopus_profile.last_successful_sync_at).toLocaleDateString('en-IN', {
                      day: '2-digit',
                      month: 'short',
                      year: 'numeric',
                    })}`
                  : ''}
              </p>
            )}
          </Card>
        )}

        {activeTab === 'supervision' && (
          <Card title="7. Supervision Relationships & History">
            {profile.category === 'SCHOLAR' && canManage && (
              <div style={{ display: 'flex', justifyContent: 'flex-end', gap: '0.45rem', marginBottom: '0.65rem' }}>
                <Button
                  variant="outline"
                  size="sm"
                  onClick={async () => {
                    const d = await anveshanService.getScholarDetail(profile.entity_id);
                    setAssignScholar(d);
                  }}
                >
                  {supInfo.current_supervisor_id ? 'Reassign Supervisor' : 'Assign Supervisor'}
                </Button>
                {supInfo.current_supervisor_id && (
                  <Button variant="outline" size="sm" onClick={() => setEndSupOpen(true)}>
                    End Supervision
                  </Button>
                )}
              </div>
            )}
            {profile.category === 'SCHOLAR' ? (
              <div style={{ display: 'flex', flexDirection: 'column', gap: '0.9rem' }}>
                <dl className="phd-meta-dl">
                  <div>
                    <dt>Current Supervisor</dt>
                    <dd>{supInfo.current_supervisor_name || 'Unassigned'}</dd>
                  </div>
                  <div>
                    <dt>Co-Supervisor</dt>
                    <dd>{supInfo.co_supervisor_name || '—'}</dd>
                  </div>
                  <div>
                    <dt>Assigned Since</dt>
                    <dd>{supInfo.supervisor_assigned_from || '—'}</dd>
                  </div>
                </dl>
                <div className="phd-table-scroll">
                  <table className="phd-table">
                    <thead>
                      <tr>
                        <th>Supervisor</th>
                        <th>Status</th>
                        <th>From</th>
                        <th>Ended</th>
                        <th>Reason</th>
                      </tr>
                    </thead>
                    <tbody>
                      {(supInfo.supervision_history || []).map((h) => (
                        <tr key={h.id}>
                          <td>{h.supervisor_name}</td>
                          <td>
                            <Badge variant={h.is_current ? 'success' : 'neutral'} size="sm">
                              {h.is_current ? 'Active' : 'Past'}
                            </Badge>
                          </td>
                          <td>{h.assigned_from}</td>
                          <td>{h.ended_at || '—'}</td>
                          <td>{h.change_reason || '—'}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            ) : (
              <div style={{ display: 'flex', flexDirection: 'column', gap: '0.9rem' }}>
                <dl className="phd-meta-dl">
                  <div>
                    <dt>Currently Guided Scholars</dt>
                    <dd>{supInfo.metrics?.currently_guided ?? 0}</dd>
                  </div>
                  <div>
                    <dt>Completed / Awarded</dt>
                    <dd>{supInfo.metrics?.completed_awarded ?? 0}</dd>
                  </div>
                  <div>
                    <dt>Previously Guided</dt>
                    <dd>{supInfo.metrics?.previously_guided ?? 0}</dd>
                  </div>
                </dl>
                <div className="phd-table-scroll">
                  <table className="phd-table">
                  <thead>
                    <tr>
                      <th>Scholar</th>
                      <th>Reg. No.</th>
                      <th>Category</th>
                      <th>From</th>
                      <th>Ended</th>
                    </tr>
                  </thead>
                  <tbody>
                    {[
                      ...(supInfo.currently_guided_scholars || []).map((s) => ({ ...s, _b: 'Current' })),
                      ...(supInfo.completed_scholars || []).map((s) => ({ ...s, _b: 'Completed' })),
                      ...(supInfo.previously_guided_scholars || []).map((s) => ({ ...s, _b: 'Previous' })),
                    ].map((s, idx) => (
                      <tr key={`${s.scholar_id}-${idx}`}>
                        <td>
                          <Link to={`/modules/anveshan/researchers/SCHOLAR/${s.scholar_id}`}>
                            {s.scholar_name}
                          </Link>
                        </td>
                        <td>{s.registration_number || '—'}</td>
                        <td>{s._b}</td>
                        <td>{s.assigned_from || '—'}</td>
                        <td>{s.ended_at || '—'}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
                </div>
              </div>
            )}
          </Card>
        )}

        {activeTab === 'visibility' && (
          <Card title="8. Verification & Public Directory Visibility">
            <PublicVisibilitySettingsSection
              targetType={profile.category}
              targetId={profile.entity_id}
              canManage={canManage}
              onUpdated={() => {
                void loadProfile();
              }}
            />
          </Card>
        )}

        {activeTab === 'activity' && (
          <TableCard
            title="9. Activity & Scopus Sync History"
            isEmpty={profile.activity_sync_history.length === 0}
            emptyTitle="No recorded activity yet"
            emptyDescription="No recorded activity or sync events yet."
          >
            <div className="phd-table-scroll">
              <table className="phd-table">
                <thead>
                  <tr>
                    <th>Timestamp</th>
                    <th>Type</th>
                    <th>Event</th>
                    <th>Details</th>
                  </tr>
                </thead>
                <tbody>
                  {profile.activity_sync_history.map((a, idx) => (
                    <tr key={`${a.kind}-${idx}`}>
                      <td>{a.timestamp ? String(a.timestamp).slice(0, 19).replace('T', ' ') : '—'}</td>
                      <td>
                        <Badge variant="neutral" size="sm">
                          {a.kind}
                        </Badge>
                      </td>
                      <td>{a.title}</td>
                      <td>{a.details || '—'}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </TableCard>
        )}

        <SupervisorFormModal
          isOpen={Boolean(editingFaculty)}
          editingSupervisor={editingFaculty}
          allowCategorySelect
          centres={centres}
          subjects={subjects}
          onClose={() => setEditingFaculty(null)}
          onSaved={async (msg) => {
            setOkMsg(msg);
            await loadProfile();
          }}
        />

        <EditScholarModal
          isOpen={Boolean(editingScholar)}
          scholar={editingScholar}
          centres={centres}
          subjects={subjects}
          onClose={() => setEditingScholar(null)}
          onSaved={async (_u, msg) => {
            setOkMsg(msg);
            await loadProfile();
          }}
        />

        <AssignSupervisorModal
          isOpen={Boolean(assignScholar)}
          scholar={assignScholar}
          supervisors={supervisors}
          onClose={() => setAssignScholar(null)}
          onAssigned={async (_u, msg) => {
            setOkMsg(msg);
            await loadProfile();
          }}
        />

        <EndSupervisionModal
          isOpen={endSupOpen}
          scholarId={profile.entity_id}
          scholarName={profile.full_name}
          onClose={() => setEndSupOpen(false)}
          onEnded={async (_u, msg) => {
            setOkMsg(msg);
            await loadProfile();
          }}
        />
      </div>
    </PageContainer>
  );
};
