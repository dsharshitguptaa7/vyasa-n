import type { NavigateFunction } from 'react-router-dom';
import { AuthenticatedUser } from '../types/auth';

export interface PersonaAuthContext {
  isAuthenticated: boolean;
  isAdmin?: boolean;
  isSuperAdmin?: boolean;
  isViceChancellor?: boolean;
  isManager?: boolean;
  isAssistantDean?: boolean;
  isAssociateDean?: boolean;
  isDean?: boolean;
  isApplicant?: boolean;
  isSupervisor?: boolean;
  isAuthority?: boolean;
  authorityRole?: string | null;
  persona?: string | null;
  user?: {
    roles?: string[];
    permissions?: string[];
    authority_role?: string | null;
  } | null;
}

export interface RouteLocationLike {
  pathname?: string;
  search?: string;
  hash?: string;
}

interface NormalizedPersonaRoles {
  userRoles: string[];
  userPerms: string[];
  normalizedAuthRole: string | null;
  isSuperAdminUser: boolean;
  isFullAdmin: boolean;
  isAnudaanAdmin: boolean;
  isAnudaanFinanceOrAdmin: boolean;
  isAnudaanGalleryEditor: boolean;
  isAnudaanConfigManager: boolean;
  isSamaAdmin: boolean;
  isSamaEditor: boolean;
  isVcUser: boolean;
  isDeanUser: boolean;
  isAssociateDeanUser: boolean;
  isAssistantDeanUser: boolean;
  isManagerUser: boolean;
  isGenericAuthority: boolean;
  isApplicantUser: boolean;
  isSupervisorUser: boolean;
}

const UNSAFE_REDIRECT_PATHS = new Set([
  '/login',
  '/applicant/login',
  '/authority/login',
  '/applicant/register',
  '/register',
  '/authority',
  '/applicant',
  '/scholar',
]);

function normalizePersonaRoles(auth?: PersonaAuthContext | null): NormalizedPersonaRoles {
  const userRoles = (auth?.user?.roles || []).map((r) => String(r).toLowerCase());
  const userPerms = (auth?.user?.permissions || []).map((p) => String(p).toLowerCase());
  const rawAuthRole = auth?.authorityRole || auth?.user?.authority_role || null;
  const normalizedAuthRole = rawAuthRole ? String(rawAuthRole).toUpperCase() : null;

  const isSuperAdminUser = Boolean(auth?.isSuperAdmin || userRoles.includes('super_admin'));
  const isFullAdmin = Boolean(
    isSuperAdminUser || auth?.isAdmin || userRoles.includes('administrator')
  );

  const isAnudaanFinanceOrAdmin =
    userRoles.includes('anudaan_admin') ||
    userRoles.includes('anudaan_finance_officer') ||
    userPerms.includes('anudaan:finance:manage');
  const isAnudaanGalleryEditor =
    userRoles.includes('anudaan_gallery_editor') || userPerms.includes('anudaan:gallery:edit');
  const isAnudaanConfigManager =
    userRoles.includes('anudaan_admin') || userPerms.includes('anudaan:config:manage');
  const isAnudaanAdmin =
    isAnudaanFinanceOrAdmin || isAnudaanGalleryEditor || isAnudaanConfigManager;

  const isSamaEditor = userRoles.includes('sama_content_editor');
  const isSamaAdmin = userRoles.includes('sama_content_admin') || isSamaEditor;

  const isVcUser = Boolean(
    auth?.isViceChancellor ||
      auth?.persona === 'vice_chancellor' ||
      normalizedAuthRole === 'VICE_CHANCELLOR' ||
      userRoles.includes('vice_chancellor') ||
      userRoles.includes('vc')
  );

  const isDeanUser = Boolean(
    auth?.isDean || normalizedAuthRole === 'DEAN' || userRoles.includes('dean')
  );
  const isAssociateDeanUser = Boolean(
    auth?.isAssociateDean ||
      normalizedAuthRole === 'ASSOCIATE_DEAN' ||
      userRoles.includes('associate_dean')
  );
  const isAssistantDeanUser = Boolean(
    auth?.isAssistantDean ||
      normalizedAuthRole === 'ASSISTANT_DEAN' ||
      userRoles.includes('assistant_dean')
  );
  const isManagerUser = Boolean(
    auth?.isManager || normalizedAuthRole === 'MANAGER' || userRoles.includes('manager')
  );
  const isGenericAuthority = Boolean(
    auth?.isAuthority || userRoles.includes('authority') || normalizedAuthRole
  );
  const isApplicantUser = Boolean(auth?.isApplicant || userRoles.includes('applicant'));
  const isSupervisorUser = Boolean(auth?.isSupervisor || userRoles.includes('supervisor'));

  return {
    userRoles,
    userPerms,
    normalizedAuthRole,
    isSuperAdminUser,
    isFullAdmin,
    isAnudaanAdmin,
    isAnudaanFinanceOrAdmin,
    isAnudaanGalleryEditor,
    isAnudaanConfigManager,
    isSamaAdmin,
    isSamaEditor,
    isVcUser,
    isDeanUser,
    isAssociateDeanUser,
    isAssistantDeanUser,
    isManagerUser,
    isGenericAuthority,
    isApplicantUser,
    isSupervisorUser,
  };
}

