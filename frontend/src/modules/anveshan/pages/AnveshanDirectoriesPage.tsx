import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { useLocation, useNavigate } from 'react-router-dom';
import {
  Badge,
  Button,
  Card,
  PageContainer,
  SectionHeading,
  TableCard,
} from '@vyasa/ui';
import { useAuth } from '../../../context/AuthContext';
import { AnveshanDirectoryAnalytics } from '../components/AnveshanDirectoryAnalytics';
import {
  CENTRE_TYPE_LABELS,
  CentreFormModal,
  CentreLifecycleAction,
  CentreLifecycleConfirmModal,
  ResearchCentreProfileModal,
  SupervisorFormModal,
  SupervisorProfileModal,
} from '../components/AnveshanDirectoryModals';
import { anveshanService } from '../services/anveshanService';
import {
  PhdResearchCentre,
  PhdResearchCentreType,
  PhdRoutingSubject,
  PhdSupervisor,
} from '../types/anveshan';
import '../../sama-veda/phd/components/phdTracking.css';

export type AnveshanDirectorySection = 'supervisors' | 'centres';
type StatusFilter = 'active' | 'all' | 'inactive';
type AssignmentFilter = 'all' | 'with_supervisors' | 'without_supervisors';

export interface AnveshanDirectoriesPageProps {
  initialSection?: AnveshanDirectorySection;
}

