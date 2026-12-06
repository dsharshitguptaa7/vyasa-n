import React, { useCallback, useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import {
  AppIcon,
  Badge,
  Button,
  Card,
  EmptyState,
  LoadingState,
  PageContainer,
  SectionHeading,
  TableCard,
  formatDateIST,
  vyasaColors,
} from '@vyasa/ui';
import { useAuth } from '../../../../context/AuthContext';
import { phdTrackingService } from '../services/phdTrackingService';
import { PhdPendencyDashboard } from '../types/phdTracking';
import { PhdStageBadge } from '../components/PhdStageBadge';
import { PhdDashboardCharts } from '../components/PhdDashboardCharts';
import '../components/phdTracking.css';

export const PhdPendencyDashboardPage: React.FC = () => {
  const navigate = useNavigate();
  const { authorityRole, isManager, isDean, isAssistantDean, isViceChancellor } = useAuth();
  const [dashboard, setDashboard] = useState<PhdPendencyDashboard | null>(null);
  const [thresholdDays, setThresholdDays] = useState<number>(15);
  const [loading, setLoading] = useState<boolean>(true);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const loadDashboard = useCallback(async (days: number) => {
    setLoading(true);
    setErrorMsg(null);
    try {
      const data = await phdTrackingService.getPendencyDashboard(days);
      setDashboard(data);
    } catch (err: unknown) {
      setErrorMsg(err instanceof Error ? err.message : 'Unable to load Ph.D. process overview.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadDashboard(thresholdDays);
  }, [loadDashboard, thresholdDays]);

  const roleScopeLabel = isManager
    ? 'Manager Full Register Access'
    : isAssistantDean
    ? 'Assistant Dean Subject Cluster View'
    : isDean
    ? 'Dean University Overview'
    : isViceChancellor
    ? 'Vice Chancellor Read-Only Overview'
    : authorityRole || 'Authorized University Official';

  const stageEntries = dashboard
    ? Object.entries(dashboard.stage_counts).filter(([, count]) => count > 0)
    : [];

  return (
    <PageContainer fluid>
      <div className="phd-module-wrap">
        <div className="phd-hero-row">
          <div>
            <SectionHeading
              eyebrow="SAMIKSHA | PH.D. RESEARCH TRACKING"
              title="Ph.D. Ongoing Tracking Dashboard"
              description="Track Ph.D. candidate progress, reports awaited from external experts, and pending university actions."
            />
            <div style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: '0.5rem' }}>
              <Badge variant="gold" size="sm">
                {roleScopeLabel}
              </Badge>
              {(isDean || isViceChancellor) && (
                <Badge variant="primary" size="sm">
                  University Overview
                </Badge>
              )}
            </div>
          </div>

          <div className="phd-hero-actions">
            <label className="phd-compact-threshold" htmlFor="phd-delay-days-input">
              <span>Mark delayed after</span>
              <input
                id="phd-delay-days-input"
                type="number"
                min={1}
                max={365}
                value={thresholdDays}
                onChange={(e) => setThresholdDays(Math.max(1, Number(e.target.value) || 15))}
                className="phd-input"
              />
              <span>days</span>
            </label>
            <Button variant="outline" size="sm" onClick={() => navigate('/modules/sama-veda/phd/candidates')}>
              Candidate Register
            </Button>
            <Button variant="outline" size="sm" onClick={() => navigate('/modules/anveshan/supervisors')}>
              SHODHSETU Directories
            </Button>
            {isManager && (
              <Button variant="primary" size="sm" onClick={() => navigate('/modules/sama-veda/phd/candidates?create=1')}>
                + Add Candidate Record
              </Button>
            )}
          </div>
        </div>

        {errorMsg && <div className="phd-banner-error">{errorMsg}</div>}

        {loading && !dashboard ? (
          <LoadingState message="Loading Ph.D. process overview..." />
        ) : dashboard ? (
          <>
            {/* Five Core Summary KPI Cards */}
            <div className="phd-kpi-grid">
              <div className="phd-kpi-card">
                <div className="phd-kpi-head">
                  <span className="phd-kpi-label">Total Candidates</span>
                  <span className="phd-kpi-icon">
                    <AppIcon name="users" size={18} color={vyasaColors.primary} />
                  </span>
                </div>
                <div className="phd-kpi-value">{dashboard.total_registered}</div>
                <div className="phd-kpi-sub">All Ph.D. candidate records in your scope</div>
              </div>

              <div className="phd-kpi-card phd-kpi-card--teal">
                <div className="phd-kpi-head">
                  <span className="phd-kpi-label">Ongoing Cases</span>
                  <span className="phd-kpi-icon phd-kpi-icon--teal">
                    <AppIcon name="clock" size={18} color={vyasaColors.teal} />
                  </span>
                </div>
                <div className="phd-kpi-value">{dashboard.in_progress_count}</div>
                <div className="phd-kpi-sub">Candidates currently progressing through stages</div>
              </div>

              <div className="phd-kpi-card phd-kpi-card--gold">
                <div className="phd-kpi-head">
                  <span className="phd-kpi-label">Reports Awaited</span>
                  <span className="phd-kpi-icon phd-kpi-icon--gold">
                    <AppIcon name="file-text" size={18} color={vyasaColors.gold} />
                  </span>
                </div>
                <div className="phd-kpi-value">{dashboard.awaiting_expert_reports_count}</div>
                <div className="phd-kpi-sub">Candidates waiting on external expert reports</div>
              </div>

              <div
                className={`phd-kpi-card ${
                  dashboard.overdue_expert_reports_count > 0
                    ? 'phd-kpi-card--danger'
                    : 'phd-kpi-card--saffron'
                }`}
              >
                <div className="phd-kpi-head">
                  <span className="phd-kpi-label">Delayed Reports</span>
                  <span
                    className={`phd-kpi-icon ${
                      dashboard.overdue_expert_reports_count > 0
                        ? 'phd-kpi-icon--danger'
                        : 'phd-kpi-icon--saffron'
                    }`}
                  >
                    <AppIcon
                      name="alert-circle"
                      size={18}
                      color={
                        dashboard.overdue_expert_reports_count > 0
                          ? vyasaColors.danger
                          : vyasaColors.saffron
                      }
                    />
                  </span>
                </div>
                <div
                  className="phd-kpi-value"
                  style={{
                    color:
                      dashboard.overdue_expert_reports_count > 0
                        ? vyasaColors.danger
                        : vyasaColors.primary,
                  }}
                >
                  {dashboard.overdue_expert_reports_count}
                </div>
                <div className="phd-kpi-sub">
                  Expert reports waiting over {dashboard.overdue_threshold_days} days
                </div>
              </div>

              <div className="phd-kpi-card phd-kpi-card--success">
                <div className="phd-kpi-head">
                  <span className="phd-kpi-label">Completed / Cancelled</span>
                  <span className="phd-kpi-icon phd-kpi-icon--success">
                    <AppIcon name="check-circle" size={18} color={vyasaColors.success} />
                  </span>
                </div>
                <div className="phd-kpi-value">
                  {dashboard.closed_count} / {dashboard.cancelled_count}
                </div>
                <div className="phd-kpi-sub">Completed processes vs cancelled records</div>
              </div>
            </div>

            {/* Institutional Analytics Charts */}
            <PhdDashboardCharts dashboard={dashboard} />

            {/* Pending Work: Reports Awaited & Candidates Waiting for Updates */}
            <div className="phd-split-grid">
              <TableCard
                title="Reports Awaited from Experts"
                subtitle="External expert evaluations ordered by days waiting"
                isEmpty={dashboard.pending_expert_evaluations.length === 0}
                emptyTitle="No reports currently awaited"
                emptyDescription="All assigned current experts have submitted their reports."
              >
                <table className="phd-table">
                  <thead>
                    <tr>
                      <th>Candidate & Reference</th>
                      <th>Expert</th>
                      <th>Days Waiting</th>
                      <th>Status</th>
                    </tr>
                  </thead>
                  <tbody>
                    {dashboard.pending_expert_evaluations.map((exp) => (
                      <tr
                        key={exp.expert_assignment_id}
                        className={exp.is_overdue ? 'phd-table-row--delayed' : undefined}
                      >
                        <td>
                          <Link
                            to={`/modules/sama-veda/phd/candidates/${exp.candidate_id}`}
                            style={{ fontWeight: 600 }}
                          >
                            {exp.candidate_name}
                          </Link>
                          <div style={{ fontSize: '0.78rem', color: '#64748b' }}>
                            {exp.case_code} • {exp.registration_number}
                          </div>
                        </td>
                        <td>
                          <div>
                            Expert {exp.slot_number}: {exp.expert_name}
                          </div>
                          <div style={{ fontSize: '0.78rem', color: '#64748b' }}>
                            {exp.expert_institution} • Sent {exp.dispatch_date}
                          </div>
                        </td>
                        <td
                          style={{
                            fontWeight: 700,
                            color: exp.is_overdue ? vyasaColors.danger : vyasaColors.primary,
                          }}
                        >
                          {exp.days_pending} days
                        </td>
                        <td>
                          {exp.is_overdue ? (
                            <Badge variant="danger" size="sm">
                              Delayed
                            </Badge>
                          ) : (
                            <Badge variant="warning" size="sm">
                              Awaiting
                            </Badge>
                          )}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </TableCard>

              <TableCard
                title="Candidates Waiting for Updates"
                subtitle="Ongoing candidate records ordered by days since last update"
                isEmpty={dashboard.active_candidate_pendencies.length === 0}
                emptyTitle="No ongoing candidate records"
                emptyDescription="All registered records are either completed or cancelled."
              >
                <table className="phd-table">
                  <thead>
                    <tr>
                      <th>Candidate & Reference</th>
                      <th>Current Stage</th>
                      <th>Days Waiting</th>
                      <th>Last Updated</th>
                    </tr>
                  </thead>
                  <tbody>
                    {dashboard.active_candidate_pendencies.map((c) => (
                      <tr key={c.candidate_id}>
                        <td>
                          <Link
                            to={`/modules/sama-veda/phd/candidates/${c.candidate_id}`}
                            style={{ fontWeight: 600 }}
                          >
                            {c.candidate_name}
                          </Link>
                          <div style={{ fontSize: '0.78rem', color: '#64748b' }}>
                            {c.case_code} • {c.subject_name}
                          </div>
                        </td>
                        <td>
                          <PhdStageBadge stage={c.workflow_stage} />
                          <div style={{ fontSize: '0.75rem', color: '#64748b', marginTop: '0.2rem' }}>
                            Reports: {c.reports_received_count} received, {c.reports_pending_count} awaited
                          </div>
                        </td>
                        <td style={{ fontWeight: 600 }}>{c.days_since_last_update} days</td>
                        <td style={{ fontSize: '0.8rem', color: '#475569' }}>
                          {formatDateIST(c.updated_at)}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </TableCard>
            </div>

            {/* Stage Breakdown & Recently Updated Candidates */}
            <div className="phd-split-grid">
              <Card title="Candidates by Stage" subtitle="Counts across active and completed stages">
                {stageEntries.length === 0 ? (
                  <EmptyState
                    title="No stage data yet"
                    description="Register candidate records to track stage counts."
                  />
                ) : (
                  <div className="phd-table-scroll">
                    <table className="phd-table">
                      <thead>
                        <tr>
                          <th>Stage</th>
                          <th style={{ textAlign: 'right' }}>Candidates</th>
                        </tr>
                      </thead>
                      <tbody>
                        {stageEntries.map(([stage, count]) => (
                          <tr key={stage}>
                            <td>
                              <PhdStageBadge stage={stage} />
                            </td>
                            <td style={{ textAlign: 'right', fontWeight: 700 }}>{count}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
              </Card>

              <Card
                title="Recently Updated Candidates"
                subtitle="Latest candidate records updated by university officials"
              >
                {dashboard.recently_updated.length === 0 ? (
                  <EmptyState
                    title="No recent updates"
                    description="Recent changes to candidate records will appear here."
                  />
                ) : (
                  <div className="phd-table-scroll">
                    <table className="phd-table">
                      <thead>
                        <tr>
                          <th>Candidate & Reference</th>
                          <th>Current Stage</th>
                          <th>Last Updated</th>
                        </tr>
                      </thead>
                      <tbody>
                        {dashboard.recently_updated.map((item) => (
                          <tr key={item.candidate_id}>
                            <td>
                              <Link
                                to={`/modules/sama-veda/phd/candidates/${item.candidate_id}`}
                                style={{ fontWeight: 600 }}
                              >
                                {item.candidate_name}
                              </Link>
                              <div style={{ fontSize: '0.78rem', color: '#64748b' }}>
                                {item.case_code} • {item.registration_number}
                              </div>
                            </td>
                            <td>
                              <PhdStageBadge stage={item.workflow_stage} />
                            </td>
                            <td style={{ fontSize: '0.8rem', color: '#475569' }}>
                              {formatDateIST(item.updated_at)}
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
              </Card>
            </div>
          </>
        ) : null}
      </div>
    </PageContainer>
  );
};
