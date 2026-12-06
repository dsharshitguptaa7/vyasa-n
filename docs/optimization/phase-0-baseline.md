# Phase 0 — Verification, Shell Ownership & Regression Baseline

**Date:** 2026-12-03  
**Project:** `c:\Projects\VYASA`  
**Mode:** Strict Verification & Baseline Only (Zero source/CSS/routing modifications performed during Phase 0)  
**Baseline Evidence:** Live Vite dev server (`http://localhost:5173`) + backend (`http://localhost:8000`) inspected via Edge/Playwright (`C:\Users\harsh\.gemini\antigravity\brain\7e3260ac-cbc1-4e7e-9a67-30cb11d0fae1\scratch\phase0_baseline_results.json`), `frontend` production build & test run, and full static code inspection.

---

## 1. Architecture & Shell Findings (Independently Verified)

### 1.1 Shell Components Examined
1. **`WorkspaceShell.tsx`** (`frontend/src/components/layout/WorkspaceShell.tsx`):
   - Outer flex column: `.vyasa-workspace-shell`, `height: 100vh; maxHeight: 100vh; width: 100vw; overflow: hidden`.
   - `<header>` renders `<Navbar />` (`InstitutionalHeader` when authenticated; `PublicNavbar` when unauthenticated).
   - `.vyasa-workspace-body` (`display: flex; flex: 1; minHeight: 0; overflow: hidden; width: 100%`) places `<aside>` and `<main className="vyasa-workspace-canvas">` side by side.
   - `<main className="vyasa-workspace-canvas">` has **0px padding** (`overflowY: auto; overflowX: hidden; boxSizing: border-box`).
   - `<aside>` in `WorkspaceShell` wraps `effectiveSidebar` (`UnifiedSidebar` or `AdminSidebar` or `ApplicantSidebar`), which renders a **second nested `<aside>`**.
2. **`UnifiedSidebar.tsx`** (`frontend/src/components/layout/UnifiedSidebar.tsx` L1037–1114):
   - Renders mobile circular button `.vyasa-sidebar-mobile-toggle` (`position: fixed; bottom: 18px; left: 18px; zIndex: 70`) without any CSS media query hiding it on desktop.
   - Renders desktop sidebar inside `.vyasa-sidebar-desktop-container` without any CSS media query hiding it on mobile (`<=1024px`).
   - Has working accessible drawer overlay (`role="dialog"`, `aria-modal="true"`, Escape key handler, focus trap, backdrop click, body scroll lock) when `isMobileOpen` is true.
3. **`AdminLayout.tsx` & `AdminShell.tsx`** (`frontend/src/admin/components/AdminLayout.tsx`, `frontend/src/components/layout/AdminShell.tsx`):
   - `AdminLayout` wraps `<AdminShell className="vyasa-admin-layout">`.
   - `AdminShell` renders `<WorkspaceShell sidebar={<AdminSidebar />}><div className="vyasa-admin-canvas-inner">{children}</div></WorkspaceShell>`.
   - **Verified Mismatch (`ISS-004`):** `frontend/src/index.css` L359–372 applies `flex-direction: column !important` to `.vyasa-admin-layout` (outer `WorkspaceShell` div, NOT `.vyasa-workspace-body`), and sets mobile padding on `.vyasa-admin-main-canvas`, whereas `AdminShell.tsx` L38 renders `.vyasa-admin-canvas-inner`. Meanwhile, `.vyasa-admin-mobile-bar` becomes `display: flex` inside `WorkspaceShell`'s `<aside>`, which stays in row layout beside `<main>` instead of stacking vertically!
4. **`ApplicantLayout.tsx` & `ApplicantSidebar.tsx`**:
   - `ApplicantLayout` wraps `<WorkspaceShell className="vyasa-applicant-workspace-layout"><div className="vyasa-applicant-main-canvas">{children}</div></WorkspaceShell>`.
   - Note: For route-based views (`onSelectTab` omitted), `ApplicantSidebar` delegates directly to `<UnifiedSidebar />` (`ApplicantSidebar.tsx` L172–179).
   - **Verified Mismatch (`ISS-004`):** `frontend/src/index.css` L375–388 applies `flex-direction: column !important` to `.vyasa-applicant-workspace-layout` (already a column!) instead of `.vyasa-workspace-body`, and sets `padding: 16px 14px 40px 14px !important` only on `.vyasa-applicant-main-canvas` at `<=1024px`, while `.vyasa-applicant-desktop-sidebar` / `.vyasa-applicant-mobile-bar` do not exist when `ApplicantSidebar` renders `UnifiedSidebar`.
