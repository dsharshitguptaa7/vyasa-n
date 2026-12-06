import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { Link, useParams, useSearchParams } from 'react-router-dom';
import { Badge, Button, Card, EmptyState, PageContainer, TableCard } from '@vyasa/ui';
import { AnveshanScopusCitationAnalytics } from '../components/AnveshanScopusCitationAnalytics';
import {
  AnveshanPublicProfileWorkspace,
  ProfileWorkspaceSectionItem,
} from '../components/AnveshanPublicProfileWorkspace';
import { AnveshanPublicSupervisorPortfolioView } from './AnveshanPublicSupervisorProfilePage';
import {
  AnveshanPaginationBar,
  AnveshanPublicPageHeader,
  PublicPublicationsList,
  PublicScopusMetricsPanel,
} from '../components/AnveshanPublicCards';
import { anveshanService } from '../services/anveshanService';
import {
  PublicAssociatedPublication,
  PublicSupervisorProfile,
} from '../types/publicRepository';
import { SCHOLAR_STATUS_LABELS } from '../types/scholars';
import { PublicResearcherProfile, PublicResearcherSummary } from '../types/scopus';
import '../../sama-veda/phd/components/phdTracking.css';
import './anveshanPublicRepository.css';

type ResearcherDetailSectionId =
  | 'overview'
  | 'identifiers'
  | 'research'
  | 'publications'
  | 'trends'
  | 'supervision';

const PAGE_SIZE = 15;

