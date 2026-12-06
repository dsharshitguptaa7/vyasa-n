# VYASAⁿ — Phase 2: Navigation & Transition Continuity Audit (Stage 1)

**Date:** 2026-12-03  
**Scope:** Strictly **Audit & Planning Only** (Phase 2, Stage 1). Zero modifications to source code, CSS, routes, backend, database, or dependencies.  
**Preserved Baseline:** All Phase 1 structural, guard, and accessibility changes (`ISS-001`–`ISS-004`, `ISS-007`, `DEF-P1-01`, `DEF-P1-02`) remain intact. Pending authenticated Phase 1 runtime checks (including `DEF-P1-03` on mobile `/admin`) remain explicitly pending authorized credentials.

---

## 1. Executive Summary

VYASAⁿ currently operates all modules within a single React Router v6 `<BrowserRouter>` tree, yet navigating across the landing portal, pillars (अनुदान, समीक्षा, निवारण), Ph.D. Assistant, unified dashboard, and administration console frequently feels like switching between separate applications.

Code inspection and live unauthenticated Playwright verification across `1440px`, `768px`, `390px`, and `360px` viewports isolate **five systemic architectural causes**:

1. **Per-route shell remounting instead of persistent `<Outlet />` layout routes:** Nearly every `<Route>` in `frontend/src/App.tsx` instantiates its own layout wrapper (`MainLayout`, `PublicShell`, `WorkspaceShell`, `VyasaPortalLayout`, `ApplicantLayout`, `AdminLayout`). Route transitions between dashboards, pillar desks, profile, notifications, and admin pages unmount and remount the sidebar and top shell, wiping accordion state, closing and reopening `vcDirectiveService` WebSockets, re-fetching unread counters, and leaving `.vyasa-workspace-canvas` scroll offset unreset.
2. **Broken & contradictory role/home routing helpers:** Dashboard and निवारण entry paths are computed inconsistently across three separate implementations (`frontend/src/config/navigation.ts`, `frontend/src/utils/personaRouting.ts`, and `frontend/src/components/common/PageHeader.tsx`). `navigation.ts` sends applicants to non-existent `/applicant/dashboard` (which hits `*` fallback `/`), `PageHeader.tsx` redirects `"Dashboard"` clicks to `/admin` or `/atharva-veda/my-grievances` for some roles while leaving `/dashboard` for others, and legacy `/modules/atharva-veda/nivaran/*` links remain hardcoded in `VyasaDashboardPage.tsx` and several Nivaran pages.
3. **Role-unsafe breadcrumbs & missing hierarchical orientation:** Pages independently render ad-hoc `<nav aria-label="Breadcrumb">` blocks, rarely adopt `PageHeader`, and hardcode destination URLs tied to a single persona (for example, `ApplicantGrievanceDetailPage.tsx` sends *all* authenticated viewers—including Authorities and Managers—back to `/atharva-veda/my-grievances`, triggering `ApplicantRoute` Access Denied; `NivaranEFilesPage.tsx` and `CommitteesListPage.tsx` link their `"निवारण"` crumb to `/assistant-dean/dashboard`, blocking Managers, Associate Deans, and Deans).
4. **Public/auth boundary collisions & lost deep links:** Unauthenticated deep links to shared routes (`/dashboard`, `/profile`, `/notifications`, `/atharva-veda/grievance/:id`, `/atharva-veda/student-records`, `/atharva-veda/e-files`) funnel through `AuthenticatedRoute` -> `/login` -> `<Navigate to="/authority/login" />`, pushing scholars/applicants to Authority Login. Moreover, every route guard except `VcRoute.tsx` omits `state={{ from: location }}`, discarding the user's intended URL and query parameters on redirect.
5. **Uncontrolled scroll jumps, duplicate navbar keys, and cold-boot blocking:** `PhdAssistantPage.tsx` (`673px` on desktop) and `SamaVedaDashboardPage.tsx` (`188px` at `390px`, `304px` at `360px`) scroll away from top headers on mount; `PublicNavbar.tsx` contains duplicate `id: 'anudaan'` entries causing 22+ React console errors and dual active borders; `<MainLayout onSelectTab={() => navigate('/')}>` drops footer navigation intent on subpages; and `VedicInvocation.tsx` blocks all pointer interaction across cold public or deep-linked sessions for ~`7.55s` (`6800ms` + `750ms`).

---

## 2. Existing Navigation Architecture

### 2.1 Shell & Router Topology

`frontend/src/App.tsx` defines ~100 flat `<Route>` declarations inside a single `<Routes>` block with **no persistent `<Route element={...}><Outlet /></Route>` layout routes**.

| Shell / Wrapper | File | Rendered Chrome | Routes Using It |
|---|---|---|---|
| `MainLayout` | `frontend/src/components/layout/MainLayout.tsx` | Sticky `Navbar` (`PublicNavbar` or `InstitutionalHeader`), `<main>`, `Footer` | `/`, `/phd-admission`, `/applicant/login`, `/applicant/register`, `/authority/login` |
| `PublicShell` | `frontend/src/components/layout/PublicShell.tsx` | **Dual-mode:** `WorkspaceShell` (`UnifiedSidebar`) if `isAuthenticated`; `Navbar` + `<main>` + `Footer` if unauthenticated | `/modules/rig-veda`, `/modules/yajur-veda`, `/modules/yajur-veda/anudaan*`, `/modules/sama-veda*`, `/atharva-veda/workspace` |
| `WorkspaceShell` | `frontend/src/components/layout/WorkspaceShell.tsx` | Fixed `100vh` shell (`header` + `.vyasa-workspace-body` + `<main className="vyasa-workspace-canvas">`), default `UnifiedSidebar` | `/notifications`, `/vc/directives`, `/directives`, Manager/Dean routes, detail routes (`grievance/:id`, `student-records/:id`, `committees*`, `applicants*`), plus internal wraps in `NivaranEFilesPage`, `StudentMasterRecordsPage` |
| `VyasaPortalLayout` | `frontend/src/features/dashboard/components/VyasaPortalLayout.tsx` | Thin wrapper over `WorkspaceShell` + `UnifiedSidebar` | `/dashboard`, `/profile` |
| `ApplicantLayout` | `frontend/src/modules/atharva-veda/nivaran/components/ApplicantLayout.tsx` | Wrapper over `WorkspaceShell` + `UnifiedSidebar` | `/atharva-veda/submit`, `/atharva-veda/my-grievances`, `ApplicantGrievanceDetailPage`, `MyStudentRecordPage` |
| `AdminLayout` / `AdminShell` | `frontend/src/admin/components/AdminLayout.tsx`, `frontend/src/components/layout/AdminShell.tsx` | `WorkspaceShell` (`currentTab="governance"`) + `AdminSidebar` (omits `NotificationCenter`, `Samiksha`, `Anudaan`, `Directives` sidebar entries) | `/admin`, `/admin/vc`, `/admin/atharva/*`, `/admin/sama/*`, `/admin/anudaan/*`, `/admin/knowledge-centre/*` |
| Standalone (No Shell) | — | Custom page chrome or certificate card | `/verify/:token`, `/certificates/verify/:token`, `/modules/sama-veda/verify/:token`, and `<LoadingState />` early returns (notably `AdminDashboardPage.tsx` L54–56) |

### 2.2 Global Navigation Surfaces

