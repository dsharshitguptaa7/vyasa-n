import React, { useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import { Badge, Button, Card, EmptyState } from '@vyasa/ui';
import { PublicAcademicAvatar } from './AnveshanPublicCards';
import { PublicAnveshanRepository } from '../types/publicRepository';
import { PublicResearcherSummary } from '../types/scopus';
import { SCHOLAR_STATUS_LABELS } from '../types/scholars';

export type SearchEntityType =
  | 'ALL'
  | 'RESEARCHER'
  | 'SUPERVISOR'
  | 'SCHOLAR'
  | 'PUBLICATION';

interface UnifiedSearchResultItem {
  key: string;
  entityType: Exclude<SearchEntityType, 'ALL'>;
  categoryLabel: string;
  title: string;
  subtitle?: string | null;
  department?: string | null;
  institution?: string | null;
  photoUrl?: string | null;
  scopusVerified?: boolean;
  scopusId?: string | null;
  sourceBadge?: string | null;
  year?: number | null;
  profileTo?: string | null;
  externalHref?: string | null;
}

export interface AnveshanInlineSearchResultsProps {
  query: string;
  entityType: SearchEntityType;
  onChangeEntityType: (type: SearchEntityType) => void;
  data: PublicAnveshanRepository | null;
  loading: boolean;
  errorMessage: string | null;
  onReset: () => void;
  onOpenPublicationsSection?: () => void;
}

const INITIAL_LIMIT = 12;

export const AnveshanInlineSearchResults: React.FC<AnveshanInlineSearchResultsProps> = ({
  query,
  entityType,
  onChangeEntityType,
  data,
  loading,
  errorMessage,
  onReset,
  onOpenPublicationsSection,
}) => {
  const [visibleLimit, setVisibleLimit] = useState(INITIAL_LIMIT);

  const { allItems, counts } = useMemo(() => {
    const items: UnifiedSearchResultItem[] = [];
    const seenSupervisorIds = new Set<string>();

    const allSupCards = [
      ...(data?.supervisors || []),
      ...(data?.faculty_researchers || []),
    ];
    for (const sup of allSupCards) {
      seenSupervisorIds.add(sup.id);
      const isFaculty = sup.faculty_category === 'FACULTY_RESEARCHER';
      items.push({
        key: `sup-${sup.id}`,
        entityType: 'SUPERVISOR',
        categoryLabel: isFaculty ? 'Faculty Researcher' : 'Supervisor',
        title: sup.full_name,
        subtitle: sup.designation || (isFaculty ? 'Faculty Researcher' : 'Ph.D. Research Supervisor'),
        department: sup.department_or_subject,
        institution: [sup.research_centre_name, sup.campus_or_college].filter(Boolean).join(' • ') || null,
        photoUrl: sup.photo_url,
        scopusVerified: sup.scopus_verified,
        scopusId: sup.scopus_verified ? sup.verified_scopus_id : null,
        profileTo: `/anveshan/supervisors/${sup.slug || sup.id}`,
      });
    }

    for (const sch of data?.scholars || []) {
      items.push({
        key: `sch-${sch.id}`,
        entityType: 'SCHOLAR',
        categoryLabel: 'Research Scholar',
        title: sch.full_name,
        subtitle: SCHOLAR_STATUS_LABELS[sch.research_status] || sch.research_status,
        department: sch.subject_name || sch.department,
        institution: [sch.research_centre_name, sch.campus_or_college].filter(Boolean).join(' • ') || null,
        photoUrl: sch.photo_url,
        scopusVerified: sch.scopus_verified,
        scopusId: sch.scopus_verified ? sch.verified_scopus_id : null,
        profileTo: `/anveshan/scholars/${sch.slug || sch.id}`,
      });
    }

    const scopusProfiles = (data?.scopus_profiles || []) as unknown as PublicResearcherSummary[];
    for (const res of scopusProfiles) {
      // Avoid duplicate card in ALL view if the same canonical supervisor is already listed
      if (entityType === 'ALL' && res.supervisor_id && seenSupervisorIds.has(res.supervisor_id)) {
        continue;
      }
      const isDualOrSupervisor =
        Boolean(res.supervisor_id) &&
        (res.directory_role === 'SUPERVISOR' || res.directory_role === 'SCHOLAR_AND_SUPERVISOR');
      items.push({
        key: `res-${res.scholar_id}-${res.scopus_author_id}`,
        entityType: 'RESEARCHER',
        categoryLabel: 'Researcher',
        title: res.full_name,
        subtitle:
          res.designation ||
          (res.directory_role === 'SCHOLAR_AND_SUPERVISOR'
            ? 'Supervisor & Research Scholar'
            : SCHOLAR_STATUS_LABELS[res.research_status] || res.research_status),
        department: res.subject_name || res.department,
        institution: [res.research_centre_name, res.campus_or_college].filter(Boolean).join(' • ') || null,
        scopusVerified: true,
        scopusId: res.scopus_author_id,
        profileTo: isDualOrSupervisor
          ? `/anveshan/supervisors/${res.supervisor_id}`
          : `/anveshan/researchers/${res.scholar_id}`,
      });
    }

    for (const pub of data?.publications || []) {
      const dest = pub.external_url || (pub.doi ? `https://doi.org/${pub.doi}` : null);
      items.push({
        key: `pub-${pub.id}`,
        entityType: 'PUBLICATION',
        categoryLabel: 'Publication',
        title: pub.title,
        subtitle: [pub.authors_display, pub.source_title].filter(Boolean).join(' • ') || null,
        department: pub.category || null,
        institution: pub.attribution || null,
        scopusVerified: pub.source === 'SCOPUS',
        sourceBadge: pub.source === 'SCOPUS' ? 'Scopus Indexed' : 'SAMIKSHA Published',
        year: pub.year,
        externalHref: dest,
      });
    }

    const c = {
      ALL: items.length,
      SUPERVISOR: items.filter((i) => i.entityType === 'SUPERVISOR').length,
      SCHOLAR: items.filter((i) => i.entityType === 'SCHOLAR').length,
      RESEARCHER: items.filter((i) => i.entityType === 'RESEARCHER').length,
      PUBLICATION: items.filter((i) => i.entityType === 'PUBLICATION').length,
    };

    return { allItems: items, counts: c };
  }, [data, entityType]);

  const filteredItems = useMemo(() => {
    if (entityType === 'ALL') return allItems;
    return allItems.filter((item) => item.entityType === entityType);
  }, [allItems, entityType]);

  const visibleItems = filteredItems.slice(0, visibleLimit);

  return (
    <section
      id="anveshan-inline-search-results"
      data-testid="inline-search-results"
      aria-label="Search Results"
      className="anveshan-inline-results"
    >
      <div className="anveshan-inline-results-header">
        <div>
          <h2 className="anveshan-inline-results-title">
            Search Results
            {query ? ` for “${query}”` : ''}
          </h2>
          <p className="anveshan-inline-results-sub">
            {loading
              ? 'Searching public SHODHSETU repository records...'
              : `${filteredItems.length} matching ${filteredItems.length === 1 ? 'record' : 'records'} found`}
          </p>
        </div>

        <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.45rem', alignItems: 'center' }}>
          {(
            [
              ['ALL', `All (${counts.ALL})`],
              ['RESEARCHER', `Researchers (${counts.RESEARCHER})`],
              ['SUPERVISOR', `Supervisors (${counts.SUPERVISOR})`],
              ['SCHOLAR', `Scholars (${counts.SCHOLAR})`],
              ['PUBLICATION', `Publications (${counts.PUBLICATION})`],
            ] as [SearchEntityType, string][]
          ).map(([val, lbl]) => (
            <button
              key={val}
              type="button"
              onClick={() => {
                onChangeEntityType(val);
                setVisibleLimit(INITIAL_LIMIT);
              }}
              className={`anveshan-section-pill ${
                entityType === val ? 'anveshan-section-pill--active' : ''
              }`}
            >
              {lbl}
            </button>
          ))}
          <Button type="button" size="sm" variant="outline" onClick={onReset}>
            Clear Search
          </Button>
        </div>
      </div>

      {errorMessage && (
        <div className="phd-banner-error" role="alert">
          {errorMessage}
        </div>
      )}

      {loading ? (
        <Card>
          <div style={{ padding: '1.75rem', textAlign: 'center', color: '#475569' }}>
            Searching verified researchers, supervisors, scholars, and publications...
          </div>
        </Card>
      ) : filteredItems.length === 0 ? (
        <EmptyState
          title="No matching public records found"
          description="Try another name, department, research topic, publication title, or verified Scopus Author ID, or adjust your active filters."
          action={
            <Button type="button" size="sm" variant="outline" onClick={onReset}>
              Reset Search &amp; Filters
            </Button>
          }
        />
      ) : (
        <>
          <div className="anveshan-inline-results-grid">
            {visibleItems.map((item) => (
              <Card key={item.key}>
                <div className="anveshan-inline-result-card">
                  <div style={{ display: 'flex', gap: '0.85rem', alignItems: 'flex-start' }}>
                    {item.entityType !== 'PUBLICATION' ? (
                      <PublicAcademicAvatar name={item.title} photoUrl={item.photoUrl} size={48} />
                    ) : (
                      <div
                        aria-hidden="true"
                        style={{
                          width: 48,
                          height: 48,
                          borderRadius: '10px',
                          background: '#fcf7eb',
                          border: '1px solid #ecdfba',
                          color: '#8f650e',
                          display: 'flex',
                          alignItems: 'center',
                          justifyContent: 'center',
                          fontWeight: 700,
                          fontSize: '0.78rem',
                          flexShrink: 0,
                        }}
                      >
                        PUB
                      </div>
                    )}

                    <div style={{ flex: 1, minWidth: 0 }}>
                      <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.35rem', marginBottom: '0.3rem' }}>
                        <Badge variant="info" size="sm">
                          {item.categoryLabel}
                        </Badge>
                        {item.scopusVerified && (
                          <Badge variant="success" size="sm">
                            {item.sourceBadge || 'Scopus Verified'}
                          </Badge>
                        )}
                        {!item.scopusVerified && item.sourceBadge && (
                          <Badge variant="warning" size="sm">
                            {item.sourceBadge}
                          </Badge>
                        )}
                        {item.year && (
                          <Badge variant="neutral" size="sm">
                            {item.year}
                          </Badge>
                        )}
                      </div>

                      <h3 className="anveshan-inline-result-title">{item.title}</h3>
                      {item.subtitle && (
                        <div className="anveshan-inline-result-meta">{item.subtitle}</div>
                      )}
                      {item.department && (
                        <div className="anveshan-inline-result-meta">
                          <strong>Department:</strong> {item.department}
                        </div>
                      )}
                      {item.institution && (
                        <div className="anveshan-inline-result-meta">{item.institution}</div>
                      )}
                      {item.scopusId && (
                        <div className="anveshan-inline-result-meta">
                          <strong>Scopus ID:</strong> {item.scopusId}
                        </div>
                      )}
                    </div>
                  </div>

                  <div className="anveshan-inline-result-actions">
                    {item.profileTo ? (
                      <Link
                        to={item.profileTo}
                        className="vyasa-btn vyasa-btn--primary vyasa-btn--sm"
                        style={{ textDecoration: 'none' }}
                      >
                        View Profile &rarr;
                      </Link>
                    ) : item.externalHref ? (
                      <a
                        href={item.externalHref}
                        target="_blank"
                        rel="noreferrer"
                        className="vyasa-btn vyasa-btn--primary vyasa-btn--sm"
                        style={{ textDecoration: 'none' }}
                      >
                        View Publication &rarr;
                      </a>
                    ) : (
                      <a
                        href="#publications"
                        onClick={() => onOpenPublicationsSection?.()}
                        className="vyasa-btn vyasa-btn--outline vyasa-btn--sm"
                        style={{ textDecoration: 'none' }}
                      >
                        View in Publications &rarr;
                      </a>
                    )}
                  </div>
                </div>
              </Card>
            ))}
          </div>

          {filteredItems.length > visibleLimit && (
            <div style={{ display: 'flex', justifyContent: 'center', marginTop: '0.85rem' }}>
              <Button
                type="button"
                size="sm"
                variant="outline"
                onClick={() => setVisibleLimit((prev) => prev + INITIAL_LIMIT)}
              >
                Show More Results ({filteredItems.length - visibleLimit} remaining)
              </Button>
            </div>
          )}
        </>
      )}
    </section>
  );
};
