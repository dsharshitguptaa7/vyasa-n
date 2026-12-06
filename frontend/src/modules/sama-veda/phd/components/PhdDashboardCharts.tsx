import React from 'react';
import { AppIcon, Card, EmptyState, vyasaColors } from '@vyasa/ui';
import { PhdPendencyDashboard } from '../types/phdTracking';
import { PHD_STAGE_LABELS } from './PhdStageBadge';

interface ChartsProps {
  dashboard: PhdPendencyDashboard;
}

const STAGE_BAR_COLORS: Record<string, string> = {
  QC_DRAFT: '#64748b',
  SUBMITTED_TO_DEAN: vyasaColors.primaryLight,
  RETURNED_BY_DEAN: vyasaColors.warning,
  REJECTED_BY_DEAN: vyasaColors.danger,
  DEAN_APPROVED: vyasaColors.teal,
  VC_EOFFICE_PENDING: vyasaColors.gold,
  VC_RETURNED: vyasaColors.warning,
  VC_REJECTED: vyasaColors.danger,
  VC_APPROVED: vyasaColors.teal,
  REPORTS_PENDING: vyasaColors.saffron,
  READY_FOR_VIVA: vyasaColors.primary,
  CLOSED: vyasaColors.success,
  CANCELLED: '#991b1b',
};

