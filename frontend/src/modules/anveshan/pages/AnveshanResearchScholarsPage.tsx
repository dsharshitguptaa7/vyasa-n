import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import {
  Badge,
  Button,
  Card,
  PageContainer,
  SectionHeading,
  TableCard,
} from '@vyasa/ui';
import { useAuth } from '../../../context/AuthContext';
import {
  AddScholarModal,
  AssignSupervisorModal,
  EditScholarModal,
} from '../components/AnveshanScholarModals';
import { anveshanService } from '../services/anveshanService';
import {
  PhdResearchCentre,
  PhdRoutingSubject,
  PhdSupervisor,
} from '../types/anveshan';
import {
  ResearchScholarDetail,
  ResearchScholarItem,
  ResearchScholarSummary,
  SCHOLAR_STATUS_LABELS,
} from '../types/scholars';
import '../../sama-veda/phd/components/phdTracking.css';

export function statusBadgeVariant(
  status: string
): 'info' | 'success' | 'warning' | 'neutral' {
  switch ((status || '').toUpperCase()) {
    case 'AWARDED':
    case 'COMPLETED':
      return 'success';
    case 'THESIS_SUBMITTED':
      return 'warning';
    case 'DISCONTINUED':
      return 'neutral';
    default:
      return 'info';
  }
}

export function formatScholarDate(value?: string | null): string {
  if (!value) return '—';
  const parsed = new Date(value.includes('T') ? value : `${value}T00:00:00`);
  if (Number.isNaN(parsed.getTime())) return value;
  return parsed.toLocaleDateString('en-IN', {
    day: '2-digit',
    month: 'short',
    year: 'numeric',
  });
}

