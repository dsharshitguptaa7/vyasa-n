import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import { Badge, Button, Card, EmptyState, PageContainer, TableCard } from '@vyasa/ui';
import { CENTRE_TYPE_LABELS } from '../components/AnveshanDirectoryModals';
import {
  AnveshanInlineSearchResults,
  type SearchEntityType,
} from '../components/AnveshanInlineSearchResults';
import {
  PublicPublicationsList,
  PublicScholarCardView,
  PublicSupervisorCardView,
} from '../components/AnveshanPublicCards';
import { anveshanService } from '../services/anveshanService';
import { PublicAnveshanRepository } from '../types/publicRepository';
import '../../sama-veda/phd/components/phdTracking.css';
import './anveshanPublicRepository.css';

type SectionId =
  | 'all'
  | 'overview'
  | 'supervisors'
  | 'scholars'
  | 'centres'
  | 'publications'
  | 'scopus-profiles'
  | 'highlights';

export const AnveshanPublicRepositoryPage: React.FC = () => {
  const [searchInput, setSearchInput] = useState('');
  const [search, setSearch] = useState('');
  const [subject, setSubject] = useState('');
  const [centreId, setCentreId] = useState('');
  const [campus, setCampus] = useState('');
  const [pubYear, setPubYear] = useState('');
  const [scopusVerifiedOnly, setScopusVerifiedOnly] = useState(false);
  const [entityType, setEntityType] = useState<SearchEntityType>('ALL');
  const [showAdvancedFilters, setShowAdvancedFilters] = useState(false);
  const [activeSection, setActiveSection] = useState<SectionId>('all');
  const [data, setData] = useState<PublicAnveshanRepository | null>(null);
  const [loading, setLoading] = useState(true);
  const [errMsg, setErrMsg] = useState<string | null>(null);
  const requestSeqRef = useRef(0);

  const loadRepository = useCallback(async () => {
    const reqSeq = ++requestSeqRef.current;
    setLoading(true);
    setErrMsg(null);
    try {
      const res = await anveshanService.getPublicRepository({
        search: search || undefined,
        subject: subject || undefined,
        research_centre_id: centreId || undefined,
        campus: campus || undefined,
        year: pubYear ? Number(pubYear) : undefined,
        scopus_verified_only: scopusVerifiedOnly || undefined,
      });
      if (reqSeq !== requestSeqRef.current) return;
      setData(res);
    } catch (err: any) {
      if (reqSeq !== requestSeqRef.current) return;
      setErrMsg(
        err?.response?.data?.message || err?.message || 'Unable to load SHODHSETU public repository.'
      );
    } finally {
      if (reqSeq === requestSeqRef.current) {
        setLoading(false);
      }
    }
  }, [search, subject, centreId, campus, pubYear, scopusVerifiedOnly]);

  useEffect(() => {
    void loadRepository();
  }, [loadRepository]);

  // Debounced live search so typing updates inline results without duplicate requests
  useEffect(() => {
    const trimmed = searchInput.trim();
    if (trimmed === search) return;
    const timer = window.setTimeout(() => {
      setSearch(trimmed);
    }, 300);
    return () => window.clearTimeout(timer);
  }, [searchInput, search]);

  const hasFilters = Boolean(
    search ||
      subject ||
      centreId ||
      campus ||
      pubYear ||
      scopusVerifiedOnly ||
      entityType !== 'ALL'
  );

  const handleApplySearch = (e: React.FormEvent) => {
    e.preventDefault();
    setSearch(searchInput.trim());
  };

  const resetFilters = () => {
    setSearchInput('');
    setSearch('');
    setSubject('');
    setCentreId('');
    setCampus('');
    setPubYear('');
    setScopusVerifiedOnly(false);
    setEntityType('ALL');
  };

  const totalPublicationsCount =
    (data?.overview.published_samiksha_count ?? 0) +
    (data?.overview.verified_scopus_publications_count ?? 0);

  const totalResearchersCount =
    (data?.overview.public_supervisors_count ?? 0) +
    (data?.overview.public_faculty_researchers_count ?? data?.faculty_researchers?.length ?? 0);

  const sectionsIndex = useMemo(
    () => [
      { id: 'overview' as const, label: '1. Research Overview', hi: 'अवलोकन' },
      { id: 'supervisors' as const, label: '2. Researchers Directory', hi: 'शोध निर्देशिका' },
      { id: 'scholars' as const, label: '3. Research Scholars', hi: 'शोधार्थी' },
      { id: 'centres' as const, label: '4. Research Centres', hi: 'शोध केंद्र' },
      { id: 'publications' as const, label: '5. Publications Repository', hi: 'प्रकाशन संग्रह' },
      { id: 'scopus-profiles' as const, label: '6. Scopus Research Profiles', hi: 'स्कोपस प्रोफ़ाइल' },
      { id: 'highlights' as const, label: '7. Research Highlights', hi: 'शोध झलकियाँ' },
    ],
    []
  );

  const showSection = (id: Exclude<SectionId, 'all'>) =>
    activeSection === 'all' || activeSection === id;

  const focusCollection = (id: SectionId, anchorId?: string) => {
    setActiveSection(id);
    if (anchorId && typeof document !== 'undefined') {
      window.setTimeout(() => {
        document.getElementById(anchorId)?.scrollIntoView({ behavior: 'smooth', block: 'start' });
      }, 40);
    }
  };

  return (
    <PageContainer style={{ paddingTop: '24px', paddingBottom: '64px' }}>
      <div className="anveshan-repo-wrap">
        {/* A. Unified SHODHSETU Repository Navigation */}
        <nav className="anveshan-context-bar" aria-label="SHODHSETU Repository Navigation">
          <div className="anveshan-context-nav">
            <Link
              to="/anveshan"
              className="anveshan-context-link anveshan-context-link--active"
              aria-current="page"
            >
              SHODHSETU Repository
            </Link>
            <Link to="/anveshan/supervisors" className="anveshan-context-link">
              Public Supervisor Directory
            </Link>
            <Link to="/anveshan/scholars" className="anveshan-context-link">
              Public Research Scholars
            </Link>
            <Link to="/anveshan/researchers" className="anveshan-context-link">
              Verified Scopus Profiles
            </Link>
            <a
              href="#publications"
              className="anveshan-context-link"
              onClick={() => setActiveSection('all')}
            >
              Publications
            </a>
          </div>

          <Link to="/" className="anveshan-back-link">
            &larr; Back to VYASAᴺ
          </Link>
        </nav>

        {/* B & C. Institutional Hero + Unified Research Discovery */}
        <header className="anveshan-central-hero" aria-label="शोधसेतु केंद्रीय शोध भंडार">
          <div className="anveshan-hero-inner">
            <div className="anveshan-hero-top">
              <div>
                <div className="anveshan-eyebrow-pill">
                  <span>ऋग्वेद · प्रथम स्तंभ</span>
                  <span aria-hidden="true">|</span>
                  <span>RIG VEDA · FIRST PILLAR OF RESEARCH GOVERNANCE</span>
                </div>

                <div className="anveshan-brand-lockup">
                  <h1 className="anveshan-brand-hindi">शोधसेतु</h1>
                  <span className="anveshan-brand-badge">केंद्रीय शोध एवं ज्ञान संग्रहालय</span>
                </div>

                <p className="anveshan-brand-title-en">
                  {data?.overview.title || 'SHODHSETU — Research & Knowledge Creation'}
                </p>

                <p className="anveshan-brand-institution">
                  Central Research Repository of CSJMU, Kanpur · छत्रपति शाहू जी महाराज विश्वविद्यालय, कानपुर
                </p>

                <p className="anveshan-brand-desc">
                  {data?.overview.subtitle ||
                    'Unified institutional knowledge repository showcasing verified university researchers, Ph.D. research scholars, active research centres, Scopus bibliometric profiles, and published academic works.'}
                </p>
              </div>
            </div>

            {/* Integrated Discovery & Search Interface */}
            <div className="anveshan-hero-search-box">
              <form onSubmit={handleApplySearch}>
                <div className="anveshan-hero-search-row">
                  <div className="anveshan-hero-search-input-wrap">
                    <label htmlFor="anveshan-repo-search">Search SHODHSETU Repository</label>
                    <input
                      id="anveshan-repo-search"
                      className="phd-input"
                      value={searchInput}
                      onChange={(e) => setSearchInput(e.target.value)}
                      placeholder="Search researcher, scholar, research topic, publication title, department, or Scopus ID..."
                    />
                  </div>
                  <div className="anveshan-hero-search-actions">
                    <Button type="submit" size="sm" variant="primary">
                      Search
                    </Button>
                    <Button
                      type="button"
                      size="sm"
                      variant="outline"
                      aria-expanded={showAdvancedFilters}
                      onClick={() => setShowAdvancedFilters((prev) => !prev)}
                    >
                      {showAdvancedFilters ? 'Hide Filters' : 'Advanced Filters'}
                    </Button>
                    {hasFilters && (
                      <Button type="button" size="sm" variant="outline" onClick={resetFilters}>
                        Reset
                      </Button>
                    )}
                  </div>
                </div>

                {showAdvancedFilters && (
                  <div className="anveshan-adv-filters">
                    <div className="phd-field">
                      <label htmlFor="anveshan-repo-entity-type">Entity Type</label>
                      <select
                        id="anveshan-repo-entity-type"
                        className="phd-select"
                        value={entityType}
                        onChange={(e) => setEntityType(e.target.value as SearchEntityType)}
                      >
                        <option value="ALL">All Categories</option>
                        <option value="RESEARCHER">Researchers (Scopus)</option>
                        <option value="SUPERVISOR">Supervisors</option>
                        <option value="SCHOLAR">Research Scholars</option>
                        <option value="PUBLICATION">Publications</option>
                      </select>
                    </div>
                    <div className="phd-field">
                      <label htmlFor="anveshan-repo-subject">Department / Subject</label>
                      <select
                        id="anveshan-repo-subject"
                        className="phd-select"
                        value={subject}
                        onChange={(e) => setSubject(e.target.value)}
                      >
                        <option value="">All Departments / Subjects</option>
                        {(data?.available_subjects || []).map((s) => (
                          <option key={s} value={s}>
                            {s}
                          </option>
                        ))}
                      </select>
                    </div>
                    <div className="phd-field">
                      <label htmlFor="anveshan-repo-centre">Research Centre</label>
                      <select
                        id="anveshan-repo-centre"
                        className="phd-select"
                        value={centreId}
                        onChange={(e) => setCentreId(e.target.value)}
                      >
                        <option value="">All Research Centres</option>
                        {(data?.research_centres || []).map((c) => (
                          <option key={c.id} value={c.id}>
                            {c.name}
                          </option>
                        ))}
                      </select>
                    </div>
                    <div className="phd-field">
                      <label htmlFor="anveshan-repo-campus">Campus / College</label>
                      <select
                        id="anveshan-repo-campus"
                        className="phd-select"
                        value={campus}
                        onChange={(e) => setCampus(e.target.value)}
                      >
                        <option value="">All Campuses</option>
                        {(data?.available_campuses || []).map((c) => (
                          <option key={c} value={c}>
                            {c}
                          </option>
                        ))}
                      </select>
                    </div>
                    <div className="phd-field">
                      <label htmlFor="anveshan-repo-year">Publication Year</label>
                      <select
                        id="anveshan-repo-year"
                        className="phd-select"
                        value={pubYear}
                        onChange={(e) => setPubYear(e.target.value)}
                      >
                        <option value="">All Years</option>
                        {(data?.available_years || []).map((y) => (
                          <option key={y} value={String(y)}>
                            {y}
                          </option>
                        ))}
                      </select>
                    </div>
                    <div className="phd-field">
                      <label htmlFor="anveshan-repo-scopus-only">Scopus Verification</label>
                      <select
                        id="anveshan-repo-scopus-only"
                        className="phd-select"
                        value={scopusVerifiedOnly ? 'VERIFIED' : 'ALL'}
                        onChange={(e) => setScopusVerifiedOnly(e.target.value === 'VERIFIED')}
                      >
                        <option value="ALL">All Public Records</option>
                        <option value="VERIFIED">Scopus Verified Only</option>
                      </select>
                    </div>
                  </div>
                )}
              </form>
            </div>
          </div>
        </header>

        {/* Inline Search Results directly below the search box */}
        {hasFilters && (
          <AnveshanInlineSearchResults
            query={search}
            entityType={entityType}
            onChangeEntityType={setEntityType}
            data={data}
            loading={loading}
            errorMessage={errMsg}
            onReset={resetFilters}
            onOpenPublicationsSection={() => focusCollection('all', 'publications')}
          />
        )}

        {/* Repository Section Focus Navigator */}
        <div className="anveshan-section-nav" role="navigation" aria-label="Repository Collections">
          <button
            type="button"
            onClick={() => setActiveSection('all')}
            className={`anveshan-section-pill ${
              activeSection === 'all' ? 'anveshan-section-pill--active' : ''
            }`}
          >
            <span>सम्पूर्ण संग्रह · All Collections (7)</span>
          </button>
          {sectionsIndex.map((sec) => (
            <button
              key={sec.id}
              type="button"
              onClick={() => setActiveSection(sec.id)}
              className={`anveshan-section-pill ${
                activeSection === sec.id ? 'anveshan-section-pill--active' : ''
              }`}
            >
              <span>{sec.hi}</span>
              <span aria-hidden="true">·</span>
              <span>{sec.label}</span>
            </button>
          ))}
        </div>

        {errMsg && (
          <div className="phd-banner-error" role="alert">
            {errMsg}
          </div>
        )}

        {loading && !data ? (
          <Card>
            <div style={{ padding: '2.25rem', textAlign: 'center', color: '#475569' }}>
              शोधसेतु केंद्रीय शोध भंडार लोड हो रहा है... (Loading SHODHSETU Central Research Repository...)
            </div>
          </Card>
        ) : (
          <>
            {/* D. Research at a Glance */}
            {showSection('overview') && (
              <section id="overview" aria-label="Research at a Glance">
                <div className="anveshan-section-header">
                  <div>
                    <div className="anveshan-section-title-group">
                      <h2 className="anveshan-section-title">Research at a Glance</h2>
                      <span className="anveshan-section-hi">शोध अवलोकन</span>
                    </div>
                    <p className="anveshan-section-sub">
                      Live verified institutional metrics from the CSJMU SHODHSETU repository
                    </p>
                  </div>
                </div>

                <div className="anveshan-kpi-strip">
                  <div className="phd-kpi-card">
                    <div className="phd-kpi-label">Publications</div>
                    <div className="anveshan-kpi-hi">प्रकाशित शोध कार्य</div>
                    <div className="phd-kpi-value">{totalPublicationsCount}</div>
                  </div>
                  <div className="phd-kpi-card phd-kpi-card--gold">
                    <div className="phd-kpi-label">Supervisors</div>
                    <div className="anveshan-kpi-hi">शोध पर्यवेक्षक</div>
                    <div className="phd-kpi-value">
                      {data?.overview.public_supervisors_count ?? 0}
                    </div>
                  </div>
                  <div className="phd-kpi-card phd-kpi-card--gold">
                    <div className="phd-kpi-label">Faculty Researchers</div>
                    <div className="anveshan-kpi-hi">संकाय शोधकर्ता</div>
                    <div className="phd-kpi-value">
                      {data?.overview.public_faculty_researchers_count ??
                        data?.faculty_researchers?.length ??
                        0}
                    </div>
                  </div>
                  <div className="phd-kpi-card phd-kpi-card--teal">
                    <div className="phd-kpi-label">Research Scholars</div>
                    <div className="anveshan-kpi-hi">पंजीकृत शोधार्थी</div>
                    <div className="phd-kpi-value">
                      {data?.overview.public_scholars_count ?? 0}
                    </div>
                  </div>
                  <div className="phd-kpi-card">
                    <div className="phd-kpi-label">Research Centres</div>
                    <div className="anveshan-kpi-hi">सक्रिय शोध केंद्र</div>
                    <div className="phd-kpi-value">
                      {data?.overview.active_centres_count ?? 0}
                    </div>
                  </div>
                  <div className="phd-kpi-card phd-kpi-card--success">
                    <div className="phd-kpi-label">Scopus Profiles</div>
                    <div className="anveshan-kpi-hi">सत्यापित स्कोपस</div>
                    <div className="phd-kpi-value">
                      {data?.overview.verified_scopus_profiles_count ?? 0}
                    </div>
                  </div>
                  <div className="phd-kpi-card phd-kpi-card--teal">
                    <div className="phd-kpi-label">Highlights</div>
                    <div className="anveshan-kpi-hi">प्रमुख उपलब्धियाँ</div>
                    <div className="phd-kpi-value">{data?.overview.highlights_count ?? 0}</div>
                  </div>
                </div>
              </section>
            )}

            {/* E. Quick Navigation Cards */}
            {activeSection === 'all' && (
              <section aria-label="Quick Repository Navigation">
                <div className="anveshan-quick-nav-grid">
                  <Link to="/anveshan/supervisors" className="anveshan-quick-card">
                    <div>
                      <div className="anveshan-quick-card-top">
                        <span className="anveshan-quick-card-title">Researchers Directory</span>
                        <span className="anveshan-quick-card-count">{totalResearchersCount}</span>
                      </div>
                      <p className="anveshan-quick-card-desc">
                        Explore verified Ph.D. supervisors, faculty researchers, and academic profiles.
                      </p>
                    </div>
                    <span className="anveshan-quick-card-cta">Open Directory &rarr;</span>
                  </Link>

                  <Link to="/anveshan/scholars" className="anveshan-quick-card anveshan-quick-card--gold">
                    <div>
                      <div className="anveshan-quick-card-top">
                        <span className="anveshan-quick-card-title">Research Scholars</span>
                        <span className="anveshan-quick-card-count">
                          {data?.overview.public_scholars_count ?? 0}
                        </span>
                      </div>
                      <p className="anveshan-quick-card-desc">
                        Browse doctoral scholars, research topics, supervisors, and registration status.
                      </p>
                    </div>
                    <span className="anveshan-quick-card-cta">Browse Scholars &rarr;</span>
                  </Link>

                  <a
                    href="#publications"
                    onClick={(e) => {
                      e.preventDefault();
                      focusCollection('all', 'publications');
                    }}
                    className="anveshan-quick-card"
                  >
                    <div>
                      <div className="anveshan-quick-card-top">
                        <span className="anveshan-quick-card-title">Publication Repository</span>
                        <span className="anveshan-quick-card-count">
                          {data?.publications.length ?? 0}
                        </span>
                      </div>
                      <p className="anveshan-quick-card-desc">
                        Search institutional SAMIKSHA works and verified Scopus journal publications.
                      </p>
                    </div>
                    <span className="anveshan-quick-card-cta">Explore Publications &rarr;</span>
                  </a>

                  <a
                    href="#centres"
                    onClick={(e) => {
                      e.preventDefault();
                      focusCollection('all', 'centres');
                    }}
                    className="anveshan-quick-card anveshan-quick-card--gold"
                  >
                    <div>
                      <div className="anveshan-quick-card-top">
                        <span className="anveshan-quick-card-title">Research Centres &amp; Areas</span>
                        <span className="anveshan-quick-card-count">
                          {data?.research_centres.length ?? 0}
                        </span>
                      </div>
                      <p className="anveshan-quick-card-desc">
                        View university departments, centres, and active subject domains.
                      </p>
                    </div>
                    <span className="anveshan-quick-card-cta">View Centres &rarr;</span>
                  </a>
                </div>
              </section>
            )}

            {/* F. Featured Researchers (2. Researchers Directory) */}
            {showSection('supervisors') && (
              <section id="supervisors" aria-label="Researchers Directory">
                <div className="anveshan-section-header">
                  <div>
                    <div className="anveshan-section-title-group">
                      <h2 className="anveshan-section-title">
                        2. Researchers Directory ({data?.supervisors.length ?? 0})
                      </h2>
                      <span className="anveshan-section-hi">शोध पर्यवेक्षक एवं संकाय निर्देशिका</span>
                    </div>
                    <p className="anveshan-section-sub">
                      Approved university Ph.D. research supervisors with verified academic details.
                    </p>
                  </div>
                  <Link to="/anveshan/supervisors">
                    <Button variant="outline" size="sm">
                      Browse All Public Supervisors &rarr;
                    </Button>
                  </Link>
                </div>

                {data?.supervisors.length ? (
                  <div className="anveshan-cards-grid">
                    {data.supervisors.slice(0, 6).map((sup) => (
                      <PublicSupervisorCardView key={sup.id} supervisor={sup} />
                    ))}
                  </div>
                ) : (
                  <EmptyState
                    title="No public supervisor profiles matched"
                    description="Only manager-approved supervisor profiles are shown in the public directory."
                  />
                )}

                {data?.faculty_researchers && data.faculty_researchers.length > 0 && (
                  <div style={{ marginTop: '1.25rem' }}>
                    <h3 style={{ margin: '0 0 0.65rem', fontSize: '1.05rem', color: '#0f2b48' }}>
                      संकाय शोधकर्ता · Public Faculty Researchers ({data.faculty_researchers.length})
                    </h3>
                    <div className="anveshan-cards-grid">
                      {data.faculty_researchers.slice(0, 6).map((fac) => (
                        <PublicSupervisorCardView key={fac.id} supervisor={fac} />
                      ))}
                    </div>
                  </div>
                )}
              </section>
            )}

            {/* G. Research Scholars Directory */}
            {showSection('scholars') && (
              <section id="scholars" aria-label="Research Scholars Directory">
                <div className="anveshan-section-header">
                  <div>
                    <div className="anveshan-section-title-group">
                      <h2 className="anveshan-section-title">
                        3. Research Scholars Directory ({data?.scholars.length ?? 0})
                      </h2>
                      <span className="anveshan-section-hi">शोधार्थी निर्देशिका</span>
                    </div>
                    <p className="anveshan-section-sub">
                      Approved university research scholars, research topics, supervisors, and status.
                    </p>
                  </div>
                  <Link to="/anveshan/scholars">
                    <Button variant="outline" size="sm">
                      Browse All Public Scholars &rarr;
                    </Button>
                  </Link>
                </div>

                {data?.scholars.length ? (
                  <div className="anveshan-cards-grid">
                    {data.scholars.slice(0, 6).map((sc) => (
                      <PublicScholarCardView key={sc.id} scholar={sc} />
                    ))}
                  </div>
                ) : (
                  <EmptyState
                    title="No public scholar profiles matched"
                    description="Only manager-approved research scholar profiles are published publicly."
                  />
                )}
              </section>
            )}

            {/* 4. Research Centres */}
            {showSection('centres') && (
              <section id="centres" aria-label="Research Centres">
                <TableCard
                  title={`4. Research Centres (${data?.research_centres.length ?? 0})`}
                  subtitle="शोध केंद्र · Active university research centres participating in SHODHSETU research governance"
                  loading={loading}
                  isEmpty={!loading && !(data?.research_centres.length)}
                  emptyTitle="No active research centres"
                  emptyDescription="No active research centres are currently listed."
                >
                  <div className="phd-table-scroll">
                    <table className="phd-table">
                      <thead>
                        <tr>
                          <th>Research Centre</th>
                          <th>Type</th>
                          <th>Campus / Location</th>
                          <th>Public Supervisors</th>
                          <th>Public Scholars</th>
                        </tr>
                      </thead>
                      <tbody>
                        {(data?.research_centres || []).map((centre) => (
                          <tr key={centre.id}>
                            <td style={{ fontWeight: 600, color: '#0f2b48' }}>{centre.name}</td>
                            <td>
                              {(CENTRE_TYPE_LABELS as Record<string, string>)[centre.centre_type] ||
                                centre.centre_type}
                            </td>
                            <td>{centre.city_or_campus || '—'}</td>
                            <td>{centre.public_supervisors_count}</td>
                            <td>{centre.public_scholars_count}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </TableCard>
              </section>
            )}

            {/* H. Central Research Repository (5. Publications Repository) */}
            {showSection('publications') && (
              <section id="publications" aria-label="Publications Repository">
                <TableCard
                  title={`5. Publications Repository (${data?.publications.length ?? 0})`}
                  subtitle="प्रकाशन संग्रह · Published SAMIKSHA institutional works alongside verified Scopus (Elsevier) publications"
                  loading={loading}
                  isEmpty={false}
                >
                  <PublicPublicationsList publications={data?.publications || []} pageSize={10} />
                </TableCard>
              </section>
            )}

            {/* 6. Scopus Research Profiles */}
            {showSection('scopus-profiles') && (
              <section id="scopus-profiles" aria-label="Scopus Research Profiles">
                <TableCard
                  title={`6. Scopus Research Profiles (${data?.scopus_profiles.length ?? 0})`}
                  subtitle="स्कोपस शोध प्रोफ़ाइल · Verified researcher bibliometric summaries • Source: Scopus (Elsevier)"
                  loading={loading}
                  isEmpty={!loading && !(data?.scopus_profiles.length)}
                  emptyTitle="No verified Scopus profiles published"
                  emptyDescription="Researcher Scopus IDs appear here only after SHODHSETU Manager verification."
                  headerActions={
                    <Link to="/anveshan/researchers">
                      <Button variant="outline" size="sm">
                        Open Scopus Profiles &rarr;
                      </Button>
                    </Link>
                  }
                >
                  <div className="phd-table-scroll">
                    <table className="phd-table">
                      <thead>
                        <tr>
                          <th>Researcher</th>
                          <th>Scopus Author ID</th>
                          <th>Publications</th>
                          <th>Citations</th>
                          <th>h-index</th>
                        </tr>
                      </thead>
                      <tbody>
                        {(data?.scopus_profiles || []).map((prof) => (
                          <tr key={prof.scholar_id}>
                            <td>
                              <Link
                                to={`/anveshan/researchers/${prof.scholar_id}`}
                                className="phd-link-btn"
                                style={{ fontWeight: 600 }}
                              >
                                {prof.full_name}
                              </Link>
                              <div style={{ fontSize: '0.76rem', color: '#64748b' }}>
                                {prof.research_centre_name ||
                                  prof.department ||
                                  prof.subject_name ||
                                  'University Researcher'}
                              </div>
                            </td>
                            <td>
                              <Badge variant="success" size="sm">
                                {prof.scopus_author_id}
                              </Badge>
                            </td>
                            <td>{prof.total_publications ?? 'N/A'}</td>
                            <td>{prof.total_citations ?? 'N/A'}</td>
                            <td>{prof.h_index ?? 'N/A'}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </TableCard>
              </section>
            )}

            {/* I. Research Highlights */}
            {showSection('highlights') && (
              <section id="highlights" aria-label="Research Highlights">
                <div className="anveshan-section-header">
                  <div>
                    <div className="anveshan-section-title-group">
                      <h2 className="anveshan-section-title">
                        7. Research Highlights ({data?.highlights.length ?? 0})
                      </h2>
                      <span className="anveshan-section-hi">प्रमुख शोध उपलब्धियाँ</span>
                    </div>
                    <p className="anveshan-section-sub">
                      Featured SAMIKSHA spotlights and approved supervisor &amp; scholar research achievements.
                    </p>
                  </div>
                </div>

                {data?.highlights.length ? (
                  <div className="anveshan-cards-grid">
                    {data.highlights.map((hl) => (
                      <Card key={hl.id}>
                        <div style={{ display: 'flex', flexDirection: 'column', gap: '0.5rem' }}>
                          <div
                            style={{
                              display: 'flex',
                              justifyContent: 'space-between',
                              alignItems: 'center',
                              gap: '0.5rem',
                            }}
                          >
                            <Badge variant="info" size="sm">
                              {hl.source_label}
                            </Badge>
                          </div>
                          <strong style={{ color: '#0f2b48', fontSize: '1rem' }}>{hl.title}</strong>
                          <p style={{ margin: 0, fontSize: '0.84rem', color: '#334155', lineHeight: 1.5 }}>
                            {hl.summary}
                          </p>
                          {hl.researcher_name && hl.researcher_url && (
                            <Link to={hl.researcher_url} style={{ fontSize: '0.8rem', color: '#1d4ed8' }}>
                              View {hl.researcher_name} &rarr;
                            </Link>
                          )}
                        </div>
                      </Card>
                    ))}
                  </div>
                ) : (
                  <EmptyState
                    title="No research highlights published yet"
                    description="Approved research highlights and SAMIKSHA spotlights appear here once published."
                  />
                )}
              </section>
            )}
          </>
        )}
      </div>
    </PageContainer>
  );
};
