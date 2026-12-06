import React, { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  Badge,
  Button,
  Card,
  PageContainer,
  SectionHeading,
  TableCard,
} from '@vyasa/ui';
import { useAuth } from '../../../context/AuthContext';
import { SupervisorFormModal } from '../components/AnveshanDirectoryModals';
import { AddScholarModal, EditScholarModal } from '../components/AnveshanScholarModals';
import { SupervisorSecretKeyModal } from '../components/SupervisorProfileKeyPanel';
import { ConfirmDialog } from '../components/ConfirmDialog';
import { anveshanService } from '../services/anveshanService';
import {
  PhdResearchCentre,
  PhdRoutingSubject,
  PhdSupervisor,
  ResearcherCategory,
  RESEARCHER_CATEGORY_LABELS,
  ResearcherRepositoryAnalytics,
  ResearchScholarItem,
  UnifiedRepositoryCounts,
  UnifiedResearcherItem,
} from '../types/anveshan';
import '../../sama-veda/phd/components/phdTracking.css';

const MISSING_FIELD_LABELS: Record<string, string> = {
  academic_qualifications: 'Academic Qualifications',
  research_interests: 'Research Interests',
  public_profile: 'Public Profile Setup',
};

type CategoryTab = 'ALL' | ResearcherCategory;

