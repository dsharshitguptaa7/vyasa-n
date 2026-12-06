# VYASAⁿ — Phase 2: Navigation & Transition Continuity Implementation Plan

**Date:** 2026-12-03  
**Prerequisite Audit:** [phase-2-navigation-audit.md](file:///c:/Projects/VYASA/docs/optimization/phase-2-navigation-audit.md)  
**Scope Discipline:** Addresses navigation continuity, persistent shell architecture, role-safe routing, breadcrumb/scroll consistency, and auth deep-link preservation only. Preserves all Phase 1 fixes (`ISS-001`–`004`, `ISS-007`, `DEF-P1-01`, `DEF-P1-02`) and explicitly excludes Phase 3 design-system restyling, Phase 4 responsive redesign, and Phase 5 lazy-splitting refactors.

---

## 1. Proposed Incremental Navigation Architecture

1. **Persistent Layout `<Outlet />` Groups (`App.tsx`):**
   - Replace per-page wrapper instantiations with persistent React Router v6 parent `<Route element={...}><Outlet /></Route>` shells:
     - **Workspace Outlet (`WorkspaceShell` + `UnifiedSidebar`):** Covers `/dashboard`, `/profile`, `/notifications`, `/directives`, `/vc/directives`, and all `/atharva-veda/*` authenticated desks/dossiers (`submit`, `my-grievances`, `grievance/:id`, `manager/*`, `assistant-dean/*`, `associate-dean/*`, `dean/*`, `e-files`, `student-records*`, `committees*`, `applicants*`).
     - **Admin Outlet (`AdminShell` + `AdminSidebar`):** Covers `/admin` and all `/admin/*` subroutes (`/admin/vc`, `/admin/atharva/*`, `/admin/sama/*`, `/admin/anudaan/*`, `/admin/knowledge-centre/*`). `AdminDashboardPage` keeps `<LoadingState />` *inside* the persistent `AdminLayout` slot so `AdminSidebar` never flashes out.
     - **Dual-Mode Pillar Outlet (`PublicShell`):** Covers `/phd-admission`, `/modules/rig-veda`, `/modules/yajur-veda*`, `/modules/sama-veda*`, and `/atharva-veda/workspace` so unauthenticated users see `PublicNavbar` + `Footer`, while authenticated users seamlessly share the `WorkspaceShell` + `UnifiedSidebar` layout.
   - Derive active sidebar highlights (`activeItem` / `activeTab`) from `useLocation().pathname` inside `UnifiedSidebar` and `AdminSidebar` (rather than passing props per sibling route), eliminating unmounts between `/dashboard`, `/notifications`, `/atharva-veda/*`, and `/modules/*`.
   - Maintain a single `<main ref={canvasRef} className="vyasa-workspace-canvas">` scroll reset effect (`scrollTop = 0`) on `location.pathname` transitions (plus window scroll reset on `MainLayout`/`PublicShell` route switches without hash).

2. **Single Source of Truth for Role & Module Routing (`frontend/src/utils/personaRouting.ts`):**
   - Consolidate `getDashboardHome(auth)` and `getNivaranHome(auth)` (fixing `/applicant/dashboard` -> `/dashboard`, generic Authority self-loop, and role priority order across Applicant, Manager, Assistant Dean, Associate Dean, Dean, Vice Chancellor, Super Admin/Admin, and scoped CMS/Anudaan admins).
   - Have `frontend/src/config/navigation.ts` and `frontend/src/components/common/PageHeader.tsx` consume `personaRouting.ts` exclusively instead of maintaining divergent copies.
   - Migrate internal `navigate(...)` calls across `VyasaDashboardPage.tsx`, `MyStudentRecordPage.tsx`, `NivaranEFilesPage.tsx`, `CommitteesListPage.tsx`, and `ApplicantGrievanceDetailPage.tsx` off legacy `/modules/atharva-veda/nivaran/*` aliases onto canonical role-safe `/atharva-veda/*` destinations, while keeping the legacy `<Route>` `<Navigate>` redirects intact in `App.tsx` for external bookmarks.

3. **Role-Safe Breadcrumbs & Standardized `PageHeader`:**
   - Replace hardcoded single-role `"निवारण Dashboard"` / `"Back to List"` targets in `ApplicantGrievanceDetailPage.tsx`, `NivaranEFilesPage.tsx`, `CommitteesListPage.tsx`, `AssistantDeanDashboardPage.tsx`, `AssociateDeanDashboardPage.tsx`, `ManagerGrievanceReviewPage.tsx`, and `MyStudentRecordPage.tsx` with role-resolved destinations (`getNivaranDestination(auth)` and `getDashboardHome(auth)`).
   - Provide safe fallback navigation instead of blind `navigate(-1)` on `StudentMasterRecordDetailPage.tsx` (`window.history.state?.idx > 0 ? navigate(-1) : navigate('/atharva-veda/student-records')`).
   - Convert Knowledge Centre non-semantic `<span onClick>` breadcrumbs into semantic `<button>` / `<PageHeader>` controls.

4. **Consistent Public & Cross-Boundary Navigation:**
   - Fix `PublicNavbar.tsx`: resolve duplicate `id: 'anudaan'` (`PUBLIC_SECTIONS` L25–26), register `/atharva-veda/workspace` in active tab detection, give `"4. निवारण"` consistent guest behavior (route guests to `/atharva-veda/workspace` or an explicit workspace overview rather than abruptly jumping to `/applicant/login`), upgrade `.vyasa-mobile-toggle` and mobile drawer links to `>= 44px` with backdrop & focus restoration, and implement hash-scroll handling on landing mount in `EcosystemHome`.
   - Give `/system` (`SystemBoundaryView`), `/applicant`, and `/governance` direct subroute support or `?tab=` hydration so footer links work from `/phd-admission` and every subpage.
   - Disable unrequested initial-mount `scrollIntoView()` in `PhdAssistantPage.tsx` and mobile `SamaVedaDashboardPage.tsx`.
   - Optimize `VedicInvocation` so cold-boot splash dismisses promptly once `isAppReady` resolves (or bypasses deep utility routes `/phd-admission`, `/verify/:token`, `/atharva-veda/grievance/:id`) and exposes an explicit keyboard/button skip affordance.

5. **Deep-Link Preserving Authentication Redirects:**
   - Update `AuthenticatedRoute`, `ApplicantRoute`, `AdminRoute`, `AuthorityScopedRoute`, and `ManagerRoute` to match `VcRoute` by passing `state={{ from: location }}` (preserving `pathname + search + hash`).
   - Direct `AuthenticatedRoute` away from hardcoded `/login -> /authority/login` for shared applicant/authority links (or offer a clear dual-portal switch when redirected from shared paths like `/atharva-veda/grievance/:id`, `/dashboard`, `/profile`, `/notifications`).
   - Align `AdminSidebar.handleLogout` order and `vyasa_clear_redirect` handling with `UnifiedSidebar.handleLogout`, and align post-login admin default (`isSuperAdmin && !from` -> `/admin`, non-admin -> `/dashboard`).

---

## 2. Prioritized Implementation Phases

| Sub-Phase | Focus Area | Issues Addressed | Risk Level |
|---|---|---|---|
| **P2-A: Routing Truth & Auth Redirect Safety** | Unify `personaRouting.ts`, preserve `state={{ from: location }}` in all guards, fix `AuthenticatedRoute` / `AuthorityLoginPage` redirect handling & `AdminSidebar` logout order. | `NAV-004`, `NAV-006`, `NAV-014` | Low–Medium |
| **P2-B: Public Navigation & Cold-Boot Entry Fixes** | Deduplicate `PUBLIC_SECTIONS` `'anudaan'` key, recognize `/atharva-veda/workspace`, stop mount auto-scroll in `PhdAssistantPage` & `SamaVedaDashboardPage`, fix footer `onSelectTab` / `/` hash scrolling, upgrade `PublicNavbar` mobile targets/focus, refine `VedicInvocation` blocking. | `NAV-002`, `NAV-003`, `NAV-007`, `NAV-012`, `NAV-013` | Low |
| **P2-C: Role-Safe Breadcrumbs & Internal Canonical Links** | Fix `ApplicantGrievanceDetailPage`, `NivaranEFilesPage`, `CommitteesListPage`, `MyStudentRecordPage`, `VyasaDashboardPage` links, Knowledge Centre semantic breadcrumbs, and `UnifiedSidebar` prefix exactness + `/phd-admission` `PublicShell` wrap. | `NAV-005`, `NAV-008`, `NAV-010`, `NAV-011` (part) | Medium |
| **P2-D: Persistent `<Outlet />` Shell Topology & Scroll Reset** | Introduce router `<Outlet />` layout routes for `WorkspaceShell`, `AdminShell`, and `PublicShell`, route-driven sidebar active tabs, canvas scroll-to-top reset, and keep `AdminDashboardPage` `<LoadingState />` inside `AdminLayout`. | `NAV-001`, `NAV-009`, `NAV-011` | Medium–High |
| **P2-E: Admin Sidebar Hygiene & Cross-Portal polish** | Clean duplicate `/admin` Settings/Authorities links in `AdminSidebar.tsx`, add missing `/admin/anudaan/config`, verify live authenticated & mobile `/admin` (`DEF-P1-03`) once credentials are provided. | `NAV-011`, `NAV-015` | Low |

---

## 3. Exact Files and Components Likely to Change

### Routing, Guards & Auth Entry
- `frontend/src/utils/personaRouting.ts`
- `frontend/src/config/navigation.ts`
- `frontend/src/components/auth/AuthenticatedRoute.tsx`
- `frontend/src/components/auth/ApplicantRoute.tsx`
- `frontend/src/components/auth/AdminRoute.tsx`
- `frontend/src/components/auth/AuthorityScopedRoute.tsx`
- `frontend/src/components/auth/ManagerRoute.tsx`
- `frontend/src/components/auth/VcRoute.tsx` *(standardize unauthorized notice vs redirect policy)*
- `frontend/src/components/auth/AuthorityRoute.tsx`
- `frontend/src/features/auth/AuthorityLoginPage.tsx`
- `frontend/src/features/auth/ApplicantLoginPage.tsx`

### Core App Shells, Navigation & Public Entry
- `frontend/src/App.tsx`
- `frontend/src/components/layout/WorkspaceShell.tsx`
- `frontend/src/components/layout/UnifiedSidebar.tsx`
- `frontend/src/components/layout/PublicShell.tsx`
- `frontend/src/components/layout/MainLayout.tsx`
- `frontend/src/features/dashboard/components/VyasaPortalLayout.tsx`
- `frontend/src/modules/atharva-veda/nivaran/components/ApplicantLayout.tsx`
- `frontend/src/admin/components/AdminLayout.tsx`
- `frontend/src/components/layout/AdminShell.tsx`
- `frontend/src/admin/components/AdminSidebar.tsx`
- `frontend/src/components/common/PublicNavbar.tsx` & `frontend/src/components/common/PublicNavbar.css`
- `frontend/src/components/common/PageHeader.tsx`
- `frontend/src/components/common/VedicInvocation.tsx` & `frontend/src/components/common/VedicInvocationWrapper.tsx`

### Pages Requiring Breadcrumb, Link, Scroll, or Loading Shell Fixes
- `frontend/src/features/phd-rag/PhdAssistantPage.tsx`
- `frontend/src/modules/sama-veda/pages/SamaVedaDashboardPage.tsx`
- `frontend/src/features/dashboard/VyasaDashboardPage.tsx`
- `frontend/src/modules/atharva-veda/nivaran/pages/ApplicantGrievanceDetailPage.tsx`
- `frontend/src/modules/atharva-veda/nivaran/pages/NivaranEFilesPage.tsx`
- `frontend/src/modules/atharva-veda/nivaran/pages/CommitteesListPage.tsx`
- `frontend/src/modules/atharva-veda/nivaran/pages/MyStudentRecordPage.tsx`
- `frontend/src/modules/atharva-veda/nivaran/pages/StudentMasterRecordDetailPage.tsx`
- `frontend/src/modules/atharva-veda/nivaran/pages/AssistantDeanDashboardPage.tsx`
- `frontend/src/modules/atharva-veda/nivaran/pages/AssociateDeanDashboardPage.tsx`
- `frontend/src/modules/atharva-veda/nivaran/pages/ManagerGrievanceReviewPage.tsx`
- `frontend/src/admin/pages/AdminDashboardPage.tsx`
- `frontend/src/admin/pages/knowledge/{ApprovalQueuePage,DocumentDetailPage,FailedProcessingPage,ProcessingQueuePage,UploadDocumentPage}.tsx`

---

## 4. Dependencies and Preconditions

1. **Preserve Phase 1 Outcomes:** Do not regress `.vyasa-workspace-shell`, `.vyasa-workspace-sidebar-slot`, `.vyasa-workspace-canvas` mobile collapse (`ISS-001`, `ISS-004`, `ISS-007`), single-shell consolidation (`ISS-002`), `/atharva-veda/grievance/:id` auth protection (`ISS-003`), or `44×44px` close + keyboard focus traps (`DEF-P1-01`, `DEF-P1-02`).
2. **Keep Legacy Redirects in `App.tsx`:** External bookmarks, emails, and notification DB rows may store `/modules/atharva-veda/nivaran/*` or `/nivaran/*` paths; `<Navigate>` aliases must remain active even after updating UI callers.
3. **Provisioned Test Credentials (`NAV-015` & `DEF-P1-03`):** Multi-role runtime verification for Stage 2 acceptance requires seeded credentials across Applicant, Manager, Assistant Dean, Associate Dean, Dean, Vice Chancellor, and Admin.
4. **Vitest Runner Collection Failure (`ISS-028` Note):** `npm run test:frontend` (`vitest run`) currently fails test collection across all 98 test files (`TypeError: Cannot read properties of undefined (reading 'config')`). Existing unit/router tests cannot run as automated gates unless Vitest configuration is separately resolved or verified via `tsc -b && vite build` + Playwright runtime scripts.

---

## 5. Regression Risks and Mitigations

| Risk | Mitigation |
|---|---|
| **Double shell nesting during `<Outlet />` migration (`P2-D`)** | Temporarily keep a double-shell safety check or migrate route groups cleanly page-by-page (`VyasaPortalLayout` -> outlet, `ApplicantLayout` -> outlet, internal `WorkspaceShell` wrappers removed from `NivaranEFilesPage` & `StudentMasterRecordsPage` atomically with `App.tsx`). Assert `.vyasa-workspace-shell` DOM count === `1` in Playwright. |
| **Auth redirect loops after enabling `state.from` (`P2-A`)** | Guard login redirect against redirecting back to `/applicant/login`, `/authority/login`, `/login`, `/applicant/register`, or unauthorized role mismatches; honor `vyasa_clear_redirect` identically in both login pages. |
| **`PublicShell` breaking unauthenticated `PublicNavbar` tabs or `PhdAssistantPage` footer** | Verify unauthenticated `/phd-admission`, `/modules/sama-veda`, `/modules/yajur-veda/anudaan`, `/atharva-veda/workspace` render `PublicNavbar` + `Footer`, while authenticated sessions render `WorkspaceShell` + `UnifiedSidebar`. |
| **Test breakage on `VedicInvocation` selector `[data-testid="vyasa-vedic-invocation"]`** | Preserve `data-testid`, exported helpers (`hasInvocationCompleted`, `setInvocationCompleted`, `resetInvocationSession`), and `forceShow` prop so existing tests still control invocation visibility deterministically. |
| **Phase 1 Drawer Keyboard Regressions on Refactoring `WorkspaceShell` / `PublicNavbar`** | Re-run drawer keyboard focus, `Tab` trap, `Escape`, backdrop close, and `>= 44×44px` target assertions in Playwright after `P2-B` and `P2-D`. |

---

## 6. Acceptance Criteria

Phase 2 implementation will be accepted only when all of the following pass verification:

1. **Shell Continuity:** Navigating across `/dashboard`, `/profile`, `/notifications`, `/atharva-veda/*`, and authenticated `/modules/sama-veda` / `/modules/yajur-veda/anudaan` keeps **1 persistent `<WorkspaceShell>` and `<UnifiedSidebar>`** instance mounted (sidebar accordion open state survives route transitions; WebSocket does not tear down/reconnect per internal navigation; `<AdminLayout>` retains `AdminSidebar` during `/admin` loading).
2. **Scroll Reset & Zero Auto-Scroll Hijack:** Navigating between sibling Workspace routes resets `.vyasa-workspace-canvas` `scrollTop === 0`; loading `/phd-admission` (`1440px`) and `/modules/sama-veda` (`390px` / `360px`) starts at `scrollY === 0` with top institutional headers in view.
3. **Zero Console React Key Errors & Exact Active Highlighting:** Public pages emit `0` duplicate-key React console errors; `/modules/yajur-veda/anudaan` highlights only `"2. अनुदान"`, `/atharva-veda/workspace` highlights `"4. निवारण"`, and `UnifiedSidebar` Anudaan subroutes highlight only the active leaf item.
4. **Cross-Section & Footer Continuity:** Header links (`Overview`, `The Vision`, `Four Domains`) scroll to the corresponding landing section from any subpage, and footer links (`System Diagnostics`, `Applicant Portal`, `Institutional Authority`) open their intended view from `/phd-admission` and pillar subpages.
5. **Deep-Link Preservation & Role-Safe Breadcrumbs:** Unauthenticated visits to protected deep links preserve `from = pathname + search + hash`, restore the user cleanly post-login, and every breadcrumb / back link across Nivaran, Anudaan, Student Records, and Knowledge Centre routes only to destinations permitted for the viewer's role (never triggering Access Denied or self-loops).
6. **Public Mobile Drawer Accessibility (`390px` / `360px`):** `PublicNavbar` toggle and drawer links meet `>= 44×44px` touch targets with backdrop + focus restoration on `Escape`, matching `UnifiedSidebar` & `AdminSidebar` Phase 1 quality, with `0px` horizontal overflow (`scrollWidth <= innerWidth`).
7. **Clean Build & Phase 1 Preservation:** `npm run build:frontend` (`tsc -b && vite build`) passes with zero errors and all Phase 1 verification criteria (`ISS-001`–`004`, `ISS-007`, `DEF-P1-01`, `DEF-P1-02`) remain intact.

---

## 7. Testing Strategy

1. **TypeScript & Production Bundle Gate:** `npm run --prefix c:\Projects\VYASA build:frontend` (`tsc -b && vite build`) after every sub-phase.
2. **Automated Playwright Public & Redirect Continuity Suite (`1440px`, `768px`, `390px`, `360px`):**
   - Assert zero React `console.error` duplicate-key warnings.
   - Verify active nav highlighting on `/`, `/modules/yajur-veda/anudaan`, `/modules/sama-veda`, `/atharva-veda/workspace`.
   - Assert `scrollY === 0` on `/phd-admission` and mobile `/modules/sama-veda` initial mount, plus hash scrolling from subpages (`/#vision`, `/#domains`) and footer `/system` navigation.
   - Verify protected redirect `state.from` preservation (`pathname + search`) across `/dashboard`, `/atharva-veda/grievance/:id`, `/atharva-veda/submit`, `/admin`, `/vc/directives`, and `/nivaran/assistant-dean/cases?status=PENDING`.
   - Assert `PublicNavbar` mobile drawer touch targets (`>= 44×44px`), backdrop presence, `Escape` closing, and focus restoration.
3. **Authenticated Multi-Role Playwright Matrix *(Conditional on Seeded Credentials)*:**
   - Sign in as Applicant, Manager, Assistant Dean, Associate Dean, Dean, Vice Chancellor, and Super Admin.
   - Traverse Journeys 1–9 validating persistent `UnifiedSidebar` DOM identity across transitions, WebSocket connection reuse, canvas `scrollTop` reset, zero Access Denied breadcrumbs, `AdminLayout` initial loading continuity, `AdminSidebar` parity, and pending Phase 1 `DEF-P1-03` mobile `/admin` scroll behavior.
4. **Unit/Router Suite Note:** If Vitest collection (`ISS-028`) remains blocked during Phase 2, document it explicitly rather than treating Playwright/build checks as Vitest substitutes.

---

## 8. Rollback Considerations

- **Sub-Phase Isolation:** Execute `P2-A` through `P2-E` as discrete patch sets so any regression can be isolated without reverting earlier verified sub-phases.
- **`P2-D` (`<Outlet />` Shell Refactor) Safety:** Keep wrapper compatibility props (`VyasaPortalLayout`, `ApplicantLayout`, `AdminLayout` passing children cleanly) until all sibling routes inside `App.tsx` are moved into `<Route element={...}><Outlet /></Route>` groups; reverting `App.tsx` outlet nesting restores per-route wrapping cleanly without affecting page components.
- **No Database / API / Lockfile Touchpoints:** All changes live solely in `frontend/src/` React/CSS files, enabling clean `git checkout -- <file>` per component if an isolated issue surfaces.
