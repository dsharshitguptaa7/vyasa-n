# Phase 1 — Workshell Foundation Implementation Report

**Date:** 2026-12-03  
**Project:** `c:\Projects\VYASA`  
**Phase Scope:** Strictly Phase 1 (`ISS-001`, `ISS-002`, `ISS-003`, `ISS-004`, `ISS-007`) — zero Phase 2–6 changes, zero backend API/schema changes, zero commits/pushes.

---

## 1. Files & Components Changed (41 Files, `+308 / -135`)

### Shell, Sidebar & Global CSS Architecture
- `frontend/src/components/layout/WorkspaceShell.tsx`: Replaced `width: '100vw'` with `'100%'`; replaced redundant `<aside>` wrapper around `effectiveSidebar` with `.vyasa-workspace-sidebar-slot` so desktop/mobile CSS stacking works without nested `<aside>` landmarks or `!important` overrides.
- `frontend/src/components/layout/UnifiedSidebar.tsx`: Standardized mobile floating toggle sizing (`44×44px` `inline-flex` at `<=1024px`, hidden on desktop via CSS), restored focus to `mobileToggleRef` on `Escape` and overlay backdrop clicks, and added an explicit drawer header with an accessible `Close navigation menu` button inside the mobile drawer dialog.
- `frontend/src/admin/components/AdminSidebar.tsx`: Removed inline `display: 'none'` and `display: 'flex'` so responsive rules in `index.css` control desktop/mobile switching without `!important`; added `useEffect` body scroll lock, `Escape` closing with focus return, auto-close on `location.pathname` navigation, `40px` touch height mobile bar button, `maxWidth: 85vw` drawer width, and an accessible `Close admin navigation menu` drawer header button.
- `frontend/src/index.css`: Replaced broken `@media (max-width: 1024px)` shell selectors (previously targeting `.vyasa-portal-workspace-layout`, `.vyasa-admin-layout`, `.vyasa-applicant-workspace-layout` and dead `.vyasa-admin-main-canvas`) with canonical rules for:
  - `.vyasa-workspace-shell > .vyasa-workspace-body` (`flex-direction: column` at `<=1024px`) and `.vyasa-workspace-sidebar-slot` (`height: auto; width: 100%` at `<=1024px`).
  - `.vyasa-sidebar-desktop-container` (`display: none` at `<=1024px`) and `.vyasa-sidebar-mobile-toggle` (`display: none` desktop, `display: inline-flex` at `<=1024px`).
  - `.vyasa-admin-desktop-sidebar-container` and `.vyasa-admin-mobile-bar` visibility toggling without `!important`.
  - Mobile drawer inner aside width override (`width: 100% !important; max-width: 100%; border-right: none !important;`).
  - Centralized Workshell `.vyasa-workspace-canvas` responsive padding (`24px 32px 48px` desktop, `20px 20px 40px` tablet `<=1024px`, `16px 16px 32px` mobile `<=768px`), with zero-padding resets inside `.vyasa-workspace-canvas` for `.vyasa-page-container`, `.vyasa-page-container--fluid`, `.vyasa-kc-page.p-6`, and `.samiksha-root-container`.

### Routing Ownership & Auth Guard Protection
- `frontend/src/App.tsx`:
  - Wrapped `/atharva-veda/grievance/:id` inside `<AuthenticatedRoute>` (`ISS-003`).
  - Removed outer `<WorkspaceShell>` from `/atharva-veda/student-records` so Applicant visits do not nest `<ApplicantLayout>` inside `WorkspaceShell` (`ISS-002`).
- `frontend/src/modules/yajur-veda/pages/AnudaanSanctionLetterPage.tsx`: Removed duplicate `<WorkspaceShell>` wrappers (`App.tsx` already wraps the route in `<PublicShell>`) and removed redundant inner `padding: '0 16px'` / `'24px 16px 60px'` inside `<PageContainer>`.
- `frontend/src/modules/atharva-veda/nivaran/pages/StudentMasterRecordsPage.tsx`: Added `<WorkspaceShell currentTab="governance">` specifically around `<StudentRecordSearchPage />` for authorities, preserving standalone test compatibility while eliminating Applicant double-shell nesting.