- **`PublicNavbar` (`frontend/src/components/common/PublicNavbar.tsx`):** Renders CSJMU affiliation bar + VYASA Ecosystem bar with 7 section buttons (`PUBLIC_SECTIONS` L21–29), desktop `LOGIN` / `REGISTER` hover+click menus, and a mobile slide-over drawer (`< 1024px`). On `/applicant/login`, `/applicant/register`, `/authority/login`, replaces links with `"Return to Ecosystem Portal" -> navigate('/')`.
- **`Navbar` (`frontend/src/components/common/Navbar.tsx`):** When `isAuthenticated` is `true`, replaces `PublicNavbar` inside `MainLayout`, `PublicShell`, and `WorkspaceShell` with compact `InstitutionalHeader` (`authenticatedMode={true}`, logo navigates to `isAdmin ? '/admin' : '/dashboard'`, right slot renders `NotificationBellMenu`).
- **`UnifiedSidebar` (`frontend/src/components/layout/UnifiedSidebar.tsx`):** Persistent-intent workspace sidebar across Dashboard, `My Profile`, `Notifications` (with live unread badge & WebSocket), `VC Directives` (both VC composer `/vc/directives` and Authority inbox `/directives` with live unread fetch), `निवारण` collapsible tree, `अनुदान` collapsible tree, `समीक्षा` link, `Admin Console` (for admins), `Settings`, and `Guidelines & Help`.
- **`AdminSidebar` (`frontend/src/admin/components/AdminSidebar.tsx`):** Replaces `UnifiedSidebar` inside `/admin/*` routes. Provides back link `"← VYASAⁿ Dashboard"` -> `/dashboard`, Core Governance, `VC Account Governance`, Atharva Veda taxonomy/directories, `समीक्षा CMS`, `अनुदान` finance/gallery, `Knowledge Centre`, and Logout.
- **`PageHeader` (`frontend/src/components/common/PageHeader.tsx`):** Centralized header component supporting `breadcrumbs` (including role-aware `/dashboard` rewriting via a local `getRoleDashboardDestination`), `backButton`, `title`, and `subtitle`, **but adopted by very few pages**; most Nivaran, Anudaan, Knowledge Centre, and Dashboard pages implement bespoke inline `<nav aria-label="Breadcrumb">` markup or `<button>` back links.

### 2.3 Transition & Initialization Mechanics

- **App-wide `BrowserRouter` without `<ScrollRestoration>` or canvas scroll reset:** Neither `<main className="vyasa-workspace-canvas">` in `WorkspaceShell.tsx` nor window routes reset `scrollTop = 0` on `location.pathname` changes.
- **Cold-load `VedicInvocationWrapper` (`App.tsx` L1145):** Renders fullscreen `VedicInvocation` overlay (`6800ms` min duration + `750ms` exit fade = `7550ms` block, or `2400ms` + `750ms` under reduced motion) whenever `sessionStorage.vyasa_invocation_completed !== 'true'`.
- **Route bundle loading (`App.tsx` L14–86):** All ~45 page modules including `admin/*`, `nivaran/*`, `sama-veda/*`, and `yajur-veda/*` are statically/eagerly imported at root, eliminating per-route chunk suspense flashes today while bundling ~926 kB admin JS upfront.

---

## 3. Route and Role Mapping

### 3.1 Role Classification & Discrepancies

`AuthContext.tsx` exposes `isSuperAdmin`, `isAdmin` (`isSuperAdmin` only!), `isViceChancellor`, `isDean`, `isAssociateDean`, `isAssistantDean`, `isManager`, `isAuthority`, and `isApplicant`. Meanwhile `config/navigation.ts`, `AdminRoute.tsx`, and `AuthorityDirectivesPage.tsx` inspect additional scoped roles (`administrator`, `sama_content_admin`, `sama_content_editor`, `anudaan_admin`, `anudaan_finance_officer`, `anudaan_gallery_editor`, `registrar`).

### 3.2 Contradictory Destination Resolution Matrix

| Role | Post-Login Default (`AuthorityLoginPage` / `ApplicantLoginPage`) | `config/navigation.ts` `getRoleDashboardDestination` | `personaRouting.ts` `getNivaranDestination` | `PageHeader.tsx` `getRoleDashboardDestination` | Navbar Logo Click (`Navbar.tsx`) |
|---|---|---|---|---|---|
| **Guest** | Login page | N/A | `/applicant/login` | `/dashboard` | `/` (PublicNavbar) |
| **Applicant / Scholar** | `/dashboard` | `/applicant/dashboard` (**Dead route -> `*` -> `/`**) | `/atharva-veda/my-grievances` | `/atharva-veda/my-grievances` | `/dashboard` |
| **Grievance Manager** | `/dashboard` | `/dashboard` | `/atharva-veda/manager/queue` | `/atharva-veda/manager/queue` | `/dashboard` |
| **Assistant Dean** | `/dashboard` | `/dashboard` | `/atharva-veda/assistant-dean/dashboard` | `/atharva-veda/assistant-dean/dashboard` | `/dashboard` |
| **Associate Dean** | `/dashboard` | `/dashboard` | `/atharva-veda/associate-dean/dashboard` | `/atharva-veda/associate-dean/dashboard` | `/dashboard` |
| **Dean** | `/dashboard` | `/dashboard` | `/atharva-veda/dean/dashboard` | `/atharva-veda/dean/dashboard` | `/dashboard` |
| **Vice Chancellor (`!isAdmin`)** | `/dashboard` | `/dashboard` | `/atharva-veda/dean/dashboard` | `/atharva-veda/dean/dashboard` | `/dashboard` |
| **Super Admin / Admin** | `/dashboard` (even for `super_admin`!) | `/admin` (for `admin`/`super_admin`) | `/admin` | `/admin` | `/admin` (`isAdmin`), `/dashboard` (`sama_*/anudaan_*`) |
| **Generic Authority** | `/dashboard` | `/authority` (`<Navigate to="/dashboard">`) | `/authority` (`<Navigate to="/dashboard">`) | `/authority` (`<Navigate to="/dashboard">`) | `/dashboard` |

### 3.3 Route Inventory Summary

- **Public & Marketing (`/`):** `EcosystemHome` (`currentTab` state: `'overview' | 'vision' | 'domains' | 'nivaran' | 'innovation' | 'pillars' | 'applicant' | 'governance' | 'system' | 'phd-admission'`).
- **Standalone Public Utility Routes:** `/phd-admission` (aliases `/phd`, `/vyasa-assistant`, `/assistant`), `/verify/:token` (aliases `/certificates/verify/:token`, `/modules/sama-veda/verify/:token`).
- **Auth Entry Routes:** `/applicant/login`, `/applicant/register` (`/register`), `/authority/login` (`/login` redirects here).
- **Authenticated Core (`AuthenticatedRoute`):** `/dashboard` (aliases `/authority`, `/applicant`, `/scholar`), `/profile`, `/notifications`, `/directives`.
- **Pillar Workspaces:**
  - *Rig Veda:* `/modules/rig-veda` (placeholder).
  - *Yajur Veda / अनुदान:* `/modules/yajur-veda`, `/modules/yajur-veda/anudaan` (`/anudaan`, `/research/anudaan`), `/anudaan/apply`, `/anudaan/track`, `/anudaan/sanction/:id` (plus aliases).
  - *Sama Veda / समीक्षा:* `/modules/sama-veda`, `/modules/sama-veda/:tab` (plus `/sama-veda*`, `/felicitation*` redirects).
  - *Atharva Veda / निवारण:* `/atharva-veda/workspace` (`PublicShell`), applicant routes (`/submit`, `/my-grievances`), shared detail (`/grievance/:id`, `/e-files`, `/student-records`, `/student-records/:id`), manager routes (`/manager/queue`, `/manager/review/:id`, `/manager/closure-queue`), assistant/associate/dean scoped routes, VC `/vc/directives`, plus ~45 legacy `/modules/atharva-veda/nivaran/*`, `/atharva-veda/nivaran/*`, and `/nivaran/*` `<Navigate>` / `DynamicParamRedirect` aliases.
- **Admin Console (`AdminRoute`):** `/admin`, `/admin/vc`, `/admin/atharva/*`, `/admin/sama/*`, `/admin/anudaan/*`, `/admin/knowledge-centre/*`.

---

## 4. User Journey Analysis

