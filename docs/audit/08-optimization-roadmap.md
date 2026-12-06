# Report 8 — Dependency-Aware Optimization Roadmap

**Note:** Implementation is **NOT** started. All phases below address shared root causes first and minimize regression risk across existing features.

---

## Dependency Order

Because mobile Workshell collapse (`ISS-001`, `ISS-004`), nested shells (`ISS-002`, `ISS-003`), and canvas padding (`ISS-007`) directly dictate how every authenticated and pillar screen frames its content, **Workshell & Route Shell Normalization must precede Design System & Page-Level Polish**.

---

## Phase 1: Structural & Workshell Consistency (Highest Priority)

### 1.1 Fix `WorkspaceShell`, `UnifiedSidebar`, and `AdminShell` Responsive & Canvas Geometry
- **Problem Being Solved:** `UnifiedSidebar` does not collapse at `<=1024px` (crushing content to `130px`), desktop shows the floating mobile toggle over `Profile`, `AdminShell` uses `.vyasa-admin-canvas-inner` instead of `.vyasa-admin-main-canvas`, and pages have `0px` to `40px` inconsistent padding.
- **Root Cause:** Missing CSS rules for `.vyasa-sidebar-desktop-container`/`.vyasa-sidebar-mobile-toggle`, flex-direction media query targeting outer shell instead of `.vyasa-workspace-body`, and zero-padding `WorkspaceShell` `<main>`.
- **Files Potentially Affected:** `WorkspaceShell.tsx`, `UnifiedSidebar.tsx`, `AdminShell.tsx`, `ApplicantLayout.tsx`, `VyasaPortalLayout.tsx`, `frontend/src/index.css`, and pages with `padding: '... 0'` overrides.
- **Dependencies:** None (foundation).
- **Regression Risks:** Pages that already add custom padding (`KnowledgeDashboardPage` `p-6`, `AnudaanPortalPage` `.anudaan-portal-container`) would double-pad if `WorkspaceShell` adds padding without removing duplicate page-level padding.
- **Expected UX Improvement:** Consistent, predictable top/side clearance on every Workshell screen and functional mobile drawer behavior at `360px–1024px`.
- **Verification Method:** Playwright bounding-box & visual inspection across `1440px`, `1280px`, `768px`, `390px`, `360px` on Dashboard, Profile, Notifications, Nivaran, and Admin routes.

### 1.2 Eliminate Nested Shells & Enforce Single Route Guard Ownership
- **Problem Being Solved:** Double/triple headers and double sidebars on `/modules/yajur-veda/anudaan/sanction/:id`, `/atharva-veda/student-records` (Applicant), `/verify/:token`, and unguarded `/atharva-veda/grievance/:id`.
- **Root Cause:** Both `App.tsx` and page components mount shells independently; `/atharva-veda/grievance/:id` lacks `<AuthenticatedRoute>`.
- **Files Potentially Affected:** `App.tsx`, `AnudaanSanctionLetterPage.tsx`, `StudentMasterRecordsPage.tsx`, `MyStudentRecordPage.tsx`, `PublicCertificateVerificationPage.tsx`.
- **Dependencies:** Phase 1.1.
- **Regression Risks:** Direct component unit tests expecting pages to render their own shell if imported standalone.
- **Expected UX Improvement:** Zero duplicate headers/sidebars; proper auth protection on grievance dossiers.
- **Verification Method:** Automated route crawl verifying `header` count = 1 and `.vyasa-unified-sidebar` count <= 1 on every route.

---

## Phase 2: Navigation & Transition Continuity