export const AnveshanResearchScholarsPage: React.FC = () => {
  const { isManager, isSuperAdmin } = useAuth();
  const canManage = Boolean(isManager && !isSuperAdmin);
  const [searchParams, setSearchParams] = useSearchParams();

  const [scholars, setScholars] = useState<ResearchScholarItem[]>([]);
  const [summary, setSummary] = useState<ResearchScholarSummary>({
    total_scholars: 0,
    currently_registered: 0,
    completed_awarded: 0,
    with_supervisor: 0,
    without_supervisor: 0,
    discontinued: 0,
  });
  const [availableYears, setAvailableYears] = useState<number[]>([]);
  const [availableCampuses, setAvailableCampuses] = useState<string[]>([]);
  const [subjects, setSubjects] = useState<PhdRoutingSubject[]>([]);
  const [centres, setCentres] = useState<PhdResearchCentre[]>([]);
  const [supervisors, setSupervisors] = useState<PhdSupervisor[]>([]);

  const [searchInput, setSearchInput] = useState(searchParams.get('search') || '');
  const [debouncedSearch, setDebouncedSearch] = useState(searchParams.get('search') || '');
  const [subjectFilter, setSubjectFilter] = useState(searchParams.get('subject_id') || '');
  const [centreFilter, setCentreFilter] = useState(searchParams.get('research_centre_id') || '');
  const [campusFilter, setCampusFilter] = useState(searchParams.get('campus') || '');
  const [supervisorFilter, setSupervisorFilter] = useState(searchParams.get('supervisor_id') || '');
  const [statusFilter, setStatusFilter] = useState(searchParams.get('research_status') || 'ALL');
  const [yearFilter, setYearFilter] = useState(searchParams.get('registration_year') || '');

  const [page, setPage] = useState(1);
  const pageSize = 15;
  const [total, setTotal] = useState(0);
  const [totalPages, setTotalPages] = useState(0);
  const [loading, setLoading] = useState(true);
  const [errMsg, setErrMsg] = useState<string | null>(null);
  const [okMsg, setOkMsg] = useState<string | null>(null);

  const [assigningScholar, setAssigningScholar] = useState<ResearchScholarItem | null>(null);
  const [editingScholar, setEditingScholar] = useState<ResearchScholarItem | null>(null);
  const [addingScholar, setAddingScholar] = useState(false);

  useEffect(() => {
    const t = setTimeout(() => {
      setDebouncedSearch(searchInput.trim());
      setPage(1);
    }, 250);
    return () => clearTimeout(t);
  }, [searchInput]);

  useEffect(() => {
    let cancelled = false;
    Promise.all([
      anveshanService.listRoutingSubjects(false),
      anveshanService.listResearchCentres({ active_only: false, page_size: 500 }),
      anveshanService.listSupervisors({
        active_only: false,
        include_faculty_researchers: true,
        page_size: 500,
      }),
    ])
      .then(([subRes, rcRes, supRes]) => {
        if (cancelled) return;
        setSubjects(subRes || []);
        setCentres(rcRes.items || []);
        setSupervisors(supRes.items || []);
      })
      .catch(() => {
        // Non-blocking filter metadata load
      });
    return () => {
      cancelled = true;
    };
  }, []);

  const loadScholars = useCallback(async () => {
    setLoading(true);
    setErrMsg(null);
    try {
      const res = await anveshanService.listScholars({
        search: debouncedSearch || undefined,
        subject_id: subjectFilter || undefined,
        research_centre_id: centreFilter || undefined,
        campus: campusFilter || undefined,
        supervisor_id: supervisorFilter || undefined,
        research_status: statusFilter !== 'ALL' ? statusFilter : undefined,
        registration_year: yearFilter ? Number(yearFilter) : undefined,
        page,
        page_size: pageSize,
      });
      setScholars(res.items || []);
      setTotal(res.total || 0);
      setTotalPages(res.total_pages || 0);
      setSummary(
        res.summary || {
          total_scholars: 0,
          currently_registered: 0,
          completed_awarded: 0,
          with_supervisor: 0,
          without_supervisor: 0,
          discontinued: 0,
        }
      );
      setAvailableYears(res.available_years || []);
      setAvailableCampuses(res.available_campuses || []);
    } catch (err: any) {
      setErrMsg(err?.response?.data?.message || err?.message || 'Unable to load Research Scholars.');
    } finally {
      setLoading(false);
    }
  }, [
    debouncedSearch,
    subjectFilter,
    centreFilter,
    campusFilter,
    supervisorFilter,
    statusFilter,
    yearFilter,
    page,
  ]);

  useEffect(() => {
    void loadScholars();
  }, [loadScholars]);

  const campusOptions = useMemo(() => {
    const merged = new Set<string>(availableCampuses);
    centres.forEach((c) => {
      if (c.city_or_campus?.trim()) merged.add(c.city_or_campus.trim());
    });
    return Array.from(merged).sort((a, b) => a.localeCompare(b));
  }, [availableCampuses, centres]);

  const clearAllFilters = () => {
    setSearchInput('');
    setDebouncedSearch('');
    setSubjectFilter('');
    setCentreFilter('');
    setCampusFilter('');
    setSupervisorFilter('');
    setStatusFilter('ALL');
    setYearFilter('');
    setPage(1);
    setSearchParams({});
  };

  const hasActiveFilters = Boolean(
    debouncedSearch ||
      subjectFilter ||
      centreFilter ||
      campusFilter ||
      supervisorFilter ||
      (statusFilter && statusFilter !== 'ALL') ||
      yearFilter
  );

  const handleMutationComplete = async (_updated: ResearchScholarDetail, msg: string) => {
    setOkMsg(msg);
    await loadScholars();
  };

  return (
    <PageContainer fluid>
      <div className="phd-module-wrap">
        <div className="phd-hero-row">
          <SectionHeading
            eyebrow="SHODHSETU | RESEARCH & KNOWLEDGE CREATION"
            title="Research Scholars Directory"
            description="Centralized university directory of research scholars, subjects, research centres, assigned supervisors, and academic status."
          />
          <div className="phd-hero-actions">
            {canManage && (
              <Button variant="primary" size="sm" onClick={() => setAddingScholar(true)}>
                + Add Research Scholar
              </Button>
            )}
            <Link to="/modules/anveshan/researchers">
              <Button variant="outline" size="sm">
                Researcher Repository
              </Button>
            </Link>
            <Link to="/anveshan">
              <Button variant="outline" size="sm">
                Public SHODHSETU Repository
              </Button>
            </Link>
            <Link to="/modules/anveshan/supervisors">
              <Button variant="outline" size="sm">
                Supervisor Directory
              </Button>
            </Link>
            <Link to="/modules/anveshan/research-centres">
              <Button variant="outline" size="sm">
                Research Centre Directory
              </Button>
            </Link>
            <Link to="/modules/anveshan/analytics">
              <Button variant="outline" size="sm">
                Research Analytics
              </Button>
            </Link>
          </div>
        </div>

        {errMsg && <div className="phd-banner-error" role="alert">{errMsg}</div>}
        {okMsg && <div className="phd-banner-info">{okMsg}</div>}

        <div className="phd-kpi-grid phd-kpi-grid--4">
          <div className="phd-kpi-card">
            <div className="phd-kpi-label">Total Scholars</div>
            <div className="phd-kpi-value">{summary.total_scholars}</div>
          </div>
          <div className="phd-kpi-card phd-kpi-card--teal">
            <div className="phd-kpi-label">Currently Registered</div>
            <div className="phd-kpi-value">{summary.currently_registered}</div>
          </div>
          <div className="phd-kpi-card phd-kpi-card--gold">
            <div className="phd-kpi-label">Completed / Awarded</div>
            <div className="phd-kpi-value">{summary.completed_awarded}</div>
          </div>
          <div className="phd-kpi-card phd-kpi-card--success">
            <div className="phd-kpi-label">Supervisor Assigned</div>
            <div className="phd-kpi-value">{summary.with_supervisor}</div>
          </div>
        </div>

        <Card title="Search & Filter Research Scholars">
          <div className="phd-filter-bar">
            <div className="phd-field" style={{ flex: '1 1 240px' }}>
              <label htmlFor="scholars-search">Search Name, Reg. No., Roll No. or Topic</label>
              <input
                id="scholars-search"
                type="text"
                className="phd-input"
                aria-label="Search research scholars"
                placeholder="Search scholar name, reg. no., supervisor, topic..."
                value={searchInput}
                onChange={(e) => setSearchInput(e.target.value)}
              />
            </div>
            <div className="phd-field">
              <label htmlFor="scholars-subject">Subject</label>
              <select
                id="scholars-subject"
                aria-label="Filter by Subject"
                className="phd-select"
                value={subjectFilter}
                onChange={(e) => {
                  setSubjectFilter(e.target.value);
                  setPage(1);
                }}
              >
                <option value="">All Subjects</option>
                {subjects.map((sub) => (
                  <option key={sub.subject_id} value={sub.subject_id}>
                    {sub.subject_name}
                  </option>
                ))}
              </select>
            </div>
            <div className="phd-field">
              <label htmlFor="scholars-centre">Research Centre</label>
              <select
                id="scholars-centre"
                aria-label="Filter by Research Centre"
                className="phd-select"
                value={centreFilter}
                onChange={(e) => {
                  setCentreFilter(e.target.value);
                  setPage(1);
                }}
              >
                <option value="">All Research Centres</option>
                {centres.map((rc) => (
                  <option key={rc.id} value={rc.id}>
                    {rc.name}
                  </option>
                ))}
              </select>
            </div>
            <div className="phd-field">
              <label htmlFor="scholars-campus">Campus / College</label>
              <select
                id="scholars-campus"
                aria-label="Filter by Campus or College"
                className="phd-select"
                value={campusFilter}
                onChange={(e) => {
                  setCampusFilter(e.target.value);
                  setPage(1);
                }}
              >
                <option value="">All Campuses / Colleges</option>
                {campusOptions.map((c) => (
                  <option key={c} value={c}>
                    {c}
                  </option>
                ))}
              </select>
            </div>
            <div className="phd-field">
              <label htmlFor="scholars-supervisor">Supervisor</label>
              <select
                id="scholars-supervisor"
                aria-label="Filter by Supervisor"
                className="phd-select"
                value={supervisorFilter}
                onChange={(e) => {
                  setSupervisorFilter(e.target.value);
                  setPage(1);
                }}
              >
                <option value="">All Supervisors</option>
                {supervisors.map((sup) => (
                  <option key={sup.id} value={sup.id}>
                    {sup.full_name}
                  </option>
                ))}
              </select>
            </div>
            <div className="phd-field">
              <label htmlFor="scholars-status">Research Status</label>
              <select
                id="scholars-status"
                aria-label="Filter by Research Status"
                className="phd-select"
                value={statusFilter}
                onChange={(e) => {
                  setStatusFilter(e.target.value);
                  setPage(1);
                }}
              >
                <option value="ALL">All Research Statuses</option>
                <option value="ACTIVE">All Currently Registered</option>
                <option value="REGISTERED">Registered</option>
                <option value="COURSEWORK">Coursework</option>
                <option value="IN_PROGRESS">Research in Progress</option>
                <option value="THESIS_SUBMITTED">Thesis Submitted</option>
                <option value="COMPLETED_OR_AWARDED">Completed / Awarded</option>
                <option value="AWARDED">Awarded</option>
                <option value="COMPLETED">Completed</option>
                <option value="DISCONTINUED">Discontinued</option>
              </select>
            </div>
            <div className="phd-field">
              <label htmlFor="scholars-year">Registration Year</label>
              <select
                id="scholars-year"
                aria-label="Filter by Registration Year"
                className="phd-select"
                value={yearFilter}
                onChange={(e) => {
                  setYearFilter(e.target.value);
                  setPage(1);
                }}
              >
                <option value="">All Years</option>
                {availableYears.map((yr) => (
                  <option key={yr} value={String(yr)}>
                    {yr}
                  </option>
                ))}
              </select>
            </div>
            {hasActiveFilters && (
              <div>
                <Button variant="outline" size="sm" onClick={clearAllFilters}>
                  Clear Filters
                </Button>
              </div>
            )}
          </div>
        </Card>

        <TableCard
          title={`University Research Scholars (${total})`}
          subtitle={
            canManage
              ? 'Review scholar profiles, update academic details, and manage supervisor assignments'
              : 'Authorized directory view of registered research scholars and supervision records'
          }
          loading={loading}
          isEmpty={!loading && scholars.length === 0}
          emptyTitle="No research scholars found"
          emptyDescription={
            hasActiveFilters
              ? 'No research scholars matched your search or filter criteria.'
              : 'No research scholar records are currently registered in the directory.'
          }
          headerActions={
            hasActiveFilters ? (
              <Button variant="outline" size="sm" onClick={clearAllFilters}>
                Reset Filters
              </Button>
            ) : undefined
          }
        >
          <div className="phd-table-scroll">
            <table className="phd-table">
              <thead>
                <tr>
                  <th>Scholar &amp; Registration</th>
                  <th>Contact</th>
                  <th>Subject / Department</th>
                  <th>Research Centre &amp; Campus</th>
                  <th>Research Supervisor</th>
                  <th>Research Area &amp; Status</th>
                  <th>Year</th>
                  <th>Actions</th>
                </tr>
              </thead>
              <tbody>
                {scholars.map((sc) => (
                  <tr key={sc.scholar_id}>
                    <td>
                      <Link
                        to={`/modules/anveshan/scholars/${sc.scholar_id}`}
                        className="phd-link-btn"
                        style={{ fontWeight: 600, display: 'inline-block' }}
                      >
                        {sc.scholar_name}
                      </Link>
                      <div style={{ fontSize: '0.78rem', color: '#475569' }}>
                        {sc.registration_number ? `Reg: ${sc.registration_number}` : 'Reg. Pending'}
                        {sc.university_roll_number ? ` • Roll: ${sc.university_roll_number}` : ''}
                      </div>
                      {sc.verified_scopus_id ? (
                        <div style={{ marginTop: '0.25rem', display: 'flex', gap: '0.35rem', flexWrap: 'wrap' }}>
                          <Badge variant="success" size="sm">
                            Scopus: {sc.verified_scopus_id}
                          </Badge>
                          <Badge variant={sc.is_public_visible ? 'info' : 'neutral'} size="sm">
                            {sc.is_public_visible ? 'Public' : 'Private'}
                          </Badge>
                        </div>
                      ) : sc.pending_review_scopus_id ? (
                        <div style={{ marginTop: '0.25rem', display: 'flex', gap: '0.35rem', flexWrap: 'wrap' }}>
                          <Badge variant="warning" size="sm">
                            Scopus Pending: {sc.pending_review_scopus_id}
                          </Badge>
                          <Badge variant={sc.is_public_visible ? 'info' : 'neutral'} size="sm">
                            {sc.is_public_visible ? 'Public' : 'Private'}
                          </Badge>
                        </div>
                      ) : (
                        <div style={{ marginTop: '0.25rem' }}>
                          <Badge variant={sc.is_public_visible ? 'info' : 'neutral'} size="sm">
                            {sc.is_public_visible ? 'Public' : 'Private'}
                          </Badge>
                        </div>
                      )}
                    </td>
                    <td>
                      <div style={{ fontSize: '0.84rem' }}>{sc.email || '—'}</div>
                      <div style={{ fontSize: '0.78rem', color: '#64748b' }}>
                        {sc.contact_number || '—'}
                      </div>
                    </td>
                    <td>
                      <div>{sc.subject_name || '—'}</div>
                      {sc.department && sc.department !== sc.subject_name && (
                        <div style={{ fontSize: '0.76rem', color: '#64748b' }}>{sc.department}</div>
                      )}
                    </td>
                    <td>
                      <div>{sc.research_centre_name || 'Unassigned'}</div>
                      {sc.campus_or_college && (
                        <div style={{ fontSize: '0.76rem', color: '#64748b' }}>
                          {sc.campus_or_college}
                        </div>
                      )}
                    </td>
                    <td>
                      <div>{sc.supervisor_name || 'Unassigned'}</div>
                      {sc.co_supervisor_name && (
                        <div style={{ fontSize: '0.76rem', color: '#64748b' }}>
                          Co-Supervisor: {sc.co_supervisor_name}
                        </div>
                      )}
                    </td>
                    <td>
                      <Badge variant={statusBadgeVariant(sc.research_status)} size="sm">
                        {SCHOLAR_STATUS_LABELS[sc.research_status] || sc.research_status}
                      </Badge>
                      {sc.research_area && (
                        <div
                          style={{
                            fontSize: '0.78rem',
                            color: '#475569',
                            marginTop: '0.25rem',
                            maxWidth: '220px',
                            whiteSpace: 'nowrap',
                            overflow: 'hidden',
                            textOverflow: 'ellipsis',
                          }}
                          title={sc.research_area}
                        >
                          {sc.research_area}
                        </div>
                      )}
                    </td>
                    <td>
                      <div>{sc.registration_year ?? '—'}</div>
                      {sc.award_or_completion_date && (
                        <div style={{ fontSize: '0.75rem', color: '#15803d' }}>
                          Completed: {formatScholarDate(sc.award_or_completion_date)}
                        </div>
                      )}
                    </td>
                    <td>
                      <div style={{ display: 'flex', gap: '0.4rem', flexWrap: 'wrap' }}>
                        <Link to={`/modules/anveshan/scholars/${sc.scholar_id}`}>
                          <Button variant="outline" size="sm">
                            View Profile
                          </Button>
                        </Link>
                        {canManage && (
                          <>
                            <Button
                              type="button"
                              variant="outline"
                              size="sm"
                              onClick={() => setAssigningScholar(sc)}
                            >
                              {sc.supervisor_id ? 'Change Supervisor' : 'Assign Supervisor'}
                            </Button>
                            <Button
                              type="button"
                              variant="outline"
                              size="sm"
                              onClick={() => setEditingScholar(sc)}
                            >
                              Edit
                            </Button>
                          </>
                        )}
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <div
            style={{
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'space-between',
              marginTop: '1rem',
              flexWrap: 'wrap',
              gap: '0.75rem',
              fontSize: '0.86rem',
              color: '#475569',
            }}
          >
            <div>
              Showing {(page - 1) * pageSize + 1}–{Math.min(page * pageSize, total)} of {total}{' '}
              scholars
            </div>
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
              <Button
                type="button"
                variant="outline"
                size="sm"
                disabled={page <= 1}
                onClick={() => setPage((p) => Math.max(1, p - 1))}
              >
                Previous
              </Button>
              <span>
                Page {page} of {Math.max(1, totalPages)}
              </span>
              <Button
                type="button"
                variant="outline"
                size="sm"
                disabled={totalPages === 0 || page >= totalPages}
                onClick={() => setPage((p) => p + 1)}
              >
                Next
              </Button>
            </div>
          </div>
        </TableCard>
      </div>

      <AssignSupervisorModal
        isOpen={Boolean(assigningScholar)}
        scholar={assigningScholar}
        supervisors={supervisors}
        onClose={() => setAssigningScholar(null)}
        onAssigned={handleMutationComplete}
      />

      <EditScholarModal
        isOpen={Boolean(editingScholar)}
        scholar={editingScholar}
        centres={centres}
        subjects={subjects}
        onClose={() => setEditingScholar(null)}
        onSaved={handleMutationComplete}
      />

      <AddScholarModal
        isOpen={addingScholar}
        centres={centres}
        subjects={subjects}
        supervisors={supervisors}
        onClose={() => setAddingScholar(false)}
        onCreated={handleMutationComplete}
      />
    </PageContainer>
  );
};