*(Journeys 1–3 public/redirect hops were verified live with Playwright; authenticated internal hops across Journeys 1–9 are traced directly from source code and tagged where live verification awaits test credentials.)*

### Journey 1: Public Landing → Login → Dashboard
- **Guest cold load (`/`) [Verified Runtime]:** `VedicInvocation` covers the viewport for `~7.55s` (`6800ms` + `750ms`) with no skip control, intercepting pointer events on the navbar.
- **Navbar `"4. निवारण Live"` [Verified Runtime]:** Clicking in `PublicNavbar` as guest sends user directly to `/applicant/login` instead of `/atharva-veda/workspace`.
- **Navbar `"1. जल्दी आ रहा है"` [Verified Runtime]:** Shares `id: 'anudaan'` with `"2. अनुदान"`, throwing 22 React key errors and routing to `/modules/yajur-veda/anudaan` with both buttons active.
- **Post-Login -> `/dashboard` [Code-Confirmed]:** Both `AuthorityLoginPage` and `ApplicantLoginPage` gate completion behind `VYASAWisdomModal`, then default to `/dashboard` (even for `super_admin`, whose sidebar shows `/admin` and navbar logo goes to `/admin`). Clicking `"Guidelines & Help"` in `UnifiedSidebar` (`UnifiedSidebar.tsx` L903) navigates to `/phd-admission`, which uses `MainLayout` rather than `PublicShell`—**ejecting authenticated users out of `WorkspaceShell` and stripping their sidebar** while automatically scrolling `673px` past the top navbar (`PhdAssistantPage.tsx` L76–80).

### Journey 2: Applicant Dashboard → Nivaran
- **Outdated Links [Code-Confirmed]:** `VyasaDashboardPage.tsx` buttons (`Open निवारण` -> `/modules/atharva-veda/nivaran/my-grievances`, `Submit Grievance` -> `/modules/atharva-veda/nivaran/submit`, `Review in My Grievances`, recent case items -> `/modules/atharva-veda/nivaran/grievance/:id`) route through legacy redirect `<Navigate>` routes in `App.tsx` instead of canonical `/atharva-veda/*` paths.
- **Shell Churn [Code-Confirmed]:** `/dashboard` uses `VyasaPortalLayout` while `/atharva-veda/my-grievances` uses `ApplicantLayout` and `/atharva-veda/grievance/:id` uses plain `ApplicantLayout`; each step unmounts/remounts `UnifiedSidebar`, resetting local accordion state (`isNivaranOpen = true`, `isAnudaanOpen = false`) and re-opening notification WebSockets.
- **Detail Return Path [Code-Confirmed]:** `ApplicantGrievanceDetailPage` links back to `/modules/atharva-veda/nivaran/my-grievances` cleanly for Applicants, **but breaks if opened by any Authority/Manager** (who only reach `/atharva-veda/grievance/:id` via notifications or shared links, because `ApplicantRoute` blocks Authorities on `/my-grievances`).

### Journey 3: Applicant Dashboard → Samiksha
- **Navbar & Portal Entry [Verified Runtime + Code-Confirmed]:** `/modules/sama-veda` is wrapped in `PublicShell` (`WorkspaceShell` when signed in). When unauthenticated on mobile (`390px` / `360px`), `SamaVedaDashboardPage.tsx` L98–106 calls `activeTabRef.current?.scrollIntoView()`, jumping **`188px` at `390px`** and **`304px` at `360px`** down past the header.
- **In-Page & Return Continuity [Code-Confirmed]:** Switching tabs navigates `/modules/sama-veda/:tab` without resetting `WorkspaceShell` `<main>` scroll. The breadcrumb `"VYASA Dashboard"` navigates to `/dashboard`. Clicking `"Verify Certificate"` enters standalone `/verify/:token` (outside `WorkspaceShell` even when signed in). Navigating back via `PublicNavbar` `"The Vision"` / `"Four Domains"` lands at `/#vision` or `/#domains` at `scrollY: 0` because `EcosystemHome` ignores `useLocation().hash`.

### Journey 4: Authority Dashboard → Assigned Workflows
- **Dashboard -> Workflow Desk [Code-Confirmed]:** `VyasaDashboardPage` calls `getNivaranDestination(auth)` -> `/atharva-veda/manager/queue`, `/atharva-veda/assistant-dean/dashboard`, `/atharva-veda/associate-dean/dashboard`, `/atharva-veda/dean/dashboard`, or `/authority` (which bounces to `/dashboard` for generic authorities, creating a **self-loop**: clicking `Open निवारण` on `/dashboard` navigates to `/authority` which immediately `<Navigate>`s back to `/dashboard`!).
- **Dual Authority Case Route Patterns [Code-Confirmed]:** `App.tsx` mounts both singular (`/grievance/:id`) and plural (`/grievances/:id`) case detail routes for Assistant Dean & Associate Dean, while `ManagerGrievanceReviewPage` breadcrumb `"Dashboard"` goes to `/dashboard` instead of `/atharva-veda/manager/queue` consistency, and `AuthorityCasesPage` breadcrumbs vs `AssistantDeanDashboardPage` (`"निवारण"` -> `/modules/.../assistant-dean/dashboard`) show inconsistent labels (`"Dashboard"` vs `"VYASA Dashboard"`).
- **Directives & Notifications Links [Code-Confirmed]:** Clicking notification `item.action_route` (`/atharva-veda/grievance/:id` or `/directives`) switches out of `AuthorityCases` into `ApplicantLayout` (`ApplicantGrievanceDetailPage`)—where clicking `"Back to List"` traps the authority on `ApplicantRoute` Access Denied!

### Journey 5: Authority Dashboard → Student Records
- **Mixed Breadcrumbs & `navigate(-1)` Traps [Code-Confirmed]:**
  - `MyStudentRecordPage` (Applicant, `/atharva-veda/student-records/me`): `VyasaDashboardPage` links via `/modules/atharva-veda/nivaran/student-records/me`; breadcrumb says `"Dashboard"` -> `/dashboard`, `"निवारण Dashboard"` -> `/modules/.../my-grievances` (wrong parent for Student Record!).
  - `StudentMasterRecordsPage` (All authenticated users via `AuthenticatedRoute`, though designed for Authorities/Registry): `App.tsx` L628 mounts `<StudentMasterRecordsPage />` inside `<AuthenticatedRoute>` without outer `WorkspaceShell`, relying on `StudentMasterRecordsPage` wrapping itself. Wait—it also exposes student search where clicking a row navigates to `/atharva-veda/student-records/:id`.
  - `StudentMasterRecordDetailPage` (`App.tsx` L646): On error, L101 calls `navigate(-1)`, which exits the app if opened directly in a new tab/deep link.

### Journey 6: Dean Dashboard → Executive and Administrative Modules
- **Nivaran Executive vs Admin Split [Code-Confirmed]:** Dean & VC (`!isAdmin`) enter `/atharva-veda/dean/dashboard` and `/atharva-veda/dean/reports` (`UnifiedSidebar`). Neither Dean nor VC sees `/admin/*` links (unless also granted `admin` roles), while `NivaranEFilesPage` and `CommitteesListPage` hardcode their `"निवारण"` breadcrumb to `/modules/atharva-veda/nivaran/assistant-dean/dashboard`—meaning a **Dean, Vice Chancellor, Manager, or Associate Dean clicking `"निवारण"` in the E-Files or Committees breadcrumb hits an Access Denied screen**!
- **Dean Executive Dashboard -> Anudaan/Samiksha:** Crossing from `UnifiedSidebar` Anudaan `"Incentive Impact & Finance"` (`/admin/anudaan`) swaps `UnifiedSidebar` out for `AdminSidebar`, losing Nivaran, Samiksha, and Directives links.