### Centralized Content Geometry & Padding Normalization (`ISS-007`)
- **Removed `'... 0'` inline overrides wiping horizontal `<PageContainer>` padding on mobile/desktop:**
  - `NotificationCenterPage.tsx`, `DeanExecutiveDashboardPage.tsx`, `DeanExecutiveReportsPage.tsx`, `AuthorityCasesPage.tsx`, `ManagerTriageQueuePage.tsx`, `ManagerClosureQueuePage.tsx`, `ManagerGrievanceReviewPage.tsx`, `AssistantDeanGrievanceDetailPage.tsx`, `AssociateDeanGrievanceDetailPage.tsx`, `VcDirectivesPage.tsx`, `AuthorityDirectivesPage.tsx`.
  - `RigVedaDashboardPage.tsx`, `YajurVedaDashboardPage.tsx`, `NivaranWorkspacePage.tsx`, `AdminRoute.tsx`, `ApplicantRoute.tsx`, `AuthenticatedRoute.tsx`, `AuthorityScopedRoute.tsx`, `ManagerRoute.tsx` (converted `padding: '... 0'` to explicit `paddingTop` + `paddingBottom` so horizontal gutters remain intact).
- **Removed duplicate inner container padding inside `WorkspaceShell` / `AdminShell`:**
  - `AnudaanConfigPage.tsx`, `AnudaanFelicitationPage.tsx`, `AnudaanGalleryPage.tsx`, `AnudaanImpactPage.tsx`.
  - `ApplicantGrievanceDetailPage.tsx` (authority branch), `NivaranEFilesPage.tsx`, `StudentRecordSearchPage.tsx`, `StudentMasterRecordDetailPage.tsx`, `ApplicantDirectoryPage.tsx`, `ApplicantDirectoryDetailPage.tsx`, `CommitteesListPage.tsx`, `CommitteeWorkspacePage.tsx`.
- **Removed Anudaan public/hybrid portal double-padding (`<PageContainer>` + `.anudaan-portal-container`):**
  - `AnudaanPortalPage.css` (removed outer padding from `.anudaan-portal-container`), `AnudaanTrackingPage.tsx`, `AnudaanWizardPage.tsx`.

---

## 2. Key Architectural Decisions

1. **Shell-Owned Canvas Gutters with Scoped Nested-Container Resets:** Placing viewport padding (`24px 32px 48px` desktop, `20px` tablet, `16px` mobile) on `.vyasa-workspace-canvas` and resetting `.vyasa-workspace-canvas .vyasa-page-container` / `.vyasa-kc-page.p-6` / `.samiksha-root-container` padding gives every authenticated page (including un-wrapped `VyasaDashboardPage`, `VyasaProfilePage`, `ApplicantLayout`, and `AdminShell` pages that previously had `0px` clearance) immediate uniform framing without imposing a restrictive max-width on wide Admin tables.
2. **Scoped Non-Overlapping Route vs Page Shell Ownership:** Keeping `<PublicShell>` on `/modules/yajur-veda/anudaan/sanction/:id` at route level (`App.tsx`) and moving authority-only `<WorkspaceShell>` into `StudentMasterRecordsPage` solves nested shells with zero breaking impact on standalone page unit tests.
3. **Strict Scope Discipline:** Issues outside Phase 1 (`PublicNavbar` duplicate `anudaan` key, `/phd-admission` / `/modules/sama-veda` auto-scroll on mount, `AuthenticatedRoute` `/authority/login` default vs portal gateway, `KnowledgeCenter.css` global element leakage, `Modal` focus trap, `VedicInvocation` timing, lazy loading) were left untouched for Phases 2–6.

---

## 3. Build, Test & Regression Results

