# VYASAⁿ — Phase 2 Consolidated Final Audit Report
## P2-A through P2-D4 Independent Acceptance Assessment (`NAV-001` – `NAV-015`)

**Date:** 2026-12-04  
**Mode:** Strictly **Read-Only Consolidated Audit**. Zero source code, styles, routes, tests, backend files, or lockfiles were modified during this review.  
**Audit Basis:** Direct inspection of current workspace files, live `tsc -b && vite build`, live Vitest diagnostic execution (`ISS-028`), and independent Playwright runtime verification across P2-D2, P2-D3, P2-D4, and consolidated cross-surface checks (`1440×900`, `768×900`, `390×844`, `360×800`).

---

## 1. Executive Summary

Across sub-phases **P2-A through P2-D4**, VYASAⁿ successfully transitioned from fragmented per-page shell rendering and inconsistent role routing to a unified **React Router v6 `<Outlet />` shell architecture** (`PublicOutletLayout`, `DualModeOutletLayout`, `PersistentWorkspaceOrGuestOutlet`, `AdminOutletLayout`, and `ShellContext`) with segment-safe sidebar matching, role-aware deep-link preservation, non-blocking entry UX, and hardened mobile accessibility.

Independent code verification and mocked-browser Playwright runs confirm that **12 of the 15 original navigation issues (`NAV-001`–`NAV-005`, `NAV-008`–`NAV-014`) are Closed**, while **3 issues (`NAV-006`, `NAV-007`, `NAV-015`) remain Partially Closed** due to:
1. **`AUD-P2-01` (`NAV-007`, Medium):** Cross-route hash navigation from subpages back to `/` (verified live clicking `"The Vision"` on `/modules/yajur-veda/anudaan` → `/#vision`) stops at `scrollY: 25` (`visionTop: 960.41px`) instead of scrolling to the target section.
2. **`AUD-P2-02` (`NAV-006` / `/admin/anudaan/config`, Low–Medium):** In `personaRouting.ts:72-79`, `isAnudaanFinanceOrAdmin` includes `userPerms.includes('anudaan:config:manage')`, causing a permission-only `authority` user lacking `anudaan:finance:manage` to resolve `getRoleDashboardDestination` / `UnifiedSidebar` `"Authority Cases"` to `/admin/anudaan` (which triggers `AdminRoute` Access Denied) instead of `/admin/anudaan/config`.
3. **`NAV-015` (Live Backend Verification Gap):** All multi-role runtime checks used browser-intercepted `/api/**` JSON stubs and mocked `WebSocket` constructors because seeded live PostgreSQL/FastAPI test credentials were not provided; additionally, **`ISS-028`** (`Vitest 5.0.2` crash) continues to block unit test execution.

**Overall Recommendation:** **Phase 2 Conditionally Accepted** (ready after resolving or explicitly tracking `AUD-P2-01`, `AUD-P2-02`, and live credentialed E2E verification; zero Critical blockers remain in mocked runtime + production build).

---

## 2. All 15 `NAV` Issue Closure Statuses (`NAV-001` – `NAV-015`)

