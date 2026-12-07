export { AdminDashboardPage } from './pages/AdminDashboardPage';
export { VcAccountManagementPage } from './pages/vc/VcAccountManagementPage';
export { ContactUsManagementPage } from './pages/website/ContactUsManagementPage';
export { AuthoritiesPage } from './pages/atharva/AuthoritiesPage';
export { AdminApplicantsPage } from './pages/atharva/AdminApplicantsPage';
export { AdminApplicantDetailPage } from './pages/atharva/AdminApplicantDetailPage';
export { SubjectClustersPage } from './pages/atharva/SubjectClustersPage';
export { SubjectsPage } from './pages/atharva/SubjectsPage';
export { GrievanceClustersPage } from './pages/atharva/GrievanceClustersPage';
export { GrievanceCategoriesPage } from './pages/atharva/GrievanceCategoriesPage';
export { AuditLogsPage } from './pages/atharva/AuditLogsPage';

// Sama Veda CMS Pages
export { SamaOverviewPage } from './pages/sama/SamaOverviewPage';
export { PublicationsPage } from './pages/sama/PublicationsPage';
export { AuthorsPage } from './pages/sama/AuthorsPage';
export { BulletinsPage } from './pages/sama/BulletinsPage';
export { CertificatesPage } from './pages/sama/CertificatesPage';
export { CamProjectsPage } from './pages/sama/CamProjectsPage';
export { SpotlightsPage } from './pages/sama/SpotlightsPage';
export { ImportPage } from './pages/sama/ImportPage';

// Yajur Veda / ANUDAAN CMS Pages
export { AnudaanImpactPage } from './pages/anudaan/AnudaanImpactPage';
export { AnudaanSanctionRegisterPage } from './pages/anudaan/AnudaanSanctionRegisterPage';
export { AnudaanFelicitationPage } from './pages/anudaan/AnudaanFelicitationPage';
export { AnudaanGalleryPage } from './pages/anudaan/AnudaanGalleryPage';
export { AnudaanConfigPage } from './pages/anudaan/AnudaanConfigPage';

// AI Knowledge Centre Administration Pages & Styles
import './pages/knowledge/KnowledgeCenter.css';
export { KnowledgeDashboardPage } from './pages/knowledge/KnowledgeDashboardPage';
export { DocumentLibraryPage } from './pages/knowledge/DocumentLibraryPage';
export { UploadDocumentPage } from './pages/knowledge/UploadDocumentPage';
export { DocumentDetailPage } from './pages/knowledge/DocumentDetailPage';
export { ApprovalQueuePage } from './pages/knowledge/ApprovalQueuePage';
export { ProcessingQueuePage } from './pages/knowledge/ProcessingQueuePage';
export { FailedProcessingPage } from './pages/knowledge/FailedProcessingPage';

export { AdminNav } from './components/AdminNav';
export { AdminSidebar } from './components/AdminSidebar';
export { AdminLayout } from './components/AdminLayout';
export { AdminModuleToggleCard } from './components/AdminModuleToggleCard';
export { adminRoutes } from './routes';
export { adminService } from './services/adminService';
export { vcAdminService } from './services/vcAdminService';
export { atharvaAdminService } from './services/atharvaAdminService';
export { samaAdminService } from './services/samaAdminService';
export { anudaanAdminService } from './services/anudaanAdminService';
export { contactUsAdminService } from './services/contactUsAdminService';
export { knowledgeAdminService } from './services/knowledgeAdminService';
export type { ModuleRegistryItem, AdminStats } from './types';
export * from './types/vc';
export * from './types/atharva';
export * from './types/sama';
export * from './types/anudaan';
export * from './types/knowledge';
