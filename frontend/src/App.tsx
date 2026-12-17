import React, { useEffect, useState } from 'react';
import { BrowserRouter, Routes, Route, Navigate, useNavigate, useParams, useLocation } from 'react-router-dom';
import { AuthProvider, useAuth } from './context/AuthContext';
import {
  ApplicantRoute,
  AdminRoute,
  ManagerRoute,
  AuthorityScopedRoute,
  AuthenticatedRoute,
  VcRoute,
  SupervisorRoute,
} from './components/auth';
import {
  MainLayout,
  PublicOutletLayout,
  DualModeOutletLayout,
  PersistentWorkspaceOrGuestOutlet,
  AdminOutletLayout,
  WorkspaceShell,
} from './components/layout';
import { VedicInvocationWrapper } from './components/common/VedicInvocationWrapper';
import { LandingPage } from './features/landing';
import { ContactUsPage } from './features/contact-us/ContactUsPage';
import { AuthorityLoginPage, ApplicantLoginPage, ApplicantRegisterPage } from './features/auth';
import { VyasaDashboardPage, VyasaProfilePage } from './features/dashboard';
import { SystemBoundaryView } from './features/system';
import { RigVedaDashboardPage } from './modules/rig-veda';
import {
  YajurVedaDashboardPage,
  AnudaanPortalPage,
  AnudaanTrackingPage,
  AnudaanSanctionLetterPage,
  AnudaanWizardPage,
} from './modules/yajur-veda';
import { SamaVedaDashboardPage, PublicCertificateVerificationPage } from './modules/sama-veda';
import {
  NivaranWorkspacePage,
  GrievanceSubmitPage,
  ApplicantGrievanceListPage,
  ApplicantGrievanceDetailPage,
  ManagerTriageQueuePage,
  ManagerGrievanceReviewPage,
  AuthorityCasesPage,
  AssistantDeanDashboardPage,
  AssistantDeanGrievanceDetailPage,
  AssociateDeanDashboardPage,
  AssociateDeanGrievanceDetailPage,
  DeanExecutiveDashboardPage,
  DeanExecutiveReportsPage,
  ManagerClosureQueuePage,
  NivaranEFilesPage,
  StudentMasterRecordsPage,
  StudentMasterRecordDetailPage,
  MyStudentRecordPage,
  CommitteesListPage,
  CommitteeWorkspacePage,
  ApplicantDirectoryPage,
  ApplicantDirectoryDetailPage,
} from './modules/atharva-veda/nivaran';

import {
  AdminDashboardPage,
  VcAccountManagementPage,
  ContactUsManagementPage,
  AuthoritiesPage,
  AdminApplicantsPage,
  AdminApplicantDetailPage,
  SubjectClustersPage,
  SubjectsPage,
  GrievanceClustersPage,
  GrievanceCategoriesPage,
  AuditLogsPage,
  SamaOverviewPage,
  PublicationsPage,
  AuthorsPage,
  BulletinsPage,
  CertificatesPage,
  CamProjectsPage,
  SpotlightsPage,
  ImportPage,
  AnudaanSanctionRegisterPage,
  AnudaanFelicitationPage,
  AnudaanGalleryPage,
  AnudaanConfigPage,
  KnowledgeDashboardPage,
  DocumentLibraryPage,
  UploadDocumentPage,
  DocumentDetailPage,
  ApprovalQueuePage,
  ProcessingQueuePage,
  FailedProcessingPage,
} from './admin';
import {
  PhdPendencyDashboardPage,
  PhdCandidateRegisterPage,
  PhdCandidateDetailPage,
} from './modules/sama-veda/phd';
import {
  AnveshanDirectoriesPage,
  AnveshanResearcherRepositoryPage,
  AnveshanResearcherDetailPage,
  AnveshanResearchScholarsPage,
  AnveshanScholarDetailPage,
  AnveshanResearchAnalyticsPage,
  AnveshanPublicResearchersPage,
  AnveshanPublicRepositoryPage,
  AnveshanPublicSupervisorsPage,
  AnveshanPublicSupervisorProfilePage,
  AnveshanPublicScholarsPage,
  AnveshanPublicScholarProfilePage,
  SupervisorSelfServicePage,
  AnveshanDocumentReviewQueuePage,
  AnveshanBulkImportPage,
} from './modules/anveshan';
import { PhdAssistantPage } from './features/phd-rag';
import { NotificationCenterPage } from './features/notifications';
import { VcDirectivesPage } from './features/vc/pages/VcDirectivesPage';
import { AuthorityDirectivesPage } from './features/directives/AuthorityDirectivesPage';
import { Card, Badge, Button, PageContainer } from '@vyasa/ui';



const HOME_SPECIAL_TABS = new Set(['system', 'applicant', 'governance', 'phd-admission']);