| ID | Original Problem | Intended Acceptance Criteria | Implemented Solution & Current Source Evidence | Test / Verification Evidence | Remaining Limitations | Final Status |
|---|---|---|---|---|---|---|
| **NAV-001** | Sibling route wrappers unmounted `WorkspaceShell`/`AdminShell`, resetting accordions & churning WebSockets. | Persistent `<Outlet />` shells (`count === 1`), preserved DOM identity & WS lifecycle across transitions. | `ShellContext.tsx`, `OutletLayouts.tsx` (`PublicOutletLayout`, `DualModeOutletLayout`, `PersistentWorkspaceOrGuestOutlet`, `AdminOutletLayout`), `WorkspaceShell.tsx:79-81`, `AdminShell.tsx:34-36`, `App.tsx:329-535, 793-1043`. | P2-D2 & P2-D3 Playwright tours: `shellCount: 1`, `adminShellCount: 1`, exact `===` DOM identity (`sameShell`, `sameSidebar`, `sameHeader`, `sameBell`, `sameCanvas`) across all Workspace & 28 Admin transitions; `wsOpensDelta: 0`, `wsClosesDelta: 0`, `notifications/summary delta: 0`. | Mocked `/api/**` & `WebSocket`; crossing Workspace ↔ Admin intentionally swaps `UnifiedSidebar` ↔ `AdminSidebar`. | **Closed** |
| **NAV-002** | `PublicNavbar` had duplicate `id: 'anudaan'` entries causing 22 React key errors and dual active borders. | Unique IDs/keys, zero console warnings, single active tab highlight. | `PublicNavbar.tsx:21-29` separates `{ id: 'rig-veda', hash: '#rig-veda' }` from `{ id: 'anudaan', hash: '#anudaan' }`. | Consolidated Playwright sweep on `/` and `/modules/yajur-veda/anudaan`: active tabs `["2. अनुदानLive"]` only; `consoleErrorsCount: 0`. | None. | **Closed** |
| **NAV-003** | `PhdAssistantPage` (`673px`) & mobile `SamaVeda` (`188px`/`304px`) scrolled past header on mount. | Initial load starts at top (`scrollY: 0`) on desktop & mobile (`360px`/`390px`/`768px`). | Guarded mount auto-scroll in `PhdAssistantPage.tsx` and `SamaVedaDashboardPage.tsx` (P2-B). | Consolidated Playwright sweep: `/phd-admission` (`1440px`) `scrollY: 0`; `/modules/sama-veda` (`360px`) `scrollY: 0`. | None. | **Closed** |
| **NAV-004** | `AuthenticatedRoute` forced guests to `/authority/login` & auth guards dropped `state.from`. | Context-appropriate login portal + full `state.from` (`pathname+search+hash`) + role validation before restore. | `personaRouting.ts:276-447` (`formatLocationFrom`, `getSharedAuthLoginPath`, `isDestinationAllowedForAuth`); `AuthenticatedRoute.tsx:24-33`, `ApplicantRoute.tsx:25`, `ManagerRoute.tsx:27`, `AuthorityScopedRoute.tsx:96`, `AdminRoute.tsx:27`, `VcRoute.tsx:35`, login `vyasa_clear_redirect` checks (`ApplicantLoginPage.tsx:54`, `AuthorityLoginPage.tsx`). | P2-D2 & P2-D3 Playwright: `/atharva-veda/submit?cat=1#form` → `/applicant/login` with `state.from`; `/atharva-veda/manager/queue?sort=sla#top` & `/admin/vc?tab=audit#sec` → `/authority/login` with full `state.from`. | Minor parity note: `VcRoute.tsx:43` still redirects unauthorized authenticated non-VCs to `/dashboard` rather than showing an Access Denied card. | **Closed** |
| **NAV-005** | Hardcoded breadcrumbs (`ApplicantGrievanceDetailPage`, `NivaranEFilesPage`, `CommitteesListPage`, `MyStudentRecordPage`) trapped Authorities in Access Denied. | Role-safe breadcrumbs returning each persona to an accessible Nivaran/dashboard route. | `personaRouting.ts:218-253, 453-469`; pages resolve destination via `getNivaranDestination` / `getRoleDashboardDestination` (P2-C). | Consolidated Playwright sweep: `manager` on `/atharva-veda/grievance/GRV-1` clicked `"Back to List"` → `/atharva-veda/manager/queue`. | E-Files / Committees breadcrumbs inspected in P2-C; live backend ticket workflows pending credentials. | **Closed** |
| **NAV-006** | Conflicting `getRoleDashboardDestination` helpers, dead `/applicant/dashboard`, generic Authority self-loop, internal legacy URLs. | Single source of truth in `personaRouting.ts`, dead route removed, no self-loops. | `personaRouting.ts:177-271` consolidated & re-exported (`PageHeader.tsx:7`, `navigation.ts`). Generic Authority resolves cleanly to `/dashboard`. | Consolidated Playwright: `genericAuthority` on `/dashboard` stays on `/dashboard` without `/authority` loop. | **`AUD-P2-02`:** `personaRouting.ts:76` puts `anudaan:config:manage` in `isAnudaanFinanceOrAdmin`, resolving dashboard/Authority Cases to `/admin/anudaan` (denied without `anudaan:finance:manage`). | **Partially Closed** |
| **NAV-007** | `onSelectTab={() => navigate('/')}` dropped footer & cross-route Landing hash/tab intents. | Subpage footer tabs and cross-route `#hash` links preserve destination and scroll target into view. | `OutletLayouts.tsx:54-88` (`usePublicTabNavigation`) passes `/?tab=...` or `/#section`; `App.tsx:106-148` (`EcosystemHome` reads `urlTab` and `location.hash` with `60ms` timeout). | Consolidated Playwright: footer `"System Diagnostics"` on `/phd-admission` landed at `/?tab=system`. **HOWEVER**, clicking `"The Vision"` on `/modules/yajur-veda/anudaan` landed at `/#vision` with `scrollY: 25` (`visionTop: 960.41px`) even at `900ms`. | **`AUD-P2-01`:** Cross-route `/#vision` hash scroll stalls at `25px` (triggered by duplicate `navigate('/#vision')` in `PublicNavbar.tsx:336, 340` + `60ms` smooth timer on mount). | **Partially Closed** |
| **NAV-008** | `"Guidelines & Help"` ejected users to public `MainLayout`; `"Settings"` duplicated `"My Profile"`. | Authenticated `/phd-admission` keeps `WorkspaceShell`; no duplicate `/profile` link. | `/phd-admission` sits inside `PersistentWorkspaceOrGuestOutlet` (`App.tsx:348-356`); `UnifiedSidebar.tsx:930` renders `Settings` only when `onSelectSettings \|\| hasSettingsCallback` is true. | P2-D2 Playwright: `Notifications` → `Guidelines & Help` → `/phd-admission` keeps `sameShell: true`, `shellCount: 1`. | `config/navigation.ts:585` (`getUtilitiesNavItems` helper) still lists `'settings'` if called externally. | **Closed** |
| **NAV-009** | `WorkspaceShell` `.vyasa-workspace-canvas` never reset `scrollTop` on route transitions. | Reset `canvas.scrollTop = 0` on pathname change, preserve query-only state, scroll `#hash` inside canvas. | `WorkspaceShell.tsx:43-77` attaches `canvasRef` and resets/scrolls cleanly. | P2-D2 Playwright: scrolled `/dashboard` (`scrollTop: 276`) → navigated to `/atharva-veda/my-grievances` → `scrollTop: 0`. | None. | **Closed** |
| **NAV-010** | `UnifiedSidebar` prefix collisions, missing `/atharva-veda/workspace` highlight in `PublicNavbar`, `/admin/anudaan` crossover. | Exact matching for base overview paths, `/atharva-veda/workspace` recognized cleanly. | `UnifiedSidebar.tsx:438-485` (`exactMatchPaths`); `PublicNavbar.tsx:81` checks `/atharva-veda/workspace` (note `NivaranWorkspacePage.tsx:18` immediately redirects unauthenticated guests to `/applicant/login`). | P2-D2 Playwright + P2-C inspection confirmed exact matching on `/modules/yajur-veda/anudaan` subroutes and clean transition into `/admin/anudaan`. | `/atharva-veda/workspace` redirects unauthenticated guests immediately to `/applicant/login` (`auth.isLoading` guard is the only window on that URL as guest). | **Closed** |
| **NAV-011** | `AdminSidebar` duplicate `Overview`/`System Settings`, duplicate Authorities links, missing `/admin/anudaan/config`, loading shell flash, `<span onClick>` Knowledge breadcrumbs. | Deduplicated nav, segment-safe matching, `/admin/anudaan/config` link, semantic Knowledge breadcrumbs, `>= 44×44px` mobile toggle, no loading shell teardown. | `AdminSidebar.tsx:28-52, 140-415, 695-740, 968`; `AdminOutletLayout` keeps `AdminShell` mounted during `AdminDashboardPage` load; `KnowledgeBreadcrumb.tsx` + 5 Knowledge pages. | P2-D3 & P2-D4 Playwright: 13 matching cases (`1` active item each), 5 Knowledge breadcrumbs activated via `Tab`+`Enter`, `44px` mobile toggle at `360px`/`390px`/`768px`, `consoleErrorsCount: 0`. | Mocked API; `AUD-P2-03` (`NAV` informational): non-breadcrumb card `<h2>` links on `ApprovalQueuePage:163`/`FailedProcessingPage:138`/`ProcessingQueuePage:116` still exist alongside dedicated `"Inspect Chunks"`/`"View Details"` buttons. | **Closed** |
| **NAV-012** | `PublicNavbar` mobile toggle (`36×32px`) & drawer items (`38–41px`) lacked `44×44px` targets, backdrop, & focus management. | `>= 44×44px` controls, backdrop, Escape close, focus transfer/trap & restore. | `PublicNavbar.tsx:117-270, 578-680` & `PublicNavbar.css`. | Consolidated Playwright at `360×800`: `.vyasa-mobile-toggle` measured `44×44px`; P2-B verified drawer focus & backdrop. | `360px` & `390px` drawer open/trap also verified structurally in P2-B. | **Closed** |
| **NAV-013** | `VedicInvocation` blocked cold loads for `7.55s` without skip. | Fast entry on subroutes, non-trapping skip & Escape controls. | `VedicInvocationWrapper.tsx:41-46` bypasses subroutes when `!isLoading`; `VedicInvocation.tsx:103, 125-141, 218-230` lowers `minDuration` to `500ms` (`200ms` reduced motion) and renders `"Skip Intro"` + `Escape` + click dismiss. | Consolidated Playwright cold `/phd-admission`: `invocationCount: 0`. | First visit to `/` still plays ~`500ms + 750ms` unless skipped. | **Closed** |
| **NAV-014** | `StudentMasterRecordDetailPage` error handler called unsafe `navigate(-1)`. | Direct-entry deep links recover to canonical `/atharva-veda/student-records`. | `StudentMasterRecordDetailPage.tsx:105` calls `safeNavigateBack(navigate, backFallbackPath)` (`personaRouting.ts:475-488`). | Consolidated Playwright fresh-tab `/atharva-veda/student-records/BAD-ID`: clicking `"← Go Back"` navigated to `/atharva-veda/student-records`. | None. | **Closed** |
| **NAV-015** | Credential-gated multi-role runtime verification pending. | Verified end-to-end across seeded roles against live backend. | Extensive mocked Playwright verification completed for P2-D1..P2-D4 + consolidated audit across 9 personas. | Build passed (`355` modules, `812ms`); all mocked Playwright suites passed with `consoleErrorsCount: 0`. | **Live PostgreSQL/FastAPI credentialed E2E verification has not yet been executed.** | **Partially Closed** *(Pending Live Credentials)* |

