import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { Link, useParams, useSearchParams } from 'react-router-dom';
import { Badge, Button, Card, EmptyState } from '@vyasa/ui';
import { config } from '../../../config';
import { AnveshanScopusCitationAnalytics } from '../components/AnveshanScopusCitationAnalytics';
import { AnveshanBreadcrumbItem, PublicPublicationsList } from '../components/AnveshanPublicCards';
import {
  AnveshanPublicProfileWorkspace,
  ProfileWorkspaceSectionItem,
  ProfileWorkspaceType,
} from '../components/AnveshanPublicProfileWorkspace';
import { PublicProfileUpdateModal, readStoredEditorCsrf } from '../components/PublicProfileUpdateModal';
import { PdfDocumentViewer } from '../components/PdfDocumentViewer';
import { PublicScholarReviewsSection } from '../components/PublicScholarReviewsSection';
import { SupervisorTalksSection } from '../components/SupervisorTalksSection';
import { anveshanService } from '../services/anveshanService';
import type { PublicScholarReview } from '../types/anveshan';
import { PublicSupervisorProfile } from '../types/publicRepository';
import { SCHOLAR_STATUS_LABELS } from '../types/scholars';
import '../../sama-veda/phd/components/phdTracking.css';
import './anveshanPublicRepository.css';

type PortfolioSectionId =
  | 'overview'
  | 'background'
  | 'research'
  | 'identifiers'
  | 'publications'
  | 'trends'
  | 'projects'
  | 'ip'
  | 'supervision'
  | 'reviews'
  | 'awards'
  | 'talks'
  | 'cv';

function getSupervisionRoleBadge(role?: string | null): {
  label: string;
  variant: 'primary' | 'teal' | 'neutral';
} {
  const norm = (role || '').trim().toUpperCase();
  if (norm === 'SUPERVISOR') {
    return { label: 'Supervisor', variant: 'primary' };
  }
  if (norm === 'CO_SUPERVISOR') {
    return { label: 'Co-Supervisor', variant: 'teal' };
  }
  return { label: 'Role not recorded', variant: 'neutral' };
}

export interface AnveshanPublicSupervisorPortfolioViewProps {
  profile: PublicSupervisorProfile | null;
  loading: boolean;
  errMsg: string | null;
  onReload: () => Promise<void> | void;
  idOrSlug?: string;
  activeNav?: 'supervisors' | 'researchers';
  profileType?: ProfileWorkspaceType;
  eyebrow?: string;
  bannerTitle?: string;
  hindiTag?: string;
  bannerDescription?: string;
  breadcrumbs?: AnveshanBreadcrumbItem[];
  allowSelfUpdate?: boolean;
  sidebarTestId?: string;
}

export const AnveshanPublicSupervisorPortfolioView: React.FC<
  AnveshanPublicSupervisorPortfolioViewProps
