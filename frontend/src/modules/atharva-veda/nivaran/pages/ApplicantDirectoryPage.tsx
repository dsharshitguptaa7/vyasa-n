import React, { useState, useEffect, useCallback } from 'react';
import { Badge, Button, LoadingState, EmptyState, AppIcon, Select } from '@vyasa/ui';
import { useNavigate } from 'react-router-dom';
import { useAuth } from '../../../../context/AuthContext';
import { applicantDirectoryService } from '../services/applicantDirectoryService';
import {
  ApplicantDirectoryItem,
  ApplicantStatusSummary,
} from '../types/applicantDirectory';
import { ApplicantDirectoryTable } from '../components/ApplicantDirectoryTable';
import './CaseReview.css';

export const ApplicantDirectoryPage: React.FC = () => {
  const navigate = useNavigate();
  const { user, displayName, authorityDesignation } = useAuth();

  const [searchInput, setSearchInput] = useState('');
  const [appliedSearch, setAppliedSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState<string>('ALL');
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(15);

  const [items, setItems] = useState<ApplicantDirectoryItem[]>([]);
  const [total, setTotal] = useState(0);
  const [totalPages, setTotalPages] = useState(1);
  const [summary, setSummary] = useState<ApplicantStatusSummary>({
    registered_applicants: 0,
    active_applicants: 0,
    suspended_applicants: 0,
    deleted_applicants: 0,
    total_applicants: 0,
  });

  const [loading, setLoading] = useState(true);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const authorityFullName =
    displayName ||
    (user?.first_name ? `${user.first_name} ${user.last_name || ''}`.trim() : 'Appointed Authority');

  const fetchApplicants = useCallback(async () => {
    try {
      setLoading(true);
      setErrorMsg(null);
      const data = await applicantDirectoryService.listApplicants({
        search: appliedSearch || undefined,
        status: statusFilter,
        page,
        pageSize,
      });
      setItems(data.items);
      setTotal(data.total);
      setTotalPages(Math.max(1, data.total_pages || 1));
      if (data.summary) {
        setSummary(data.summary);
      }
    } catch (err: unknown) {
      setErrorMsg(err instanceof Error ? err.message : 'Failed to load applicant directory.');
    } finally {
      setLoading(false);
    }
  }, [appliedSearch, statusFilter, page, pageSize]);

  useEffect(() => {
    fetchApplicants();
  }, [fetchApplicants]);

  const handleSearchSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    setPage(1);
    setAppliedSearch(searchInput.trim());
  };

  const handleClearSearch = () => {
    setSearchInput('');
    setAppliedSearch('');
    setStatusFilter('ALL');
    setPage(1);
  };

  return (
    <div style={{ maxWidth: '1240px', margin: '0 auto', padding: '24px 20px 48px', boxSizing: 'border-box' }}>
      {/* Breadcrumb */}
      <nav
        aria-label="Breadcrumb"
        style={{
          display: 'flex',
          alignItems: 'center',
          gap: '8px',
          fontSize: '13px',
          color: '#64748b',
          marginBottom: '16px',
        }}
      >
        <button
          type="button"
          onClick={() => navigate('/dashboard')}
          style={{
            background: 'none',
            border: 'none',
            padding: 0,
            color: 'var(--vyasa-navy, #0f2b48)',
            fontWeight: 600,
            cursor: 'pointer',
            display: 'inline-flex',
            alignItems: 'center',
            gap: '5px',
          }}
        >
          <AppIcon name="layout-dashboard" size={13} color="var(--vyasa-navy, #0f2b48)" />
          <span>VYASA Dashboard</span>
        </button>
        <span style={{ color: '#cbd5e1' }}>&rsaquo;</span>
        <span style={{ color: '#64748b', fontWeight: 500 }}>Applicant Directory</span>
      </nav>

      {/* Institutional Header */}
      <div className="nivaran-case-header">
        <div className="nivaran-case-header__top-bar">
          <div className="nivaran-case-header__title-row">
            <div className="nivaran-case-icon-chip" aria-hidden="true">
              <AppIcon name="users" size={20} color="var(--vyasa-navy, #1b2a4a)" />
            </div>
            <div>
              <div
                style={{
                  fontSize: '11px',
                  fontWeight: 700,
                  letterSpacing: '0.08em',
                  textTransform: 'uppercase',
                  color: 'var(--vyasa-gold, #b2811a)',
                  marginBottom: '2px',
                }}
              >
                Atharva Veda &bull; निवारण Grievance Management
              </div>
              <div style={{ display: 'flex', alignItems: 'center', gap: '10px', flexWrap: 'wrap' }}>
                <h1 className="nivaran-case-heading">Applicant Directory</h1>
                <Badge variant="teal">Authority Read-Only</Badge>
              </div>
              <p className="nivaran-case-meta">
                <span className="nivaran-case-meta__item">
                  Viewing as {authorityFullName}
                  {authorityDesignation ? ` (${authorityDesignation})` : ''}
                </span>
                <span className="nivaran-case-meta__separator">&bull;</span>
                <span className="nivaran-case-meta__item">
                  Search registered applicants by name, registration ID, email, or mobile number.
                </span>
              </p>
            </div>
          </div>
        </div>
      </div>

      {/* KPI Summary Cards */}
      <div className="nivaran-docket-kpi-grid" style={{ marginBottom: '20px' }}>
        <div className="nivaran-docket-kpi nivaran-docket-kpi--emerald">
          <div className="nivaran-docket-kpi__header">
            <span className="nivaran-docket-kpi__label">Active Registered Applicants</span>
            <div className="nivaran-docket-kpi__icon-bubble">
              <AppIcon name="check-circle" size={16} />
            </div>
          </div>
          <div className="nivaran-docket-kpi__value" style={{ color: '#047857' }}>
            {summary.registered_applicants}
          </div>
          <div className="nivaran-docket-kpi__subtext">Matches public transparency count</div>
        </div>

        <div className="nivaran-docket-kpi nivaran-docket-kpi--amber">
          <div className="nivaran-docket-kpi__header">
            <span className="nivaran-docket-kpi__label">Suspended Accounts</span>
            <div className="nivaran-docket-kpi__icon-bubble">
              <AppIcon name="alert-circle" size={16} />
            </div>
          </div>
          <div className="nivaran-docket-kpi__value" style={{ color: '#b45309' }}>
            {summary.suspended_applicants}
          </div>
          <div className="nivaran-docket-kpi__subtext">Temporarily restricted</div>
        </div>

        <div className="nivaran-docket-kpi nivaran-docket-kpi--navy">
          <div className="nivaran-docket-kpi__header">
            <span className="nivaran-docket-kpi__label">Directory Total</span>
            <div className="nivaran-docket-kpi__icon-bubble">
              <AppIcon name="users" size={16} />
            </div>
          </div>
          <div className="nivaran-docket-kpi__value">{summary.total_applicants}</div>
          <div className="nivaran-docket-kpi__subtext">Active &amp; suspended applicants</div>
        </div>

        <div className="nivaran-docket-kpi nivaran-docket-kpi--sky">
          <div className="nivaran-docket-kpi__header">
            <span className="nivaran-docket-kpi__label">Matching Results</span>
            <div className="nivaran-docket-kpi__icon-bubble">
              <AppIcon name="search" size={16} />
            </div>
          </div>
          <div className="nivaran-docket-kpi__value" style={{ color: '#0284c7' }}>
            {total}
          </div>
          <div className="nivaran-docket-kpi__subtext">Current filter scope</div>
        </div>
      </div>

      {/* Search & Status Filter Toolbar */}
      <div
        className="nivaran-docket-toolbar"
        style={{
          display: 'flex',
          gap: '12px',
          flexWrap: 'wrap',
          alignItems: 'center',
          justifyContent: 'space-between',
          marginBottom: '20px',
        }}
      >
        <form
          onSubmit={handleSearchSubmit}
          style={{ display: 'flex', gap: '8px', flex: '1 1 360px', flexWrap: 'wrap', alignItems: 'center' }}
        >
          <div style={{ position: 'relative', flex: '1 1 260px' }}>
            <input
              type="text"
              value={searchInput}
              onChange={(e) => setSearchInput(e.target.value)}
              placeholder="Search by applicant name, registration ID, email, or mobile..."
              aria-label="Search applicants"
              className="nivaran-docket-search-input"
              style={{ width: '100%', paddingLeft: '14px' }}
            />
          </div>
          <Button type="submit" variant="primary" size="sm" disabled={loading}>
            Search
          </Button>
          {(appliedSearch || statusFilter !== 'ALL') && (
            <Button type="button" variant="outline" size="sm" onClick={handleClearSearch}>
              Reset
            </Button>
          )}
        </form>

        <div style={{ display: 'flex', gap: '10px', alignItems: 'center', flexWrap: 'wrap' }}>
          <div style={{ minWidth: '170px' }}>
            <Select
              aria-label="Filter by account status"
              value={statusFilter}
              onChange={(e) => {
                setStatusFilter(e.target.value);
                setPage(1);
              }}
              options={[
                { value: 'ALL', label: 'All Statuses' },
                { value: 'ACTIVE', label: 'Active Only' },
                { value: 'SUSPENDED', label: 'Suspended Only' },
              ]}
            />
          </div>
          <div style={{ minWidth: '120px' }}>
            <Select
              aria-label="Rows per page"
              value={String(pageSize)}
              onChange={(e) => {
                setPageSize(Number(e.target.value));
                setPage(1);
              }}
              options={[
                { value: '10', label: '10 / page' },
                { value: '15', label: '15 / page' },
                { value: '25', label: '25 / page' },
                { value: '50', label: '50 / page' },
              ]}
            />
          </div>
        </div>
      </div>

      {/* Error Alert */}
      {errorMsg && (
        <div
          role="alert"
          style={{
            padding: '12px 16px',
            backgroundColor: '#fef2f2',
            border: '1px solid #fecaca',
            borderRadius: '6px',
            color: '#b91c1c',
            marginBottom: '16px',
            fontSize: '13px',
          }}
        >
          {errorMsg}
        </div>
      )}

      {/* Directory Table */}
      {loading ? (
        <LoadingState message="Loading registered applicants..." />
      ) : items.length === 0 ? (
        <EmptyState
          title="No Applicants Found"
          description="No applicant accounts matched your current search query or status filter."
        />
      ) : (
        <>
          <ApplicantDirectoryTable
            items={items}
            onSelectApplicant={(applicant) =>
              navigate(`/atharva-veda/applicants/${applicant.user_id}`)
            }
          />

          {/* Pagination */}
          <div
            style={{
              display: 'flex',
              justifyContent: 'space-between',
              alignItems: 'center',
              flexWrap: 'wrap',
              gap: '12px',
              marginTop: '16px',
              fontSize: '13px',
              color: '#475569',
            }}
          >
            <span>
              Showing page {page} of {totalPages} ({total} total matching applicants)
            </span>
            <div style={{ display: 'flex', gap: '8px' }}>
              <Button
                variant="outline"
                size="sm"
                disabled={page <= 1}
                onClick={() => setPage((p) => Math.max(1, p - 1))}
              >
                &larr; Previous
              </Button>
              <Button
                variant="outline"
                size="sm"
                disabled={page >= totalPages}
                onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
              >
                Next &rarr;
              </Button>
            </div>
          </div>
        </>
      )}
    </div>
  );
};
