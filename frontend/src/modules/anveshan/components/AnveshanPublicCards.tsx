import React, { useEffect, useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import { Badge, Button, Card, Modal } from '@vyasa/ui';
import { config } from '../../../config';
import { SCHOLAR_STATUS_LABELS } from '../types/scholars';
import {
  PublicAssociatedPublication,
  PublicScholarCard,
  PublicSupervisorCard,
} from '../types/publicRepository';
import { formatScholarDate } from '../pages/AnveshanResearchScholarsPage';

export const AnveshanPublicSubNav: React.FC<{
  active: 'repository' | 'supervisors' | 'scholars' | 'researchers';
}> = ({ active }) => {
  return (
    <div className="anveshan-subnav-bar" role="navigation" aria-label="SHODHSETU Sections">
      <Link to="/anveshan" aria-current={active === 'repository' ? 'page' : undefined}>
        <Button size="sm" variant={active === 'repository' ? 'primary' : 'outline'}>
          SHODHSETU Repository
        </Button>
      </Link>
      <Link to="/anveshan/supervisors" aria-current={active === 'supervisors' ? 'page' : undefined}>
        <Button size="sm" variant={active === 'supervisors' ? 'primary' : 'outline'}>
          Public Supervisor Directory
        </Button>
      </Link>
      <Link to="/anveshan/scholars" aria-current={active === 'scholars' ? 'page' : undefined}>
        <Button size="sm" variant={active === 'scholars' ? 'primary' : 'outline'}>
          Public Research Scholars
        </Button>
      </Link>
      <Link to="/anveshan/researchers" aria-current={active === 'researchers' ? 'page' : undefined}>
        <Button size="sm" variant={active === 'researchers' ? 'primary' : 'outline'}>
          Verified Scopus Profiles
        </Button>
      </Link>
      <Link to="/anveshan#publications">
        <Button size="sm" variant="outline">
          Publications Repository
        </Button>
      </Link>
    </div>
  );
};

export interface AnveshanBreadcrumbItem {
  label: string;
  to?: string;
}

export const AnveshanPublicPageHeader: React.FC<{
  active: 'repository' | 'supervisors' | 'scholars' | 'researchers';
  eyebrow: string;
  title: string;
  hindiTag?: string;
  description: string;
  breadcrumbs: AnveshanBreadcrumbItem[];
  actions?: React.ReactNode;
  showBreadcrumbs?: boolean;
}> = ({
  active,
  eyebrow,
  title,
  hindiTag,
  description,
  breadcrumbs,
  actions,
  showBreadcrumbs = false,
}) => {
  return (
    <>
      <nav className="anveshan-context-bar" aria-label="SHODHSETU Institutional Navigation">
        <div className="anveshan-context-nav">
          <Link
            to="/anveshan"
            aria-current={active === 'repository' ? 'page' : undefined}
            className={`anveshan-context-link ${
              active === 'repository' ? 'anveshan-context-link--active' : ''
            }`}
          >
            SHODHSETU Repository
          </Link>
          <Link
            to="/anveshan/supervisors"
            aria-current={active === 'supervisors' ? 'page' : undefined}
            className={`anveshan-context-link ${
              active === 'supervisors' ? 'anveshan-context-link--active' : ''
            }`}
          >
            Public Supervisor Directory
          </Link>
          <Link
            to="/anveshan/scholars"
            aria-current={active === 'scholars' ? 'page' : undefined}
            className={`anveshan-context-link ${
              active === 'scholars' ? 'anveshan-context-link--active' : ''
            }`}
          >
            Public Research Scholars
          </Link>
          <Link
            to="/anveshan/researchers"
            aria-current={active === 'researchers' ? 'page' : undefined}
            className={`anveshan-context-link ${
              active === 'researchers' ? 'anveshan-context-link--active' : ''
            }`}
          >
            Verified Scopus Profiles
          </Link>
          <Link to="/anveshan#publications" className="anveshan-context-link">
            Publications
          </Link>
        </div>

        <Link to="/" className="anveshan-back-link">
          &larr; Back to VYASAᴺ
        </Link>
      </nav>

      <header className="anveshan-subpage-banner">
        <div className="anveshan-subpage-banner-top">
          <div>
            <div className="anveshan-subpage-eyebrow">
              <span>शोधसेतु · SHODHSETU</span>
              <span aria-hidden="true">|</span>
              <span>{eyebrow}</span>
            </div>
            <div style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: '0.65rem' }}>
              <h1 className="anveshan-subpage-title">{title}</h1>
              {hindiTag && <span className="anveshan-brand-badge">{hindiTag}</span>}
            </div>
            <p className="anveshan-subpage-desc">{description}</p>
          </div>
          {actions && <div style={{ display: 'flex', gap: '0.5rem', flexWrap: 'wrap' }}>{actions}</div>}
        </div>
      </header>

      {showBreadcrumbs && (
        <nav className="anveshan-breadcrumbs" aria-label="Breadcrumb">
          {breadcrumbs.map((crumb, idx) => (
            <React.Fragment key={`${crumb.label}-${idx}`}>
              {idx > 0 && <span aria-hidden="true">/</span>}
              {crumb.to ? (
                <Link to={crumb.to}>{crumb.label}</Link>
              ) : (
                <span aria-current="page" style={{ fontWeight: 700, color: '#0f2b48' }}>
                  {crumb.label}
                </span>
              )}
            </React.Fragment>
          ))}
        </nav>
      )}
    </>
  );
};

