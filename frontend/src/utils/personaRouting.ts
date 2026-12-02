export interface PersonaAuthContext {
  isAuthenticated: boolean;
  isAdmin?: boolean;
  isViceChancellor?: boolean;
  isManager?: boolean;
  isAssistantDean?: boolean;
  isAssociateDean?: boolean;
  isDean?: boolean;
  isApplicant?: boolean;
  isAuthority?: boolean;
  authorityRole?: string | null;
  persona?: string | null;
  user?: { roles?: string[] } | null;
}

/**
 * Determines the direct NIVARAN destination for the authenticated persona,
 * eliminating unnecessary intermediate landing or selection screens.
 */
export function getNivaranDestination(auth: PersonaAuthContext): string {
  if (!auth.isAuthenticated) {
    return '/applicant/login';
  }

  const normalizedRoles = (auth.user?.roles || []).map((r) => r.toLowerCase());
  const normalizedAuthRole = auth.authorityRole?.toUpperCase() || null;
  const isVcUser =
    Boolean(auth.isViceChancellor) ||
    auth.persona === 'vice_chancellor' ||
    normalizedAuthRole === 'VICE_CHANCELLOR' ||
    normalizedRoles.includes('vice_chancellor') ||
    normalizedRoles.includes('vc');

  if (auth.isDean || normalizedAuthRole === 'DEAN') {
    return '/atharva-veda/dean/dashboard';
  }
  if (isVcUser && !auth.isAdmin) {
    return '/atharva-veda/dean/dashboard';
  }
  if (auth.isAssociateDean || normalizedAuthRole === 'ASSOCIATE_DEAN') {
    return '/atharva-veda/associate-dean/dashboard';
  }
  if (auth.isAssistantDean || normalizedAuthRole === 'ASSISTANT_DEAN') {
    return '/atharva-veda/assistant-dean/dashboard';
  }
  if (auth.isManager || normalizedAuthRole === 'MANAGER') {
    return '/atharva-veda/manager/queue';
  }
  if (auth.isAdmin && !auth.authorityRole) {
    return '/admin';
  }
  if (auth.isApplicant) {
    return '/atharva-veda/my-grievances';
  }
  if (auth.isAuthority) {
    return '/authority';
  }
  return '/atharva-veda/my-grievances';
}
