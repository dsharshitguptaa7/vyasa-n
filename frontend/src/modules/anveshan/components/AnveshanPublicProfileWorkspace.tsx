import React, { useEffect, useState } from 'react';
import { EmptyState, LoadingState, PageContainer } from '@vyasa/ui';
import {
  AcademicProfileIdentityCard,
  AnveshanBreadcrumbItem,
  AnveshanPublicPageHeader,
} from './AnveshanPublicCards';
import type { AnveshanPublicAcademicProfileIdentityProps } from './AnveshanPublicAcademicProfileLayout';
import '../../sama-veda/phd/components/phdTracking.css';
import '../pages/anveshanPublicRepository.css';

export type ProfileWorkspaceType = 'supervisor' | 'scholar' | 'researcher';

export type ProfileWorkspaceSectionIcon =
  | 'overview'
  | 'background'
  | 'research'
  | 'identifiers'
  | 'publications'
  | 'supervision'
  | 'projects'
  | 'ip'
  | 'awards'
  | 'talks'
  | 'cv'
  | 'trends'
  | 'achievements';

export interface ProfileWorkspaceSectionItem<T extends string> {
  id: T;
  label: string;
  icon?: ProfileWorkspaceSectionIcon;
  count?: number;
  description?: string;
  available?: boolean;
}

export interface AnveshanPublicProfileWorkspaceProps<T extends string> {
  profileType?: ProfileWorkspaceType;
  activeNav: 'repository' | 'supervisors' | 'scholars' | 'researchers';
  eyebrow: string;
  bannerTitle: string;
  hindiTag?: string;
  bannerDescription: string;
  breadcrumbs: AnveshanBreadcrumbItem[];
  loading: boolean;
  loadingMessage?: string;
  errorMessage?: string | null;
  hasProfile: boolean;
  emptyTitle: string;
  emptyDescription: string;
  identity?: AnveshanPublicAcademicProfileIdentityProps;
  sections: ProfileWorkspaceSectionItem<T>[];
  activeSection: T;
  onSelectSection: (sectionId: T) => void;
  sidebarAriaLabel?: string;
  sidebarTestId?: string;
  panelTestId?: string;
  children: React.ReactNode;
  modals?: React.ReactNode;
}

const PROFILE_TYPE_SIDEBAR_TITLES: Record<ProfileWorkspaceType, string> = {
  supervisor: 'Supervisor Portfolio',
  scholar: 'Scholar Portfolio',
  researcher: 'Researcher Portfolio',
};

function renderSectionIcon(icon?: ProfileWorkspaceSectionIcon) {
  const props = {
    className: 'anveshan-workspace-nav-icon',
    viewBox: '0 0 24 24',
    fill: 'none',
    stroke: 'currentColor',
    strokeWidth: 1.85,
    strokeLinecap: 'round' as const,
    strokeLinejoin: 'round' as const,
    'aria-hidden': true as const,
  };

  switch (icon) {
    case 'background':
      return (
        <svg {...props}>
          <path d="M22 10v6M2 10l10-5 10 5-10 5z" />
          <path d="M6 12v5c3 3 9 3 12 0v-5" />
        </svg>
      );
    case 'research':
      return (
        <svg {...props}>
          <circle cx="11" cy="11" r="7" />
          <path d="M21 21l-4.35-4.35" />
          <path d="M11 8v6M8 11h6" />
        </svg>
      );
    case 'identifiers':
      return (
        <svg {...props}>
          <rect x="3" y="5" width="18" height="14" rx="2" />
          <path d="M7 10h4M7 14h6M15 10h2v4h-2z" />
        </svg>
      );
    case 'publications':
      return (
        <svg {...props}>
          <path d="M4 19.5A2.5 2.5 0 016.5 17H20" />
          <path d="M6.5 2H20v20H6.5A2.5 2.5 0 014 19.5v-15A2.5 2.5 0 016.5 2z" />
        </svg>
      );
    case 'supervision':
      return (
        <svg {...props}>
          <path d="M17 21v-2a4 4 0 00-4-4H5a4 4 0 00-4 4v2" />
          <circle cx="9" cy="7" r="4" />
          <path d="M23 21v-2a4 4 0 00-3-3.87M16 3.13a4 4 0 010 7.75" />
        </svg>
      );
    case 'projects':
      return (
        <svg {...props}>
          <rect x="2" y="7" width="20" height="14" rx="2" />
          <path d="M16 7V5a2 2 0 00-2-2h-4a2 2 0 00-2 2v2" />
        </svg>
      );
    case 'ip':
      return (
        <svg {...props}>
          <path d="M9 18h6M10 22h4M12 2a7 7 0 00-4 12.74V17h8v-2.26A7 7 0 0012 2z" />
        </svg>
      );
    case 'awards':
    case 'achievements':
      return (
        <svg {...props}>
          <circle cx="12" cy="8" r="6" />
          <path d="M15.477 12.89L17 22l-5-3-5 3 1.523-9.11" />
        </svg>
      );
    case 'talks':
      return (
        <svg {...props}>
          <rect x="2" y="5" width="15" height="14" rx="2" />
          <path d="M17 10l5-3v10l-5-3z" />
        </svg>
      );
    case 'cv':
      return (
        <svg {...props}>
          <path d="M14 2H6a2 2 0 00-2 2v16a2 2 0 002 2h12a2 2 0 002-2V8z" />
          <path d="M14 2v6h6M16 13H8M16 17H8M10 9H8" />
        </svg>
      );
    case 'trends':
      return (
        <svg {...props}>
          <path d="M3 3v18h18" />
          <path d="M18 9l-5 5-4-4-3 3" />
        </svg>
      );
    case 'overview':
    default:
      return (
        <svg {...props}>
          <rect x="3" y="3" width="7" height="7" rx="1" />
          <rect x="14" y="3" width="7" height="7" rx="1" />
          <rect x="14" y="14" width="7" height="7" rx="1" />
          <rect x="3" y="14" width="7" height="7" rx="1" />
        </svg>
      );
  }
}

