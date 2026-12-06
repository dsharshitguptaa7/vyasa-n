import React, { useMemo } from 'react';
import { AppIcon, Badge, Button, Card, EmptyState, vyasaColors } from '@vyasa/ui';
import { PhdResearchCentre, PhdSupervisor } from '../types/anveshan';

interface Props {
  centres: PhdResearchCentre[];
  supervisors: PhdSupervisor[];
  activeChartCentreId?: string;
  onSelectCentreFromChart: (centre: PhdResearchCentre) => void;
  onFilterZeroSupervisorCentres: () => void;
}

export const AnveshanDirectoryAnalytics: React.FC<Props> = ({
  centres,
  supervisors,
  activeChartCentreId,
  onSelectCentreFromChart,
  onFilterZeroSupervisorCentres,
}) => {
  const analytics = useMemo(() => {
    const centreCountsMap = new Map<string, number>();
    let unassignedCount = 0;
    for (const sup of supervisors) {
      if (sup.research_centre_id) {
        centreCountsMap.set(
          sup.research_centre_id,
          (centreCountsMap.get(sup.research_centre_id) || 0) + 1
        );
      } else {
        unassignedCount += 1;
      }
    }

    const rows = centres
      .map((centre) => ({
        centre,
        count:
          centre.supervisor_count !== undefined
            ? centre.supervisor_count
            : centreCountsMap.get(centre.id) || 0,
      }))
      .sort((a, b) => b.count - a.count || a.centre.name.localeCompare(b.centre.name));

    const maxCount = rows.reduce((m, r) => Math.max(m, r.count), 0);
    const topCentres = maxCount > 0 ? rows.filter((r) => r.count === maxCount) : [];
    const zeroCentres = rows.filter((r) => r.count === 0);
    const activeCentresCount = centres.filter((c) => c.is_active).length;
    const activeSupervisorsCount = supervisors.filter((s) => s.is_active).length;

    return {
      rows,
      maxCount,
      topCentres,
      zeroCentres,
      activeCentresCount,
      activeSupervisorsCount,
      unassignedCount,
    };
  }, [centres, supervisors]);

  const topSummary =
    analytics.topCentres.length === 0
      ? 'No supervisors assigned'
      : analytics.topCentres.length === 1
      ? analytics.topCentres[0].centre.name
      : `${analytics.topCentres[0].centre.name} +${analytics.topCentres.length - 1} more`;

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '1.15rem' }}>
      <div className="phd-kpi-grid phd-kpi-grid--4">
        <div className="phd-kpi-card">
          <div className="phd-kpi-head">
            <span className="phd-kpi-label">Total Research Centres</span>
            <span className="phd-kpi-icon">
              <AppIcon name="book-open" size={18} color={vyasaColors.primary} />
            </span>
          </div>
          <div className="phd-kpi-value">{centres.length}</div>
          <div className="phd-kpi-sub">
            {analytics.activeCentresCount} active across departments &amp; colleges
          </div>
        </div>

        <div className="phd-kpi-card phd-kpi-card--gold">
          <div className="phd-kpi-head">
            <span className="phd-kpi-label">Total Supervisors</span>
            <span className="phd-kpi-icon phd-kpi-icon--gold">
              <AppIcon name="users" size={18} color={vyasaColors.gold} />
            </span>
          </div>
          <div className="phd-kpi-value">{supervisors.length}</div>
          <div className="phd-kpi-sub">
            {analytics.activeSupervisorsCount} active university &amp; college guides
          </div>
        </div>

        <button
          type="button"
          className={`phd-kpi-card phd-kpi-card--teal ${
            analytics.topCentres.length > 0 ? 'phd-kpi-card--clickable' : ''
          }`}
          style={{ textAlign: 'left', width: '100%', font: 'inherit' }}
          disabled={analytics.topCentres.length === 0}
          aria-label={`Filter by top research centre: ${topSummary}`}
          onClick={() => {
            if (analytics.topCentres.length > 0) {
              onSelectCentreFromChart(analytics.topCentres[0].centre);
            }
          }}
        >
          <div className="phd-kpi-head">
            <span className="phd-kpi-label">Top Centre Supervisor Count</span>
            <span className="phd-kpi-icon phd-kpi-icon--teal">
              <AppIcon name="bar-chart" size={18} color={vyasaColors.teal} />
            </span>
          </div>
          <div className="phd-kpi-value">{analytics.maxCount}</div>
          <div className="phd-kpi-sub" title={topSummary}>
            {topSummary}
          </div>
        </button>

        <button
          type="button"
          className={`phd-kpi-card ${
            analytics.zeroCentres.length > 0 ? 'phd-kpi-card--saffron' : 'phd-kpi-card--success'
          } phd-kpi-card--clickable`}
          style={{ textAlign: 'left', width: '100%', font: 'inherit' }}
          aria-label="Filter centres without supervisors"
          onClick={onFilterZeroSupervisorCentres}
        >
          <div className="phd-kpi-head">
            <span className="phd-kpi-label">Centres Without Supervisors</span>
            <span
              className={`phd-kpi-icon ${
                analytics.zeroCentres.length > 0 ? 'phd-kpi-icon--saffron' : 'phd-kpi-icon--success'
              }`}
            >
              <AppIcon
                name={analytics.zeroCentres.length > 0 ? 'alert-circle' : 'check-circle'}
                size={18}
                color={
                  analytics.zeroCentres.length > 0 ? vyasaColors.saffron : vyasaColors.success
                }
              />
            </span>
          </div>
          <div
            className="phd-kpi-value"
            style={{
              color: analytics.zeroCentres.length > 0 ? vyasaColors.saffron : vyasaColors.success,
            }}
          >
            {analytics.zeroCentres.length}
          </div>
          <div className="phd-kpi-sub">Click to view unassigned research centres</div>
        </button>
      </div>

      <div className="phd-charts-grid">
        <Card
          title="Supervisor Distribution by Research Centre"
          subtitle="Click a research centre bar to inspect or filter its linked records"
          headerAction={
            <span className="phd-card-icon-chip">
              <AppIcon name="bar-chart" size={16} color={vyasaColors.primary} />
            </span>
          }
        >
          {analytics.rows.length === 0 ? (
            <EmptyState
              title="No research centres registered"
              description="Add research centres and link supervisors to see centre-wise distribution."
            />
          ) : (
            <div
              className="phd-bar-list"
              role="region"
              aria-label="Supervisor distribution across research centres"
            >
              {analytics.rows.map(({ centre, count }, idx) => {
                const widthPct =
                  count > 0 && analytics.maxCount > 0
                    ? Math.max(8, Math.round((count / analytics.maxCount) * 100))
                    : 0;
                const sharePct =
                  supervisors.length > 0 ? Math.round((count / supervisors.length) * 100) : 0;
                const isSelected = activeChartCentreId === centre.id;
                const barColor =
                  count === 0
                    ? '#cbd5e1'
                    : idx === 0
                    ? vyasaColors.primary
                    : idx % 2 === 1
                    ? vyasaColors.gold
                    : vyasaColors.teal;

                return (
                  <button
                    key={centre.id}
                    type="button"
                    className={`phd-chart-bar-btn ${isSelected ? 'is-selected' : ''}`}
                    onClick={() => onSelectCentreFromChart(centre)}
                  >
                    <div className="phd-bar-meta">
                      <span className="phd-bar-label" style={{ textAlign: 'left' }}>
                        {centre.name}
                        {centre.city_or_campus ? (
                          <span style={{ color: '#64748b', fontWeight: 400 }}>
                            {' '}
                            • {centre.city_or_campus}
                          </span>
                        ) : null}
                      </span>
                      <span className="phd-bar-value">
                        <strong>{count}</strong>{' '}
                        <span className="phd-bar-pct">({sharePct}%)</span>
                      </span>
                    </div>
                    <div className="phd-bar-track">
                      <div
                        className="phd-bar-fill"
                        style={{
                          width: `${widthPct}%`,
                          backgroundColor: barColor,
                        }}
                      />
                    </div>
                  </button>
                );
              })}
            </div>
          )}
        </Card>

        <Card
          title="Centre Coverage & Assignment Highlights"
          subtitle="Highest supervisor concentration and centres needing assignments"
          headerAction={
            <span className="phd-card-icon-chip">
              <AppIcon name="graduation-cap" size={16} color={vyasaColors.gold} />
            </span>
          }
        >
          {centres.length === 0 && supervisors.length === 0 ? (
            <EmptyState
              title="No directory metrics yet"
              description="Metrics will populate automatically once centres and supervisors are added."
            />
          ) : (
            <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
              <div>
                <div className="phd-form-section__title" style={{ marginBottom: '0.45rem' }}>
                  Centres With Highest Supervisor Counts
                </div>
                {analytics.topCentres.length === 0 ? (
                  <div style={{ fontSize: '0.84rem', color: '#64748b' }}>
                    No supervisors are currently linked to a research centre.
                  </div>
                ) : (
                  <div style={{ display: 'flex', flexDirection: 'column', gap: '0.4rem' }}>
                    {analytics.topCentres.slice(0, 4).map(({ centre, count }) => (
                      <div key={centre.id} className="phd-highlight-row">
                        <div>
                          <button
                            type="button"
                            className="phd-link-btn"
                            onClick={() => onSelectCentreFromChart(centre)}
                          >
                            {centre.name}
                          </button>
                          <div style={{ fontSize: '0.78rem', color: '#64748b' }}>
                            {centre.city_or_campus || 'Campus / College not specified'}
                          </div>
                        </div>
                        <Badge variant="primary" size="sm">
                          {count} supervisor{count === 1 ? '' : 's'}
                        </Badge>
                      </div>
                    ))}
                  </div>
                )}
              </div>

              <div className="phd-expert-divider" />

              <div>
                <div
                  style={{
                    display: 'flex',
                    justifyContent: 'space-between',
                    alignItems: 'center',
                    marginBottom: '0.45rem',
                  }}
                >
                  <span className="phd-form-section__title">
                    Centres Without Supervisors ({analytics.zeroCentres.length})
                  </span>
                  {analytics.zeroCentres.length > 0 && (
                    <Button
                      size="sm"
                      variant="outline"
                      onClick={onFilterZeroSupervisorCentres}
                    >
                      Filter Directory
                    </Button>
                  )}
                </div>

                {analytics.zeroCentres.length === 0 ? (
                  <div style={{ fontSize: '0.84rem', color: vyasaColors.success, fontWeight: 500 }}>
                    All registered research centres have assigned supervisors.
                  </div>
                ) : (
                  <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.4rem' }}>
                    {analytics.zeroCentres.slice(0, 6).map(({ centre }) => (
                      <button
                        key={centre.id}
                        type="button"
                        className="phd-chip-btn"
                        onClick={() => onSelectCentreFromChart(centre)}
                      >
                        {centre.name}
                      </button>
                    ))}
                    {analytics.zeroCentres.length > 6 && (
                      <span style={{ fontSize: '0.78rem', color: '#64748b', alignSelf: 'center' }}>
                        +{analytics.zeroCentres.length - 6} more
                      </span>
                    )}
                  </div>
                )}

                {analytics.unassignedCount > 0 && (
                  <div style={{ fontSize: '0.8rem', color: '#64748b', marginTop: '0.6rem' }}>
                    {analytics.unassignedCount} supervisor(s) are not yet linked to a research centre.
                  </div>
                )}
              </div>
            </div>
          )}
        </Card>
      </div>
    </div>
  );
};
