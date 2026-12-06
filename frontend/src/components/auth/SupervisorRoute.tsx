import React from 'react';
import { Navigate, useLocation } from 'react-router-dom';
import { useAuth } from '../../context/AuthContext';
import { Card, LoadingState, PageContainer, SectionHeading } from '@vyasa/ui';

interface SupervisorRouteProps {
  children: React.ReactNode;
}

export const SupervisorRoute: React.FC<SupervisorRouteProps> = ({ children }) => {
  const { isAuthenticated, isLoading, isSupervisor, isSuperAdmin } = useAuth();
  const location = useLocation();

  if (isLoading) {
    return (
      <PageContainer narrow style={{ paddingTop: '80px', paddingBottom: '80px', textAlign: 'center' }}>
        <LoadingState message="Verifying Supervisor session..." />
      </PageContainer>
    );
  }

  if (!isAuthenticated) {
    return <Navigate to="/authority/login" state={{ from: location }} replace />;
  }

  if (isSuperAdmin || !isSupervisor) {
    return (
      <PageContainer narrow style={{ paddingTop: '60px', paddingBottom: '60px' }}>
        <SectionHeading
          eyebrow="SHODHSETU | SUPERVISOR SELF-SERVICE"
          title="Access Restricted"
          description="This portal is reserved for authenticated SHODHSETU Supervisors with Manager-enabled self-service access."
        />
        <Card>
          <p style={{ margin: 0, color: '#475569' }}>
            {isSuperAdmin
              ? 'Super Admin platform accounts are excluded from SHODHSETU Supervisor self-service.'
              : 'Your account does not carry the Supervisor self-service role.'}
          </p>
        </Card>
      </PageContainer>
    );
  }

  return <>{children}</>;
};
