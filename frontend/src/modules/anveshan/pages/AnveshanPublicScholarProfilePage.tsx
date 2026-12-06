import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { Link, useParams, useSearchParams } from 'react-router-dom';
import { Badge, EmptyState } from '@vyasa/ui';
import { AnveshanScopusCitationAnalytics } from '../components/AnveshanScopusCitationAnalytics';
import {
  AnveshanPublicProfileWorkspace,
  ProfileWorkspaceSectionItem,
} from '../components/AnveshanPublicProfileWorkspace';
import {
  PublicPublicationsList,
  PublicScopusMetricsPanel,
} from '../components/AnveshanPublicCards';
import { anveshanService } from '../services/anveshanService';
import { PublicScholarProfile } from '../types/publicRepository';
import { SCHOLAR_STATUS_LABELS } from '../types/scholars';

type ScholarSectionId =
  | 'overview'
  | 'identifiers'
  | 'research'
  | 'publications'
  | 'trends'
  | 'supervision'
  | 'achievements'
  | 'cv';

export const AnveshanPublicScholarProfilePage: React.FC = () => {
  const { scholarIdOrSlug } = useParams<{ scholarIdOrSlug: string }>();
  const [searchParams, setSearchParams] = useSearchParams();
  const [profile, setProfile] = useState<PublicScholarProfile | null>(null);
  const [loading, setLoading] = useState(true);
  const [errMsg, setErrMsg] = useState<string | null>(null);

  const loadProfile = useCallback(async () => {
    if (!scholarIdOrSlug) return;
    setLoading(true);
    setErrMsg(null);
    try {
      const res = await anveshanService.getPublicScholarProfile(scholarIdOrSlug);
      setProfile(res);
    } catch (err: any) {
      setProfile(null);
      setErrMsg(
        err?.response?.data?.message || err?.message || 'Public research scholar profile unavailable.'
      );
    } finally {
      setLoading(false);
    }
  }, [scholarIdOrSlug]);

  useEffect(() => {
    void loadProfile();
  }, [loadProfile]);

  const sections = useMemo<ProfileWorkspaceSectionItem<ScholarSectionId>[]>(() => {
    if (!profile) return [];
    const pubCount = profile.publications.length;
    return [
      {
        id: 'overview',
        label: 'Overview',
        icon: 'overview',
        description: 'Approved scholar profile summary, research status, and department.',
        available: true,
      },
      {
        id: 'identifiers',
        label: 'Research Identifiers',
        icon: 'identifiers',
        description: 'Verified Scopus Author ID, ORCID, and citation metrics.',
        available: Boolean(profile.scopus_verified || profile.orcid),
      },
      {
        id: 'research',
        label: 'Research Areas',
        icon: 'research',
        description: 'Primary doctoral research topic and Scopus subject classifications.',
        available: Boolean(profile.research_area || profile.scopus_subject_areas.length > 0),
      },
      {
        id: 'publications',
        label: 'Publications',
        icon: 'publications',
        count: pubCount,
        description: 'Verified Scopus and institutional publications.',
        available: pubCount > 0,
      },
      {
        id: 'trends',
        label: 'Yearly Citation Trends',
        icon: 'trends',
        description: 'Annual Scopus citation trajectory when verified and available.',
        available: Boolean(profile.scopus_verified && profile.annual_citations_available),
      },
      {
        id: 'supervision',
        label: 'Supervision',
        icon: 'supervision',
        description: 'Approved research supervisor and co-supervisor associations.',
        available: Boolean(profile.supervisor_name || profile.co_supervisor_name),
      },
      {
        id: 'achievements',
        label: 'Achievements',
        icon: 'achievements',
        description: 'Approved academic recognitions and research milestones.',
        available: Boolean(profile.approved_achievements),
      },
      {
        id: 'cv',
        label: 'CV & Documents',
        icon: 'cv',
        description: 'Publicly approved academic curriculum vitae and documents.',
        available: false,
      },
    ];
  }, [profile]);

  const requestedSection = (searchParams.get('section') || 'overview') as ScholarSectionId;
  const safeSection: ScholarSectionId = sections.some((s) => s.id === requestedSection)
    ? requestedSection
    : 'overview';

  const selectSection = (sec: ScholarSectionId) => {
    const next = new URLSearchParams(searchParams);
    next.set('section', sec);
    setSearchParams(next);
  };

  return (
    <AnveshanPublicProfileWorkspace
      profileType="scholar"
      activeNav="scholars"
      eyebrow="Public Research Scholar Portfolio"
      bannerTitle="Academic Scholar Profile"
      hindiTag="शोधार्थी प्रोफ़ाइल"
      bannerDescription="Official approved university scholar profile. Personal contact numbers, private emails, roll numbers, and administrative records are excluded."
      breadcrumbs={[
        { label: 'Home', to: '/' },
        { label: 'SHODHSETU', to: '/anveshan' },
        { label: 'Research Scholars', to: '/anveshan/scholars' },
        { label: profile?.full_name || 'Scholar Profile' },
      ]}
      loading={loading}
      loadingMessage="Loading scholar profile..."
      errorMessage={errMsg}
      hasProfile={Boolean(profile)}
      emptyTitle="Public scholar profile unavailable"
      emptyDescription="This research scholar profile is either unavailable or not currently enabled for public visibility."
      identity={
        profile
          ? {
              fullName: profile.full_name,
              photoUrl: profile.photo_url,
              roleLine: `${profile.subject_name || profile.department || 'Ph.D. Research Scholar'}${
                profile.batch
                  ? ` • Batch: ${profile.batch}`
                  : profile.registration_year
                    ? ` • Registered ${profile.registration_year}`
                    : ''
              }`,
              affiliationLine: `${profile.research_centre_name || 'University Research Centre'}${
                profile.campus_or_college ? ` • ${profile.campus_or_college}` : ''
              }`,
              extraBadges: (
                <>
                  <Badge variant="info" size="sm">
                    {SCHOLAR_STATUS_LABELS[profile.research_status] || profile.research_status}
                  </Badge>
                  {profile.award_year && (
                    <Badge variant="warning" size="sm">
                      Awarded {profile.award_year}
                    </Badge>
                  )}
                </>
              ),
              scopusVerified: profile.scopus_verified,
              verifiedScopusId: profile.verified_scopus_id,
              scopusProfileUrl: profile.scopus_profile_url,
              orcid: profile.orcid,
              totalPublications: profile.total_publications,
              scopusIndexedPublications: profile.scopus_indexed_publications ?? profile.total_publications,
              totalAllPublications: profile.total_all_publications ?? profile.total_publications,
              totalCitations: profile.total_citations,
              hIndex: profile.google_scholar_metrics?.h_index_all ?? null,
              lastSyncedAt: profile.last_scopus_sync_at,
              attribution:
                profile.attribution || profile.google_scholar_metrics
                  ? 'Publications and Citations: Scopus (Elsevier) • H-Index: Google Scholar'
                  : null,
            }
          : undefined
      }
      sections={sections}
      activeSection={safeSection}
      onSelectSection={selectSection}
      sidebarAriaLabel="Scholar Portfolio Sections"
      sidebarTestId="scholar-profile-nav"
    >
      {profile && safeSection === 'overview' && (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
          <section className="anveshan-portfolio-section-card">
            {profile.public_bio && (
              <p style={{ margin: '0 0 1rem', fontSize: '0.92rem', color: '#19202a', lineHeight: 1.6 }}>
                {profile.public_bio}
              </p>
            )}

            <div className="anveshan-portfolio-kv-grid">
              <div>
                <div className="anveshan-portfolio-kv-label">Research Status</div>
                <div className="anveshan-portfolio-kv-value">
                  {SCHOLAR_STATUS_LABELS[profile.research_status] || profile.research_status}
                </div>
              </div>
              <div>
                <div className="anveshan-portfolio-kv-label">Department / Subject</div>
                <div className="anveshan-portfolio-kv-value">
                  {profile.subject_name || profile.department || 'Not specified'}
                </div>
              </div>
              <div>
                <div className="anveshan-portfolio-kv-label">Research Topic / Area</div>
                <div className="anveshan-portfolio-kv-value">
                  {profile.research_area || 'Not specified'}
                </div>
              </div>
              <div>
                <div className="anveshan-portfolio-kv-label">Research Supervisor</div>
                <div className="anveshan-portfolio-kv-value">
                  {profile.supervisor_name ? (
                    profile.supervisor_public_slug ? (
                      <Link
                        to={`/anveshan/supervisors/${profile.supervisor_public_slug}`}
                        style={{ color: '#0f2b48', fontWeight: 700 }}
                      >
                        {profile.supervisor_name}
                      </Link>
                    ) : (
                      profile.supervisor_name
                    )
                  ) : (
                    'Not assigned'
                  )}
                </div>
              </div>
              {profile.approved_achievements && (
                <div style={{ gridColumn: '1 / -1' }}>
                  <div className="anveshan-portfolio-kv-label">Approved Research Achievements</div>
                  <div className="anveshan-portfolio-kv-value">{profile.approved_achievements}</div>
                </div>
              )}
            </div>
          </section>
        </div>
      )}

      {profile && safeSection === 'identifiers' && (
        profile.scopus_verified || profile.orcid ? (
          <PublicScopusMetricsPanel
            scopusVerified={profile.scopus_verified}
            verifiedScopusId={profile.verified_scopus_id}
            scopusProfileUrl={profile.scopus_profile_url}
            orcid={profile.orcid}
            totalPublications={profile.total_publications}
            scopusIndexedPublications={profile.scopus_indexed_publications ?? profile.total_publications}
            totalAllPublications={profile.total_all_publications ?? profile.total_publications}
            totalCitations={profile.total_citations}
            hIndex={profile.h_index}
            subjectAreas={profile.scopus_subject_areas}
            lastSyncAt={profile.last_scopus_sync_at}
            attribution={profile.attribution}
          />
        ) : (
          <section className="anveshan-portfolio-section-card">
            <EmptyState
              title="No public research identifiers published"
              description="Verified Scopus IDs and ORCID identifiers appear here once approved."
            />
          </section>
        )
      )}

      {profile && safeSection === 'research' && (
        <section className="anveshan-portfolio-section-card">
          {profile.research_area || profile.scopus_subject_areas.length > 0 ? (
            <div style={{ display: 'flex', flexDirection: 'column', gap: '0.85rem' }}>
              {profile.research_area && (
                <div>
                  <div className="anveshan-portfolio-kv-label">Primary Research Area</div>
                  <div className="anveshan-portfolio-kv-value">{profile.research_area}</div>
                </div>
              )}
              {profile.scopus_subject_areas.length > 0 && (
                <div>
                  <div className="anveshan-portfolio-kv-label">Scopus Subject Areas</div>
                  <div style={{ display: 'flex', gap: '0.45rem', flexWrap: 'wrap', marginTop: '0.4rem' }}>
                    {profile.scopus_subject_areas.map((area) => (
                      <Badge key={area} variant="neutral" size="sm">
                        {area}
                      </Badge>
                    ))}
                  </div>
                </div>
              )}
            </div>
          ) : (
            <EmptyState
              title="No research areas specified"
              description="Approved research topics and subject areas appear here once published."
            />
          )}
        </section>
      )}

      {profile && safeSection === 'publications' && (
        <section className="anveshan-portfolio-section-card">
          <div style={{ display: 'flex', justifyContent: 'flex-end', marginBottom: '0.85rem' }}>
            <Link to="/anveshan#publications" style={{ fontSize: '0.82rem', fontWeight: 600, color: '#0f2b48' }}>
              View All Publications &rarr;
            </Link>
          </div>
          {profile.publications.length > 0 ? (
            <PublicPublicationsList publications={profile.publications} />
          ) : (
            <EmptyState
              title="No public publications listed"
              description="Verified Scopus and institutional publications appear here once synchronized."
            />
          )}
        </section>
      )}

      {profile && safeSection === 'trends' && (
        <section className="anveshan-portfolio-section-card">
          <AnveshanScopusCitationAnalytics
            scopusVerified={profile.scopus_verified}
            verifiedScopusId={profile.verified_scopus_id}
            scopusProfileUrl={profile.scopus_profile_url}
            totalPublications={profile.total_publications}
            totalCitations={profile.total_citations}
            hIndex={profile.h_index}
            trends={profile.yearly_trends}
            annualCitationsAvailable={profile.annual_citations_available}
            citationsEntitlementStatus={profile.citations_entitlement_status}
            metricSnapshots={profile.metric_snapshots}
            publications={profile.publications}
            attribution={profile.attribution}
            lastSyncedAt={profile.last_scopus_sync_at}
          />
        </section>
      )}

      {profile && safeSection === 'supervision' && (
        <section className="anveshan-portfolio-section-card">
          {profile.supervisor_name || profile.co_supervisor_name ? (
            <div className="anveshan-portfolio-kv-grid">
              {profile.supervisor_name && (
                <div>
                  <div className="anveshan-portfolio-kv-label">Research Supervisor</div>
                  <div className="anveshan-portfolio-kv-value">
                    {profile.supervisor_public_slug ? (
                      <Link
                        to={`/anveshan/supervisors/${profile.supervisor_public_slug}`}
                        style={{ color: '#0f2b48', fontWeight: 700 }}
                      >
                        {profile.supervisor_name}
                      </Link>
                    ) : (
                      profile.supervisor_name
                    )}
                  </div>
                </div>
              )}
              {profile.co_supervisor_name && (
                <div>
                  <div className="anveshan-portfolio-kv-label">Co-Supervisor</div>
                  <div className="anveshan-portfolio-kv-value">{profile.co_supervisor_name}</div>
                </div>
              )}
            </div>
          ) : (
            <EmptyState
              title="No public supervision records"
              description="Approved supervisor and co-supervisor associations appear here once published."
            />
          )}
        </section>
      )}

      {profile && safeSection === 'achievements' && (
        <section className="anveshan-portfolio-section-card">
          {profile.approved_achievements ? (
            <div>
              <div className="anveshan-portfolio-kv-label">Approved Research Achievements</div>
              <div className="anveshan-portfolio-kv-value">{profile.approved_achievements}</div>
            </div>
          ) : (
            <EmptyState
              title="No public achievements listed"
              description="Approved scholar awards and achievements appear here once published."
            />
          )}
        </section>
      )}

      {profile && safeSection === 'cv' && (
        <section className="anveshan-portfolio-section-card">
          <EmptyState
            title="No public CV or documents available"
            description="Research scholar CVs and internal documents are not published in the public repository."
          />
        </section>
      )}
    </AnveshanPublicProfileWorkspace>
  );
};
