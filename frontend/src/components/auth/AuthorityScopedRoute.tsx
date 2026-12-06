import React from 'react';
import { Navigate, useLocation, useNavigate } from 'react-router-dom';
import { useAuth } from '../../context/AuthContext';
import { getRoleDashboardDestination } from '../../utils/personaRouting';
import { Badge, Button, Card, PageContainer, LoadingState } from '@vyasa/ui';

interface AuthorityScopedRouteProps {
  children: React.ReactNode;
  allowedRoles: string[];
  roleTitle?: string;
  requiredDesignation?: string;
  excludeSuperAdmin?: boolean;
}

/**
 * Validates institutional jurisdiction and designation matching for scoped judicial routes.
 * Supports canonical institutional designations and legacy aliases.
 */
export const isDesignationJurisdictionMatch = (
  actualDesignation: string | null | undefined,
  requiredTitle: string
): boolean => {
  if (!requiredTitle || requiredTitle === 'Designated Authority') {
    return true;
  }
  // Canonical Dean / Vice Chancellor executive authorities do not require a sub-designation
  const normalizedTitle = requiredTitle.trim().toLowerCase();
  if (
    normalizedTitle === 'dean' ||
    normalizedTitle === 'vice chancellor' ||
    normalizedTitle === 'dean or vice chancellor'
  ) {
    return true;
  }
  if (!actualDesignation) {
    // If not specified on profile, only permit if role matches and title is a generic role label
    const genericRoleTitles = ['dean', 'associate dean', 'assistant dean', 'manager', 'designated authority'];
    return genericRoleTitles.includes(requiredTitle.trim().toLowerCase());
  }

  const normalize = (val: string) =>
    val
      .toLowerCase()
      .replace(/&/g, 'and')
      .replace(/r\s*and\s*d/g, 'research and development')
      .replace(/[^a-z0-9]/g, ' ')
      .replace(/\s+/g, ' ')
      .trim();

  const normActual = normalize(actualDesignation);
  const normRequired = normalize(requiredTitle);

  if (normActual === normRequired || normActual.includes(normRequired) || normRequired.includes(normActual)) {
    return true;
  }

  // Cross-alias for Research & Development
  const isActualRD = normActual.includes('research') || normActual.includes('r and d');
  const isRequiredRD = normRequired.includes('research') || normRequired.includes('r and d');
  if (isActualRD && isRequiredRD) {
    return true;
  }

  return false;
};

export const AuthorityScopedRoute: React.FC<AuthorityScopedRouteProps> = ({
  children,
  allowedRoles,
  roleTitle = 'Designated Authority',
  requiredDesignation,
  excludeSuperAdmin = false,
}) => {
  const auth = useAuth();
  const {
    isAuthenticated,
    isLoading,
    isSuperAdmin,
    isAuthority,
    isViceChancellor,
    authorityRole,
    authorityDesignation,
    user,
    logout,
  } = auth;
  const navigate = useNavigate();
  const location = useLocation();

  if (isLoading) {
    return (
      <PageContainer narrow style={{ paddingTop: '80px', paddingBottom: '80px', textAlign: 'center' }}>
        <LoadingState message={`Verifying institutional ${roleTitle.toLowerCase()} credentials...`} />
      </PageContainer>
    );
  }

  // Unauthenticated users redirected to /authority/login with original destination preserved
  if (!isAuthenticated) {
    return <Navigate to="/authority/login" state={{ from: location }} replace />;
  }

  const normalizedAllowed = allowedRoles.map((r) => r.toUpperCase());
  const normalizedUserRoles = ((user?.roles as string[]) || []).map((r) => r.toLowerCase());
  const isSuperAdminAccount = Boolean(isSuperAdmin) || normalizedUserRoles.includes('super_admin');
  const isVcUser =
    Boolean(isViceChancellor) ||
    normalizedUserRoles.includes('vice_chancellor') ||
    normalizedUserRoles.includes('vc');
  const hasAllowedVcRole = normalizedAllowed.includes('VICE_CHANCELLOR') && isVcUser;

  // Check if authority (or VC when explicitly permitted) has one of the allowed roles
  const hasAllowedRole =
    !(excludeSuperAdmin && isSuperAdminAccount) &&
    (hasAllowedVcRole ||
      (isAuthority &&
        Boolean(authorityRole && normalizedAllowed.includes(authorityRole.toUpperCase()))));

  // Check institutional jurisdiction / designation only when requiredDesignation is explicitly provided;
  // UI roleTitle is purely for display and must not be matched against authorityDesignation.
  const effectiveDesignation = authorityDesignation || user?.authority_designation;
  const hasAllowedJurisdiction =
    !requiredDesignation ||
    hasAllowedVcRole ||
    isDesignationJurisdictionMatch(effectiveDesignation, requiredDesignation);

  const hasAccess = hasAllowedRole && hasAllowedJurisdiction;

  const displayedRole = authorityRole || (isVcUser ? 'VICE_CHANCELLOR' : 'None');

  if (!hasAccess) {
    return (
      <PageContainer narrow style={{ paddingTop: '64px', paddingBottom: '64px' }}>
        <Card
          variant="scholarly"
          title="Institutional Jurisdiction Restricted"
          subtitle={`${roleTitle} Required`}
          headerAction={<Badge variant="saffron">Access Denied</Badge>}
        >
          <div style={{ padding: '16px 0', color: 'var(--vyasa-text-secondary)', lineHeight: 1.6 }}>
            <p style={{ marginBottom: '16px' }}>
              The authenticated account (<strong>{user?.email}</strong>) is not assigned to the institutional{' '}
              <strong>{roleTitle}</strong> role required to access this judicial queue.
            </p>
            <p style={{ fontSize: '13px', color: 'var(--vyasa-text-muted)', marginBottom: '24px' }}>
              Current Authority Role: {displayedRole}.<br />
              Permitted Roles: {allowedRoles.join(', ')}.<br />
              {effectiveDesignation && (
                <>
                  Jurisdictional Designation: {effectiveDesignation}.<br />
                </>
              )}
            </p>
            <div style={{ display: 'flex', gap: '12px' }}>
              <Button
                variant="outline"
                size="sm"
                onClick={() => {
                  try {
                    sessionStorage.setItem('vyasa_clear_redirect', '1');
                  } catch {
                    // Safe fallback
                  }
                  navigate('/authority/login', { replace: true });
                  logout();
                }}
              >
                Sign Out
              </Button>
              <Button variant="outline" size="sm" onClick={() => navigate(getRoleDashboardDestination(auth))}>
                Return to Authority Console
              </Button>
            </div>
          </div>
        </Card>
      </PageContainer>
    );
  }

  return <>{children}</>;
};