/**
 * Constructs a PersonaAuthContext synchronously from an AuthenticatedUser profile.
 */
export function buildPersonaAuthFromUser(user: AuthenticatedUser | null | undefined): PersonaAuthContext {
  if (!user) {
    return { isAuthenticated: false, user: null };
  }
  const userRoles = (user.roles || []).map((r) => String(r).toLowerCase());
  const rawAuthRole = user.authority_role ? String(user.authority_role).toUpperCase() : null;
  const effectiveAuthRole =
    rawAuthRole ||
    (userRoles.includes('manager')
      ? 'MANAGER'
      : userRoles.includes('assistant_dean')
      ? 'ASSISTANT_DEAN'
      : userRoles.includes('associate_dean')
      ? 'ASSOCIATE_DEAN'
      : userRoles.includes('dean')
      ? 'DEAN'
      : null);

  return {
    isAuthenticated: true,
    isSuperAdmin: userRoles.includes('super_admin'),
    isAdmin: userRoles.includes('super_admin'),
    isViceChancellor: userRoles.includes('vice_chancellor'),
    isAuthority:
      userRoles.includes('authority') || Boolean(user.authority_role || user.authority_id),
    isApplicant: userRoles.includes('applicant'),
    isSupervisor: userRoles.includes('supervisor'),
    isManager: effectiveAuthRole === 'MANAGER',
    isAssistantDean: effectiveAuthRole === 'ASSISTANT_DEAN',
    isAssociateDean: effectiveAuthRole === 'ASSOCIATE_DEAN',
    isDean: effectiveAuthRole === 'DEAN',
    authorityRole: effectiveAuthRole,
    user: user as PersonaAuthContext['user'],
  };
}

/**
 * Canonical role dashboard destination used by headers, breadcrumbs, and role-home resolution.
 * Preserves VC executive dashboard (/dashboard) separately from Dean judicial desk (/atharva-veda/dean/dashboard),
 * removes the dead /applicant/dashboard route, and eliminates generic /authority redirect hops.
 */
export function getRoleDashboardDestination(auth?: PersonaAuthContext | null): string {
  if (!auth?.isAuthenticated) {
    return '/';
  }

  const r = normalizePersonaRoles(auth);

  if (r.isFullAdmin) {
    return '/admin';
  }
  if (r.isVcUser) {
    return '/dashboard';
  }
  if (r.isDeanUser) {
    return '/atharva-veda/dean/dashboard';
  }
  if (r.isAssociateDeanUser) {
    return '/atharva-veda/associate-dean/dashboard';
  }
  if (r.isAssistantDeanUser) {
    return '/atharva-veda/assistant-dean/dashboard';
  }
  if (r.isManagerUser) {
    return '/atharva-veda/manager/queue';
  }
  if (r.isAnudaanAdmin) {
    if (r.isAnudaanFinanceOrAdmin) return '/admin/anudaan';
    if (r.isAnudaanGalleryEditor) return '/admin/anudaan/gallery';
    return '/admin/anudaan/config';
  }
  if (r.isSamaAdmin) {
    return '/admin/sama';
  }
  if (r.isSupervisorUser && !r.isGenericAuthority && !r.isFullAdmin && !r.isVcUser) {
    return '/modules/anveshan/supervisor';
  }
  if (r.isGenericAuthority || r.isApplicantUser) {
    return '/dashboard';
  }
  return '/dashboard';
}

/**
 * Determines the direct NIVARAN destination for the authenticated persona,
 * eliminating intermediate redirects and generic Authority self-loops.
 */
export function getNivaranDestination(auth: PersonaAuthContext): string {
  if (!auth?.isAuthenticated) {
    return '/applicant/login';
  }

  const r = normalizePersonaRoles(auth);

  if (r.isDeanUser) {
    return '/atharva-veda/dean/dashboard';
  }
  if (r.isVcUser && !r.isFullAdmin) {
    return '/atharva-veda/dean/dashboard';
  }
  if (r.isAssociateDeanUser) {
    return '/atharva-veda/associate-dean/dashboard';
  }
  if (r.isAssistantDeanUser) {
    return '/atharva-veda/assistant-dean/dashboard';
  }
  if (r.isManagerUser) {
    return '/atharva-veda/manager/queue';
  }
  if (r.isFullAdmin && !r.normalizedAuthRole) {
    return '/admin';
  }
  if ((r.isAnudaanAdmin || r.isSamaAdmin) && !r.normalizedAuthRole && !r.isApplicantUser) {
    return getRoleDashboardDestination(auth);
  }
  if (r.isApplicantUser) {
    return '/atharva-veda/my-grievances';
  }
  if (r.isGenericAuthority) {
    return '/dashboard';
  }
  return '/dashboard';
}

