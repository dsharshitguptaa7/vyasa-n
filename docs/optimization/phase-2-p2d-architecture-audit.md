# VYASAⁿ — Phase 2 / P2-D Pre-Implementation Architecture Audit
## Persistent `<Outlet />` Layout Migration, Workshell Scroll Reset & `AdminSidebar` Hygiene

**Date:** 2026-12-03  
**Mode:** Strictly **Audit & Planning Only** (`NAV-001`, `NAV-009`, `NAV-011`). Zero source code, routes, shells, CSS, tests, or backend/database files were modified.  
**Preservation Baseline:** Phase 1 + P1-Finalization (`WorkspaceShell`, drawer focus traps, `44×44px` touch targets, `ISS-003`), P2-A (`personaRouting.ts` truth, deep-link `state.from` preservation, `vyasa_clear_redirect` logout ordering), P2-B (`PublicNavbar` keys/mobile a11y, `VedicInvocation` non-blocking splash, hash/tab restoration, zero mount auto-scroll), and P2-C (role-safe breadcrumbs/links, authenticated `/phd-admission` shell continuity, `UnifiedSidebar` `exactMatchPaths`, `safeNavigateBack`).

---

## 1. Current Route Topology (`frontend/src/App.tsx`)

`App.tsx` (`1,247` lines) renders a flat `<Routes>` list of route elements without any React Router v6 nested `<Route element={...}>` + `<Outlet />` layout routes. Every authenticated or public view mounts its own layout shell either directly inside `App.tsx` or internally inside the page component.

### A. Current Classification of Routes
1. **Pure Public Routes (`MainLayout` inside `App.tsx` or `EcosystemHome`):**
   - `/` (`EcosystemHome` wraps itself in `<MainLayout>`)
   - `/applicant/login`, `/applicant/register`, `/authority/login` (wrapped in `<MainLayout>` inside `App.tsx`)
   - Compatibility redirects: `/login -> /authority/login`, `/register -> /applicant/register`, `/phd -> /phd-admission`, `/vyasa-assistant -> /phd-admission`, `/assistant -> /phd-admission`
2. **Dual-Mode Guest/Authenticated Routes:**
   - `/phd-admission`: uses `PhdAssistantRouteWrapper` in `App.tsx` (`isAuthenticated ? <WorkspaceShell> : <MainLayout>`)
   - `/modules/rig-veda`, `/modules/yajur-veda`, `/modules/yajur-veda/anudaan`, `/modules/yajur-veda/anudaan/apply`, `/modules/yajur-veda/anudaan/track`, `/modules/yajur-veda/anudaan/sanction/:id`, `/modules/sama-veda`, `/modules/sama-veda/:tab`, `/atharva-veda/workspace`: wrapped in `<PublicShell>` in `App.tsx` (`PublicShell.tsx:36` swaps to `<WorkspaceShell>` when `isAuthenticated === true`, else renders `<Navbar> + <main> + <Footer />`)
   - `/verify/:token`, `/certificates/verify/:token`, `/modules/sama-veda/verify/:token`: bare in `App.tsx`, while `PublicCertificateVerificationPage.tsx:78` wraps itself in `<PublicShell>`
3. **Authenticated Workspace Routes (`WorkspaceShell` via 4 inconsistent patterns):**
   - **Pattern W1 — `<WorkspaceShell>` in `App.tsx`:** `/notifications`, `/vc/directives`, `/directives`, `/atharva-veda/manager/{queue,review/:id,closure-queue}`, `/atharva-veda/assistant-dean/{grievance/:id,grievances/:id}`, `/atharva-veda/associate-dean/{grievance/:id,grievances/:id}`, `/atharva-veda/dean/{dashboard,reports,cases}`, `/atharva-veda/student-records/:id`, `/atharva-veda/applicants`, `/atharva-veda/applicants/:userId`, `/atharva-veda/committees`, `/atharva-veda/committees/:id` (`18` active routes)
   - **Pattern W2 — `<VyasaPortalLayout>` (`-> <WorkspaceShell sidebar={<UnifiedSidebar />}>`) inside page:** `/dashboard` (`VyasaDashboardPage`), `/profile` (`VyasaProfilePage`), `/atharva-veda/assistant-dean/{cases,dashboard}` (`AssistantDeanDashboardPage`), `/atharva-veda/associate-dean/{cases,dashboard}` (`AssociateDeanDashboardPage`)
   - **Pattern W3 — `<ApplicantLayout>` (`-> <WorkspaceShell sidebar={<ApplicantSidebar> -> <UnifiedSidebar>}>`) inside page:** `/atharva-veda/submit` (`GrievanceSubmitPage`), `/atharva-veda/my-grievances` (`ApplicantGrievanceListPage`), `/atharva-veda/student-records/me` (`MyStudentRecordPage`, wrapped 3 times across loading/error/content returns)
   - **Pattern W4 — Hybrid conditional shell inside page:** `/atharva-veda/grievance/:id` (`ApplicantGrievanceDetailPage`: `<WorkspaceShell>` vs `<ApplicantLayout>`), `/atharva-veda/e-files` (`NivaranEFilesPage`: `<ApplicantLayout>` vs `<WorkspaceShell>` across 3 JSX branches), `/atharva-veda/student-records` (`StudentMasterRecordsPage`: delegates to `<MyStudentRecordPage>` or wraps `<StudentRecordSearchPage>` in `<WorkspaceShell>`)