### 2.1 Fix `PublicNavbar` Duplicate Key, Auth Redirects & Deep-Link Return
- **Problem Being Solved:** Duplicate `anudaan` nav key (`1. जल्दी आ रहा है`), `AuthenticatedRoute` sending guests to `/authority/login`, dropped `location.state.from`, and conflicting `getRoleDashboardDestination` helpers (including dead `/applicant/dashboard`).
- **Root Cause:** Leftover `PUBLIC_SECTIONS` entry, missing `state={{ from: location }}` in guards, duplicated routing helpers.
- **Files Potentially Affected:** `PublicNavbar.tsx`, `AuthenticatedRoute.tsx`, `ApplicantRoute.tsx`, `AdminRoute.tsx`, `AuthorityScopedRoute.tsx`, `ManagerRoute.tsx`, `config/navigation.ts`, `PageHeader.tsx`, `NivaranEFilesPage.tsx`, `AdminSidebar.tsx`, `apiClient.ts`, `AuthContext.tsx`.
- **Dependencies:** Phase 1.2.
- **Regression Risks:** Authority vs Applicant login redirect edge cases when a user switches roles or logs out.
- **Expected UX Improvement:** Clean active nav state, zero React key errors, reliable deep-link return after login, unified 401 session-expiry handling.
- **Verification Method:** Playwright user-journey checks for unauthenticated deep-link -> login -> original route, logout -> re-login, and zero console errors.

### 2.2 Eliminate Auto-Scroll Jumps & Add Workshell Scroll-to-Top on Route Change
- **Problem Being Solved:** `/phd-admission` and mobile `/modules/sama-veda` jump down on mount; `WorkspaceShell` `<main>` retains old scroll position across routes.
- **Root Cause:** Unconditional `scrollIntoView` on mount; no scroll reset on `location.pathname` inside `WorkspaceShell`.
- **Files Potentially Affected:** `PhdAssistantPage.tsx`, `SamaVedaDashboardPage.tsx`, `WorkspaceShell.tsx`.
- **Dependencies:** Phase 1.1.
- **Regression Risks:** Hash/deep-link scrolling (`/#domains`) must remain preserved on landing.
- **Expected UX Improvement:** Every route opens cleanly at the top with the header and page title immediately visible.
- **Verification Method:** Playwright assertions on `window.scrollY === 0` and `.vyasa-workspace-canvas.scrollTop === 0` after navigation.

---

## Phase 3: Shared Design System & Component Consistency

### 3.1 Scope `KnowledgeCenter.css` & Consolidate Visual Tokens/Primitives
- **Problem Being Solved:** `KnowledgeCenter.css` leaks global `input`/`select`/`table`/`.hidden` styles; Samiksha, Anudaan, Nivaran, and `@vyasa/ui` use divergent palettes, typography, cards, and headers; CSS syntax typos (`grid-templateColumns`, `justifyContent`); legacy dark-theme dead files.
- **Root Cause:** Global import of module CSS and ad-hoc module CSS files.
- **Files Potentially Affected:** `frontend/src/index.css`, `KnowledgeCenter.css`, `Notification.css`, `samiksha.css`, `AnudaanPortalPage.css`, `CaseReview.css`, `PageHeader.tsx`, `packages/ui/src/tokens/*`, `components/common/{Button,Card,ServicesMenu,ProfileMenu}.tsx`, `styles/index.css`.
- **Dependencies:** Phase 1.1.
- **Regression Risks:** Visual regressions on Knowledge Centre or Samiksha/Anudaan if element selectors are scoped without verifying class coverage.
- **Expected UX Improvement:** Unified typography, border radii, shadows, page headers, and tables across every pillar while keeping pillar accent colors.
- **Verification Method:** Visual screenshot diffing across `/`, `/dashboard`, `/modules/sama-veda`, `/modules/yajur-veda/anudaan`, Nivaran, and `/admin/knowledge-centre`.

---

## Phase 4: Responsive Experience

