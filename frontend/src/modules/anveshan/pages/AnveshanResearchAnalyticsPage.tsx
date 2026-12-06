import React, { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Badge, Button, Card, PageContainer, SectionHeading, TableCard } from '@vyasa/ui';
import { useAuth } from '../../../context/AuthContext';
import { anveshanService } from '../services/anveshanService';
import { AnveshanScopusAnalytics, ScopusEntitlementStatusResponse } from '../types/scopus';
import { formatScholarDate } from './AnveshanResearchScholarsPage';
import '../../sama-veda/phd/components/phdTracking.css';

export const AnveshanResearchAnalyticsPage: React.FC = () => {
  const { isManager, isSuperAdmin } = useAuth();
  const canManage = Boolean(isManager && !isSuperAdmin);

  const [analytics, setAnalytics] = useState<AnveshanScopusAnalytics | null>(null);
  const [entitlements, setEntitlements] = useState<ScopusEntitlementStatusResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [busyAction, setBusyAction] = useState<string | null>(null);
  const [errMsg, setErrMsg] = useState<string | null>(null);
  const [okMsg, setOkMsg] = useState<string | null>(null);

  const loadAnalytics = useCallback(async () => {
    setLoading(true);
    setErrMsg(null);
    try {
      const res = await anveshanService.getScopusAnalytics();
      setAnalytics(res);
    } catch (err: any) {
      setErrMsg(err?.response?.data?.message || err?.message || 'Unable to load Scopus analytics.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadAnalytics();
  }, [loadAnalytics]);

  const handleCheckEntitlements = async () => {
    setBusyAction('entitlements');
    setErrMsg(null);
    try {
      const res = await anveshanService.checkScopusEntitlements();
      setEntitlements(res);
    } catch (err: any) {
      setErrMsg(err?.response?.data?.message || err?.message || 'Entitlement check failed.');
    } finally {
      setBusyAction(null);
    }
  };

  const handleRunWeeklySync = async () => {
    setBusyAction('sync-weekly');
    setErrMsg(null);
    setOkMsg(null);
    try {
      const res = await anveshanService.triggerWeeklyScopusSync();
      setOkMsg(
        `Weekly sync ${res.status}: processed ${res.processed} profile(s)` +
          (res.succeeded !== undefined ? ` (${res.succeeded} succeeded, ${res.failed || 0} failed)` : '') +
          '.'
      );
      await loadAnalytics();
    } catch (err: any) {
      setErrMsg(err?.response?.data?.message || err?.message || 'Unable to run weekly sync.');
    } finally {
      setBusyAction(null);
    }
  };

  return (
    <PageContainer fluid>
      <div className="phd-module-wrap">
        <div className="phd-hero-row">
          <SectionHeading
            eyebrow="SHODHSETU | SCOPUS RESEARCH ANALYTICS"
            title="University & Researcher Scopus Analytics"
            description="Deduplicated institutional research metrics sourced from verified Scopus profiles. Source: Scopus (Elsevier)."
          />
          <div className="phd-hero-actions">
            <Link to="/modules/anveshan/scholars">
              <Button variant="outline" size="sm">
                Research Scholars Directory
              </Button>
            </Link>
            <Link to="/anveshan/researchers">
              <Button variant="outline" size="sm">
                Public Researcher Directory
              </Button>
            </Link>
            {canManage && (
              <>
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  onClick={handleCheckEntitlements}
                  disabled={busyAction !== null}
                >
                  {busyAction === 'entitlements' ? 'Checking...' : 'Check API Entitlements'}
                </Button>
                <Button
                  type="button"
                  variant="primary"
                  size="sm"
                  onClick={handleRunWeeklySync}
                  disabled={busyAction !== null}
                >
                  {busyAction === 'sync-weekly' ? 'Running Sync...' : 'Run Due Weekly Sync'}
                </Button>
              </>
            )}
          </div>
        </div>

        {errMsg && <div className="phd-banner-error">{errMsg}</div>}
        {okMsg && <div className="phd-banner-info">{okMsg}</div>}

        {entitlements && (
          <Card
            title="Elsevier Scopus API Entitlement Check"
            subtitle={entitlements.configured ? 'Backend API key detected' : 'Backend API key not configured'}
            headerAction={
              <Badge variant={entitlements.configured ? 'teal' : 'gold'} size="sm">
                {entitlements.configured ? 'Configured' : 'Unconfigured'}
              </Badge>
            }
          >
            {entitlements.message && (
              <div style={{ fontSize: '0.88rem', color: '#475569', marginBottom: '0.75rem' }}>
                {entitlements.message}
              </div>
            )}
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))', gap: '0.6rem' }}>
              {Object.entries(entitlements.endpoints).map(([ep, st]) => {
                const det = entitlements.endpoint_details?.[ep];
                return (
                  <div
                    key={ep}
                    style={{
                      padding: '0.6rem 0.85rem',
                      borderRadius: '6px',
                      border: '1px solid #e2e8f0',
                      display: 'flex',
                      flexDirection: 'column',
                      gap: '0.25rem',
                    }}
                  >
                    <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: '0.5rem' }}>
                      <span style={{ fontSize: '0.82rem', fontWeight: 600 }}>{ep}</span>
                      <Badge variant={st === 'AVAILABLE' ? 'success' : 'neutral'} size="sm">
                        {st}
                      </Badge>
                    </div>
                    {det && det.status !== 'AVAILABLE' && det.detail && (
                      <div style={{ fontSize: '0.73rem', color: '#64748b' }}>
                        HTTP {det.http_status || '—'}: {det.detail}
                      </div>
                    )}
                  </div>
                );
              })}
            </div>
          </Card>
        )}

        {loading || !analytics ? (
          <Card>
            <div style={{ padding: '2rem', textAlign: 'center', color: '#64748b' }}>
              Loading Scopus research analytics...
            </div>
          </Card>
        ) : (
          <>
            <div className="phd-kpi-grid phd-kpi-grid--4">
              <div className="phd-kpi-card">
                <div className="phd-kpi-label">Verified Scopus Researchers</div>
                <div className="phd-kpi-value">{analytics.verified_researchers}</div>
                <div className="phd-kpi-sub">
                  {analytics.pending_verification_researchers} pending review
                </div>
              </div>
              <div className="phd-kpi-card phd-kpi-card--teal">
                <div className="phd-kpi-label">Unique Scopus Publications</div>
                <div className="phd-kpi-value">{analytics.unique_publications}</div>
                <div className="phd-kpi-sub">Deduplicated by EID &amp; DOI</div>
              </div>
              <div className="phd-kpi-card phd-kpi-card--gold">
                <div className="phd-kpi-label">Aggregate Scopus Citations</div>
                <div className="phd-kpi-value">{analytics.aggregate_citations}</div>
                <div className="phd-kpi-sub">{analytics.attribution}</div>
              </div>
              <div className="phd-kpi-card phd-kpi-card--success">
                <div className="phd-kpi-label">Last University Sync</div>
                <div className="phd-kpi-value" style={{ fontSize: '1.25rem' }}>
                  {formatScholarDate(analytics.last_university_sync_at)}
                </div>
                <div className="phd-kpi-sub">
                  {analytics.synced_researchers} synchronized profiles
                </div>
              </div>
            </div>

            <div
              role="note"
              style={{
                padding: '0.7rem 1rem',
                borderRadius: '8px',
                background: '#f8fafc',
                border: '1px solid #e2e8f0',
                fontSize: '0.84rem',
                color: '#334155',
              }}
            >
              <strong>Source Separation &amp; Methodology:</strong> {analytics.note}
              {analytics.shared_profiles_count ? (
                <span>
                  {' '}
                  ({analytics.shared_profiles_count} individual(s) are linked across both Research Scholars and Supervisor directories via one shared Scopus profile.)
                </span>
              ) : null}
            </div>

            {analytics.h_index_distribution && analytics.h_index_distribution.length > 0 && (
              <Card
                title="University-Wide H-Index Distribution"
                subtitle="Distribution across verified researchers (h-index is never summed; no synthetic institutional ranking is computed)"
              >
                <div
                  style={{
                    display: 'grid',
                    gridTemplateColumns: 'repeat(auto-fit, minmax(150px, 1fr))',
                    gap: '0.75rem',
                  }}
                >
                  {analytics.h_index_distribution.map((bkt) => (
                    <div
                      key={bkt.bucket}
                      style={{
                        padding: '0.75rem',
                        borderRadius: '8px',
                        background: '#f8fafc',
                        border: '1px solid #cbd5e1',
                      }}
                    >
                      <div style={{ fontSize: '0.78rem', color: '#475569', fontWeight: 600 }}>
                        h-index {bkt.bucket}
                      </div>
                      <div style={{ fontSize: '1.35rem', fontWeight: 700, color: '#0f2b48', marginTop: '0.15rem' }}>
                        {bkt.count}
                      </div>
                      <div style={{ fontSize: '0.72rem', color: '#64748b' }}>
                        verified profile{bkt.count === 1 ? '' : 's'}
                      </div>
                    </div>
                  ))}
                </div>
              </Card>
            )}

            <TableCard
              title="Year-wise University Publications & Citations"
              subtitle={`${analytics.attribution} — Unique publications and citation totals per publication year`}
              isEmpty={analytics.year_trends.length === 0}
              emptyTitle="No yearly Scopus data synchronized yet"
              emptyDescription="Verify researcher Scopus Author IDs and run synchronization to populate yearly trends."
            >
              <div className="phd-table-scroll">
                <table className="phd-table">
                  <thead>
                    <tr>
                      <th>Year</th>
                      <th>Unique Scopus Publications</th>
                      <th>Citations</th>
                    </tr>
                  </thead>
                  <tbody>
                    {analytics.year_trends.map((y) => (
                      <tr key={y.year}>
                        <td><strong>{y.year}</strong></td>
                        <td>{y.publications}</td>
                        <td>{y.citations ?? '—'}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </TableCard>

            <TableCard
              title="Researcher-wise Scopus Metrics"
              subtitle="Verified scholar output and bibliometric indicators (alphabetical, no ranking)"
              isEmpty={analytics.researcher_metrics.length === 0}
              emptyTitle="No verified Scopus researchers yet"
              emptyDescription="Approve Scopus Author IDs inside the Research Scholars Directory."
            >
              <div className="phd-table-scroll">
                <table className="phd-table">
                  <thead>
                    <tr>
                      <th>Research Scholar</th>
                      <th>Scopus Author ID</th>
                      <th>Subject &amp; Centre</th>
                      <th>Supervisor</th>
                      <th>Publications</th>
                      <th>Citations</th>
                      <th>H-Index</th>
                      <th>Last Sync</th>
                    </tr>
                  </thead>
                  <tbody>
                    {analytics.researcher_metrics.map((row) => (
                      <tr key={row.scholar_id}>
                        <td>
                          <Link
                            to={
                              row.directory_role === 'SUPERVISOR'
                                ? `/modules/anveshan/supervisors?search=${encodeURIComponent(row.scholar_name)}`
                                : `/modules/anveshan/scholars/${row.scholar_id}`
                            }
                            className="phd-link-btn"
                            style={{ fontWeight: 600 }}
                          >
                            {row.scholar_name}
                          </Link>
                          {row.directory_role && (
                            <div style={{ marginTop: '0.2rem' }}>
                              <Badge variant="neutral" size="sm">
                                {row.directory_role === 'SUPERVISOR_AND_RESEARCH_SCHOLAR'
                                  ? 'Supervisor & Scholar'
                                  : row.directory_role === 'SUPERVISOR'
                                  ? 'Supervisor'
                                  : 'Research Scholar'}
                              </Badge>
                            </div>
                          )}
                        </td>
                        <td style={{ fontFamily: 'monospace' }}>{row.scopus_author_id}</td>
                        <td>
                          <div>{row.subject_name || '—'}</div>
                          <div style={{ fontSize: '0.76rem', color: '#64748b' }}>
                            {row.research_centre_name || '—'}
                          </div>
                        </td>
                        <td>{row.supervisor_name || '—'}</td>
                        <td>{row.total_publications}</td>
                        <td>{row.total_citations}</td>
                        <td>{row.h_index ?? '—'}</td>
                        <td>{formatScholarDate(row.last_successful_sync_at)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </TableCard>

            <TableCard
              title="Supervisor-wise Research Output"
              subtitle="Deduplicated Scopus publications across verified scholars assigned to each supervisor"
              isEmpty={analytics.supervisor_outputs.length === 0}
              emptyTitle="No supervisor-linked Scopus output yet"
              emptyDescription="Link supervisors and verified Scopus scholars to view aggregated output."
            >
              <div className="phd-table-scroll">
                <table className="phd-table">
                  <thead>
                    <tr>
                      <th>Supervisor</th>
                      <th>Research Centre</th>
                      <th>Verified Scholars</th>
                      <th>Distinct Publications</th>
                      <th>Distinct Citations</th>
                    </tr>
                  </thead>
                  <tbody>
                    {analytics.supervisor_outputs.map((row) => (
                      <tr key={row.supervisor_id}>
                        <td>
                          <strong>{row.supervisor_name}</strong>
                          {row.designation && (
                            <div style={{ fontSize: '0.76rem', color: '#64748b' }}>
                              {row.designation}
                            </div>
                          )}
                        </td>
                        <td>{row.research_centre_name || '—'}</td>
                        <td>{row.verified_scholars_count}</td>
                        <td>{row.distinct_publications}</td>
                        <td>{row.distinct_citations}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </TableCard>

            <TableCard
              title="Research-Centre-wise Research Output"
              subtitle="Deduplicated Scopus output per university research centre"
              isEmpty={analytics.centre_outputs.length === 0}
              emptyTitle="No research-centre Scopus output yet"
              emptyDescription="Link research centres and verified Scopus scholars to view centre output."
            >
              <div className="phd-table-scroll">
                <table className="phd-table">
                  <thead>
                    <tr>
                      <th>Research Centre</th>
                      <th>Campus / College</th>
                      <th>Verified Scholars</th>
                      <th>Distinct Publications</th>
                      <th>Distinct Citations</th>
                    </tr>
                  </thead>
                  <tbody>
                    {analytics.centre_outputs.map((row) => (
                      <tr key={row.research_centre_id}>
                        <td>
                          <strong>{row.research_centre_name}</strong>
                          {row.centre_code && (
                            <div style={{ fontSize: '0.76rem', color: '#64748b' }}>
                              {row.centre_code}
                            </div>
                          )}
                        </td>
                        <td>{row.campus_or_college || '—'}</td>
                        <td>{row.verified_scholars_count}</td>
                        <td>{row.distinct_publications}</td>
                        <td>{row.distinct_citations}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </TableCard>
          </>
        )}
      </div>
    </PageContainer>
  );
};