export const AnveshanPaginationBar: React.FC<{
  page: number;
  totalPages: number;
  totalItems: number;
  itemLabel: string;
  onPageChange: (nextPage: number) => void;
}> = ({ page, totalPages, totalItems, itemLabel, onPageChange }) => {
  if (totalPages <= 1) return null;
  return (
    <div className="anveshan-pagination-bar">
      <span>
        Page <strong>{page}</strong> of <strong>{totalPages}</strong> ({totalItems} {itemLabel})
      </span>
      <div className="anveshan-pagination-controls">
        <button
          type="button"
          className="vyasa-btn vyasa-btn--outline vyasa-btn--sm"
          disabled={page <= 1}
          onClick={() => onPageChange(Math.max(1, page - 1))}
        >
          &larr; Previous
        </button>
        <button
          type="button"
          className="vyasa-btn vyasa-btn--outline vyasa-btn--sm"
          disabled={page >= totalPages}
          onClick={() => onPageChange(Math.min(totalPages, page + 1))}
        >
          Next &rarr;
        </button>
      </div>
    </div>
  );
};

export function resolvePublicPhotoUrl(photoUrl?: string | null): string | null {
  if (!photoUrl) return null;
  const trimmed = photoUrl.trim();
  if (!trimmed) return null;
  if (trimmed.startsWith('/api/')) {
    return `${config.apiBaseUrl}${trimmed.slice(4)}`;
  }
  return trimmed;
}

export const PublicAcademicAvatar: React.FC<{
  name: string;
  photoUrl?: string | null;
  size?: number;
}> = ({ name, photoUrl, size = 56 }) => {
  const resolvedUrl = resolvePublicPhotoUrl(photoUrl);
  const [imgError, setImgError] = useState(false);

  useEffect(() => {
    setImgError(false);
  }, [resolvedUrl]);

  const initials = name
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((p) => p[0]?.toUpperCase() || '')
    .join('');

  if (resolvedUrl && !imgError) {
    return (
      <img
        src={resolvedUrl}
        alt={name}
        onError={() => setImgError(true)}
        style={{
          width: size,
          height: size,
          aspectRatio: '1 / 1',
          borderRadius: '9999px',
          objectFit: 'cover',
          border: '2px solid #cbd5e1',
          flexShrink: 0,
        }}
      />
    );
  }

  return (
    <div
      aria-hidden="true"
      style={{
        width: size,
        height: size,
        borderRadius: '9999px',
        background: 'linear-gradient(135deg, #0f2b48 0%, #1d4ed8 100%)',
        color: '#ffffff',
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'center',
        fontWeight: 700,
        fontSize: Math.max(14, Math.round(size * 0.34)),
        flexShrink: 0,
      }}
    >
      {initials || 'VY'}
    </div>
  );
};