5. **`VyasaPortalLayout.tsx`**:
   - Wraps `<WorkspaceShell className="vyasa-portal-workspace-layout" sidebar={<UnifiedSidebar />}>` around an unpadded `<div>`.
   - **Verified Mismatch (`ISS-004`):** `frontend/src/index.css` L346–356 targets `.vyasa-portal-workspace-layout` with `flex-direction: column` and `.vyasa-portal-desktop-sidebar` / `.vyasa-portal-mobile-bar` (none of which exist inside `UnifiedSidebar`).
6. **`PublicShell.tsx` & `MainLayout.tsx`**:
   - `MainLayout` renders `<Navbar /> + <main style={{ paddingBottom: hideFooter ? '0px' : '48px' }}> + <Footer />`.
   - `PublicShell` renders `<WorkspaceShell>` if `isAuthenticated` is true, else `<Navbar /> + <main> + <Footer />`.
7. **Layout Primitives (`@vyasa/ui`):**
   - `PageContainer` (`packages/ui/src/components/Layout/PageContainer.tsx` + `components.css` L7–30): `.vyasa-page-container` provides `max-width: 1200px; margin: 0 auto; padding: 24px 32px 32px 32px` on desktop and `16px 16px 24px 16px` at `<=768px`, plus `--narrow` (`840px`) and `--fluid` (`max-width: 100%; padding-left/right: 24px`).

---

## 2. Shell Ownership Map (`App.tsx` + Page Components)

**Target Principle:** `ONE PAGE = ONE PRIMARY SHELL`.

| Route(s) | Route-Level Wrapper (`App.tsx`) | Page-Level Shell | Effective Shell Stack | Status |
|---|---|---|---|---|
| `/`, `/phd-admission`, `/applicant/login`, `/applicant/register`, `/authority/login` | `<MainLayout>` | None | Single `MainLayout` | OK |
| `/dashboard`, `/profile` | `<AuthenticatedRoute>` | `<VyasaPortalLayout>` → `<WorkspaceShell>` | Single `WorkspaceShell` | OK |
| `/notifications`, `/vc/directives`, `/directives` | Guard + `<WorkspaceShell>` | None | Single `WorkspaceShell` | OK |
| `/modules/rig-veda`, `/modules/yajur-veda`, `/modules/yajur-veda/anudaan`, `/apply`, `/track`, `/modules/sama-veda*`, `/atharva-veda/workspace` | `<PublicShell>` | None | Single `PublicShell` (Public or `WorkspaceShell` if auth) | OK |
| **`/modules/yajur-veda/anudaan/sanction/:id`** | **`<PublicShell>`** | **`<WorkspaceShell>` (`AnudaanSanctionLetterPage` L87, L109)** | **DUPLICATE / NESTED (`PublicShell` + `WorkspaceShell`)** | **BROKEN (`ISS-002`)** |
| `/verify/:token`, `/certificates/verify/:token`, `/modules/sama-veda/verify/:token` | None in `App.tsx` | `<PublicShell>` (`PublicCertificateVerificationPage` L78) | Single `PublicShell` (`headersCount: 1, footersCount: 1` verified live) | **Report 4 correction:** Not nested at runtime; already 1 shell |
| `/atharva-veda/submit`, `/my-grievances`, `/student-records/me` | `<ApplicantRoute>` | `<ApplicantLayout>` → `<WorkspaceShell>` | Single `WorkspaceShell` | OK |
| **`/atharva-veda/grievance/:id`** | **None (UNGUARDED)** | `<WorkspaceShell>` or `<ApplicantLayout>` | Unauth mounts authenticated sidebar/shell | **BROKEN (`ISS-003`)** |
| `/atharva-veda/e-files` | `<AuthenticatedRoute>` | `<ApplicantLayout>` or `<WorkspaceShell>` | Single `WorkspaceShell` | OK |
| **`/atharva-veda/student-records`** | **`<AuthenticatedRoute><WorkspaceShell>`** | If Applicant: `MyStudentRecordPage` renders `<ApplicantLayout>` → **`<WorkspaceShell>`** | **NESTED `WorkspaceShell` for Applicants** | **BROKEN (`ISS-002`)** |
| `/atharva-veda/student-records/:id` | `<AuthenticatedRoute><WorkspaceShell>` | None (`StudentMasterRecordDetailPage`) | Single `WorkspaceShell` | OK |
| `/atharva-veda/assistant-dean/(cases\|dashboard)`, `/associate-dean/(cases\|dashboard)` | `<AuthorityScopedRoute>` | `<VyasaPortalLayout>` → `<WorkspaceShell>` | Single `WorkspaceShell` | OK |
| `/atharva-veda/manager/*`, `/assistant-dean/grievance(s)/:id`, `/associate-dean/grievance(s)/:id`, `/dean/*`, `/applicants*`, `/committees*` | Guard + `<WorkspaceShell>` | None | Single `WorkspaceShell` | OK |
| `/admin*` (26 routes) | `<AdminRoute>` | `<AdminLayout>` → `<AdminShell>` → `<WorkspaceShell>` | Single `WorkspaceShell` (`AdminShell`) | OK (mobile selector broken `ISS-004`) |