---

## 3. Original Phase Acceptance Matrix

| Phase | Scope | Implementation | Verification | Final assessment |
|---|---|---|---|---|
| **P2-A** | Role routing and login (`NAV-004`, `NAV-006`) | Completed: consolidated `personaRouting.ts`, added `state.from` + portal selection to guards, fixed `vyasa_clear_redirect` handling. | Code inspection + P2-D2/P2-D3 mocked Playwright guard/redirect checks passed. **1 gap found (`AUD-P2-02`)** for permission-only `anudaan:config:manage`. | **Conditionally Accepted** |
| **P2-B** | Public navigation (`NAV-002`, `NAV-003`, `NAV-007`, `NAV-010`, `NAV-012`, `NAV-013`) | Completed: deduplicated `PublicNavbar`, guarded auto-scroll, added `VedicInvocation` bypass/skip & mobile drawer a11y, added `?tab=`/hash support. | Live Playwright passed `NAV-002`/`003`/`012`/`013` & footer `?tab=system`, **but exposed `NAV-007` cross-route `/#vision` scroll stall (`AUD-P2-01`: `scrollY: 25`)**. | **Conditionally Accepted** *(Follow-up on `AUD-P2-01`)* |
| **P2-C** | Breadcrumbs and navigation (`NAV-005`, `NAV-008`, `NAV-010`, `NAV-014`) | Completed: role-safe Nivaran breadcrumbs, `exactMatchPaths`, `safeNavigateBack`, removed duplicate Settings link in `UnifiedSidebar`. | Code inspection + consolidated Playwright checks for `GRV-1` Manager return and `BAD-ID` safe back recovery passed. | **Accepted** *(Mocked)* |
| **P2-D1** | Shell foundation (`ShellContext`, `OutletLayouts`, canvas scroll reset `NAV-009`) | Completed: `ShellContext.tsx`, `OutletLayouts.tsx`, transparent pass-through in `WorkspaceShell`/`AdminShell`/`ApplicantLayout`/`VyasaPortalLayout`, `canvasRef` scroll reset. | Code inspection + `build:frontend` + Playwright scroll reset (`276 -> 0`) passed. | **Accepted** *(Mocked)* |
| **P2-D2** | Workspace migration (`PublicOutletLayout`, `DualModeOutletLayout`, `PersistentWorkspaceOrGuestOutlet`) | Completed cleanly in `App.tsx` + `OutletLayouts.tsx` preserving all role guards and portal logins. | Build + full Applicant & VC Playwright lifecycle tours (`shellCount: 1`, `wsCloses: 0`, `notifications/summary delta: 0`) passed. | **Accepted** *(Mocked)* |
| **P2-D3** | Admin migration (`AdminOutletLayout`, all 29 `/admin*` routes + `/admin/audit-logs`) | Completed cleanly in `App.tsx` + auth-aware `AdminOutletLayout` (zero unauthenticated shell flash). | Build + 28-route `super_admin` tour + loading/error states + role/permission checks + Add Authority callback + Logout passed. | **Accepted** *(Mocked)* |
| **P2-D4** | `AdminSidebar` hygiene (`NAV-011`) + Knowledge Centre breadcrumbs | Completed cleanly: deduplication, `/admin/anudaan/config`, segment matching, `44×44px` mobile toggle, shared `KnowledgeBreadcrumb.tsx`. | Build (`812ms`) + 13 matching cases + `Tab`/`Enter` breadcrumbs + `360px`/`390px`/`768px` drawer checks passed (`consoleErrorsCount: 0`). | **Accepted** *(Mocked)* |