export const PublicSupervisorCardView: React.FC<{ supervisor: PublicSupervisorCard }> = ({
  supervisor,
}) => {
  const profileUrl = `/anveshan/supervisors/${supervisor.slug || supervisor.id}`;

  return (
    <Card>
      <div style={{ display: 'flex', flexDirection: 'column', gap: '0.75rem', height: '100%' }}>
        <div style={{ display: 'flex', gap: '0.85rem', alignItems: 'center' }}>
          <PublicAcademicAvatar name={supervisor.full_name} photoUrl={supervisor.photo_url} size={56} />
          <div style={{ minWidth: 0 }}>
            <Link
              to={profileUrl}
              style={{
                fontWeight: 700,
                fontSize: '1.05rem',
                color: '#0f2b48',
                textDecoration: 'none',
                display: 'inline-block',
              }}
            >
              {supervisor.full_name}
            </Link>
            <div style={{ fontSize: '0.84rem', color: '#475569' }}>
              {supervisor.designation || 'Research Supervisor'}
              {supervisor.department_or_subject ? ` • ${supervisor.department_or_subject}` : ''}
            </div>
            <div style={{ fontSize: '0.78rem', color: '#64748b' }}>
              {supervisor.research_centre_name || 'University Research Centre'}
              {supervisor.campus_or_college ? ` • ${supervisor.campus_or_college}` : ''}
            </div>
          </div>
        </div>

        <div style={{ display: 'flex', gap: '0.35rem', flexWrap: 'wrap' }}>
          <Badge variant="info" size="sm">
            Verified University Record
          </Badge>
          {supervisor.scopus_verified && supervisor.verified_scopus_id && (
            <Badge variant="success" size="sm">
              Scopus: {supervisor.verified_scopus_id}
            </Badge>
          )}
          <Badge variant="neutral" size="sm">
            {supervisor.public_scholars_count}{' '}
            {supervisor.public_scholars_count === 1 ? 'Scholar' : 'Scholars'}
          </Badge>
        </div>

        {supervisor.academic_qualifications && (
          <div style={{ fontSize: '0.82rem', color: '#334155' }}>
            <strong>Qualifications:</strong> {supervisor.academic_qualifications}
          </div>
        )}

        {supervisor.research_interests && (
          <div style={{ fontSize: '0.82rem', color: '#334155' }}>
            <strong>Research Interests:</strong> {supervisor.research_interests}
          </div>
        )}

        {supervisor.scopus_verified && (
          <div
            style={{
              background: '#f8fafc',
              border: '1px solid #e2e8f0',
              borderRadius: '8px',
              padding: '0.6rem 0.75rem',
              fontSize: '0.8rem',
              color: '#334155',
            }}
          >
            <div style={{ display: 'flex', justifyContent: 'space-between', gap: '0.5rem', flexWrap: 'wrap' }}>
              <span>
                Publications: <strong>{supervisor.total_publications ?? 'N/A'}</strong>
              </span>
              <span>
                Citations: <strong>{supervisor.total_citations ?? 'N/A'}</strong>
              </span>
              <span>
                h-index: <strong>{supervisor.h_index ?? 'N/A'}</strong>
              </span>
            </div>
            <div style={{ fontSize: '0.72rem', color: '#64748b', marginTop: '0.25rem' }}>
              {supervisor.attribution || 'Source: Scopus (Elsevier)'}
            </div>
          </div>
        )}

        <div style={{ marginTop: 'auto', display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
          <Link to={profileUrl}>
            <Button variant="outline" size="sm">
              View Public Profile
            </Button>
          </Link>
          {supervisor.scopus_verified && supervisor.scopus_profile_url && (
            <a
              href={supervisor.scopus_profile_url}
              target="_blank"
              rel="noreferrer"
              style={{ fontSize: '0.78rem', color: '#1d4ed8' }}
            >
              Scopus Profile &rarr;
            </a>
          )}
        </div>
      </div>
    </Card>
  );
};

export const PublicScholarCardView: React.FC<{ scholar: PublicScholarCard }> = ({ scholar }) => {
  const profileUrl = `/anveshan/scholars/${scholar.slug || scholar.id}`;
  const statusLabel = SCHOLAR_STATUS_LABELS[scholar.research_status] || scholar.research_status;
  const isCompleted = scholar.research_status === 'AWARDED' || scholar.research_status === 'COMPLETED';

  return (
    <Card>
      <div style={{ display: 'flex', flexDirection: 'column', gap: '0.75rem', height: '100%' }}>
        <div style={{ display: 'flex', gap: '0.85rem', alignItems: 'center' }}>
          <PublicAcademicAvatar name={scholar.full_name} photoUrl={scholar.photo_url} size={52} />
          <div style={{ minWidth: 0 }}>
            <Link
              to={profileUrl}
              style={{
                fontWeight: 700,
                fontSize: '1.02rem',
                color: '#0f2b48',
                textDecoration: 'none',
                display: 'inline-block',
              }}
            >
              {scholar.full_name}
            </Link>
            <div style={{ fontSize: '0.82rem', color: '#475569' }}>
              {scholar.subject_name || scholar.department || 'Research Scholar'}
              {scholar.registration_year ? ` • Reg. Year ${scholar.registration_year}` : ''}
            </div>
            <div style={{ fontSize: '0.78rem', color: '#64748b' }}>
              {scholar.research_centre_name || 'University Research Centre'}
              {scholar.campus_or_college ? ` • ${scholar.campus_or_college}` : ''}
            </div>
          </div>
        </div>

        <div style={{ display: 'flex', gap: '0.35rem', flexWrap: 'wrap' }}>
          <Badge variant={isCompleted ? 'success' : 'info'} size="sm">
            {statusLabel}
          </Badge>
          {scholar.scopus_verified && scholar.verified_scopus_id && (
            <Badge variant="success" size="sm">
              Scopus: {scholar.verified_scopus_id}
            </Badge>
          )}
          {scholar.award_year && (
            <Badge variant="warning" size="sm">
              Awarded {scholar.award_year}
            </Badge>
          )}
        </div>

        {scholar.research_area && (
          <div style={{ fontSize: '0.83rem', color: '#1e293b' }}>
            <strong>Research Area:</strong> {scholar.research_area}
          </div>
        )}

        {(scholar.supervisor_name || scholar.co_supervisor_name) && (
          <div style={{ fontSize: '0.8rem', color: '#475569' }}>
            {scholar.supervisor_name && (
              <div>
                <strong>Supervisor:</strong>{' '}
                {scholar.supervisor_public_slug ? (
                  <Link
                    to={`/anveshan/supervisors/${scholar.supervisor_public_slug}`}
                    style={{ color: '#1d4ed8' }}
                  >
                    {scholar.supervisor_name}
                  </Link>
                ) : (
                  scholar.supervisor_name
                )}
              </div>
            )}
            {scholar.co_supervisor_name && (
              <div>
                <strong>Co-Supervisor:</strong> {scholar.co_supervisor_name}
              </div>
            )}
          </div>
        )}

        {scholar.approved_achievements && (
          <div style={{ fontSize: '0.8rem', color: '#334155' }}>
            <strong>Approved Achievements:</strong> {scholar.approved_achievements}
          </div>
        )}

        {scholar.scopus_verified && (
          <div
            style={{
              background: '#f8fafc',
              border: '1px solid #e2e8f0',
              borderRadius: '8px',
              padding: '0.55rem 0.75rem',
              fontSize: '0.78rem',
              color: '#334155',
            }}
          >
            <div style={{ display: 'flex', justifyContent: 'space-between', gap: '0.5rem', flexWrap: 'wrap' }}>
              <span>
                Pubs: <strong>{scholar.total_publications ?? 'N/A'}</strong>
              </span>
              <span>
                Citations: <strong>{scholar.total_citations ?? 'N/A'}</strong>
              </span>
              <span>
                h-index: <strong>{scholar.h_index ?? 'N/A'}</strong>
              </span>
            </div>
            <div style={{ fontSize: '0.71rem', color: '#64748b', marginTop: '0.2rem' }}>
              {scholar.attribution || 'Source: Scopus (Elsevier)'}
            </div>
          </div>
        )}

        <div style={{ marginTop: 'auto', display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
          <Link to={profileUrl}>
            <Button variant="outline" size="sm">
              View Public Profile
            </Button>
          </Link>
          {scholar.scopus_verified && scholar.scopus_profile_url && (
            <a
              href={scholar.scopus_profile_url}
              target="_blank"
              rel="noreferrer"
              style={{ fontSize: '0.78rem', color: '#1d4ed8' }}
            >
              Scopus Profile &rarr;
            </a>
          )}
        </div>
      </div>
    </Card>
  );
};

type PubFilterType = 'ALL' | 'JOURNAL' | 'BOOK' | 'BOOK_CHAPTER' | 'CONFERENCE_PAPER';

function matchesPubCategory(pub: PublicAssociatedPublication, filter: PubFilterType): boolean {
  if (filter === 'ALL') return true;
  const cat = (pub.category || '').trim().toUpperCase();
  if (filter === 'JOURNAL') {
    return cat === 'JOURNAL' || cat === 'ARTICLE' || cat === 'REVIEW' || cat === '';
  }
  if (filter === 'BOOK') {
    return cat === 'BOOK';
  }
  if (filter === 'BOOK_CHAPTER') {
    return cat === 'BOOK_CHAPTER' || cat === 'BOOK CHAPTER' || cat === 'CHAPTER';
  }
  if (filter === 'CONFERENCE_PAPER') {
    return cat === 'CONFERENCE_PAPER' || cat === 'CONFERENCE PAPER' || cat === 'CONFERENCE';
  }
  return true;
}

export const PublicPublicationsList: React.FC<{
  publications: PublicAssociatedPublication[];
  emptyMessage?: string;
  pageSize?: number;
  showCategoryTabs?: boolean;
}> = ({
  publications,
  emptyMessage = 'No approved public publications available yet.',
  pageSize = 10,
  showCategoryTabs = true,
}) => {
  const [pubTypeFilter, setPubTypeFilter] = useState<PubFilterType>('ALL');
  const [sourceFilter, setSourceFilter] = useState<'ALL' | 'SAMIKSHA_CMS' | 'SCOPUS' | 'MANUAL'>('SCOPUS');
  const [yearFilter, setYearFilter] = useState<string>('');
  const [query, setQuery] = useState('');
  const [sortBy, setSortBy] = useState<'year_desc' | 'year_asc' | 'citations_desc' | 'title_asc'>(
    'year_desc'
  );
  const [page, setPage] = useState(1);
  const [selectedPub, setSelectedPub] = useState<PublicAssociatedPublication | null>(null);

  const handleSourceChange = (nextSource: 'ALL' | 'SAMIKSHA_CMS' | 'SCOPUS' | 'MANUAL') => {
    setSourceFilter(nextSource);
    setPage(1);
  };

  const pubCounts = useMemo(() => {
    return {
      ALL: publications.length,
      JOURNAL: publications.filter((p) => matchesPubCategory(p, 'JOURNAL')).length,
      BOOK: publications.filter((p) => matchesPubCategory(p, 'BOOK')).length,
      BOOK_CHAPTER: publications.filter((p) => matchesPubCategory(p, 'BOOK_CHAPTER')).length,
      CONFERENCE_PAPER: publications.filter((p) => matchesPubCategory(p, 'CONFERENCE_PAPER')).length,
    };
  }, [publications]);

  const availableYears = useMemo(() => {
    const yrs = Array.from(
      new Set(publications.map((p) => p.year).filter((y): y is number => typeof y === 'number'))
    );
    return yrs.sort((a, b) => b - a);
  }, [publications]);

  const samikshaCount = publications.filter((p) => p.source === 'SAMIKSHA_CMS').length;
  const scopusCount = publications.filter((p) => p.source === 'SCOPUS').length;
  const manualCount = publications.filter((p) => p.source === 'MANUAL').length;
  const distinctSourceCount = [samikshaCount > 0, scopusCount > 0, manualCount > 0].filter(Boolean).length;

  const effectiveSourceFilter =
    sourceFilter === 'SCOPUS' && scopusCount === 0 ? 'ALL' : sourceFilter;

  const filteredPublications = useMemo(() => {
    const q = query.trim().toLowerCase();
    const list = publications.filter((p) => {
      if (showCategoryTabs && !matchesPubCategory(p, pubTypeFilter)) return false;
      if (effectiveSourceFilter !== 'ALL' && p.source !== effectiveSourceFilter) return false;
      if (yearFilter && String(p.year ?? '') !== yearFilter) return false;
      if (q) {
        const haystack = [
          p.title,
          p.authors_display,
          p.source_title,
          p.category,
          p.doi,
          p.year ? String(p.year) : '',
        ]
          .filter(Boolean)
          .join(' ')
          .toLowerCase();
        if (!haystack.includes(q)) return false;
      }
      return true;
    });

    return [...list].sort((a, b) => {
      if (sortBy === 'year_asc') return (a.year ?? 0) - (b.year ?? 0);
      if (sortBy === 'citations_desc') return (b.cited_by_count ?? -1) - (a.cited_by_count ?? -1);
      if (sortBy === 'title_asc') return a.title.localeCompare(b.title);
      return (b.year ?? 0) - (a.year ?? 0);
    });
  }, [publications, showCategoryTabs, pubTypeFilter, effectiveSourceFilter, yearFilter, query, sortBy]);

  if (!publications.length) {
    return (
      <div style={{ padding: '1rem', fontSize: '0.88rem', color: '#64748b' }}>
        {emptyMessage}
      </div>
    );
  }

  const totalPages = Math.max(1, Math.ceil(filteredPublications.length / pageSize));
  const safePage = Math.min(page, totalPages);
  const startIndex = (safePage - 1) * pageSize;
  const visiblePublications = filteredPublications.slice(startIndex, startIndex + pageSize);

  return (
    <div className="anveshan-pub-root">
      {showCategoryTabs && (
        <div
          role="tablist"
          aria-label="Publication Categories"
          data-testid="publications-subnav"
          className="anveshan-pub-tabs"
        >
          {(
            [
              ['ALL', 'All'],
              ['JOURNAL', 'Journal Articles'],
              ['BOOK', 'Books'],
              ['BOOK_CHAPTER', 'Book Chapters'],
              ['CONFERENCE_PAPER', 'Conference Papers'],
            ] as [PubFilterType, string][]
          ).map(([val, lbl]) => {
            const selected = pubTypeFilter === val;
            const count = pubCounts[val];
            return (
              <button
                key={val}
                role="tab"
                type="button"
                aria-selected={selected}
                aria-label={`${lbl} (${count})`}
                onClick={() => {
                  setPubTypeFilter(val);
                  setPage(1);
                }}
                className={`anveshan-pub-tab ${selected ? 'is-active' : ''}`}
              >
                <span>{lbl}</span>
                <span className="anveshan-pub-tab-count">{count}</span>
              </button>
            );
          })}
        </div>
      )}

      {publications.length > 1 && (
        <div className="anveshan-pub-filterbar">
          {distinctSourceCount > 1 && (
            <div className="anveshan-pub-pills" role="group" aria-label="Filter publications by source">
              {scopusCount > 0 && (
                <Button
                  type="button"
                  size="sm"
                  variant={effectiveSourceFilter === 'SCOPUS' ? 'primary' : 'outline'}
                  aria-pressed={effectiveSourceFilter === 'SCOPUS'}
                  onClick={() => handleSourceChange('SCOPUS')}
                >
                  Scopus Verified ({scopusCount})
                </Button>
              )}
              {manualCount > 0 && (
                <Button
                  type="button"
                  size="sm"
                  variant={effectiveSourceFilter === 'MANUAL' ? 'primary' : 'outline'}
                  aria-pressed={effectiveSourceFilter === 'MANUAL'}
                  onClick={() => handleSourceChange('MANUAL')}
                >
                  Self-Reported ({manualCount})
                </Button>
              )}
              {samikshaCount > 0 && (
                <Button
                  type="button"
                  size="sm"
                  variant={effectiveSourceFilter === 'SAMIKSHA_CMS' ? 'primary' : 'outline'}
                  aria-pressed={effectiveSourceFilter === 'SAMIKSHA_CMS'}
                  onClick={() => handleSourceChange('SAMIKSHA_CMS')}
                >
                  SAMIKSHA ({samikshaCount})
                </Button>
              )}
              <Button
                type="button"
                size="sm"
                variant={effectiveSourceFilter === 'ALL' ? 'primary' : 'outline'}
                aria-pressed={effectiveSourceFilter === 'ALL'}
                onClick={() => handleSourceChange('ALL')}
              >
                All Sources ({publications.length})
              </Button>
            </div>
          )}

          <div className="anveshan-pub-filterbar-row">
            <div className="anveshan-pub-search-wrap">
              <svg
                width="15"
                height="15"
                viewBox="0 0 24 24"
                fill="none"
                stroke="currentColor"
                strokeWidth="2"
                strokeLinecap="round"
                strokeLinejoin="round"
                className="anveshan-pub-search-icon"
                aria-hidden="true"
              >
                <circle cx="11" cy="11" r="8" />
                <path d="m21 21-4.3-4.3" />
              </svg>
              <input
                type="search"
                className="anveshan-pub-search-input"
                aria-label="Filter publications list"
                placeholder="Search title, author, year, DOI..."
                value={query}
                onChange={(e) => {
                  setQuery(e.target.value);
                  setPage(1);
                }}
              />
            </div>
            <div className="anveshan-pub-select-group">
              {availableYears.length > 0 && (
                <select
                  className="anveshan-pub-select"
                  aria-label="Filter publications by year"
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
              )}
              <select
                className="anveshan-pub-select"
                aria-label="Sort publications"
                value={sortBy}
                onChange={(e) => {
                  setSortBy(e.target.value as typeof sortBy);
                  setPage(1);
                }}
              >
                <option value="year_desc">Sort: Newest Year</option>
                <option value="year_asc">Sort: Oldest Year</option>
                <option value="citations_desc">Sort: Most Cited</option>
                <option value="title_asc">Sort: Title (A–Z)</option>
              </select>
            </div>
          </div>
        </div>
      )}

      {!visiblePublications.length ? (
        <div style={{ padding: '1.5rem', fontSize: '0.88rem', color: '#64748b', textAlign: 'center', border: '1px dashed #d9d2c5', borderRadius: '10px' }}>
          No publications match the current filter criteria.
        </div>
      ) : (
        <div className="anveshan-pub-cards-list">
          {visiblePublications.map((pub) => {
            const hasCitations = pub.cited_by_count !== null && pub.cited_by_count !== undefined;
            const citationCount = pub.cited_by_count ?? 0;
            return (
              <article key={`${pub.source}-${pub.id}`} className="anveshan-pub-card">
                <h4 className="anveshan-pub-card-title">{pub.title}</h4>
                <div className="anveshan-pub-card-badges">
                  <Badge
                    variant={pub.source === 'SCOPUS' ? 'success' : pub.source === 'SAMIKSHA_CMS' ? 'info' : 'neutral'}
                    size="sm"
                  >
                    {pub.source === 'SCOPUS'
                      ? 'Scopus Verified'
                      : pub.source === 'SAMIKSHA_CMS'
                      ? 'Institutional (SAMIKSHA)'
                      : 'Self-Reported'}
                  </Badge>
                  {pub.year && (
                    <Badge variant="neutral" size="sm">
                      {pub.year}
                    </Badge>
                  )}
                  {hasCitations && (
                    <span className={`anveshan-pub-citation-pill ${citationCount > 0 ? 'has-citations' : ''}`}>
                      {citationCount} {citationCount === 1 ? 'Citation' : 'Citations'}
                    </span>
                  )}
                </div>
                <div className="anveshan-pub-card-meta">
                  <span className="anveshan-pub-card-venue">
                    {pub.source_title || pub.category || 'Academic Publication'}
                  </span>
                  {pub.authors_display ? ` • ${pub.authors_display}` : ''}
                </div>
                <div className="anveshan-pub-card-footer">
                  <div className="anveshan-pub-card-links">
                    {pub.doi && (
                      <a
                        href={`https://doi.org/${pub.doi.replace(/^https?:\/\/(dx\.)?doi\.org\//i, '')}`}
                        target="_blank"
                        rel="noreferrer"
                        className="anveshan-pub-link"
                      >
                        DOI: {pub.doi}
                      </a>
                    )}
                    {pub.external_url && (
                      <a
                        href={pub.external_url}
                        target="_blank"
                        rel="noreferrer"
                        className="anveshan-pub-link"
                      >
                        <span>View Source &rarr;</span>
                      </a>
                    )}
                  </div>
                  <Button type="button" size="sm" variant="outline" onClick={() => setSelectedPub(pub)}>
                    Details
                  </Button>
                </div>
              </article>
            );
          })}
        </div>
      )}

      {totalPages > 1 && (
        <div className="anveshan-pagination-bar">
          <span data-testid="pub-page-status">
            Page <strong>{safePage}</strong> of <strong>{totalPages}</strong> ({filteredPublications.length}{' '}
            works)
          </span>
          <div className="anveshan-pagination-controls">
            <button
              type="button"
              className="vyasa-btn vyasa-btn--outline vyasa-btn--sm"
              disabled={safePage <= 1}
              onClick={() => setPage((p) => Math.max(1, p - 1))}
            >
              &larr; Previous
            </button>
            <button
              type="button"
              className="vyasa-btn vyasa-btn--outline vyasa-btn--sm"
              disabled={safePage >= totalPages}
              onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
            >
              Next &rarr;
            </button>
          </div>
        </div>
      )}

      <Modal
        isOpen={Boolean(selectedPub)}
        onClose={() => setSelectedPub(null)}
        title="Publication Record Details"
        footer={
          <div style={{ display: 'flex', justifyContent: 'flex-end', gap: '0.5rem' }}>
            {selectedPub?.external_url && (
              <a href={selectedPub.external_url} target="_blank" rel="noreferrer">
                <Button variant="primary" size="sm">
                  Open External Record &rarr;
                </Button>
              </a>
            )}
            <Button variant="outline" size="sm" onClick={() => setSelectedPub(null)}>
              Close
            </Button>
          </div>
        }
      >
        {selectedPub && (
          <div style={{ display: 'flex', flexDirection: 'column', gap: '0.75rem', fontSize: '0.88rem' }}>
            <div>
              <Badge
                variant={
                  selectedPub.source === 'SCOPUS'
                    ? 'success'
                    : selectedPub.source === 'SAMIKSHA_CMS'
                    ? 'info'
                    : 'neutral'
                }
                size="sm"
              >
                {selectedPub.source === 'SCOPUS'
                  ? 'Scopus Verified'
                  : selectedPub.source === 'SAMIKSHA_CMS'
                  ? 'Institutional (SAMIKSHA)'
                  : 'Self-Reported'}
              </Badge>
            </div>
            <h4 style={{ margin: 0, fontSize: '1.05rem', color: '#0f2b48', lineHeight: 1.4 }}>
              {selectedPub.title}
            </h4>
            {selectedPub.authors_display && (
              <div>
                <strong>Authors:</strong> {selectedPub.authors_display}
              </div>
            )}
            <div>
              <strong>Journal / Venue:</strong> {selectedPub.source_title || selectedPub.category || '—'}
            </div>
            <div>
              <strong>Publication Year:</strong> {selectedPub.year ?? '—'}
            </div>
            {selectedPub.cited_by_count !== null && selectedPub.cited_by_count !== undefined && (
              <div>
                <strong>Citations:</strong> {selectedPub.cited_by_count}
              </div>
            )}
            {selectedPub.doi && (
              <div>
                <strong>DOI:</strong> {selectedPub.doi}
              </div>
            )}
            {selectedPub.attribution && (
              <div style={{ fontSize: '0.8rem', color: '#64748b' }}>
                <strong>Source Attribution:</strong> {selectedPub.attribution}
              </div>
            )}
          </div>
        )}
      </Modal>
    </div>
  );
};

export const PublicScopusMetricsPanel: React.FC<{
  scopusVerified: boolean;
  verifiedScopusId?: string | null;
  scopusProfileUrl?: string | null;
  orcid?: string | null;
  totalPublications?: number | null;
  scopusIndexedPublications?: number | null;
  totalAllPublications?: number | null;
  totalCitations?: number | null;
  hIndex?: number | null;
  subjectAreas?: string[];
  lastSyncAt?: string | null;
  attribution?: string | null;
}> = ({
  scopusVerified,
  verifiedScopusId,
  scopusProfileUrl,
  orcid,
  totalPublications,
  scopusIndexedPublications,
  totalAllPublications,
  totalCitations,
  hIndex,
  subjectAreas = [],
  lastSyncAt,
  attribution,
}) => {
  const effectiveScopusIndexed = scopusIndexedPublications ?? totalPublications;
  const effectiveTotalAll = totalAllPublications ?? effectiveScopusIndexed;
  if (!scopusVerified || !verifiedScopusId) {
    return (
      <Card>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '0.5rem' }}>
          <div>
            <strong style={{ color: '#0f2b48' }}>Scopus (Elsevier) Metrics</strong>
            <div style={{ fontSize: '0.82rem', color: '#64748b' }}>
              No manager-verified Scopus Author profile is currently published for this researcher.
            </div>
          </div>
          <Badge variant="neutral" size="sm">
            Scopus Not Published
          </Badge>
        </div>
      </Card>
    );
  }

  return (
    <Card>
      <div style={{ display: 'flex', flexDirection: 'column', gap: '0.9rem' }}>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '0.5rem' }}>
          <div>
            <strong style={{ fontSize: '1.02rem', color: '#0f2b48' }}>
              Verified Scopus Research Profile
            </strong>
            <div style={{ fontSize: '0.78rem', color: '#64748b' }}>
              {attribution || 'Source: Scopus (Elsevier)'} • Distinct from institutional record
            </div>
          </div>
          <div style={{ display: 'flex', gap: '0.5rem', alignItems: 'center', flexWrap: 'wrap' }}>
            <Badge variant="success" size="sm">
              Scopus ID: {verifiedScopusId}
            </Badge>
            {orcid && (
              <Badge variant="info" size="sm">
                ORCID: {orcid}
              </Badge>
            )}
            {scopusProfileUrl && (
              <a
                href={scopusProfileUrl}
                target="_blank"
                rel="noreferrer"
                style={{ fontSize: '0.82rem', color: '#1d4ed8', fontWeight: 600 }}
              >
                View on Scopus &rarr;
              </a>
            )}
          </div>
        </div>

        <div className="phd-kpi-grid">
          <div className="phd-kpi-card">
            <div className="phd-kpi-label">Total Publications</div>
            <div className="phd-kpi-value">{effectiveTotalAll ?? 'N/A'}</div>
          </div>
          <div className="phd-kpi-card">
            <div className="phd-kpi-label">Scopus Indexed Publications</div>
            <div className="phd-kpi-value">{effectiveScopusIndexed ?? 'N/A'}</div>
          </div>
          <div className="phd-kpi-card phd-kpi-card--teal">
            <div className="phd-kpi-label">Total Citations</div>
            <div className="phd-kpi-value">{totalCitations ?? 'N/A'}</div>
          </div>
          <div className="phd-kpi-card phd-kpi-card--gold">
            <div className="phd-kpi-label">H-Index</div>
            <div className="phd-kpi-value">{hIndex !== null && hIndex !== undefined ? hIndex : 'Unavailable'}</div>
          </div>
          <div className="phd-kpi-card phd-kpi-card--success">
            <div className="phd-kpi-label">Last Synced</div>
            <div className="phd-kpi-value" style={{ fontSize: '0.92rem' }}>
              {formatScholarDate(lastSyncAt)}
            </div>
          </div>
        </div>

        {subjectAreas.length > 0 && (
          <div style={{ display: 'flex', gap: '0.4rem', flexWrap: 'wrap', alignItems: 'center' }}>
            <span style={{ fontSize: '0.78rem', color: '#64748b', fontWeight: 600 }}>
              Scopus Subject Areas:
            </span>
            {subjectAreas.map((area) => (
              <Badge key={area} variant="neutral" size="sm">
                {area}
              </Badge>
            ))}
          </div>
        )}
      </div>
    </Card>
  );
};

