import React, { useMemo } from 'react';
import { Badge, EmptyState, LoadingState } from '@vyasa/ui';
import type {
  PublicAssociatedPublication,
  PublicScopusMetricSnapshot,
  PublicYearlyCitationTrend,
} from '../types/publicRepository';
import type { ScopusPublicationItem } from '../types/scopus';

type ScopusPublicationLike = PublicAssociatedPublication | ScopusPublicationItem;

function formatSyncDate(iso?: string | null): string {
  if (!iso) return '—';
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  return d.toLocaleDateString();
}

function isScopusPublication(pub: ScopusPublicationLike): boolean {
  if ('source' in pub) {
    return pub.source === 'SCOPUS';
  }
  if ('data_source' in pub) {
    return (pub.data_source || 'SCOPUS') === 'SCOPUS';
  }
  return false;
}

function getPubYear(pub: ScopusPublicationLike): number | null | undefined {
  return 'publication_year' in pub ? pub.publication_year : pub.year;
}

function getPubUrl(pub: ScopusPublicationLike): string | null | undefined {
  return 'scopus_link_url' in pub ? pub.scopus_link_url : pub.external_url;
}

export interface AnveshanScopusCitationAnalyticsProps {
  scopusVerified: boolean;
  verifiedScopusId?: string | null;
  scopusProfileUrl?: string | null;
  totalPublications?: number | null;
  totalCitations?: number | null;
  hIndex?: number | null;
  trends?: PublicYearlyCitationTrend[] | null;
  annualCitationsAvailable?: boolean;
  citationsEntitlementStatus?: string | null;
  metricsEntitlementStatus?: string | null;
  metricSnapshots?: PublicScopusMetricSnapshot[] | null;
  publications?: ScopusPublicationLike[] | null;
  attribution?: string | null;
  lastSyncedAt?: string | null;
  loading?: boolean;
  errorMessage?: string | null;
  /** When true, hides the Impact Summary KPI strip (e.g. if rendered inline alongside it). */
  hideSummary?: boolean;
}

/**
 * Unified Scopus Citation Analytics component used across Supervisor,
 * Research Scholar, and Verified Scopus Researcher public portfolios.
 *
 * Strictly renders verified Scopus metrics and never fabricates annual
 * citations from cumulative totals or publication years, nor mixes external
 * providers (Google Scholar / OpenAlex / manual) into Scopus totals.
 */
export const AnveshanScopusCitationAnalytics: React.FC<
  AnveshanScopusCitationAnalyticsProps
