import React, { useEffect, useMemo, useState } from 'react';
import { AppIcon, Badge, Button, Card, EmptyState, vyasaColors } from '@vyasa/ui';
import { PhdResearchCentre, PhdSupervisor } from '../types/anveshan';

type TopLimit = 5 | 10;
type DirectorySupervisorFilter = 'all' | 'with_supervisors' | 'without_supervisors';

const DIRECTORY_PAGE_SIZE = 10;

interface Props {
  centres: PhdResearchCentre[];
  supervisors: PhdSupervisor[];
  activeChartCentreId?: string;
  onSelectCentreFromChart: (centre: PhdResearchCentre) => void;
  onClearSelectedCentre?: () => void;
  onFilterZeroSupervisorCentres: () => void;
}

export const AnveshanDirectoryAnalytics: React.FC<Props> = ({
  centres,
  supervisors,
  activeChartCentreId,
  onSelectCentreFromChart,
  onClearSelectedCentre,
  onFilterZeroSupervisorCentres,
}) => {
  const [topLimit, setTopLimit] = useState<TopLimit>(5);
  const [isDirectoryOpen, setIsDirectoryOpen] = useState(false);
  const [directorySearch, setDirectorySearch] = useState('');
  const [directoryDistrict, setDirectoryDistrict] = useState('');
  const [directoryFilter, setDirectoryFilter] = useState<DirectorySupervisorFilter>('all');
  const [currentPage, setCurrentPage] = useState(1);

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

    const rowsWithSupervisors = rows.filter((r) => r.count > 0);
    const totalDistributedSupervisors = rows.reduce((sum, r) => sum + r.count, 0);
    const maxCount = rows.reduce((m, r) => Math.max(m, r.count), 0);
    const topCentres = maxCount > 0 ? rows.filter((r) => r.count === maxCount) : [];
    const zeroCentres = rows.filter((r) => r.count === 0);
    const activeCentresCount = centres.filter((c) => c.is_active).length;
    const activeSupervisorsCount = supervisors.filter((s) => s.is_active).length;

    const districtSet = new Set<string>();
    for (const c of centres) {
      const dist = c.city_or_campus?.trim();
      if (dist) districtSet.add(dist);
    }
    const districts = Array.from(districtSet).sort((a, b) => a.localeCompare(b));

    return {
      rows,
      rowsWithSupervisors,
      totalDistributedSupervisors,
      maxCount,
      topCentres,
      zeroCentres,
      activeCentresCount,
      activeSupervisorsCount,
      unassignedCount,
      districts,
    };
  }, [centres, supervisors]);

  const topRows = useMemo(
    () => analytics.rowsWithSupervisors.slice(0, topLimit),
    [analytics.rowsWithSupervisors, topLimit]
  );

  const filteredDirectoryRows = useMemo(() => {
    const q = directorySearch.trim().toLowerCase();
    return analytics.rows.filter(({ centre, count }) => {
      if (directoryFilter === 'with_supervisors' && count === 0) return false;
      if (directoryFilter === 'without_supervisors' && count > 0) return false;
      if (directoryDistrict) {
        if ((centre.city_or_campus || '').trim().toLowerCase() !== directoryDistrict.toLowerCase()) {
          return false;
        }
      }
      if (q) {
        const hay = [centre.name, centre.city_or_campus, centre.centre_code]
          .filter(Boolean)
          .join(' ')
          .toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });
  }, [analytics.rows, directorySearch, directoryDistrict, directoryFilter]);

  const totalPages = Math.max(1, Math.ceil(filteredDirectoryRows.length / DIRECTORY_PAGE_SIZE));

  useEffect(() => {
    setCurrentPage(1);
  }, [directorySearch, directoryDistrict, directoryFilter]);

  useEffect(() => {
    if (currentPage > totalPages) {
      setCurrentPage(totalPages);
    }
  }, [currentPage, totalPages]);

  const paginatedDirectoryRows = useMemo(() => {
    const start = (currentPage - 1) * DIRECTORY_PAGE_SIZE;
    return filteredDirectoryRows.slice(start, start + DIRECTORY_PAGE_SIZE);
  }, [filteredDirectoryRows, currentPage]);

  const selectedCentre = useMemo(
    () => (activeChartCentreId ? centres.find((c) => c.id === activeChartCentreId) ?? null : null),
    [activeChartCentreId, centres]
  );

  const shareDenominator =
    supervisors.length > 0 ? supervisors.length : analytics.totalDistributedSupervisors;

  const hasActiveDirectoryFilters =
    directorySearch.trim() !== '' || directoryDistrict !== '' || directoryFilter !== 'all';

  const resetDirectoryFilters = () => {
    setDirectorySearch('');
    setDirectoryDistrict('');
    setDirectoryFilter('all');
    setCurrentPage(1);
  };

  const topSummary =
    analytics.topCentres.length === 0
      ? 'No supervisors assigned'
      : analytics.topCentres.length === 1
      ? analytics.topCentres[0].centre.name
      : `${analytics.topCentres[0].centre.name} +${analytics.topCentres.length - 1} more`;

  const renderCentreBar = (centre: PhdResearchCentre, count: number, idx: number) => {
    const widthPct =
      count > 0 && analytics.maxCount > 0
        ? Math.max(8, Math.round((count / analytics.maxCount) * 100))
        : 0;
    const sharePct =
      shareDenominator > 0 ? Math.round((count / shareDenominator) * 100) : 0;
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
        aria-pressed={isSelected}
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
  };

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
            <div className="phd-dist-wrap">
              {/* 1. Summary section */}
              <div
                className="phd-dist-summary"
                role="region"
                aria-label="Supervisor distribution summary"
              >
                <div className="phd-dist-stat">
                  <span className="phd-dist-stat-label">Total Centres</span>
                  <strong className="phd-dist-stat-value">{analytics.rows.length}</strong>
                </div>
                <div className="phd-dist-stat">
                  <span className="phd-dist-stat-label">With Supervisors</span>
                  <strong className="phd-dist-stat-value">
                    {analytics.rowsWithSupervisors.length}
                  </strong>
                </div>
                <div className="phd-dist-stat">
                  <span className="phd-dist-stat-label">Supervisors Represented</span>
                  <strong className="phd-dist-stat-value">
                    {analytics.totalDistributedSupervisors}
                  </strong>
                </div>
              </div>

              {selectedCentre && (
                <div className="phd-dist-selected-bar" role="status">
                  <span>
                    Selected: <strong>{selectedCentre.name}</strong>
                  </span>
                  {onClearSelectedCentre && (
                    <Button
                      size="sm"
                      variant="outline"
                      onClick={onClearSelectedCentre}
                    >
                      Clear Selection
                    </Button>
                  )}
                </div>
              )}

              {/* 2. Top Research Centres */}
              <div className="phd-dist-section">
                <div className="phd-dist-section-head">
                  <span className="phd-form-section__title">
                    Top {topLimit} Research Centres
                  </span>
                  <div
                    className="phd-dist-segmented"
                    role="group"
                    aria-label="Top research centres limit"
                  >
                    <button
                      type="button"
                      className={`phd-dist-seg-btn ${topLimit === 5 ? 'is-active' : ''}`}
                      aria-pressed={topLimit === 5}
                      onClick={() => setTopLimit(5)}
                    >
                      Top 5
                    </button>
                    <button
                      type="button"
                      className={`phd-dist-seg-btn ${topLimit === 10 ? 'is-active' : ''}`}
                      aria-pressed={topLimit === 10}
                      onClick={() => setTopLimit(10)}
                    >
                      Top 10
                    </button>
                  </div>
                </div>

                {topRows.length === 0 ? (
                  <EmptyState
                    title="No centres with assigned supervisors"
                    description="Link supervisors to research centres to view top distribution."
                  />
                ) : (
                  <div
                    className="phd-bar-list"
                    role="region"
                    aria-label={`Top ${topLimit} research centres by supervisor count`}
                  >
                    {topRows.map(({ centre, count }, idx) =>
                      renderCentreBar(centre, count, idx)
                    )}
                  </div>
                )}
              </div>

              <div className="phd-expert-divider" />

              {/* 3. All Research Centres (Collapsible Directory) */}
              <div className="phd-dist-section">
                <button
                  type="button"
                  className="phd-dist-collapse-btn"
                  aria-expanded={isDirectoryOpen}
                  aria-controls="rc-distribution-directory"
                  onClick={() => setIsDirectoryOpen((prev) => !prev)}
                >
                  <span>
                    All Research Centres ({analytics.rows.length})
                  </span>
                  <span className="phd-dist-collapse-action">
                    {isDirectoryOpen ? 'Hide Directory' : 'Browse All'}
                    <AppIcon
                      name={isDirectoryOpen ? 'chevron-up' : 'chevron-down'}
                      size={15}
                    />
                  </span>
                </button>

                {isDirectoryOpen && (
                  <div id="rc-distribution-directory" className="phd-dist-directory">
                    <div className="phd-dist-controls">
                      <div className="phd-field">
                        <label htmlFor="rc-dist-search">Search Centre or District</label>
                        <input
                          id="rc-dist-search"
                          className="phd-input"
                          type="search"
                          placeholder="Search by centre name or district..."
                          value={directorySearch}
                          onChange={(e) => setDirectorySearch(e.target.value)}
                        />
                      </div>

                      <div className="phd-field">
                        <label htmlFor="rc-dist-district">District / Campus</label>
                        <select
                          id="rc-dist-district"
                          className="phd-select"
                          value={directoryDistrict}
                          onChange={(e) => setDirectoryDistrict(e.target.value)}
                        >
                          <option value="">All Districts / Campuses</option>
                          {analytics.districts.map((dist) => (
                            <option key={dist} value={dist}>
                              {dist}
                            </option>
                          ))}
                        </select>
                      </div>
                    </div>

                    <div
                      className="phd-dist-filter-pills"
                      role="group"
                      aria-label="Filter centres by supervisor assignment"
                    >
                      <button
                        type="button"
                        className={`phd-dist-seg-btn ${
                          directoryFilter === 'all' ? 'is-active' : ''
                        }`}
                        aria-pressed={directoryFilter === 'all'}
                        onClick={() => setDirectoryFilter('all')}
                      >
                        All Centres
                      </button>
                      <button
                        type="button"
                        className={`phd-dist-seg-btn ${
                          directoryFilter === 'with_supervisors' ? 'is-active' : ''
                        }`}
                        aria-pressed={directoryFilter === 'with_supervisors'}
                        onClick={() => setDirectoryFilter('with_supervisors')}
                      >
                        With Supervisors
                      </button>
                      <button
                        type="button"
                        className={`phd-dist-seg-btn ${
                          directoryFilter === 'without_supervisors' ? 'is-active' : ''
                        }`}
                        aria-pressed={directoryFilter === 'without_supervisors'}
                        onClick={() => setDirectoryFilter('without_supervisors')}
                      >
                        Without Supervisors
                      </button>
                    </div>

                    <div className="phd-dist-meta" aria-live="polite">
                      <span>
                        <strong>{filteredDirectoryRows.length}</strong> matching{' '}
                        {filteredDirectoryRows.length === 1 ? 'centre' : 'centres'}
                      </span>
                      <span>
                        Page <strong>{currentPage}</strong> of <strong>{totalPages}</strong>
                      </span>
                    </div>

                    {paginatedDirectoryRows.length === 0 ? (
                      <div className="phd-dist-empty">
                        <EmptyState
                          title="No matching research centres"
                          description="Adjust your search term, district, or assignment filter."
                        />
                        {hasActiveDirectoryFilters && (
                          <Button
                            size="sm"
                            variant="outline"
                            onClick={resetDirectoryFilters}
                          >
                            Reset Directory Filters
                          </Button>
                        )}
                      </div>
                    ) : (
                      <>
                        <div
                          className="phd-bar-list"
                          role="region"
                          aria-label="Filtered research centres directory"
                        >
                          {paginatedDirectoryRows.map(({ centre, count }, idx) =>
                            renderCentreBar(
                              centre,
                              count,
                              (currentPage - 1) * DIRECTORY_PAGE_SIZE + idx
                            )
                          )}
                        </div>

                        <div className="phd-dist-pagination">
                          <span className="phd-dist-page-range">
                            Showing {(currentPage - 1) * DIRECTORY_PAGE_SIZE + 1}–
                            {Math.min(
                              currentPage * DIRECTORY_PAGE_SIZE,
                              filteredDirectoryRows.length
                            )}{' '}
                            of {filteredDirectoryRows.length}
                          </span>
                          <div className="phd-dist-page-actions">
                            <Button
                              size="sm"
                              variant="outline"
                              disabled={currentPage <= 1}
                              aria-label="Previous page"
                              onClick={() => setCurrentPage((p) => Math.max(1, p - 1))}
                            >
                              Previous
                            </Button>
                            <Button
                              size="sm"
                              variant="outline"
                              disabled={currentPage >= totalPages}
                              aria-label="Next page"
                              onClick={() => setCurrentPage((p) => Math.min(totalPages, p + 1))}
                            >
                              Next
                            </Button>
                          </div>
                        </div>
                      </>
                    )}
                  </div>
                )}
              </div>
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
            <div className="phd-dist-wrap">
              {/* Coverage progress summary */}
              {analytics.rows.length > 0 && (
                <div className="phd-coverage-summary">
                  <div className="phd-bar-meta">
                    <span className="phd-bar-label">Centre Coverage</span>
                    <span className="phd-bar-value">
                      <strong>{analytics.rowsWithSupervisors.length}</strong> /{' '}
                      {analytics.rows.length}{' '}
                      <span className="phd-bar-pct">
                        ({Math.round((analytics.rowsWithSupervisors.length / analytics.rows.length) * 100)}
                        %)
                      </span>
                    </span>
                  </div>
                  <div className="phd-bar-track">
                    <div
                      className="phd-bar-fill"
                      style={{
                        width: `${Math.round(
                          (analytics.rowsWithSupervisors.length / analytics.rows.length) * 100
                        )}%`,
                        backgroundColor: vyasaColors.teal,
                      }}
                    />
                  </div>
                </div>
              )}

              <div className="phd-dist-section">
                <div className="phd-dist-section-head">
                  <span className="phd-form-section__title">
                    Centres With Highest Supervisor Counts
                  </span>
                  {analytics.topCentres.length > 3 && (
                    <span className="phd-bar-pct">
                      +{analytics.topCentres.length - 3} more tied
                    </span>
                  )}
                </div>
                {analytics.topCentres.length === 0 ? (
                  <div style={{ fontSize: '0.84rem', color: '#64748b' }}>
                    No supervisors are currently linked to a research centre.
                  </div>
                ) : (
                  <div style={{ display: 'flex', flexDirection: 'column', gap: '0.45rem' }}>
                    {analytics.topCentres.slice(0, 3).map(({ centre, count }) => (
                      <div key={centre.id} className="phd-highlight-row">
                        <div className="phd-highlight-info">
                          <button
                            type="button"
                            className="phd-link-btn phd-highlight-name"
                            title={centre.name}
                            onClick={() => onSelectCentreFromChart(centre)}
                          >
                            {centre.name}
                          </button>
                          <div className="phd-highlight-sub">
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

              <div className="phd-dist-section">
                <div className="phd-dist-section-head">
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
                  <div style={{ display: 'flex', flexDirection: 'column', gap: '0.4rem' }}>
                    {analytics.zeroCentres.slice(0, 3).map(({ centre }) => (
                      <div key={centre.id} className="phd-highlight-row phd-highlight-row--muted">
                        <div className="phd-highlight-info">
                          <button
                            type="button"
                            className="phd-link-btn phd-highlight-name"
                            title={centre.name}
                            onClick={() => onSelectCentreFromChart(centre)}
                          >
                            {centre.name}
                          </button>
                          <div className="phd-highlight-sub">
                            {centre.city_or_campus || 'Campus / College not specified'}
                          </div>
                        </div>
                        <Badge variant="warning" size="sm">
                          0 supervisors
                        </Badge>
                      </div>
                    ))}
                    {analytics.zeroCentres.length > 3 && (
                      <div className="phd-dist-page-range">
                        +{analytics.zeroCentres.length - 3} more centres awaiting supervisor assignment
                      </div>
                    )}
                  </div>
                )}

                {analytics.unassignedCount > 0 && (
                  <div style={{ fontSize: '0.8rem', color: '#64748b', marginTop: '0.25rem' }}>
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