export const PhdDashboardCharts: React.FC<ChartsProps> = ({ dashboard }) => {
  // 1. Candidate Progress Overview (stage counts > 0)
  const stageRows = Object.entries(dashboard.stage_counts || {})
    .filter(([, count]) => count > 0)
    .map(([stage, count]) => ({
      stage,
      label: PHD_STAGE_LABELS[stage as keyof typeof PHD_STAGE_LABELS] || stage,
      count,
      color: STAGE_BAR_COLORS[stage] || vyasaColors.primary,
    }));
  const maxStageCount = stageRows.reduce((m, r) => Math.max(m, r.count), 1);

  // 2. Candidate Status Distribution (Donut)
  const totalStatus =
    dashboard.in_progress_count + dashboard.closed_count + dashboard.cancelled_count;
  const statusSlices = [
    {
      key: 'ongoing',
      label: 'Ongoing',
      count: dashboard.in_progress_count,
      color: vyasaColors.primary,
    },
    {
      key: 'completed',
      label: 'Completed',
      count: dashboard.closed_count,
      color: vyasaColors.success,
    },
    {
      key: 'cancelled',
      label: 'Cancelled',
      count: dashboard.cancelled_count,
      color: vyasaColors.danger,
    },
  ];
  const radius = 50;
  const circumference = 2 * Math.PI * radius;
  let runningOffset = 0;

  // 3. Expert Report Overview (distinguish active vs replaced)
  const fallbackAwaited = dashboard.pending_expert_evaluations.length;
  const fallbackReceived = dashboard.active_candidate_pendencies.reduce(
    (sum, item) => sum + (item.reports_received_count || 0),
    0
  );
  const expertMetrics = dashboard.expert_reports_overview || {
    active_assigned_count: fallbackAwaited + fallbackReceived,
    active_reports_received_count: fallbackReceived,
    active_reports_awaited_count: fallbackAwaited,
    replaced_experts_count: 0,
  };
  const hasExpertData =
    expertMetrics.active_assigned_count > 0 || expertMetrics.replaced_experts_count > 0;
  const maxExpertBar = Math.max(
    expertMetrics.active_assigned_count,
    expertMetrics.active_reports_received_count,
    expertMetrics.active_reports_awaited_count,
    expertMetrics.replaced_experts_count,
    1
  );

  // 4. Monthly Activity (real dated DB entries only)
  const monthly = dashboard.monthly_activity || [];
  const maxMonthlyVal = monthly.reduce(
    (m, item) => Math.max(m, item.new_registrations, item.progress_updates),
    1
  );

  return (
    <div className="phd-charts-grid">
      {/* A. Candidate Progress Overview */}
      <Card
        title="Candidate Progress Overview"
        subtitle="Candidates grouped by their current stage"
        headerAction={
          <span className="phd-card-icon-chip">
            <AppIcon name="bar-chart" size={16} color={vyasaColors.primary} />
          </span>
        }
      >
        {stageRows.length === 0 ? (
          <EmptyState
            title="No candidate records yet"
            description="Stage distribution will appear here once candidates are registered."
          />
        ) : (
          <div className="phd-bar-list" role="img" aria-label="Candidate counts across stages">
            {stageRows.map((row) => {
              const widthPct = Math.max(6, Math.round((row.count / maxStageCount) * 100));
              const sharePct =
                dashboard.total_registered > 0
                  ? Math.round((row.count / dashboard.total_registered) * 100)
                  : 0;
              return (
                <div key={row.stage} className="phd-bar-row">
                  <div className="phd-bar-meta">
                    <span className="phd-bar-label">{row.label}</span>
                    <span className="phd-bar-value">
                      <strong>{row.count}</strong>{' '}
                      <span className="phd-bar-pct">({sharePct}%)</span>
                    </span>
                  </div>
                  <div className="phd-bar-track">
                    <div
                      className="phd-bar-fill"
                      style={{ width: `${widthPct}%`, backgroundColor: row.color }}
                    />
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </Card>

      {/* B. Candidate Status Distribution (Donut Chart) */}
      <Card
        title="Candidate Status Distribution"
        subtitle="Share of ongoing, completed, and cancelled records"
        headerAction={
          <span className="phd-card-icon-chip">
            <AppIcon name="graduation-cap" size={16} color={vyasaColors.gold} />
          </span>
        }
      >
        {totalStatus === 0 ? (
          <EmptyState
            title="No records to summarize"
            description="Add candidate records to view ongoing, completed, and cancelled totals."
          />
        ) : (
          <div className="phd-donut-wrap">
            <svg
              width="148"
              height="148"
              viewBox="0 0 140 140"
              role="img"
              aria-label="Candidate status distribution donut chart"
              className="phd-donut-svg"
            >
              <circle
                cx="70"
                cy="70"
                r={radius}
                fill="none"
                stroke="#ede7de"
                strokeWidth="18"
              />
              {statusSlices.map((slice) => {
                if (slice.count <= 0) return null;
                const arcLen = (slice.count / totalStatus) * circumference;
                const dashArray = `${arcLen} ${circumference - arcLen}`;
                const dashOffset = -runningOffset;
                runningOffset += arcLen;
                return (
                  <circle
                    key={slice.key}
                    cx="70"
                    cy="70"
                    r={radius}
                    fill="none"
                    stroke={slice.color}
                    strokeWidth="18"
                    strokeDasharray={dashArray}
                    strokeDashoffset={dashOffset}
                    transform="rotate(-90 70 70)"
                  />
                );
              })}
              <text x="70" y="66" textAnchor="middle" className="phd-donut-total">
                {totalStatus}
              </text>
              <text x="70" y="84" textAnchor="middle" className="phd-donut-sub">
                Candidates
              </text>
            </svg>

            <div className="phd-donut-legend">
              {statusSlices.map((slice) => {
                const pct = totalStatus > 0 ? Math.round((slice.count / totalStatus) * 100) : 0;
                return (
                  <div key={slice.key} className="phd-legend-row">
                    <span className="phd-legend-left">
                      <span
                        className="phd-legend-dot"
                        style={{ backgroundColor: slice.color }}
                      />
                      <span>{slice.label}</span>
                    </span>
                    <span className="phd-legend-val">
                      <strong>{slice.count}</strong> ({pct}%)
                    </span>
                  </div>
                );
              })}
            </div>
          </div>
        )}
      </Card>

      {/* C. Expert Report Overview */}
      <Card
        title="Expert Report Overview"
        subtitle="Reports received vs awaited across current and replaced experts"
        headerAction={
          <span className="phd-card-icon-chip">
            <AppIcon name="file-text" size={16} color={vyasaColors.teal} />
          </span>
        }
      >
        {!hasExpertData ? (
          <EmptyState
            title="No expert assignments yet"
            description="Assigned external experts and evaluation report counts will appear here."
          />
        ) : (
          <div className="phd-expert-chart">
            <div className="phd-expert-group">
              <div className="phd-expert-group__label">Current Assigned Experts</div>
              {[
                {
                  label: 'Reports Received',
                  count: expertMetrics.active_reports_received_count,
                  color: vyasaColors.success,
                },
                {
                  label: 'Reports Awaited',
                  count: expertMetrics.active_reports_awaited_count,
                  color: vyasaColors.saffron,
                },
              ].map((item) => (
                <div key={item.label} className="phd-bar-row">
                  <div className="phd-bar-meta">
                    <span className="phd-bar-label">{item.label}</span>
                    <span className="phd-bar-value">
                      <strong>{item.count}</strong> of {expertMetrics.active_assigned_count}
                    </span>
                  </div>
                  <div className="phd-bar-track">
                    <div
                      className="phd-bar-fill"
                      style={{
                        width: `${
                          item.count > 0
                            ? Math.max(8, Math.round((item.count / maxExpertBar) * 100))
                            : 0
                        }%`,
                        backgroundColor: item.color,
                      }}
                    />
                  </div>
                </div>
              ))}
            </div>

            <div className="phd-expert-divider" />

            <div className="phd-expert-group">
              <div className="phd-expert-group__label">Historical Replacements</div>
              <div className="phd-bar-row">
                <div className="phd-bar-meta">
                  <span className="phd-bar-label">Replaced Experts</span>
                  <span className="phd-bar-value">
                    <strong>{expertMetrics.replaced_experts_count}</strong>
                  </span>
                </div>
                <div className="phd-bar-track">
                  <div
                    className="phd-bar-fill"
                    style={{
                      width: `${
                        expertMetrics.replaced_experts_count > 0
                          ? Math.max(
                              8,
                              Math.round((expertMetrics.replaced_experts_count / maxExpertBar) * 100)
                            )
                          : 0
                      }%`,
                      backgroundColor: '#64748b',
                    }}
                  />
                </div>
              </div>
              {dashboard.overdue_expert_reports_count > 0 && (
                <div className="phd-expert-alert-note">
                  <AppIcon name="alert-circle" size={14} color={vyasaColors.danger} />
                  <span>
                    {dashboard.overdue_expert_reports_count} awaited report(s) exceed{' '}
                    {dashboard.overdue_threshold_days} days.
                  </span>
                </div>
              )}
            </div>
          </div>
        )}
      </Card>

      {/* D. Monthly Activity */}
      <Card
        title="Monthly Activity"
        subtitle="Recorded registrations and progress updates by month"
        headerAction={
          <span className="phd-card-icon-chip">
            <AppIcon name="clock" size={16} color={vyasaColors.primary} />
          </span>
        }
      >
        {monthly.length === 0 ? (
          <EmptyState
            title="No dated activity recorded"
            description="Monthly trends will display automatically as records and stage updates are logged."
          />
        ) : (
          <div className="phd-monthly-wrap">
            <div className="phd-monthly-legend">
              <span className="phd-legend-left">
                <span
                  className="phd-legend-dot"
                  style={{ backgroundColor: vyasaColors.primary }}
                />
                New Registrations
              </span>
              <span className="phd-legend-left">
                <span
                  className="phd-legend-dot"
                  style={{ backgroundColor: vyasaColors.gold }}
                />
                Progress Updates
              </span>
            </div>

            <div className="phd-monthly-cols" role="img" aria-label="Monthly activity bar chart">
              {monthly.map((m) => {
                const regH =
                  m.new_registrations > 0
                    ? Math.max(10, Math.round((m.new_registrations / maxMonthlyVal) * 100))
                    : 0;
                const updH =
                  m.progress_updates > 0
                    ? Math.max(10, Math.round((m.progress_updates / maxMonthlyVal) * 100))
                    : 0;
                return (
                  <div key={m.month} className="phd-monthly-col">
                    <div className="phd-monthly-bars">
                      <div className="phd-monthly-bar-slot">
                        <span className="phd-monthly-count">{m.new_registrations}</span>
                        <div
                          className="phd-monthly-bar"
                          style={{ height: `${regH}%`, backgroundColor: vyasaColors.primary }}
                          title={`${m.label}: ${m.new_registrations} new registration(s)`}
                        />
                      </div>
                      <div className="phd-monthly-bar-slot">
                        <span className="phd-monthly-count">{m.progress_updates}</span>
                        <div
                          className="phd-monthly-bar"
                          style={{ height: `${updH}%`, backgroundColor: vyasaColors.gold }}
                          title={`${m.label}: ${m.progress_updates} progress update(s)`}
                        />
                      </div>
                    </div>
                    <div className="phd-monthly-label">{m.label}</div>
                  </div>
                );
              })}
            </div>
          </div>
        )}
      </Card>
    </div>
  );
};
