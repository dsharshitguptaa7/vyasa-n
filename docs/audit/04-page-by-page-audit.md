# Report 4 — Page-by-Page Audit

## A. Public Website

| Route | Component | Verification | Findings |
|---|---|---|---|
| `/` | `EcosystemHome` + `LandingPage` | Live + Code | Uses `MainLayout` + `PageContainer`. `PublicNavbar` renders duplicate `id: 'anudaan'` (`1. जल्दी आ रहा है` & `2. अनुदान`), causing React key errors and routing "Coming Soon" to `/modules/yajur-veda/anudaan`. At 390px/360px, `.vyasa-pillar-card--anudaan` overflows (`404px` on `390px`) and clips silently due to `overflow-x: hidden`. |
| `/phd-admission` | `PhdAssistantPage` | Live + Code | Uses `MainLayout`. On mount, `messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' })` (`PhdAssistantPage.tsx` L77-78) scrolls `mainTop` to `-575px` (1440px) / `-1451px` (390px), pushing the header and `VYASA AI Assistant` masthead completely off-screen (`phd-admission__desktop-1440.png`). |
| `/modules/rig-veda`, `/modules/yajur-veda` | `RigVedaDashboardPage`, `YajurVedaDashboardPage` | Live + Code | Wrapped in `PublicShell`, `<PageContainer style={{ padding: '60px 0' }}>` wipes horizontal padding on desktop (only outer viewport edge protects it at <=768px). Placeholder cards only. |
| `/verify/:token` | `PublicCertificateVerificationPage` | Live + Code | Double-wrapped inside `PublicShell` (`App.tsx` has `<PublicCertificateVerificationPage />` directly on L437, and component itself wraps `<PublicShell>` on L78). Uses `<div style={{ maxWidth: '880px', margin: '40px auto', padding: '0 20px' }}>` instead of `PageContainer`. |

## B. Authentication Flows

| Route | Component | Verification | Findings |
|---|---|---|---|
| `/applicant/login` | `ApplicantLoginPage` | Live + Code | Clean `MainLayout` + `.vyasa-auth-page-container`. **Missing password recovery / "Forgot Password" link or flow.** Uses `VYASAWisdomModal` post-login, delaying dashboard entry until dismissed. |
| `/applicant/register` | `ApplicantRegisterPage` | Live + Code | Clean `MainLayout` + 2-column form collapsing to 1 column at `<=640px`. Loads subjects on mount; no password strength meter or inline duplicate email check until submit. |
| `/authority/login` | `AuthorityLoginPage` | Live + Code | Supports Email & VC Login ID modes, first-login password change, TOTP 2FA enrollment, and recovery codes. No self-service password reset if locked out. |
| Guarded Redirects (`/dashboard`, `/notifications`, `/admin/*`) | `AuthenticatedRoute`, `ApplicantRoute`, `AdminRoute`, `AuthorityScopedRoute` | Live (`/` redirects) + Code | `AuthenticatedRoute` redirects `/dashboard` and `/notifications` to `/login` → `/authority/login` (wrong portal for applicants!). All guards omit `state={{ from: location }}`, breaking deep-link return-after-login. |

## C. Applicant Experience

| Route | Component | Verification | Findings |
|---|---|---|---|
| `/dashboard` | `VyasaDashboardPage` | Code (Auth runtime unverified) | Uses `VyasaPortalLayout` → **0px top & side padding**. Banner touches header/sidebar. Role destination helpers disagree (`navigation.ts` points applicants to non-existent `/applicant/dashboard`). |
| `/profile` | `VyasaProfilePage` | Code (Auth runtime unverified) | Uses `VyasaPortalLayout` → **0px top & side padding**. Back button navigates to `/dashboard`. |
| `/notifications` | `NotificationCenterPage` | Code (Auth runtime unverified) | Uses `WorkspaceShell` + `<PageContainer style={{ padding: '32px 0 80px' }}>` (**0px horizontal padding**). `Notification.css` L46 has `grid-templateColumns` syntax typo breaking KPI grid. |
| `/atharva-veda/submit`, `/atharva-veda/my-grievances`, `/atharva-veda/student-records/me` | `GrievanceSubmitPage`, `ApplicantGrievanceListPage`, `MyStudentRecordPage` | Code (Auth runtime unverified) | All use `ApplicantLayout` → **0px top & side padding on desktop**; on mobile `<=1024px`, `UnifiedSidebar` fails to collapse, squeezing content to `130px`. |
| `/atharva-veda/grievance/:id` | `ApplicantGrievanceDetailPage` | Live (unauth) + Code | **No route guard in `App.tsx` L468.** Unauthenticated access mounts `ApplicantLayout` (`WorkspaceShell`) showing "Scholar" sidebar before failing on API 401 (`grievance-unauth-shell__desktop-1440.png`). |
| `/atharva-veda/e-files` | `NivaranEFilesPage` | Code (Auth runtime unverified) | Applicants get `ApplicantLayout` + `paddingBottom: 40px` (**0px top/side padding**); authorities get `WorkspaceShell` + `padding: 24px 20px 48px`. Breadcrumb `निवारण` hardcodes `/modules/atharva-veda/nivaran/assistant-dean/dashboard` for all non-applicants (L188), causing Access Denied for Managers/Deans! |
| `/atharva-veda/student-records` | `StudentMasterRecordsPage` | Code (Auth runtime unverified) | **Nested `WorkspaceShell` bug** when visited by an Applicant (`App.tsx` wraps in `WorkspaceShell`, then `MyStudentRecordPage` wraps in `ApplicantLayout` → `WorkspaceShell`). |