### 4.1 Fix Mobile Pillar Grid Clipping, Split-Pane Collapses, Header Ergonomics & Touch Targets
- **Problem Being Solved:** `.vyasa-pillar-card--anudaan` clipped at `390px`/`360px`; `VcDirectivesPage` and `AuthorityDirectivesPage` fixed 2-column grids; `samiksha-nav-bar` clipped tabs on `768px` without scroll cues; `PublicNavbar` mobile toggle `<44px` and header `144–162px` tall.
- **Root Cause:** `1fr` instead of `minmax(0, 1fr)`, inline non-responsive grids, hidden scrollbars without affordances.
- **Files Potentially Affected:** `LandingPage.css`, `PublicNavbar.css`, `VcDirectivesPage.tsx`, `AuthorityDirectivesPage.tsx`, `samiksha.css`, `AnudaanPortalPage.tsx`.
- **Dependencies:** Phase 1.1, Phase 3.1.
- **Regression Risks:** Narrow desktop breakpoints (`1024px–1280px`) wrapping prematurely.
- **Expected UX Improvement:** Zero clipped cards, readable directives split panes on mobile, and compliant `>=44×44px` touch targets.
- **Verification Method:** Automated Playwright overflow & bounding-box audit at `1440`, `1280`, `768`, `390`, `360`.

---

## Phase 5: Performance & Rendering Optimization

### 5.1 Route-Level Code Splitting, Non-Blocking Entry & API Request Deduplication
- **Problem Being Solved:** `9.6s` cold-load overlay (`VedicInvocation`), `17.7MB`/`250`-request eager bundle load (`module-admin` 923KB), duplicate API calls on mount, `AdminDashboardPage` shell unmount during loading, and `UnifiedSidebar` re-fetching unread counts on every route change.
- **Root Cause:** Static imports in `App.tsx`, `6800ms` hardcoded delay in `VedicInvocation`, no request cache/deduplication, early loading return in `AdminDashboardPage`.
- **Files Potentially Affected:** `App.tsx`, `VedicInvocation.tsx`, `AdminDashboardPage.tsx`, `SamaVedaDashboardPage.tsx`, `UnifiedSidebar.tsx`, `apiClient.ts` / service layer, `assets/` image optimization.
- **Dependencies:** Phase 1.2, Phase 2.1.
- **Regression Risks:** `React.lazy` chunks need a shared `<Suspense fallback={<LoadingState />}>` inside the shell so route transitions don't flash blank screens; `spaFallbackPlugin` and `Vitest` must resolve lazy chunks cleanly.
- **Expected UX Improvement:** Near-instant initial load, dramatically smaller initial JS payload, and smooth in-shell route transitions.
- **Verification Method:** Lighthouse/Playwright cold-load FCP/LCP/transfer-byte comparison and network tab request-count audit.

---

## Phase 6: Interaction Polish & Accessibility

### 6.1 Focus Management, Keyboard Support, Native Dialog Replacement & Auth Recovery
- **Problem Being Solved:** `@vyasa/ui` `Modal` lacks focus trap and body scroll lock; `Card` clickable role lacks `Enter`/`Space`; `CommitteesListPage` & `NivaranEFilesPage` use `alert()`/`prompt()`; login lacks password recovery; Vitest runner fails collection (`ISS-028`).
- **Root Cause:** Incomplete shared dialog/card accessibility primitives and unmigrated browser alerts.
- **Files Potentially Affected:** `packages/ui/src/components/Modal/Modal.tsx`, `Card.tsx`, `CommitteesListPage.tsx`, `NivaranEFilesPage.tsx`, `ApplicantLoginPage.tsx`, `frontend/vite.config.ts`.
- **Dependencies:** Phase 3.1.
- **Regression Risks:** Focus trap conflicts when modals open nested dialogs (`ConfirmDialog` inside another modal).
- **Expected UX Improvement:** Full keyboard navigation, cohesive toast/modal feedback, and working automated test verification.
- **Verification Method:** Keyboard-only walkthrough (`Tab`, `Shift+Tab`, `Enter`, `Escape`), accessibility audit, and full `vitest run` pass.