4. **Institutional Admin Routes (`/admin/*`, 29 active routes + 1 redirect):**
   - `App.tsx` wraps every route in `<AdminRoute ...>` ONLY (`/admin`, `/admin/vc`, 8 `/admin/atharva/*` routes, 8 `/admin/sama/*` routes, 4 `/admin/anudaan/*` routes, 7 `/admin/knowledge-centre/*` routes, plus `/admin/audit-logs -> /admin/atharva/audit-logs`).
   - All 25 page components internally wrap themselves in `<AdminLayout>` → `<AdminShell>` → `<WorkspaceShell sidebar={<AdminSidebar />}>`.
   - `DocumentDetailPage.tsx` (`3` returns) and `VcAccountManagementPage.tsx` (`2` returns) duplicate `<AdminLayout>` across loading/error branches, while **`AdminDashboardPage.tsx:54–56` returns `<LoadingState />` *outside* `<AdminLayout>`**, unmounting the shell completely during data fetch.
5. **Legacy Redirects & Aliases:**
   - `/authority`, `/applicant`, `/scholar -> /dashboard`
   - `/modules/atharva-veda/*`, `/atharva-veda/nivaran/*`, `/nivaran/*`, `/applicant/{submit-grievance,my-grievances,track}`, `/track-grievance`, `/associate-dean`, `/dean/{dashboard,reports}`, `/committees` (`~70+` `<Navigate>` and `<DynamicParamRedirect>` routes)
   - Anudaan & Sama aliases (`/anudaan*`, `/research/anudaan`, `/yajur-veda/anudaan/sanction/:id`, `/sama-veda*`, `/felicitation*`)

### B. Duplicate / Nested / Split Shell Summary
- No route currently nests `<WorkspaceShell>` *inside* another `<WorkspaceShell>`, **because** shell placement is fragmented: some routes put `<WorkspaceShell>` in `App.tsx`, others put `<VyasaPortalLayout>`/`<ApplicantLayout>`/`<AdminLayout>` inside the page.
- However, **every single route transition across Workspace and Admin destroys and recreates `<WorkspaceShell>`, `<Navbar>`, `<NotificationBellMenu>`, and `<UnifiedSidebar>` / `<AdminSidebar>`**.

---

## 2. Proposed Persistent `<Outlet />` Route Topology & Ownership Matrix

### A. Target Route Tree (4 Logical Groups)

```
<Routes>
  {/* 1. Pure Public Group (Guest Chrome via PublicOutletLayout) */}
  <Route element={<PublicOutletLayout />}>
    <Route path="/" element={<EcosystemHomeCore />} />
    <Route path="/applicant/login" ... />
    <Route path="/applicant/register" ... />
    <Route path="/authority/login" ... />
  </Route>

  {/* 2. Dual-Mode Group (Seamless WorkspaceShell when authed, Public chrome when guest) */}
  <Route element={<DualModeOutletLayout />}>
    <Route path="/phd-admission" element={<PhdAssistantPage />} />
    <Route path="/modules/rig-veda" ... />
    <Route path="/modules/yajur-veda" ... />
    <Route path="/modules/yajur-veda/anudaan*" ... />
    <Route path="/modules/sama-veda*" ... />
    <Route path="/atharva-veda/workspace" ... />
    <Route path="/verify/:token" ... />
    <Route path="/certificates/verify/:token" ... />
    <Route path="/modules/sama-veda/verify/:token" ... />
  </Route>

  {/* 3. Persistent Workspace Group (AuthenticatedRoute + WorkspaceShell + Outlet) */}
  <Route element={<AuthenticatedRoute><WorkspaceShellOutlet /></AuthenticatedRoute>}>
    <Route path="/dashboard" element={<VyasaDashboardPage />} />
    <Route path="/profile" element={<VyasaProfilePage />} />
    <Route path="/notifications" element={<NotificationCenterPage />} />
    <Route path="/directives" element={<AuthorityDirectivesPage />} />
    <Route path="/vc/directives" element={<VcRoute><VcDirectivesPage /></VcRoute>} />

    {/* Applicant-scoped routes keep ApplicantRoute inside persistent WorkspaceShell */}
    <Route path="/atharva-veda/submit" element={<ApplicantRoute><GrievanceSubmitPage /></ApplicantRoute>} />
    <Route path="/atharva-veda/my-grievances" element={<ApplicantRoute><ApplicantGrievanceListPage /></ApplicantRoute>} />
    <Route path="/atharva-veda/student-records/me" element={<ApplicantRoute><MyStudentRecordPage /></ApplicantRoute>} />

    {/* Shared / Scoped Authority routes keep ManagerRoute / AuthorityScopedRoute inside persistent WorkspaceShell */}
    <Route path="/atharva-veda/grievance/:id" element={<ApplicantGrievanceDetailPage />} />
    <Route path="/atharva-veda/e-files" element={<NivaranEFilesPage />} />
    <Route path="/atharva-veda/student-records" element={<StudentMasterRecordsPage />} />
    <Route path="/atharva-veda/student-records/:id" element={<StudentMasterRecordDetailPage />} />
    <Route path="/atharva-veda/manager/*" element={<ManagerRoute>...</ManagerRoute>} />
    <Route path="/atharva-veda/assistant-dean/*" element={<AuthorityScopedRoute allowedRoles={['ASSISTANT_DEAN']} ...>...</AuthorityScopedRoute>} />
    <Route path="/atharva-veda/associate-dean/*" element={<AuthorityScopedRoute allowedRoles={['ASSOCIATE_DEAN']} ...>...</AuthorityScopedRoute>} />
    <Route path="/atharva-veda/dean/*" element={<AuthorityScopedRoute allowedRoles={['DEAN', 'VICE_CHANCELLOR']} ...>...</AuthorityScopedRoute>} />
    <Route path="/atharva-veda/applicants/*" element={<AuthorityScopedRoute ...>...</AuthorityScopedRoute>} />
    <Route path="/atharva-veda/committees/*" element={<AuthorityScopedRoute ...>...</AuthorityScopedRoute>} />
  </Route>

  {/* 4. Persistent Admin Console Group (AuthenticatedRoute + AdminShell + Outlet) */}
  <Route element={<AuthenticatedRoute><AdminShellOutlet /></AuthenticatedRoute>}>
    <Route path="/admin" element={<AdminRoute><AdminDashboardPage /></AdminRoute>} />
    <Route path="/admin/vc" element={<AdminRoute allowedRoles={['super_admin']}><VcAccountManagementPage /></AdminRoute>} />
    <Route path="/admin/atharva/*" element={<AdminRoute>...</AdminRoute>} />
    <Route path="/admin/sama/*" element={<AdminRoute allowedRoles={[...]} >...</AdminRoute>} />
    <Route path="/admin/anudaan/*" element={<AdminRoute allowedRoles={[...]} requiredPermission="...">...</AdminRoute>} />
    <Route path="/admin/knowledge-centre/*" element={<AdminRoute allowedRoles={['super_admin']}>...</AdminRoute>} />
  </Route>

  {/* 5. Top-level Redirects & Legacy Aliases (unchanged) */}
</Routes>
```