> = ({
  scopusVerified,
  verifiedScopusId,
  scopusProfileUrl,
  totalPublications,
  totalCitations,
  hIndex,
  trends,
  annualCitationsAvailable,
  citationsEntitlementStatus,
  metricsEntitlementStatus,
  metricSnapshots,
  publications,
  attribution,
  lastSyncedAt,
  loading = false,
  errorMessage = null,
  hideSummary = false,
}) => {
  const chronologicalAllYears = useMemo(() => {
    const list = (trends || []).filter((t) => Number.isFinite(t.year));
    return [...list].sort((a, b) => a.year - b.year);
  }, [trends]);

  const chronologicalAnnual = useMemo(() => {
    return chronologicalAllYears.filter(
      (t) =>
        t.citations !== null &&
        t.citations !== undefined &&
        Number.isFinite(t.citations)
    );
  }, [chronologicalAllYears]);

  const hasValidAnnualData = Boolean(
    scopusVerified &&
      (annualCitationsAvailable ?? chronologicalAnnual.length > 0) &&
      chronologicalAnnual.length > 0
  );

  const chronologicalPubYears = useMemo(() => {
    return chronologicalAllYears.filter((t) => (t.publications || 0) > 0);
  }, [chronologicalAllYears]);

  const maxCitations = useMemo(() => {
    if (chronologicalAnnual.length === 0) return 0;
    return Math.max(...chronologicalAnnual.map((t) => Number(t.citations || 0)), 1);
  }, [chronologicalAnnual]);

  const maxPublications = useMemo(() => {
    if (chronologicalAllYears.length === 0) return 0;
    return Math.max(...chronologicalAllYears.map((t) => Number(t.publications || 0)), 1);
  }, [chronologicalAllYears]);

  const totalAnnualSum = useMemo(
    () => chronologicalAnnual.reduce((acc, t) => acc + Number(t.citations || 0), 0),
    [chronologicalAnnual]
  );

  const cumulativeAnnualSeries = useMemo(() => {
    if (!hasValidAnnualData || chronologicalAnnual.length < 2) return [];
    let running = 0;
    return chronologicalAnnual.map((pt) => {
      running += Number(pt.citations || 0);
      return { year: pt.year, annual: Number(pt.citations || 0), cumulative: running };
    });
  }, [hasValidAnnualData, chronologicalAnnual]);

  const validSnapshots = useMemo(() => {
    const list = (metricSnapshots || []).filter(
      (s) =>
        Boolean(s.snapshot_date) &&
        s.total_citations !== null &&
        s.total_citations !== undefined &&
        Number.isFinite(s.total_citations)
    );
    return [...list].sort((a, b) => a.snapshot_date.localeCompare(b.snapshot_date));
  }, [metricSnapshots]);

  const scopusPubs = useMemo(() => {
    return (publications || []).filter(isScopusPublication);
  }, [publications]);

  const pubCitationStats = useMemo(() => {
    if (scopusPubs.length === 0) {
      return {
        total: 0,
        cited: 0,
        uncited: 0,
        citedPct: 0,
        maxCited: null as number | null,
        topCited: [] as ScopusPublicationLike[],
      };
    }
    const withCounts = scopusPubs.filter(
      (p) => p.cited_by_count !== null && p.cited_by_count !== undefined && Number.isFinite(p.cited_by_count)
    );
    const cited = withCounts.filter((p) => Number(p.cited_by_count) > 0).length;
    const uncited = withCounts.filter((p) => Number(p.cited_by_count) === 0).length;
    const citedPct = withCounts.length > 0 ? Math.round((cited / withCounts.length) * 100) : 0;
    const maxCited =
      withCounts.length > 0 ? Math.max(...withCounts.map((p) => Number(p.cited_by_count || 0))) : null;
    const topCited = [...withCounts]
      .filter((p) => Number(p.cited_by_count) > 0)
      .sort((a, b) => Number(b.cited_by_count || 0) - Number(a.cited_by_count || 0))
      .slice(0, 5);
    return { total: scopusPubs.length, cited, uncited, citedPct, maxCited, topCited };
  }, [scopusPubs]);

  if (loading) {
    return <LoadingState message="Loading Scopus citation analytics..." />;
  }

  if (errorMessage) {
    return (
      <div className="phd-banner-error" role="alert">
        {errorMessage}
      </div>
    );
  }

  if (!scopusVerified) {
    return (
      <EmptyState
        title="Yearly citation trends unavailable"
        description="Scopus citation analytics become available once a Scopus Author ID is verified and synchronized for this profile."
      />
    );
  }

  const effectivePubCount =
    totalPublications !== null && totalPublications !== undefined
      ? totalPublications
      : scopusPubs.length > 0
        ? scopusPubs.length
        : null;

  return (
    <div
      data-testid="scopus-citation-analytics"
      style={{ display: 'flex', flexDirection: 'column', gap: '1.25rem' }}
    >
      {/* A. Research Impact Summary */}
      {!hideSummary && (
        <div
          data-testid="scopus-impact-summary"
          style={{
            display: 'flex',
            flexDirection: 'column',
            gap: '0.85rem',
            padding: '1rem 1.1rem',
            borderRadius: '10px',
            background: '#f8fafc',
            border: '1px solid #e2e8f0',
          }}
        >
          <div
            style={{
              display: 'flex',
              flexWrap: 'wrap',
              justifyContent: 'space-between',
              alignItems: 'center',
              gap: '0.5rem',
            }}
          >
            <div style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: '0.5rem' }}>
              <strong style={{ fontSize: '0.96rem', color: '#0f2b48' }}>
                Research Impact Summary
              </strong>
              {verifiedScopusId && (
                <Badge variant="success" size="sm">
                  Scopus ID: {verifiedScopusId}
                </Badge>
              )}
            </div>
            <div style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: '0.75rem' }}>
              {lastSyncedAt && (
                <span style={{ fontSize: '0.75rem', color: '#64748b' }}>
                  Last Successful Sync: {formatSyncDate(lastSyncedAt)}
                </span>
              )}
              {scopusProfileUrl && (
                <a
                  href={scopusProfileUrl}
                  target="_blank"
                  rel="noreferrer"
                  style={{ fontSize: '0.8rem', fontWeight: 600, color: '#0f2b48' }}
                >
                  View on Scopus &rarr;
                </a>
              )}
            </div>
          </div>

          <div className="phd-kpi-grid phd-kpi-grid--4">
            <div className="phd-kpi-card phd-kpi-card--teal">
              <div className="phd-kpi-label">Total Scopus Citations</div>
              <div
                className="phd-kpi-value"
                data-testid="scopus-total-citations"
                style={
                  totalCitations === null || totalCitations === undefined
                    ? { fontSize: '0.95rem', fontWeight: 600, color: '#64748b' }
                    : undefined
                }
              >
                {totalCitations !== null && totalCitations !== undefined ? totalCitations : 'Unavailable'}
              </div>
              {totalCitations !== null &&
                totalCitations !== undefined &&
                effectivePubCount !== null &&
                effectivePubCount > 0 && (
                  <div style={{ fontSize: '0.72rem', color: '#475569', marginTop: '0.2rem' }}>
                    {(totalCitations / effectivePubCount).toFixed(1)} avg. per paper
                  </div>
                )}
            </div>
            <div className="phd-kpi-card">
              <div className="phd-kpi-label">Scopus Publications</div>
              <div
                className="phd-kpi-value"
                data-testid="scopus-total-publications"
                style={effectivePubCount === null ? { fontSize: '0.95rem', fontWeight: 600, color: '#64748b' } : undefined}
              >
                {effectivePubCount !== null ? effectivePubCount : 'Unavailable'}
              </div>
              {pubCitationStats.total > 0 && (
                <div style={{ fontSize: '0.72rem', color: '#475569', marginTop: '0.2rem' }}>
                  {pubCitationStats.cited} cited ({pubCitationStats.citedPct}%)
                </div>
              )}
            </div>
            <div className="phd-kpi-card phd-kpi-card--gold">
              <div className="phd-kpi-label">h-index</div>
              <div
                className="phd-kpi-value"
                data-testid="scopus-h-index"
                style={
                  hIndex === null || hIndex === undefined
                    ? { fontSize: '0.95rem', fontWeight: 600, color: '#64748b' }
                    : undefined
                }
              >
                {hIndex !== null && hIndex !== undefined ? hIndex : 'Unavailable'}
              </div>
              {hIndex === null && (
                <div style={{ fontSize: '0.7rem', color: '#64748b', marginTop: '0.2rem' }}>
                  {metricsEntitlementStatus === 'ENTITLEMENT_RESTRICTED'
                    ? 'Restricted by API tier'
                    : 'Not reported by Scopus'}
                </div>
              )}
            </div>
            <div className="phd-kpi-card phd-kpi-card--success">
              <div className="phd-kpi-label">
                {pubCitationStats.maxCited !== null ? 'Peak Paper Citations' : 'Last Synced'}
              </div>
              <div
                className="phd-kpi-value"
                style={pubCitationStats.maxCited === null ? { fontSize: '0.95rem' } : undefined}
              >
                {pubCitationStats.maxCited !== null ? pubCitationStats.maxCited : formatSyncDate(lastSyncedAt)}
              </div>
              {pubCitationStats.maxCited !== null && (
                <div style={{ fontSize: '0.72rem', color: '#475569', marginTop: '0.2rem' }}>
                  Highest-cited Scopus work
                </div>
              )}
            </div>
          </div>
        </div>
      )}

      {/* B. Year-wise Citation Trend */}
      {hasValidAnnualData ? (
        <div
          data-testid="citation-trend-chart"
          style={{ display: 'flex', flexDirection: 'column', gap: '0.85rem' }}
        >
          <div
            style={{
              display: 'flex',
              flexWrap: 'wrap',
              justifyContent: 'space-between',
              alignItems: 'center',
              gap: '0.5rem',
            }}
          >
            <div style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: '0.5rem' }}>
              <strong style={{ fontSize: '0.94rem', color: '#0f2b48' }}>
                Year-wise Citation Trend
              </strong>
              <Badge variant="success" size="sm">
                Annual Scopus Citations
              </Badge>
              <span style={{ fontSize: '0.78rem', color: '#475569' }}>
                {chronologicalAnnual[0].year}–{chronologicalAnnual[chronologicalAnnual.length - 1].year} ({totalAnnualSum} citations across {chronologicalAnnual.length}{' '}
                {chronologicalAnnual.length === 1 ? 'year' : 'years'})
              </span>
            </div>
          </div>

          <div
            role="img"
            aria-label={`Yearly citation trend chart from ${chronologicalAnnual[0].year} to ${chronologicalAnnual[chronologicalAnnual.length - 1].year}`}
            style={{
              padding: '1rem 1rem 0.75rem',
              borderRadius: '10px',
              background: '#f8fafc',
              border: '1px solid #e2e8f0',
            }}
          >
            <div
              style={{
                display: 'flex',
                alignItems: 'flex-end',
                gap: '0.5rem',
                height: '180px',
                borderBottom: '2px solid #cbd5e1',
                paddingBottom: '0.35rem',
                overflowX: 'auto',
              }}
            >
              {chronologicalAnnual.map((pt) => {
                const cites = Number(pt.citations || 0);
                const pct = maxCitations > 0 ? Math.max(4, Math.round((cites / maxCitations) * 100)) : 4;
                return (
                  <div
                    key={pt.year}
                    style={{
                      flex: '1 0 38px',
                      maxWidth: '64px',
                      height: '100%',
                      display: 'flex',
                      flexDirection: 'column',
                      justifyContent: 'flex-end',
                      alignItems: 'center',
                      gap: '0.25rem',
                    }}
                  >
                    <span style={{ fontSize: '0.72rem', fontWeight: 700, color: '#0f2b48' }}>
                      {cites}
                    </span>
                    <div
                      title={`${pt.year}: ${cites} annual citations`}
                      style={{
                        width: '70%',
                        minWidth: '18px',
                        height: `${pct}%`,
                        background: 'linear-gradient(180deg, #0f2b48 0%, #1e40af 100%)',
                        borderTop: '3px solid #d4af37',
                        borderRadius: '4px 4px 0 0',
                      }}
                    />
                  </div>
                );
              })}
            </div>
            <div
              style={{
                display: 'flex',
                gap: '0.5rem',
                paddingTop: '0.35rem',
                overflowX: 'auto',
              }}
            >
              {chronologicalAnnual.map((pt) => (
                <div
                  key={`lbl-${pt.year}`}
                  style={{
                    flex: '1 0 38px',
                    maxWidth: '64px',
                    textAlign: 'center',
                    fontSize: '0.73rem',
                    fontWeight: 600,
                    color: '#475569',
                  }}
                >
                  {pt.year}
                </div>
              ))}
            </div>
            <div style={{ marginTop: '0.45rem', fontSize: '0.72rem', color: '#64748b', textAlign: 'right' }}>
              Y-axis: Annual Citations • X-axis: Calendar Year
            </div>
          </div>

          {/* C. Publication vs Citation Analysis */}
          <div className="phd-table-scroll" data-testid="publication-vs-citation-chart">
            <table className="phd-table" aria-label="Publication vs Citation Analysis by Year">
              <thead>
                <tr>
                  <th>Year</th>
                  <th>Annual Citations</th>
                  <th>Scopus Publications</th>
                </tr>
              </thead>
              <tbody>
                {chronologicalAnnual.map((pt) => (
                  <tr key={`row-${pt.year}`}>
                    <td>{pt.year}</td>
                    <td>
                      <strong>{pt.citations}</strong>
                    </td>
                    <td>{pt.publications}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      ) : (
        <div
          data-testid="annual-citations-notice"
          style={{
            padding: '0.75rem 1rem',
            borderRadius: '8px',
            background: '#f8fafc',
            border: '1px solid #e2e8f0',
            borderLeft: '4px solid #d4af37',
            display: 'flex',
            flexWrap: 'wrap',
            alignItems: 'baseline',
            gap: '0.45rem',
          }}
        >
          <strong style={{ fontSize: '0.84rem', color: '#0f2b48' }}>
            Annual citation data unavailable
          </strong>
          <span style={{ fontSize: '0.81rem', color: '#475569', lineHeight: 1.45 }}>
            {citationsEntitlementStatus === 'ENTITLEMENT_RESTRICTED'
              ? 'Year-by-year Scopus Citation Overview is restricted under the current Elsevier API entitlement. Cumulative totals and publication-level metrics below remain live and verified.'
              : 'No year-by-year annual citation series has been synchronized from Scopus yet. Cumulative totals and publication-level metrics below remain live and verified.'}
          </span>
        </div>
      )}

      {/* C (Fallback when annual citations are unavailable, showing verified Publication Output by Publication Year) */}
      {!hasValidAnnualData && chronologicalPubYears.length > 0 && (
        <div
          data-testid="publication-year-chart"
          style={{ display: 'flex', flexDirection: 'column', gap: '0.75rem' }}
        >
          <div style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: '0.5rem' }}>
            <strong style={{ fontSize: '0.94rem', color: '#0f2b48' }}>
              Scopus Publications by Publication Year
            </strong>
            <Badge variant="info" size="sm">
              Publication Output
            </Badge>
          </div>
          <div
            role="img"
            aria-label={`Scopus publications by year from ${chronologicalPubYears[0].year} to ${chronologicalPubYears[chronologicalPubYears.length - 1].year}`}
            style={{
              padding: '1rem 1rem 0.75rem',
              borderRadius: '10px',
              background: '#f8fafc',
              border: '1px solid #e2e8f0',
            }}
          >
            <div
              style={{
                display: 'flex',
                alignItems: 'flex-end',
                gap: '0.5rem',
                height: '140px',
                borderBottom: '2px solid #cbd5e1',
                paddingBottom: '0.35rem',
                overflowX: 'auto',
              }}
            >
              {chronologicalPubYears.map((pt) => {
                const pubsCount = Number(pt.publications || 0);
                const pct = maxPublications > 0 ? Math.max(6, Math.round((pubsCount / maxPublications) * 100)) : 6;
                return (
                  <div
                    key={`pub-${pt.year}`}
                    style={{
                      flex: '1 0 38px',
                      maxWidth: '64px',
                      height: '100%',
                      display: 'flex',
                      flexDirection: 'column',
                      justifyContent: 'flex-end',
                      alignItems: 'center',
                      gap: '0.25rem',
                    }}
                  >
                    <span style={{ fontSize: '0.72rem', fontWeight: 700, color: '#0f2b48' }}>
                      {pubsCount}
                    </span>
                    <div
                      title={`${pt.year}: ${pubsCount} Scopus publications`}
                      style={{
                        width: '70%',
                        minWidth: '18px',
                        height: `${pct}%`,
                        background: 'linear-gradient(180deg, #0f2b48 0%, #1e40af 100%)',
                        borderTop: '3px solid #d4af37',
                        borderRadius: '4px 4px 0 0',
                      }}
                    />
                  </div>
                );
              })}
            </div>
            <div style={{ display: 'flex', gap: '0.5rem', paddingTop: '0.35rem', overflowX: 'auto' }}>
              {chronologicalPubYears.map((pt) => (
                <div
                  key={`pub-lbl-${pt.year}`}
                  style={{
                    flex: '1 0 38px',
                    maxWidth: '64px',
                    textAlign: 'center',
                    fontSize: '0.73rem',
                    fontWeight: 600,
                    color: '#475569',
                  }}
                >
                  {pt.year}
                </div>
              ))}
            </div>
            <div style={{ marginTop: '0.45rem', fontSize: '0.72rem', color: '#64748b', textAlign: 'right' }}>
              Y-axis: Scopus Publications • X-axis: Publication Year
            </div>
          </div>
        </div>
      )}

      {/* D. Citation Growth (Cumulative — strictly from verified snapshots or verified annual series) */}
      {validSnapshots.length >= 2 ? (
        <div
          data-testid="cumulative-citation-growth"
          style={{ display: 'flex', flexDirection: 'column', gap: '0.65rem' }}
        >
          <div style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: '0.5rem' }}>
            <strong style={{ fontSize: '0.94rem', color: '#0f2b48' }}>
              Cumulative Citation Growth
            </strong>
            <Badge variant="neutral" size="sm">
              Verified Sync Snapshots
            </Badge>
          </div>
          <div className="phd-table-scroll">
            <table className="phd-table" aria-label="Cumulative Citation Snapshots">
              <thead>
                <tr>
                  <th>Snapshot Date</th>
                  <th>Cumulative Citations</th>
                  <th>Scopus Publications</th>
                  <th>h-index</th>
                </tr>
              </thead>
              <tbody>
                {validSnapshots.map((snap) => (
                  <tr key={snap.snapshot_date}>
                    <td>{snap.snapshot_date}</td>
                    <td>
                      <strong>{snap.total_citations}</strong>
                    </td>
                    <td>{snap.total_publications ?? '—'}</td>
                    <td>{snap.h_index ?? 'Unavailable'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      ) : cumulativeAnnualSeries.length >= 2 ? (
        <div
          data-testid="cumulative-citation-growth"
          style={{ display: 'flex', flexDirection: 'column', gap: '0.65rem' }}
        >
          <div style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: '0.5rem' }}>
            <strong style={{ fontSize: '0.94rem', color: '#0f2b48' }}>
              Cumulative Citation Growth
            </strong>
            <Badge variant="neutral" size="sm">
              Cumulative Running Total (Annual Series)
            </Badge>
          </div>
          <div className="phd-table-scroll">
            <table className="phd-table" aria-label="Cumulative Citation Growth by Year">
              <thead>
                <tr>
                  <th>Year</th>
                  <th>Annual Citations</th>
                  <th>Cumulative Citations</th>
                </tr>
              </thead>
              <tbody>
                {cumulativeAnnualSeries.map((row) => (
                  <tr key={`cum-${row.year}`}>
                    <td>{row.year}</td>
                    <td>{row.annual}</td>
                    <td>
                      <strong>{row.cumulative}</strong>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      ) : null}

      {/* E. Publication-level Citation Analysis (Scopus-only publications) */}
      {pubCitationStats.total > 0 && (
        <div
          data-testid="publication-citation-analysis"
          style={{ display: 'flex', flexDirection: 'column', gap: '0.75rem' }}
        >
          <div
            style={{
              display: 'flex',
              flexWrap: 'wrap',
              justifyContent: 'space-between',
              alignItems: 'center',
              gap: '0.5rem',
            }}
          >
            <div style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: '0.5rem' }}>
              <strong style={{ fontSize: '0.94rem', color: '#0f2b48' }}>
                Publication-level Citation Analysis
              </strong>
              <Badge variant="info" size="sm">
                Lifetime Citations per Paper
              </Badge>
            </div>
            <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.5rem', fontSize: '0.78rem', color: '#475569' }}>
              <span>Cited: <strong>{pubCitationStats.cited}</strong></span>
              <span>• Uncited: <strong>{pubCitationStats.uncited}</strong></span>
              {pubCitationStats.maxCited !== null && (
                <span>• Peak Paper Citations: <strong>{pubCitationStats.maxCited}</strong></span>
              )}
            </div>
          </div>

          {pubCitationStats.cited + pubCitationStats.uncited > 0 && (
            <div style={{ display: 'flex', flexDirection: 'column', gap: '0.3rem' }}>
              <div
                style={{
                  height: '8px',
                  width: '100%',
                  borderRadius: '9999px',
                  background: '#e2e8f0',
                  overflow: 'hidden',
                  display: 'flex',
                }}
                aria-label={`Citation coverage: ${pubCitationStats.citedPct}% cited`}
              >
                <div
                  style={{
                    width: `${pubCitationStats.citedPct}%`,
                    background: 'linear-gradient(90deg, #0f2b48 0%, #d4af37 100%)',
                  }}
                />
              </div>
              <div style={{ fontSize: '0.74rem', color: '#64748b' }}>
                {pubCitationStats.citedPct}% of indexed Scopus publications have received at least 1 citation
              </div>
            </div>
          )}

          {pubCitationStats.topCited.length > 0 && (
            <div className="phd-table-scroll">
              <table className="phd-table" aria-label="Top Cited Scopus Publications">
                <thead>
                  <tr>
                    <th>Publication</th>
                    <th>Pub. Year</th>
                    <th>Lifetime Citations</th>
                  </tr>
                </thead>
                <tbody>
                  {pubCitationStats.topCited.map((pub) => {
                    const yr = getPubYear(pub);
                    const url = getPubUrl(pub);
                    const cites = Number(pub.cited_by_count || 0);
                    const barPct =
                      pubCitationStats.maxCited && pubCitationStats.maxCited > 0
                        ? Math.max(8, Math.round((cites / pubCitationStats.maxCited) * 100))
                        : 100;
                    return (
                      <tr key={pub.id}>
                        <td>
                          <div style={{ fontWeight: 600, color: '#0f2b48' }}>
                            {url ? (
                              <a href={url} target="_blank" rel="noreferrer" style={{ color: '#0f2b48' }}>
                                {pub.title}
                              </a>
                            ) : (
                              pub.title
                            )}
                          </div>
                          {pub.source_title && (
                            <div style={{ fontSize: '0.75rem', color: '#64748b' }}>
                              {pub.source_title}
                            </div>
                          )}
                        </td>
                        <td>{yr ?? '—'}</td>
                        <td>
                          <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', minWidth: '110px' }}>
                            <div
                              style={{
                                flex: 1,
                                height: '6px',
                                borderRadius: '9999px',
                                background: '#f1f5f9',
                                overflow: 'hidden',
                              }}
                            >
                              <div
                                style={{
                                  width: `${barPct}%`,
                                  height: '100%',
                                  background: 'linear-gradient(90deg, #0f2b48 0%, #d4af37 100%)',
                                }}
                              />
                            </div>
                            <Badge variant="gold" size="sm">
                              {cites}
                            </Badge>
                          </div>
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}

      {attribution && (
        <div style={{ fontSize: '0.75rem', color: '#64748b' }}>
          {attribution.toLowerCase().startsWith('source:') ? attribution : `Source: ${attribution}`}
        </div>
      )}
    </div>
  );
};
