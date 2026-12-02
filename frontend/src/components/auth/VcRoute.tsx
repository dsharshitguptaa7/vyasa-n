import React from 'react';
import { Navigate, useLocation } from 'react-router-dom';
import { useAuth } from '../../context/AuthContext';

interface VcRouteProps {
  children: React.ReactNode;
}

/**
 * Strict route guard allowing ONLY authenticated Vice Chancellor (VC) users
 * to access VC Executive Command Centre interfaces.
 */
export const VcRoute: React.FC<VcRouteProps> = ({ children }) => {
  const { isAuthenticated, isLoading, isViceChancellor, user } = useAuth();
  const location = useLocation();

  if (isLoading) {
    return (
      <div
        style={{
          display: 'flex',
          justifyContent: 'center',
          alignItems: 'center',
          height: '60vh',
          color: 'var(--vyasa-primary, #0f2b48)',
          fontFamily: 'var(--font-sans, sans-serif)',
        }}
      >
        Verifying Vice Chancellor executive credentials...
      </div>
    );
  }

  if (!isAuthenticated) {
    return <Navigate to="/authority/login" state={{ from: location }} replace />;
  }

  const normalizedRoles = ((user?.roles as string[]) || []).map((role) => role.toLowerCase());
  const hasVcRole =
    isViceChancellor || normalizedRoles.includes('vice_chancellor') || normalizedRoles.includes('vc');

  if (!hasVcRole) {
    return <Navigate to="/dashboard" replace />;
  }

  return <>{children}</>;
};