---

## 4. Public / Workspace / Admin Architecture Audit

1. **One Appropriate Shell Per Route (Verified):**
   - **Public (`/` + Auth):** `/` (`EcosystemHome` → `MainLayout` + `PublicNavbar` + `Footer`); `/applicant/login`, `/applicant/register`, `/authority/login` (`PublicOutletLayout` → `MainLayout`).
   - **Dual-Mode (`/phd-admission`, `/verify/*`, `/modules/*`, `/atharva-veda/workspace`):** Wrapped inside `<PersistentWorkspaceOrGuestOutlet />`: unauthenticated visitors hit guest `PublicShell` / `MainLayout` (`wsCount: 0`, `footerCount: 1`), while authenticated users stay inside the single persistent outer `<WorkspaceShell>` (`shellCount: 1`).
   - **Workspace (`/dashboard`, `/profile`, `/notifications`, `/directives`, `/vc/directives`, `/atharva-veda/*`):** Wrapped inside `<PersistentWorkspaceOrGuestOutlet />` with per-route role guards intact inside `<Outlet />`.
   - **Admin (`/admin`, `/admin/*`):** Wrapped inside `<AdminOutletLayout />`, which mounts `<AdminShell>` ONLY when `isAuthenticated === true` (`guestShellCount: 0` pre-redirect).