### Canonical Phase 1 Shell Ownership Strategy
Instead of destabilizing existing page-level Vitest imports (`StudentMasterRecordsPage`, `MyStudentRecordPage`, `AdminDashboardPage`, etc.) with a massive `<Outlet />` rewrite:
1. Enforce **strict non-overlapping ownership** per route:
   - **`/modules/yajur-veda/anudaan/sanction/:id`:** Keep `<PublicShell>` at route level in `App.tsx` (matching `/anudaan`, `/apply`, `/track`) and remove the redundant `<WorkspaceShell>` wrapper from `AnudaanSanctionLetterPage.tsx`. This eliminates the 3-header/2-sidebar bug while keeping unauthenticated tracking-secret verification accessible and preserving authenticated `WorkspaceShell` wrapping via `PublicShell`.
   - **`/atharva-veda/student-records`:** Remove route-level `<WorkspaceShell>` from `App.tsx` L625–627 (matching sibling routes `/atharva-veda/e-files` and `/atharva-veda/grievance/:id`), and move `<WorkspaceShell currentTab="governance">` into `StudentMasterRecordsPage.tsx` ONLY for authority roles (`isAuthority || isDean || isAssociateDean || isAssistantDean || isManager`), letting `MyStudentRecordPage` own `<ApplicantLayout>` for applicants. Keeps standalone tests passing with zero nesting.
   - **`/verify/:token` (and aliases):** Already single-shell (`PublicCertificateVerificationPage` wraps `<PublicShell>` once); verified live (`1` header, `1` footer). Keep unchanged so standalone rendering remains self-contained and non-nested.
   - **`/atharva-veda/grievance/:id`:** Wrap route in `<AuthenticatedRoute>` in `App.tsx` L468–470 (matching `/atharva-veda/e-files` and backend `get_current_atharva_user` + `GrievanceService.get_grievance_detail` rules which allow the submitting applicant OR authorized institutional authorities while denying unauthorized roles).

---

## 3. Content Geometry & Padding Inventory (`ISS-007`)

### 3.1 Current Measured / Code-Inspected Geometry
- **`WorkspaceShell` `<main className="vyasa-workspace-canvas">`:** `padding: 0px` everywhere (`phase0_baseline_results.json` confirms `mainPadding: "0px 0px 0px 0px"`).
- **Sub-shell Wrappers:** `VyasaPortalLayout` (`0px`), `ApplicantLayout` (`0px` desktop; `16px 14px 40px` at `<=1024px` via `index.css`), `AdminShell` (`0px`; `index.css` targets wrong class `.vyasa-admin-main-canvas`).