const scrollToLandingAnchor = (
  rawId: string,
  behavior: ScrollBehavior = 'smooth'
) => {
  const id = rawId.replace(/^#/, '');
  if (!id || id === 'overview') {
    window.scrollTo({ top: 0, behavior });
    return;
  }
  const el =
    document.getElementById(id) ||
    (id === 'innovation' ? document.getElementById('research') : null) ||
    (id === 'pillars' ? document.getElementById('domains') : null);
  if (el) {
    el.scrollIntoView({ behavior });
  }
};

/**
 * Schedules a callback on the next animation frame after React commits the DOM
 * so layout geometry is ready without arbitrary fixed delays.
 */
function scheduleAfterLayout(callback: () => void): () => void {
  const rafId = window.requestAnimationFrame(callback);
  return () => {
    window.cancelAnimationFrame(rafId);
  };
}

const EcosystemHome: React.FC = () => {
  const location = useLocation();
  const navigate = useNavigate();

  const urlTab = React.useMemo(() => {
    const params = new URLSearchParams(location.search);
    return params.get('tab');
  }, [location.search]);

  const [currentTab, setCurrentTab] = useState<string>(() => {
    if (urlTab && HOME_SPECIAL_TABS.has(urlTab)) return urlTab;
    return location.hash ? location.hash.replace('#', '') : 'overview';
  });
  const skipHashScrollRef = React.useRef<string | null>(null);
  const prevHashRef = React.useRef<string>(location.hash);

  useEffect(() => {
    if (urlTab && HOME_SPECIAL_TABS.has(urlTab)) {
      prevHashRef.current = location.hash;
      setCurrentTab(urlTab);
      window.scrollTo({ top: 0, behavior: 'auto' });
      return;
    }

    const prevHash = prevHashRef.current;
    prevHashRef.current = location.hash;

    if (location.hash) {
      const hashId = location.hash.replace('#', '');
      setCurrentTab(hashId || 'overview');
      if (skipHashScrollRef.current === location.hash) {
        skipHashScrollRef.current = null;
        return;
      }
      return scheduleAfterLayout(() => scrollToLandingAnchor(hashId, 'auto'));
    }

    setCurrentTab((prev) => (HOME_SPECIAL_TABS.has(prev) ? 'overview' : prev));
    if (skipHashScrollRef.current === 'overview') {
      skipHashScrollRef.current = null;
      return;
    }
    if (prevHash) {
      return scheduleAfterLayout(() => window.scrollTo({ top: 0, behavior: 'auto' }));
    }
  }, [urlTab, location.hash, location.key]);

  const handleSelectTab = (tabId: string) => {
    if (HOME_SPECIAL_TABS.has(tabId)) {
      setCurrentTab(tabId);
      navigate(`/?tab=${encodeURIComponent(tabId)}`);
      window.scrollTo({ top: 0, behavior: 'smooth' });
      return;
    }

    const isReturningFromSpecialTab = Boolean(urlTab && HOME_SPECIAL_TABS.has(urlTab));
    const targetHashId =
      tabId === 'domains' || tabId === 'pillars' ? 'domains' : tabId;
    const targetHash = targetHashId === 'overview' ? '' : `#${targetHashId}`;
    setCurrentTab(tabId);

    if (targetHashId === 'overview') {
      if (location.search || location.hash) {
        skipHashScrollRef.current = isReturningFromSpecialTab ? null : 'overview';
        navigate('/');
      }
      if (isReturningFromSpecialTab) {
        window.scrollTo({ top: 0, behavior: 'smooth' });
      }
      return;
    }

    if (location.search || location.hash !== targetHash) {
      // Only skip the effect scroll when the target element is already mounted and PublicNavbar scrolled directly.
      skipHashScrollRef.current = isReturningFromSpecialTab ? null : targetHash;
      navigate(`/${targetHash}`);
    }
  };

  const renderTabContent = () => {
    switch (currentTab) {
      case 'system':
        return <SystemBoundaryView onReturnHome={() => handleSelectTab('overview')} />;

      case 'applicant':
        return (
          <PageContainer narrow style={{ padding: '60px 0' }}>
            <Card
              variant="scholarly"
              title="Doctoral Scholar & Applicant Portal"
              subtitle="Ecosystem Scholar Gateway"
              headerAction={<Badge variant="saffron">Applicant</Badge>}
            >
              <p style={{ color: 'var(--vyasa-text-secondary)', marginBottom: '20px', lineHeight: 1.6 }}>
                The applicant portal provides unified application lifecycle tracking, submission
                pipelines, status monitoring, and grievance management across all registered governance pillars.
              </p>
              <div style={{ display: 'flex', gap: '12px', flexWrap: 'wrap' }}>
                <Button variant="primary" size="sm" onClick={() => navigate('/applicant/login')}>
                  Applicant Login &rarr;
                </Button>
                <Button variant="outline" size="sm" onClick={() => navigate('/applicant/register')}>
                  Register as Applicant
                </Button>
                <Button variant="outline" size="sm" onClick={() => handleSelectTab('overview')}>
                  &larr; Return to Ecosystem Overview
                </Button>
              </div>
            </Card>
          </PageContainer>
        );

      case 'governance':
        return (
          <PageContainer narrow style={{ padding: '60px 0' }}>
            <Card
              variant="gold-accent"
              title="Institutional Governance Console"
              subtitle="Core Authority &amp; Policy Interface"
              headerAction={<Badge variant="teal">Authority</Badge>}
            >
              <p style={{ color: 'var(--vyasa-text-secondary)', marginBottom: '20px', lineHeight: 1.6 }}>
                The institutional governance console supports role-based case reviews, workflow
                supervision, policy compliance, and ecosystem telemetry for authorized university officers.
              </p>
              <div style={{ display: 'flex', gap: '12px', flexWrap: 'wrap' }}>
                <Button variant="primary" size="sm" onClick={() => navigate('/authority/login')}>
                  Authority Login &rarr;
                </Button>
                <Button variant="outline" size="sm" onClick={() => handleSelectTab('overview')}>
                  &larr; Return to Ecosystem Overview
                </Button>
              </div>
            </Card>
          </PageContainer>
        );

      case 'phd-admission':
        return <PhdAssistantPage />;

      case 'vision':
      case 'domains':
      case 'nivaran':
      case 'innovation':
      case 'pillars':
      case 'overview':
      default:
        return <LandingPage onEnterEcosystem={() => navigate('/applicant/login')} />;
    }
  };

  return (
    <MainLayout
      currentTab={currentTab}
      onSelectTab={handleSelectTab}
      onSignInClick={() => navigate('/applicant/login')}
    >
      {renderTabContent()}
    </MainLayout>
  );
};

interface DynamicParamRedirectProps {
  to: (params: Record<string, string | undefined>) => string;
}

/**
 * Dynamic parameter-preserving redirect.
 * Corrects React Router parameter-redirect defects by evaluating route parameters at runtime
 * and interpolating them into canonical destinations without literal string corruption.
 */
export const DynamicParamRedirect: React.FC<DynamicParamRedirectProps> = ({ to }) => {
  const params = useParams();
  const location = useLocation();
  const destination = to(params);
  return <Navigate to={`${destination}${location.search}${location.hash}`} replace />;
};

const PhdAssistantRouteWrapper: React.FC<{
  onSelectTab: (tabId: string) => void;
  onSignInClick: () => void;
}> = ({ onSelectTab, onSignInClick }) => {
  const { isAuthenticated } = useAuth();
  if (isAuthenticated) {
    return (
      <WorkspaceShell currentTab="phd-admission">
        <PhdAssistantPage />
      </WorkspaceShell>
    );
  }
  return (
    <MainLayout
      currentTab="phd-admission"
      onSelectTab={onSelectTab}
      onSignInClick={onSignInClick}
    >
      <PhdAssistantPage />
    </MainLayout>
  );
};

export const AppRoutes: React.FC = () => {
  const navigate = useNavigate();

  const handlePublicTabSelect = (tabId: string) => {
    switch (tabId) {
      case 'overview':
        navigate('/');
        break;
      case 'vision':
      case 'nivaran':
      case 'innovation':
      case 'values':
      case 'institution':
        navigate(`/#${tabId}`);
        break;
      case 'domains':
      case 'pillars':
        navigate('/#domains');
        break;
      case 'applicant':
      case 'governance':
      case 'system':
      case 'phd-admission':
        navigate(`/?tab=${encodeURIComponent(tabId)}`);
        break;
      default:
        navigate('/');
    }
  };

  return (
    <Routes>
      {/* 1. Public Ecosystem Home */}
      <Route path="/" element={<EcosystemHome />} />

      {/* 2. Pure Public Authentication & Info Routes (Shared PublicOutletLayout) */}
      <Route element={<PublicOutletLayout />}>
        <Route path="/contact-us" element={<ContactUsPage />} />
        <Route path="/applicant/login" element={<ApplicantLoginPage />} />
        <Route path="/applicant/register" element={<ApplicantRegisterPage />} />
        <Route path="/authority/login" element={<AuthorityLoginPage />} />
      </Route>

      {/* 3. Compatibility Auth & Assistant Redirects */}
      <Route path="/login" element={<Navigate to="/authority/login" replace />} />
      <Route path="/register" element={<Navigate to="/applicant/register" replace />} />
      <Route path="/phd" element={<Navigate to="/phd-admission" replace />} />
      <Route path="/vyasa-assistant" element={<Navigate to="/phd-admission" replace />} />
      <Route path="/assistant" element={<Navigate to="/phd-admission" replace />} />

      {/* 4. Persistent Workspace + Dual-Mode Shell Group
          - Authenticated users retain ONE persistent WorkspaceShell / UnifiedSidebar / Navbar / NotificationBellMenu
            across dashboard, grievance workflows, notifications, profile, /phd-admission, and module portals.
          - Unauthenticated guests pass straight through to DualModeOutletLayout (PublicShell) or route guards. */}
      <Route element={<PersistentWorkspaceOrGuestOutlet />}>
        {/* Ph.D. Admission Assistant (MainLayout for guests, persistent WorkspaceShell when authenticated) */}
        <Route
          path="/phd-admission"
          element={
            <PhdAssistantRouteWrapper
              onSelectTab={handlePublicTabSelect}
              onSignInClick={() => navigate('/applicant/login')}
            />
          }
        />

        {/* Public Digital Certificate Verification Routes (page manages guest PublicShell; authed shares WorkspaceShell) */}
        <Route path="/verify/:token" element={<PublicCertificateVerificationPage />} />
        <Route path="/certificates/verify/:token" element={<PublicCertificateVerificationPage />} />
        <Route path="/modules/sama-veda/verify/:token" element={<PublicCertificateVerificationPage />} />

        {/* Dual-Mode Veda Governance Portals (Guest PublicShell or shared persistent WorkspaceShell) */}
        <Route element={<DualModeOutletLayout />}>
          <Route path="/modules/rig-veda" element={<RigVedaDashboardPage />} />
          <Route path="/anveshan" element={<AnveshanPublicRepositoryPage />} />
          <Route path="/anveshan/supervisors" element={<AnveshanPublicSupervisorsPage />} />
          <Route
            path="/anveshan/supervisors/:supervisorIdOrSlug"
            element={<AnveshanPublicSupervisorProfilePage />}
          />
          <Route path="/anveshan/scholars" element={<AnveshanPublicScholarsPage />} />
          <Route
            path="/anveshan/scholars/:scholarIdOrSlug"
            element={<AnveshanPublicScholarProfilePage />}
          />
          <Route path="/anveshan/researchers" element={<AnveshanPublicResearchersPage />} />
          <Route path="/anveshan/researchers/:scholarId" element={<AnveshanPublicResearchersPage />} />
          <Route path="/modules/yajur-veda" element={<YajurVedaDashboardPage />} />
          <Route path="/modules/yajur-veda/anudaan" element={<AnudaanPortalPage />} />
          <Route path="/modules/yajur-veda/anudaan/apply" element={<AnudaanWizardPage />} />
          <Route path="/modules/yajur-veda/anudaan/track" element={<AnudaanTrackingPage />} />
          <Route path="/modules/yajur-veda/anudaan/sanction/:id" element={<AnudaanSanctionLetterPage />} />
          <Route path="/modules/sama-veda" element={<SamaVedaDashboardPage />} />
          <Route path="/modules/sama-veda/:tab" element={<SamaVedaDashboardPage />} />
          <Route path="/atharva-veda/workspace" element={<NivaranWorkspacePage />} />
        </Route>

        {/* Authenticated Unified VYASA Platform Workspace Routes */}
        <Route path="/dashboard" element={<AuthenticatedRoute><VyasaDashboardPage /></AuthenticatedRoute>} />
        <Route path="/profile" element={<AuthenticatedRoute><VyasaProfilePage /></AuthenticatedRoute>} />
        <Route path="/notifications" element={<AuthenticatedRoute><NotificationCenterPage /></AuthenticatedRoute>} />
        <Route path="/vc/directives" element={<VcRoute><VcDirectivesPage /></VcRoute>} />
        <Route path="/directives" element={<AuthenticatedRoute><AuthorityDirectivesPage /></AuthenticatedRoute>} />

        {/* Atharva Veda: Canonical Grievance Lifecycle */}
        <Route path="/atharva-veda/submit" element={<ApplicantRoute><GrievanceSubmitPage /></ApplicantRoute>} />
        <Route path="/atharva-veda/my-grievances" element={<ApplicantRoute><ApplicantGrievanceListPage /></ApplicantRoute>} />
        <Route path="/atharva-veda/grievance/:id" element={<AuthenticatedRoute><ApplicantGrievanceDetailPage /></AuthenticatedRoute>} />

        <Route path="/atharva-veda/manager/queue" element={<ManagerRoute><ManagerTriageQueuePage /></ManagerRoute>} />
        <Route path="/atharva-veda/manager/review/:id" element={<ManagerRoute><ManagerGrievanceReviewPage /></ManagerRoute>} />
        <Route path="/atharva-veda/manager/closure-queue" element={<ManagerRoute><ManagerClosureQueuePage /></ManagerRoute>} />

        {/* Atharva Veda: Scoped Authority Case Queues */}
        <Route
          path="/atharva-veda/assistant-dean/cases"
          element={
            <AuthorityScopedRoute allowedRoles={['ASSISTANT_DEAN']} roleTitle="Assistant Dean">
              <AssistantDeanDashboardPage />
            </AuthorityScopedRoute>
          }
        />
        <Route
          path="/atharva-veda/assistant-dean/dashboard"
          element={
            <AuthorityScopedRoute allowedRoles={['ASSISTANT_DEAN']} roleTitle="Assistant Dean">
              <AssistantDeanDashboardPage />
            </AuthorityScopedRoute>
          }
        />
        <Route
          path="/atharva-veda/assistant-dean/grievance/:id"
          element={
            <AuthorityScopedRoute allowedRoles={['ASSISTANT_DEAN']} roleTitle="Assistant Dean">
              <AssistantDeanGrievanceDetailPage />
            </AuthorityScopedRoute>
          }
        />
        <Route
          path="/atharva-veda/assistant-dean/grievances/:id"
          element={
            <AuthorityScopedRoute allowedRoles={['ASSISTANT_DEAN']} roleTitle="Assistant Dean">
              <AssistantDeanGrievanceDetailPage />
            </AuthorityScopedRoute>
          }
        />
        <Route
          path="/atharva-veda/associate-dean/cases"
          element={
            <AuthorityScopedRoute allowedRoles={['ASSOCIATE_DEAN']} roleTitle="Associate Dean">
              <AssociateDeanDashboardPage />
            </AuthorityScopedRoute>
          }
        />
        <Route
          path="/atharva-veda/associate-dean/dashboard"
          element={
            <AuthorityScopedRoute allowedRoles={['ASSOCIATE_DEAN']} roleTitle="Associate Dean">
              <AssociateDeanDashboardPage />
            </AuthorityScopedRoute>
          }
        />
        <Route
          path="/atharva-veda/associate-dean/grievance/:id"
          element={
            <AuthorityScopedRoute allowedRoles={['ASSOCIATE_DEAN']} roleTitle="Associate Dean">
              <AssociateDeanGrievanceDetailPage />
            </AuthorityScopedRoute>
          }
        />
        <Route
          path="/atharva-veda/associate-dean/grievances/:id"
          element={
            <AuthorityScopedRoute allowedRoles={['ASSOCIATE_DEAN']} roleTitle="Associate Dean">
              <AssociateDeanGrievanceDetailPage />
            </AuthorityScopedRoute>
          }
        />
        <Route
          path="/atharva-veda/dean/dashboard"
          element={
            <AuthorityScopedRoute allowedRoles={['DEAN', 'VICE_CHANCELLOR']} roleTitle="Dean or Vice Chancellor">
              <DeanExecutiveDashboardPage />
            </AuthorityScopedRoute>
          }
        />
        <Route
          path="/atharva-veda/dean/reports"
          element={
            <AuthorityScopedRoute allowedRoles={['DEAN', 'VICE_CHANCELLOR']} roleTitle="Dean or Vice Chancellor">
              <DeanExecutiveReportsPage />
            </AuthorityScopedRoute>
          }
        />
        <Route
          path="/atharva-veda/dean/cases"
          element={
            <AuthorityScopedRoute allowedRoles={['DEAN']} roleTitle="Dean">
              <AuthorityCasesPage forcedScope="DEAN" />
            </AuthorityScopedRoute>
          }
        />

        {/* Atharva Veda: E-Files & Student Master Records */}
        <Route path="/atharva-veda/e-files" element={<AuthenticatedRoute><NivaranEFilesPage /></AuthenticatedRoute>} />
        <Route path="/atharva-veda/student-records" element={<AuthenticatedRoute><StudentMasterRecordsPage /></AuthenticatedRoute>} />
        <Route path="/atharva-veda/student-records/me" element={<ApplicantRoute><MyStudentRecordPage /></ApplicantRoute>} />
        <Route path="/atharva-veda/student-records/:id" element={<AuthenticatedRoute><StudentMasterRecordDetailPage /></AuthenticatedRoute>} />

        {/* Atharva Veda: Authority Read-Only Applicant Directory */}
        <Route
          path="/atharva-veda/applicants"
          element={
            <AuthorityScopedRoute
              allowedRoles={['MANAGER', 'ASSISTANT_DEAN', 'ASSOCIATE_DEAN', 'DEAN', 'VICE_CHANCELLOR']}
              roleTitle="Applicant Directory"
            >
              <ApplicantDirectoryPage />
            </AuthorityScopedRoute>
          }
        />
        <Route
          path="/atharva-veda/applicants/:userId"
          element={
            <AuthorityScopedRoute
              allowedRoles={['MANAGER', 'ASSISTANT_DEAN', 'ASSOCIATE_DEAN', 'DEAN', 'VICE_CHANCELLOR']}
              roleTitle="Applicant Profile"
            >
              <ApplicantDirectoryDetailPage />
            </AuthorityScopedRoute>
          }
        />

        {/* Atharva Veda: Committee Management Workspace */}
        <Route
          path="/atharva-veda/committees"
          element={
            <AuthorityScopedRoute
              allowedRoles={['MANAGER', 'ASSISTANT_DEAN', 'ASSOCIATE_DEAN', 'DEAN', 'VICE_CHANCELLOR']}
              roleTitle="Committees Governance Directory"
            >
              <CommitteesListPage />
            </AuthorityScopedRoute>
          }
        />
        <Route
          path="/atharva-veda/committees/:id"
          element={
            <AuthorityScopedRoute
              allowedRoles={['MANAGER', 'ASSISTANT_DEAN', 'ASSOCIATE_DEAN', 'DEAN', 'VICE_CHANCELLOR']}
              roleTitle="Committee Dedicated Workspace"
            >
              <CommitteeWorkspacePage />
            </AuthorityScopedRoute>
          }
        />
        {/* ANVESHAN (Rig Veda — Research & Knowledge Creation) Directories */}
        <Route
          path="/modules/anveshan"
          element={
            <AuthorityScopedRoute
              allowedRoles={['MANAGER', 'ASSISTANT_DEAN', 'DEAN', 'VICE_CHANCELLOR']}
              excludeSuperAdmin
              roleTitle="ANVESHAN Research & Knowledge Creation"
            >
              <AnveshanDirectoriesPage initialSection="supervisors" />
            </AuthorityScopedRoute>
          }
        />
        <Route
          path="/modules/anveshan/supervisors"
          element={
            <AuthorityScopedRoute
              allowedRoles={['MANAGER', 'ASSISTANT_DEAN', 'DEAN', 'VICE_CHANCELLOR']}
              excludeSuperAdmin
              roleTitle="ANVESHAN Supervisor Directory"
            >
              <AnveshanDirectoriesPage initialSection="supervisors" />
            </AuthorityScopedRoute>
          }
        />
        <Route
          path="/modules/anveshan/research-centres"
          element={
            <AuthorityScopedRoute
              allowedRoles={['MANAGER', 'ASSISTANT_DEAN', 'DEAN', 'VICE_CHANCELLOR']}
              excludeSuperAdmin
              roleTitle="ANVESHAN Research Centre Directory"
            >
              <AnveshanDirectoriesPage initialSection="centres" />
            </AuthorityScopedRoute>
          }
        />
        <Route
          path="/modules/anveshan/scholars"
          element={
            <AuthorityScopedRoute
              allowedRoles={['MANAGER', 'ASSISTANT_DEAN', 'DEAN', 'VICE_CHANCELLOR']}
              excludeSuperAdmin
              roleTitle="ANVESHAN Research Scholars Directory"
            >
              <AnveshanResearchScholarsPage />
            </AuthorityScopedRoute>
          }
        />
        <Route
          path="/modules/anveshan/scholars/:scholarId"
          element={
            <AuthorityScopedRoute
              allowedRoles={['MANAGER', 'ASSISTANT_DEAN', 'DEAN', 'VICE_CHANCELLOR']}
              excludeSuperAdmin
              roleTitle="Research Scholar Profile"
            >
              <AnveshanScholarDetailPage />
            </AuthorityScopedRoute>
          }
        />
        <Route
          path="/modules/anveshan/researchers"
          element={
            <AuthorityScopedRoute
              allowedRoles={['MANAGER', 'ASSISTANT_DEAN', 'DEAN', 'VICE_CHANCELLOR']}
              excludeSuperAdmin
              roleTitle="ANVESHAN Researcher Repository"
            >
              <AnveshanResearcherRepositoryPage />
            </AuthorityScopedRoute>
          }
        />
        <Route
          path="/modules/anveshan/researchers/:category/:entityId"
          element={
            <AuthorityScopedRoute
              allowedRoles={['MANAGER', 'ASSISTANT_DEAN', 'DEAN', 'VICE_CHANCELLOR']}
              excludeSuperAdmin
              roleTitle="ANVESHAN Researcher Profile"
            >
              <AnveshanResearcherDetailPage />
            </AuthorityScopedRoute>
          }
        />
        <Route
          path="/modules/anveshan/analytics"
          element={
            <AuthorityScopedRoute
              allowedRoles={['MANAGER', 'ASSISTANT_DEAN', 'DEAN', 'VICE_CHANCELLOR']}
              excludeSuperAdmin
              roleTitle="ANVESHAN Research Analytics"
            >
              <AnveshanResearchAnalyticsPage />
            </AuthorityScopedRoute>
          }
        />
        <Route
          path="/modules/anveshan/documents/reviews"
          element={
            <AuthorityScopedRoute
              allowedRoles={['MANAGER', 'ASSISTANT_DEAN', 'DEAN', 'VICE_CHANCELLOR']}
              excludeSuperAdmin
              roleTitle="ANVESHAN Document Review Queue"
            >
              <AnveshanDocumentReviewQueuePage />
            </AuthorityScopedRoute>
          }
        />
        <Route
          path="/modules/anveshan/bulk-import"
          element={
            <AuthorityScopedRoute
              allowedRoles={['MANAGER']}
              excludeSuperAdmin
              roleTitle="SHODHSETU Bulk Entry & Import"
            >
              <AnveshanBulkImportPage />
            </AuthorityScopedRoute>
          }
        />
        <Route
          path="/modules/anveshan/supervisor"
          element={
            <SupervisorRoute>
              <SupervisorSelfServicePage />
            </SupervisorRoute>
          }
        />

        {/* SAMIKSHA Ph.D. Process Tracking */}
        <Route
          path="/modules/sama-veda/phd"
          element={
            <AuthorityScopedRoute
              allowedRoles={['MANAGER', 'ASSISTANT_DEAN', 'DEAN', 'VICE_CHANCELLOR']}
              excludeSuperAdmin
              roleTitle="SAMIKSHA Ph.D. Process Tracking"
            >
              <PhdPendencyDashboardPage />
            </AuthorityScopedRoute>
          }
        />
        <Route
          path="/modules/sama-veda/phd/candidates"
          element={
            <AuthorityScopedRoute
              allowedRoles={['MANAGER', 'ASSISTANT_DEAN', 'DEAN', 'VICE_CHANCELLOR']}
              excludeSuperAdmin
              roleTitle="SAMIKSHA Ph.D. Process Tracking"
            >
              <PhdCandidateRegisterPage />
            </AuthorityScopedRoute>
          }
        />
        <Route
          path="/modules/sama-veda/phd/candidates/:candidateId"
          element={
            <AuthorityScopedRoute
              allowedRoles={['MANAGER', 'ASSISTANT_DEAN', 'DEAN', 'VICE_CHANCELLOR']}
              excludeSuperAdmin
              roleTitle="SAMIKSHA Ph.D. Process Tracking"
            >
              <PhdCandidateDetailPage />
            </AuthorityScopedRoute>
          }
        />
        <Route
          path="/modules/sama-veda/phd/registries"
          element={<Navigate to="/modules/anveshan/supervisors" replace />}
        />
      </Route>

      {/* Legacy & Shorthand ANVESHAN Redirect */}
      <Route path="/anveshan/research-centres" element={<Navigate to="/modules/anveshan/research-centres" replace />} />

      {/* Legacy Authenticated Dashboard Redirects to Canonical /dashboard */}
      <Route path="/authority" element={<Navigate to="/dashboard" replace />} />
      <Route path="/applicant" element={<Navigate to="/dashboard" replace />} />
      <Route path="/scholar" element={<Navigate to="/dashboard" replace />} />

      {/* Legacy Yajur Veda / Anudaan & Sama Veda Redirects */}
      <Route
        path="/yajur-veda/anudaan/sanction/:id"
        element={<DynamicParamRedirect to={({ id }) => `/modules/yajur-veda/anudaan/sanction/${id || ''}`} />}
      />
      <Route
        path="/anudaan/sanction/:id"
        element={<DynamicParamRedirect to={({ id }) => `/modules/yajur-veda/anudaan/sanction/${id || ''}`} />}
      />
      <Route path="/anudaan" element={<Navigate to="/modules/yajur-veda/anudaan" replace />} />
      <Route path="/research/anudaan" element={<Navigate to="/modules/yajur-veda/anudaan" replace />} />
      <Route path="/anudaan/apply" element={<Navigate to="/modules/yajur-veda/anudaan/apply" replace />} />
      <Route path="/anudaan/track" element={<Navigate to="/modules/yajur-veda/anudaan/track" replace />} />
      <Route path="/sama-veda" element={<Navigate to="/modules/sama-veda" replace />} />
      <Route
        path="/sama-veda/:tab"
        element={<DynamicParamRedirect to={({ tab }) => `/modules/sama-veda/${tab || ''}`} />}
      />
      <Route path="/felicitation" element={<Navigate to="/modules/sama-veda" replace />} />
      <Route
        path="/felicitation/:tab"
        element={<DynamicParamRedirect to={({ tab }) => `/modules/sama-veda/${tab || ''}`} />}
      />
      <Route path="/atharva-veda" element={<Navigate to="/atharva-veda/workspace" replace />} />
      <Route
        path="/atharva-veda/student-records/search"
        element={<DynamicParamRedirect to={() => '/atharva-veda/student-records'} />}
      />
      <Route path="/modules/atharva-veda/nivaran/applicants" element={<Navigate to="/atharva-veda/applicants" replace />} />
      <Route
        path="/modules/atharva-veda/nivaran/applicants/:userId"
        element={<DynamicParamRedirect to={({ userId }) => `/atharva-veda/applicants/${userId || ''}`} />}
      />
      <Route path="/nivaran/applicants" element={<Navigate to="/atharva-veda/applicants" replace />} />

      {/* Legacy /modules/atharva-veda/nivaran/* redirects */}
      <Route path="/modules/atharva-veda" element={<Navigate to="/atharva-veda/workspace" replace />} />
      <Route path="/modules/atharva-veda/nivaran" element={<Navigate to="/atharva-veda/workspace" replace />} />
      <Route path="/modules/atharva-veda/nivaran/submit" element={<Navigate to="/atharva-veda/submit" replace />} />
      <Route path="/modules/atharva-veda/nivaran/my-grievances" element={<Navigate to="/atharva-veda/my-grievances" replace />} />
      <Route path="/modules/atharva-veda/nivaran/track" element={<Navigate to="/atharva-veda/my-grievances" replace />} />
      <Route
        path="/modules/atharva-veda/nivaran/grievance/:id"
        element={<DynamicParamRedirect to={({ id }) => `/atharva-veda/grievance/${id || ''}`} />}
      />
      <Route path="/modules/atharva-veda/nivaran/manager/queue" element={<Navigate to="/atharva-veda/manager/queue" replace />} />
      <Route
        path="/modules/atharva-veda/nivaran/manager/review/:id"
        element={<DynamicParamRedirect to={({ id }) => `/atharva-veda/manager/review/${id || ''}`} />}
      />
      <Route path="/modules/atharva-veda/nivaran/manager/closure-queue" element={<Navigate to="/atharva-veda/manager/closure-queue" replace />} />
      <Route path="/modules/atharva-veda/nivaran/assistant-dean/cases" element={<Navigate to="/atharva-veda/assistant-dean/cases" replace />} />
      <Route path="/modules/atharva-veda/nivaran/assistant-dean/dashboard" element={<Navigate to="/atharva-veda/assistant-dean/dashboard" replace />} />
      <Route
        path="/modules/atharva-veda/nivaran/assistant-dean/grievance/:id"
        element={<DynamicParamRedirect to={({ id }) => `/atharva-veda/assistant-dean/grievances/${id || ''}`} />}
      />
      <Route
        path="/modules/atharva-veda/nivaran/assistant-dean/grievances/:id"
        element={<DynamicParamRedirect to={({ id }) => `/atharva-veda/assistant-dean/grievances/${id || ''}`} />}
      />
      <Route path="/modules/atharva-veda/nivaran/associate-dean/cases" element={<Navigate to="/atharva-veda/associate-dean/cases" replace />} />
      <Route path="/modules/atharva-veda/nivaran/associate-dean/dashboard" element={<Navigate to="/atharva-veda/associate-dean/dashboard" replace />} />
      <Route
        path="/modules/atharva-veda/nivaran/associate-dean/grievance/:id"
        element={<DynamicParamRedirect to={({ id }) => `/atharva-veda/associate-dean/grievances/${id || ''}`} />}
      />
      <Route
        path="/modules/atharva-veda/nivaran/associate-dean/grievances/:id"
        element={<DynamicParamRedirect to={({ id }) => `/atharva-veda/associate-dean/grievances/${id || ''}`} />}
      />
      <Route path="/modules/atharva-veda/nivaran/dean/dashboard" element={<Navigate to="/atharva-veda/dean/dashboard" replace />} />
      <Route path="/modules/atharva-veda/nivaran/dean/reports" element={<Navigate to="/atharva-veda/dean/reports" replace />} />
      <Route path="/modules/atharva-veda/nivaran/dean/cases" element={<Navigate to="/atharva-veda/dean/cases" replace />} />
      <Route path="/modules/atharva-veda/nivaran/e-files" element={<Navigate to="/atharva-veda/e-files" replace />} />
      <Route path="/modules/atharva-veda/nivaran/student-records" element={<Navigate to="/atharva-veda/student-records" replace />} />
      <Route path="/modules/atharva-veda/nivaran/student-records/me" element={<Navigate to="/atharva-veda/student-records/me" replace />} />
      <Route
        path="/modules/atharva-veda/nivaran/student-records/search"
        element={<DynamicParamRedirect to={() => '/atharva-veda/student-records'} />}
      />
      <Route
        path="/modules/atharva-veda/nivaran/student-records/:id"
        element={<DynamicParamRedirect to={({ id }) => `/atharva-veda/student-records/${id || ''}`} />}
      />
      <Route path="/modules/atharva-veda/nivaran/committees" element={<Navigate to="/atharva-veda/committees" replace />} />
      <Route
        path="/modules/atharva-veda/nivaran/committees/:id"
        element={<DynamicParamRedirect to={({ id }) => `/atharva-veda/committees/${id || ''}`} />}
      />

      {/* Legacy /atharva-veda/nivaran/* redirects */}
      <Route path="/atharva-veda/nivaran" element={<Navigate to="/atharva-veda/workspace" replace />} />
      <Route path="/atharva-veda/nivaran/submit" element={<Navigate to="/atharva-veda/submit" replace />} />
      <Route path="/atharva-veda/nivaran/my-grievances" element={<Navigate to="/atharva-veda/my-grievances" replace />} />
      <Route
        path="/atharva-veda/nivaran/grievance/:id"
        element={<DynamicParamRedirect to={({ id }) => `/atharva-veda/grievance/${id || ''}`} />}
      />
      <Route path="/atharva-veda/nivaran/manager/queue" element={<Navigate to="/atharva-veda/manager/queue" replace />} />
      <Route
        path="/atharva-veda/nivaran/manager/review/:id"
        element={<DynamicParamRedirect to={({ id }) => `/atharva-veda/manager/review/${id || ''}`} />}
      />
      <Route path="/atharva-veda/nivaran/manager/closure-queue" element={<Navigate to="/atharva-veda/manager/closure-queue" replace />} />
      <Route path="/atharva-veda/nivaran/assistant-dean/dashboard" element={<Navigate to="/atharva-veda/assistant-dean/dashboard" replace />} />
      <Route path="/atharva-veda/nivaran/assistant-dean/cases" element={<Navigate to="/atharva-veda/assistant-dean/cases" replace />} />
      <Route
        path="/atharva-veda/nivaran/assistant-dean/grievance/:id"
        element={<DynamicParamRedirect to={({ id }) => `/atharva-veda/assistant-dean/grievances/${id || ''}`} />}
      />
      <Route
        path="/atharva-veda/nivaran/assistant-dean/grievances/:id"
        element={<DynamicParamRedirect to={({ id }) => `/atharva-veda/assistant-dean/grievances/${id || ''}`} />}
      />
      <Route path="/atharva-veda/nivaran/associate-dean/dashboard" element={<Navigate to="/atharva-veda/associate-dean/dashboard" replace />} />
      <Route path="/atharva-veda/nivaran/associate-dean/cases" element={<Navigate to="/atharva-veda/associate-dean/cases" replace />} />
      <Route
        path="/atharva-veda/nivaran/associate-dean/grievance/:id"
        element={<DynamicParamRedirect to={({ id }) => `/atharva-veda/associate-dean/grievances/${id || ''}`} />}
      />
      <Route
        path="/atharva-veda/nivaran/associate-dean/grievances/:id"
        element={<DynamicParamRedirect to={({ id }) => `/atharva-veda/associate-dean/grievances/${id || ''}`} />}
      />
      <Route path="/atharva-veda/nivaran/dean/dashboard" element={<Navigate to="/atharva-veda/dean/dashboard" replace />} />
      <Route path="/atharva-veda/nivaran/dean/reports" element={<Navigate to="/atharva-veda/dean/reports" replace />} />
      <Route path="/atharva-veda/nivaran/dean/cases" element={<Navigate to="/atharva-veda/dean/cases" replace />} />
      <Route path="/atharva-veda/nivaran/e-files" element={<Navigate to="/atharva-veda/e-files" replace />} />
      <Route path="/atharva-veda/nivaran/student-records" element={<Navigate to="/atharva-veda/student-records" replace />} />
      <Route path="/atharva-veda/nivaran/student-records/me" element={<Navigate to="/atharva-veda/student-records/me" replace />} />
      <Route
        path="/atharva-veda/nivaran/student-records/search"
        element={<DynamicParamRedirect to={() => '/atharva-veda/student-records'} />}
      />
      <Route
        path="/atharva-veda/nivaran/student-records/:id"
        element={<DynamicParamRedirect to={({ id }) => `/atharva-veda/student-records/${id || ''}`} />}
      />
      <Route path="/atharva-veda/nivaran/committees" element={<Navigate to="/atharva-veda/committees" replace />} />
      <Route
        path="/atharva-veda/nivaran/committees/:id"
        element={<DynamicParamRedirect to={({ id }) => `/atharva-veda/committees/${id || ''}`} />}
      />

      {/* Legacy /nivaran/* and applicant aliases */}
      <Route path="/applicant/submit-grievance" element={<Navigate to="/atharva-veda/submit" replace />} />
      <Route path="/applicant/my-grievances" element={<Navigate to="/atharva-veda/my-grievances" replace />} />
      <Route path="/applicant/track" element={<Navigate to="/atharva-veda/my-grievances" replace />} />
      <Route path="/track-grievance" element={<Navigate to="/atharva-veda/my-grievances" replace />} />
      <Route path="/modules/nivaran" element={<Navigate to="/atharva-veda/workspace" replace />} />
      <Route path="/nivaran" element={<Navigate to="/atharva-veda/workspace" replace />} />
      <Route path="/nivaran/submit" element={<Navigate to="/atharva-veda/submit" replace />} />
      <Route path="/nivaran/my-grievances" element={<Navigate to="/atharva-veda/my-grievances" replace />} />
      <Route
        path="/nivaran/grievance/:id"
        element={<DynamicParamRedirect to={({ id }) => `/atharva-veda/grievance/${id || ''}`} />}
      />
      <Route path="/nivaran/manager/queue" element={<Navigate to="/atharva-veda/manager/queue" replace />} />
      <Route
        path="/nivaran/manager/review/:id"
        element={<DynamicParamRedirect to={({ id }) => `/atharva-veda/manager/review/${id || ''}`} />}
      />
      <Route path="/nivaran/manager/closure-queue" element={<Navigate to="/atharva-veda/manager/closure-queue" replace />} />
      <Route path="/nivaran/assistant-dean/dashboard" element={<Navigate to="/atharva-veda/assistant-dean/dashboard" replace />} />
      <Route path="/nivaran/assistant-dean/cases" element={<Navigate to="/atharva-veda/assistant-dean/cases" replace />} />
      <Route
        path="/nivaran/assistant-dean/grievance/:id"
        element={<DynamicParamRedirect to={({ id }) => `/atharva-veda/assistant-dean/grievances/${id || ''}`} />}
      />
      <Route
        path="/nivaran/assistant-dean/grievances/:id"
        element={<DynamicParamRedirect to={({ id }) => `/atharva-veda/assistant-dean/grievances/${id || ''}`} />}
      />
      <Route path="/associate-dean" element={<Navigate to="/atharva-veda/associate-dean/dashboard" replace />} />
      <Route path="/nivaran/associate-dean/dashboard" element={<Navigate to="/atharva-veda/associate-dean/dashboard" replace />} />
      <Route path="/nivaran/associate-dean/cases" element={<Navigate to="/atharva-veda/associate-dean/cases" replace />} />
      <Route path="/dean/dashboard" element={<Navigate to="/atharva-veda/dean/dashboard" replace />} />
      <Route path="/dean/reports" element={<Navigate to="/atharva-veda/dean/reports" replace />} />
      <Route path="/nivaran/dean/dashboard" element={<Navigate to="/atharva-veda/dean/dashboard" replace />} />
      <Route path="/nivaran/dean/reports" element={<Navigate to="/atharva-veda/dean/reports" replace />} />
      <Route path="/nivaran/dean/cases" element={<Navigate to="/atharva-veda/dean/cases" replace />} />
      <Route
        path="/nivaran/student-records/search"
        element={<DynamicParamRedirect to={() => '/atharva-veda/student-records'} />}
      />
      <Route path="/nivaran/student-records/me" element={<Navigate to="/atharva-veda/student-records/me" replace />} />
      <Route path="/nivaran/student-records" element={<Navigate to="/atharva-veda/student-records" replace />} />
      <Route path="/nivaran/committees" element={<Navigate to="/atharva-veda/committees" replace />} />
      <Route
        path="/nivaran/committees/:id"
        element={<DynamicParamRedirect to={({ id }) => `/atharva-veda/committees/${id || ''}`} />}
      />
      <Route path="/committees" element={<Navigate to="/atharva-veda/committees" replace />} />

      {/* 8. Institutional Admin Console (Persistent AdminOutletLayout Boundary) */}
      <Route
        path="/admin/audit-logs"
        element={<DynamicParamRedirect to={() => '/admin/atharva/audit-logs'} />}
      />
      <Route element={<AdminOutletLayout />}>
        <Route
          path="/admin"
          element={
            <AdminRoute>
              <AdminDashboardPage />
            </AdminRoute>
          }
        />
        <Route
          path="/admin/vc"
          element={
            <AdminRoute allowedRoles={['super_admin']}>
              <VcAccountManagementPage />
            </AdminRoute>
          }
        />
        <Route
          path="/admin/atharva/authorities"
          element={
            <AdminRoute>
              <AuthoritiesPage />
            </AdminRoute>
          }
        />
        <Route
          path="/admin/atharva/applicants"
          element={
            <AdminRoute>
              <AdminApplicantsPage />
            </AdminRoute>
          }
        />
        <Route
          path="/admin/atharva/applicants/:userId"
          element={
            <AdminRoute>
              <AdminApplicantDetailPage />
            </AdminRoute>
          }
        />
        <Route
          path="/admin/atharva/subject-clusters"
          element={
            <AdminRoute>
              <SubjectClustersPage />
            </AdminRoute>
          }
        />
        <Route
          path="/admin/atharva/subjects"
          element={
            <AdminRoute>
              <SubjectsPage />
            </AdminRoute>
          }
        />
        <Route
          path="/admin/atharva/grievance-clusters"
          element={
            <AdminRoute>
              <GrievanceClustersPage />
            </AdminRoute>
          }
        />
        <Route
          path="/admin/atharva/categories"
          element={
            <AdminRoute>
              <GrievanceCategoriesPage />
            </AdminRoute>
          }
        />
        <Route
          path="/admin/atharva/audit-logs"
          element={
            <AdminRoute>
              <AuditLogsPage />
            </AdminRoute>
          }
        />

        {/* ANVESHAN (Sama Veda) CMS Routes */}
        <Route
          path="/admin/sama"
          element={
            <AdminRoute allowedRoles={['super_admin', 'administrator', 'sama_content_admin', 'sama_content_editor']}>
              <SamaOverviewPage />
            </AdminRoute>
          }
        />
        <Route
          path="/admin/sama/publications"
          element={
            <AdminRoute allowedRoles={['super_admin', 'administrator', 'sama_content_admin', 'sama_content_editor']}>
              <PublicationsPage />
            </AdminRoute>
          }
        />
        <Route
          path="/admin/sama/authors"
          element={
            <AdminRoute allowedRoles={['super_admin', 'administrator', 'sama_content_admin', 'sama_content_editor']}>
              <AuthorsPage />
            </AdminRoute>
          }
        />
        <Route
          path="/admin/sama/bulletins"
          element={
            <AdminRoute allowedRoles={['super_admin', 'administrator', 'sama_content_admin', 'sama_content_editor']}>
              <BulletinsPage />
            </AdminRoute>
          }
        />
        <Route
          path="/admin/sama/certificates"
          element={
            <AdminRoute allowedRoles={['super_admin', 'administrator', 'sama_content_admin', 'sama_content_editor']}>
              <CertificatesPage />
            </AdminRoute>
          }
        />
        <Route
          path="/admin/sama/cam-projects"
          element={
            <AdminRoute allowedRoles={['super_admin', 'administrator', 'sama_content_admin', 'sama_content_editor']}>
              <CamProjectsPage />
            </AdminRoute>
          }
        />
        <Route
          path="/admin/sama/spotlights"
          element={
            <AdminRoute allowedRoles={['super_admin', 'administrator', 'sama_content_admin', 'sama_content_editor']}>
              <SpotlightsPage />
            </AdminRoute>
          }
        />
        <Route
          path="/admin/sama/import"
          element={
            <AdminRoute allowedRoles={['super_admin', 'administrator', 'sama_content_admin']}>
              <ImportPage />
            </AdminRoute>
          }
        />

        {/* ANUDAAN (Yajur Veda) Administration Routes */}
        <Route
          path="/admin/anudaan"
          element={
            <AdminRoute
              allowedRoles={['super_admin', 'administrator', 'anudaan_admin', 'anudaan_finance_officer']}
              requiredPermission="anudaan:finance:manage"
            >
              <AnudaanSanctionRegisterPage />
            </AdminRoute>
          }
        />
        <Route
          path="/admin/anudaan/felicitations"
          element={
            <AdminRoute
              allowedRoles={['super_admin', 'administrator', 'anudaan_admin', 'anudaan_finance_officer']}
              requiredPermission="anudaan:finance:manage"
            >
              <AnudaanFelicitationPage />
            </AdminRoute>
          }
        />
        <Route
          path="/admin/anudaan/gallery"
          element={
            <AdminRoute
              allowedRoles={['super_admin', 'administrator', 'anudaan_admin', 'anudaan_gallery_editor']}
              requiredPermission="anudaan:gallery:edit"
            >
              <AnudaanGalleryPage />
            </AdminRoute>
          }
        />
        <Route
          path="/admin/anudaan/config"
          element={
            <AdminRoute
              allowedRoles={['super_admin', 'administrator', 'anudaan_admin']}
              requiredPermission="anudaan:config:manage"
            >
              <AnudaanConfigPage />
            </AdminRoute>
          }
        />

        {/* VYASAᴺ AI Knowledge Centre (Strict SADMIN Authorization) */}
        <Route
          path="/admin/knowledge-centre"
          element={
            <AdminRoute allowedRoles={['super_admin']}>
              <KnowledgeDashboardPage />
            </AdminRoute>
          }
        />
        <Route
          path="/admin/knowledge-centre/documents"
          element={
            <AdminRoute allowedRoles={['super_admin']}>
              <DocumentLibraryPage />
            </AdminRoute>
          }
        />
        <Route
          path="/admin/knowledge-centre/upload"
          element={
            <AdminRoute allowedRoles={['super_admin']}>
              <UploadDocumentPage />
            </AdminRoute>
          }
        />
        <Route
          path="/admin/knowledge-centre/documents/:documentId"
          element={
            <AdminRoute allowedRoles={['super_admin']}>
              <DocumentDetailPage />
            </AdminRoute>
          }
        />
        <Route
          path="/admin/knowledge-centre/approvals"
          element={
            <AdminRoute allowedRoles={['super_admin']}>
              <ApprovalQueuePage />
            </AdminRoute>
          }
        />
        <Route
          path="/admin/knowledge-centre/processing"
          element={
            <AdminRoute allowedRoles={['super_admin']}>
              <ProcessingQueuePage />
            </AdminRoute>
          }
        />
        <Route
          path="/admin/knowledge-centre/failed"
          element={
            <AdminRoute allowedRoles={['super_admin']}>
              <FailedProcessingPage />
            </AdminRoute>
          }
        />
        <Route
          path="/admin/website/contact-us"
          element={
            <AdminRoute allowedRoles={['super_admin']}>
              <ContactUsManagementPage />
            </AdminRoute>
          }
        />
      </Route>

      {/* 9. Fallback */}
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
};

export const App: React.FC = () => {
  return (
    <BrowserRouter>
      <AuthProvider>
        <VedicInvocationWrapper>
          <AppRoutes />
        </VedicInvocationWrapper>
      </AuthProvider>
    </BrowserRouter>
  );
};

export default App;
