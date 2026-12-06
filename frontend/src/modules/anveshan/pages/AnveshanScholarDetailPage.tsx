import React, { useCallback, useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import {
  Badge,
  Button,
  Card,
  EmptyState,
  PageContainer,
  SectionHeading,
  TableCard,
} from '@vyasa/ui';
import { useAuth } from '../../../context/AuthContext';
import {
  AssignSupervisorModal,
  EditScholarModal,
} from '../components/AnveshanScholarModals';
import { PublicVisibilitySettingsSection } from '../components/PublicVisibilitySettingsSection';
import { ScholarScopusSection } from '../components/ScholarScopusSection';
import { anveshanService } from '../services/anveshanService';
import {
  PhdResearchCentre,
  PhdRoutingSubject,
  PhdSupervisor,
} from '../types/anveshan';
import {
  ResearchScholarDetail,
  SCHOLAR_STATUS_LABELS,
} from '../types/scholars';
import {
  formatScholarDate,
  statusBadgeVariant,
} from './AnveshanResearchScholarsPage';
import '../../sama-veda/phd/components/phdTracking.css';

export const AnveshanScholarDetailPage: React.FC = () => {
  const { scholarId } = useParams<{ scholarId: string }>();
  const { isManager, isSuperAdmin } = useAuth();
  const canManage = Boolean(isManager && !isSuperAdmin);

  const [detail, setDetail] = useState<ResearchScholarDetail | null>(null);
  const [subjects, setSubjects] = useState<PhdRoutingSubject[]>([]);
  const [centres, setCentres] = useState<PhdResearchCentre[]>([]);
  const [supervisors, setSupervisors] = useState<PhdSupervisor[]>([]);
  const [loading, setLoading] = useState(true);
  const [errMsg, setErrMsg] = useState<string | null>(null);
  const [okMsg, setOkMsg] = useState<string | null>(null);
  const [showAssignModal, setShowAssignModal] = useState(false);
  const [showEditModal, setShowEditModal] = useState(false);

  const loadDetail = useCallback(async () => {
    if (!scholarId) return;
    setLoading(true);
    setErrMsg(null);
    try {
      const res = await anveshanService.getScholarDetail(scholarId);
      setDetail(res);
    } catch (err: any) {
      setErrMsg(err?.response?.data?.message || err?.message || 'Unable to load scholar profile.');
    } finally {
      setLoading(false);
    }
  }, [scholarId]);

  useEffect(() => {
    void loadDetail();
  }, [loadDetail]);

  useEffect(() => {
    if (!canManage) return;
    Promise.all([
      anveshanService.listRoutingSubjects(false),
      anveshanService.listResearchCentres({ active_only: false, page_size: 500 }),
      anveshanService.listSupervisors({ active_only: false, page_size: 500 }),
    ])
      .then(([subRes, rcRes, supRes]) => {
        setSubjects(subRes || []);
        setCentres(rcRes.items || []);
        setSupervisors(supRes.items || []);
      })
      .catch(() => {
        // Ignore dropdown preload errors
      });
  }, [canManage]);

  const handleUpdated = async (updated: ResearchScholarDetail, msg: string) => {
    setDetail(updated);
    setOkMsg(msg);
  };

  return (
    <PageContainer fluid>
      <div className="phd-module-wrap">
        <div className="phd-hero-row">
          <div>
            <Link to="/modules/anveshan/scholars" style={{ fontSize: '0.88rem', color: '#1d4ed8' }}>
              &larr; Back to Research Scholars Directory
            </Link>
            <SectionHeading
              eyebrow="SHODHSETU | RESEARCH SCHOLAR PROFILE"
              title={detail?.scholar_name || 'Research Scholar Profile'}
              description="Official university research scholar profile, academic affiliation, and supervision history."
            />
          </div>
          {detail && canManage && (
            <div className="phd-hero-actions">
              <Button variant="outline" size="sm" onClick={() => setShowEditModal(true)}>
                Edit Academic Details
              </Button>
              <Button variant="primary" size="sm" onClick={() => setShowAssignModal(true)}>
                {detail.supervisor_id ? 'Change Supervisor' : 'Assign Supervisor'}
              </Button>
            </div>
          )}
        </div>

        {errMsg && <div className="phd-banner-error">{errMsg}</div>}
        {okMsg && <div className="phd-banner-info">{okMsg}</div>}

        {loading ? (
          <Card>
            <div style={{ padding: '2rem', textAlign: 'center', color: '#64748b' }}>
              Loading scholar profile...
            </div>
          </Card>
        ) : !detail ? (
          <EmptyState
            title="Scholar profile not found"
            description="The requested research scholar record could not be located."
            action={
              <Link to="/modules/anveshan/scholars">
                <Button variant="outline">Return to Directory</Button>
              </Link>
            }
          />
        ) : (
          <div style={{ display: 'flex', flexDirection: 'column', gap: '1.25rem' }}>
            <Card>
              <div className="phd-profile-banner">
                <div>
                  <h2 style={{ margin: 0, fontSize: '1.2rem', color: '#0f2b48' }}>
                    {detail.scholar_name}
                  </h2>
                  <div style={{ fontSize: '0.88rem', color: '#475569', marginTop: '0.25rem' }}>
                    {detail.registration_number
                      ? `Registration No: ${detail.registration_number}`
                      : 'Registration Number Pending'}
                    {detail.university_roll_number
                      ? ` • Roll No: ${detail.university_roll_number}`
                      : ''}
                  </div>
                </div>
                <div style={{ display: 'flex', gap: '0.5rem', alignItems: 'center', flexWrap: 'wrap' }}>
                  <Badge variant={statusBadgeVariant(detail.research_status)} size="sm">
                    {SCHOLAR_STATUS_LABELS[detail.research_status] || detail.research_status}
                  </Badge>
                  <Badge
                    variant={detail.account_status === 'ACTIVE' ? 'success' : 'neutral'}
                    size="sm"
                  >
                    {detail.account_status === 'PHD_TRACKING'
                      ? 'Ph.D. Process Record'
                      : detail.account_status}
                  </Badge>
                </div>
              </div>

              <div className="phd-form-section" style={{ marginTop: '1rem' }}>
                <h3 className="phd-form-section__title">Academic &amp; Contact Information</h3>
                <dl className="phd-meta-dl">
                  <div>
                    <dt>Email</dt>
                    <dd>{detail.email || 'Not recorded'}</dd>
                  </div>
                  <div>
                    <dt>Contact Number</dt>
                    <dd>{detail.contact_number || 'Not recorded'}</dd>
                  </div>
                  <div>
                    <dt>Subject</dt>
                    <dd>{detail.subject_name || 'Not specified'}</dd>
                  </div>
                  <div>
                    <dt>Department</dt>
                    <dd>{detail.department || detail.subject_name || 'Not specified'}</dd>
                  </div>
                  <div>
                    <dt>Research Centre</dt>
                    <dd>
                      {detail.research_centre_name || 'Unassigned'}
                      {detail.research_centre_code ? ` (${detail.research_centre_code})` : ''}
                    </dd>
                  </div>
                  <div>
                    <dt>Campus / College</dt>
                    <dd>{detail.campus_or_college || 'Not specified'}</dd>
                  </div>
                  <div>
                    <dt>Registration Date</dt>
                    <dd>
                      {formatScholarDate(detail.registration_date)}
                      {detail.registration_year ? ` (${detail.registration_year})` : ''}
                    </dd>
                  </div>
                  <div>
                    <dt>Award / Completion Date</dt>
                    <dd>{formatScholarDate(detail.award_or_completion_date)}</dd>
                  </div>
                  <div>
                    <dt>Research Area / Topic</dt>
                    <dd>{detail.research_area || 'Not yet recorded'}</dd>
                  </div>
                  {detail.phd_case_code && (
                    <div>
                      <dt>Ph.D. Tracking Reference</dt>
                      <dd>
                        {detail.phd_case_code}
                        {detail.phd_workflow_stage ? ` (${detail.phd_workflow_stage})` : ''}
                      </dd>
                    </div>
                  )}
                </dl>
              </div>

              <div className="phd-form-section" style={{ marginTop: '1rem' }}>
                <h3 className="phd-form-section__title">Current Supervision</h3>
                <dl className="phd-meta-dl">
                  <div>
                    <dt>Assigned Supervisor</dt>
                    <dd>
                      {detail.supervisor_name || 'Not yet assigned'}
                      {detail.supervisor_designation ? ` — ${detail.supervisor_designation}` : ''}
                    </dd>
                  </div>
                  <div>
                    <dt>Supervisor Code &amp; Contact</dt>
                    <dd>
                      {detail.supervisor_code || '—'}
                      {detail.supervisor_email ? ` • ${detail.supervisor_email}` : ''}
                    </dd>
                  </div>
                  <div>
                    <dt>Assigned From</dt>
                    <dd>{formatScholarDate(detail.supervisor_assigned_from)}</dd>
                  </div>
                  <div>
                    <dt>Co-Supervisor</dt>
                    <dd>{detail.co_supervisor_name || 'Not applicable'}</dd>
                  </div>
                </dl>
              </div>
            </Card>

            <TableCard
              title="Supervision History"
              subtitle="Complete chronological record of current and previous supervisors assigned to this scholar"
              isEmpty={detail.supervision_history.length === 0}
              emptyTitle="No supervision assignments recorded"
              emptyDescription="Assign a Research Supervisor to start tracking supervision history."
            >
              <div className="phd-table-scroll">
                <table className="phd-table">
                  <thead>
                    <tr>
                      <th>Supervisor</th>
                      <th>Research Centre</th>
                      <th>Status</th>
                      <th>Assigned From</th>
                      <th>Ended On</th>
                      <th>Notes</th>
                    </tr>
                  </thead>
                  <tbody>
                    {detail.supervision_history.map((sv) => (
                      <tr key={sv.id}>
                        <td>
                          <strong>{sv.supervisor_name}</strong>
                          {(sv.supervisor_designation || sv.supervisor_code) && (
                            <div style={{ fontSize: '0.78rem', color: '#64748b' }}>
                              {sv.supervisor_designation || ''}
                              {sv.supervisor_code ? ` • ${sv.supervisor_code}` : ''}
                            </div>
                          )}
                        </td>
                        <td>{sv.research_centre_name || '—'}</td>
                        <td>
                          <Badge variant={sv.is_current ? 'success' : 'neutral'} size="sm">
                            {sv.is_current ? 'Current Supervisor' : 'Previously Assigned'}
                          </Badge>
                        </td>
                        <td>{formatScholarDate(sv.assigned_from)}</td>
                        <td>{sv.ended_at ? formatScholarDate(sv.ended_at) : '—'}</td>
                        <td>{sv.change_reason || '—'}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </TableCard>

            <ScholarScopusSection
              scholarId={detail.scholar_id}
              scholarName={detail.scholar_name}
              canManage={canManage}
            />

            <PublicVisibilitySettingsSection
              targetType="SCHOLAR"
              targetId={detail.scholar_id}
              canManage={canManage}
              onUpdated={() => void loadDetail()}
            />
          </div>
        )}
      </div>

      <AssignSupervisorModal
        isOpen={showAssignModal}
        scholar={detail}
        supervisors={supervisors}
        onClose={() => setShowAssignModal(false)}
        onAssigned={handleUpdated}
      />

      <EditScholarModal
        isOpen={showEditModal}
        scholar={detail}
        centres={centres}
        subjects={subjects}
        onClose={() => setShowEditModal(false)}
        onSaved={handleUpdated}
      />
    </PageContainer>
  );
};