### B. Route Ownership Matrix

| Route Group | Parent Layout & Guard | Child Guards Kept | Shell Ownership & Props | Guest vs Authenticated Behavior |
|---|---|---|---|---|
| **Public** | `PublicLayoutOutlet` (`MainLayout` / guest `PublicShell`, no auth guard) | None | Single `Navbar` (`PublicNavbar`) + `<main>` + `<Footer />` | Always guest chrome; `/login` tabs match route cleanly (`PublicNavbar`). |
| **Dual-Mode** | `DualModeShellOutlet` (checks `useAuth().isAuthenticated`; switches `WorkspaceShell` vs guest `PublicShell`) | None (open to guests; internal role logic untouched) | `currentTab` derived from `useLocation().pathname` (matching P2-B logic) | Guests see public navbar + footer; logged-in users share persistent `WorkspaceShell` (`UnifiedSidebar`) with zero ejection or footer bleed. |
| **Workspace** | `<AuthenticatedRoute>` wrapping `<WorkspaceShellOutlet />` | `<ApplicantRoute>`, `<ManagerRoute>`, `<AuthorityScopedRoute>`, `<VcRoute>` *inside* `<Outlet />` | Single persistent `<WorkspaceShell>` + `<UnifiedSidebar>`; **nested `<WorkspaceShell>`, `<VyasaPortalLayout>`, `<ApplicantLayout>` become pass-throughs via `ShellPresenceContext`** (or removed after test verification) | Unauthenticated users still hit `<AuthenticatedRoute>` (`getSharedAuthLoginPath` + `state.from` preserved); unauthorized authenticated roles see Access Denied **inside** `WorkspaceShell` without losing sidebar navigation. |
| **Admin** | `<AuthenticatedRoute>` wrapping `<AdminShellOutlet />` | Exact per-route `<AdminRoute allowedRoles={...} requiredPermission={...}>` *inside* `<Outlet />` | Single persistent `<AdminShell>` + `<AdminSidebar>`; **nested `<AdminLayout>` / `<AdminShell>` render as pass-through when already mounted inside `AdminShellOutlet`** | Unauthenticated guests redirect cleanly to `/authority/login` with `state.from`; scoped admins (Anudaan / Sama) keep `AdminShell` mounted while unauthorized routes show `AdminRoute` Access Denied inside `<Outlet />`. *(Note: also verify `AdminRoute` unauthorized behavior preserves P2-A `AdminRoute` tests!)* |