| Route Group / Page Component | Current Outer Shell Padding | Current Page Inner Padding / Container | Net Desktop Top Clearance | Net Desktop Side Gutter | Max-Width |
|---|---|---|---|---|---|
| `VyasaDashboardPage`, `VyasaProfilePage`, `AssistantDeanDashboardPage`, `AssociateDeanDashboardPage` | `0px` (`VyasaPortalLayout`) | `<div style={{ maxWidth: 1200, margin: '0 auto' }}>` (`paddingBottom: 40` on deans) | **0px** | **0px** (on `<=1200px` canvas width) | `1200px` |
| `ApplicantGrievanceListPage`, `GrievanceSubmitPage`, `MyStudentRecordPage`, `ApplicantGrievanceDetailPage` (applicant) | `0px` desktop / `16px 14px 40px` mobile (`ApplicantLayout`) | None | **0px** desktop | **0px** desktop | `100%` |
| `AdminDashboardPage`, `AuthoritiesPage`, `AdminApplicantsPage`, `AdminApplicantDetailPage`, `AuditLogsPage`, `GrievanceCategoriesPage`, `GrievanceClustersPage`, `SubjectClustersPage`, `SubjectsPage`, `VcAccountManagementPage`, `Sama*Page` (8 pages) | `0px` (`AdminShell`) | None (unpadded inner divs / cards) | **0px** | **0px** | `100%` |
| `AnudaanSanctionRegisterPage` | `0px` (`AdminShell`) | `maxWidth: 1200, margin: '0 auto', paddingBottom: 40` | **0px** | **0px** | `1200px` |
| `AnudaanConfigPage`, `AnudaanFelicitationPage`, `AnudaanGalleryPage`, `AnudaanImpactPage` | `0px` (`AdminShell`) | Inline `padding: '24px 32px'` | `24px` | `32px` | `900px` / `100%` / `1400px` |
| `KnowledgeDashboardPage`, `DocumentLibraryPage`, `UploadDocumentPage`, `ApprovalQueuePage`, `ProcessingQueuePage`, `FailedProcessingPage` (`DocumentDetailPage` uses `py-24` / `p-6`) | `0px` (`AdminShell`) | `.vyasa-kc-page.p-6.max-w-7xl.mx-auto` | `24px` | `24px` | `1280px` (`896px` on Upload) |
| `NotificationCenterPage`, `DeanExecutiveDashboardPage`, `DeanExecutiveReportsPage` | `0px` (`WorkspaceShell`) | `<PageContainer style={{ padding: '32px 0 60px' }}>` (inline wipes horizontal!) | `32px` | **0px** | `1200px` |
| `ManagerTriageQueuePage`, `ManagerClosureQueuePage`, `AuthorityCasesPage` | `0px` (`WorkspaceShell`) | `<PageContainer style={{ padding: '40px 0' }}>` | `40px` | **0px** | `1200px` |
| `ManagerGrievanceReviewPage`, `AssistantDeanGrievanceDetailPage` | `0px` (`WorkspaceShell`) | `<PageContainer style={{ padding: '36px 0 60px/80px' }}>` | `36px` | **0px** | `1200px` |
| `AssociateDeanGrievanceDetailPage` | `0px` (`WorkspaceShell`) | `<PageContainer>` (default) | `24px` | `32px` | `1200px` |
| `VcDirectivesPage`, `AuthorityDirectivesPage` | `0px` (`WorkspaceShell`) | `<PageContainer style={{ paddingTop: 20, paddingBottom: 28 }}>` | `20px` | `32px` | `1200px` |
| `CommitteesListPage`, `CommitteeWorkspacePage`, `StudentRecordSearchPage`, `StudentMasterRecordDetailPage`, `ApplicantDirectoryDetailPage`, `NivaranEFilesPage` (authority) | `0px` (`WorkspaceShell`) | `maxWidth: 1200, padding: '24px 20px 48px'` (`padding: '40px 20px'` on empty/error states) | `24px` / `40px` | `20px` | `1200px` |
| `ApplicantDirectoryPage` | `0px` (`WorkspaceShell`) | `maxWidth: 1240, padding: '24px 20px 48px'` | `24px` | `20px` | `1240px` |
| `ApplicantGrievanceDetailPage` (authority branch) | `0px` (`WorkspaceShell`) | `<div style={{ padding: '24px 28px 48px' }}>` | `24px` | `28px` | `100%` |
| `SamaVedaDashboardPage` | `0px` (`PublicShell`) | `.samiksha-root-container` (`padding: 24px 20px 64px`) | `24px` | `20px` | `1240px` |
| `AnudaanPortalPage` | `0px` (`PublicShell`) | `<PageContainer>` + `.anudaan-portal-container` (`padding: 32px 20px 64px`) | **`56px`** (`24+32`) | **`52px`** (`32+20`) | `1200px` |
| `AnudaanTrackingPage`, `AnudaanWizardPage`, `AnudaanSanctionLetterPage` | `0px` (`PublicShell`) | `<PageContainer>` + inner `padding: '32px 16px'` / `'24px 16px 60px'` | **`56px` / `48px`** | **`48px`** | `840px`/`980px`/`900px` |

### 3.2 Canonical Content-Frame Strategy
Instead of duplicating padding across pages or breaking wide Admin tables with a forced 1200px box:
1. **`WorkspaceShell`'s `<main className="vyasa-workspace-canvas">` owns viewport clearance gutters uniformly across desktop, tablet, and mobile:**
   - Desktop (`>1024px`): `padding: 24px 32px 48px 32px`
   - Tablet (`769px–1024px`): `padding: 20px 20px 40px 20px`
   - Mobile (`<=768px`): `padding: 16px 16px 32px 16px`