### Journey 7: Admin Dashboard → Knowledge Centre
- **Early Loading Shell Flash [Code-Confirmed]:** On entering `/admin`, `AdminDashboardPage.tsx` L54–56 executes `if (loading) return <LoadingState ... />;` **outside** `<AdminLayout>`, tearing down `AdminSidebar` during data fetch before snapping it back in.
- **Knowledge Centre Navigation & A11y [Code-Confirmed]:** Clicking `Knowledge Centre` in `AdminSidebar` enters `/admin/knowledge-centre*`. Subpages (`ApprovalQueuePage`, `DocumentDetailPage`, `FailedProcessingPage`, `ProcessingQueuePage`, `UploadDocumentPage`) implement clickable `<span onClick={() => navigate(...)}>` breadcrumbs instead of accessible `<button>`/`<Link>` elements. Returning from Knowledge Centre back to `VYASAⁿ Dashboard` exits `AdminSidebar` into `UnifiedSidebar`.

### Journey 8: Admin Dashboard → Other Administrative Modules
- **Duplicate/Missing `AdminSidebar` Links [Code-Confirmed]:** `AdminSidebar.tsx` binds both `"Overview"` and `"System Settings"` to `/admin`; binds all three `Authorities` sub-items (`All Authorities`, `Import / Bulk Upload`, `Role Assignments`) to the exact same path `/admin/atharva/authorities`; and omits `/admin/anudaan/config` (which is registered in `App.tsx` L1065 and linked from `UnifiedSidebar`, but missing from `AdminSidebar`).
- **Admin Trapping & Logout Order [Code-Confirmed]:** `AdminSidebar` has no sidebar link to `/notifications` or `/directives` (relying solely on the header bell). Furthermore, `AdminSidebar.tsx` L402 calls `logout()` *before* `navigate('/authority/login')` (unlike `UnifiedSidebar.tsx` L357 which navigates first and sets `vyasa_clear_redirect`), risking intermediate `<AdminRoute>` Access Denied / `/login` bounce flashes during sign-out.