> = ({
  profile,
  loading,
  errMsg,
  onReload,
  idOrSlug,
  activeNav = 'supervisors',
  profileType = 'supervisor',
  eyebrow = 'Academic Supervisor Portfolio',
  bannerTitle = 'Academic Supervisor Profile',
  hindiTag = 'शोध पर्यवेक्षक प्रोफ़ाइल',
  bannerDescription = 'Official approved university academic portfolio. Private contact details, personal records, and unapproved documents are excluded.',
  breadcrumbs,
  allowSelfUpdate = true,
  sidebarTestId = 'main-profile-nav',
}) => {
  const [searchParams, setSearchParams] = useSearchParams();
  const [updateModalOpen, setUpdateModalOpen] = useState(() =>
    Boolean(allowSelfUpdate && idOrSlug && readStoredEditorCsrf(idOrSlug))
  );
  const [reviews, setReviews] = useState<PublicScholarReview[]>([]);
  const [reviewsLoading, setReviewsLoading] = useState(false);
  const [reviewsError, setReviewsError] = useState<string | null>(null);

  const reviewLookupKey = idOrSlug || profile?.slug || profile?.id || '';
  useEffect(() => {
    if (!profile?.id || !reviewLookupKey) {
      setReviews([]);
      return;
    }
    let active = true;
    setReviewsLoading(true);
    setReviewsError(null);
    anveshanService
      .listPublicSupervisorReviews(reviewLookupKey)
      .then((data) => {
        if (active) setReviews(data);
      })
      .catch((err: unknown) => {
        if (active) {
          setReviews([]);
          setReviewsError(
            err instanceof Error ? err.message : 'Unable to load public scholar reviews.'
          );
        }
      })
      .finally(() => {
        if (active) setReviewsLoading(false);
      });
    return () => {
      active = false;
    };
  }, [profile?.id, reviewLookupKey]);

  const visibleSections = useMemo<ProfileWorkspaceSectionItem<PortfolioSectionId>[]>(() => {
    if (!profile) return [];
    const pubCount = profile.publications?.length ?? 0;
    const supCount =
      (profile.associated_scholars?.length ?? 0) + (profile.historical_scholars?.length ?? 0);
    const projCount = profile.projects?.length ?? 0;
    const ipCount =
      (profile.patents?.length ?? 0) +
      (profile.copyrights?.length ?? 0) +
      (profile.consultancies?.length ?? 0);
    const awardsCount =
      (profile.awards?.length ?? 0) +
      (profile.fellowships?.length ?? 0) +
      (profile.memberships?.length ?? 0);
    const talksCount = profile.talks?.length ?? 0;

    return [
      {
        id: 'overview',
        label: 'Overview',
        icon: 'overview',
        description: 'Academic summary, institutional role, and recent highlights.',
        available: true,
      },
      {
        id: 'background',
        label: 'Academic Background',
        icon: 'background',
        description:
          'Educational qualifications, teaching experience, administrative roles, and institutional appointment.',
        available: Boolean(
          profile.academic_qualifications ||
            profile.designation ||
            profile.department_or_subject ||
            (profile.educational_qualifications?.length ?? 0) > 0 ||
            (profile.teaching_experience?.length ?? 0) > 0 ||
            (profile.administrative_roles?.length ?? 0) > 0
        ),
      },
      {
        id: 'research',
        label: 'Research & Specialization',
        icon: 'research',
        description: 'Primary research areas, interests, expertise, and Scopus subject areas.',
        available: Boolean(
          profile.primary_research_area ||
            profile.research_interests ||
            profile.research_expertise ||
            (profile.scopus_subject_areas?.length ?? 0) > 0
        ),
      },
      {
        id: 'identifiers',
        label: 'Research Identifiers',
        icon: 'identifiers',
        description: 'Verified Scopus Author ID, ORCID, Web of Science, and Google Scholar.',
        available: Boolean(
          profile.verified_scopus_id ||
            profile.orcid ||
            profile.wos_researcher_id ||
            profile.google_scholar_url
        ),
      },
      {
        id: 'publications',
        label: 'Publications',
        icon: 'publications',
        count: pubCount,
        description: 'Verified Scopus, SAMIKSHA CMS, and approved manual publications.',
        available: pubCount > 0,
      },
      {
        id: 'trends',
        label: 'Yearly Citation Trends',
        icon: 'trends',
        description: 'Chronological annual Scopus citation trajectory and publication breakdown.',
        available: Boolean(profile.scopus_verified && profile.annual_citations_available),
      },
      {
        id: 'supervision',
        label: 'Ph.D. Supervision',
        icon: 'supervision',
        count: supCount,
        description: 'Institutional doctoral scholars and historical supervision records.',
        available: supCount > 0,
      },
      {
        id: 'reviews',
        label: 'Scholar Reviews & Testimonials',
        icon: 'achievements',
        count: reviews.length,
        description:
          "Discover the experiences of research scholars and their academic journeys under this supervisor's guidance.",
        available: reviews.length > 0,
      },
      {
        id: 'projects',
        label: 'Projects & Grants',
        icon: 'projects',
        count: projCount,
        description: 'Sponsored research projects, funding agencies, and sanctioned grants.',
        available: projCount > 0,
      },
      {
        id: 'ip',
        label: 'Patents & Consultancy',
        icon: 'ip',
        count: ipCount,
        description: 'Approved patents, copyrights, and institutional consultancy records.',
        available: ipCount > 0,
      },
      {
        id: 'awards',
        label: 'Awards & Memberships',
        icon: 'awards',
        count: awardsCount,
        description: 'Academic awards, fellowships, recognitions, and professional memberships.',
        available: awardsCount > 0 || Boolean(profile.professional_recognitions),
      },
      {
        id: 'talks',
        label: 'Invited Talks & Lectures',
        icon: 'talks',
        count: talksCount,
        description: 'Keynote addresses, invited talks, and academic lectures.',
        available: talksCount > 0,
      },
      {
        id: 'cv',
        label: 'CV & Documents',
        icon: 'cv',
        description: 'Public Academic Curriculum Vitae (PDF).',
        available: true,
      },
    ];
  }, [profile, reviews.length]);

  const requestedSection = (searchParams.get('section') || 'overview') as PortfolioSectionId;
  const activeSection: PortfolioSectionId = visibleSections.some((s) => s.id === requestedSection)
    ? requestedSection
    : 'overview';

  const selectSection = (sec: PortfolioSectionId) => {
    const next = new URLSearchParams(searchParams);
    next.set('section', sec);
    setSearchParams(next);
  };

  return (
    <AnveshanPublicProfileWorkspace
      profileType={profileType}
      activeNav={activeNav}
      eyebrow={eyebrow}
      bannerTitle={bannerTitle}
      hindiTag={hindiTag}
      bannerDescription={bannerDescription}
      breadcrumbs={
        breadcrumbs || [
          { label: 'Home', to: '/' },
          { label: 'SHODHSETU', to: '/anveshan' },
          { label: 'Supervisor Directory', to: '/anveshan/supervisors' },
          { label: profile?.full_name || 'Academic Profile' },
        ]
      }
      loading={loading}
      loadingMessage="Loading supervisor portfolio..."
      errorMessage={errMsg}
      hasProfile={Boolean(profile)}
      emptyTitle="Public supervisor profile unavailable"
      emptyDescription="This supervisor profile is either unavailable or not currently published for public visibility."
      identity={
        profile
          ? {
              fullName: profile.full_name,
              photoUrl: profile.photo_url,
              roleLine: `${profile.designation || 'Research Supervisor'}${
                profile.department_or_subject ? ` • ${profile.department_or_subject}` : ''
              }`,
              affiliationLine: `${profile.research_centre_name || 'University Research Centre'}${
                profile.campus_or_college ? ` • ${profile.campus_or_college}` : ''
              }`,
              scopusVerified: profile.scopus_verified,
              verifiedScopusId: profile.verified_scopus_id,
              scopusProfileUrl: profile.scopus_profile_url,
              orcid: profile.orcid,
              wosResearcherId: profile.wos_researcher_id,
              googleScholarUrl: profile.google_scholar_url,
              vidwanId: profile.vidwan_id,
              vidwanUrl: profile.vidwan_url,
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
              headerAction: allowSelfUpdate ? (
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  data-testid="public-update-profile-btn"
                  onClick={() => setUpdateModalOpen(true)}
                >
                  Update Profile
                </Button>
              ) : undefined,
            }
          : undefined
      }
      sections={visibleSections}
      activeSection={activeSection}
      onSelectSection={selectSection}
      sidebarAriaLabel="Supervisor Portfolio Sections"
      sidebarTestId={sidebarTestId}
      panelTestId={`portfolio-section-${activeSection}`}
      modals={
        allowSelfUpdate && profile && idOrSlug ? (
          <PublicProfileUpdateModal
            idOrSlug={idOrSlug}
            supervisorName={profile.full_name}
            isOpen={updateModalOpen}
            onClose={() => setUpdateModalOpen(false)}
            onProfileUpdated={onReload}
          />
        ) : undefined
      }
    >
      {profile && (
        <>
          {activeSection === 'overview' && (
                <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
                  <section className="anveshan-portfolio-section-card">
                    <div className="anveshan-portfolio-kv-grid">
                      <div>
                        <div className="anveshan-portfolio-kv-label">Designation</div>
                        <div className="anveshan-portfolio-kv-value">
                          {profile.designation || 'Research Supervisor'}
                        </div>
                      </div>
                      <div>
                        <div className="anveshan-portfolio-kv-label">Department / Subject</div>
                        <div className="anveshan-portfolio-kv-value">
                          {profile.department_or_subject || '—'}
                        </div>
                      </div>
                      <div>
                        <div className="anveshan-portfolio-kv-label">Research Centre</div>
                        <div className="anveshan-portfolio-kv-value">
                          {profile.research_centre_name || 'University Research Centre'}
                        </div>
                      </div>
                      {profile.campus_or_college && (
                        <div>
                          <div className="anveshan-portfolio-kv-label">Campus / College</div>
                          <div className="anveshan-portfolio-kv-value">
                            {profile.campus_or_college}
                          </div>
                        </div>
                      )}
                      <div>
                        <div className="anveshan-portfolio-kv-label">Guided Scholars</div>
                        <div className="anveshan-portfolio-kv-value">
                          {profile.public_scholars_count}{' '}
                          {profile.public_scholars_count === 1 ? 'Scholar' : 'Scholars'}
                        </div>
                      </div>
                    </div>
                  </section>

                  {(profile.public_bio ||
                    profile.research_interests ||
                    profile.research_expertise ||
                    profile.public_achievements) && (
                    <div className="anveshan-portfolio-kv-grid">
                      {profile.public_bio && (
                        <section className="anveshan-portfolio-section-card">
                          <div className="anveshan-portfolio-section-head">
                            <h3 className="anveshan-portfolio-section-title">Academic Biography</h3>
                          </div>
                          <p
                            style={{
                              margin: 0,
                              fontSize: '0.9rem',
                              lineHeight: 1.6,
                              color: '#19202a',
                            }}
                          >
                            {profile.public_bio}
                          </p>
                        </section>
                      )}
                      {(profile.research_interests || profile.research_expertise) && (
                        <section className="anveshan-portfolio-section-card">
                          <div className="anveshan-portfolio-section-head">
                            <h3 className="anveshan-portfolio-section-title">
                              Research Focus &amp; Expertise
                            </h3>
                          </div>
                          {profile.research_interests && (
                            <div style={{ marginBottom: profile.research_expertise ? '0.65rem' : 0 }}>
                              <div className="anveshan-portfolio-kv-label">Research Interests</div>
                              <div className="anveshan-portfolio-kv-value">
                                {profile.research_interests}
                              </div>
                            </div>
                          )}
                          {profile.research_expertise && (
                            <div>
                              <div className="anveshan-portfolio-kv-label">Research Expertise</div>
                              <div className="anveshan-portfolio-kv-value">
                                {profile.research_expertise}
                              </div>
                            </div>
                          )}
                        </section>
                      )}
                      {profile.public_achievements && (
                        <section className="anveshan-portfolio-section-card">
                          <div className="anveshan-portfolio-section-head">
                            <h3 className="anveshan-portfolio-section-title">
                              Research Highlights &amp; Achievements
                            </h3>
                          </div>
                          <p
                            style={{
                              margin: 0,
                              fontSize: '0.9rem',
                              lineHeight: 1.6,
                              color: '#19202a',
                            }}
                          >
                            {profile.public_achievements}
                          </p>
                        </section>
                      )}
                    </div>
                  )}
                </div>
              )}

              {activeSection === 'background' && (
                <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
                  {(profile.educational_qualifications?.length ?? 0) > 0 && (
                    <section className="anveshan-portfolio-section-card" data-testid="public-edu-qualifications">
                      <div className="anveshan-portfolio-section-head">
                        <h3 className="anveshan-portfolio-section-title">Educational Qualifications</h3>
                      </div>
                      <div className="space-y-3">
                        {profile.educational_qualifications!.map((q, idx) => (
                          <div
                            key={q.id || `pub-qual-${idx}`}
                            className="border-b border-slate-100 pb-3 last:border-b-0 last:pb-0"
                          >
                            <div className="anveshan-portfolio-kv-grid">
                              <div>
                                <div className="anveshan-portfolio-kv-label">Qualification / Degree</div>
                                <div className="anveshan-portfolio-kv-value font-semibold text-slate-900">
                                  {q.degree}
                                </div>
                              </div>
                              <div>
                                <div className="anveshan-portfolio-kv-label">Specialization</div>
                                <div className="anveshan-portfolio-kv-value">
                                  {q.specialization || '—'}
                                </div>
                              </div>
                              <div>
                                <div className="anveshan-portfolio-kv-label">University / Institution</div>
                                <div className="anveshan-portfolio-kv-value">{q.institution}</div>
                              </div>
                              <div>
                                <div className="anveshan-portfolio-kv-label">Passing Year</div>
                                <div className="anveshan-portfolio-kv-value">{q.passing_year}</div>
                              </div>
                            </div>
                            {q.details && (
                              <div className="mt-2 text-xs text-slate-600">{q.details}</div>
                            )}
                          </div>
                        ))}
                      </div>
                    </section>
                  )}

                  {(profile.teaching_experience?.length ?? 0) > 0 && (
                    <section className="anveshan-portfolio-section-card" data-testid="public-teaching-experience">
                      <div className="anveshan-portfolio-section-head">
                        <h3 className="anveshan-portfolio-section-title">Teaching Experience</h3>
                      </div>
                      <div className="space-y-3">
                        {profile.teaching_experience!.map((t, idx) => (
                          <div
                            key={t.id || `pub-teach-${idx}`}
                            className="border-b border-slate-100 pb-3 last:border-b-0 last:pb-0"
                          >
                            <div className="anveshan-portfolio-kv-grid">
                              <div>
                                <div className="anveshan-portfolio-kv-label">Designation / Position</div>
                                <div className="anveshan-portfolio-kv-value font-semibold text-slate-900">
                                  {t.designation}
                                </div>
                              </div>
                              <div>
                                <div className="anveshan-portfolio-kv-label">Institution / Organization</div>
                                <div className="anveshan-portfolio-kv-value">{t.institution}</div>
                              </div>
                              <div>
                                <div className="anveshan-portfolio-kv-label">Department / Subject</div>
                                <div className="anveshan-portfolio-kv-value">
                                  {t.department || '—'}
                                </div>
                              </div>
                              <div>
                                <div className="anveshan-portfolio-kv-label">Duration</div>
                                <div className="anveshan-portfolio-kv-value">
                                  {t.start_year} – {t.is_current ? 'Present' : t.end_year || '—'}
                                </div>
                              </div>
                            </div>
                            {t.description && (
                              <div className="mt-2 text-xs text-slate-600">{t.description}</div>
                            )}
                          </div>
                        ))}
                      </div>
                    </section>
                  )}

                  {(profile.administrative_roles?.length ?? 0) > 0 && (
                    <section className="anveshan-portfolio-section-card" data-testid="public-admin-roles">
                      <div className="anveshan-portfolio-section-head">
                        <h3 className="anveshan-portfolio-section-title">Administrative Roles</h3>
                      </div>
                      <div className="space-y-3">
                        {profile.administrative_roles!.map((r, idx) => (
                          <div
                            key={r.id || `pub-role-${idx}`}
                            className="border-b border-slate-100 pb-3 last:border-b-0 last:pb-0"
                          >
                            <div className="anveshan-portfolio-kv-grid">
                              <div>
                                <div className="anveshan-portfolio-kv-label">Role / Position</div>
                                <div className="anveshan-portfolio-kv-value font-semibold text-slate-900">
                                  {r.role}
                                </div>
                              </div>
                              <div>
                                <div className="anveshan-portfolio-kv-label">Institution / Organization</div>
                                <div className="anveshan-portfolio-kv-value">{r.institution}</div>
                              </div>
                              <div>
                                <div className="anveshan-portfolio-kv-label">Duration</div>
                                <div className="anveshan-portfolio-kv-value">
                                  {r.start_year} – {r.is_current ? 'Present' : r.end_year || '—'}
                                </div>
                              </div>
                            </div>
                            {r.description && (
                              <div className="mt-2 text-xs text-slate-600">{r.description}</div>
                            )}
                          </div>
                        ))}
                      </div>
                    </section>
                  )}

                  {(profile.academic_qualifications ||
                    profile.designation ||
                    profile.department_or_subject ||
                    profile.research_centre_name) && (
                    <section className="anveshan-portfolio-section-card" data-testid="public-academic-appointment">
                      <div className="anveshan-portfolio-section-head">
                        <h3 className="anveshan-portfolio-section-title">Institutional Appointment</h3>
                      </div>
                      <div className="anveshan-portfolio-kv-grid">
                        {profile.academic_qualifications && (
                          <div>
                            <div className="anveshan-portfolio-kv-label">Academic Qualifications</div>
                            <div className="anveshan-portfolio-kv-value">
                              {profile.academic_qualifications}
                            </div>
                          </div>
                        )}
                        {profile.designation && (
                          <div>
                            <div className="anveshan-portfolio-kv-label">Designation</div>
                            <div className="anveshan-portfolio-kv-value">{profile.designation}</div>
                          </div>
                        )}
                        {profile.department_or_subject && (
                          <div>
                            <div className="anveshan-portfolio-kv-label">Department / Subject</div>
                            <div className="anveshan-portfolio-kv-value">
                              {profile.department_or_subject}
                            </div>
                          </div>
                        )}
                        {profile.research_centre_name && (
                          <div>
                            <div className="anveshan-portfolio-kv-label">Research Centre</div>
                            <div className="anveshan-portfolio-kv-value">
                              {profile.research_centre_name}
                              {profile.campus_or_college ? ` (${profile.campus_or_college})` : ''}
                            </div>
                          </div>
                        )}
                      </div>
                    </section>
                  )}

                  {!profile.academic_qualifications &&
                    !profile.designation &&
                    !profile.department_or_subject &&
                    !profile.research_centre_name &&
                    (profile.educational_qualifications?.length ?? 0) === 0 &&
                    (profile.teaching_experience?.length ?? 0) === 0 &&
                    (profile.administrative_roles?.length ?? 0) === 0 && (
                      <section className="anveshan-portfolio-section-card">
                        <EmptyState
                          title="No public academic background details"
                          description="Academic qualifications, teaching experience, and administrative roles appear here once published."
                        />
                      </section>
                    )}
                </div>
              )}

              {activeSection === 'research' && (
                <section className="anveshan-portfolio-section-card">
                  {profile.primary_research_area ||
                  (profile.research_areas?.length ?? 0) > 0 ||
                  profile.research_expertise ||
                  profile.research_interests ||
                  (profile.research_keywords?.length ?? 0) > 0 ||
                  (profile.scopus_subject_areas?.length ?? 0) > 0 ? (
                    <div style={{ display: 'flex', flexDirection: 'column', gap: '0.9rem' }}>
                      {profile.primary_research_area && (
                        <div>
                          <div className="anveshan-portfolio-kv-label">Primary Research Area</div>
                          <div className="anveshan-portfolio-kv-value" style={{ fontWeight: 600 }}>
                            {profile.primary_research_area}
                          </div>
                        </div>
                      )}
                      {(profile.research_areas?.length ?? 0) > 0 && (
                        <div>
                          <div className="anveshan-portfolio-kv-label">Research Areas</div>
                          <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.4rem', marginTop: '0.35rem' }}>
                            {profile.research_areas!.map((a) => (
                              <Badge key={a} variant="neutral" size="sm">
                                {a}
                              </Badge>
                            ))}
                          </div>
                        </div>
                      )}
                      {profile.research_expertise && (
                        <div>
                          <div className="anveshan-portfolio-kv-label">Areas of Specialization</div>
                          <div className="anveshan-portfolio-kv-value">{profile.research_expertise}</div>
                        </div>
                      )}
                      {profile.research_interests && (
                        <div>
                          <div className="anveshan-portfolio-kv-label">Research Interests</div>
                          <div className="anveshan-portfolio-kv-value">{profile.research_interests}</div>
                        </div>
                      )}
                      {(profile.research_keywords?.length ?? 0) > 0 && (
                        <div>
                          <div className="anveshan-portfolio-kv-label">Research Keywords</div>
                          <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.4rem', marginTop: '0.35rem' }}>
                            {profile.research_keywords!.map((k) => (
                              <Badge key={k} variant="info" size="sm">
                                {k}
                              </Badge>
                            ))}
                          </div>
                        </div>
                      )}
                      {(profile.scopus_subject_areas?.length ?? 0) > 0 && (
                        <div>
                          <div className="anveshan-portfolio-kv-label">Scopus Subject Areas</div>
                          <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.4rem', marginTop: '0.35rem' }}>
                            {profile.scopus_subject_areas.map((area) => (
                              <Badge key={area} variant="success" size="sm">
                                {area}
                              </Badge>
                            ))}
                          </div>
                        </div>
                      )}
                    </div>
                  ) : (
                    <EmptyState
                      title="No research specializations published"
                      description="Research areas, specializations, and interests appear here once approved for public display."
                    />
                  )}
                </section>
              )}

              {activeSection === 'identifiers' && (
                <section className="anveshan-portfolio-section-card">
                  {profile.orcid ||
                  (profile.scopus_verified && profile.verified_scopus_id) ||
                  profile.wos_researcher_id ||
                  profile.google_scholar_url ? (
                    <div className="anveshan-portfolio-kv-grid">
                      {profile.scopus_verified && profile.verified_scopus_id && (
                        <div className="anveshan-portfolio-section-card" style={{ borderColor: '#bbf7d0', background: '#f0fdf4' }}>
                          <div className="anveshan-portfolio-kv-label" style={{ color: '#15803d' }}>
                            Verified Scopus Author ID
                          </div>
                          <a
                            href={
                              profile.scopus_profile_url ||
                              `https://www.scopus.com/authid/detail.uri?authorId=${profile.verified_scopus_id}`
                            }
                            target="_blank"
                            rel="noreferrer"
                            style={{ marginTop: '0.3rem', display: 'inline-block', fontWeight: 700, color: '#14532d' }}
                          >
                            {profile.verified_scopus_id} &rarr;
                          </a>
                        </div>
                      )}
                      {profile.orcid && (
                        <div className="anveshan-portfolio-section-card">
                          <div className="anveshan-portfolio-kv-label">ORCID</div>
                          <a
                            href={`https://orcid.org/${profile.orcid}`}
                            target="_blank"
                            rel="noreferrer"
                            style={{ marginTop: '0.3rem', display: 'inline-block', fontWeight: 700, color: '#0f2b48' }}
                          >
                            {profile.orcid} &rarr;
                          </a>
                        </div>
                      )}
                      {profile.wos_researcher_id && (
                        <div className="anveshan-portfolio-section-card">
                          <div className="anveshan-portfolio-kv-label">Web of Science ResearcherID</div>
                          <div className="anveshan-portfolio-kv-value" style={{ fontWeight: 600 }}>
                            {profile.wos_researcher_id}
                          </div>
                        </div>
                      )}
                      {profile.google_scholar_url && (
                        <div className="anveshan-portfolio-section-card">
                          <div className="anveshan-portfolio-kv-label">Google Scholar Profile</div>
                          <a
                            href={profile.google_scholar_url}
                            target="_blank"
                            rel="noreferrer"
                            style={{ marginTop: '0.3rem', display: 'inline-block', fontWeight: 700, color: '#0f2b48' }}
                          >
                            Open Google Scholar &rarr;
                          </a>
                        </div>
                      )}
                    </div>
                  ) : (
                    <EmptyState
                      title="No public research identifiers published"
                      description="Verified Scopus IDs, ORCID, Web of Science, and Google Scholar links appear here once approved."
                    />
                  )}
                </section>
              )}

              {activeSection === 'publications' && (
                <section className="anveshan-portfolio-section-card">
                  {profile.publications.length === 0 ? (
                    <EmptyState
                      title="No public publications listed"
                      description="Published journal articles, books, book chapters, and conference papers appear here once synced or approved."
                    />
                  ) : (
                    <PublicPublicationsList publications={profile.publications} />
                  )}
                </section>
              )}

              {activeSection === 'projects' && (
                <section className="anveshan-portfolio-section-card">
                  {(profile.projects?.length ?? 0) > 0 ? (
                    <div className="anveshan-portfolio-kv-grid">
                      {profile.projects!.map((pr) => (
                        <Card key={pr.id}>
                          <div className="flex items-start justify-between gap-2">
                            <div className="font-semibold text-sm text-slate-900">{pr.title}</div>
                            <Badge variant={pr.status === 'ONGOING' ? 'info' : 'success'} size="sm">
                              {pr.status}
                            </Badge>
                          </div>
                          <div className="mt-1.5 text-xs text-slate-600 space-y-0.5">
                            <div>
                              Funding Agency: <strong>{pr.funding_agency}</strong>
                            </div>
                            <div>Role: {pr.role.replace(/_/g, ' ')}</div>
                            {pr.sanctioned_amount && (
                              <div>
                                Sanctioned Amount: {pr.currency || 'INR'} {pr.sanctioned_amount}
                              </div>
                            )}
                            {pr.duration && <div>Duration: {pr.duration}</div>}
                          </div>
                        </Card>
                      ))}
                    </div>
                  ) : (
                    <EmptyState
                      title="No public projects or grants"
                      description="Approved research projects and grants appear here once published."
                    />
                  )}
                </section>
              )}

              {activeSection === 'ip' && (
                <section className="anveshan-portfolio-section-card">
                  {(profile.patents?.length ?? 0) +
                    (profile.copyrights?.length ?? 0) +
                    (profile.consultancies?.length ?? 0) >
                  0 ? (
                    <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
                      {(profile.patents?.length ?? 0) > 0 && (
                        <div>
                          <div className="anveshan-portfolio-kv-label" style={{ marginBottom: '0.5rem' }}>
                            Patents ({profile.patents!.length})
                          </div>
                          <div className="anveshan-portfolio-kv-grid">
                            {profile.patents!.map((pt) => (
                              <div key={pt.id} className="anveshan-portfolio-section-card">
                                <div className="font-semibold text-sm text-slate-900">{pt.title}</div>
                                <div className="mt-1 text-xs text-slate-600">
                                  {pt.current_status} • {pt.country}
                                  {pt.patent_number ? ` • No: ${pt.patent_number}` : ''}
                                </div>
                              </div>
                            ))}
                          </div>
                        </div>
                      )}
                      {(profile.copyrights?.length ?? 0) > 0 && (
                        <div>
                          <div className="anveshan-portfolio-kv-label" style={{ marginBottom: '0.5rem' }}>
                            Copyrights ({profile.copyrights!.length})
                          </div>
                          <div className="anveshan-portfolio-kv-grid">
                            {profile.copyrights!.map((cp) => (
                              <div key={cp.id} className="anveshan-portfolio-section-card">
                                <div className="font-semibold text-sm text-slate-900">{cp.title}</div>
                                <div className="mt-1 text-xs text-slate-600">
                                  {cp.category}
                                  {cp.registration_number ? ` • Reg: ${cp.registration_number}` : ''}
                                </div>
                              </div>
                            ))}
                          </div>
                        </div>
                      )}
                      {(profile.consultancies?.length ?? 0) > 0 && (
                        <div>
                          <div className="anveshan-portfolio-kv-label" style={{ marginBottom: '0.5rem' }}>
                            Consultancy ({profile.consultancies!.length})
                          </div>
                          <div className="anveshan-portfolio-kv-grid">
                            {profile.consultancies!.map((cn) => (
                              <div key={cn.id} className="anveshan-portfolio-section-card">
                                <div className="font-semibold text-sm text-slate-900">{cn.title}</div>
                                <div className="mt-1 text-xs text-slate-600">
                                  {cn.organization} • {cn.supervisor_role}
                                  {cn.duration ? ` • ${cn.duration}` : ''}
                                </div>
                              </div>
                            ))}
                          </div>
                        </div>
                      )}
                    </div>
                  ) : (
                    <EmptyState
                      title="No public IP or consultancy records"
                      description="Approved patents, copyrights, and consultancies appear here once published."
                    />
                  )}
                </section>
              )}

              {activeSection === 'supervision' && (
                <section className="anveshan-portfolio-section-card">
                  {(profile.associated_scholars?.length ?? 0) +
                    (profile.historical_scholars?.length ?? 0) >
                  0 ? (
                    <div className="space-y-4">
                      {(
                        [
                          ['ONGOING', 'Ongoing Ph.D. Supervision'],
                          ['COMPLETE', 'Completed Ph.D. Supervision'],
                        ] as const
                      ).map(([grpKey, grpTitle]) => {
                        const isComp = (rawStatus?: string, compStatus?: string) => {
                          if (compStatus === 'COMPLETE' || compStatus === 'ONGOING') {
                            return compStatus === 'COMPLETE';
                          }
                          const st = (rawStatus || '').toUpperCase();
                          return st === 'AWARDED' || st === 'COMPLETED' || st === 'COMPLETE' || st === 'DEGREE_AWARDED';
                        };
                        const canon = profile.associated_scholars.filter((s) =>
                          grpKey === 'COMPLETE'
                            ? isComp(s.research_status, s.completion_status)
                            : !isComp(s.research_status, s.completion_status)
                        );
                        const hist = (profile.historical_scholars || []).filter((h) =>
                          grpKey === 'COMPLETE'
                            ? isComp(h.current_status, h.completion_status)
                            : !isComp(h.current_status, h.completion_status)
                        );
                        if (canon.length + hist.length === 0) return null;
                        return (
                          <div key={grpKey}>
                            <div className="anveshan-portfolio-kv-label" style={{ marginBottom: '0.5rem' }}>
                              {grpTitle} ({canon.length + hist.length})
                            </div>
                            <div className="space-y-2 text-xs">
                              {canon.map((sc) => {
                                const roleBadge = getSupervisionRoleBadge(sc.supervision_role);
                                return (
                                  <div
                                    key={`${sc.id}-${sc.supervision_role || 'none'}`}
                                    className="anveshan-portfolio-section-card flex flex-wrap justify-between gap-2"
                                  >
                                    <div>
                                      <div className="flex flex-wrap items-center gap-2">
                                        <Link
                                          to={`/anveshan/scholars/${sc.slug || sc.id}`}
                                          style={{ fontWeight: 700, color: '#0f2b48', textDecoration: 'none' }}
                                        >
                                          {sc.full_name}
                                        </Link>
                                        <Badge variant={roleBadge.variant} size="sm">
                                          {roleBadge.label}
                                        </Badge>
                                      </div>
                                      <div className="text-slate-600">
                                        {sc.research_area || '—'}
                                        {sc.batch ? ` • Batch: ${sc.batch}` : ''}
                                        {grpKey === 'COMPLETE' && sc.completion_year
                                          ? ` • Completed ${sc.completion_year}`
                                          : ''}
                                      </div>
                                    </div>
                                    <div className="flex items-center gap-1.5">
                                      <Badge variant="neutral" size="sm">
                                        Institutional Record
                                      </Badge>
                                      <Badge variant={grpKey === 'COMPLETE' ? 'success' : 'info'} size="sm">
                                        {grpKey === 'COMPLETE'
                                          ? sc.completion_year
                                            ? `Completed (${sc.completion_year})`
                                            : 'Completed'
                                          : SCHOLAR_STATUS_LABELS[sc.research_status] || 'Ongoing'}
                                      </Badge>
                                    </div>
                                  </div>
                                );
                              })}
                              {hist.map((hs) => {
                                const roleBadge = getSupervisionRoleBadge(hs.supervision_role);
                                return (
                                  <div
                                    key={hs.id}
                                    className="anveshan-portfolio-section-card flex flex-wrap justify-between gap-2"
                                  >
                                    <div>
                                      <div className="flex flex-wrap items-center gap-2">
                                        <span className="font-semibold text-slate-900">{hs.scholar_name}</span>
                                        <Badge variant={roleBadge.variant} size="sm">
                                          {roleBadge.label}
                                        </Badge>
                                      </div>
                                      <div className="text-slate-600">
                                        {hs.department || '—'}
                                        {hs.research_topic ? ` • ${hs.research_topic}` : ''}
                                        {grpKey === 'COMPLETE' && hs.completion_year
                                          ? ` • Completed ${hs.completion_year}`
                                          : ''}
                                      </div>
                                    </div>
                                    <div className="flex items-center gap-1.5">
                                      <Badge variant="neutral" size="sm">
                                        Historical / External
                                      </Badge>
                                      <Badge variant={grpKey === 'COMPLETE' ? 'success' : 'info'} size="sm">
                                        {grpKey === 'COMPLETE'
                                          ? hs.completion_year
                                            ? `Completed (${hs.completion_year})`
                                            : 'Completed'
                                          : 'Ongoing'}
                                      </Badge>
                                    </div>
                                  </div>
                                );
                              })}
                            </div>
                          </div>
                        );
                      })}
                    </div>
                  ) : (
                    <EmptyState
                      title="No public supervision records"
                      description="Approved doctoral scholars and historical supervision records appear here once published."
                    />
                  )}
                </section>
              )}

              {activeSection === 'awards' && (
                <section className="anveshan-portfolio-section-card">
                  {(profile.awards?.length ?? 0) +
                    (profile.fellowships?.length ?? 0) +
                    (profile.memberships?.length ?? 0) >
                    0 || profile.professional_recognitions ? (
                    <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
                      {profile.professional_recognitions && (
                        <div>
                          <div className="anveshan-portfolio-kv-label">Professional Recognitions</div>
                          <div className="anveshan-portfolio-kv-value">
                            {profile.professional_recognitions}
                          </div>
                        </div>
                      )}
                      {(profile.awards?.length ?? 0) > 0 && (
                        <div>
                          <div className="anveshan-portfolio-kv-label" style={{ marginBottom: '0.5rem' }}>
                            Awards ({profile.awards!.length})
                          </div>
                          <div className="anveshan-portfolio-kv-grid">
                            {profile.awards!.map((aw) => (
                              <div key={aw.id} className="anveshan-portfolio-section-card">
                                <div className="font-semibold text-sm text-slate-900">{aw.award_name}</div>
                                <div className="mt-1 text-xs text-slate-600">
                                  {aw.awarding_organization} • {aw.award_year}
                                </div>
                              </div>
                            ))}
                          </div>
                        </div>
                      )}
                      {(profile.fellowships?.length ?? 0) > 0 && (
                        <div>
                          <div className="anveshan-portfolio-kv-label" style={{ marginBottom: '0.5rem' }}>
                            Fellowships ({profile.fellowships!.length})
                          </div>
                          <div className="anveshan-portfolio-kv-grid">
                            {profile.fellowships!.map((fw) => (
                              <div key={fw.id} className="anveshan-portfolio-section-card">
                                <div className="font-semibold text-sm text-slate-900">
                                  {fw.fellowship_name}
                                </div>
                                <div className="mt-1 text-xs text-slate-600">
                                  {fw.funding_organization} • {fw.award_year}
                                  {fw.duration ? ` • ${fw.duration}` : ''}
                                </div>
                              </div>
                            ))}
                          </div>
                        </div>
                      )}
                      {(profile.memberships?.length ?? 0) > 0 && (
                        <div>
                          <div className="anveshan-portfolio-kv-label" style={{ marginBottom: '0.5rem' }}>
                            Professional Memberships ({profile.memberships!.length})
                          </div>
                          <div className="anveshan-portfolio-kv-grid">
                            {profile.memberships!.map((mb) => (
                              <div key={mb.id} className="anveshan-portfolio-section-card">
                                <div className="font-semibold text-sm text-slate-900">
                                  {mb.organization}
                                </div>
                                <div className="mt-1 text-xs text-slate-600">
                                  {mb.membership_type} • {mb.current_status}
                                </div>
                              </div>
                            ))}
                          </div>
                        </div>
                      )}
                    </div>
                  ) : (
                    <EmptyState
                      title="No public awards or memberships"
                      description="Approved academic awards, fellowships, and professional memberships appear here once published."
                    />
                  )}
                </section>
              )}

              {activeSection === 'trends' && (
                <div className="space-y-4">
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

                  {profile.google_scholar_metrics && (
                    <section
                      aria-label="Google Scholar Metrics"
                      className="anveshan-portfolio-section-card space-y-3"
                    >
                      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 pb-2">
                        <div>
                          <h3 className="text-sm font-semibold text-slate-900">
                            Google Scholar Metrics
                          </h3>
                          <p className="text-xs text-slate-500">
                            Source: Google Scholar (
                            {profile.google_scholar_metrics.retrieval_method === 'AUTOMATICALLY_FETCHED'
                              ? 'Automatically Fetched'
                              : 'Self-Reported'}
                            ) • Last Updated:{' '}
                            {new Date(profile.google_scholar_metrics.fetched_at).toLocaleDateString()}
                          </p>
                        </div>
                        <a
                          href={profile.google_scholar_metrics.profile_url}
                          target="_blank"
                          rel="noreferrer"
                          className="text-xs font-medium text-indigo-700 underline"
                        >
                          View Google Scholar Profile ↗
                        </a>
                      </div>

                      <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-6 text-xs">
                        <div className="rounded-lg border border-slate-200 bg-slate-50 p-3">
                          <div className="text-slate-500">Google Scholar H-index</div>
                          <div className="mt-1 text-base font-bold text-slate-900">
                            {profile.google_scholar_metrics.h_index_all ?? '—'}
                          </div>
                        </div>
                        <div className="rounded-lg border border-slate-200 bg-slate-50 p-3">
                          <div className="text-slate-500">Google Scholar H-index (Since 2021)</div>
                          <div className="mt-1 text-base font-bold text-slate-900">
                            {profile.google_scholar_metrics.h_index_since_2021 ?? '—'}
                          </div>
                        </div>
                        <div className="rounded-lg border border-slate-200 bg-slate-50 p-3">
                          <div className="text-slate-500">Total Citations (All)</div>
                          <div className="mt-1 text-base font-bold text-slate-900">
                            {profile.google_scholar_metrics.citations_all ?? '—'}
                          </div>
                        </div>
                        <div className="rounded-lg border border-slate-200 bg-slate-50 p-3">
                          <div className="text-slate-500">Total Citations (Since 2021)</div>
                          <div className="mt-1 text-base font-bold text-slate-900">
                            {profile.google_scholar_metrics.citations_since_2021 ?? '—'}
                          </div>
                        </div>
                        <div className="rounded-lg border border-slate-200 bg-slate-50 p-3">
                          <div className="text-slate-500">i10-index (All)</div>
                          <div className="mt-1 text-base font-bold text-slate-900">
                            {profile.google_scholar_metrics.i10_index_all ?? '—'}
                          </div>
                        </div>
                        <div className="rounded-lg border border-slate-200 bg-slate-50 p-3">
                          <div className="text-slate-500">i10-index (Since 2021)</div>
                          <div className="mt-1 text-base font-bold text-slate-900">
                            {profile.google_scholar_metrics.i10_index_since_2021 ?? '—'}
                          </div>
                        </div>
                      </div>
                    </section>
                  )}
                </div>
              )}

              {activeSection === 'talks' && (
                <SupervisorTalksSection talks={profile.talks || []} />
              )}

              {activeSection === 'reviews' && (
                <PublicScholarReviewsSection
                  reviews={reviews}
                  loading={reviewsLoading}
                  error={reviewsError}
                />
              )}

              {activeSection === 'cv' && (
                <section className="anveshan-portfolio-section-card" style={{ padding: profile.has_public_cv ? '0.5rem' : undefined }}>
                  {profile.has_public_cv ? (() => {
                    const baseCvUrl = `${config.apiBaseUrl}/modules/anveshan/public/supervisors/${encodeURIComponent(profile.slug || profile.id)}/cv`;
                    const versionQuery = profile.public_cv_updated_at
                      ? `v=${encodeURIComponent(profile.public_cv_updated_at)}`
                      : '';
                    const inlineCvUrl = versionQuery ? `${baseCvUrl}?${versionQuery}` : baseCvUrl;
                    const downloadCvUrl = versionQuery
                      ? `${baseCvUrl}?download=true&${versionQuery}`
                      : `${baseCvUrl}?download=true`;
                    return (
                      <PdfDocumentViewer
                        url={inlineCvUrl}
                        downloadUrl={downloadCvUrl}
                        title="Academic Curriculum Vitae"
                        updatedAt={profile.public_cv_updated_at}
                        filename={`${profile.slug || profile.id}-cv.pdf`}
                      />
                    );
                  })() : (
                    <EmptyState
                      title="System-Generated PII-Safe Academic CV Available"
                      description="Use the Download Generated Academic CV (PDF) button below to download the institutionally formatted, PII-safe Academic CV."
                    />
                  )}
                  <div style={{ marginTop: '0.75rem', display: 'flex', justifyContent: 'flex-end' }}>
                    <a
                      href={`${config.apiBaseUrl}/modules/anveshan/public/supervisors/${encodeURIComponent(profile.slug || profile.id)}/generated-cv?download=true`}
                      target="_blank"
                      rel="noreferrer"
                      className="vyasa-btn vyasa-btn--outline vyasa-btn--sm"
                    >
                      Download Generated Academic CV (PDF)
                    </a>
                  </div>
                </section>
              )}
        </>
      )}
    </AnveshanPublicProfileWorkspace>
  );
};

export const AnveshanPublicSupervisorProfilePage: React.FC = () => {
  const { supervisorIdOrSlug } = useParams<{ supervisorIdOrSlug: string }>();
  const [profile, setProfile] = useState<PublicSupervisorProfile | null>(null);
  const [loading, setLoading] = useState(true);
  const [errMsg, setErrMsg] = useState<string | null>(null);

  const loadProfile = useCallback(async () => {
    if (!supervisorIdOrSlug) return;
    setLoading(true);
    setErrMsg(null);
    try {
      const res = await anveshanService.getPublicSupervisorProfile(supervisorIdOrSlug);
      setProfile(res);
    } catch (err: any) {
      setProfile(null);
      setErrMsg(
        err?.response?.data?.message || err?.message || 'Public supervisor profile unavailable.'
      );
    } finally {
      setLoading(false);
    }
  }, [supervisorIdOrSlug]);

  useEffect(() => {
    void loadProfile();
  }, [loadProfile]);

  return (
    <AnveshanPublicSupervisorPortfolioView
      profile={profile}
      loading={loading}
      errMsg={errMsg}
      onReload={loadProfile}
      idOrSlug={supervisorIdOrSlug}
    />
  );
};