**Crucial Coupling Identified:**
- **Page-to-Sidebar Callbacks (`VyasaDashboardPage`, `VyasaProfilePage`, `ApplicantGrievanceListPage`, `AuthoritiesPage`):**
  1. `ApplicantGrievanceListPage`, `VyasaDashboardPage`, and `VyasaProfilePage` pass `onOpenHelp` / `onSelectHelp={() => setIsHelpModalOpen(true)}` into `ApplicantLayout` / `VyasaPortalLayout`. If `<UnifiedSidebar>` lives at the persistent Outlet level, removing those inner props directly would lose page-specific help modals unless bridged via a lightweight `WorkspaceSidebarCallbacksContext` (allowing an active child page to register `onHelp`/`onAddAuthority` cleanly on mount and clear on unmount) OR standardizing Help to `/phd-admission` (with explicit confirmation of whether modal behavior on `/my-grievances` & `/dashboard` must remain!).
  2. `AuthoritiesPage.tsx:418` passes `onAddAuthority={() => setIsAddModalOpen(true)}` to `<AdminLayout>` → `<AdminSidebar>` (`AdminSidebar.tsx:372`). Under a persistent `<AdminShellOutlet />`, `<AdminSidebar>` no longer receives a prop directly from `<AuthoritiesPage>`. Replacing that coupling with either `AdminShellContext` (registering `onAddAuthority` handler when on `/admin/atharva/authorities`, falling back to `navigate('/admin/atharva/authorities?action=add')` when triggered from another `/admin/*` page!) makes `"Add Authority"` work from *any* Admin page rather than only when `AuthoritiesPage` is mounted!

---

## 3. Lifecycle, WebSocket & Notification Audit

| Resource / Effect | Current Location & Trigger | Behavior Today (No Outlet) | Required Behavior Under Persistent `<Outlet />` |
|---|---|---|---|
| **Notification Summary & Recent Polling** | `NotificationBellMenu.tsx:49–62` (`[isAuthenticated, authLoading]`, 30s `setInterval`) inside `Navbar.tsx:34` | Unmounts & remounts `<Navbar>` + `<NotificationBellMenu>` on every page transition, firing an immediate `GET /notifications/summary` + `GET /notifications?limit=5` + resetting `isOpen` and timer on every click. | **PERSIST:** Runs once per authenticated session while navigating within Workspace/Admin groups; stops cleanly at `401` or logout. |
| **Sidebar Notifications Badge** | `UnifiedSidebar.tsx:215–237` (`notificationService.getSummary()`, `[auth.isAuthenticated, auth.isLoading, auth.user?.id]`) | Re-fetches `GET /notifications/summary` on every route change because `UnifiedSidebar` unmounts/remounts. | **PERSIST:** Fetches once on authenticated session mount; does not spam API on route navigation. |
| **Directives Unread WebSocket** | `UnifiedSidebar.tsx:281–334` (`getUnreadWsTicket()` → `new WebSocket(wsUrl)`, `[shouldTrackDirectivesUnread, auth.user?.id]`) | **High churn:** Closes WebSocket (`ws.close()`) and opens a brand new ticket request + WS handshake (`GET /directives/unread-ws-ticket` + `ws://.../api/directives/ws`) on **every single route change**! | **PERSIST:** Single persistent WebSocket across all Workspace navigation; tears down only on logout, role downgrade, or transition into `AdminShell` / `PublicShell`. |
| **Directives Unread HTTP Count** | `UnifiedSidebar.tsx:244–279` (`getUnreadCount()`, `[shouldTrackDirectivesUnread, location?.pathname, auth?.user?.id]`) | Fires on mount + pathname change + `vyasa:directives-unread-changed` window event. | **PERSIST listener + keep pathname/event sync:** Preserving `[location?.pathname]` ensures unread badge reconciles after leaving `/directives` or `/vc/directives` without tearing down the WS. |
| **Accordion Open State** | `UnifiedSidebar.tsx:150–152, 207–212` (`isNivaranOpen`, `isSamikshaOpen`, `isAnudaanOpen`, `isMobileOpen`) & `AdminSidebar.tsx:41–48` (`authoritiesOpen`) | Resets user-collapsed accordions on every page transition because sidebar unmounts (`Nivaran` always resets to `true`). | **PERSIST:** Preserves user expand/collapse choices across route transitions while auto-expanding the active pillar (`useEffect` on `isInside*`) and closing mobile drawer on `location.pathname` change. |
| **Conversation Thread WebSockets** | `useDirectiveWebSocket.ts:87` (`AuthorityDirectivesPage`, `VcDirectivesPage`) & `CommitteeWorkspacePage.tsx:177` | Scoped to active `conversationId` or `committeeId`. | **ROUTE-SPECIFIC (MUST UNMOUNT):** Must stay inside `<Outlet />` child pages so leaving `/directives` or `/committees/:id` closes thread sockets immediately. |
| **Page Telemetry / Data Loaders** | Individual page `useEffect` hooks (`VyasaDashboardPage`, `AdminDashboardPage`, etc.) | Scoped to page mount. | **ROUTE-SPECIFIC:** Stays inside `<Outlet />` child pages. **Caveat:** Fix `AdminDashboardPage.tsx:54` so loading states render *inside* `<Outlet />` rather than replacing the shell. |

**Shell Transition Optimization Note:** Notice `AdminShell` itself wraps `<WorkspaceShell sidebar={<AdminSidebar />} />`. Moving `<WorkspaceShell>` ↔ `<AdminShell>` transitions across `/dashboard` ↔ `/admin` unmounts `UnifiedSidebar` and mounts `AdminSidebar` (expected, since sidebars differ), while keeping navigation *within* Workspace (`~25` routes) and *within* Admin (`29` routes) completely flicker-free. Furthermore, if `DualModeOutletLayout` and `WorkspaceOutletLayout` share a unified outer `<WorkspaceShell>` when `isAuthenticated === true` (e.g., an authenticated top-level `AuthenticatedShellBoundary` or shared `WorkspaceShell` wrapper for authed Workspace + Dual-mode routes), navigating between `/atharva-veda/my-grievances` ↔ `/modules/yajur-veda/anudaan` ↔ `/phd-admission` preserves the exact same `UnifiedSidebar` & Directives WebSocket instance too!

