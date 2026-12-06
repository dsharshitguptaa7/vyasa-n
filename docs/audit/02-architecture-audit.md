# Report 2 — Frontend Architecture Audit

## 1. Entry Points & Global Style Pipeline

- **HTML & JS Entry:** `frontend/index.html` → `frontend/src/main.tsx` (mounts `<StrictMode><App /></StrictMode>` and imports `./index.css`).
- **Root Component (`frontend/src/App.tsx`):** Wraps `<BrowserRouter>` → `<AuthProvider>` (`frontend/src/context/AuthContext.tsx`) → `<VedicInvocationWrapper>` (`frontend/src/components/common/VedicInvocationWrapper.tsx`) → `<AppRoutes />`.
- **Global Stylesheet Cascade (`frontend/src/index.css`):**
  1. Line 2: `@import '../../packages/ui/src/styles/index.css';` (imports `tokens/colors.css`, `tokens/typography.css`, `tokens/variables.css`, and `styles/components.css`).
  2. Line 3: `@import './admin/pages/knowledge/KnowledgeCenter.css';` — **Architectural Defect:** Utility classes (`.hidden { display: none !important; }`, `.flex`, `.grid`, `.p-4`, `.p-6`, `.max-w-7xl`) and bare element selectors (`input[type="text"]`, `input[type="date"]`, `select`, `textarea`, `table`, `th`, `td`, `thead th` at lines 304–368) from the Knowledge Centre admin module are injected globally into every page.
  3. Module-specific CSS files imported inside feature components: `PublicNavbar.css`, `LandingPage.css`, `Auth.css`, `Dashboard.css`, `Notification.css`, `PhdAssistant.css`, `CaseReview.css`, `samiksha.css`, `AnudaanPortalPage.css`, `VedicInvocation.css`, `VYASAWisdomModal.css`.
  4. **Orphaned Stylesheet:** `frontend/src/styles/index.css` (666 lines) defines an unrelated dark-theme design system (`--color-bg: #0b0f19`, `.vy-app-layout`, `.vy-btn`, `.vy-card`), referenced only by unused components `frontend/src/components/common/Button.tsx` and `Card.tsx`.

## 2. Route Architecture & Layout Hierarchy

All routes are declared in a single 1,151-line `App.tsx` file (`frontend/src/admin/routes.tsx` exports an unused `adminRoutes` snippet).

```
<BrowserRouter>
 └─ <AuthProvider>
     └─ <VedicInvocationWrapper> (6.8s min blocking overlay on fresh sessionStorage)
         └─ <AppRoutes>
             ├─ Public / Auth Routes
             │   ├─ /, /phd-admission, /applicant/login, /applicant/register, /authority/login
             │   │   └─ <MainLayout> (Navbar -> PublicNavbar + <main> + Footer)
             │   ├─ /modules/rig-veda, /modules/yajur-veda, /modules/yajur-veda/anudaan*,
             │   │  /modules/sama-veda*, /atharva-veda/workspace, /verify/:token
             │   │   └─ <PublicShell>
             │   │       ├─ if unauthenticated: Navbar(PublicNavbar) + <main> + Footer
             │   │       └─ if authenticated:   <WorkspaceShell>
             │   └─ /modules/yajur-veda/anudaan/sanction/:id
             │       └─ <PublicShell> ─► <AnudaanSanctionLetterPage> ─► <WorkspaceShell>  [NESTED SHELL]
             │
             ├─ Authenticated Portal & Shared Routes
             │   ├─ /dashboard, /profile
             │   │   └─ <VyasaPortalLayout> ─► <WorkspaceShell sidebar={<UnifiedSidebar />}>
             │   ├─ /notifications, /vc/directives, /directives
             │   │   └─ <WorkspaceShell> (default UnifiedSidebar)
             │   └─ /atharva-veda/submit, /atharva-veda/my-grievances, /atharva-veda/student-records/me
             │       └─ <ApplicantLayout> ─► <WorkspaceShell sidebar={<ApplicantSidebar>}>
             │
             ├─ Nivaran Authority & Shared Routes
             │   ├─ /atharva-veda/assistant-dean/(cases|dashboard), /atharva-veda/associate-dean/(cases|dashboard)
             │   │   └─ <VyasaPortalLayout> ─► <WorkspaceShell>
             │   ├─ /atharva-veda/manager/*, /atharva-veda/dean/*, /atharva-veda/assistant-dean/grievances/:id,
             │   │  /atharva-veda/associate-dean/grievances/:id, /atharva-veda/applicants*, /atharva-veda/committees*
             │   │   └─ <WorkspaceShell>
             │   ├─ /atharva-veda/student-records
             │   │   └─ <WorkspaceShell> ─► if Applicant: <MyStudentRecordPage> ─► <ApplicantLayout> ─► <WorkspaceShell> [NESTED SHELL]
             │   ├─ /atharva-veda/e-files
             │   │   └─ Page-internal switch: Applicant -> <ApplicantLayout>, Authority/Admin -> <WorkspaceShell>
             │   └─ /atharva-veda/grievance/:id  [NO ROUTE GUARD]
             │       └─ Page-internal switch: Authority/Manager/Admin -> <WorkspaceShell>, else <ApplicantLayout>
             │
             └─ Admin Console Routes (/admin, /admin/vc, /admin/atharva/*, /admin/sama/*, /admin/anudaan/*, /admin/knowledge-centre/*)
                 └─ <AdminRoute> ─► Page-internal <AdminLayout> ─► <AdminShell> ─► <WorkspaceShell sidebar={<AdminSidebar />}>
```

