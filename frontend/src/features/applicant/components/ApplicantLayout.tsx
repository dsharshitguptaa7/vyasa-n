import React from 'react';
import { WorkspaceShell } from '../../../components/layout/WorkspaceShell';
import {
  useRegisterShellCallbacks,
  useShellContext,
} from '../../../components/layout/ShellContext';
import { ApplicantSidebar } from './ApplicantSidebar';

export interface ApplicantLayoutProps {
  children: React.ReactNode;
  activeTab?: string;
  onOpenProfile?: () => void;
  onOpenHelp?: () => void;
  className?: string;
  style?: React.CSSProperties;
}

/**
 * ApplicantLayout (WorkspaceShell): Scholar/Applicant workspace layout.
 * Standardized on the global WorkspaceShell architecture with ApplicantSidebar
 * and fluid canvas scrolling. No duplicate shells or marketing footers.
 */
export const ApplicantLayout: React.FC<ApplicantLayoutProps> = ({
  children,
  activeTab = 'my-grievances',
  onOpenProfile,
  onOpenHelp,
  className = '',
  style,
}) => {
  const { isInsideWorkspaceShell } = useShellContext();

  useRegisterShellCallbacks(isInsideWorkspaceShell, {
    onOpenProfile,
    onOpenHelp,
  });

  const canvasContent = (
    <div
      className="vyasa-applicant-main-canvas"
      style={{
        width: '100%',
        minWidth: 0,
        boxSizing: 'border-box',
      }}
    >
      {children}
    </div>
  );

  if (isInsideWorkspaceShell) {
    return canvasContent;
  }

  return (
    <WorkspaceShell
      currentTab="pillars"
      className={`vyasa-applicant-workspace-layout ${className}`.trim()}
      style={style}
      sidebar={
        <ApplicantSidebar
          activeTab={activeTab}
          onOpenProfile={onOpenProfile}
          onOpenHelp={onOpenHelp}
        />
      }
    >
      {canvasContent}
    </WorkspaceShell>
  );
};
