import React from 'react';
import { Navigate, useLocation, useNavigate } from 'react-router-dom';
import { useAuth } from '../../context/AuthContext';
import { Badge, Button, Card, PageContainer, LoadingState } from '@vyasa/ui';

interface AdminRouteProps {
  children: React.ReactNode;
  allowedRoles?: string[];
  requiredPermission?: string;
}

export const AdminRoute: React.FC<AdminRouteProps> = ({ children, allowedRoles, requiredPermission }) => {
  const { isAuthenticated, isLoading, isAdmin, isSuperAdmin, user, logout } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();

  if (isLoading) {
    return (
      <PageContainer narrow style={{ paddingTop: '80px', paddingBottom: '80px', textAlign: 'center' }}>
        <LoadingState message="Verifying Super Admin credentials..." />
      </PageContainer>
    );
  }

  // Unauthenticated users redirected to /authority/login with original destination preserved
  if (!isAuthenticated) {
    return <Navigate to="/authority/login" state={{ from: location }} replace />;
  }

  // When allowedRoles is provided, enforce it without allowing an unconditional 'administrator' bypass.
  // When omitted, permit 'super_admin' and seeded 'administrator' by default, alongside optional requiredPermission.
  const userRoles = (user?.roles || []).map((r) => r.toLowerCase());
  const userPermissions = (((user as any)?.permissions as string[]) || []).map((p) => p.toLowerCase());
  const hasExplicitAllowedRoles = Boolean(allowedRoles && allowedRoles.length > 0);
  const effectiveAllowedRoles = hasExplicitAllowedRoles
    ? allowedRoles!.map((ar) => ar.toLowerCase())
    : ['super_admin', 'administrator'];

  const isSuperAdminUser =
    Boolean(isSuperAdmin) || Boolean(isAdmin) || userRoles.includes('super_admin');
  const hasRoleMatch = userRoles.some((r) => effectiveAllowedRoles.includes(r));
  const hasPermissionMatch =
    Boolean(requiredPermission) && userPermissions.includes(requiredPermission!.toLowerCase());

  const isAuthorized = isSuperAdminUser || hasRoleMatch || hasPermissionMatch;

  if (!isAuthorized) {
    return (
      <PageContainer narrow style={{ paddingTop: '64px', paddingBottom: '64px' }}>
        <Card
          variant="scholarly"
          title="Administrative Control Plane Restricted"
          subtitle="Super Admin Role Required • Authorized Administrator Role Required"
          headerAction={<Badge variant="saffron">Access Denied</Badge>}
        >
          <div style={{ padding: '16px 0', color: 'var(--vyasa-text-secondary)', lineHeight: 1.6 }}>
            <p style={{ marginBottom: '16px' }}>
              The authenticated account (<strong>{user?.email}</strong>) does not possess the requisite
              administrative privileges or assigned permissions to access this control plane interface.
            </p>
            <p style={{ fontSize: '13px', color: 'var(--vyasa-text-muted)', marginBottom: '24px' }}>
              Active roles on your profile: {user?.roles && user.roles.length > 0 ? user.roles.join(', ') : 'None'}.<br />
              {requiredPermission ? `Required permission: ${requiredPermission}.` : ''}
              Administrative functions are restricted exclusively to authorized university system administrators and officers.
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
              <Button variant="outline" size="sm" onClick={() => navigate('/')}>
                Return to Ecosystem Overview
              </Button>
            </div>
          </div>
        </Card>
      </PageContainer>
    );
  }

  return <>{children}</>;
};