export interface AcademicProfileTabItem<T extends string = string> {
  id: T;
  label: string;
}

export const AcademicProfileIdentityCard: React.FC<{
  fullName: string;
  photoUrl?: string | null;
  roleLine?: string | null;
  affiliationLine?: string | null;
  universityBadgeLabel?: string;
  scopusBadgeLabel?: string;
  extraBadges?: React.ReactNode;
  scopusVerified: boolean;
  verifiedScopusId?: string | null;
  scopusProfileUrl?: string | null;
  orcid?: string | null;
  wosResearcherId?: string | null;
  googleScholarUrl?: string | null;
  vidwanId?: string | null;
  vidwanUrl?: string | null;
  totalPublications?: number | null;
  scopusIndexedPublications?: number | null;
  totalAllPublications?: number | null;
  totalCitations?: number | null;
  hIndex?: number | null;
  lastSyncedAt?: string | null;
  attribution?: string | null;
  headerAction?: React.ReactNode;
}> = ({
  fullName,
  photoUrl,
  roleLine,
  affiliationLine,
  universityBadgeLabel = 'Verified University Record',
  scopusBadgeLabel = 'Scopus Verified',
  extraBadges,
  scopusVerified,
  verifiedScopusId,
  scopusProfileUrl,
  orcid,
  wosResearcherId,
  googleScholarUrl,
  vidwanId,
  vidwanUrl,
  totalPublications,
  scopusIndexedPublications,
  totalAllPublications,
  totalCitations,
  hIndex,
  lastSyncedAt,
  attribution,
  headerAction,
}) => {
  const effectiveScopusIndexed = scopusIndexedPublications ?? totalPublications;
  const effectiveTotalAll = totalAllPublications ?? effectiveScopusIndexed;
  const resolvedScopusUrl =
    scopusProfileUrl ||
    (verifiedScopusId
      ? `https://www.scopus.com/authid/detail.uri?authorId=${verifiedScopusId}`
      : null);

  return (
    <section className="anveshan-profile-identity" aria-label="Researcher Identity">
      <div className="anveshan-profile-identity-top">
        <div className="anveshan-profile-identity-main">
          <PublicAcademicAvatar name={fullName} photoUrl={photoUrl} size={84} />
          <div style={{ minWidth: 0, flex: 1 }}>
            <div style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: '0.5rem' }}>
              <h2 className="anveshan-profile-name">{fullName}</h2>
              <Badge variant="info" size="sm">
                {universityBadgeLabel}
              </Badge>
              {scopusVerified && verifiedScopusId && (
                <Badge variant="success" size="sm">
                  {scopusBadgeLabel}
                </Badge>
              )}
              {extraBadges}
            </div>

            {roleLine && <div className="anveshan-profile-role">{roleLine}</div>}
            {affiliationLine && <div className="anveshan-profile-affiliation">{affiliationLine}</div>}

            {(orcid || (scopusVerified && verifiedScopusId) || wosResearcherId || googleScholarUrl || vidwanId) && (
              <div className="anveshan-profile-id-pills">
                {scopusVerified && verifiedScopusId && resolvedScopusUrl && (
                  <a
                    href={resolvedScopusUrl}
                    target="_blank"
                    rel="noreferrer"
                    className="anveshan-id-pill anveshan-id-pill--verified"
                  >
                    Scopus ID: {verifiedScopusId}
                  </a>
                )}
                {orcid && (
                  <a
                    href={`https://orcid.org/${orcid}`}
                    target="_blank"
                    rel="noreferrer"
                    className="anveshan-id-pill"
                  >
                    ORCID: {orcid}
                  </a>
                )}
                {wosResearcherId && (
                  <span className="anveshan-id-pill">WoS: {wosResearcherId}</span>
                )}
                {googleScholarUrl && (
                  <a
                    href={googleScholarUrl}
                    target="_blank"
                    rel="noreferrer"
                    className="anveshan-id-pill"
                  >
                    Google Scholar &rarr;
                  </a>
                )}
                {vidwanId && (
                  vidwanUrl ? (
                    <a
                      href={vidwanUrl}
                      target="_blank"
                      rel="noreferrer"
                      className="anveshan-id-pill"
                    >
                      VIDWAN ID: {vidwanId}
                    </a>
                  ) : (
                    <span className="anveshan-id-pill">VIDWAN ID: {vidwanId}</span>
                  )
                )}
              </div>
            )}
          </div>
        </div>
        {headerAction && <div>{headerAction}</div>}
      </div>

      <div className="anveshan-profile-metrics">
        <div className="anveshan-profile-metric-box">
          <div className="anveshan-profile-metric-label">Total Publications</div>
          <div className="anveshan-profile-metric-val">
            {effectiveTotalAll !== null && effectiveTotalAll !== undefined ? effectiveTotalAll : '—'}
          </div>
        </div>
        <div className="anveshan-profile-metric-box">
          <div className="anveshan-profile-metric-label">Scopus Indexed Publications</div>
          <div className="anveshan-profile-metric-val">
            {effectiveScopusIndexed !== null && effectiveScopusIndexed !== undefined ? effectiveScopusIndexed : '—'}
          </div>
        </div>
        <div className="anveshan-profile-metric-box">
          <div className="anveshan-profile-metric-label">Total Citations</div>
          <div className="anveshan-profile-metric-val">
            {totalCitations !== null && totalCitations !== undefined ? totalCitations : '—'}
          </div>
        </div>
        <div className="anveshan-profile-metric-box">
          <div className="anveshan-profile-metric-label">H-Index</div>
          <div className="anveshan-profile-metric-val">
            {hIndex !== null && hIndex !== undefined ? hIndex : 'Unavailable'}
          </div>
        </div>
        <div className="anveshan-profile-metric-box">
          <div className="anveshan-profile-metric-label">Last Synced</div>
          <div className="anveshan-profile-metric-val" style={{ fontSize: '0.96rem' }}>
            {lastSyncedAt ? formatScholarDate(lastSyncedAt) : '—'}
          </div>
        </div>
      </div>

      {attribution && (
        <div style={{ marginTop: '0.65rem', fontSize: '0.76rem', color: '#64748b' }}>
          <span>{attribution}</span>
          <span> • Distinct university and Scopus verification</span>
        </div>
      )}
    </section>
  );
};