2. **Zero Nested / Duplicate Shells:** Both `WorkspaceShell.tsx:79-81` (`isInsideWorkspaceShell`) and `AdminShell.tsx:34-36` (`isInsideAdminShell`) render `<>{children}</>` cleanly when nested; Playwright measured `shellCount: 1`, `adminShellCount: 1`, `adminSidebarCount: 1`, `adminInnerCount: 1` everywhere.
3. **DOM Identity, Callbacks, WebSockets & Polling:**
   - `ShellPresenceProvider` delegates inner registrations (`onOpenHelp`, `onSelectHelp`, `onSelectProfile`, `onSelectSettings`, `onAddAuthority`) to the outer provider via `useRegisterShellCallbacks` (`ownerRef` symbol cleanup prevents leaks when leaving e.g. `AuthoritiesPage` → `/admin`).
   - Navigating across 7 VC workspace/dual-mode routes and 28 Admin routes kept `wsOpensDelta: 0`, `wsClosesDelta: 0`, and `notifications/summary delta: 0` (barring explicit `NotificationCenterPage` mount fetches at `/notifications`).
4. **Canvas Scroll Reset (`NAV-009`):** Verified `WorkspaceShell.tsx:43-77` resets `.vyasa-workspace-canvas` `scrollTop` from `276` to `0` on pathname transitions cleanly without altering window scroll.

---

## 5. Authorization & Permission Matrix (Source + Runtime Audit)

| Role / Category | Allowed Destinations | Denied Destinations & Guard Mechanism | Login Redirect Portal & Behavior | Verified Evidence |
|---|---|---|---|---|
| **Guest** | `/`, `/phd-admission`, `/modules/*`, `/verify/*`, Auth pages | Workspace → `/applicant/login` or `/authority/login` (`AuthenticatedRoute` via `getSharedAuthLoginPath`); Scoped Authorites & `/admin/*` → `/authority/login` (`state.from` preserved, `0` AdminShell flash). | Portal-appropriate + `state.from` (`pathname+search+hash`). | P2-D2/D3 Playwright (`mgrFrom`, `appFrom`, `legacyFrom`, `guestFrom`, `guestShellCount: 0`). |
| **`super_admin`** | Full Workspace + `/admin` + `/admin/vc` + `/admin/atharva/*` + `/admin/sama/*` + `/admin/anudaan/*` + `/admin/knowledge-centre/*` | Applicant-only routes (`/atharva-veda/submit`, `/my-grievances`, `/student-records/me` require `isApplicant`); `/vc/directives` (`VcRoute` redirects to `/dashboard`). | `/authority/login` → `/admin` default (`getLoginDefaultDestination`). | P2-D3/D4 Playwright 28-route Admin tour + Backend `dependencies.py:262` bypasses permission checks for `super_admin`. |
| **`administrator`** | `/admin`, `/admin/atharva/*`, `/admin/sama/*`, `/admin/anudaan/*`, Workspace | `/admin/vc` & `/admin/knowledge-centre/*` pass `<AdminRoute allowedRoles={['super_admin']}>` ONLY because **`AdminRoute.tsx:39-41` unconditionally grants `userRoles.includes('administrator')`**! **`AUD-P2-04`:** Inspect `AdminRoute.tsx:40` vs `App.tsx:799, 987`: declaring `allowedRoles={['super_admin']}` on `/admin/vc` and `/admin/knowledge-centre*` does NOT block `administrator` in frontend `AdminRoute` because line 40 short-circuits `userRoles.includes('administrator')` before checking `effectiveAllowedRoles`! Backend (`seed_service.py:143`) omits `vc:accounts:manage` for `administrator`, so backend API still enforces, creating a frontend/backend guard discrepancy. | `/authority/login` → `/admin`. | Direct code verification (`AdminRoute.tsx:37-43` vs `App.tsx:799, 990` vs `seed_service.py:140-145`). |
| **`vice_chancellor`** | `/dashboard`, `/vc/directives`, `/atharva-veda/dean/{dashboard,reports}`, `/atharva-veda/{committees,applicants,e-files,student-records}` | `/atharva-veda/dean/cases` (`allowedRoles={['DEAN']}`), Admin routes (`AdminRoute`), Applicant-only routes (`ApplicantRoute`). | `/authority/login` → `/dashboard`. | P2-D2 VC Playwright tour + `AuthorityScopedRoute.tsx:101-125` + `VcRoute.tsx:39-44`. |
| **`dean`** | `/dashboard`, `/atharva-veda/dean/{dashboard,reports,cases}`, shared Authority routes | `/vc/directives` (`VcRoute`), Assistant/Associate/Manager queues (`AuthorityScopedRoute`/`ManagerRoute`), Admin routes. | `/authority/login` → `/dashboard`. | Source inspection (`App.tsx:457-479`, `AuthorityScopedRoute.tsx`). |
| **`manager`** | `/dashboard`, `/atharva-veda/manager/{queue,review/:id,closure-queue}`, shared Authority routes | Applicant routes (`ApplicantRoute` Access Denied confirmed live on `/my-grievances`), Assistant/Associate/Dean routes. | `/authority/login` → `/dashboard`. | P2-D2 + consolidated Playwright (`managerSafeReturnFromDetail`). |
| **`assistant_dean`** | `/dashboard`, `/atharva-veda/assistant-dean/*`, shared Authority routes | Associate Dean queue (`AuthorityScopedRoute` Access Denied confirmed live), Manager/Dean/Admin routes. | `/authority/login` → `/dashboard`. | P2-D2 Playwright (`asst_dean_blocked_assoc_dean_inside_shell`). |
| **`associate_dean`** | `/dashboard`, `/atharva-veda/associate-dean/*`, shared Authority routes | Assistant Dean / Manager / Dean / Admin routes. | `/authority/login` → `/dashboard`. | Source inspection (`App.tsx:425-456`, `AuthorityScopedRoute.tsx`). |
| **`applicant`** | `/dashboard`, `/atharva-veda/{submit,my-grievances,grievance/:id,e-files,student-records/me}`, `/phd-admission`, `/modules/*` | Rejected at `AuthorityLoginPage`, denied on Authority/Manager/Admin routes (`AdminRoute` verified live at `/admin`). | `/applicant/login` → `/dashboard`. | P2-D2 + P2-D3 Playwright (`applicant` tour + `/admin` denial). |
| **`sama_content_admin`** | `/admin/sama/*` including `/admin/sama/import`, Workspace | Denied at `/admin/vc` (`AdminRoute` Access Denied confirmed live inside persistent `AdminShell`). | `/authority/login` → `/admin/sama`. | P2-D3 Playwright (`samaAdmin` tour & denial). |
| **`sama_content_editor`** | `/admin/sama` .. `/admin/sama/spotlights` | Denied at `/admin/sama/import` (`allowedRoles` excludes editor) & non-Sama Admin routes *(Wait: `isDestinationAllowedForAuth` in `personaRouting.ts:323-325` returns `r.isSamaAdmin` which `L82` sets `true` for `sama_content_editor`, matching sidebar; `AdminRoute` enforces `/import` strictly)*. | `/authority/login` → `/admin/sama`. | Source + unit test inspection (`unifiedPortalAndAnveshanArchitecture.test.tsx:304-341`). |
| **`anudaan_admin`** | All `/admin/anudaan/*` (`sanctions`, `felicitations`, `gallery`, `config`), Workspace | Non-Anudaan Admin routes (unless also granted admin role). | `/authority/login` → `/admin/anudaan`. | Source (`seed_service.py:163-170`, `App.tsx:940-984`). |
| **`anudaan_finance_officer`** | `/admin/anudaan`, `/admin/anudaan/felicitations` (`anudaan:finance:manage`) | Denied at `/admin/anudaan/gallery` and `/admin/anudaan/config`. | `/authority/login` → `/admin/anudaan`. | Source (`App.tsx:940-984`, `seed_service.py:171-176`). |
| **`anudaan_gallery_editor`** | `/admin/anudaan/gallery` (`anudaan:gallery:edit`) | Denied at `/admin/anudaan` (`Required permission: anudaan:finance:manage` verified live in P2-D3). | `/authority/login` → `/admin/anudaan/gallery`. | P2-D3 Playwright (`anudaanGallery` role check). |