### Journey 9: VC Dashboard → Institutional Overview & Reporting
- **Segmented VC Experience [Code-Confirmed]:** After login, a Vice Chancellor lands on `/dashboard` (`VyasaDashboardPage`, which checks `isViceChancellor && !isAdmin` for affiliation text and renders generic Service Launcher cards—note `UnifiedSidebar` L522 hides `Dashboard` or shows VC links differently; clicking `Open निवारण` navigates via `personaRouting.ts` to `/atharva-veda/dean/dashboard`).
- **`getRoleDashboardDestination` Mismatch [Code-Confirmed]:** `config/navigation.ts` maps VC to `/dashboard`, whereas `PageHeader.tsx` maps VC to `/atharva-veda/dean/dashboard` and `UnifiedSidebar.tsx` exposes `/vc/directives`, `/atharva-veda/dean/dashboard`, `/atharva-veda/dean/reports`, and `/atharva-veda/committees`. If a VC visits `/directives` directly instead of `/vc/directives`, `AuthorityDirectivesPage.tsx` L314–327 renders a helper `<Card>` redirecting to `/vc/directives`. If a non-VC visits `/vc/directives`, `VcRoute.tsx` L43 silently redirects to `/dashboard` (inconsistent with every other guard's explicit Access Denied `<Card>`).

---

## 5. Navigation Issue Register

### `NAV-001` — Sibling Route Layout Wrappers Tear Down Persistent Workspace Shell on Transitions
- **Classification:** `Code-Confirmed Issue`
- **Severity:** `Critical`
- **Affected Routes / Components:** `App.tsx` (all authenticated and `<PublicShell>` routes), `WorkspaceShell.tsx`, `VyasaPortalLayout.tsx`, `ApplicantLayout.tsx`, `AdminLayout.tsx`, `UnifiedSidebar.tsx`, `AdminSidebar.tsx`
- **Affected Roles:** All authenticated roles (Applicant, Manager, Assistant Dean, Associate Dean, Dean, Vice Chancellor, Admin)
- **Reproduction Path:** Navigate from `/dashboard` -> `/notifications` -> `/atharva-veda/my-grievances` -> `/atharva-veda/manager/queue` -> `/modules/sama-veda` -> `/admin`.
- **Root Cause:** React Router `<Route>` elements instantiate distinct layout wrappers (`VyasaPortalLayout`, `ApplicantLayout`, `WorkspaceShell`, `PublicShell`, `AdminLayout`) as page children rather than shared parent `<Route element={<...><Outlet /></...>} />` wrappers. Moving across layout types unmounts and remounts `WorkspaceShell` and `UnifiedSidebar`—resetting accordion state (`isNivaranOpen`, `isAnudaanOpen`, `authoritiesOpen`), re-fetching unread notification summaries + WebSocket tickets (`UnifiedSidebar.tsx` L214–333), and flashing scroll positions.
- **Recommended Fix Strategy:** Refactor `App.tsx` to use persistent React Router `<Outlet />` layout routes for Workspace routes (`UnifiedSidebar`), Admin routes (`AdminSidebar`), and Public routes (`MainLayout`/`PublicShell`), preserving shell mount identity across intra-shell transitions.
- **Dependency / Phase Boundary Note:** Phase 2 core architecture change; must preserve Phase 1 `.vyasa-workspace-shell` and mobile drawer geometry (`ISS-001`, `ISS-002`, `ISS-004`, `ISS-007`).

### `NAV-002` — PublicNavbar Duplicate `id: 'anudaan'` React Key Error & Dual Active Highlight
- **Classification:** `Verified Runtime Defect`
- **Severity:** `High`
- **Affected Routes / Components:** `frontend/src/components/common/PublicNavbar.tsx` (L25–26, L231–238, L336, L519)
- **Affected Roles:** Guest / Unauthenticated visitors on all `<PublicShell>` and `<MainLayout>` pages
- **Reproduction Path:** Open `http://localhost:5173/` or `/modules/yajur-veda/anudaan`. Inspect browser console and top navbar. Click `"1. जल्दी आ रहा है"`.
- **Root Cause:** `PUBLIC_SECTIONS` defines `{ id: 'anudaan', label: '1. जल्दी आ रहा है', hash: '' }` at L25 and `{ id: 'anudaan', label: '2. अनुदान', hash: '#anudaan', isOperational: true }` at L26. Both render `key={sec.id}` (triggering 22× React key errors observed on console), both satisfy `activeSection === 'anudaan'` (`is-active` border/underline on both buttons simultaneously at `/modules/yajur-veda/anudaan`), and L232 routes clicks on `"1. जल्दी आ रहा है"` to `/modules/yajur-veda/anudaan`.
- **Recommended Fix Strategy:** Give the coming-soon/Rig-Veda item a unique `id` (e.g., `'upcoming'` or remove/fix per product ownership) or route it explicitly without colliding with `'anudaan'`.
- **Dependency / Phase Boundary Note:** Isolated Phase 2 fix in `PublicNavbar.tsx`.

### `NAV-003` — `PhdAssistantPage` & Mobile `SamaVedaDashboardPage` Auto-Scroll Past Header on Mount
- **Classification:** `Verified Runtime Defect`
- **Severity:** `High`
- **Affected Routes / Components:** `frontend/src/features/phd-rag/PhdAssistantPage.tsx` (L76–80), `frontend/src/modules/sama-veda/pages/SamaVedaDashboardPage.tsx` (L98–106)
- **Affected Roles:** All users (Guest and Authenticated)
- **Reproduction Path:** Visit `/phd-admission` on desktop (`1440px`), or `/modules/sama-veda` on mobile (`390px` / `360px`). Observe initial scroll offset immediately after render.
- **Root Cause:** `PhdAssistantPage` runs `messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' })` unconditionally on mount (`scrollY: 673`, pushing header `-673px` off-screen). `SamaVedaDashboardPage` runs `activeTabRef.current?.scrollIntoView()` on mount (`scrollY: 188` at `390px`, `scrollY: 304` at `360px`).
- **Recommended Fix Strategy:** Guard `PhdAssistantPage` auto-scroll so it triggers only after user message submission (`messages.length > initialCount`); in `SamaVedaDashboardPage`, scroll tab bar horizontally (`scrollTo` / `inline: 'nearest'`) only on explicit user tab change, never vertically on initial mount.
- **Dependency / Phase Boundary Note:** Independent Phase 2 transition continuity fix.

### `NAV-004` — Unauthenticated `AuthenticatedRoute` Forces Guests & Applicants to `/authority/login` & Drops Deep Links
- **Classification:** `Verified Runtime Defect`
- **Severity:** `Critical`
- **Affected Routes / Components:** `frontend/src/components/auth/{AuthenticatedRoute.tsx, ApplicantRoute.tsx, AdminRoute.tsx, AuthorityScopedRoute.tsx, ManagerRoute.tsx}`, `App.tsx` (L284, `/login -> /authority/login`), `AuthorityLoginPage.tsx`, `ApplicantLoginPage.tsx`
- **Affected Roles:** Unauthenticated Guests, Applicants/Scholars, and Authorities following shared/notification/bookmarked links
- **Reproduction Path:** While logged out, open `/atharva-veda/grievance/GRV-001`, `/dashboard`, `/notifications`, `/profile`, or `/nivaran/assistant-dean/cases?status=PENDING` (legacy route query preserved? Still lost on redirect). Observe landed URL and `window.history.state.usr.from`.
- **Root Cause:** `AuthenticatedRoute` redirects to `/login`, which `App.tsx` L284 unconditionally aliases to `/authority/login`—even though `/atharva-veda/grievance/:id`, `/dashboard`, `/profile`, and `/notifications` are primary Applicant routes too! Additionally, **none** of `AuthenticatedRoute`, `ApplicantRoute`, `AdminRoute`, `AuthorityScopedRoute`, or `ManagerRoute` pass `state={{ from: location }}` (`VcRoute.tsx` L35 is the only guard doing so), discarding pathname and query strings.
- **Recommended Fix Strategy:** Pass `state={{ from: location }}` (preserving `pathname + search + hash`) from all auth guards; update `AuthenticatedRoute` to route to a neutral portal selector or `/applicant/login` with a visible `"Authority Sign In"` switch when path isn't authority-only; preserve redirect after `VYASAWisdomModal`.
- **Dependency / Phase Boundary Note:** Auth/guard changes must preserve Phase 1 `ISS-003` protection on `/atharva-veda/grievance/:id`.

### `NAV-005` — Role-Unsafe Breadcrumbs Trigger Access Denied Traps (`ApplicantGrievanceDetailPage`, `NivaranEFilesPage`, `CommitteesListPage`)
- **Classification:** `Code-Confirmed Issue`
- **Severity:** `High`
- **Affected Routes / Components:** `ApplicantGrievanceDetailPage.tsx` (L130–245), `NivaranEFilesPage.tsx` (L188), `CommitteesListPage.tsx` (L196), `MyStudentRecordPage.tsx` (L164)
- **Affected Roles:** Manager, Assistant Dean, Associate Dean, Dean, Vice Chancellor, Applicant
- **Reproduction Path:**
  1. As an Authority/Manager, open `/atharva-veda/grievance/:id` (e.g. from Notification) and click `"निवारण Dashboard"` or `"← Back to List"` -> goes to `/atharva-veda/my-grievances` -> **`ApplicantRoute` Access Denied**.
  2. As a Manager, Associate Dean, Dean, or VC, open `/atharva-veda/e-files` or `/atharva-veda/committees` and click the `"निवारण"` breadcrumb -> goes to `/atharva-veda/nivaran/assistant-dean/dashboard` -> **`AuthorityScopedRoute` Access Denied**.
- **Root Cause:** Pages hardcode single-role destination paths instead of resolving `getNivaranDestination(auth)` or `getRoleDashboardDestination(auth)`.
- **Recommended Fix Strategy:** Centralize a single `getModuleHome(auth, 'nivaran')` and `getDashboardHome(auth)` helper in `personaRouting.ts` and adopt standardized `PageHeader` / safe breadcrumbs across all Nivaran pages.
- **Dependency / Phase Boundary Note:** Depends on unifying destination helpers (`NAV-006`).

### `NAV-006` — Three Conflicting `getRoleDashboardDestination` Definitions & Dead `/applicant/dashboard` Route
- **Classification:** `Code-Confirmed Issue`
- **Severity:** `High`
- **Affected Routes / Components:** `frontend/src/config/navigation.ts` (L587–617), `frontend/src/components/common/PageHeader.tsx` (L46–70), `frontend/src/utils/personaRouting.ts` (L1–59)
- **Affected Roles:** Applicant, Generic Authority, Vice Chancellor, Super Admin
- **Reproduction Path:** Call `navigation.ts`'s `getRoleDashboardDestination` as Applicant (returns `/applicant/dashboard`, which does not exist in `App.tsx` and hits `* -> /`). Compare against `PageHeader.tsx` (returns `/atharva-veda/my-grievances` for Applicant and `/atharva-veda/dean/dashboard` for VC) vs `navigation.ts` (returns `/dashboard` for VC and `/authority` for Authority).
- **Root Cause:** Role routing logic was duplicated and drifted across three modules during iterative pillar development. Meanwhile `VyasaDashboardPage.tsx` and `MyStudentRecordPage.tsx` also navigate using legacy `/modules/atharva-veda/nivaran/*` redirect routes (extra `<Navigate>` hop), and for generic Authority `openNivaran` triggers a `/dashboard -> /authority -> /dashboard` self-loop.
- **Recommended Fix Strategy:** Consolidate dashboard and pillar home resolvers exclusively inside `frontend/src/utils/personaRouting.ts`; re-export in `navigation.ts` and `PageHeader.tsx`; migrate all internal `navigate(...)` calls off legacy `/modules/atharva-veda/nivaran/*` aliases onto canonical `/atharva-veda/*` paths.
- **Dependency / Phase Boundary Note:** Must retain legacy `<Route>` redirects in `App.tsx` for external bookmarks while fixing internal links.

### `NAV-007` — `MainLayout` & `PublicShell` `onSelectTab={() => navigate('/')}` Drops Footer & Cross-Section Intents
- **Classification:** `Verified Runtime Defect`
- **Severity:** `Medium`
- **Affected Routes / Components:** `App.tsx` (L91–199, L229–277, L350–448), `PublicNavbar.tsx` (L244–246), `InstitutionalFooter.tsx` (L98–195)
- **Affected Roles:** Guest / Unauthenticated visitors on non-`/` public routes (`/phd-admission`, `/modules/sama-veda`, `/modules/yajur-veda/anudaan*`, `/atharva-veda/workspace`, `/applicant/login`, `/authority/login`)
- **Reproduction Path:** On `/phd-admission`, click `"• System Diagnostics (/system)"` in the footer (`afterFooterSystem` returned `/` overview, NOT `SystemBoundaryView`). On `/modules/yajur-veda/anudaan`, click `"The Vision"` in `PublicNavbar` (navigated to `/#vision` at `scrollY: 0`, never scrolling to `#vision`).
- **Root Cause:** Subroutes pass `onSelectTab={() => navigate('/')}` discarding the `tabId` argument (`'system'`, `'applicant'`, `'governance'`, `'pillars'`). Furthermore, `EcosystemHome` only scrolls to sections in `handleSelectTab` and does not read `location.hash` (`#vision`, `#domains`, `#innovation`, `#nivaran`) on mount.
- **Recommended Fix Strategy:** Give `SystemBoundaryView` a dedicated route (or read query/state `?tab=` + `location.hash` inside `EcosystemHome`) and scroll smoothly to hash targets on mount.
- **Dependency / Phase Boundary Note:** Standalone public navigation fix.

### `NAV-008` — Authenticated Users Clicking `UnifiedSidebar` `"Guidelines & Help"` Ejected From Workspace Into Public `MainLayout`
- **Classification:** `Code-Confirmed Issue`
- **Severity:** `Medium`
- **Affected Routes / Components:** `UnifiedSidebar.tsx` (L903), `App.tsx` (L227–236), `VyasaPortalLayout.tsx`
- **Affected Roles:** All authenticated users
- **Reproduction Path:** Sign in, open `/dashboard` or `/atharva-veda/manager/queue`, and click `"Guidelines & Help"` in `UnifiedSidebar` (note: on `/dashboard`, `VyasaPortalLayout` passes `onSelectHelp`, only if handled; wait—on pages where `onSelectHelp` is NOT passed such as `/notifications` or `Nivaran` desks, clicking `"Guidelines & Help"` falls back to `navigate('/phd-admission')` or triggers `MainLayout`!).
- **Root Cause:** `App.tsx` wraps `/phd-admission` in `MainLayout` (unlike `/modules/*` and `/atharva-veda/workspace`, which use `PublicShell` to stay inside `WorkspaceShell` when `isAuthenticated`), AND `UnifiedSidebar.tsx` L900 also maps `"Settings"` to `/profile` for non-admins—causing both `"My Profile"` and `"Settings"` to share `/profile` and highlight simultaneously.
- **Recommended Fix Strategy:** Switch `/phd-admission` wrapper from `MainLayout` to `PublicShell` (`hideFooter={true}` when authenticated—automatically handled by `PublicShell`) and differentiate Settings vs Profile (or remove duplicate `/profile` link for non-admins).
- **Dependency / Phase Boundary Note:** Preserves public access to `/phd-admission` while keeping authenticated users in `WorkspaceShell`.

### `NAV-009` — `WorkspaceShell` Canvas Never Resets Scroll Position on Route Changes
- **Classification:** `Code-Confirmed Issue`
- **Severity:** `High`
- **Affected Routes / Components:** `frontend/src/components/layout/WorkspaceShell.tsx` (L68–80)
- **Affected Roles:** All authenticated users across Desktop, Tablet, and Mobile
- **Reproduction Path:** Scroll down a long list (`/atharva-veda/my-grievances`, `/notifications`, or `/modules/yajur-veda/anudaan` when signed in), then click a sidebar link or detail card.
- **Root Cause:** `WorkspaceShell` locks viewport height (`100vh`) and scrolls inside `<main className="vyasa-workspace-canvas">` rather than `window`. Neither `WorkspaceShell` nor `AppRoutes` resets `mainRef.current.scrollTop = 0` on `location.pathname` navigation (nor `window.scrollTo(0, 0)` on `PublicShell` unauthenticated navigation).
- **Recommended Fix Strategy:** Add a route-change effect on `<main className="vyasa-workspace-canvas">` (plus `ScrollToTop` when navigating between distinct non-hash `PublicShell`/`MainLayout` pathnames) resetting `scrollTop = 0` unless navigating via Back/Forward or explicit hash link.
- **Dependency / Phase Boundary Note:** Must not conflict with Phase 1 `.vyasa-workspace-canvas` CSS padding/flex rules (`ISS-004`, `ISS-007`).

### `NAV-010` — `UnifiedSidebar` Active State Prefix Collision, Missing `/atharva-veda/workspace` Highlight in `PublicNavbar`, and Missing `/admin/anudaan` Mapping
- **Classification:** `Verified Runtime Defect` *(PublicNavbar)* / `Code-Confirmed Issue` *(UnifiedSidebar)*
- **Severity:** `Medium`
- **Affected Routes / Components:** `PublicNavbar.tsx` (L68–96), `UnifiedSidebar.tsx` (L126–148, L402–456), `navigation.ts` (L418)
- **Affected Roles:** Guest (PublicNavbar), Authenticated Scholars/Authorities/Admins (UnifiedSidebar)
- **Reproduction Path:**
  1. Visit `/atharva-veda/workspace` as Guest -> `nivaranActiveTabs` is `[]` (no navbar tab highlighted).
  2. Visit `/modules/yajur-veda/anudaan/apply` or `/track` as Authenticated -> `UnifiedSidebar.tsx` L451 `location.pathname.startsWith(targetPath)` highlights both `"Portal Overview"` (`/modules/yajur-veda/anudaan`) AND `"Submit Incentive"` (`/apply`).
  3. Click `"Incentive Impact & Finance"` in `UnifiedSidebar` (`Anudaan` accordion) -> routes to `/admin/anudaan`, exiting `UnifiedSidebar` into `AdminSidebar`.
- **Root Cause:** `PublicNavbar` checks `/modules/atharva-veda/nivaran`, `/atharva-veda/nivaran`, `/nivaran` but misses canonical `/atharva-veda/workspace`. `UnifiedSidebar.isPathActive` uses substring prefix matching on base overview routes, and cross-links `/admin/anudaan*` routes owned by `AdminLayout`.
- **Recommended Fix Strategy:** Add `/atharva-veda/workspace` to `PublicNavbar` pathname matcher; support `exact?: boolean` in `UnifiedSidebar` active checks; visually badge or cleanly scope `/admin/*` links inside `UnifiedSidebar` so leaving the standard workspace is explicit.
- **Dependency / Phase Boundary Note:** Isolated to nav matching config.

### `NAV-011` — `AdminSidebar` Incomplete Navigation Map, Duplicate Destinations, and Bare `<LoadingState>` Flash
- **Classification:** `Code-Confirmed Issue`
- **Severity:** `Medium`
- **Affected Routes / Components:** `frontend/src/admin/components/AdminSidebar.tsx` (L45, L159–252, L402–405, L470), `frontend/src/admin/pages/AdminDashboardPage.tsx` (L54–56), `frontend/src/admin/pages/knowledge/*Page.tsx` (`<span onClick>` breadcrumbs)
- **Affected Roles:** Super Admin, Administrator, Scoped CMS/Anudaan Admins
- **Reproduction Path:** Open `/admin` (`LoadingState` renders without `AdminSidebar` until API resolves), inspect sidebar sections (`Overview` and `System Settings` both point to `/admin`; all 3 `Authorities` items link to `/admin/atharva/authorities`; `/admin/anudaan/config` is missing; Notifications/Directives omitted from sidebar), or click `Sign Out` in `AdminSidebar`.
- **Root Cause:** `AdminDashboardPage` performs an early return before `<AdminLayout>`, and `AdminSidebar` grew disparate sections without distinct routes or matching the `UnifiedSidebar` logout order (`logout()` called before `navigate('/authority/login')` without `vyasa_clear_redirect`). Knowledge Centre subpages also render non-semantic clickable `<span>` breadcrumbs.
- **Recommended Fix Strategy:** Always render `AdminLayout` wrapping `<LoadingState />` on `/admin`; deduplicate or point `System Settings` / `Authorities` sub-links to focused sections/tabs or clean single links; add `/admin/anudaan/config` to `AdminSidebar`; unify `handleLogout` order with `UnifiedSidebar`; convert Knowledge Centre `<span>` breadcrumbs to `<button>` / `<PageHeader>`.
- **Dependency / Phase Boundary Note:** Preserves Phase 1 `DEF-P1-01` & `DEF-P1-02` `AdminSidebar` drawer focus trap and 44×44px close button.

### `NAV-012` — `PublicNavbar` Mobile Drawer Fails Touch-Target, Backdrop & Focus-Management Standards
- **Classification:** `Verified Runtime Defect`
- **Severity:** `High`
- **Affected Routes / Components:** `frontend/src/components/common/PublicNavbar.tsx` (L482–577), `PublicNavbar.css`
- **Affected Roles:** Guest / Unauthenticated mobile visitors (`<= 1024px`)
- **Reproduction Path:** Open `http://localhost:5173/` at `390px` viewport. Inspect `.vyasa-mobile-toggle` (`36×32px`), click to open drawer, inspect `document.activeElement` and drawer link heights (`38px`–`41px`), inspect backdrop (`hasBackdrop: false`).
- **Root Cause:** Phase 1 upgraded `UnifiedSidebar` and `AdminSidebar` mobile drawers (`44×44px` close targets, focus transfer, focus trap, backdrop), leaving `PublicNavbar`'s mobile menu toggle (`36×32px`), drawer items (`38–41px`), missing backdrop, and missing focus management unaddressed.
- **Recommended Fix Strategy:** Upgrade `.vyasa-mobile-toggle` and mobile drawer links to `>= 44px` height/touch area, add subtle backdrop + initial focus + focus restoration matching `UnifiedSidebar` patterns.
- **Dependency / Phase Boundary Note:** Strictly scoped to `PublicNavbar` navigation parity with Phase 1 sidebar UX; does not touch Phase 4 full mobile page redesign.

### `NAV-013` — `VedicInvocation` Cold-Boot Splash Blocks All Entry Links for `7.55s` Without Skip Control
- **Classification:** `Verified Runtime Defect`
- **Severity:** `High`
- **Affected Routes / Components:** `frontend/src/components/common/VedicInvocationWrapper.tsx`, `frontend/src/components/common/VedicInvocation.tsx` (L104–162)
- **Affected Roles:** All users opening any URL in a fresh browser tab/session
- **Reproduction Path:** Open a fresh context directly to `/phd-admission`, `/modules/yajur-veda/anudaan`, or `/atharva-veda/grievance/GRV-001`. Attempt to click any navigation control within the first 7 seconds.
- **Root Cause:** `VedicInvocationWrapper` wraps `<AppRoutes />` at app root and enforces `minDuration = 6800ms` + `750ms` exit transition before releasing pointer events, regardless of whether `isAppReady` (`!isLoading`) resolved in `<100ms` or whether the user deep-linked directly to an internal utility route (`/phd-admission`, `/verify/:token`). No skip/dismiss control is rendered.
- **Recommended Fix Strategy:** Reduce cold-boot blocking duration once `isAppReady` becomes `true` (or bypass on deep-linked subroutes / auth callbacks / `/verify/:token`, and provide an immediate click/Escape/Skip action).
- **Dependency / Phase Boundary Note:** Preserve test IDs (`vyasa-vedic-invocation`) and `VYASA_INVOCATION` exports used by existing tests.

### `NAV-014` — `StudentMasterRecordDetailPage` Error Handler Calls `navigate(-1)` Unsafe for Deep Links
- **Classification:** `Code-Confirmed Issue`
- **Severity:** `Low`
- **Affected Routes / Components:** `frontend/src/modules/atharva-veda/nivaran/pages/StudentMasterRecordDetailPage.tsx` (L101), `PageHeader.tsx` (L99 fallback)
- **Affected Roles:** Authorities / Admin opening a deep-linked student record in a new tab
- **Reproduction Path:** Open `/atharva-veda/student-records/:id` in a fresh tab where record fetch errors -> click `"Go Back"` -> `navigate(-1)` exits browser history instead of returning to `/atharva-veda/student-records`.
- **Root Cause:** Direct `navigate(-1)` without checking `window.history.length > 1` or providing a safe fallback path.
- **Recommended Fix Strategy:** Use a safe back helper: navigate to canonical parent (`/atharva-veda/student-records`) when history is empty (`window.history.state?.idx === 0` or direct entry).
- **Dependency / Phase Boundary Note:** Low-risk isolated fix.

### `NAV-015` — Credential-Gated Multi-Role In-App Navigation Verification (`Suspected / Pending Runtime`)
- **Classification:** `Suspected Issue Requiring Credentials`
- **Severity:** `High`
- **Affected Routes / Components:** `UnifiedSidebar.tsx` (nested accordion persistence, active states on `/admin/anudaan*` & `/atharva-veda/dean/*`), `AdminSidebar.tsx`, `VyasaDashboardPage.tsx`, `AuthorityDirectivesPage.tsx`, `AdminDashboardPage.tsx` + mobile `/admin` (`DEF-P1-03`)
- **Affected Roles:** Applicant, Manager, Assistant Dean, Associate Dean, Dean, Vice Chancellor, Admin
- **Reproduction Path:** Sign in with live provisioned accounts across each role and traverse Journeys 1–9 on `1440px`, `768px`, `390px`, `360px`.
- **Root Cause:** Test credentials for each institutional persona are intentionally excluded from this audit environment, preventing live runtime confirmation of authenticated `WorkspaceShell` accordion resets, WebSocket reconnection bursts during rapid sidebar clicks, and `/admin` mobile scroll height (`DEF-P1-03`).
- **Recommended Fix Strategy:** Run an authenticated Playwright verification suite against seeded test accounts during Phase 2 Stage 2/3 acceptance before final sign-off.
- **Dependency / Phase Boundary Note:** Carries forward Phase 1 explicit pending boundary cleanly.

---

## 6. Evidence and Screenshots

### 6.1 Captured Phase 2 Runtime Evidence (`docs/optimization/screenshots/phase2/`)

- **[anudaan-dual-active__1440.png](file:///c:/Projects/VYASA/docs/optimization/screenshots/phase2/anudaan-dual-active__1440.png):** Live `1440px` capture on `/modules/yajur-veda/anudaan` showing both `"1. जल्दी आ रहा है"` and `"2. अनुदान LIVE"` highlighted simultaneously (`is-active`), confirming `NAV-002`.
- **[phd-admission-mount-scroll__1440.png](file:///c:/Projects/VYASA/docs/optimization/screenshots/phase2/phd-admission-mount-scroll__1440.png):** Live `1440px` capture immediately after loading `/phd-admission` showing `scrollY: 673` (`headerTop: -673`), scrolling past the institutional masthead and page header into the bottom input box & footer, confirming `NAV-003`.
- **[samiksha-mount-scroll__390.png](file:///c:/Projects/VYASA/docs/optimization/screenshots/phase2/samiksha-mount-scroll__390.png):** Live `390px` capture immediately after loading `/modules/sama-veda` showing `scrollY: 188` (`304px` at `360px`), scrolling the top header off-screen on mobile, confirming `NAV-003`.

### 6.2 Key Live Playwright Probe Measurements

- **React Duplicate Key Console Errors:** `22` runtime `console.error` emissions (`Encountered two children with the same key ... anudaan`) across Landing, `/modules/sama-veda`, `/modules/yajur-veda/anudaan`, `/atharva-veda/workspace`, `/phd-admission`.
- **Guest `/atharva-veda/workspace` Active Nav:** `anudaanActiveTabs = ["1. जल्दी आ रहा है", "2. अनुदानLive"]`; `nivaranActiveTabs = []`.
- **Guest `"4. निवारणLive"` Click:** Redirected from `/` directly to `/applicant/login`.
- **Guest `"• System Diagnostics (/system)"` Footer Click on `/phd-admission`:** Landed on `/` overview (System Diagnostics dropped due to `onSelectTab={() => navigate('/')}`).
- **Guest `"The Vision"` Header Click on `/modules/yajur-veda/anudaan`:** Navigated to `/#vision` with `scrollY: 0` (did not scroll to `#vision`).
- **Protected Route Redirect Matrix (Guest):**
  - `/dashboard`, `/profile`, `/notifications`, `/atharva-veda/grievance/GRV-001`, `/admin`, `/nivaran/assistant-dean/cases?status=PENDING` -> all landed on **`/authority/login`** with **`hasFromState: false`** (`?status=PENDING` dropped).
  - `/atharva-veda/submit` -> landed on `/applicant/login` with **`hasFromState: false`**.
  - `/vc/directives` -> landed on `/authority/login` with **`hasFromState: true`** (only compliant guard).
- **Public Mobile Drawer (`390px`):** `.vyasa-mobile-toggle` `36×32px`; drawer link heights `38px`–`41px`; `hasBackdrop: false`; focus remained on `BUTTON.vyasa-mobile-toggle` after open (`openAfterEsc: "false"`).
- **Cold-Boot `VedicInvocation` Pointer Intercept:** Playwright clicks on navbar/footer blocked for >4000ms on fresh contexts with `<div data-testid="vyasa-vedic-invocation">...</div> intercepts pointer events` (verified `6800ms + 750ms = 7550ms` in `VedicInvocation.tsx`).

### 6.3 Phase 1 Baseline Visual Continuity References
- Existing Phase 1 captures in `docs/optimization/screenshots/after/` (`anudaan__desktop-1440.png`, `samiksha__mobile-390.png`, `grievance-detail__desktop-1440.png`) corroborate duplicate active state and shell boundaries.

---

## 7. Auth Redirect Analysis

1. **Dual Login Entry Points & Asymmetry:**
   - `/applicant/login` (`ApplicantLoginPage.tsx`): Checks `vyasa_clear_redirect` in `sessionStorage`, rejects `isAdmin`/`isAuthority` if they accidentally sign in there, reads `location.state?.from?.pathname` (fallback `/dashboard`), blocks navigation behind `VYASAWisdomModal`.
   - `/authority/login` (`AuthorityLoginPage.tsx`): Does **not** clear redirect on `vyasa_clear_redirect`, routes *all* roles—including `super_admin`—to `from || '/dashboard'` (forcing admins onto `/dashboard` where their sidebar logo targets `/admin`!), allows Applicants to sign in on the Authority form (`L281`), and similarly delays redirect behind `VYASAWisdomModal`.
2. **Route Guard Behavior:**
   - `AuthenticatedRoute.tsx` -> `<Navigate to="/login" replace />` (maps to `/authority/login` via `App.tsx` L284; drops `state={{ from: location }}`). Affects shared portals used heavily by Applicants (`/dashboard`, `/profile`, `/notifications`, `/atharva-veda/grievance/:id`).
   - `ApplicantRoute.tsx` -> `/applicant/login`, omits `state={{ from: location }}`.
   - `AdminRoute.tsx`, `AuthorityScopedRoute.tsx`, `ManagerRoute.tsx`, `AuthorityRoute.tsx` -> `/authority/login` (or `/login`), omit `state={{ from: location }}`. Also `AuthorityRoute.tsx` references dead `/authority` on Access Denied return button.
   - `VcRoute.tsx` -> `/authority/login` **with** `state={{ from: location }}` (best practice), yet silently redirects unauthorized non-VCs to `/dashboard` without an Access Denied notice.
3. **API `401` Expiry & Multi-Tab Storage Sync:**
   - `apiClient.ts` throws `ApiError(401)` globally without invalidating `AuthContext`; only `NotificationBellMenu.tsx` catches `401` to trigger `refreshUser()`.
   - `AuthContext.tsx` syncs `token`/`user` across browser tabs on `window` `storage` events; protected guards handle kickout on token clear, while `AdminSidebar.handleLogout` calls `logout()` *before* `navigate('/authority/login')` (creating a transient unauthenticated render frame inside `<AdminRoute>`).

---

## 8. Responsive Navigation Findings

- **Preserved Phase 1 Improvements:** `UnifiedSidebar` (`44×44px` open/close targets, focus transfer, `Tab`/`Shift+Tab` trap, `Escape`, backdrop, focus restoration) and `AdminSidebar` (`DEF-P1-01` & `DEF-P1-02` parity) remain intact and structurally sound. `DEF-P1-03` (mobile `/admin` scroll clipping with `.vyasa-workspace-canvas` `height: 100%`) remains explicitly pending live authenticated verification.
- **`PublicNavbar` Mobile Regressions (`390px` / `360px`):** Hamburger toggle (`36×32px`) and drawer links (`38–41px`) sit under WCAG `44×44px` minimums; drawer opens without backdrop dimming or moving keyboard focus into the menu.
- **Mobile Scroll Disorientation:** Opening `/modules/sama-veda` on `390px` (`scrollY: 188`) and `360px` (`scrollY: 304`) immediately scrolls the top header out of sight (`SamaVedaDashboardPage.tsx` L98–106), whereas `768px` (`scrollY: 0`) does not. Zero horizontal overflow was observed across tested public routes (`scrollWidth === innerWidth` at `768px`, `390px`, `360px`).
- **Mobile Breadcrumb Context:** Custom multi-crumb bars in Nivaran/Anudaan use flex rows without `flex-wrap: wrap` consistently (`ManagerGrievanceReviewPage`, `MyStudentRecordPage`, `StudentMasterRecordDetailPage`), whereas `PageHeader.tsx` supports structured responsive wrapping cleanly if adopted uniformly.

---

## 9. Root Cause Analysis

Why does VYASAⁿ feel fragmented despite having unified visual branding tokens?

1. **Fragmented Shell Instantiation (`App.tsx`):** Rather than treating `WorkspaceShell` and `AdminShell` as persistent router layouts (`<Route element={...}><Outlet /></Route>`), pages wrap themselves individually (`VyasaPortalLayout`, `ApplicantLayout`, `AdminLayout`, or bare `WorkspaceShell`), causing visible DOM teardown, sidebar state loss, WebSocket churn, and missing scroll reset every time the user crosses a module boundary.
2. **Duplicate Routing Authorities:** `personaRouting.ts`, `navigation.ts`, `PageHeader.tsx`, `VyasaDashboardPage.tsx`, and individual page breadcrumbs independently compute home paths and parent URLs, producing contradictory destinations (`/applicant/dashboard` 404 fallback, `/dashboard` vs `/admin`, `/modules/.../my-grievances` vs `/assistant-dean/dashboard`) and legacy alias hops.
3. **Guarded Shared Routes Without Role-Context Redirects:** Converting shared routes (`/atharva-veda/grievance/:id`, `/dashboard`, `/notifications`) to require authentication pushed guests onto `/login -> /authority/login` without preserving `state.from`, breaking Scholar deep links and email/notification continuation.
4. **Unscoped Mount Effects & Cold-Boot Lockout:** Unconditional `scrollIntoView()` hooks (`PhdAssistantPage`, mobile `SamaVedaDashboardPage`) and the mandatory `7.55s` `VedicInvocation` splash screen disrupt arrival orientation before users can interact with headers or menus.
5. **Dual Sidebar Worlds Without Cross-Navigation Bridges:** Moving between `UnifiedSidebar` (Scholars/Authorities/VCs) and `AdminSidebar` (Admins) or `MainLayout` (`/phd-admission` Help) completely swaps navigation models, hiding Notifications/Directives in Admin mode and hiding Workspace navigation inside `/phd-admission`.

---

## 10. Existing Behaviors Working Correctly (To Preserve)

- **Authenticated Single-Tier Header (`Navbar.tsx` + `InstitutionalHeader`):** Cleanly collapses marketing nav into compact institutional header + `NotificationBellMenu` across authenticated routes (`ISS-002` preserved).
- **`PublicShell` Auth-Awareness (`PublicShell.tsx`):** Automatically upgrades public pillar portals (`/modules/sama-veda`, `/modules/yajur-veda/anudaan`, `/atharva-veda/workspace`) into `WorkspaceShell` when signed in—keeping users in-workspace while allowing public guest visits.
- **`DynamicParamRedirect` (`App.tsx` L210–215):** Safely interpolates route params and forwards `location.search` for parameterized legacy URLs (until auth guards later drop `from`).
- **`VcRoute.tsx` Redirect State (`VcRoute.tsx` L35):** Correctly passes `state={{ from: location }}` on unauthenticated access.
- **Zero Horizontal Overflow on Public Viewports (`768px`, `390px`, `360px`)** and **Phase 1 `UnifiedSidebar` / `AdminSidebar` Drawer Accessibility (`DEF-P1-01`, `DEF-P1-02`)**.
