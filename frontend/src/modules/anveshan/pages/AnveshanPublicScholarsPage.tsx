import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { Button, Card, EmptyState, PageContainer } from '@vyasa/ui';
import {
  AnveshanPaginationBar,
  AnveshanPublicPageHeader,
  PublicScholarCardView,
} from '../components/AnveshanPublicCards';
import { anveshanService } from '../services/anveshanService';
import { PublicResearchCentre, PublicScholarCard } from '../types/publicRepository';
import '../../sama-veda/phd/components/phdTracking.css';
import './anveshanPublicRepository.css';

const PAGE_SIZE = 12;

export const AnveshanPublicScholarsPage: React.FC = () => {
  const [searchInput, setSearchInput] = useState('');
  const [search, setSearch] = useState('');
  const [subject, setSubject] = useState('');
  const [centreId, setCentreId] = useState('');
  const [statusFilter, setStatusFilter] = useState('');
  const [yearFilter, setYearFilter] = useState('');
  const [scopusOnly, setScopusOnly] = useState(false);
  const [page, setPage] = useState(1);

  const [scholars, setScholars] = useState<PublicScholarCard[]>([]);
  const [facetSubjects, setFacetSubjects] = useState<string[]>([]);
  const [facetYears, setFacetYears] = useState<number[]>([]);
  const [centres, setCentres] = useState<PublicResearchCentre[]>([]);
  const [loading, setLoading] = useState(true);
  const [errMsg, setErrMsg] = useState<string | null>(null);

  useEffect(() => {
    anveshanService
      .listPublicCentres()
      .then((res) => setCentres(res))
      .catch(() => undefined);
  }, []);

  const loadScholars = useCallback(async () => {
    setLoading(true);
    setErrMsg(null);
    try {
      const list = await anveshanService.listPublicScholars({
        search: search || undefined,
        subject: subject || undefined,
        research_centre_id: centreId || undefined,
        research_status: statusFilter || undefined,
        year: yearFilter || undefined,
        scopus_verified_only: scopusOnly || undefined,
      });
      setScholars(list);
      setPage(1);
      if (!search && !subject && !centreId && !statusFilter && !yearFilter && !scopusOnly) {
        setFacetSubjects(
          Array.from(
            new Set(list.map((s) => s.subject_name || s.department).filter(Boolean) as string[])
          ).sort()
        );
        setFacetYears(
          Array.from(
            new Set(
              list.map((s) => s.registration_year).filter((y): y is number => typeof y === 'number')
            )
          ).sort((a, b) => b - a)
        );
      }
    } catch (err: any) {
      setErrMsg(
        err?.response?.data?.message || err?.message || 'Unable to load public research scholars.'
      );
    } finally {
      setLoading(false);
    }
  }, [search, subject, centreId, statusFilter, yearFilter, scopusOnly]);

  useEffect(() => {
    void loadScholars();
  }, [loadScholars]);

  const subjects = useMemo(
    () =>
      facetSubjects.length > 0
        ? facetSubjects
        : Array.from(
            new Set(
              scholars
                .map((s) => s.subject_name || s.department)
                .filter(Boolean) as string[]
            )
          ).sort(),
    [facetSubjects, scholars]
  );

  const years = useMemo(
    () =>
      facetYears.length > 0
        ? facetYears
        : Array.from(
            new Set(
              scholars
                .map((s) => s.registration_year)
                .filter((y): y is number => typeof y === 'number')
            )
          ).sort((a, b) => b - a),
    [facetYears, scholars]
  );

  const stats = useMemo(() => {
    const scopusCount = scholars.filter((s) => s.scopus_verified).length;
    const activeCount = scholars.filter(
      (s) => s.research_status === 'IN_PROGRESS' || s.research_status === 'REGISTERED' || s.research_status === 'COURSEWORK'
    ).length;
    const awardedCount = scholars.filter(
      (s) => s.research_status === 'AWARDED' || s.research_status === 'COMPLETED'
    ).length;
    return { scopusCount, activeCount, awardedCount };
  }, [scholars]);

  const totalPages = Math.max(1, Math.ceil(scholars.length / PAGE_SIZE));
  const safePage = Math.min(page, totalPages);
  const visibleScholars = scholars.slice((safePage - 1) * PAGE_SIZE, safePage * PAGE_SIZE);

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    setSearch(searchInput.trim());
  };

  const resetFilters = () => {
    setSearchInput('');
    setSearch('');
    setSubject('');
    setCentreId('');
    setStatusFilter('');
    setYearFilter('');
    setScopusOnly(false);
    setPage(1);
  };

  const hasFilters = Boolean(search || subject || centreId || statusFilter || yearFilter || scopusOnly);

  return (
    <PageContainer style={{ paddingTop: '24px', paddingBottom: '64px' }}>
      <div className="anveshan-repo-wrap">
        <AnveshanPublicPageHeader
          active="scholars"
          eyebrow="PUBLIC RESEARCH SCHOLARS DIRECTORY"
          title="University Research Scholars"
          hindiTag="शोधार्थी निर्देशिका"
          description="Public directory of approved university research scholars, research topics, supervisors, research status, and verified Scopus profiles."
          breadcrumbs={[
            { label: 'Home', to: '/' },
            { label: 'SHODHSETU', to: '/anveshan' },
            { label: 'Research Scholars' },
          ]}
        />

        {/* Supported Scholar Metrics */}
        <div className="anveshan-kpi-strip" aria-label="Research Scholars Statistics">
          <div className="phd-kpi-card">
            <div className="phd-kpi-label">Public Scholars</div>
            <div className="anveshan-kpi-hi">पंजीकृत शोधार्थी</div>
            <div className="phd-kpi-value">{scholars.length}</div>
          </div>
          <div className="phd-kpi-card phd-kpi-card--teal">
            <div className="phd-kpi-label">Active Research</div>
            <div className="anveshan-kpi-hi">प्रगतिशील शोध</div>
            <div className="phd-kpi-value">{stats.activeCount}</div>
          </div>
          <div className="phd-kpi-card phd-kpi-card--gold">
            <div className="phd-kpi-label">Awarded / Completed</div>
            <div className="anveshan-kpi-hi">उपाधि प्राप्त</div>
            <div className="phd-kpi-value">{stats.awardedCount}</div>
          </div>
          <div className="phd-kpi-card phd-kpi-card--success">
            <div className="phd-kpi-label">Scopus Verified</div>
            <div className="anveshan-kpi-hi">सत्यापित स्कोपस</div>
            <div className="phd-kpi-value">{stats.scopusCount}</div>
          </div>
        </div>

        {/* Unified Filter Container */}
        <Card className="anveshan-filter-card">
          <form onSubmit={handleSubmit}>
            <div className="anveshan-filter-grid">
              <div className="phd-field anveshan-filter-search">
                <label htmlFor="pub-sch-search">Search Research Scholar</label>
                <input
                  id="pub-sch-search"
                  className="phd-input"
                  value={searchInput}
                  onChange={(e) => setSearchInput(e.target.value)}
                  placeholder="Scholar name, research area, supervisor, Scopus ID..."
                />
              </div>
              <div className="phd-field">
                <label htmlFor="pub-sch-subject">Subject / Department</label>
                <select
                  id="pub-sch-subject"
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
                <label htmlFor="pub-sch-centre">Research Centre</label>
                <select
                  id="pub-sch-centre"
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
                <label htmlFor="pub-sch-status">Research Status</label>
                <select
                  id="pub-sch-status"
                  className="phd-select"
                  value={statusFilter}
                  onChange={(e) => setStatusFilter(e.target.value)}
                >
                  <option value="">All Statuses</option>
                  <option value="REGISTERED">Registered</option>
                  <option value="COURSEWORK">Coursework</option>
                  <option value="IN_PROGRESS">Research in Progress</option>
                  <option value="THESIS_SUBMITTED">Thesis Submitted</option>
                  <option value="AWARDED">Awarded</option>
                  <option value="COMPLETED">Completed</option>
                </select>
              </div>
              <div className="phd-field">
                <label htmlFor="pub-sch-year">Registration Year</label>
                <select
                  id="pub-sch-year"
                  className="phd-select"
                  value={yearFilter}
                  onChange={(e) => setYearFilter(e.target.value)}
                >
                  <option value="">All Years</option>
                  {years.map((yr) => (
                    <option key={yr} value={String(yr)}>
                      {yr}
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
              Loading public research scholars...
            </div>
          </Card>
        ) : scholars.length === 0 ? (
          <EmptyState
            title="No public scholar profiles found"
            description="Only research scholar profiles approved for public visibility appear here."
          />
        ) : (
          <>
            <div className="anveshan-cards-grid">
              {visibleScholars.map((sc) => (
                <PublicScholarCardView key={sc.id} scholar={sc} />
              ))}
            </div>
            <AnveshanPaginationBar
              page={safePage}
              totalPages={totalPages}
              totalItems={scholars.length}
              itemLabel="scholars"
              onPageChange={setPage}
            />
          </>
        )}
      </div>
    </PageContainer>
  );
};