2. **Prevent double padding inside `WorkspaceShell`:**
   - Normalize `.vyasa-workspace-canvas .vyasa-page-container { padding: 0; }` so `<PageContainer>` inside `WorkspaceShell` still supplies `max-width: 1200px` / `840px` / `100%` centering without adding a second `24px 32px` gutter (while `PageContainer` inside `MainLayout` / unauthenticated `PublicShell` keeps its normal `24px 32px` desktop and `16px` mobile padding!).
   - Normalize `.vyasa-workspace-canvas .vyasa-kc-page.p-6 { padding: 0; }` and `.vyasa-workspace-canvas .samiksha-root-container { padding: 0; }`, and remove conflicting ad-hoc `padding: '... 0'` overrides and duplicate inline `padding: '24px 20px 48px'` / `'24px 32px'` wrappers on internal pages listed above.
   - Fix `AnudaanPortalPage`, `AnudaanTrackingPage`, `AnudaanWizardPage`, and `AnudaanSanctionLetterPage` so `<PageContainer>` is the single padding frame (no `24+32` / `32+16` inner double padding either when public or inside `WorkspaceShell`).
   - Fix `.vyasa-applicant-main-canvas` / `.vyasa-admin-main-canvas` conflicting `@media` overrides in `index.css`.

---

## 4. Regression Baseline (Build, Unit Tests & Environment)

- **Git Working Tree (`git -C c:\Projects\VYASA status -s`):** Clean of source edits; only untracked `?? docs/audit/` prior to Phase 0 deliverables.
- **Servers Running:** Frontend Vite dev server (`http://localhost:5173`), Backend FastAPI (`http://localhost:8000`).
- **Frontend Production Build (`npm run --prefix frontend build`):** **PASSED** (`tsc -b && vite build`, 340 modules built in `1.11s`; pre-existing chunk size notice for `module-admin-C2b8Waz6.js` at `923.67 kB`).
- **Frontend Unit Tests (`npm run --prefix frontend test`):** **PRE-EXISTING FAILURE** — Vitest `v5.0.2` fails collection across `98 / 98` test files (`0` tests executed) with `TypeError: Cannot read properties of undefined (reading 'config')` at `describe(...)`. Documented cleanly without altering test runner config outside Phase 1 scope.
- **Playwright & Browser Availability:** `playwright` `1.64.1` available using Microsoft Edge (`channel: 'msedge'`).
- **Credentials & Auth Verification Status:** No seeded demo/test account credentials exist in the repository (`backend/scripts` has administrative maintenance scripts only, no plaintext credentials). Following strict audit safety rules, no auth checks were bypassed and no arbitrary accounts were created.
  - **Runtime-verified routes:** `/`, `/modules/sama-veda`, `/modules/yajur-veda/anudaan`, `/modules/yajur-veda/anudaan/sanction/test-id`, `/verify/sample-token`, `/atharva-veda/grievance/test-id`, plus unauthenticated redirect checks on `/dashboard`, `/profile`, `/notifications`, `/atharva-veda/submit`, `/atharva-veda/my-grievances`, `/admin`.
  - **Pending authorized-credential runtime verification:** Authenticated renders of `/dashboard`, `/profile`, `/notifications`, `/atharva-veda/submit`, `/atharva-veda/my-grievances`, authenticated `/atharva-veda/grievance/:id`, `/atharva-veda/student-records`, and `/admin` remain verified at DOM/CSS/component code level until authorized test credentials are available.

---

## 5. Baseline Screenshot & DOM Measurements (`docs/optimization/screenshots/before/`)

Captured `42` screenshots across `1440×900`, `1280×800`, `768×1024`, `390×844`, and `360×800`:

| Route | Viewport(s) | Measured Defect Confirmation | Screenshot Reference |
|---|---|---|---|
| `/modules/yajur-veda/anudaan/sanction/test-id` | `1440`, `1280`, `768`, `390`, `360` | **`headersCount: 3` (`2` stacked PublicNavbars), `visibleSidebarsCount: 1` (`width: 260`), `footersCount: 1`, `mobileToggleVisible: true` on desktop**, `mainPadding: 0px` (`ISS-002`, `ISS-005`) | `before/anudaan-sanction__desktop-1440.png` |
| `/atharva-veda/grievance/test-id` | `1440`, `1280`, `768` | **Unguarded (`finalUrl: /atharva-veda/grievance/test-id`)**, `headersCount: 2`, **`mobileToggleVisible: true`** on 1440px/1280px desktop, `mainPadding: 0px` (`ISS-003`, `ISS-005`, `ISS-007`) | `before/grievance-detail__desktop-1440.png` |
| `/atharva-veda/grievance/test-id` | `390`, `360` | **260px sidebar pinned open alongside main**, squeezing `<main>` to **`width: 130px`** (`x: 260..390`) on 390px and **`width: 100px`** (`x: 260..360`) on 360px (`ISS-001`) | `before/grievance-detail__mobile-390.png` |
| `/verify/sample-token` | `1440`–`360` | `headersCount: 1, footersCount: 1, horizontalOverflowPx: 0` (already single-shell) | `before/verify-cert__desktop-1440.png` |
| `/`, `/modules/sama-veda`, `/modules/yajur-veda/anudaan` | `1440`–`360` | Baseline recorded prior to Phase 1 (`1` header, `1` footer, `0` sidebar when unauth) | `before/landing__desktop-1440.png`, `before/anudaan__mobile-390.png` |
| `/dashboard`, `/profile`, `/notifications`, `/admin` | `1440`, `390` | Redirected to `/authority/login` (`ISS-008` in Phase 2) | `before/auth-probe-dashboard__desktop-1440.png` |
| `/atharva-veda/submit`, `/my-grievances` | `1440`, `390` | Redirected cleanly to `/applicant/login` | `before/auth-probe-submit__desktop-1440.png` |

---

## 6. Proposed Phase 1 Implementation Sequence & Risk Assessment

1. **`ISS-001` & `ISS-004` (Responsive Workshell, UnifiedSidebar & Admin/Portal/Applicant CSS):**
   - Add responsive `@media (max-width: 1024px)` and `@media (min-width: 1025px)` rules in `frontend/src/index.css` for `.vyasa-sidebar-desktop-container` and `.vyasa-sidebar-mobile-toggle`, plus fix `.vyasa-workspace-body` stacking (`flex-direction: column` for `AdminSidebar`'s mobile bar at `<=1024px`), fix `.vyasa-admin-desktop-sidebar-container` visibility, remove dead/mismatched `.vyasa-admin-main-canvas`, and eliminate outer `<aside>` double-wrapping edge issues in `WorkspaceShell.tsx` (`width: 100%` instead of `100vw`). Also improve accessible mobile drawer close button/Escape/focus/backdrop scroll lock in `UnifiedSidebar.tsx` and `AdminSidebar.tsx`.
2. **`ISS-002` & `ISS-003` (Single Shell Ownership & Grievance Detail Auth Guard):**
   - Remove `<WorkspaceShell>` from `AnudaanSanctionLetterPage.tsx`.
   - Move authority-branch `<WorkspaceShell>` inside `StudentMasterRecordsPage.tsx` and remove `<WorkspaceShell>` from `App.tsx`'s `/atharva-veda/student-records` route.
   - Wrap `/atharva-veda/grievance/:id` in `<AuthenticatedRoute>` in `App.tsx`.
3. **`ISS-007` (Centralized Workshell Content Geometry):**
   - Set unified responsive viewport gutters on `.vyasa-workspace-canvas` (`24px 32px 48px` desktop, `20px 20px 40px` tablet, `16px 16px 32px` mobile).
   - Reset `.vyasa-workspace-canvas .vyasa-page-container`, `.vyasa-kc-page.p-6`, and `.samiksha-root-container` padding inside `WorkspaceShell` canvas, and remove conflicting inline `padding: '... 0'` and redundant inner `padding` wrappers from internal Workshell/Admin/Anudaan pages.
4. **Risks & Mitigations:**
   - *Risk:* Double-padding on Admin Anudaan or KC pages -> Mitigated by explicit per-page inventory audit above and scoped canvas resets.
   - *Risk:* Breaking standalone tests that render `<Page />` outside `App.tsx` -> Mitigated by keeping `<ApplicantLayout>` / `<AdminLayout>` / `<VyasaPortalLayout>` intact where tests instantiate the page directly.
   - *Risk:* Mobile horizontal overflow inside `100%`-width data tables -> Keep `overflowX: hidden` on `<main className="vyasa-workspace-canvas">` and `minWidth: 0` on inner frames.