---

## 6. Special Mandatory Investigation: `/admin/anudaan/config`

An independent trace across all 4 authorization layers + live Playwright execution for user `{ roles: ['authority'], permissions: ['anudaan:config:manage'] }` established the exact runtime behavior:

1. **`App.tsx:969-979`:**
   ```tsx
   <AdminRoute
     allowedRoles={['super_admin', 'administrator', 'anudaan_admin']}
     requiredPermission="anudaan:config:manage"
   >
     <AnudaanConfigPage />
   </AdminRoute>
   ```
2. **`AdminRoute.tsx:37-43` (Frontend Guard Evaluation):**
   `isAuthorized` combines `allowedRoles` **OR (`||`)** `requiredPermission`:
   `(Boolean(allowedRoles && allowedRoles.length > 0) && userRoles.some(...)) || (Boolean(requiredPermission) && userPermissions.includes(requiredPermission.toLowerCase()))`.
3. **Backend Alignment (`backend/app/admin/anudaan_admin_router.py:1062` + `backend/app/api/dependencies.py:253-268`):**
   The backend `/admin/anudaan/config` endpoint uses `Depends(require_permission("anudaan:config:manage"))`, which authorizes purely on holding the `"anudaan:config:manage"` permission (or `"super_admin"`), **without requiring `anudaan_admin` role membership**.
4. **`AdminSidebar.tsx:126-128`:**
   `isAnudaanConfig = isAnudaanAdmin || userPermissions.includes('anudaan:config:manage')` matches `AdminRoute`'s `||` semantics cleanly.
5. **Live Playwright Proof (`anudaanConfigPermissionOnly`):**
   - Navigating directly to `/admin/anudaan/config`: **Allowed** (`hasAccessDenied: false`, `hasConfigUi: true`), sidebar displayed `Showcase Configuration (/admin/anudaan/config)`.
   - Navigating to `/admin`: **Correctly Denied** (`hasAccessDenied: true`, since `/admin` has no `requiredPermission`).