- **Production Build (`npm run --prefix frontend build`):** **PASSED** after final Phase 1 edit (`tsc -b && vite build`, `340 modules transformed`, `✓ built in 962ms`). Note: Pre-existing Vite chunk size notice (`module-admin` `925.81 kB`) remains outside Phase 1 scope.
- **Unit Test Suite (`npm run --prefix frontend test`):** **PRE-EXISTING FAILURE UNCHANGED** — Vitest `v5.0.2` fails collection across `98 / 98` test files (`0` executed tests) with `TypeError: Cannot read properties of undefined (reading 'config')` at top-level `describe(...)`, matching the Phase 0 baseline identically.
- **Live Playwright Multi-Viewport Audit (`1440×900`, `1280×800`, `768×1024`, `390×844`, `360×800`):**
  - Captured `30` route screenshots + `14` auth-probe screenshots in `docs/optimization/screenshots/after/`.
  - **`/modules/yajur-veda/anudaan/sanction/test-id` (`ISS-002`):** Changed from `3` headers + `1` pinned sidebar + `1` desktop mobile-toggle to **`1` header, `0` sidebars, `1` footer, `0px` horizontal overflow** across all 5 viewports.
  - **`/atharva-veda/grievance/test-id` (`ISS-003` + unauth shell elimination):** Changed from unguarded broken Workshell (`2` headers, `260px` sidebar squeezing mobile main to `130px`/`100px`) to **immediate redirect to `/authority/login`** across all 5 viewports (`0px` horizontal overflow).
  - **`/modules/yajur-veda/anudaan` (`ISS-007`):** Double padding eliminated across all 5 viewports (`PageContainer` single `24px 32px 32px` desktop / `16px 12px 24px` mobile padding; inner `.anudaan-portal-container` horizontal/top padding `0px`).
  - **`/` (`Landing`), `/modules/sama-veda`, `/verify/sample-token`:** Verified intact across all 5 viewports with `0px` horizontal overflow and preserved branding/accents.

---

## 4. Visual Before / After Comparison Highlights

| Route & Viewport | Before (`screenshots/before/`) | After (`screenshots/after/`) |
|---|---|---|
| `/modules/yajur-veda/anudaan/sanction/test-id` (`1440×900`) | `anudaan-sanction__desktop-1440.png` — Double `PublicNavbar`, `UnifiedSidebar`, floating mobile toggle overlapping sidebar | `anudaan-sanction__desktop-1440.png` — Clean single header, no sidebar duplication, clean `<PageContainer>` + footer |
| `/modules/yajur-veda/anudaan/sanction/test-id` (`390×844`) | `anudaan-sanction__mobile-390.png` — Stacked double header + 260px sidebar squeeze | `anudaan-sanction__mobile-390.png` — Clean single mobile header, centered card, zero overflow |
| `/atharva-veda/grievance/test-id` (`1440×900` & `390×844`) | `grievance-detail__mobile-390.png` — Unguarded Scholar sidebar squeezing error card to `130px` | `grievance-detail__mobile-390.png` — Cleanly redirected by `<AuthenticatedRoute>` to `/authority/login` |
| `/modules/yajur-veda/anudaan` (`390×844`) | `anudaan__mobile-390.png` — Stacked `PageContainer` + `.anudaan-portal-container` padding (`36px` top, `28px` sides) | `anudaan__mobile-390.png` — Single `PageContainer` gutter (`16px 12px 24px`) with clean card width |

---

## 5. Known Limitations & Pending Runtime Verification

1. **Authenticated Workshell Routes:** Live runtime rendering of `/dashboard`, `/profile`, `/notifications`, `/atharva-veda/submit`, `/atharva-veda/my-grievances`, authenticated `/atharva-veda/grievance/:id`, `/atharva-veda/student-records`, and `/admin` remains **pending authorized-credential runtime verification**, as no test credentials are provisioned in the environment and auth checks were strictly respected. Code, CSS rules, and TypeScript builds for all of those views are verified complete.
2. **Vitest v5 Collection Error (`ISS-028`):** Fixing `vitest` test-runner environment initialization (`TypeError: Cannot read properties of undefined (reading 'config')`) is recommended before Phase 2 refactoring so unit suites execute live alongside Playwright checks.

---

## 6. Recommended Next Phase

Proceed to **Phase 2 — Navigation & Transition Continuity** (`docs/optimization/08-optimization-roadmap.md`):
- Fix `PublicNavbar` duplicate `anudaan` key (`ISS-006`).
- Route generic unauthenticated users consistently with `location.state.from` deep-link preservation (`ISS-008`) and unify `getRoleDashboardDestination` (`ISS-009`, `ISS-021`).
- Remove mount-time `scrollIntoView` jumps on `/phd-admission` and mobile `/modules/sama-veda` (`ISS-011`) and add `.vyasa-workspace-canvas` scroll-to-top on route navigation.
- Add global `401` session-expiry handling (`ISS-014`).
