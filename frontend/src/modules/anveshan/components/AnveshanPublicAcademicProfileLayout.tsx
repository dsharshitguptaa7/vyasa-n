import React from 'react';
import {
  AcademicProfileTabItem,
  AnveshanBreadcrumbItem,
} from './AnveshanPublicCards';
import {
  AnveshanPublicProfileWorkspace,
  ProfileWorkspaceType,
} from './AnveshanPublicProfileWorkspace';

export interface AnveshanPublicAcademicProfileIdentityProps {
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
}

export interface AnveshanPublicAcademicProfileLayoutProps<T extends string> {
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
  sections: AcademicProfileTabItem<T>[];
  activeSection: T;
  onSelectSection: (sectionId: T) => void;
  tabsAriaLabel?: string;
  tabsTestId?: string;
  panelTestId?: string;
  children: React.ReactNode;
  modals?: React.ReactNode;
}

/**
 * Compatibility wrapper around AnveshanPublicProfileWorkspace.
 */
export function AnveshanPublicAcademicProfileLayout<T extends string>({
  tabsAriaLabel,
  tabsTestId,
  ...rest
}: AnveshanPublicAcademicProfileLayoutProps<T>) {
  return (
    <AnveshanPublicProfileWorkspace
      {...rest}
      sidebarAriaLabel={tabsAriaLabel}
      sidebarTestId={tabsTestId}
    />
  );
}