6. **Conclusion & Discovered Bug (`AUD-P2-02`):**
   Sidebar visibility and `/admin/anudaan/config` route access are **consistent** with the backend permission model (the permission-only user *can* access `/admin/anudaan/config` cleanly). **However**, in `frontend/src/utils/personaRouting.ts:72-76, 203`, `userPerms.includes('anudaan:config:manage')` is grouped under `isAnudaanFinanceOrAdmin`, causing `getRoleDashboardDestination` and `UnifiedSidebar` `"Authority Cases"` (`/admin/anudaan`) to link that user to `/admin/anudaan` (verified live in `dashboardAdminLinks: [{ label: "Authority Cases", href: "/admin/anudaan" }]`), where they hit `AdminRoute` Access Denied (`Required permission: anudaan:finance:manage`).

---

## 7. Accessibility Audit Summary

- **Phase 1 Drawer Parity (`UnifiedSidebar` & `AdminSidebar`):**
  - `UnifiedSidebar`: `44×44px` mobile toggle & close targets verified at `390px`/`768px`, `Escape` restores focus to `.vyasa-sidebar-mobile-toggle`.
  - `AdminSidebar`: P2-D4 upgraded `[aria-label="Toggle admin navigation menu"]` from `40px` to `44px` height (`160.52×44px`), preserved `44×44px` close button (`[aria-label="Close admin navigation menu"]`), `Shift+Tab`/`Tab` trap inside `[role="dialog"][aria-label="Admin Navigation Menu"]`, backdrop click close, and `Escape` focus restoration.
- **Public Navigation (`PublicNavbar`):**
  - `.vyasa-mobile-toggle` verified `44×44px` at `360px` viewport; backdrop (`data-testid="mobile-nav-backdrop"`), `Escape` close, and focus trap implemented (`PublicNavbar.tsx:578-623`).
- **Knowledge Centre Breadcrumbs (`NAV-011`):**
  - All 5 subpages (`ApprovalQueue`, `DocumentDetail`, `FailedProcessing`, `ProcessingQueue`, `UploadDocument`) render `<KnowledgeBreadcrumb />` (`<nav aria-label="Knowledge Centre breadcrumb">`, semantic `<Link>` controls, `aria-current="page"`), verified with `Tab` + `Enter` keyboard navigation in Playwright.
- **Responsive Overflow Check (`1440px`, `768px`, `390px`, `360px`):** Zero horizontal overflow (`scrollWidth <= innerWidth`) across every tested Public, Workspace, and Admin viewport, including `360×800` (`shellHeight: 800`, `overflow: false`).

---

## 8. Regression & Test Infrastructure Assessment

| Verification Layer | Status & Exact Result |
|---|---|
| **TypeScript & Production Vite Build** (`npm run --prefix "c:\Projects\VYASA" build:frontend`) | **Passed** (`exit code 0`, `355` modules transformed in `812ms`, zero TS or bundler errors). |
| **Playwright E2E Verification** (`phase2_p2d2_verify.mjs`, `phase2_p2d3_verify.mjs`, `phase2_p2d4_verify.mjs`, `phase2_consolidated_audit_verify.mjs`) | **Passed with Mocked Auth/API/WS** (`0` unexpected console/page errors across Applicant, VC, Manager, Generic Authority, Assistant Dean, Super Admin, Sama Admin, Anudaan Gallery Editor, Anudaan Config-only Officer, and Guest flows; covers direct URL reload, Back/Forward, legacy `/admin/audit-logs?action=UPDATE#top` & `/modules/atharva-veda/nivaran/grievance/GRV-1?tab=docs`, `44×44px` mobile drawers, breadcrumbs, and `360px` viewports; uncovered **`AUD-P2-01`** `/#vision` scroll stall). |
| **Vitest Unit/Integration Suite** (`ISS-028`) | **Blocked / Failing at Collection**. Executed live: `npm run --prefix "c:\Projects\VYASA" test:frontend -- --run src/admin/__tests__/anudaanAdminNavigationAndRouting.test.tsx`. Fails before any test executes with `TypeError: Cannot read properties of undefined (reading 'config')` at `describe(...)` (`L10:1`). Root cause environment mismatch in `frontend/package.json` + `frontend/vite.config.ts`: `vitest@5.0.2` running under `vite@8.3.0` + `@testing-library/jest-dom@7.0.1` (`globals: true`, `environment: 'jsdom'`, `setupFiles: './src/test/setup.ts'`). Remains unedited out-of-scope baseline. |
| **Live Backend / Staging Production Tests** | **Not Executed**. Zero live PostgreSQL/FastAPI credentialed API requests were performed. |

---

## 9. Live Backend Verification Gaps (`NAV-015`)

- Real JWT issuance, 2FA/TOTP setup transitions (`AuthorityLoginPage`), `VYASAWisdomModal` latency during actual `/auth/me` hydration, live `vcDirectiveService` WebSocket frames over TLS, real backend RBAC `403` enforcement (especially around `administrator` vs `super_admin` on `/admin/vc` and `/admin/knowledge-centre`), and live Knowledge Centre document download/vector passage payloads remain **unverified against a live backend server**.

---

## 10. Outstanding Issues & Recommended Resolutions

