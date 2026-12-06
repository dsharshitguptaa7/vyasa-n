import React from 'react';
import { Navigate } from 'react-router-dom';
import { useAuth } from '../../../../context/AuthContext';
import { WorkspaceShell } from '../../../../components/layout/WorkspaceShell';
import { MyStudentRecordPage } from './MyStudentRecordPage';
import { StudentRecordSearchPage } from './StudentRecordSearchPage';

export const StudentMasterRecordsPage: React.FC = () => {
  const { isApplicant, isAuthority, isViceChancellor, isDean, isAssociateDean, isAssistantDean, isManager, isAdmin } = useAuth();

  if (isApplicant) {
    return <MyStudentRecordPage />;
  }

  if (isAuthority || isViceChancellor || isDean || isAssociateDean || isAssistantDean || isManager) {
    return (
      <WorkspaceShell currentTab="governance">
        <StudentRecordSearchPage />
      </WorkspaceShell>
    );
  }

  if (isAdmin) {
    return <Navigate to="/admin" replace />;
  }

  return <Navigate to="/" replace />;
};
