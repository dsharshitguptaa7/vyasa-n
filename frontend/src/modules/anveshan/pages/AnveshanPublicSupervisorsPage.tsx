import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { Button, Card, EmptyState, PageContainer } from '@vyasa/ui';
import {
  AnveshanPaginationBar,
  AnveshanPublicPageHeader,
  PublicSupervisorCardView,
} from '../components/AnveshanPublicCards';
import { anveshanService } from '../services/anveshanService';
import { PublicResearchCentre, PublicSupervisorCard } from '../types/publicRepository';
import '../../sama-veda/phd/components/phdTracking.css';
import './anveshanPublicRepository.css';

const PAGE_SIZE = 12;

export const AnveshanPublicSupervisorsPage: React.FC = () => {
  const [searchInput, setSearchInput] = useState('');
  const [search, setSearch] = useState('');
  const [subject, setSubject] = useState('');
  const [centreId, setCentreId] = useState('');
  const [campus, setCampus] = useState('');
  const [scopusOnly, setScopusOnly] = useState(false);
  const [page, setPage] = useState(1);

  const [supervisors, setSupervisors] = useState<PublicSupervisorCard[]>([]);
  const [facetSubjects, setFacetSubjects] = useState<string[]>([]);
  const [facetCampuses, setFacetCampuses] = useState<string[]>([]);
  const [centres, setCentres] = useState<PublicResearchCentre[]>([]);
  const [loading, setLoading] = useState(true);
  const [errMsg, setErrMsg] = useState<string | null>(null);

  const loadCentres = useCallback(async () => {
    try {
      const list = await anveshanService.listPublicCentres();
      setCentres(list);
    } catch {
      // Optional filter list
    }
  }, []);

  const loadSupervisors = useCallback(async () => {
    setLoading(true);
    setErrMsg(null);
    try {
      const list = await anveshanService.listPublicSupervisors({
        search: search || undefined,
        subject: subject || undefined,
        research_centre_id: centreId || undefined,
        campus: campus || undefined,
        scopus_verified_only: scopusOnly || undefined,
      });
      setSupervisors(list);
      setPage(1);
      if (!search && !subject && !centreId && !campus && !scopusOnly) {
        setFacetSubjects(
          Array.from(
            new Set(
              list
                .flatMap((s) =>
                  s.subject_names && s.subject_names.length > 0
                    ? s.subject_names
                    : s.department_or_subject
                    ? [s.department_or_subject]
                    : []
                )
                .filter(Boolean)
            )
          ).sort()
        );
        setFacetCampuses(
          Array.from(
            new Set(list.map((s) => s.campus_or_college).filter(Boolean) as string[])
          ).sort()
        );
      }
    } catch (err: any) {
      setErrMsg(
        err?.response?.data?.message || err?.message || 'Unable to load public supervisors directory.'
      );
    } finally {
      setLoading(false);
    }
  }, [search, subject, centreId, campus, scopusOnly]);

  useEffect(() => {
    void loadCentres();
  }, [loadCentres]);

  useEffect(() => {
    void loadSupervisors();
  }, [loadSupervisors]);

  const subjects = useMemo(
    () =>
      facetSubjects.length > 0
        ? facetSubjects
        : Array.from(
            new Set(
              supervisors
                .flatMap((s) =>
                  s.subject_names && s.subject_names.length > 0
                    ? s.subject_names
                    : s.department_or_subject
                    ? [s.department_or_subject]
                    : []
                )
                .filter(Boolean)
            )
          ).sort(),
    [facetSubjects, supervisors]
  );

  const campuses = useMemo(
    () =>
      facetCampuses.length > 0
        ? facetCampuses
        : Array.from(
            new Set(supervisors.map((s) => s.campus_or_college).filter(Boolean) as string[])
          ).sort(),
    [facetCampuses, supervisors]
  );

  const stats = useMemo(() => {
    const scopusCount = supervisors.filter((s) => s.scopus_verified).length;
    const totalMentored = supervisors.reduce((sum, s) => sum + (s.public_scholars_count || 0), 0);
    const totalPubs = supervisors.reduce((sum, s) => sum + (s.total_publications || 0), 0);
    return { scopusCount, totalMentored, totalPubs };
  }, [supervisors]);

  const totalPages = Math.max(1, Math.ceil(supervisors.length / PAGE_SIZE));
  const safePage = Math.min(page, totalPages);
  const visibleSupervisors = supervisors.slice((safePage - 1) * PAGE_SIZE, safePage * PAGE_SIZE);

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    setSearch(searchInput.trim());
  };

  const resetFilters = () => {
    setSearchInput('');
    setSearch('');
    setSubject('');
    setCentreId('');
    setCampus('');
    setScopusOnly(false);
    setPage(1);
  };

  const hasFilters = Boolean(search || subject || centreId || campus || scopusOnly);

  return (
    <PageContainer style={{ paddingTop: '24px', paddingBottom: '64px' }}>
      <div className="anveshan-repo-wrap">
        <AnveshanPublicPageHeader
          active="supervisors"
          eyebrow="PUBLIC SUPERVISOR DIRECTORY"
          title="Approved Ph.D. Research Supervisors"
          hindiTag="शोध पर्यवेक्षक निर्देशिका"
          description="Public university directory of approved research supervisors, academic specializations, verified Scopus research profiles, and mentored scholars."
          breadcrumbs={[
            { label: 'Home', to: '/' },
            { label: 'SHODHSETU', to: '/anveshan' },
            { label: 'Supervisor Directory' },
          ]}
        />

        {/* Supported Directory Metrics */}
        <div className="anveshan-kpi-strip" aria-label="Supervisor Directory Statistics">
          <div className="phd-kpi-card">
            <div className="phd-kpi-label">Approved Supervisors</div>
            <div className="anveshan-kpi-hi">अनुमोदित पर्यवेक्षक</div>
            <div className="phd-kpi-value">{supervisors.length}</div>
          </div>
          <div className="phd-kpi-card phd-kpi-card--success">
            <div className="phd-kpi-label">Scopus Verified</div>
            <div className="anveshan-kpi-hi">सत्यापित स्कोपस</div>
            <div className="phd-kpi-value">{stats.scopusCount}</div>
          </div>
          <div className="phd-kpi-card phd-kpi-card--teal">
            <div className="phd-kpi-label">Mentored Scholars</div>
            <div className="anveshan-kpi-hi">निर्देशित शोधार्थी</div>
            <div className="phd-kpi-value">{stats.totalMentored}</div>
          </div>
          <div className="phd-kpi-card phd-kpi-card--gold">
            <div className="phd-kpi-label">Indexed Publications</div>
            <div className="anveshan-kpi-hi">सूचीबद्ध प्रकाशन</div>
            <div className="phd-kpi-value">{stats.totalPubs}</div>
          </div>
        </div>

        {/* Unified Search & Filter Container */}
        <Card className="anveshan-filter-card">
          <form onSubmit={handleSubmit}>
            <div className="anveshan-filter-grid">
              <div className="phd-field anveshan-filter-search">
                <label htmlFor="pub-sup-search">Search Supervisor</label>
                <input
                  id="pub-sup-search"
                  className="phd-input"
                  value={searchInput}
                  onChange={(e) => setSearchInput(e.target.value)}
                  placeholder="Name, subject, research interest, qualification, Scopus ID..."
                />
              </div>
              <div className="phd-field">
                <label htmlFor="pub-sup-subject">Department / Subject</label>
                <select
                  id="pub-sup-subject"
                  className="phd-select"
                  value={subject}
                  onChange={(e) => setSubject(e.target.value)}
                >
                  <option value="">All Subjects</option>
                  {subjects.map((s) => (
                    <option key={s} value={s}>
                      {s}
                    </option>
                  ))}
                </select>
              </div>
              <div className="phd-field">
                <label htmlFor="pub-sup-centre">Research Centre</label>
                <select
                  id="pub-sup-centre"
                  className="phd-select"
                  value={centreId}
                  onChange={(e) => setCentreId(e.target.value)}
                >
                  <option value="">All Centres</option>
                  {centres.map((c) => (
                    <option key={c.id} value={c.id}>
                      {c.name}
                    </option>
                  ))}
                </select>
              </div>
              <div className="phd-field">
                <label htmlFor="pub-sup-campus">Campus / College</label>
                <select
                  id="pub-sup-campus"
                  className="phd-select"
                  value={campus}
                  onChange={(e) => setCampus(e.target.value)}
                >
                  <option value="">All Campuses</option>
                  {campuses.map((c) => (
                    <option key={c} value={c}>
                      {c}
                    </option>
                  ))}
                </select>
              </div>
              <div style={{ display: 'flex', flexDirection: 'column', gap: '0.5rem' }}>
                <label
                  style={{
                    display: 'flex',
                    alignItems: 'center',
                    gap: '0.4rem',
                    fontSize: '0.84rem',
                    fontWeight: 600,
                    color: '#0f2b48',
                  }}
                >
                  <input
                    type="checkbox"
                    checked={scopusOnly}
                    onChange={(e) => setScopusOnly(e.target.checked)}
                  />
                  Verified Scopus Only
                </label>
                <div style={{ display: 'flex', gap: '0.45rem', flexWrap: 'wrap' }}>
                  <Button type="submit" size="sm" variant="primary">
                    Apply Filters
                  </Button>
                  {hasFilters && (
                    <Button type="button" size="sm" variant="outline" onClick={resetFilters}>
                      Reset
                    </Button>
                  )}
                </div>
              </div>
            </div>
          </form>
        </Card>

        {errMsg && (
          <div className="phd-banner-error" role="alert">
            {errMsg}
          </div>
        )}

        {loading ? (
          <Card>
            <div style={{ padding: '2rem', textAlign: 'center', color: '#475569' }}>
              Loading public supervisors...
            </div>
          </Card>
        ) : supervisors.length === 0 ? (
          <EmptyState
            title="No public supervisor profiles found"
            description="Only supervisor profiles explicitly approved for public visibility by a SHODHSETU Manager appear here."
          />
        ) : (
          <>
            <div className="anveshan-cards-grid">
              {visibleSupervisors.map((sup) => (
                <PublicSupervisorCardView key={sup.id} supervisor={sup} />
              ))}
            </div>
            <AnveshanPaginationBar
              page={safePage}
              totalPages={totalPages}
              totalItems={supervisors.length}
              itemLabel="supervisors"
              onPageChange={setPage}
            />
          </>
        )}
      </div>
    </PageContainer>
  );
};