| Issue ID | Severity | Evidence & Root Cause | Recommended Fix (Post-Approval) |
|---|---|---|---|
| **`ISS-028`** *(Existing)* | **High** | `vitest@5.0.2` / `vite@8.3.0` / `jest-dom@7.0.1` global test collection crashes (`TypeError: Cannot read properties of undefined (reading 'config')`), blocking all unit regression checks (`unifiedDesignSystem.test.tsx`, `anudaanAdminNavigationAndRouting.test.tsx`, `DocumentDetailPage.test.tsx`, `phase2LayoutUnification.test.tsx`, `publicNavbar.test.tsx`, etc.). | Repair Vitest/Vite plugin & runner compatibility in a dedicated test-infrastructure task and run full unit suite. |
| **`AUD-P2-01`** *(New / `NAV-007`)* | **Medium** | Clicking `"The Vision"` (`PublicNavbar`) from `/modules/yajur-veda/anudaan` transitions to `/#vision` cleanly, yet `window.scrollY` stops at `25px` (`visionTop: 960.41px`) instead of scrolling to `#vision`. Triggered by double `navigate('/#vision')` (`PublicNavbar.tsx:336` `onSelectTab` + `L340` `navigate`) racing with `EcosystemHome`'s `60ms` `smooth` scroll effect on mount (`App.tsx:144`). | Avoid double `navigate('/#...')` in `PublicNavbar.handleSectionClick` when `onSelectTab` handles cross-route navigation, and schedule anchor scroll cleanly after layout settles (`requestAnimationFrame` + reliable offset scroll). |
| **`AUD-P2-02`** *(New / `NAV-006`)* | **Low–Medium** | `personaRouting.ts:76` includes `userPerms.includes('anudaan:config:manage')` inside `isAnudaanFinanceOrAdmin`, causing permission-only `anudaan:config:manage` users to resolve `getRoleDashboardDestination` / `UnifiedSidebar` `"Authority Cases"` to `/admin/anudaan` (denied at `AdminRoute`) rather than `/admin/anudaan/config`. | Split `isAnudaanConfigManager` from `isAnudaanFinanceOrAdmin` in `personaRouting.ts:72-79, 203` so config-only users resolve to `/admin/anudaan/config` (and exclude Anudaan-only admins from `"Authority Cases"` in `navigation.ts` or map appropriately). |
| **`AUD-P2-04`** *(Pre-existing / Security Hygiene)* | **Medium** | `AdminRoute.tsx:40` unconditionally grants `userRoles.includes('administrator')` access regardless of `allowedRoles={['super_admin']}` on `/admin/vc` (`App.tsx:799`) and `/admin/knowledge-centre*` (`App.tsx:990`), even though `seed_service.py:143` denies `administrator` `vc:accounts:manage`. | Enforce `allowedRoles` strictly when explicitly passed (`effectiveAllowedRoles.includes('administrator')` instead of unconditional `administrator` bypass in `AdminRoute.tsx:40`). |
| **`NAV-015`** *(Existing)* | **Medium** | No live PostgreSQL/FastAPI credentialed E2E execution performed in this workspace. | Execute authenticated Playwright smoke tour against seeded staging environment. |
| **`AUD-P2-03`** *(Minor / Informational)* | **Low** | `VcRoute.tsx:43` silently redirects authenticated non-VCs to `/dashboard` unlike other guards' Access Denied cards; `ApprovalQueuePage:163`/`FailedProcessingPage:138`/`ProcessingQueuePage:116` still have clickable `<h2>` titles alongside accessible `<Button>` actions (`Inspect Chunks`/`View Details`). | Align optional Access Denied UI on `VcRoute` and promote card titles to native links if desired. |

---

## 11. Final Audit Recommendation

### **Verdict: Phase 2 Conditionally Accepted**

- **Accepted Strengths:**
  - Unified persistent `<Outlet />` shell architecture cleanly eliminates desktop/mobile shell teardown (`count === 1`), preserves WebSocket & notification lifecycle, resets canvas `scrollTop`, and preserves all Role Guards and deep-link `state.from` destinations.
  - `tsc -b && vite build` passes (`355` modules, `812ms`), `AdminSidebar` navigation is clean and free of duplicates (`NAV-011`), Knowledge Centre breadcrumbs are semantic `<nav>`/`<Link>` controls, and zero horizontal overflow occurs at `1440px`, `768px`, `390px`, and `360px`.
- **Conditions for Unconditional Sign-Off:**
  1. Resolve **`AUD-P2-01`** (`NAV-007` cross-route `/#vision` landing hash scroll stall) and **`AUD-P2-02`** (`personaRouting.ts` config-only Anudaan destination).
  2. Resolve **`ISS-028`** (Vitest runner failure) and execute the existing React unit test suite.
  3. Complete live backend credentialed E2E verification (`NAV-015`) against seeded accounts (and optionally tighten `AUD-P2-04` `AdminRoute` `administrator` bypass on `super_admin`-only routes).

**Audit Complete — Stopped Pending Review and Authorization.** No files outside this audit deliverable were created or modified.