function useIsMobileWorkspace(): boolean {
  const [isMobile, setIsMobile] = useState<boolean>(() =>
    typeof window !== 'undefined' && typeof window.matchMedia === 'function'
      ? window.matchMedia('(max-width: 960px)').matches
      : false
  );

  useEffect(() => {
    if (typeof window === 'undefined' || typeof window.matchMedia !== 'function') return;
    const mq = window.matchMedia('(max-width: 960px)');
    const onChange = (e: MediaQueryListEvent) => setIsMobile(e.matches);
    mq.addEventListener('change', onChange);
    return () => mq.removeEventListener('change', onChange);
  }, []);

  return isMobile;
}

/**
 * Shared institutional two-column Academic Profile Workspace used across:
 * - Public Supervisor Profile
 * - Public Research Scholar Profile
 * - Public Researcher / Verified Scopus Profile
 */
export function AnveshanPublicProfileWorkspace<T extends string>({
  profileType = 'researcher',
  activeNav,
  eyebrow,
  bannerTitle,
  hindiTag,
  bannerDescription,
  breadcrumbs,
  loading,
  loadingMessage = 'Loading academic profile...',
  errorMessage,
  hasProfile,
  emptyTitle,
  emptyDescription,
  identity,
  sections,
  activeSection,
  onSelectSection,
  sidebarAriaLabel = 'Academic Portfolio Sections',
  sidebarTestId = 'main-profile-nav',
  panelTestId,
  children,
  modals,
}: AnveshanPublicProfileWorkspaceProps<T>) {
  const isMobile = useIsMobileWorkspace();
  const [mobileDrawerOpen, setMobileDrawerOpen] = useState(false);

  const activeSectionItem = sections.find((s) => s.id === activeSection) || sections[0];

  const handleKeyDown = (e: React.KeyboardEvent, idx: number) => {
    if (sections.length === 0) return;
    if (e.key === 'ArrowDown' || e.key === 'ArrowRight') {
      e.preventDefault();
      const next = sections[(idx + 1) % sections.length];
      if (next) onSelectSection(next.id);
    } else if (e.key === 'ArrowUp' || e.key === 'ArrowLeft') {
      e.preventDefault();
      const prev = sections[(idx - 1 + sections.length) % sections.length];
      if (prev) onSelectSection(prev.id);
    } else if (e.key === 'Escape' && isMobile) {
      setMobileDrawerOpen(false);
    }
  };

  const renderSectionList = (closeDrawerOnSelect: boolean) => (
    <div
      role="tablist"
      aria-orientation="vertical"
      aria-label={sidebarAriaLabel}
      className="anveshan-workspace-nav-list"
    >
      {sections.map((sec, idx) => {
        const selected = activeSection === sec.id;
        const isMuted = sec.available === false && !selected;
        return (
          <button
            key={sec.id}
            role="tab"
            type="button"
            aria-selected={selected}
            onKeyDown={(e) => handleKeyDown(e, idx)}
            onClick={() => {
              onSelectSection(sec.id);
              if (closeDrawerOnSelect) setMobileDrawerOpen(false);
            }}
            className={`anveshan-workspace-nav-item ${
              selected ? 'anveshan-workspace-nav-item--active' : ''
            } ${isMuted ? 'anveshan-workspace-nav-item--muted' : ''}`}
          >
            <span className="anveshan-workspace-nav-item-main">
              {renderSectionIcon(sec.icon)}
              <span className="anveshan-workspace-nav-label">{sec.label}</span>
            </span>
            {sec.count !== undefined && (
              <>
                {' '}
                <span className="anveshan-workspace-nav-count">{sec.count}</span>
              </>
            )}
          </button>
        );
      })}
    </div>
  );

  return (
    <PageContainer style={{ paddingTop: '24px', paddingBottom: '64px' }}>
      <div className="anveshan-repo-wrap">
        <AnveshanPublicPageHeader
          active={activeNav}
          eyebrow={eyebrow}
          title={bannerTitle}
          hindiTag={hindiTag}
          description={bannerDescription}
          breadcrumbs={breadcrumbs}
          showBreadcrumbs={false}
        />

        {errorMessage && (
          <div className="phd-banner-error" role="alert">
            {errorMessage}
          </div>
        )}

        {loading ? (
          <LoadingState message={loadingMessage} />
        ) : !hasProfile || !identity ? (
          <EmptyState title={emptyTitle} description={emptyDescription} />
        ) : (
          <div style={{ display: 'flex', flexDirection: 'column', gap: '1.25rem' }}>
            <AcademicProfileIdentityCard {...identity} />

            <div className="anveshan-workspace-grid" data-profile-type={profileType}>
              {isMobile ? (
                <div className="anveshan-workspace-mobile-drawer">
                  <button
                    type="button"
                    className="anveshan-workspace-mobile-trigger"
                    aria-expanded={mobileDrawerOpen}
                    aria-controls="anveshan-mobile-section-list"
                    data-testid="mobile-section-drawer-toggle"
                    onClick={() => setMobileDrawerOpen((open) => !open)}
                  >
                    <span className="anveshan-workspace-nav-item-main">
                      {renderSectionIcon(activeSectionItem?.icon)}
                      <span>{activeSectionItem?.label || 'Sections'}</span>
                      {activeSectionItem?.count !== undefined && (
                        <span
                          className="anveshan-workspace-nav-count"
                          style={{ background: 'rgba(255,255,255,0.2)', color: '#ffffff' }}
                        >
                          {activeSectionItem.count}
                        </span>
                      )}
                    </span>
                    <span style={{ fontSize: '0.75rem', opacity: 0.9 }}>
                      {mobileDrawerOpen ? 'Hide Menu ▲' : 'Sections ▼'}
                    </span>
                  </button>

                  {mobileDrawerOpen && (
                    <nav
                      id="anveshan-mobile-section-list"
                      aria-label="Main Profile Navigation"
                      data-testid={sidebarTestId}
                      className="anveshan-workspace-mobile-list"
                    >
                      {renderSectionList(true)}
                    </nav>
                  )}
                </div>
              ) : (
                <aside className="anveshan-workspace-sidebar">
                  <div className="anveshan-workspace-sidebar-header">
                    {PROFILE_TYPE_SIDEBAR_TITLES[profileType]}
                  </div>
                  <nav aria-label="Main Profile Navigation" data-testid={sidebarTestId}>
                    {renderSectionList(false)}
                  </nav>
                </aside>
              )}

              <main className="anveshan-workspace-content">
                {activeSectionItem?.description && (
                  <div className="anveshan-workspace-section-banner">
                    <h3 className="anveshan-workspace-section-banner-title">
                      {activeSectionItem.label}
                    </h3>
                    <p className="anveshan-workspace-section-banner-desc">
                      {activeSectionItem.description}
                    </p>
                  </div>
                )}

                <div
                  role="tabpanel"
                  aria-label={activeSection}
                  data-testid={panelTestId || `portfolio-section-${activeSection}`}
                >
                  {children}
                </div>
              </main>
            </div>
          </div>
        )}

        {modals}
      </div>
    </PageContainer>
  );
}