---

## 4. Scroll Behavior Analysis (`NAV-009`)

### A. Verified Workspace Scroll Container
- `WorkspaceShell.tsx:31–82`:
  - `.vyasa-workspace-shell`: `height: 100vh; maxHeight: 100vh; overflow: hidden; display: flex; flex-direction: column;`
  - `.vyasa-workspace-body`: `flex: 1; minHeight: 0; display: flex; overflow: hidden;`
  - `<main className="vyasa-workspace-canvas">` (`WorkspaceShell.tsx:68–80`, `index.css:374, 430, 436`): `flex: 1; minWidth: 0; height: 100%; overflowY: auto; overflowX: hidden;`
  - Sidebar slot: `.vyasa-workspace-sidebar-slot` (`index.css:349`: `height: 100%; overflow-y: auto` on desktop; `height: auto; overflow-y: visible` on `<= 1024px`).
- **Key Observation:** `window.scrollY` is **always `0`** inside `WorkspaceShell` (`AdminShell` uses `WorkspaceShell` as well!). All scrolling occurs inside `.vyasa-workspace-canvas` (`<main>`).
- **Current Regression Risk under `<Outlet />`:** Today, because `<WorkspaceShell>` unmounts on every route change, `<main className="vyasa-workspace-canvas">` is recreated at `scrollTop = 0`. Once `<WorkspaceShell>` persists across `<Outlet />` transitions, `.vyasa-workspace-canvas` stays mounted in the DOM and **retains the previous page's `scrollTop`** across navigations (`NAV-009`) unless explicitly reset!