export const AnveshanDirectoriesPage: React.FC<AnveshanDirectoriesPageProps> = ({
  initialSection = 'supervisors',
}) => {
  const navigate = useNavigate();
  const location = useLocation();
  const { isManager, isSuperAdmin } = useAuth();
  const canManageDirectories = Boolean(isManager && !isSuperAdmin);

  const [centres, setCentres] = useState<PhdResearchCentre[]>([]);
  const [supervisors, setSupervisors] = useState<PhdSupervisor[]>([]);
  const [subjects, setSubjects] = useState<PhdRoutingSubject[]>([]);
  const [loading, setLoading] = useState(true);
  const [errMsg, setErrMsg] = useState<string | null>(null);
  const [okMsg, setOkMsg] = useState<string | null>(null);

  const sectionFromPath: AnveshanDirectorySection | null = useMemo(() => {
    const p = location.pathname.toLowerCase();
    if (p.endsWith('/research-centres') || p.endsWith('/research-centres/')) return 'centres';
    if (p.endsWith('/supervisors') || p.endsWith('/supervisors/')) return 'supervisors';
    return null;
  }, [location.pathname]);

  const [activeTab, setActiveTab] = useState<AnveshanDirectorySection>(
    sectionFromPath ?? initialSection
  );

  useEffect(() => {
    if (sectionFromPath) {
      setActiveTab(sectionFromPath);
    } else {
      setActiveTab(initialSection);
    }
  }, [sectionFromPath, initialSection]);

  const switchSection = useCallback(
    (nextSection: AnveshanDirectorySection) => {
      setActiveTab(nextSection);
      if (location.pathname.startsWith('/modules/anveshan')) {
        const targetPath =
          nextSection === 'centres'
            ? '/modules/anveshan/research-centres'
            : '/modules/anveshan/supervisors';
        if (location.pathname !== targetPath) {
          navigate(targetPath);
        }
      }
    },
    [location.pathname, navigate]
  );

  // Supervisor Directory filters
  const [supSearch, setSupSearch] = useState('');
  const [supCentreFilter, setSupCentreFilter] = useState('');
  const [supSubjectFilter, setSupSubjectFilter] = useState('');
  const [supCampusFilter, setSupCampusFilter] = useState('');
  const [supStatusFilter, setSupStatusFilter] = useState<StatusFilter>('active');

  // Research Centre Directory filters
  const [centreSearch, setCentreSearch] = useState('');
  const [centreTypeFilter, setCentreTypeFilter] = useState<PhdResearchCentreType | ''>('');
  const [centreCampusFilter, setCentreCampusFilter] = useState('');
  const [centreAssignmentFilter, setCentreAssignmentFilter] = useState<AssignmentFilter>('all');
  const [centreStatusFilter, setCentreStatusFilter] = useState<StatusFilter>('active');
  const [chartSelectedCentreId, setChartSelectedCentreId] = useState<string>('');

  // Modal states
  const [supModalOpen, setSupModalOpen] = useState(false);
  const [editingSupervisor, setEditingSupervisor] = useState<PhdSupervisor | null>(null);
  const [defaultCentreForNewSup, setDefaultCentreForNewSup] = useState<string | undefined>(undefined);

  const [centreModalOpen, setCentreModalOpen] = useState(false);
  const [editingCentre, setEditingCentre] = useState<PhdResearchCentre | null>(null);
  const [centreLifecycleTarget, setCentreLifecycleTarget] = useState<{
    centre: PhdResearchCentre;
    action: CentreLifecycleAction;
  } | null>(null);

  const [profileSupervisor, setProfileSupervisor] = useState<PhdSupervisor | null>(null);
  const [profileCentre, setProfileCentre] = useState<PhdResearchCentre | null>(null);

  const loadData = useCallback(async () => {
    setLoading(true);
    setErrMsg(null);
    try {
      const [cRes, sRes, subjRes] = await Promise.all([
        anveshanService.listResearchCentres({ active_only: false, page_size: 500 }),
        anveshanService.listSupervisors({ active_only: false, page_size: 500 }),
        anveshanService.listRoutingSubjects(false),
      ]);
      setCentres(cRes.items || []);
      setSupervisors(sRes.items || []);
      setSubjects(subjRes || []);
    } catch (err: unknown) {
      setErrMsg(err instanceof Error ? err.message : 'Unable to load institutional directories.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  const centreMap = useMemo(() => {
    const map = new Map<string, PhdResearchCentre>();
    centres.forEach((c) => map.set(c.id, c));
    return map;
  }, [centres]);

  const subjectMap = useMemo(() => {
    const map = new Map<string, PhdRoutingSubject>();
    subjects.forEach((s) => map.set(s.subject_id, s));
    return map;
  }, [subjects]);

  const distinctCampuses = useMemo(() => {
    const set = new Set<string>();
    centres.forEach((c) => {
      if (c.city_or_campus?.trim()) set.add(c.city_or_campus.trim());
    });
    supervisors.forEach((s) => {
      if (s.campus_or_college?.trim()) set.add(s.campus_or_college.trim());
    });
    return Array.from(set).sort((a, b) => a.localeCompare(b));
  }, [centres, supervisors]);

  const supervisorCountsByCentre = useMemo(() => {
    const map = new Map<string, number>();
    supervisors.forEach((s) => {
      if (s.research_centre_id) {
        map.set(s.research_centre_id, (map.get(s.research_centre_id) || 0) + 1);
      }
    });
    return map;
  }, [supervisors]);

  const enrichedSupervisors = useMemo(() => {
    return supervisors.map((sup) => {
      const linkedCentre = sup.research_centre_id ? centreMap.get(sup.research_centre_id) : undefined;
      const linkedSubject = sup.subject_id ? subjectMap.get(sup.subject_id) : undefined;
      const derivedIds =
        sup.subject_ids && sup.subject_ids.length > 0
          ? sup.subject_ids
          : sup.subject_id
          ? [sup.subject_id]
          : [];
      const derivedNames =
        sup.subject_names && sup.subject_names.length > 0
          ? sup.subject_names
          : derivedIds
              .map((sid) => subjectMap.get(sid)?.subject_name)
              .filter(Boolean) as string[];
      return {
        ...sup,
        research_centre_name: sup.research_centre_name || linkedCentre?.name || null,
        research_centre_campus: sup.research_centre_campus || linkedCentre?.city_or_campus || null,
        subject_name: sup.subject_name || linkedSubject?.subject_name || null,
        subject_ids: derivedIds,
        subject_names: derivedNames,
      };
    });
  }, [supervisors, centreMap, subjectMap]);

  const filteredSupervisors = useMemo(() => {
    const q = supSearch.trim().toLowerCase();
    return enrichedSupervisors.filter((sup) => {
      if (supStatusFilter === 'active' && !sup.is_active) return false;
      if (supStatusFilter === 'inactive' && sup.is_active) return false;
      if (supCentreFilter && sup.research_centre_id !== supCentreFilter) return false;
      if (
        supSubjectFilter &&
        sup.subject_id !== supSubjectFilter &&
        !(sup.subject_ids || []).includes(supSubjectFilter)
      ) {
        return false;
      }
      if (supCampusFilter) {
        const supCampus = (sup.campus_or_college || sup.research_centre_campus || '').trim().toLowerCase();
        if (supCampus !== supCampusFilter.toLowerCase()) return false;
      }
      if (q) {
        const hay = [
          sup.full_name,
          sup.designation,
          sup.employee_or_faculty_code,
          sup.subject_name,
          ...(sup.subject_names || []),
          sup.campus_or_college,
          sup.research_centre_name,
          sup.email,
        ]
          .filter(Boolean)
          .join(' ')
          .toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });
  }, [
    enrichedSupervisors,
    supStatusFilter,
    supCentreFilter,
    supSubjectFilter,
    supCampusFilter,
    supSearch,
  ]);

  const filteredCentres = useMemo(() => {
    const q = centreSearch.trim().toLowerCase();
    return centres.filter((rc) => {
      if (chartSelectedCentreId && rc.id !== chartSelectedCentreId) return false;
      if (centreStatusFilter === 'active' && !rc.is_active) return false;
      if (centreStatusFilter === 'inactive' && rc.is_active) return false;
      if (centreTypeFilter && rc.centre_type !== centreTypeFilter) return false;
      if (centreCampusFilter) {
        if ((rc.city_or_campus || '').trim().toLowerCase() !== centreCampusFilter.toLowerCase()) {
          return false;
        }
      }
      const supCount =
        rc.supervisor_count !== undefined
          ? rc.supervisor_count
          : supervisorCountsByCentre.get(rc.id) || 0;
      if (centreAssignmentFilter === 'with_supervisors' && supCount === 0) return false;
      if (centreAssignmentFilter === 'without_supervisors' && supCount > 0) return false;

      if (q) {
        const hay = [rc.name, rc.centre_code, rc.city_or_campus]
          .filter(Boolean)
          .join(' ')
          .toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });
  }, [
    centres,
    chartSelectedCentreId,
    centreStatusFilter,
    centreTypeFilter,
    centreCampusFilter,
    centreAssignmentFilter,
    centreSearch,
    supervisorCountsByCentre,
  ]);

  const handleSaved = async (msg: string) => {
    setOkMsg(msg);
    await loadData();
  };

  const handleSelectCentreFromChart = (centre: PhdResearchCentre) => {
    setChartSelectedCentreId(centre.id);
    setCentreAssignmentFilter('all');
    setCentreStatusFilter('all');
    switchSection('centres');
  };

  const handleFilterZeroSupervisorCentres = () => {
    setChartSelectedCentreId('');
    setCentreTypeFilter('');
    setCentreCampusFilter('');
    setCentreSearch('');
    setCentreStatusFilter('all');
    setCentreAssignmentFilter('without_supervisors');
    switchSection('centres');
  };

  const handleOpenCentreById = (centreId: string) => {
    const found = centreMap.get(centreId);
    if (found) {
      setProfileCentre(found);
    }
  };

  const resetSupervisorFilters = () => {
    setSupSearch('');
    setSupCentreFilter('');
    setSupSubjectFilter('');
    setSupCampusFilter('');
    setSupStatusFilter('active');
  };

  const resetCentreFilters = () => {
    setCentreSearch('');
    setCentreTypeFilter('');
    setCentreCampusFilter('');
    setCentreAssignmentFilter('all');
    setCentreStatusFilter('active');
    setChartSelectedCentreId('');
  };

  const chartFilteredCentre = chartSelectedCentreId
    ? centreMap.get(chartSelectedCentreId) || null
    : null;

  return (
    <PageContainer fluid>
      <div className="phd-module-wrap">
        <div className="phd-hero-row">
          <SectionHeading
            eyebrow="SHODHSETU | RESEARCH & KNOWLEDGE CREATION"
            title="Research Centres & Ph.D. Supervisors"
            description="Central institutional directory of approved Ph.D. research supervisors, research centres, and supervisor distribution."
          />
          <div className="phd-hero-actions">
            <Button variant="outline" size="sm" onClick={() => navigate('/modules/anveshan/researchers')}>
              Researcher Repository
            </Button>
            <Button variant="outline" size="sm" onClick={() => navigate('/anveshan')}>
              Public SHODHSETU Repository
            </Button>
            <Button variant="outline" size="sm" onClick={() => navigate('/modules/anveshan/scholars')}>
              Research Scholars Directory
            </Button>
            <Button variant="outline" size="sm" onClick={() => navigate('/modules/anveshan/analytics')}>
              Research Analytics
            </Button>
            <Button variant="outline" size="sm" onClick={() => navigate('/modules/sama-veda/phd')}>
              Ph.D. Process Tracking
            </Button>
            {canManageDirectories && (
              <>
                <Button
                  variant="outline"
                  size="sm"
                  onClick={() => {
                    setEditingCentre(null);
                    setCentreModalOpen(true);
                  }}
                >
                  + Add Research Centre
                </Button>
                <Button
                  variant="primary"
                  size="sm"
                  onClick={() => {
                    setEditingSupervisor(null);
                    setDefaultCentreForNewSup(undefined);
                    setSupModalOpen(true);
                  }}
                >
                  + Add Supervisor
                </Button>
              </>
            )}
          </div>
        </div>

        {errMsg && <div className="phd-banner-error">{errMsg}</div>}
        {okMsg && <div className="phd-banner-info">{okMsg}</div>}

        {/* Directory Analytics Section */}
        <AnveshanDirectoryAnalytics
          centres={centres}
          supervisors={enrichedSupervisors}
          activeChartCentreId={chartSelectedCentreId}
          onSelectCentreFromChart={handleSelectCentreFromChart}
          onClearSelectedCentre={() => setChartSelectedCentreId('')}
          onFilterZeroSupervisorCentres={handleFilterZeroSupervisorCentres}
        />

        {/* Directory Section Switcher */}
        <div className="phd-tabs-bar" role="tablist" aria-label="SHODHSETU Directory Sections">
          <button
            type="button"
            role="tab"
            aria-selected={activeTab === 'supervisors'}
            className={`phd-tab-btn ${activeTab === 'supervisors' ? 'is-active' : ''}`}
            onClick={() => switchSection('supervisors')}
          >
            Supervisor Directory ({enrichedSupervisors.length})
          </button>
          <button
            type="button"
            role="tab"
            aria-selected={activeTab === 'centres'}
            className={`phd-tab-btn ${activeTab === 'centres' ? 'is-active' : ''}`}
            onClick={() => switchSection('centres')}
          >
            Research Centre Directory ({centres.length})
          </button>
        </div>

        {/* Section 1: Supervisor Directory */}
        {activeTab === 'supervisors' && (
          <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
            <Card title="Search & Filter Supervisors">
              <div className="phd-filter-bar">
                <div className="phd-field">
                  <label htmlFor="sup-dir-search">Search Name, Code or Subject</label>
                  <input
                    id="sup-dir-search"
                    className="phd-input"
                    placeholder="e.g. Meena, FAC-01, Computer Science"
                    value={supSearch}
                    onChange={(e) => setSupSearch(e.target.value)}
                  />
                </div>
                <div className="phd-field">
                  <label htmlFor="sup-dir-centre">Research Centre</label>
                  <select
                    id="sup-dir-centre"
                    className="phd-select"
                    value={supCentreFilter}
                    onChange={(e) => setSupCentreFilter(e.target.value)}
                  >
                    <option value="">All Research Centres</option>
                    {centres.map((c) => (
                      <option key={c.id} value={c.id}>
                        {c.name}
                      </option>
                    ))}
                  </select>
                </div>
                <div className="phd-field">
                  <label htmlFor="sup-dir-campus">Campus / College</label>
                  <select
                    id="sup-dir-campus"
                    className="phd-select"
                    value={supCampusFilter}
                    onChange={(e) => setSupCampusFilter(e.target.value)}
                  >
                    <option value="">All Campuses / Colleges</option>
                    {distinctCampuses.map((campus) => (
                      <option key={campus} value={campus}>
                        {campus}
                      </option>
                    ))}
                  </select>
                </div>
                <div className="phd-field">
                  <label htmlFor="sup-dir-subject">Subject</label>
                  <select
                    id="sup-dir-subject"
                    className="phd-select"
                    value={supSubjectFilter}
                    onChange={(e) => setSupSubjectFilter(e.target.value)}
                  >
                    <option value="">All Subjects</option>
                    {subjects.map((s) => (
                      <option key={s.subject_id} value={s.subject_id}>
                        {s.subject_name}
                      </option>
                    ))}
                  </select>
                </div>
                <div className="phd-field">
                  <label htmlFor="sup-dir-status">Status</label>
                  <select
                    id="sup-dir-status"
                    className="phd-select"
                    value={supStatusFilter}
                    onChange={(e) => setSupStatusFilter(e.target.value as StatusFilter)}
                  >
                    <option value="active">Active Only</option>
                    <option value="all">All Records</option>
                    <option value="inactive">Inactive Only</option>
                  </select>
                </div>
                <div>
                  <Button variant="outline" size="sm" onClick={resetSupervisorFilters}>
                    Clear Filters
                  </Button>
                </div>
              </div>
            </Card>

            <TableCard
              title={`Supervisor Directory (${filteredSupervisors.length})`}
              subtitle="Click any supervisor to inspect their full profile and linked research centre"
              loading={loading}
              isEmpty={!loading && filteredSupervisors.length === 0}
              emptyTitle="No matching supervisors"
              emptyDescription="Adjust filters or add a new Ph.D. supervisor profile."
            >
              <table className="phd-table">
                <thead>
                  <tr>
                    <th>Supervisor &amp; Code</th>
                    <th>Subject</th>
                    <th>Research Centre &amp; Campus / College</th>
                    <th>Contact</th>
                    <th>Candidates</th>
                    <th>Status</th>
                    <th>Actions</th>
                  </tr>
                </thead>
                <tbody>
                  {filteredSupervisors.map((sup) => (
                    <tr key={sup.id}>
                      <td>
                        <button
                          type="button"
                          className="phd-link-btn"
                          onClick={() => setProfileSupervisor(sup)}
                        >
                          {sup.full_name}
                        </button>
                        <div style={{ fontSize: '0.78rem', color: '#64748b' }}>
                          {sup.designation || 'Faculty'}
                          {sup.employee_or_faculty_code
                            ? ` • ${sup.employee_or_faculty_code}`
                            : ''}
                          {sup.verified_scopus_id ? ` • Scopus: ${sup.verified_scopus_id}` : ''}
                        </div>
                      </td>
                      <td>
                        {sup.subject_names && sup.subject_names.length > 0 ? (
                          <div className="flex flex-wrap gap-1">
                            {sup.subject_names.map((sn) => (
                              <Badge
                                key={sn}
                                variant={sn === sup.subject_name ? 'primary' : 'neutral'}
                                size="sm"
                              >
                                {sn}
                              </Badge>
                            ))}
                          </div>
                        ) : (
                          sup.subject_name || '—'
                        )}
                      </td>
                      <td>
                        {sup.research_centre_id && sup.research_centre_name ? (
                          <button
                            type="button"
                            className="phd-link-btn"
                            onClick={() => handleOpenCentreById(sup.research_centre_id as string)}
                          >
                            {sup.research_centre_name}
                          </button>
                        ) : (
                          <span style={{ color: '#64748b' }}>Unassigned</span>
                        )}
                        <div style={{ fontSize: '0.78rem', color: '#64748b' }}>
                          {sup.campus_or_college || sup.research_centre_campus || 'Campus not set'}
                        </div>
                      </td>
                      <td>
                        <div>{sup.phone || '—'}</div>
                        <div style={{ fontSize: '0.78rem', color: '#64748b' }}>
                          {sup.email || '—'}
                        </div>
                      </td>
                      <td style={{ fontWeight: 600 }}>
                        {sup.scholar_metrics?.total_scholars ?? sup.candidate_count ?? 0}
                      </td>
                      <td>
                        <div style={{ display: 'flex', gap: '0.35rem', flexWrap: 'wrap' }}>
                          <Badge variant={sup.is_active ? 'success' : 'neutral'} size="sm">
                            {sup.is_active ? 'Active' : 'Inactive'}
                          </Badge>
                          <Badge variant={sup.is_public_visible ? 'info' : 'neutral'} size="sm">
                            {sup.is_public_visible ? 'Public' : 'Private'}
                          </Badge>
                        </div>
                      </td>
                      <td>
                        <div style={{ display: 'flex', gap: '0.4rem', flexWrap: 'wrap' }}>
                          <Button
                            size="sm"
                            variant="outline"
                            onClick={() => setProfileSupervisor(sup)}
                          >
                            View
                          </Button>
                          {canManageDirectories && (
                            <Button
                              size="sm"
                              variant="outline"
                              onClick={() => {
                                setEditingSupervisor(sup);
                                setDefaultCentreForNewSup(undefined);
                                setSupModalOpen(true);
                              }}
                            >
                              Edit
                            </Button>
                          )}
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </TableCard>
          </div>
        )}

        {/* Section 2: Research Centre Directory */}
        {activeTab === 'centres' && (
          <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
            {chartFilteredCentre && (
              <div className="phd-routing-preview">
                <Badge variant="gold" size="sm">
                  Filtered from Chart
                </Badge>
                <span>
                  Showing <strong>{chartFilteredCentre.name}</strong>
                </span>
                <Button
                  size="sm"
                  variant="outline"
                  onClick={() => {
                    setSupCentreFilter(chartFilteredCentre.id);
                    switchSection('supervisors');
                  }}
                >
                  View Linked Supervisors ({chartFilteredCentre.supervisor_count ?? 0})
                </Button>
                <Button
                  size="sm"
                  variant="outline"
                  onClick={() => setChartSelectedCentreId('')}
                >
                  Show All Centres
                </Button>
              </div>
            )}

            <Card title="Search & Filter Research Centres">
              <div className="phd-filter-bar">
                <div className="phd-field">
                  <label htmlFor="rc-dir-search">Search Centre Name, Code or Campus</label>
                  <input
                    id="rc-dir-search"
                    className="phd-input"
                    placeholder="e.g. UIET, RC-01, Main Campus"
                    value={centreSearch}
                    onChange={(e) => {
                      setChartSelectedCentreId('');
                      setCentreSearch(e.target.value);
                    }}
                  />
                </div>
                <div className="phd-field">
                  <label htmlFor="rc-dir-type">Centre Type</label>
                  <select
                    id="rc-dir-type"
                    className="phd-select"
                    value={centreTypeFilter}
                    onChange={(e) => {
                      setChartSelectedCentreId('');
                      setCentreTypeFilter(e.target.value as PhdResearchCentreType | '');
                    }}
                  >
                    <option value="">All Centre Types</option>
                    <option value="UNIVERSITY_DEPARTMENT">University Department</option>
                    <option value="AFFILIATED_COLLEGE_CENTRE">Affiliated College Centre</option>
                    <option value="OTHER">Other</option>
                  </select>
                </div>
                <div className="phd-field">
                  <label htmlFor="rc-dir-campus">Campus / College</label>
                  <select
                    id="rc-dir-campus"
                    className="phd-select"
                    value={centreCampusFilter}
                    onChange={(e) => {
                      setChartSelectedCentreId('');
                      setCentreCampusFilter(e.target.value);
                    }}
                  >
                    <option value="">All Campuses / Colleges</option>
                    {distinctCampuses.map((campus) => (
                      <option key={campus} value={campus}>
                        {campus}
                      </option>
                    ))}
                  </select>
                </div>
                <div className="phd-field">
                  <label htmlFor="rc-dir-assignment">Supervisor Assignment</label>
                  <select
                    id="rc-dir-assignment"
                    className="phd-select"
                    value={centreAssignmentFilter}
                    onChange={(e) => {
                      setChartSelectedCentreId('');
                      setCentreAssignmentFilter(e.target.value as AssignmentFilter);
                    }}
                  >
                    <option value="all">All Centres</option>
                    <option value="with_supervisors">With Supervisors</option>
                    <option value="without_supervisors">Without Supervisors</option>
                  </select>
                </div>
                <div className="phd-field">
                  <label htmlFor="rc-dir-status">Status</label>
                  <select
                    id="rc-dir-status"
                    className="phd-select"
                    value={centreStatusFilter}
                    onChange={(e) => setCentreStatusFilter(e.target.value as StatusFilter)}
                  >
                    <option value="all">All Centres</option>
                    <option value="active">Active Centres</option>
                    <option value="inactive">Inactive Centres</option>
                  </select>
                </div>
                <div>
                  <Button variant="outline" size="sm" onClick={resetCentreFilters}>
                    Clear Filters
                  </Button>
                </div>
              </div>
            </Card>

            <TableCard
              title={`Research Centre Directory (${filteredCentres.length})`}
              subtitle="Click any research centre to inspect its details and associated Ph.D. supervisors"
              loading={loading}
              isEmpty={!loading && filteredCentres.length === 0}
              emptyTitle="No matching research centres"
              emptyDescription="Adjust filters or register a new research centre."
            >
              <table className="phd-table">
                <thead>
                  <tr>
                    <th>Research Centre &amp; Code</th>
                    <th>Type</th>
                    <th>Campus / College</th>
                    <th>Supervisors</th>
                    <th>Candidates</th>
                    <th>Status</th>
                    <th>Actions</th>
                  </tr>
                </thead>
                <tbody>
                  {filteredCentres.map((rc) => {
                    const supCount =
                      rc.supervisor_count !== undefined
                        ? rc.supervisor_count
                        : supervisorCountsByCentre.get(rc.id) || 0;
                    return (
                      <tr key={rc.id}>
                        <td>
                          <button
                            type="button"
                            className="phd-link-btn"
                            onClick={() => setProfileCentre(rc)}
                          >
                            {rc.name}
                          </button>
                          <div style={{ fontSize: '0.78rem', color: '#64748b' }}>
                            {rc.centre_code || 'No centre code'}
                          </div>
                        </td>
                        <td>{CENTRE_TYPE_LABELS[rc.centre_type] || rc.centre_type}</td>
                        <td>{rc.city_or_campus || '—'}</td>
                        <td>
                          {supCount === 0 ? (
                            <Badge variant="warning" size="sm">
                              0 (Unassigned)
                            </Badge>
                          ) : (
                            <button
                              type="button"
                              className="phd-link-btn"
                              onClick={() => setProfileCentre(rc)}
                            >
                              {supCount} supervisor{supCount === 1 ? '' : 's'}
                            </button>
                          )}
                        </td>
                        <td style={{ fontWeight: 600 }}>
                          {rc.scholar_metrics?.total_scholars ?? rc.candidate_count ?? 0}
                        </td>
                        <td>
                          <Badge variant={rc.is_active ? 'success' : 'neutral'} size="sm">
                            {rc.is_active ? 'Active' : 'Inactive'}
                          </Badge>
                        </td>
                        <td>
                          <div style={{ display: 'flex', gap: '0.4rem', flexWrap: 'wrap' }}>
                            <Button
                              size="sm"
                              variant="outline"
                              onClick={() => setProfileCentre(rc)}
                            >
                              View Details
                            </Button>
                            {canManageDirectories && (
                              <>
                                <Button
                                  size="sm"
                                  variant="outline"
                                  onClick={() => {
                                    setEditingCentre(rc);
                                    setCentreModalOpen(true);
                                  }}
                                >
                                  Edit
                                </Button>
                                <Button
                                  size="sm"
                                  variant={rc.is_active ? 'outline' : 'primary'}
                                  onClick={() =>
                                    setCentreLifecycleTarget({
                                      centre: rc,
                                      action: rc.is_active ? 'deactivate' : 'activate',
                                    })
                                  }
                                >
                                  {rc.is_active ? 'Deactivate' : 'Activate'}
                                </Button>
                                {(rc.supervisor_count ?? supCount) === 0 &&
                                  (rc.candidate_count ?? 0) === 0 &&
                                  (rc.applicant_profile_count ?? 0) === 0 && (
                                    <Button
                                      size="sm"
                                      variant="saffron"
                                      onClick={() =>
                                        setCentreLifecycleTarget({
                                          centre: rc,
                                          action: 'delete',
                                        })
                                      }
                                    >
                                      Delete
                                    </Button>
                                  )}
                              </>
                            )}
                          </div>
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </TableCard>
          </div>
        )}

        {/* Modals */}
        <SupervisorFormModal
          isOpen={supModalOpen}
          editingSupervisor={editingSupervisor}
          defaultCentreId={defaultCentreForNewSup}
          allowCategorySelect
          centres={centres}
          subjects={subjects}
          onClose={() => {
            setSupModalOpen(false);
            setEditingSupervisor(null);
            setDefaultCentreForNewSup(undefined);
          }}
          onSaved={handleSaved}
        />

        <CentreFormModal
          isOpen={centreModalOpen}
          editingCentre={editingCentre}
          onClose={() => {
            setCentreModalOpen(false);
            setEditingCentre(null);
          }}
          onSaved={handleSaved}
        />

        <SupervisorProfileModal
          supervisor={profileSupervisor}
          canManage={canManageDirectories}
          onClose={() => setProfileSupervisor(null)}
          onEdit={(sup) => {
            setEditingSupervisor(sup);
            setSupModalOpen(true);
          }}
          onOpenCentre={(centreId) => handleOpenCentreById(centreId)}
          onOpenScholar={(scholarId) => navigate(`/modules/anveshan/scholars/${scholarId}`)}
          onScopusUpdated={() => void loadData()}
        />

        <ResearchCentreProfileModal
          centre={profileCentre}
          canManage={canManageDirectories}
          onClose={() => setProfileCentre(null)}
          onEdit={(rc) => {
            setEditingCentre(rc);
            setCentreModalOpen(true);
          }}
          onOpenSupervisor={(sup) => setProfileSupervisor(sup)}
          onAddSupervisorToCentre={(centreId) => {
            setEditingSupervisor(null);
            setDefaultCentreForNewSup(centreId);
            setSupModalOpen(true);
          }}
          onOpenScholar={(scholarId) => navigate(`/modules/anveshan/scholars/${scholarId}`)}
        />

        <CentreLifecycleConfirmModal
          centre={centreLifecycleTarget?.centre || null}
          action={centreLifecycleTarget?.action || null}
          onClose={() => setCentreLifecycleTarget(null)}
          onSuccess={() => {
            const actionLabel =
              centreLifecycleTarget?.action === 'delete'
                ? 'permanently deleted'
                : centreLifecycleTarget?.action === 'activate'
                  ? 'activated'
                  : 'deactivated';
            const centreName = centreLifecycleTarget?.centre?.name || 'Research centre';
            void handleSaved(`${centreName} ${actionLabel} successfully.`);
          }}
        />
      </div>
    </PageContainer>
  );
};