/**
 * Default post-login landing path when no deep link is pending restoration.
 */
export function getLoginDefaultDestination(auth?: PersonaAuthContext | null): string {
  if (!auth?.isAuthenticated) {
    return '/dashboard';
  }
  const r = normalizePersonaRoles(auth);

  if (r.isFullAdmin && !r.normalizedAuthRole) {
    return '/admin';
  }
  if ((r.isAnudaanAdmin || r.isSamaAdmin) && !r.normalizedAuthRole && !r.isApplicantUser && !r.isGenericAuthority) {
    return getRoleDashboardDestination(auth);
  }
  return '/dashboard';
}

/**
 * Reconstructs an internal URL string (pathname + search + hash) from Router state.
 */
export function formatLocationFrom(
  from?: RouteLocationLike | string | null
): string | null {
  if (!from) return null;
  if (typeof from === 'string') {
    const trimmed = from.trim();
    if (!trimmed.startsWith('/') || trimmed.startsWith('//')) {
      return null;
    }
    return trimmed;
  }

  const pathname = from.pathname?.trim();
  if (!pathname || !pathname.startsWith('/') || pathname.startsWith('//')) {
    return null;
  }
  return `${pathname}${from.search || ''}${from.hash || ''}`;
}

export function isSafePostLoginPath(urlOrPath: string): boolean {
  const pathname = urlOrPath.split(/[?#]/)[0].replace(/\/+$/, '') || '/';
  return !UNSAFE_REDIRECT_PATHS.has(pathname.toLowerCase());
}

/**
 * Validates whether an authenticated user is authorized to enter the target path before restoring deep links.
 * Prevents post-login bounces into Access Denied screens or redirect loops.
 */
export function isDestinationAllowedForAuth(
  urlOrPath: string,
  auth?: PersonaAuthContext | null
): boolean {
  if (!auth?.isAuthenticated) {
    return false;
  }

  const r = normalizePersonaRoles(auth);
  const rawPathname = urlOrPath.split(/[?#]/)[0].toLowerCase();
  const pathname = rawPathname.length > 1 ? rawPathname.replace(/\/+$/, '') : rawPathname;

  // Admin Console routes
  if (pathname === '/admin/vc' || pathname.startsWith('/admin/knowledge-centre')) {
    return r.isSuperAdminUser;
  }
  if (pathname === '/admin/sama/import') {
    return r.isFullAdmin || r.userRoles.includes('sama_content_admin');
  }
  if (pathname.startsWith('/admin/sama')) {
    return r.isFullAdmin || r.isSamaAdmin;
  }
  if (pathname === '/admin/anudaan/config') {
    return r.isFullAdmin || r.isAnudaanConfigManager;
  }
  if (pathname === '/admin/anudaan/gallery') {
    return r.isFullAdmin || r.userRoles.includes('anudaan_admin') || r.isAnudaanGalleryEditor;
  }
  if (pathname.startsWith('/admin/anudaan')) {
    return r.isFullAdmin || r.isAnudaanFinanceOrAdmin;
  }
  if (pathname === '/admin' || pathname.startsWith('/admin/')) {
    return r.isFullAdmin;
  }

  // Vice Chancellor exclusive directives console
  if (pathname === '/vc/directives' || pathname.startsWith('/vc/directives/')) {
    return r.isVcUser;
  }

  // Atharva Veda / Nivaran (canonical + legacy prefixes)
  const nivaranNormalized = pathname
    .replace(/^\/modules\/atharva-veda\/nivaran/, '/atharva-veda')
    .replace(/^\/atharva-veda\/nivaran/, '/atharva-veda')
    .replace(/^\/nivaran/, '/atharva-veda');

  if (nivaranNormalized.startsWith('/atharva-veda/manager/')) {
    return r.isManagerUser;
  }
  if (nivaranNormalized.startsWith('/atharva-veda/assistant-dean/')) {
    return r.isAssistantDeanUser;
  }
  if (nivaranNormalized.startsWith('/atharva-veda/associate-dean/')) {
    return r.isAssociateDeanUser;
  }
  if (nivaranNormalized === '/atharva-veda/dean/cases') {
    return r.isDeanUser;
  }
  if (nivaranNormalized.startsWith('/atharva-veda/dean/') || pathname.startsWith('/dean/')) {
    return r.isDeanUser || r.isVcUser;
  }
  if (
    nivaranNormalized === '/atharva-veda/submit' ||
    nivaranNormalized === '/atharva-veda/my-grievances' ||
    nivaranNormalized === '/atharva-veda/track' ||
    nivaranNormalized === '/atharva-veda/student-records/me' ||
    pathname === '/applicant/submit-grievance' ||
    pathname === '/applicant/my-grievances' ||
    pathname === '/applicant/track' ||
    pathname === '/track-grievance'
  ) {
    return r.isApplicantUser;
  }
  if (
    nivaranNormalized.startsWith('/atharva-veda/applicants') ||
    nivaranNormalized.startsWith('/atharva-veda/committees') ||
    pathname.startsWith('/committees')
  ) {
    return (
      r.isManagerUser ||
      r.isAssistantDeanUser ||
      r.isAssociateDeanUser ||
      r.isDeanUser ||
      r.isVcUser
    );
  }

  // ANVESHAN (Research & Knowledge Creation) & SAMIKSHA Ph.D. Process Tracking
  if (
    pathname === '/modules/anveshan' ||
    pathname.startsWith('/modules/anveshan/') ||
    pathname === '/anveshan' ||
    pathname.startsWith('/anveshan/') ||
    pathname === '/modules/sama-veda/phd' ||
    pathname.startsWith('/modules/sama-veda/phd/')
  ) {
    return (
      !r.isSuperAdminUser &&
      (r.isManagerUser || r.isAssistantDeanUser || r.isDeanUser || r.isVcUser)
    );
  }

  return true;
}

/**
 * Resolves the safest valid post-login destination for a newly or previously authenticated user.
 */
export function resolvePostLoginDestination(
  auth: PersonaAuthContext | null | undefined,
  from?: RouteLocationLike | string | null,
  ignoreFrom = false
): string {
  const defaultDest = getLoginDefaultDestination(auth);
  if (ignoreFrom) {
    return defaultDest;
  }

  const formattedFrom = formatLocationFrom(from);
  if (!formattedFrom || !isSafePostLoginPath(formattedFrom)) {
    return defaultDest;
  }

  if (auth?.isAuthenticated && !isDestinationAllowedForAuth(formattedFrom, auth)) {
    return defaultDest;
  }

  return formattedFrom;
}

/**
 * Determines which login portal an unauthenticated guest should be directed to from AuthenticatedRoute,
 * avoiding blind redirects to /authority/login for shared Applicant+Authority routes.
 */
export function getSharedAuthLoginPath(pathname: string): {
  loginPath: '/applicant/login' | '/authority/login';
  isSharedPortalRoute: boolean;
} {
  const normalized = pathname.toLowerCase();
  const isAuthorityOwnedSharedRoute =
    normalized.startsWith('/directives') ||
    normalized.includes('/e-files') ||
    (normalized.includes('/student-records') && !normalized.endsWith('/student-records/me'));

  if (isAuthorityOwnedSharedRoute) {
    return { loginPath: '/authority/login', isSharedPortalRoute: false };
  }

  return { loginPath: '/applicant/login', isSharedPortalRoute: true };
}

/**
 * Resolves the role-safe Nivaran grievance dossier route so Dean/VC/Manager/Assistant/Associate Dean
 * are never routed into another authority tier's scoped Access Denied view.
 */
export function getNivaranGrievanceDetailPath(
  auth: PersonaAuthContext | null | undefined,
  grievanceId: string
): string {
  const r = normalizePersonaRoles(auth);

  if (r.isAssistantDeanUser) {
    return `/atharva-veda/assistant-dean/grievance/${grievanceId}`;
  }
  if (r.isAssociateDeanUser) {
    return `/atharva-veda/associate-dean/grievance/${grievanceId}`;
  }
  if (r.isManagerUser) {
    return `/atharva-veda/manager/review/${grievanceId}`;
  }
  return `/atharva-veda/grievance/${grievanceId}`;
}

/**
 * Navigates back only when an in-app router history entry exists; otherwise navigates to a safe fallback
 * so direct-entry users are never bounced out of the application.
 */
export function safeNavigateBack(navigate: NavigateFunction, fallbackPath: string): void {
  const historyIdx =
    typeof window !== 'undefined' && typeof window.history?.state?.idx === 'number'
      ? window.history.state.idx
      : 0;
  const hasInternalHistory =
    typeof window !== 'undefined' && historyIdx > 0 && window.history.length > 1;

  if (hasInternalHistory) {
    navigate(-1);
    return;
  }
  navigate(fallbackPath, { replace: true });
}