export function ProfileSectionTabs<T extends string>({
  sections,
  activeSection,
  onSelect,
  ariaLabel = 'Academic Portfolio Sections',
  testId = 'main-profile-nav',
}: {
  sections: AcademicProfileTabItem<T>[];
  activeSection: T;
  onSelect: (id: T) => void;
  ariaLabel?: string;
  testId?: string;
}) {
  const handleKeyDown = (e: React.KeyboardEvent, idx: number) => {
    if (e.key === 'ArrowRight') {
      e.preventDefault();
      const next = sections[(idx + 1) % sections.length];
      if (next) onSelect(next.id);
    } else if (e.key === 'ArrowLeft') {
      e.preventDefault();
      const prev = sections[(idx - 1 + sections.length) % sections.length];
      if (prev) onSelect(prev.id);
    }
  };

  return (
    <nav aria-label="Main Profile Navigation" data-testid={testId}>
      <div role="tablist" aria-label={ariaLabel} className="anveshan-profile-tabs">
        {sections.map((sec, idx) => {
          const selected = activeSection === sec.id;
          return (
            <button
              key={sec.id}
              role="tab"
              type="button"
              aria-selected={selected}
              onKeyDown={(e) => handleKeyDown(e, idx)}
              onClick={() => onSelect(sec.id)}
              className={`anveshan-profile-tab ${selected ? 'anveshan-profile-tab--active' : ''}`}
            >
              {sec.label}
            </button>
          );
        })}
      </div>
    </nav>
  );
}

export const AcademicProfileTabs = ProfileSectionTabs;