## D. Authority Experience

| Route | Component | Verification | Findings |
|---|---|---|---|
| `/atharva-veda/assistant-dean/dashboard`, `/cases`, `/associate-dean/dashboard`, `/cases` | `AssistantDeanDashboardPage`, `AssociateDeanDashboardPage` | Code (Auth runtime unverified) | Use `VyasaPortalLayout` with `<div style={{ maxWidth: 1200, margin: '0 auto', paddingBottom: 40 }}>` → **0px top & side padding**. |
| `/atharva-veda/manager/queue`, `/closure-queue`, `/manager/review/:id`, `/assistant-dean/grievances/:id` | `ManagerTriageQueuePage`, `ManagerClosureQueuePage`, `ManagerGrievanceReviewPage`, `AssistantDeanGrievanceDetailPage` | Code (Auth runtime unverified) | `<PageContainer style={{ padding: '40px 0' }}>` or `'36px 0 60px'` → **0px horizontal padding** on desktop. |
| `/atharva-veda/associate-dean/grievances/:id` | `AssociateDeanGrievanceDetailPage` | Code (Auth runtime unverified) | Uses standard `<PageContainer>` (`24px 32px 32px 32px`) — visually misaligned with sibling Assistant Dean / Manager pages. |
| `/atharva-veda/committees`, `/committees/:id`, `/applicants`, `/applicants/:userId` | `CommitteesListPage`, `CommitteeWorkspacePage`, `ApplicantDirectoryPage`, `ApplicantDirectoryDetailPage` | Code (Auth runtime unverified) | Uses raw `<div>` wrappers (`24px 20px 48px`, `maxWidth: 1200px` or `1240px`) and native `window.alert`/`window.prompt` (`CommitteesListPage.tsx` L126–158). |
| `/directives` | `AuthorityDirectivesPage` | Code (Auth runtime unverified) | Uses `PageContainer` (`paddingTop: 20px`), 2-column grid `minmax(300px, 360px) minmax(0, 1fr)` with no mobile stack breakpoint. |

## E. Administrative, Dean & VC Experience

| Route | Component | Verification | Findings |
|---|---|---|---|
| `/atharva-veda/dean/dashboard`, `/dean/reports`, `/dean/cases` | `DeanExecutiveDashboardPage`, `DeanExecutiveReportsPage`, `AuthorityCasesPage` | Code (Auth runtime unverified) | `<PageContainer style={{ padding: '32px 0 60px' }}>` (**0px horizontal padding**). `DeanExecutiveDashboardPage` is 2,164 lines in one file. |
| `/vc/directives` | `VcDirectivesPage` | Code (Auth runtime unverified) | `<PageContainer style={{ paddingTop: 20, paddingBottom: 28 }}>`; 2-column grid `minmax(310px, 370px) minmax(0, 1fr)` lacks mobile media query collapse. |
| `/admin`, `/admin/vc`, `/admin/atharva/*`, `/admin/sama/*`, `/admin/anudaan/*` | `AdminDashboardPage`, `AuthoritiesPage`, `AdminApplicantsPage`, `PublicationsPage`, `CertificatesPage`, `AnudaanSanctionRegisterPage`, etc. | Code (Auth runtime unverified) | `AdminDashboardPage` renders `<LoadingState />` **outside** `AdminLayout` during initial load (L54-56). All non-KC admin pages render with **0px canvas padding** because `AdminShell` uses `.vyasa-admin-canvas-inner` while `index.css` styles `.vyasa-admin-main-canvas`. |
| `/admin/knowledge-centre/*` | `KnowledgeDashboardPage`, `DocumentLibraryPage`, `UploadDocumentPage`, etc. | Code (Auth runtime unverified) | Uses `.vyasa-kc-page.p-6.max-w-7xl.mx-auto` (24px padding, 1280px max-width) and custom Tailwind-like utilities (`KnowledgeCenter.css`) + unimplemented `dark:*` classes. |

## F. Functional Pillars Summary

- **Nivaran (Atharva Veda):** Deepest module; mixes `ApplicantLayout`, `VyasaPortalLayout`, and `WorkspaceShell` + 4 different padding schemes + `CaseReview.css` custom cards (`.nivaran-card`, `.nivaran-case-header`) vs `@vyasa/ui` `<Card>`.
- **Samiksha (Sama Veda):** `SamaVedaDashboardPage` uses `samiksha.css` dark-navy/cyan aesthetic (`max-width: 1240px`), custom tab bar (`.samiksha-nav-bar`), auto-scrolls on mount on mobile, and has `justifyContent: center` CSS typo in PDF modal overlay.
- **Anudaan (Yajur Veda):** `AnudaanPortalPage` double-pads (`PageContainer` + `.anudaan-portal-container`), uses `#0B2545`/`#B45309`/`--font-heading` tokens, and `AnudaanSanctionLetterPage` nests `WorkspaceShell` inside `PublicShell`.
- **Rig Veda & Yajur Veda Root (`/modules/rig-veda`, `/modules/yajur-veda`):** Static placeholder cards inside `PublicShell`.