## 3. Shared vs. Duplicated vs. Orphaned Components

| Category | Components / Modules | Observation |
|---|---|---|
| **Shared UI Package (`packages/ui`)** | `Button`, `Card`, `Badge`, `StatusBadge`, `Input`, `Select`, `Modal`, `PageContainer`, `SectionHeading`, `TableCard`, `LoadingState`, `EmptyState`, `ErrorState`, `Toast`, `InstitutionalHeader`, `InstitutionalFooter`, `UniversityBrand`, `VyasaLogo`, `AppIcon` | Solid foundation, but inconsistently adopted across modules and sometimes bypassed with raw `<div>`, `<button>`, `<input>`, `<table>`, and `window.alert`/`window.prompt`. |
| **Duplicated Shells & Sidebars** | `MainLayout.tsx` vs `PublicShell.tsx` | Both wrap `Navbar` + `<main>` + `Footer` when unauthenticated; `MainLayout` adds `paddingBottom: 48px` while `PublicShell` adds `0px` and switches to `WorkspaceShell` when authenticated. |
| **Duplicated Sidebars** | `UnifiedSidebar.tsx`, `AdminSidebar.tsx`, `ApplicantSidebar.tsx` (legacy tab mode), `VyasaPortalSidebar.tsx` (unused) | `UnifiedSidebar` and `AdminSidebar` are completely separate implementations with different visual structures, mobile toggles, and logout logic (`UnifiedSidebar` sets `vyasa_clear_redirect`, `AdminSidebar` does not). |
| **Duplicated Role Routing** | `getRoleDashboardDestination` in `frontend/src/config/navigation.ts` (L587) vs `frontend/src/components/common/PageHeader.tsx` (L46) | Conflicting destinations: `navigation.ts` sends `isApplicant` to `/applicant/dashboard` (a non-existent route!) and VC to `/dashboard`; `PageHeader.tsx` sends `isApplicant` to `/atharva-veda/my-grievances` and VC to `/atharva-veda/dean/dashboard`. |
| **Orphaned / Dead Code** | `frontend/src/components/common/Button.tsx`, `Card.tsx`, `ServicesMenu.tsx`, `ProfileMenu.tsx`; `frontend/src/styles/index.css`; `frontend/src/admin/routes.tsx`; `frontend/src/features/applicant/pages/ApplicantDashboardPage.tsx`; `frontend/src/features/dashboard/AuthorityDashboard.tsx`; `frontend/src/features/dashboard/components/VyasaPortalSidebar.tsx`; `frontend/src/modules/atharva-veda/nivaran/components/NivaranNav.tsx` | Remain in the tree with legacy styles/routes (`/modules/atharva-veda/nivaran/*`, `.vy-btn`), creating maintenance confusion. |

## 4. State Management, Lazy Loading & Error Boundaries

- **State Management:** React Context (`AuthContext`) + component-local `useState`/`useEffect` fetching. No shared query cache or request deduplicator exists (causing duplicate API calls on mount under `StrictMode` and re-fetching on every route switch).
- **Code Splitting:** **None.** `App.tsx` imports all 50+ page components eagerly. Vite `manualChunks` in `frontend/vite.config.ts` splits `module-admin`, `module-atharva-veda`, `module-sama-veda`, `vendor-react`, and `pkg-vyasa-ui`, but because there are no dynamic `import()` boundaries, the browser loads all chunks upfront.
- **Error & Loading Boundaries:** Only `SamaVedaDashboardPage` wraps itself in `SamikshaErrorBoundary`. There is **no root React `ErrorBoundary`** around `<AppRoutes />`. Loading states vary between `LoadingState` (book animation or spinner), inline text, and unmounting the entire shell (`AdminDashboardPage.tsx` L54-56).

## 5. Authentication & Authorization Wrapper Gaps

1. **`AuthenticatedRoute.tsx` (L21-23):** Redirects all unauthenticated users to `/login` → `/authority/login`. An unauthenticated applicant clicking a link to `/dashboard`, `/notifications`, `/profile`, or `/atharva-veda/student-records` lands on **Authority Login** rather than Applicant Login.
2. **Lost `from` Redirect State:** `AuthenticatedRoute.tsx`, `ApplicantRoute.tsx`, `AdminRoute.tsx`, and `AuthorityScopedRoute.tsx` all render `<Navigate to="..." replace />` without `state={{ from: location }}`, even though `ApplicantLoginPage.tsx` (L51) and `AuthorityLoginPage.tsx` (L134) explicitly read `location.state.from.pathname`.
3. **Unguarded Route:** `/atharva-veda/grievance/:id` (`App.tsx` L468-470) is not wrapped in `<AuthenticatedRoute>` or `<ApplicantRoute>`, causing unauthenticated visitors to mount `ApplicantLayout` (`WorkspaceShell`) before failing with `"Missing or invalid Authorization header"`.
4. **No Global 401 Expiry Interceptor:** `apiClient.ts` throws `ApiError(401)` without invalidating `AuthContext` or redirecting to login (only `NotificationBellMenu.tsx` L41-43 calls `refreshUser()` on 401).