### B. Required Scroll Strategy for `WorkspaceShell` (`NAV-009`)
1. Attach `canvasRef = useRef<HTMLElement>(null)` to `<main className="vyasa-workspace-canvas">`.
2. Track `useLocation()` (`pathname`, `search`, `hash`) inside `WorkspaceShell`:
   - If `location.hash` targets an existing DOM element inside `canvasRef.current` (e.g., `#security-posture-section` or `#reply`), defer 1 animation frame (`requestAnimationFrame`) so the child route mounts, then `targetEl.scrollIntoView({ behavior: 'smooth', block: 'start' })` inside the canvas container.
   - Otherwise, on `location.pathname` change (forward `PUSH`/`REPLACE`, and standard navigation), reset `canvasRef.current.scrollTo({ top: 0, left: 0, behavior: 'auto' })` synchronously on location change (note: same-page query param filter updates like `?q=...` on `StudentRecordSearchPage` should *not* unexpectedly jump if `pathname` hasn't changed, or only reset on `pathname` change!).
3. **Mobile Sidebar Scroll Locking Interaction:** Both `UnifiedSidebar` and `AdminSidebar` lock `document.body.style.overflow = 'hidden'` when mobile drawers open (`isMobileOpen` auto-resets to `false` on `location.pathname` change via `useEffect`, restoring `document.body.style.overflow`). This remains safe because `.vyasa-workspace-canvas` reset operates independently of `document.body`.
4. **Nested Scroll Containers Identified (Keep Local):**
   - `PhdAssistantPage.tsx:908` (internal chat stream scroll container — `messagesEndRef.current?.scrollIntoView()` stays scoped inside chat container; P2-B's `hasInteractedScrollRef` guard preserved)
   - `VcDirectivesPage.tsx:544, 686`, `AuthorityDirectivesPage.tsx:428`, `DirectiveThreadPane.tsx:386` (thread list & message panes)
   - `CommitteeWorkspacePage.tsx:1183`, `ManagerGrievanceReviewPage.tsx:325`, `DeanExecutiveDashboardPage.tsx:1305, 2033`, `DeanActivityFeed.tsx:90`, `AnudaanSanctionRegisterPage.tsx:774`, `ImportPage.tsx:877`, `CertificatesPage.tsx` modals (`L4056–5968`), `FormCommitteeModal.tsx:244`
   - None of these conflict with outer `.vyasa-workspace-canvas` reset on `pathname` change.

---

## 5. `AdminSidebar` Findings (`NAV-011`)

Audit of `frontend/src/admin/components/AdminSidebar.tsx` (`1,042` lines) and admin pages confirms **6 concrete defects**:

1. **Duplicate Navigation Destinations:**
   - **Core Governance (`L139–163`):** Both `"Overview"` (`id: 'overview'`, `path: '/admin'`) and `"System Settings"` (`id: 'settings'`, `path: '/admin'`) route to `/admin` and highlight simultaneously.
   - **Authorities Submenu (`L246–252`):** Four subitems (`all-authorities`, `add-authority`, `bulk-upload`, `role-assignments`) all navigate to `/admin/atharva/authorities` (with `add-authority` calling `onAddAuthority` only when `AuthoritiesPage` passes it; otherwise navigating to `/admin/atharva/authorities`), while `assignment-history` duplicates `Audit Explorer` (`/admin/atharva/audit-logs`). Plus `L669` hardcodes `const isAllSelected = sub.id === 'all-authorities'`, permanently styling `"• All Authorities"` as selected regardless of user action or route!
2. **Missing `/admin/anudaan/config` Link:**
   - `AdminSidebar.tsx:125–127` computes `isAnudaanConfig`, and `L289` gates `ANUDAAN MANAGEMENT` on `isAnudaanFinance || isAnudaanGallery || isAnudaanConfig`, **yet `anudaanItems` (`L290–313`) never adds an item for `/admin/anudaan/config`** (`AnudaanConfigPage` exists at `App.tsx:1159`). Users holding only `anudaan:config:manage` see an empty section header, and full Anudaan/Super Admins have no sidebar link to configuration.
3. **Active Route Highlighting Gaps (`L379–385`):**
   - On `/admin`, both `Overview` and `System Settings` are active (`isCurrentActive`).
   - Non-exact items use raw `location.pathname.startsWith(item.path)` without a `/` segment boundary.
   - `anudaan-config` has no item to highlight at `/admin/anudaan/config`.
4. **Loading Flashes (`AdminDashboardPage` & Per-Page `<AdminLayout>`):**
   - `AdminDashboardPage.tsx:54–56` returns `<LoadingState message="Loading institutional governance console..." />` *before* `<AdminLayout>`, tearing down the entire shell + `AdminSidebar` while stats load.
   - `DocumentDetailPage.tsx` (`3` copies) and `VcAccountManagementPage.tsx` (`2` copies) duplicate `<AdminLayout>` wrappers across loading/error states, and all 25 admin pages remount `<AdminSidebar>` on navigation.
   - `AdminSidebar.tsx:105` reads `useAuth()` without checking `isLoading`; during auth hydration outside `AdminRoute`, `navSections` collapses cleanly to empty (`user === null`).
5. **Knowledge Centre Non-Semantic Clickable `<span>` Elements:**
   - Interactive breadcrumb `<span>` elements with `onClick={() => navigate(...)}` (not keyboard-focusable, missing `<button type="button">` / `<Link>` semantics) exist in:
     - `ApprovalQueuePage.tsx:87`
     - `DocumentDetailPage.tsx:259, 263`
     - `FailedProcessingPage.tsx:65`
     - `ProcessingQueuePage.tsx:49`
     - `UploadDocumentPage.tsx:179, 183`
6. **Logout Behavior (Verify Preservation):**
   - `AdminSidebar.tsx:402–412` (`handleLogout`) sets `sessionStorage.setItem('vyasa_clear_redirect', '1')`, calls `navigate('/authority/login', { replace: true })`, and then `logout()`. Wait-less ordering matches P2-A cleanly and **must be preserved**. Also check `AdminSidebar.tsx:476`: `"← VYASAᴺ Dashboard"` routes to `/dashboard` (accessible to Admins via `AuthenticatedRoute`, verified valid).

---

## 6. Risk Register & Preservation Verification

| Risk ID | Area | Failure Mode During P2-D Migration | Mitigation |
|---|---|---|---|
| **R-P2D-01** | **Phase 1 Accessibility (`DEF-P1-01`, `DEF-P1-02`)** | Refactoring `<WorkspaceShell>` / `<AdminShell>` breaks `UnifiedSidebar` / `AdminSidebar` `44×44px` close/toggle buttons, focus trap, Escape/backdrop handling, or `location.pathname` drawer auto-close. | Keep drawer markup/effects untouched inside `UnifiedSidebar` and `AdminSidebar`; add `WorkspaceShell` / `AdminShell` Playwright mobile drawer regression assertions. |
| **R-P2D-02** | **P2-A Auth Guards & Redirects** | Lifting guards (`ApplicantRoute`, `ManagerRoute`, `AuthorityScopedRoute`, `AdminRoute`) blindly to a single outer layout causes wrong login portal redirects or drops `state.from`. | Keep `<AuthenticatedRoute>` (or `AdminShellOutlet`) on outer parent ONLY for session authentication (`state.from` + `getSharedAuthLoginPath` preserved!), and **retain every role-specific guard (`ApplicantRoute`, `ManagerRoute`, `AuthorityScopedRoute`, `VcRoute`, `AdminRoute`) inside child `<Route>` elements**. Wait: for `/admin/*`, keep `<AdminRoute>` inside child routes (or pass `loginPath="/authority/login"` on outer admin auth check) so unauthorized users get `AdminRoute`'s `Access Denied` card instead of `/applicant/login`! |
| **R-P2D-03** | **P2-B PublicNav & VedicInvocation** | Grouping `/` and `/phd-admission` / `/modules/*` into `<Outlet />` alters `currentTab` prop on `PublicNavbar` or `VedicInvocationWrapper` subroute bypass check (`location.pathname`). | Derive `currentTab` cleanly from `location.pathname` + `location.search` inside `DualModeOutletLayout` / `PublicOutletLayout`; keep `VedicInvocationWrapper` above `<AppRoutes />` unchanged. |
| **R-P2D-04** | **P2-C Breadcrumbs, `/phd-admission` & `Settings`** | Switching `/phd-admission` into `DualModeOutletLayout` or deduplicating `AdminSidebar` breaks `"Guidelines & Help"` highlight (`currentTab="phd-admission"`) or Anudaan test assertions (`anudaanAdminNavigationAndRouting.test.tsx`, `unifiedPortalAndAnveshanArchitecture.test.tsx`). | Pass `currentTab="phd-admission"` when `location.pathname === '/phd-admission'`; verify all `AdminSidebar` test IDs/text expectations (especially `System Settings` / `Incentive Sanction Register` / `Researcher Gallery` / `AdminSidebar` RBAC unit tests) before removing duplicate links! |
| **R-P2D-05** | **Existing Unit/Integration Test Mocks** | Removing `<AdminLayout>` / `<ApplicantLayout>` / `<VyasaPortalLayout>` / `<WorkspaceShell>` directly from page components breaks standalone page renders (`vi.mock('../components/AdminLayout')`, `VyasaProfilePage.test.tsx`, `phase6dGlobalEFilesAndSMR.test.tsx`) OR causes double shells if left in both `App.tsx` and pages. | Introduce lightweight `ShellPresenceContext` (`WorkspaceShellContext` / `AdminShellContext`): when `<WorkspaceShell>` or `<AdminShell>` detects it is already rendered inside an outer persistent Outlet shell, it acts as a transparent pass-through (`<>{children}</>`) while syncing optional page callbacks (`onSelectHelp`, `onAddAuthority`)! Standalone unit tests rendering pages in isolation continue wrapping normally with zero breakage. |
| **R-P2D-06** | **Legacy Query/Param Redirects** | Moving routes into nested groups breaks `<DynamicParamRedirect>` or loses `location.search` / `location.hash`. | Keep legacy `<Navigate>` and `<DynamicParamRedirect>` routes at sibling level in `<Routes>` pointing directly to canonical paths. |
| **R-P2D-07** | **Role-Conditional Shells (`/grievance/:id`, `/e-files`, `/student-records`)** | `ApplicantGrievanceDetailPage`, `NivaranEFilesPage`, and `StudentMasterRecordsPage` work for *both* Applicants (`ApplicantSidebar`) and Authorities (`UnifiedSidebar`). | Since `ApplicantSidebar` *already delegates* directly to `<UnifiedSidebar />` when `onSelectTab` is absent (`ApplicantSidebar.tsx:173`), a persistent `<WorkspaceShell>` renders the exact same `<UnifiedSidebar />` for both Applicants and Authorities (distinguished dynamically via `useAuth()` inside `UnifiedSidebar`)! |

---

## 7. Recommended Implementation Sequence & Exact Target File List

Execute **P2-D** in 4 small, verifiable steps:

1. **Step 1 — Scroll Reset & Shell Presence Context (`NAV-009` + foundation for `NAV-001`):**
   - Create `ShellContext` (inside `WorkspaceShell.tsx` or `components/layout/ShellContext.tsx`) providing:
     - `isInsideWorkspaceShell` / `isInsideAdminShell` boolean flags so legacy page wrappers (`WorkspaceShell`, `AdminShell`, `ApplicantLayout`, `VyasaPortalLayout`, `AdminLayout`) pass children through seamlessly when already inside a persistent Outlet without double-nesting.
     - Optional page-action registration (`setHelpHandler`, `setAddAuthorityHandler`) so `AuthoritiesPage` `"Add Authority"` and dashboard `"Help"` modals still work cleanly.
   - Update `WorkspaceShell.tsx` to attach `canvasRef` to `<main className="vyasa-workspace-canvas">` and reset scroll (`top: 0` on `pathname` change, or smooth `#hash` anchor scroll inside canvas).
   - Add `DualModeShell` / `PublicOutletLayout` / `WorkspaceOutletLayout` / `AdminOutletLayout` components cleanly.
2. **Step 2 — `App.tsx` Persistent `<Outlet />` Route Migration (`NAV-001`):**
   - Refactor `App.tsx` `<Routes>` into persistent `<Route element={...}>` groups (`PublicOutletLayout`, `DualModeOutletLayout`, `<AuthenticatedRoute><WorkspaceOutletLayout /></AuthenticatedRoute>`, `<AdminSessionGuard><AdminOutletLayout /></AdminSessionGuard>`), preserving every child role guard (`ApplicantRoute`, `ManagerRoute`, `AuthorityScopedRoute`, `VcRoute`, `AdminRoute`) and all legacy redirects/query params verbatim.
   - Remove redundant inline `<WorkspaceShell>` wrappers from child `<Route>` entries in `App.tsx`, and fix `AdminDashboardPage.tsx:54` so its loading `<LoadingState />` renders inside `<AdminLayout>` (no shell unmount flash).
3. **Step 3 — `AdminSidebar` & Knowledge Centre Cleanup (`NAV-011`):**
   - Fix `AdminSidebar.tsx`:
     - Remove duplicate `"System Settings"` (`/admin`) item (keeping `"Overview"` at `/admin`), or deduplicate `Authorities` subitems (`all-authorities`, `add-authority` with `?action=add-authority` / `onAddAuthority` fallback, clean distinct paths or remove no-op duplicates; fix `isAllSelected` hardcoded highlight!).
     - Add missing `{ id: 'anudaan-config', label: 'Showcase Configuration', path: '/admin/anudaan/config', icon: 'settings' }` gated on `isAnudaanConfig` in `ANUDAAN MANAGEMENT`.
     - Harden `isCurrentActive` with `/` segment-boundary prefix matching and exact-match base paths (`/admin`, `/admin/sama`, `/admin/anudaan`, `/admin/knowledge-centre`).
     - Add `auth.isLoading` guard and confirm `handleLogout` ordering stays intact.
   - Convert Knowledge Centre clickable breadcrumb `<span>` elements to accessible `<button type="button">` links across `ApprovalQueuePage.tsx`, `DocumentDetailPage.tsx`, `FailedProcessingPage.tsx`, `ProcessingQueuePage.tsx`, and `UploadDocumentPage.tsx`.
4. **Step 4 — Verification & Acceptance Strategy:**
   - **Build Check:** `npm run --prefix "c:\Projects\VYASA" build:frontend` (`tsc -b && vite build`, zero TS/Vite errors).
   - **Playwright Persistence & Lifecycle Suite (Live Dev Server):**
     - Assert **1 single mount** (`mountCount === 1`) of `WorkspaceShell`, `Navbar`, `NotificationBellMenu`, and `UnifiedSidebar` when navigating `/dashboard` → `/atharva-veda/my-grievances` → `/atharva-veda/submit` → `/notifications` → `/phd-admission` → `/profile`.
     - Assert **0 WebSocket teardown/re-open cycles** and **1 initial `notifications/summary` fetch** across those transitions (using route interception counters!).
     - Assert **AdminShell / AdminSidebar persistence** (`mountCount === 1`, no loading flash on `/admin`) across `/admin` → `/admin/atharva/authorities` → `/admin/anudaan/config` → `/admin/knowledge-centre` → `/admin/sama`.
     - Assert **Canvas Scroll Reset (`NAV-009`):** Scroll `.vyasa-workspace-canvas` down (`scrollTop > 400`), navigate to next route, assert `.vyasa-workspace-canvas.scrollTop === 0`.
     - Assert **`AdminSidebar` (`NAV-011`):** Zero duplicate `/admin` highlights, `/admin/anudaan/config` visible & uniquely active for `anudaan_admin` and `super_admin`, accessible `<button>` breadcrumbs in Knowledge Centre (`Tab` + `Enter`), `AuthoritiesPage` `"Add Authority"` modal opening cleanly, and `AdminSidebar` logout clearing redirect.
     - Assert **Regressions (`P1`, `P2-A`, `P2-B`, `P2-C`):** Mobile drawer (`390px`, `768px`) focus trap + `44×44px` close buttons, unauthenticated deep-link `state.from` preservation, role guards (`ApplicantRoute`, `ManagerRoute`, `AuthorityScopedRoute`, `AdminRoute`) keeping persistent chrome, zero unexpected console errors.

### Exact Target File List for P2-D Implementation
- `frontend/src/components/layout/WorkspaceShell.tsx` (Outlet support, `ShellPresenceContext`, canvas scroll reset ref + effect)
- `frontend/src/components/layout/AdminShell.tsx` (AdminOutlet wrapper + nested pass-through awareness)
- `frontend/src/components/layout/PublicShell.tsx` (preserve dual-mode switching cleanly inside Outlet or shared `DualModeOutletLayout`)
- `frontend/src/components/layout/index.ts` (export new layout Outlet helpers if extracted cleanly)
- `frontend/src/App.tsx` (grouped `<Route element={...}>` topology + `Outlet` layouts, preserving all guards and redirects)
- `frontend/src/admin/components/AdminLayout.tsx` (context/pass-through awareness)
- `frontend/src/admin/components/AdminSidebar.tsx` (remove duplicates, add `/admin/anudaan/config`, fix `isCurrentActive` & subitem highlight, handle loading cleanly, keep `handleLogout` & `onAddAuthority` bridge)
- `frontend/src/admin/pages/AdminDashboardPage.tsx` (move `if (loading)` inside `<AdminLayout>` to eliminate shell flash)
- `frontend/src/admin/pages/atharva/AuthoritiesPage.tsx` (wire `?action=add` / context callback with persistent `AdminSidebar`)
- `frontend/src/admin/pages/knowledge/ApprovalQueuePage.tsx` (`<span>` → `<button>` breadcrumb)
- `frontend/src/admin/pages/knowledge/DocumentDetailPage.tsx` (`<span>` → `<button>` breadcrumbs)
- `frontend/src/admin/pages/knowledge/FailedProcessingPage.tsx` (`<span>` → `<button>` breadcrumb)
- `frontend/src/admin/pages/knowledge/ProcessingQueuePage.tsx` (`<span>` → `<button>` breadcrumb)
- `frontend/src/admin/pages/knowledge/UploadDocumentPage.tsx` (`<span>` → `<button>` breadcrumbs)
- *(Optional minor compatibility updates if needed during migration:)* `frontend/src/features/applicant/components/ApplicantLayout.tsx`, `frontend/src/features/dashboard/components/VyasaPortalLayout.tsx`, `frontend/src/components/layout/UnifiedSidebar.tsx` (to read registered help callback / avoid resetting `isNivaranOpen` unexpectedly).

---

**Audit Complete — Stopped Pending Approval.** No source code was modified. Awaiting review and authorization before starting **Phase 2 / P2-D** implementation.