export const AnveshanResearcherRepositoryPage: React.FC = () => {
  const { isManager, isSuperAdmin } = useAuth();
  const canManage = Boolean(isManager && !isSuperAdmin);

  const [categoryTab, setCategoryTab] = useState<CategoryTab>('ALL');
  const [searchInput, setSearchInput] = useState('');
  const [debouncedSearch, setDebouncedSearch] = useState('');
  const [departmentFilter, setDepartmentFilter] = useState('');
  const [designationFilter, setDesignationFilter] = useState('');
  const [centreFilter, setCentreFilter] = useState('');
  const [researchAreaFilter, setResearchAreaFilter] = useState('');
  const [scopusFilter, setScopusFilter] = useState('ALL');
  const [visibilityFilter, setVisibilityFilter] = useState<'ALL' | 'PUBLIC' | 'PRIVATE' | 'NOT_CONFIGURED'>('ALL');
  const [activeFilter, setActiveFilter] = useState<'ALL' | 'ACTIVE' | 'INACTIVE'>('ALL');
  const [confirmToggleRow, setConfirmToggleRow] = useState<UnifiedResearcherItem | null>(null);
  const [togglingActive, setTogglingActive] = useState(false);
  const [page, setPage] = useState(1);
  const pageSize = 20;

  const [items, setItems] = useState<UnifiedResearcherItem[]>([]);
  const [total, setTotal] = useState(0);
  const [totalPages, setTotalPages] = useState(0);
  const [summary, setSummary] = useState<UnifiedRepositoryCounts>({
    total_researchers: 0,
    total_research_scholars: 0,
    total_supervisors: 0,
    total_faculty_researchers: 0,
    active_researchers: 0,
    verified_scopus_profiles: 0,
  });
  const [analytics, setAnalytics] = useState<ResearcherRepositoryAnalytics | null>(null);
  const [availableDepts, setAvailableDepts] = useState<string[]>([]);
  const [availableDesignations, setAvailableDesignations] = useState<string[]>([]);

  const [subjects, setSubjects] = useState<PhdRoutingSubject[]>([]);
  const [centres, setCentres] = useState<PhdResearchCentre[]>([]);
  const [supervisors, setSupervisors] = useState<PhdSupervisor[]>([]);
  const [showDistribution, setShowDistribution] = useState(false);

  const [loading, setLoading] = useState(true);
  const [errMsg, setErrMsg] = useState<string | null>(null);
  const [okMsg, setOkMsg] = useState<string | null>(null);

  // Modals
  const [facultyModalOpen, setFacultyModalOpen] = useState(false);
  const [facultyDefaultCat, setFacultyDefaultCat] = useState<'SUPERVISOR' | 'FACULTY_RESEARCHER'>('SUPERVISOR');
  const [editingFaculty, setEditingFaculty] = useState<PhdSupervisor | null>(null);
  const [addScholarOpen, setAddScholarOpen] = useState(false);
  const [editingScholar, setEditingScholar] = useState<ResearchScholarItem | null>(null);
  const [secretKeyTarget, setSecretKeyTarget] = useState<UnifiedResearcherItem | null>(null);

  useEffect(() => {
    const t = setTimeout(() => {
      setDebouncedSearch(searchInput.trim());
      setPage(1);
    }, 250);
    return () => clearTimeout(t);
  }, [searchInput]);

  const loadMetadata = useCallback(async () => {
    try {
      const [subRes, rcRes, supRes, anaRes] = await Promise.all([
        anveshanService.listRoutingSubjects(false),
        anveshanService.listResearchCentres({ active_only: false, page_size: 500 }),
        anveshanService.listSupervisors({
          active_only: false,
          include_faculty_researchers: true,
          page_size: 500,
        }),
        anveshanService.getResearcherAnalytics(),
      ]);
      setSubjects(subRes || []);
      setCentres(rcRes.items || []);
      setSupervisors(supRes.items || []);
      setAnalytics(anaRes);
    } catch {
      // Metadata optional fallback
    }
  }, []);

  useEffect(() => {
    void loadMetadata();
  }, [loadMetadata]);

  const loadResearchers = useCallback(async () => {
    setLoading(true);
    setErrMsg(null);
    try {
      const res = await anveshanService.listResearchers({
        category: categoryTab,
        search: debouncedSearch || undefined,
        department: departmentFilter || undefined,
        designation: designationFilter || undefined,
        research_centre_id: centreFilter || undefined,
        research_area: researchAreaFilter || undefined,
        scopus_status: scopusFilter !== 'ALL' ? scopusFilter : undefined,
        visibility: canManage && visibilityFilter !== 'ALL' ? visibilityFilter : undefined,
        active_only:
          activeFilter === 'ACTIVE' ? true : activeFilter === 'INACTIVE' ? false : undefined,
        page,
        page_size: pageSize,
      });
      setItems(res.items || []);
      setTotal(res.total || 0);
      setTotalPages(res.total_pages || 0);
      if (res.summary) setSummary(res.summary);
      setAvailableDepts(res.available_departments || []);
      setAvailableDesignations(res.available_designations || []);
    } catch (err: any) {
      setErrMsg(err?.response?.data?.message || err?.message || 'Unable to load Researcher Repository.');
    } finally {
      setLoading(false);
    }
  }, [
    categoryTab,
    debouncedSearch,
    departmentFilter,
    designationFilter,
    centreFilter,
    researchAreaFilter,
    scopusFilter,
    visibilityFilter,
    canManage,
    activeFilter,
    page,
  ]);

  useEffect(() => {
    void loadResearchers();
  }, [loadResearchers]);

  const refreshAll = async (msg?: string) => {
    if (msg) setOkMsg(msg);
    await Promise.all([loadResearchers(), loadMetadata()]);
  };

  const handleOpenEdit = async (row: UnifiedResearcherItem) => {
    setErrMsg(null);
    try {
      if (row.category === 'SCHOLAR') {
        const detail = await anveshanService.getScholarDetail(row.entity_id);
        setEditingScholar(detail);
      } else {
        const detail = await anveshanService.getSupervisor(row.entity_id);
        setEditingFaculty(detail);
        setFacultyDefaultCat(
          row.category === 'FACULTY_RESEARCHER' ? 'FACULTY_RESEARCHER' : 'SUPERVISOR'
        );
        setFacultyModalOpen(true);
      }
    } catch (err: any) {
      setErrMsg(err?.response?.data?.message || err?.message || 'Unable to open edit form.');
    }
  };

  const executeToggleActive = async (row: UnifiedResearcherItem) => {
    if (!canManage) return;
    setErrMsg(null);
    setTogglingActive(true);
    const nextActive = !row.is_active;
    try {
      if (row.category === 'SCHOLAR') {
        await anveshanService.updateScholar(row.entity_id, {
          is_active: nextActive,
          edit_reason: nextActive ? 'Activated via Repository' : 'Deactivated via Repository',
        });
      } else {
        await anveshanService.updateSupervisor(row.entity_id, { is_active: nextActive });
      }
      setConfirmToggleRow(null);
      await refreshAll(`${row.full_name} marked ${nextActive ? 'active' : 'inactive'}.`);
    } catch (err: any) {
      setErrMsg(err?.response?.data?.message || err?.message || 'Unable to update researcher status.');
    } finally {
      setTogglingActive(false);
    }
  };

  const handleToggleActive = (row: UnifiedResearcherItem) => {
    if (!canManage) return;
    if (row.is_active) {
      setConfirmToggleRow(row);
      return;
    }
    void executeToggleActive(row);
  };

  const resetFilters = () => {
    setCategoryTab('ALL');
    setSearchInput('');
    setDebouncedSearch('');
    setDepartmentFilter('');
    setDesignationFilter('');
    setCentreFilter('');
    setResearchAreaFilter('');
    setScopusFilter('ALL');
    setVisibilityFilter('ALL');
    setActiveFilter('ALL');
    setPage(1);
  };

  return (
    <PageContainer fluid>
      <div className="phd-module-wrap">
        <div className="phd-hero-row">
          <SectionHeading
            eyebrow="1ST PILLAR • RIG VEDA • शोधसेतु (SHODHSETU)"
            title="Researcher Repository"
            description="Canonical institutional registry across Research Scholars, Supervisors, and Faculty Researchers with Scopus Author linking, superannuation tracking, and public visibility approvals."
          />
          <div className="phd-hero-actions" style={{ flexWrap: 'wrap' }}>
            {canManage && (
              <>
                <Button
                  variant="primary"
                  size="sm"
                  onClick={() => setAddScholarOpen(true)}
                >
                  + Add Research Scholar
                </Button>
                <Button
                  variant="outline"
                  size="sm"
                  onClick={() => {
                    setEditingFaculty(null);
                    setFacultyDefaultCat('SUPERVISOR');
                    setFacultyModalOpen(true);
                  }}
                >
                  + Add Supervisor
                </Button>
                <Button
                  variant="outline"
                  size="sm"
                  onClick={() => {
                    setEditingFaculty(null);
                    setFacultyDefaultCat('FACULTY_RESEARCHER');
                    setFacultyModalOpen(true);
                  }}
                >
                  + Add Faculty Researcher
                </Button>
              </>
            )}
            <Link to="/anveshan">
              <Button variant="outline" size="sm">
                Public Repository
              </Button>
            </Link>
          </div>
        </div>

        {errMsg && <div className="phd-banner-error" role="alert">{errMsg}</div>}
        {okMsg && <div className="phd-banner-info">{okMsg}</div>}

        <div className="phd-kpi-grid">
          <div className="phd-kpi-card">
            <div className="phd-kpi-label">Total Researchers</div>
            <div className="phd-kpi-value">{analytics?.total_researchers ?? summary.total_researchers}</div>
          </div>
          <div className="phd-kpi-card phd-kpi-card--teal">
            <div className="phd-kpi-label">Research Scholars</div>
            <div className="phd-kpi-value">
              {analytics?.total_research_scholars ?? summary.total_research_scholars}
            </div>
            <div style={{ fontSize: '0.72rem', color: '#475569', marginTop: '0.2rem' }}>
              Active: {analytics?.active_research_scholars ?? summary.active_research_scholars ?? 0} • Inactive:{' '}
              {analytics?.inactive_research_scholars ?? summary.inactive_research_scholars ?? 0}
            </div>
            {(analytics?.pending_incomplete_records ?? summary.pending_incomplete_records ?? 0) > 0 && (
              <div style={{ fontSize: '0.72rem', color: '#64748b', marginTop: '0.15rem' }}>
                Pending / Incomplete: {analytics?.pending_incomplete_records ?? summary.pending_incomplete_records}
              </div>
            )}
          </div>
          <div className="phd-kpi-card phd-kpi-card--gold">
            <div className="phd-kpi-label">Supervisors</div>
            <div className="phd-kpi-value">
              {analytics?.total_supervisors ?? summary.total_supervisors}
            </div>
          </div>
          <div className="phd-kpi-card">
            <div className="phd-kpi-label">Faculty Researchers</div>
            <div className="phd-kpi-value">
              {analytics?.total_faculty_researchers ?? summary.total_faculty_researchers}
            </div>
          </div>
          <div className="phd-kpi-card phd-kpi-card--success">
            <div className="phd-kpi-label">Verified Scopus / Dedup Pubs</div>
            <div className="phd-kpi-value" style={{ fontSize: '1.15rem' }}>
              {analytics?.verified_scopus_profiles ?? summary.verified_scopus_profiles} /{' '}
              {analytics?.deduplicated_publications_count ?? 0} pubs
            </div>
            {analytics && (
              <div style={{ fontSize: '0.72rem', color: '#475569', marginTop: '0.2rem' }}>
                {analytics.deduplicated_citations_count} deduplicated citations
              </div>
            )}
          </div>
        </div>

        {analytics && (
          <Card title="Department & Research Centre Distribution">
            <div style={{ display: 'flex', justifyContent: 'flex-end', marginBottom: '0.6rem' }}>
              <Button
                variant="outline"
                size="sm"
                onClick={() => setShowDistribution((prev) => !prev)}
              >
                {showDistribution ? 'Hide Breakdown' : 'Show Breakdown'}
              </Button>
            </div>
            {showDistribution ? (
              <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(280px, 1fr))', gap: '1rem' }}>
                <div>
                  <h4 style={{ margin: '0 0 0.5rem', fontSize: '0.88rem' }}>By Department / Subject</h4>
                  <div className="phd-table-scroll">
                    <table className="phd-table">
                    <thead>
                      <tr>
                        <th>Department</th>
                        <th>Scholars</th>
                        <th>Supervisors</th>
                        <th>Faculty</th>
                      </tr>
                    </thead>
                    <tbody>
                      {analytics.by_department.slice(0, 10).map((d) => (
                        <tr key={d.name}>
                          <td>{d.name}</td>
                          <td>{d.scholars}</td>
                          <td>{d.supervisors}</td>
                          <td>{d.faculty_researchers}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                  </div>
                </div>
                <div>
                  <h4 style={{ margin: '0 0 0.5rem', fontSize: '0.88rem' }}>By Research Centre</h4>
                  <div className="phd-table-scroll">
                    <table className="phd-table">
                    <thead>
                      <tr>
                        <th>Research Centre</th>
                        <th>Scholars</th>
                        <th>Supervisors</th>
                        <th>Faculty</th>
                      </tr>
                    </thead>
                    <tbody>
                      {analytics.by_research_centre.slice(0, 10).map((rc) => (
                        <tr key={rc.name}>
                          <td>{rc.name}</td>
                          <td>{rc.scholars}</td>
                          <td>{rc.supervisors}</td>
                          <td>{rc.faculty_researchers}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                  </div>
                </div>
              </div>
            ) : (
              <div style={{ fontSize: '0.84rem', color: '#475569' }}>
                Tracking {analytics.active_researchers} active researchers across{' '}
                {analytics.by_department.length} department(s) and{' '}
                {analytics.by_research_centre.length} research centre(s). Public profiles enabled:{' '}
                <strong>{analytics.public_profiles_enabled}</strong>.
              </div>
            )}
          </Card>
        )}

        <div className="phd-tabs-bar" role="tablist" aria-label="Researcher Categories">
          {(
            [
              { id: 'ALL', label: `All Researchers (${summary.total_researchers})` },
              { id: 'SCHOLAR', label: `Research Scholars (${summary.total_research_scholars})` },
              { id: 'SUPERVISOR', label: `Supervisors (${summary.total_supervisors})` },
              {
                id: 'FACULTY_RESEARCHER',
                label: `Faculty Researchers (${summary.total_faculty_researchers})`,
              },
            ] as Array<{ id: CategoryTab; label: string }>
          ).map((t) => (
            <button
              key={t.id}
              type="button"
              role="tab"
              aria-selected={categoryTab === t.id}
              className={`phd-tab-btn ${categoryTab === t.id ? 'is-active' : ''}`}
              onClick={() => {
                setCategoryTab(t.id);
                setPage(1);
              }}
            >
              {t.label}
            </button>
          ))}
        </div>

        <Card title="Search & Filter Repository">
          <div className="phd-filter-bar">
            <div className="phd-field" style={{ flex: '1 1 240px' }}>
              <label htmlFor="repo-search">Search Name, ID, Scopus ID or Topic</label>
              <input
                id="repo-search"
                type="text"
                className="phd-input"
                placeholder="Search by name, reg no., faculty code, Scopus ID..."
                value={searchInput}
                onChange={(e) => setSearchInput(e.target.value)}
              />
            </div>
            <div className="phd-field">
              <label htmlFor="repo-dept">Department / Subject</label>
              <select
                id="repo-dept"
                className="phd-select"
                value={departmentFilter}
                onChange={(e) => {
                  setDepartmentFilter(e.target.value);
                  setPage(1);
                }}
              >
                <option value="">All Departments</option>
                {availableDepts.map((d) => (
                  <option key={d} value={d}>
                    {d}
                  </option>
                ))}
              </select>
            </div>
            <div className="phd-field">
              <label htmlFor="repo-desig">Designation</label>
              <select
                id="repo-desig"
                className="phd-select"
                value={designationFilter}
                onChange={(e) => {
                  setDesignationFilter(e.target.value);
                  setPage(1);
                }}
              >
                <option value="">All Designations</option>
                {availableDesignations.map((d) => (
                  <option key={d} value={d}>
                    {d}
                  </option>
                ))}
              </select>
            </div>
            <div className="phd-field">
              <label htmlFor="repo-centre">Research Centre</label>
              <select
                id="repo-centre"
                className="phd-select"
                value={centreFilter}
                onChange={(e) => {
                  setCentreFilter(e.target.value);
                  setPage(1);
                }}
              >
                <option value="">All Centres</option>
                {centres.map((rc) => (
                  <option key={rc.id} value={rc.id}>
                    {rc.name}
                  </option>
                ))}
              </select>
            </div>
            <div className="phd-field">
              <label htmlFor="repo-area">Research Area</label>
              <input
                id="repo-area"
                type="text"
                className="phd-input"
                placeholder="Filter area/keyword"
                value={researchAreaFilter}
                onChange={(e) => {
                  setResearchAreaFilter(e.target.value);
                  setPage(1);
                }}
              />
            </div>
            <div className="phd-field">
              <label htmlFor="repo-scopus">Scopus Status</label>
              <select
                id="repo-scopus"
                className="phd-select"
                value={scopusFilter}
                onChange={(e) => {
                  setScopusFilter(e.target.value);
                  setPage(1);
                }}
              >
                <option value="ALL">All Scopus Statuses</option>
                <option value="VERIFIED">Verified</option>
                <option value="PENDING_VERIFICATION">Pending Verification</option>
                <option value="UNLINKED">Unlinked</option>
              </select>
            </div>
            {canManage && (
              <div className="phd-field">
                <label htmlFor="repo-visibility">Public Visibility</label>
                <select
                  id="repo-visibility"
                  className="phd-select"
                  value={visibilityFilter}
                  onChange={(e) => {
                    setVisibilityFilter(
                      e.target.value as 'ALL' | 'PUBLIC' | 'PRIVATE' | 'NOT_CONFIGURED'
                    );
                    setPage(1);
                  }}
                >
                  <option value="ALL">All Visibility States</option>
                  <option value="PUBLIC">Public</option>
                  <option value="PRIVATE">Private</option>
                  <option value="NOT_CONFIGURED">Profile Not Created</option>
                </select>
              </div>
            )}
            <div className="phd-field">
              <label htmlFor="repo-active">Status</label>
              <select
                id="repo-active"
                className="phd-select"
                value={activeFilter}
                onChange={(e) => {
                  setActiveFilter(e.target.value as 'ALL' | 'ACTIVE' | 'INACTIVE');
                  setPage(1);
                }}
              >
                <option value="ALL">All</option>
                <option value="ACTIVE">Active Only</option>
                <option value="INACTIVE">Inactive Only</option>
              </select>
            </div>
            <div style={{ display: 'flex', alignItems: 'flex-end' }}>
              <Button variant="outline" size="sm" onClick={resetFilters}>
                Reset Filters
              </Button>
            </div>
          </div>
        </Card>

        <TableCard
          title="Unified Researcher Directory"
          subtitle={`Showing ${items.length} of ${total} researcher record(s)`}
          loading={loading}
          isEmpty={!loading && items.length === 0}
          emptyTitle="No researcher records matched"
          emptyDescription="Try clearing or adjusting your search query or filters."
        >
            <div className="phd-table-scroll">
              <table className="phd-table">
                <thead>
                  <tr>
                    <th>Researcher</th>
                    <th>Category</th>
                    <th>Dept / Centre</th>
                    <th>Designation / Status</th>
                    <th>Scopus Profile</th>
                    <th>Status</th>
                    <th>Actions</th>
                  </tr>
                </thead>
                <tbody>
                  {items.map((row) => (
                    <tr key={`${row.category}-${row.entity_id}`}>
                      <td>
                        <div style={{ fontWeight: 600 }}>
                          <Link
                            to={`/modules/anveshan/researchers/${row.category}/${row.entity_id}`}
                          >
                            {row.full_name}
                          </Link>
                        </div>
                        <div style={{ fontSize: '0.75rem', color: '#64748b' }}>
                          {row.institutional_id || 'No Institutional ID'}
                          {row.research_area_or_topic
                            ? ` • ${row.research_area_or_topic.slice(0, 60)}`
                            : ''}
                        </div>
                      </td>
                      <td>
                        <Badge
                          variant={
                            row.category === 'SUPERVISOR'
                              ? 'success'
                              : row.category === 'FACULTY_RESEARCHER'
                              ? 'warning'
                              : 'info'
                          }
                          size="sm"
                        >
                          {RESEARCHER_CATEGORY_LABELS[row.category]}
                        </Badge>
                        {row.category === 'SCHOLAR' && row.record_source && (
                          <div style={{ marginTop: '0.25rem' }}>
                            <Badge variant="neutral" size="sm">
                              {row.record_source}
                            </Badge>
                          </div>
                        )}
                        {row.category !== 'SCHOLAR' && (
                          <div style={{ fontSize: '0.72rem', color: '#475569', marginTop: '0.2rem' }}>
                            Active scholars: {row.active_scholars_count}
                          </div>
                        )}
                      </td>
                      <td>
                        <div>{row.department_or_subject || '—'}</div>
                        <div style={{ fontSize: '0.75rem', color: '#64748b' }}>
                          {row.research_centre_name || row.campus_or_college || 'Unassigned / Pending Centre'}
                        </div>
                      </td>
                      <td>
                        <div>{row.designation_or_status || '—'}</div>
                        {row.supervisor_name && (
                          <div style={{ fontSize: '0.74rem', color: '#475569' }}>
                            Supervisor: {row.supervisor_name}
                          </div>
                        )}
                        {row.superannuation_review_required && (
                          <Badge variant="warning" size="sm">
                            DOB Review Needed
                          </Badge>
                        )}
                      </td>
                      <td>
                        <Badge
                          variant={
                            row.scopus_verification_status === 'VERIFIED'
                              ? 'success'
                              : row.scopus_verification_status === 'PENDING_VERIFICATION'
                              ? 'warning'
                              : 'neutral'
                          }
                          size="sm"
                        >
                          {row.scopus_verification_status}
                        </Badge>
                        {(row.verified_scopus_id || row.pending_scopus_id) && (
                          <div style={{ fontSize: '0.74rem', fontFamily: 'monospace', marginTop: '0.2rem' }}>
                            {row.verified_scopus_id || row.pending_scopus_id}
                            {row.total_publications != null ? ` (${row.total_publications} pubs)` : ''}
                          </div>
                        )}
                      </td>
                      <td>
                        <Badge variant={row.is_active ? 'success' : 'neutral'} size="sm">
                          {row.is_active ? 'Active' : 'Inactive'}
                        </Badge>
                        {canManage && row.category === 'SUPERVISOR' && row.public_visibility_status && (
                          <div style={{ marginTop: '0.3rem', display: 'flex', flexDirection: 'column', gap: '0.2rem' }}>
                            <Badge
                              variant={
                                row.public_visibility_status === 'PUBLIC'
                                  ? 'success'
                                  : row.public_visibility_status === 'PRIVATE'
                                  ? 'warning'
                                  : 'neutral'
                              }
                              size="sm"
                            >
                              {row.public_visibility_status === 'PUBLIC'
                                ? 'Public'
                                : row.public_visibility_status === 'PRIVATE'
                                ? 'Private'
                                : 'Profile Not Created'}
                            </Badge>
                            {(row.missing_public_fields?.length ?? 0) === 0 ? (
                              <Badge variant="success" size="sm">
                                Complete
                              </Badge>
                            ) : (
                              <div>
                                <Badge variant="warning" size="sm">
                                  Incomplete
                                </Badge>
                                <div style={{ fontSize: '0.7rem', color: '#92400e', marginTop: '0.15rem' }}>
                                  Missing:{' '}
                                  {row.missing_public_fields!
                                    .map((f) => MISSING_FIELD_LABELS[f] || f)
                                    .join(', ')}
                                </div>
                              </div>
                            )}
                          </div>
                        )}
                      </td>
                      <td>
                        <div style={{ display: 'flex', gap: '0.35rem', flexWrap: 'wrap' }}>
                          <Link
                            to={`/modules/anveshan/researchers/${row.category}/${row.entity_id}`}
                          >
                            <Button variant="outline" size="sm">
                              View Profile
                            </Button>
                          </Link>
                          {canManage && row.category === 'SUPERVISOR' && (
                            <>
                              <Link
                                to={`/modules/anveshan/researchers/SUPERVISOR/${row.entity_id}?tab=visibility`}
                              >
                                <Button variant="outline" size="sm">
                                  Manage Visibility
                                </Button>
                              </Link>
                              <Button
                                variant="outline"
                                size="sm"
                                onClick={() => setSecretKeyTarget(row)}
                              >
                                Manage Secret Key
                              </Button>
                            </>
                          )}
                          {canManage && (
                            <>
                              <Button
                                variant="outline"
                                size="sm"
                                onClick={() => void handleOpenEdit(row)}
                              >
                                Edit
                              </Button>
                              <Button
                                variant="outline"
                                size="sm"
                                onClick={() => handleToggleActive(row)}
                              >
                                {row.is_active ? 'Deactivate' : 'Activate'}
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

          {totalPages > 1 && (
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginTop: '0.9rem' }}>
              <span style={{ fontSize: '0.82rem', color: '#64748b' }}>
                Page {page} of {totalPages}
              </span>
              <div style={{ display: 'flex', gap: '0.5rem' }}>
                <Button
                  variant="outline"
                  size="sm"
                  disabled={page <= 1}
                  onClick={() => setPage((p) => Math.max(1, p - 1))}
                >
                  Previous
                </Button>
                <Button
                  variant="outline"
                  size="sm"
                  disabled={page >= totalPages}
                  onClick={() => setPage((p) => p + 1)}
                >
                  Next
                </Button>
              </div>
            </div>
          )}
        </TableCard>

        <SupervisorFormModal
          isOpen={facultyModalOpen}
          editingSupervisor={editingFaculty}
          defaultCategory={facultyDefaultCat}
          allowCategorySelect
          centres={centres}
          subjects={subjects}
          onClose={() => {
            setFacultyModalOpen(false);
            setEditingFaculty(null);
          }}
          onSaved={refreshAll}
        />

        <AddScholarModal
          isOpen={addScholarOpen}
          centres={centres}
          subjects={subjects}
          supervisors={supervisors}
          onClose={() => setAddScholarOpen(false)}
          onCreated={async (_created, msg) => {
            await refreshAll(msg);
          }}
        />

        <EditScholarModal
          isOpen={Boolean(editingScholar)}
          scholar={editingScholar}
          centres={centres}
          subjects={subjects}
          onClose={() => setEditingScholar(null)}
          onSaved={async (_updated, msg) => {
            await refreshAll(msg);
          }}
        />

        <SupervisorSecretKeyModal
          isOpen={Boolean(secretKeyTarget)}
          supervisorId={secretKeyTarget?.entity_id ?? null}
          supervisorName={secretKeyTarget?.full_name ?? ''}
          canManage={canManage}
          onClose={() => setSecretKeyTarget(null)}
        />

        <ConfirmDialog
          isOpen={Boolean(confirmToggleRow)}
          title={`Deactivate ${confirmToggleRow?.full_name || 'Researcher'}?`}
          message={
            confirmToggleRow
              ? `Deactivating ${confirmToggleRow.full_name} will mark this ${RESEARCHER_CATEGORY_LABELS[confirmToggleRow.category].toLowerCase()} record as inactive and remove it from active public listings.`
              : ''
          }
          confirmLabel="Deactivate"
          variant="danger"
          isLoading={togglingActive}
          onConfirm={() => {
            if (confirmToggleRow) {
              void executeToggleActive(confirmToggleRow);
            }
          }}
          onCancel={() => {
            if (!togglingActive) setConfirmToggleRow(null);
          }}
        />
      </div>
    </PageContainer>
  );
};