export const AnveshanPublicResearchersPage: React.FC = () => {
  const { scholarId } = useParams<{ scholarId?: string }>();
  const [searchParams, setSearchParams] = useSearchParams();
  const [searchInput, setSearchInput] = useState('');
  const [debouncedSearch, setDebouncedSearch] = useState('');
  const [subjectFilter, setSubjectFilter] = useState('');
  const [page, setPage] = useState(1);
  const [list, setList] = useState<PublicResearcherSummary[]>([]);
  const [profile, setProfile] = useState<PublicResearcherProfile | null>(null);
  const [canonicalSupervisor, setCanonicalSupervisor] = useState<PublicSupervisorProfile | null>(
    null
  );
  const [loading, setLoading] = useState(true);
  const [errMsg, setErrMsg] = useState<string | null>(null);
  const [isMobileView, setIsMobileView] = useState<boolean>(() =>
    typeof window !== 'undefined' && typeof window.matchMedia === 'function'
      ? window.matchMedia('(max-width: 768px)').matches
      : false
  );

  useEffect(() => {
    if (typeof window === 'undefined' || typeof window.matchMedia !== 'function') return;
    const mq = window.matchMedia('(max-width: 768px)');
    const onChange = (e: MediaQueryListEvent) => setIsMobileView(e.matches);
    mq.addEventListener('change', onChange);
    return () => mq.removeEventListener('change', onChange);
  }, []);

  useEffect(() => {
    const timer = window.setTimeout(() => {
      setDebouncedSearch(searchInput.trim());
    }, 250);
    return () => window.clearTimeout(timer);
  }, [searchInput]);

  const loadData = useCallback(async () => {
    setLoading(true);
    setErrMsg(null);
    try {
      if (scholarId) {
        const res = await anveshanService.getPublicResearcherProfile(scholarId);
        setProfile(res);
        if (res?.supervisor_id && typeof anveshanService.getPublicSupervisorProfile === 'function') {
          try {
            const supProf = await anveshanService.getPublicSupervisorProfile(res.supervisor_id);
            setCanonicalSupervisor(supProf);
          } catch {
            setCanonicalSupervisor(null);
          }
        } else {
          setCanonicalSupervisor(null);
        }
      } else {
        const res = await anveshanService.listPublicResearchers({
          search: debouncedSearch || undefined,
          subject: subjectFilter || undefined,
        });
        setList(res);
        setPage(1);
        setProfile(null);
        setCanonicalSupervisor(null);
      }
    } catch (err: any) {
      setErrMsg(
        err?.response?.data?.message || err?.message || 'Unable to load public researcher records.'
      );
    } finally {
      setLoading(false);
    }
  }, [scholarId, debouncedSearch, subjectFilter]);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  const subjects = useMemo(
    () =>
      Array.from(
        new Set(list.map((r) => r.subject_name || r.department).filter(Boolean) as string[])
      ).sort(),
    [list]
  );

  const stats = useMemo(() => {
    const totalPubs = list.reduce((sum, r) => sum + (r.total_publications || 0), 0);
    const totalCitations = list.reduce((sum, r) => sum + (r.total_citations || 0), 0);
    const availableHIndices = list
      .map((r) => r.h_index)
      .filter((val): val is number => val !== null && val !== undefined);
    const maxH = availableHIndices.length > 0 ? Math.max(...availableHIndices) : null;
    return { totalPubs, totalCitations, maxH };
  }, [list]);

  const totalPages = Math.max(1, Math.ceil(list.length / PAGE_SIZE));
  const safePage = Math.min(page, totalPages);
  const visibleList = list.slice((safePage - 1) * PAGE_SIZE, safePage * PAGE_SIZE);

  const detailSections = useMemo<ProfileWorkspaceSectionItem<ResearcherDetailSectionId>[]>(() => {
    if (!profile) return [];
    const pubCount = profile.publications.length;
    const trendCount = profile.yearly_trends.length;
    return [
      {
        id: 'overview',
        label: 'Overview',
        icon: 'overview',
        description: 'Verified academic role, institutional affiliation, and recent Scopus output.',
        available: true,
      },
      {
        id: 'identifiers',
        label: 'Research Identifiers',
        icon: 'identifiers',
        description: 'Verified Scopus Author ID, citation totals, and H-Index metrics.',
        available: Boolean(profile.scopus_author_id),
      },
      {
        id: 'research',
        label: 'Research Areas',
        icon: 'research',
        description: 'Approved research area and domain specializations.',
        available: Boolean(profile.research_area),
      },
      {
        id: 'publications',
        label: 'Publications',
        icon: 'publications',
        count: pubCount,
        description: 'Synchronized Scopus publications with citation counts and co-authors.',
        available: pubCount > 0,
      },
      {
        id: 'trends',
        label: 'Yearly Trends',
        icon: 'trends',
        count: trendCount,
        description: 'Year-wise Scopus publication and citation trajectory.',
        available: trendCount > 0,
      },
      {
        id: 'supervision',
        label: 'Supervision',
        icon: 'supervision',
        description: 'Institutional research supervisor association.',
        available: Boolean(profile.supervisor_name),
      },
    ];
  }, [profile]);

  const requestedDetailSection = (searchParams.get('section') || 'overview') as ResearcherDetailSectionId;
  const detailSection: ResearcherDetailSectionId = detailSections.some(
    (s) => s.id === requestedDetailSection
  )
    ? requestedDetailSection
    : 'overview';

  const selectDetailSection = (sec: ResearcherDetailSectionId) => {
    const next = new URLSearchParams(searchParams);
    next.set('section', sec);
    setSearchParams(next);
  };

  const mappedPublications = useMemo<PublicAssociatedPublication[]>(() => {
    if (!profile) return [];
    return profile.publications.map((pub) => ({
      id: pub.id,
      source: 'SCOPUS',
      title: pub.title,
      source_title: pub.source_title,
      year: pub.publication_year,
      doi: pub.doi,
      external_url: pub.scopus_link_url,
      category: pub.document_type,
      cited_by_count: pub.cited_by_count,
      authors_display: pub.co_authors
        .map((a) => a.authname || `${a.given_name || ''} ${a.surname || ''}`.trim())
        .filter(Boolean)
        .join(', '),
      attribution: profile.attribution,
    }));
  }, [profile]);

  if (scholarId) {
    if (canonicalSupervisor) {
      return (
        <AnveshanPublicSupervisorPortfolioView
          profile={canonicalSupervisor}
          loading={loading}
          errMsg={errMsg}
          onReload={loadData}
          idOrSlug={canonicalSupervisor.slug || canonicalSupervisor.id}
          activeNav="researchers"
          profileType="researcher"
          eyebrow="Academic Researcher Portfolio"
          bannerTitle="Academic Researcher Profile"
          hindiTag="सत्यापित स्कोपस प्रोफ़ाइल"
          bannerDescription="Verified academic and Scopus research portfolio. Personal contact and internal records are excluded."
          breadcrumbs={[
            { label: 'Home', to: '/' },
            { label: 'SHODHSETU', to: '/anveshan' },
            { label: 'Verified Scopus Profiles', to: '/anveshan/researchers' },
            { label: canonicalSupervisor.full_name || 'Researcher Profile' },
          ]}
          allowSelfUpdate={false}
          sidebarTestId="researcher-profile-nav"
        />
      );
    }

    return (
      <AnveshanPublicProfileWorkspace
        profileType="researcher"
        activeNav="researchers"
        eyebrow="Academic Researcher Portfolio"
        bannerTitle="Academic Researcher Profile"
        hindiTag="सत्यापित स्कोपस प्रोफ़ाइल"
        bannerDescription="Verified academic and Scopus research summary. Personal contact and internal records are excluded."
        breadcrumbs={[
          { label: 'Home', to: '/' },
          { label: 'SHODHSETU', to: '/anveshan' },
          { label: 'Verified Scopus Profiles', to: '/anveshan/researchers' },
          { label: profile?.full_name || 'Researcher Profile' },
        ]}
        loading={loading}
        loadingMessage="Loading verified profile..."
        errorMessage={errMsg}
        hasProfile={Boolean(profile)}
        emptyTitle="Public profile unavailable"
        emptyDescription="This researcher does not currently have a verified public Scopus profile."
        identity={
          profile
            ? {
                fullName: profile.full_name,
                roleLine:
                  profile.directory_role === 'SCHOLAR_AND_SUPERVISOR'
                    ? 'Supervisor & Research Scholar'
                    : profile.directory_role === 'SUPERVISOR'
                      ? profile.designation || 'Research Supervisor'
                      : SCHOLAR_STATUS_LABELS[profile.research_status] || profile.research_status,
                affiliationLine: `${profile.department || profile.subject_name || 'University Researcher'}${
                  profile.research_centre_name ? ` • ${profile.research_centre_name}` : ''
                }${profile.campus_or_college ? ` • ${profile.campus_or_college}` : ''}`,
                scopusVerified: true,
                scopusBadgeLabel: 'Verified Scopus Profile',
                verifiedScopusId: profile.scopus_author_id,
                scopusProfileUrl: profile.scopus_profile_url,
                totalPublications: profile.total_publications,
                totalCitations: profile.total_citations,
                hIndex: profile.google_scholar_metrics?.h_index_all ?? null,
                lastSyncedAt: profile.last_successful_sync_at,
                attribution:
                  profile.attribution || profile.google_scholar_metrics
                    ? 'Publications and Citations: Scopus (Elsevier) • H-Index: Google Scholar'
                    : null,
              }
            : undefined
        }
        sections={detailSections}
        activeSection={detailSection}
        onSelectSection={selectDetailSection}
        sidebarAriaLabel="Verified Researcher Portfolio Sections"
        sidebarTestId="researcher-profile-nav"
      >
        {profile && detailSection === 'overview' && (
          <section className="anveshan-portfolio-section-card">
            <div className="anveshan-portfolio-kv-grid">
              <div>
                <div className="anveshan-portfolio-kv-label">Academic Role</div>
                <div className="anveshan-portfolio-kv-value">
                  {profile.directory_role === 'SCHOLAR_AND_SUPERVISOR'
                    ? 'Supervisor & Research Scholar'
                    : profile.directory_role === 'SUPERVISOR'
                      ? profile.designation || 'Research Supervisor'
                      : SCHOLAR_STATUS_LABELS[profile.research_status] ||
                        profile.research_status}
                </div>
              </div>
              <div>
                <div className="anveshan-portfolio-kv-label">Department / Subject</div>
                <div className="anveshan-portfolio-kv-value">
                  {profile.department || profile.subject_name || '—'}
                </div>
              </div>
              <div>
                <div className="anveshan-portfolio-kv-label">Research Centre</div>
                <div className="anveshan-portfolio-kv-value">
                  {profile.research_centre_name || '—'}
                </div>
              </div>
              <div>
                <div className="anveshan-portfolio-kv-label">Campus / College</div>
                <div className="anveshan-portfolio-kv-value">
                  {profile.campus_or_college || '—'}
                </div>
              </div>
            </div>

            {mappedPublications.length > 0 && (
              <div style={{ marginTop: '1.25rem', paddingTop: '1rem', borderTop: '1px solid #ede7de' }}>
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.65rem' }}>
                  <div className="anveshan-portfolio-kv-label">
                    Verified Scopus Indexed Publications ({mappedPublications.length})
                  </div>
                  <button
                    type="button"
                    className="phd-link-btn"
                    style={{ fontSize: '0.8rem', fontWeight: 600 }}
                    onClick={() => selectDetailSection('publications')}
                  >
                    Open Full Publications Section &rarr;
                  </button>
                </div>
                <PublicPublicationsList
                  publications={mappedPublications.slice(0, 5)}
                  pageSize={5}
                  showCategoryTabs={false}
                />
              </div>
            )}
          </section>
        )}

        {profile && detailSection === 'identifiers' && (
          <PublicScopusMetricsPanel
            scopusVerified={true}
            verifiedScopusId={profile.scopus_author_id}
            scopusProfileUrl={profile.scopus_profile_url}
            totalPublications={profile.total_publications}
            totalCitations={profile.total_citations}
            hIndex={profile.h_index}
            lastSyncAt={profile.last_successful_sync_at}
            attribution={profile.attribution}
          />
        )}

        {profile && detailSection === 'research' && (
          <section className="anveshan-portfolio-section-card">
            {profile.research_area ? (
              <div>
                <div className="anveshan-portfolio-kv-label">Research Area</div>
                <div className="anveshan-portfolio-kv-value">{profile.research_area}</div>
              </div>
            ) : (
              <EmptyState
                title="No research areas specified"
                description="Research areas appear once published in the researcher's approved record."
              />
            )}
          </section>
        )}

        {profile && detailSection === 'publications' && (
          <section className="anveshan-portfolio-section-card">
            <div style={{ display: 'flex', justifyContent: 'flex-end', marginBottom: '0.85rem' }}>
              <Link
                to="/anveshan#publications"
                style={{ fontSize: '0.82rem', fontWeight: 600, color: '#0f2b48' }}
              >
                View All Publications &rarr;
              </Link>
            </div>
            <PublicPublicationsList
              publications={mappedPublications}
              emptyMessage="No publications synchronized yet."
            />
          </section>
        )}

        {profile && detailSection === 'trends' && (
          <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
            <section className="anveshan-portfolio-section-card">
              <AnveshanScopusCitationAnalytics
                scopusVerified={true}
                verifiedScopusId={profile.scopus_author_id}
                scopusProfileUrl={profile.scopus_profile_url}
                totalPublications={profile.total_publications}
                totalCitations={profile.total_citations}
                hIndex={profile.h_index}
                trends={profile.yearly_trends}
                annualCitationsAvailable={
                  profile.annual_citations_available ??
                  (profile.citations_entitlement_status === 'AVAILABLE' &&
                    profile.yearly_trends.some(
                      (y) => y.citations !== null && y.citations !== undefined
                    ))
                }
                citationsEntitlementStatus={profile.citations_entitlement_status}
                metricsEntitlementStatus={profile.metrics_entitlement_status}
                metricSnapshots={profile.metric_snapshots}
                publications={profile.publications}
                attribution={profile.attribution}
                lastSyncedAt={profile.last_successful_sync_at}
              />
            </section>
          </div>
        )}

        {profile && detailSection === 'supervision' && (
          <section className="anveshan-portfolio-section-card">
            {profile.supervisor_name ? (
              <div>
                <div className="anveshan-portfolio-kv-label">Research Supervisor</div>
                <div className="anveshan-portfolio-kv-value">{profile.supervisor_name}</div>
              </div>
            ) : (
              <EmptyState
                title="No supervision records published"
                description="Supervision relationships appear here when available."
              />
            )}
          </section>
        )}
      </AnveshanPublicProfileWorkspace>
    );
  }

  return (
    <PageContainer style={{ paddingTop: '24px', paddingBottom: '64px' }}>
      <div className="anveshan-repo-wrap">
        <AnveshanPublicPageHeader
          active="researchers"
          eyebrow="VERIFIED SCOPUS PROFILES"
          title="Verified University Researchers (Scopus)"
          hindiTag="स्कोपस शोध प्रोफ़ाइल"
          description="Public showcase of verified CSJMU researchers and Scopus bibliometric output. Source: Scopus (Elsevier)."
          breadcrumbs={[
            { label: 'Home', to: '/' },
            { label: 'SHODHSETU', to: '/anveshan' },
            { label: 'Verified Scopus Profiles' },
          ]}
        />

        {/* Supported Scopus Metrics */}
        <div className="anveshan-kpi-strip" aria-label="Scopus Directory Statistics">
          <div className="phd-kpi-card phd-kpi-card--success">
            <div className="phd-kpi-label">Verified Profiles</div>
            <div className="anveshan-kpi-hi">सत्यापित स्कोपस प्रोफ़ाइल</div>
            <div className="phd-kpi-value">{list.length}</div>
          </div>
          <div className="phd-kpi-card">
            <div className="phd-kpi-label">Total Publications</div>
            <div className="anveshan-kpi-hi">कुल प्रकाशन</div>
            <div className="phd-kpi-value">{stats.totalPubs}</div>
          </div>
          <div className="phd-kpi-card phd-kpi-card--teal">
            <div className="phd-kpi-label">Total Citations</div>
            <div className="anveshan-kpi-hi">कुल उद्धरण</div>
            <div className="phd-kpi-value">{stats.totalCitations}</div>
          </div>
          <div className="phd-kpi-card phd-kpi-card--gold">
            <div className="phd-kpi-label">Highest H-Index</div>
            <div className="anveshan-kpi-hi">उच्चतम एच-इंडेक्स</div>
            <div
              className="phd-kpi-value"
              style={
                stats.maxH === null
                  ? { fontSize: '0.95rem', fontWeight: 600, color: '#64748b' }
                  : undefined
              }
            >
              {stats.maxH !== null ? stats.maxH : 'Unavailable'}
            </div>
          </div>
        </div>

        {errMsg && (
          <div className="phd-banner-error" role="alert">
            {errMsg}
          </div>
        )}

        <Card className="anveshan-filter-card">
          <form
            onSubmit={(e) => {
              e.preventDefault();
              setDebouncedSearch(searchInput.trim());
            }}
          >
            <div className="anveshan-filter-grid">
              <div className="phd-field anveshan-filter-search">
                <label htmlFor="public-scopus-search">Search Verified Researchers</label>
                <input
                  id="public-scopus-search"
                  type="text"
                  className="phd-input"
                  placeholder="Search researcher name, Scopus Author ID, subject, or research area..."
                  value={searchInput}
                  onChange={(e) => setSearchInput(e.target.value)}
                />
              </div>
              <div className="phd-field">
                <label htmlFor="public-scopus-subject">Subject / Department</label>
                <select
                  id="public-scopus-subject"
                  className="phd-select"
                  value={subjectFilter}
                  onChange={(e) => setSubjectFilter(e.target.value)}
                >
                  <option value="">All Subjects</option>
                  {subjects.map((s) => (
                    <option key={s} value={s}>
                      {s}
                    </option>
                  ))}
                </select>
              </div>
              <div style={{ display: 'flex', gap: '0.45rem', flexWrap: 'wrap' }}>
                <Button type="submit" size="sm" variant="primary">
                  Apply Filters
                </Button>
                {(searchInput || subjectFilter) && (
                  <Button
                    type="button"
                    size="sm"
                    variant="outline"
                    onClick={() => {
                      setSearchInput('');
                      setDebouncedSearch('');
                      setSubjectFilter('');
                      setPage(1);
                    }}
                  >
                    Reset
                  </Button>
                )}
              </div>
            </div>
          </form>
        </Card>

        <TableCard
          title={`Verified Researchers (${list.length})`}
          subtitle="Source: Scopus (Elsevier) — Manager-verified institutional academic records"
          loading={loading}
          isEmpty={!loading && list.length === 0}
          emptyTitle="No verified public researcher profiles found"
          emptyDescription="Only researchers with Manager-verified Scopus Author IDs are published here."
        >
          {!isMobileView ? (
            <div className="phd-table-scroll">
              <table className="phd-table">
                <thead>
                  <tr>
                    <th>Researcher</th>
                    <th>Subject &amp; Centre</th>
                    <th>Scopus Author ID</th>
                    <th style={{ textAlign: 'right' }}>Publications</th>
                    <th style={{ textAlign: 'right' }}>Citations</th>
                    <th style={{ textAlign: 'right' }}>H-Index</th>
                    <th>Profile</th>
                  </tr>
                </thead>
                <tbody>
                  {visibleList.map((r) => (
                    <tr key={r.scholar_id}>
                      <td>
                        <Link
                          to={`/anveshan/researchers/${r.scholar_id}`}
                          style={{ fontWeight: 700, color: '#0f2b48', textDecoration: 'none' }}
                        >
                          {r.full_name}
                        </Link>
                        {r.research_area && (
                          <div style={{ fontSize: '0.78rem', color: '#64748b' }}>
                            {r.research_area}
                          </div>
                        )}
                      </td>
                      <td>
                        <div>{r.subject_name || '—'}</div>
                        <div style={{ fontSize: '0.76rem', color: '#64748b' }}>
                          {r.research_centre_name || '—'}
                        </div>
                      </td>
                      <td>
                        <Badge variant="success" size="sm">
                          <span style={{ fontFamily: 'monospace' }}>{r.scopus_author_id}</span>
                        </Badge>
                      </td>
                      <td style={{ textAlign: 'right', fontWeight: 600 }}>
                        {r.total_publications ?? '—'}
                      </td>
                      <td style={{ textAlign: 'right', fontWeight: 600 }}>
                        {r.total_citations ?? '—'}
                      </td>
                      <td style={{ textAlign: 'right', fontWeight: 600 }}>{r.h_index ?? '—'}</td>
                      <td>
                        <Link to={`/anveshan/researchers/${r.scholar_id}`}>
                          <Button variant="outline" size="sm">
                            View Profile
                          </Button>
                        </Link>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : (
            <div className="anveshan-pub-mobile-cards" style={{ display: 'flex' }}>
              {visibleList.map((r) => (
                <article key={`mob-${r.scholar_id}`} className="anveshan-pub-mobile-card">
                  <div style={{ display: 'flex', justifyContent: 'space-between', gap: '0.5rem', flexWrap: 'wrap' }}>
                    <Link
                      to={`/anveshan/researchers/${r.scholar_id}`}
                      style={{ fontWeight: 700, color: '#0f2b48', fontSize: '0.96rem', textDecoration: 'none' }}
                    >
                      {r.full_name}
                    </Link>
                    <Badge variant="success" size="sm">
                      <span style={{ fontFamily: 'monospace' }}>{r.scopus_author_id}</span>
                    </Badge>
                  </div>
                  <div style={{ fontSize: '0.8rem', color: '#475569' }}>
                    {r.subject_name || '—'}
                    {r.research_centre_name ? ` • ${r.research_centre_name}` : ''}
                  </div>
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '0.5rem', marginTop: '0.2rem' }}>
                    <div style={{ fontSize: '0.78rem', color: '#334155', fontWeight: 600 }}>
                      Pubs: {r.total_publications ?? '—'} • Citations: {r.total_citations ?? '—'} • h-index:{' '}
                      {r.h_index ?? '—'}
                    </div>
                    <Link to={`/anveshan/researchers/${r.scholar_id}`}>
                      <Button variant="outline" size="sm">
                        View Profile
                      </Button>
                    </Link>
                  </div>
                </article>
              ))}
            </div>
          )}

          <AnveshanPaginationBar
            page={safePage}
            totalPages={totalPages}
            totalItems={list.length}
            itemLabel="researchers"
            onPageChange={setPage}
          />
        </TableCard>
      </div>
    </PageContainer>
  );
};
