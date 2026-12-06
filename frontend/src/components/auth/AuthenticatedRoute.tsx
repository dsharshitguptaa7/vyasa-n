import React from 'react';
import { Navigate, useLocation } from 'react-router-dom';
import { useAuth } from '../../context/AuthContext';
import { getSharedAuthLoginPath } from '../../utils/personaRouting';
import { LoadingState, PageContainer } from '@vyasa/ui';

interface AuthenticatedRouteProps {
  children: React.ReactNode;
}

export const AuthenticatedRoute: React.FC<AuthenticatedRouteProps> = ({ children }) => {
  const { isAuthenticated, isLoading } = useAuth();
  const location = useLocation();

  if (isLoading) {
    return (
      <PageContainer narrow style={{ paddingTop: '80px', paddingBottom: '80px', textAlign: 'center' }}>
        <LoadingState message="Verifying institutional session..." />
      </PageContainer>
    );
  }

  if (!isAuthenticated) {
    const { loginPath, isSharedPortalRoute } = getSharedAuthLoginPath(location.pathname);
    return (
      <Navigate
        to={loginPath}
        state={{
          from: location,
          portalSwitchHint: isSharedPortalRoute ? 'shared' : undefined,
        }}
        replace
      />
    );
  }

  return <>{children}</>;
};
