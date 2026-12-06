# Report 7 — Consolidated Issue Register

Every confirmed issue below includes all 11 required evidence attributes, severity (`P0`–`P3`), and impact category.

---

### ISS-001 — `UnifiedSidebar` Fails to Collapse on Mobile, Crushing `WorkspaceShell` Content to 130px
- **Severity / Category:** `P0 — Critical` | `Workshell`, `Responsiveness`
- **Affected Routes:** All `WorkspaceShell` routes (`/notifications`, `/vc/directives`, `/directives`, `/atharva-veda/submit`, `/atharva-veda/my-grievances`, `/atharva-veda/grievance/:id`, `/atharva-veda/manager/*`, `/atharva-veda/dean/*`, `/atharva-veda/committees*`, `/atharva-veda/student-records*`, `/atharva-veda/applicants*`, authenticated `/modules/sama-veda*` & `/modules/yajur-veda/anudaan*`).
- **Affected Component:** `UnifiedSidebar`, `WorkspaceShell`
- **File Path & Code Location:** `frontend/src/components/layout/UnifiedSidebar.tsx` L1065 (`.vyasa-sidebar-desktop-container`); `frontend/src/index.css` L345–388.
- **Observed Problem:** On `390×844` mobile, the `260px` desktop sidebar remains rendered side-by-side with `<main className="vyasa-workspace-canvas">`, leaving only `130px` (`x: 260..390`) for page content and clipping text/buttons off the right edge.
- **Reproduction Steps:** Open `http://localhost:5173/atharva-veda/grievance/test-id` at `390×844` viewport.
- **Root Cause:** `.vyasa-sidebar-desktop-container` has zero CSS rules in `frontend/src/index.css` or `packages/ui/src/styles/components.css` to set `display: none` below `1024px`.
- **UX Impact:** Authenticated mobile workspace pages are unusable.
- **Applicability:** Mobile (`<=1024px`, verified at `390px`).
- **Evidence:** Screenshot [grievance-unauth-shell__mobile-390.png](./screenshots/grievance-unauth-shell__mobile-390.png); Playwright bounding box: `sidebarBox.width = 260`, `mainBox.width = 130`.
- **Recommended Resolution Direction:** Define `@media (max-width: 1024px) { .vyasa-sidebar-desktop-container { display: none; } }` and remove redundant `<aside>` wrapper in `WorkspaceShell` or collapse `<aside>` cleanly.

---

### ISS-002 — Nested `WorkspaceShell` Mounts Multiple Headers & Sidebars
- **Severity / Category:** `P0 — Critical` | `Architecture`, `Workshell`, `Navigation`
- **Affected Routes:** `/modules/yajur-veda/anudaan/sanction/:id`; `/atharva-veda/student-records` (when authenticated as Applicant); `/verify/:token` (nested `PublicShell`).
- **Affected Component:** `AnudaanSanctionLetterPage`, `StudentMasterRecordsPage` + `MyStudentRecordPage`, `PublicCertificateVerificationPage`, `AppRoutes`
- **File Path & Code Location:**
  - `frontend/src/App.tsx` L388–394 (`<PublicShell><AnudaanSanctionLetterPage /></PublicShell>`) + `AnudaanSanctionLetterPage.tsx` L87, L109 (`<WorkspaceShell>`)
  - `frontend/src/App.tsx` L622–629 (`<WorkspaceShell><StudentMasterRecordsPage /></WorkspaceShell>`) + `MyStudentRecordPage.tsx` L34, L42, L130 (`<ApplicantLayout>` → `<WorkspaceShell>`)
  - `frontend/src/App.tsx` L437–439 + `PublicCertificateVerificationPage.tsx` L78 (`<PublicShell>`)
- **Observed Problem:** Two `PublicNavbar`/top headers (3 `<header>`/`InstitutionalHeader` elements total) and two `UnifiedSidebar`s render stacked inside each other.
- **Reproduction Steps:** Visit `http://localhost:5173/modules/yajur-veda/anudaan/sanction/test-id` at `1440×900`.
- **Root Cause:** Both route-level wrappers in `App.tsx` and page-level components instantiate shells independently.
- **UX Impact:** Severe visual duplication, wasted vertical/horizontal viewport, disorienting double navigation.
- **Applicability:** Desktop & Mobile.
- **Evidence:** Screenshot [sanction-double-shell__desktop-1440.png](./screenshots/sanction-double-shell__desktop-1440.png); Playwright DOM check: `headersCount: 3`, `sidebarsCount: 2`, `footersCount: 1`.
- **Recommended Resolution Direction:** Enforce a single shell-ownership rule (either route-level via React Router layout `<Outlet />` routes or page-level, never both).

---

### ISS-003 — Unguarded `/atharva-veda/grievance/:id` Exposes Authenticated Shell to Guests
- **Severity / Category:** `P0 — Critical` | `Navigation`, `Workshell`
- **Affected Routes:** `/atharva-veda/grievance/:id`
- **Affected Component:** `AppRoutes`, `ApplicantGrievanceDetailPage`
- **File Path & Code Location:** `frontend/src/App.tsx` L468–470; `ApplicantGrievanceDetailPage.tsx` L88–99.
- **Observed Problem:** Visiting `/atharva-veda/grievance/test-id` while logged out renders `ApplicantLayout` (`WorkspaceShell` with `"Scholar / Authenticated User"` sidebar and `PublicNavbar`) before failing API auth.
- **Reproduction Steps:** Open `http://localhost:5173/atharva-veda/grievance/test-id` in an unauthenticated browser context.
- **Root Cause:** Route is missing `<AuthenticatedRoute>` wrapper in `App.tsx` L468–470.
- **UX Impact:** Exposes mixed public-header + authenticated-sidebar UI and dead error state instead of redirecting to login.
- **Applicability:** Desktop & Mobile.
- **Evidence:** Screenshot [grievance-unauth-shell__desktop-1440.png](./screenshots/grievance-unauth-shell__desktop-1440.png); `audit_journeys.json` (`headersCount: 2`, `sidebarsCount: 1`).
- **Recommended Resolution Direction:** Wrap `/atharva-veda/grievance/:id` in `<AuthenticatedRoute>`.

---

### ISS-004 — Broken Mobile Flex-Direction & Dead Admin Canvas Selector
- **Severity / Category:** `P0 — Critical` | `Workshell`, `Responsiveness`
- **Affected Routes:** `/admin/*`, `/dashboard`, `/profile`, `/atharva-veda/submit`, `/atharva-veda/my-grievances`, `/atharva-veda/assistant-dean/*`, `/atharva-veda/associate-dean/*`
- **Affected Component:** `WorkspaceShell`, `AdminShell`, `AdminSidebar`, `ApplicantLayout`, `VyasaPortalLayout`
- **File Path & Code Location:** `frontend/src/index.css` L346–388; `WorkspaceShell.tsx` L53; `AdminShell.tsx` L38; `AdminSidebar.tsx` L848.
- **Observed Problem:** Mobile media queries apply `flex-direction: column !important` to `.vyasa-admin-layout`, `.vyasa-applicant-workspace-layout`, and `.vyasa-portal-workspace-layout` (outer `WorkspaceShell`), leaving `.vyasa-workspace-body` in horizontal `row` mode. Also `.vyasa-admin-main-canvas` does not match `AdminShell`'s `.vyasa-admin-canvas-inner`.
- **Reproduction Steps:** Inspect CSS rules in `index.css` L346–388 against `WorkspaceShell.tsx` L52–72 and `AdminShell.tsx` L38.
- **Root Cause:** Class name mismatch (`vyasa-admin-main-canvas` vs `vyasa-admin-canvas-inner`) and targeting the outer shell rather than `.vyasa-workspace-body`.
- **UX Impact:** On `<=1024px`, `AdminSidebar`'s mobile bar renders vertically next to `<main>` instead of above it, and mobile canvas padding fails to apply. (Code inspection; authenticated runtime unverified.)
- **Applicability:** Tablet & Mobile (`<=1024px`).
- **Evidence:** Code inspection of `index.css` L346–388, `WorkspaceShell.tsx` L53, `AdminShell.tsx` L38.
- **Recommended Resolution Direction:** Target `.vyasa-workspace-shell > .vyasa-workspace-body` at `<=1024px` and unify canvas padding inside `WorkspaceShell`.

---

### ISS-005 — Floating Mobile Sidebar Toggle Permanently Visible on Desktop Over Sidebar Actions
- **Severity / Category:** `P1 — High` | `Workshell`, `Interaction`
- **Affected Routes:** All `WorkspaceShell` routes using `UnifiedSidebar`
- **Affected Component:** `UnifiedSidebar`
- **File Path & Code Location:** `frontend/src/components/layout/UnifiedSidebar.tsx` L1040–1062.
- **Observed Problem:** A `40×40px` fixed circular hamburger button at `bottom: 18px; left: 18px; z-index: 70` renders on `1440×900` desktop directly on top of the sidebar's `Profile` button.
- **Reproduction Steps:** Load `/atharva-veda/grievance/test-id` or `/modules/yajur-veda/anudaan/sanction/test-id` at `1440×900`.
- **Root Cause:** `.vyasa-sidebar-mobile-toggle` has inline `position: fixed` without `display: none` on desktop (`>1024px`) in CSS.
- **UX Impact:** Obscures `Profile` action and confuses desktop users.
- **Applicability:** Desktop (`>1024px`).
- **Evidence:** Screenshot [grievance-unauth-shell__desktop-1440.png](./screenshots/grievance-unauth-shell__desktop-1440.png); Playwright `hasMobileToggleOnDesktop: true`, `mobileToggleRect: { x: 18, y: 842, width: 40, height: 40 }`.
- **Recommended Resolution Direction:** Hide `.vyasa-sidebar-mobile-toggle` at `min-width: 1025px` (or move mobile drawer trigger into `InstitutionalHeader` on mobile).

---

### ISS-006 — `PublicNavbar` Duplicate `anudaan` Key & Dual Active Nav Highlight
- **Severity / Category:** `P1 — High` | `Navigation`, `Visual consistency`
- **Affected Routes:** All `PublicNavbar` routes (`/`, `/modules/sama-veda*`, `/modules/yajur-veda/anudaan*`, `/phd-admission`, etc.)
- **Affected Component:** `PublicNavbar`
- **File Path & Code Location:** `frontend/src/components/common/PublicNavbar.tsx` L25–26, L231–238, L331–340.
- **Observed Problem:** `PUBLIC_SECTIONS` contains two items with `id: 'anudaan'` (`1. जल्दी आ रहा है` and `2. अनुदान`), triggering two React duplicate-key console errors on every render, highlighting BOTH items simultaneously on `/modules/yajur-veda/anudaan`, and routing `1. जल्दी आ रहा है` to Anudaan.
- **Reproduction Steps:** Open `/modules/yajur-veda/anudaan` or click `1. जल्दी आ रहा है` on `/`.
- **Root Cause:** Leftover placeholder entry `{ id: 'anudaan', label: '1. जल्दी आ रहा है', hash: '' }` shares the same `id` as `{ id: 'anudaan', label: '2. अनुदान' }`.
- **UX Impact:** Broken navigation mental model, visual clutter in navbar, React key reconciliation errors.
- **Applicability:** Desktop & Mobile.
- **Evidence:** Screenshot [anudaan-portal__desktop-1440.png](./screenshots/anudaan-portal__desktop-1440.png); `audit_public_results.json` console error (`Encountered two children with the same key... anudaan`); `comingSoonClickUrl: http://localhost:5173/modules/yajur-veda/anudaan`.
- **Recommended Resolution Direction:** Remove or assign distinct ID/route to the placeholder item (`rig-veda` / `/modules/rig-veda` if intended).

---

### ISS-007 — Inconsistent / Zero Top & Horizontal Canvas Padding Across `WorkspaceShell` Pages
- **Severity / Category:** `P1 — High` | `Workshell`, `Visual consistency`
- **Affected Routes:** `/dashboard`, `/profile`, `/notifications`, `/atharva-veda/*`, `/admin/*`
- **Affected Component:** `WorkspaceShell`, `VyasaPortalLayout`, `ApplicantLayout`, `AdminShell`, and 15+ page components
- **File Path & Code Location:**
  - Zero padding: `WorkspaceShell.tsx` L74–86, `VyasaPortalLayout.tsx` L43–51, `ApplicantLayout.tsx` L40–49, `AdminShell.tsx` L37–46.
  - Inline overrides wiping horizontal padding: `NotificationCenterPage.tsx` L223 (`padding: '32px 0 80px'`), `DeanExecutiveDashboardPage.tsx` L524 (`padding: '32px 0 60px'`), `DeanExecutiveReportsPage.tsx` L382 (`padding: '32px 0 60px'`), `ManagerTriageQueuePage.tsx` L32 (`padding: '40px 0'`), `ManagerClosureQueuePage.tsx` L78 (`padding: '40px 0'`), `AuthorityCasesPage.tsx` L75 (`padding: '40px 0'`), `AssistantDeanGrievanceDetailPage.tsx` L148 (`padding: '36px 0 80px'`).
- **Observed Problem:** Some pages sit flush `0px` against the header and sidebar; others have `20px`, `24px`, `28px`, `32px`, or `40px` top gaps and `0px`, `20px`, `28px`, or `32px` side gaps.
- **Reproduction Steps:** Compare `grievance-unauth-shell__desktop-1440.png` (0px gap) with `VcDirectivesPage.tsx` (20px/32px) and `NotificationCenterPage.tsx` (32px/0px).
- **Root Cause:** `WorkspaceShell` delegates canvas padding to sub-layouts and pages instead of owning a single standardized content frame.
- **UX Impact:** Directly causes "content too close to navbar" and visual jumps between pages.
- **Applicability:** Desktop & Mobile.
- **Evidence:** Screenshot [grievance-unauth-shell__desktop-1440.png](./screenshots/grievance-unauth-shell__desktop-1440.png) + code references above.
- **Recommended Resolution Direction:** Establish uniform canvas padding and max-width inside `WorkspaceShell` (or a single `WorkspaceContentFrame` / `PageContainer` rule without `padding: '... 0'` overrides).

---

### ISS-008 — `AuthenticatedRoute` Redirects All Unauthenticated Users to `/authority/login` & Drops Return URL
- **Severity / Category:** `P1 — High` | `Navigation`
- **Affected Routes:** `/dashboard`, `/profile`, `/notifications`, `/directives`, `/atharva-veda/e-files`, `/atharva-veda/student-records*`, `/atharva-veda/submit`, `/atharva-veda/my-grievances`, `/admin/*`
- **Affected Component:** `AuthenticatedRoute`, `ApplicantRoute`, `AdminRoute`, `AuthorityScopedRoute`, `ManagerRoute`
- **File Path & Code Location:** `frontend/src/components/auth/AuthenticatedRoute.tsx` L22; `ApplicantRoute.tsx` L24; `AdminRoute.tsx` L26; `AuthorityScopedRoute.tsx` L93.
- **Observed Problem:** Unauthenticated visits to `/dashboard` or `/notifications` redirect to `/authority/login` (not `/applicant/login` or gateway); none of the guards pass `state={{ from: location }}`, discarding the user's intended deep link.
- **Reproduction Steps:** Visit `http://localhost:5173/dashboard` or `/notifications` while logged out.
- **Root Cause:** `AuthenticatedRoute` points to `/login` (aliased to `/authority/login` in `App.tsx` L284), and all guards omit `state={{ from: location }}`.
- **UX Impact:** Scholars/applicants are routed to the Authority login screen and lose deep-link context after login.
- **Applicability:** Desktop & Mobile.
- **Evidence:** Playwright `audit_journeys.json`: `dashboardUnauthUrl: "http://localhost:5173/authority/login"`, `notifUnauthUrl: "http://localhost:5173/authority/login"`.
- **Recommended Resolution Direction:** Preserve `state={{ from: location }}` on all guards and route generic unauthenticated `/dashboard`/`/notifications` visits to a neutral portal selector or `/applicant/login` with clear Authority switcher.

---

### ISS-009 — `getRoleDashboardDestination` Routes Applicants to Non-Existent `/applicant/dashboard`
- **Severity / Category:** `P1 — High` | `Navigation`, `Architecture`
- **Affected Routes:** `/applicant/dashboard` (falls through to `*` → `/`)
- **Affected Component:** `config/navigation.ts`
- **File Path & Code Location:** `frontend/src/config/navigation.ts` L610–612; `frontend/src/App.tsx` L343, L1134.
- **Observed Problem:** `getRoleDashboardDestination` returns `/applicant/dashboard` for `auth.isApplicant`, which is not registered in `App.tsx` and bounces to `/` via the wildcard fallback.
- **Reproduction Steps:** Code inspection of `navigation.ts` L611 vs `App.tsx` routes.
- **Root Cause:** Outdated route path left after `/applicant` was canonicalized to `/dashboard`.
- **UX Impact:** Any caller using `navigation.ts`'s `getRoleDashboardDestination` sends applicants to the public landing page instead of `/dashboard`.
- **Applicability:** Desktop & Mobile.
- **Evidence:** `navigation.ts` L610–612 (`return '/applicant/dashboard'`) and `App.tsx` L1134 (`<Route path="*" element={<Navigate to="/" replace />} />`).
- **Recommended Resolution Direction:** Consolidate `getRoleDashboardDestination` into a single utility returning `/dashboard` for applicants.

---

### ISS-010 — `KnowledgeCenter.css` Imported Globally Overrides Inputs, Selects, Tables & `.hidden`
- **Severity / Category:** `P1 — High` | `Architecture`, `Visual consistency`
- **Affected Routes:** Entire application
- **Affected Component:** Global stylesheets, `KnowledgeCenter.css`
- **File Path & Code Location:** `frontend/src/index.css` L3; `frontend/src/admin/pages/knowledge/KnowledgeCenter.css` L44, L304–368.
- **Observed Problem:** `KnowledgeCenter.css` is imported at root in `index.css` and defines unscoped element rules (`input[type="text"]`, `select`, `textarea`, `table`, `thead th`) plus `.hidden { display: none !important; }` and Tailwind-style class names.
- **Reproduction Steps:** Inspect `frontend/src/index.css` L3 and `KnowledgeCenter.css` L44, L304–368.
- **Root Cause:** Admin module stylesheet imported globally without `.vyasa-kc-page` scoping on element/utility selectors.
- **UX Impact:** Unexpected styling collisions across non-admin forms and tables.
- **Applicability:** Desktop & Mobile.
- **Evidence:** Static code inspection of `index.css` L3 and `KnowledgeCenter.css` L304–368.
- **Recommended Resolution Direction:** Scope all element and utility rules inside `.vyasa-kc-page` and import only within Knowledge Centre routes/pages.

---

### ISS-011 — `PhdAssistantPage` & `SamaVedaDashboardPage` Auto-Scroll Away From Top Header on Mount
- **Severity / Category:** `P1 — High` | `Navigation`, `Interaction`
- **Affected Routes:** `/phd-admission`, `/modules/sama-veda` (mobile)
- **Affected Component:** `PhdAssistantPage`, `SamaVedaDashboardPage`
- **File Path & Code Location:** `frontend/src/features/phd-rag/PhdAssistantPage.tsx` L77–78; `frontend/src/modules/sama-veda/pages/SamaVedaDashboardPage.tsx` L98–106.
- **Observed Problem:** On initial visit to `/phd-admission`, the page scrolls down (`mainTop: -575px` desktop, `-1451px` mobile), hiding the navbar and page title. On `/modules/sama-veda` mobile (`390px`/`360px`), initial mount scrolls past the navbar and hero top (`mainTop: -43px`/`-107px`).
- **Reproduction Steps:** Navigate directly to `/phd-admission` (any viewport) or `/modules/sama-veda` (`390×844`).
- **Root Cause:** Unconditional `useEffect` calls `scrollIntoView()` on initial mount rather than only after user-initiated chat submission or tab interaction.
- **UX Impact:** Disorienting initial landing position; users miss the page title and primary context.
- **Applicability:** Desktop & Mobile (`/phd-admission`); Mobile (`/modules/sama-veda`).
- **Evidence:** Screenshots [phd-admission__desktop-1440.png](./screenshots/phd-admission__desktop-1440.png) & [samiksha__mobile-390.png](./screenshots/samiksha__mobile-390.png); Playwright `mainTop: -575` / `-1451` / `-43`.
- **Recommended Resolution Direction:** Gate `scrollIntoView` on explicit user interaction (e.g., after sending a message or clicking a tab).

---

### ISS-012 — Landing Pillar Card (`Anudaan`) Overflows & Clips Silently on 390px/360px Mobile
- **Severity / Category:** `P1 — High` | `Responsiveness`
- **Affected Routes:** `/`
- **Affected Component:** `SignaturePillarsSection`
- **File Path & Code Location:** `frontend/src/features/landing/LandingPage.css` L2943–2950; `frontend/src/index.css` L16–25.
- **Observed Problem:** `.vyasa-pillar-card--anudaan` expands to `404px` on a `390px` viewport (`374px` on `360px`), clipping its right border and `"Operational Domain"` badge.
- **Reproduction Steps:** Open `/` at `390×844` and scroll to `#operational-pillars`.
- **Root Cause:** `@media (max-width: 768px)` sets `grid-template-columns: 1fr` (instead of `minmax(0, 1fr)`), and `overflow-x: hidden` on `html, body, #root` masks the overflow by clipping it.
- **UX Impact:** Cut-off card content on mobile phones.
- **Applicability:** Mobile (`390px`, `360px`).
- **Evidence:** Screenshot [landing-pillars__mobile-390.png](./screenshots/landing-pillars__mobile-390.png); Playwright `pillarCardBox390.width = 404`.
- **Recommended Resolution Direction:** Use `grid-template-columns: minmax(0, 1fr)` and `min-width: 0` on card children.

---

### ISS-013 — `VedicInvocation` 6.8s–9.6s Cold-Load Block + Zero Route-Level Lazy Loading
- **Severity / Category:** `P1 — High` | `Performance`
- **Affected Routes:** `/` and all initial entry routes
- **Affected Component:** `VedicInvocation`, `VedicInvocationWrapper`, `App`
- **File Path & Code Location:** `frontend/src/components/common/VedicInvocation.tsx` L104, L154–158; `frontend/src/App.tsx` L14–87.
- **Observed Problem:** Every fresh browser session is blocked for `9,586ms` measured (`minDuration: 6800ms` + `750ms` fade) behind a full-screen overlay, while `App.tsx` eagerly loads `250` dev resources (`17.73 MB`), including `module-admin` (`922.8 KB` built) and `module-atharva-veda` (`545.0 KB` built).
- **Reproduction Steps:** Open `http://localhost:5173/` in a fresh browser context with empty `sessionStorage`.
- **Root Cause:** Hardcoded `6800ms` minimum wait in `VedicInvocation` and static ES imports for all 50+ routes in `App.tsx`.
- **UX Impact:** Perceived slowness on first visit and slow initial JS parse/FCP (`2,344ms` dev FCP).
- **Applicability:** Desktop & Mobile.
- **Evidence:** Screenshot [cold-load-invocation.png](./screenshots/cold-load-invocation.png); `audit_public_results.json` (`invocationDismissMs: 9586`, `totalTransferBytes: 17728362`, `resourceCount: 250`); `frontend/dist/assets`.
- **Recommended Resolution Direction:** Convert route pages (especially `/admin/*`, Nivaran, Samiksha, Anudaan) to `React.lazy` + `Suspense`, and make `VedicInvocation` non-blocking/skippable or tied strictly to actual hydration readiness.

---

### ISS-014 — Missing Global 401 Session-Expiry Handling in `apiClient.ts`
- **Severity / Category:** `P1 — High` | `Architecture`, `Navigation`
- **Affected Routes:** All authenticated routes
- **Affected Component:** `apiClient`, `AuthContext`
- **File Path & Code Location:** `frontend/src/services/apiClient.ts` L108, L180–196.
- **Observed Problem:** When an access token expires mid-session, `apiClient` throws `ApiError(401)` locally without clearing `AuthContext` or redirecting to login (only `NotificationBellMenu` L41 calls `refreshUser()` on 401).
- **Reproduction Steps:** Static inspection of `apiClient.ts` L108–196 vs `AuthContext.tsx`.
- **Root Cause:** No centralized 401 callback/event between `apiClient` and `AuthContext`.
- **UX Impact:** Users remain stuck inside `WorkspaceShell` seeing per-card 401 errors instead of cleanly transitioning to session-expired sign-in.
- **Applicability:** Desktop & Mobile.
- **Evidence:** Static code inspection of `apiClient.ts` L108–196.
- **Recommended Resolution Direction:** Emit a session-expired event or callback on `401` responses (excluding login endpoints) so `AuthContext` clears state and redirects cleanly.

---

### ISS-015 — `VcDirectivesPage` & `AuthorityDirectivesPage` Split-Pane Grids Lack Mobile Collapse
- **Severity / Category:** `P1 — High` | `Responsiveness`
- **Affected Routes:** `/vc/directives`, `/directives`
- **Affected Component:** `VcDirectivesPage`, `AuthorityDirectivesPage`
- **File Path & Code Location:** `frontend/src/features/vc/pages/VcDirectivesPage.tsx` L454; `frontend/src/features/directives/AuthorityDirectivesPage.tsx` L360.
- **Observed Problem:** Inline `gridTemplateColumns: 'minmax(310px, 370px) minmax(0, 1fr)'` / `'minmax(300px, 360px) minmax(0, 1fr)'` has no CSS class or `@media` rule to stack on narrow screens.
- **Reproduction Steps:** Inspect inline styles at `VcDirectivesPage.tsx` L451–457 and `AuthorityDirectivesPage.tsx` L357–363.
- **Root Cause:** Hardcoded inline CSS grid without responsive class.
- **UX Impact:** On `360px–768px`, the `310px` left pane leaves `<=50px` or overflows horizontally. (Code inspection; authenticated runtime unverified.)
- **Applicability:** Tablet & Mobile (`<=768px`).
- **Evidence:** Static code inspection of both files.
- **Recommended Resolution Direction:** Move split-pane layout to a CSS class with `@media (max-width: 900px) { grid-template-columns: 1fr; }`.

---

### ISS-016 — Competing Pillar Design Languages (3 Palettes, 3 Font Families, Divergent Card/Header Patterns)
- **Severity / Category:** `P2 — Medium` | `Visual consistency`, `Architecture`
- **Affected Routes:** `/` vs `/modules/sama-veda` vs `/modules/yajur-veda/anudaan` vs `/atharva-veda/*` vs `/admin/knowledge-centre/*`
- **Affected Component:** `samiksha.css`, `AnudaanPortalPage.css`, `CaseReview.css`, `KnowledgeCenter.css`, `packages/ui/src/tokens/`
- **File Path & Code Location:** `packages/ui/src/tokens/colors.css`, `samiksha.css` L7–27, `AnudaanPortalPage.css` L1–11, `CaseReview.css` L6–131.
- **Observed Problem:** Modules hardcode separate hex palettes (`#051329`/`#06b6d4` in Samiksha, `#0B2545`/`#B45309`/`--font-heading` in Anudaan, `#1b2a4a` in CaseReview) and duplicate card/header classes (`.nivaran-card`, `.nivaran-case-header`) instead of `@vyasa/ui` tokens and `<Card>`/`<PageHeader>`.
- **Reproduction Steps:** Navigate from `/` to `/modules/sama-veda` to `/modules/yajur-veda/anudaan`.
- **Root Cause:** Each module authored standalone CSS tokens/classes rather than extending `@vyasa/ui` semantic tokens.
- **UX Impact:** Navigating across pillars feels like switching between separate products.
- **Applicability:** Desktop & Mobile.
- **Evidence:** Screenshots [landing__desktop-1440.png](./screenshots/landing__desktop-1440.png), [samiksha__desktop-1440.png](./screenshots/samiksha__desktop-1440.png), [anudaan-portal__desktop-1440.png](./screenshots/anudaan-portal__desktop-1440.png).
- **Recommended Resolution Direction:** Map module accent tokens onto `--vyasa-*` core surface, radius, border, and typography tokens while keeping intentional domain accent colors (Teal for Samiksha, Saffron for Anudaan, Gold/Navy for Nivaran).

---

### ISS-017 — Double Container Padding on `AnudaanPortalPage` (52px–56px Desktop, 44px Side Squeeze on Mobile)
- **Severity / Category:** `P2 — Medium` | `Visual consistency`, `Responsiveness`
- **Affected Routes:** `/modules/yajur-veda/anudaan`
- **Affected Component:** `AnudaanPortalPage`
- **File Path & Code Location:** `frontend/src/modules/yajur-veda/pages/AnudaanPortalPage.tsx` L300–301; `AnudaanPortalPage.css` L7–11, L695–697.
- **Observed Problem:** `AnudaanPortalPage` nests `<div className="anudaan-portal-container">` (`padding: 32px 20px 64px` desktop, `20px 16px` tablet) inside `<PageContainer>` (`padding: 24px 32px 32px 32px` desktop, `16px 12px` mobile).
- **Reproduction Steps:** Visit `/modules/yajur-veda/anudaan` at `1440px` and `390px`.
- **Root Cause:** Redundant container wrapper inside `PageContainer`.
- **UX Impact:** Excessive top/side whitespace squeezing cards on 390px mobile.
- **Applicability:** Desktop & Mobile.
- **Evidence:** Screenshots [anudaan-portal__desktop-1440.png](./screenshots/anudaan-portal__desktop-1440.png) & [anudaan-portal__mobile-390.png](./screenshots/anudaan-portal__mobile-390.png).
- **Recommended Resolution Direction:** Remove outer `<PageContainer>` or drop padding/max-width from `.anudaan-portal-container`.

---

### ISS-018 — Missing Password Recovery Flow on Applicant & Authority Login Pages
- **Severity / Category:** `P2 — Medium` | `Interaction`
- **Affected Routes:** `/applicant/login`, `/authority/login`
- **Affected Component:** `ApplicantLoginPage`, `AuthorityLoginPage`
- **File Path & Code Location:** `frontend/src/features/auth/ApplicantLoginPage.tsx` L255–307; `frontend/src/features/auth/AuthorityLoginPage.tsx`.
- **Observed Problem:** Neither login page provides a "Forgot Password?" link or self-service password reset route.
- **Reproduction Steps:** Inspect `/applicant/login` and `/authority/login` rendered UI and search codebase for `forgot` / `reset-password`.
- **Root Cause:** Feature not implemented in frontend auth routes.
- **UX Impact:** Users who forget credentials have no UI recovery path.
- **Applicability:** Desktop & Mobile.
- **Evidence:** Screenshot [applicant-login__desktop-1440.png](./screenshots/applicant-login__desktop-1440.png); codebase search returned zero password-reset routes.
- **Recommended Resolution Direction:** Add institutional password recovery guidance or self-service reset flow in coordination with backend auth capabilities.

---

### ISS-019 — `AdminDashboardPage` Unmounts `AdminLayout` During Initial Load
- **Severity / Category:** `P2 — Medium` | `Workshell`, `Performance`
- **Affected Routes:** `/admin`
- **Affected Component:** `AdminDashboardPage`
- **File Path & Code Location:** `frontend/src/admin/pages/AdminDashboardPage.tsx` L54–56.
- **Observed Problem:** When `loading === true`, `AdminDashboardPage` returns `<LoadingState />` directly without `<AdminLayout>`, unmounting the persistent header and sidebar until data arrives.
- **Reproduction Steps:** Static inspection of `AdminDashboardPage.tsx` L54–60.
- **Root Cause:** Early return placed before `<AdminLayout>`.
- **UX Impact:** Full-screen layout flash/CLS when navigating to `/admin`.
- **Applicability:** Desktop & Mobile.
- **Evidence:** Code inspection of `AdminDashboardPage.tsx` L54–60.
- **Recommended Resolution Direction:** Render `<LoadingState />` inside `<AdminLayout activeTab="overview">`.

---

### ISS-020 — CSS Property Syntax Errors (`grid-templateColumns`, `justifyContent`) in Module Stylesheets
- **Severity / Category:** `P2 — Medium` | `Visual consistency`
- **Affected Routes:** `/notifications`, `/modules/sama-veda*` (PDF modal)
- **Affected Component:** `NotificationCenterPage`, `SamikshaPdfViewer`
- **File Path & Code Location:** `frontend/src/features/notifications/Notification.css` L46 (`grid-templateColumns`); `frontend/src/modules/sama-veda/styles/samiksha.css` L755 (`justifyContent: center;`).
- **Observed Problem:** CamelCase JS property names inside `.css` files are ignored by CSS parsers, disabling the KPI grid layout in Notification Centre and vertical centering on the Samiksha PDF modal overlay.
- **Reproduction Steps:** Inspect `Notification.css` L46 and `samiksha.css` L755.
- **Root Cause:** React inline-style syntax pasted into CSS files.
- **UX Impact:** Broken KPI strip grid alignment and off-center modal overlay.
- **Applicability:** Desktop & Mobile.
- **Evidence:** Direct file read of `Notification.css` L46 and `samiksha.css` L755.
- **Recommended Resolution Direction:** Change to `grid-template-columns` and `justify-content`.

---

### ISS-021 — Conflicting `getRoleDashboardDestination` & Breadcrumb Targets
- **Severity / Category:** `P2 — Medium` | `Navigation`, `Architecture`
- **Affected Routes:** Breadcrumbs & return buttons across Nivaran/Profile/E-Files
- **Affected Component:** `PageHeader`, `config/navigation.ts`, `NivaranEFilesPage`
- **File Path & Code Location:** `frontend/src/components/common/PageHeader.tsx` L46–70; `frontend/src/config/navigation.ts` L587–617; `NivaranEFilesPage.tsx` L188.
- **Observed Problem:** `PageHeader.tsx` and `navigation.ts` define duplicate `getRoleDashboardDestination` functions returning different routes for Applicants, VCs, and Authorities. `NivaranEFilesPage.tsx` L188 hardcodes `निवारण` breadcrumb to Assistant Dean's dashboard for all non-applicants.
- **Reproduction Steps:** Compare `PageHeader.tsx` L46–70 with `navigation.ts` L587–617 and `NivaranEFilesPage.tsx` L188.
- **Root Cause:** Duplicated helper logic and hardcoded role path.
- **UX Impact:** Breadcrumb clicks can trigger extra redirects or Access Denied screens (e.g., Manager clicking `निवारण` breadcrumb on E-Files).
- **Applicability:** Desktop & Mobile.
- **Evidence:** Static code inspection of the three files.
- **Recommended Resolution Direction:** Single source of truth for role home/pillar destination shared by `PageHeader`, `UnifiedSidebar`, and all breadcrumbs.

---

### ISS-022 — Oversized Public Mobile Header (`144–162px`) & Sub-44px Touch Targets
- **Severity / Category:** `P2 — Medium` | `Responsiveness`, `Accessibility`
- **Affected Routes:** All public routes (`PublicNavbar`)
- **Affected Component:** `PublicNavbar`
- **File Path & Code Location:** `frontend/src/components/common/PublicNavbar.css` L255–271, L561–572, L746–853.
- **Observed Problem:** On `768px`/`390px`, the 2-tier public header reaches `162px`/`157px`. On `390px`/`360px`, `.vyasa-mobile-toggle` is `36×32px` / `34×30px` (`<44×44px`). On desktop, nav links are `22–31px` tall.
- **Reproduction Steps:** Measure `header` and `.vyasa-mobile-toggle` bounding boxes on `/` across `1440px`–`360px`.
- **Root Cause:** Tier 1 stacks university title, accreditation badge, Hindi title, and Kanpur location vertically on `<=768px`; `.vyasa-mobile-toggle` uses `padding: 6px 8px` without `min-width: 44px; min-height: 44px`.
- **UX Impact:** Consumes ~18% of mobile viewport height and fails touch-target ergonomics.
- **Applicability:** Desktop (nav height), Tablet & Mobile.
- **Evidence:** `audit_public_results.json` (`hdrH: 162` at 768px, `smallTargets` `w: 36, h: 32` at 390px, `w: 34, h: 30` at 360px).
- **Recommended Resolution Direction:** Set `min-width: 44px; min-height: 44px` on `.vyasa-mobile-toggle`, compact Tier 1 on mobile, and standardize nav item hit areas.

---

### ISS-023 — Duplicate API Requests on Mount & Uncached Tab/Route Fetches
- **Severity / Category:** `P2 — Medium` | `Performance`, `Network`
- **Affected Routes:** `/`, `/phd-admission`, `/modules/sama-veda*`, `/modules/yajur-veda/anudaan`
- **Affected Component:** `InstitutionalReachSection`, `GrievanceGlanceSection`, `PhdAssistantPage`, `SamaVedaDashboardPage`, `UnifiedSidebar`
- **File Path & Code Location:** `InstitutionalReachSection.tsx` L56–83; `GrievanceGlanceSection.tsx` L56–83; `SamaVedaDashboardPage.tsx` L152–165; `UnifiedSidebar.tsx` L243–278.
- **Observed Problem:** Visitor tracking and stats endpoints fire twice on `/` and `/phd-admission` under `StrictMode`; Samiksha runs 7 parallel fetches on mount without caching; `UnifiedSidebar` re-fetches directive unread counts on every route change despite having an active WebSocket.
- **Reproduction Steps:** Inspect network logs in Playwright on `/` and `/phd-admission`.
- **Root Cause:** Raw `useEffect` `fetch` calls with no in-flight deduplication or stale-while-revalidate cache.
- **UX Impact:** Extra backend load and `"Syncing..."` state flicker on revisit.
- **Applicability:** Desktop & Mobile.
- **Evidence:** `audit_public_results.json` (`duplicateApiCalls` on `/`, `/phd-admission`, `/applicant/register`, `/modules/sama-veda/publications`, `/modules/yajur-veda/anudaan`).
- **Recommended Resolution Direction:** Introduce lightweight request deduplication / cache layer and avoid re-fetching on `pathname` when WebSocket is active.

---

### ISS-024 — `Modal` Lacks Focus Trap, `aria-labelledby`, and Body Scroll Lock; `CommitteesListPage` Uses `window.alert`/`prompt`
- **Severity / Category:** `P2 — Medium` | `Accessibility`, `Interaction`
- **Affected Routes:** All modal workflows + `/atharva-veda/committees` + `/atharva-veda/e-files`
- **Affected Component:** `Modal` (`@vyasa/ui`), `CommitteesListPage`, `NivaranEFilesPage`
- **File Path & Code Location:** `packages/ui/src/components/Modal/Modal.tsx` L12–64; `CommitteesListPage.tsx` L126–158; `NivaranEFilesPage.tsx` L70.
- **Observed Problem:** `@vyasa/ui` `Modal` does not trap `Tab` focus inside the dialog or restore focus on close, whereas `VYASAWisdomModal` implements a custom focus trap. Meanwhile `CommitteesListPage` and `NivaranEFilesPage` still invoke browser-blocking `alert()` and `prompt()`.
- **Reproduction Steps:** Static inspection of `Modal.tsx` and `CommitteesListPage.tsx` L139–157.
- **Root Cause:** Missing focus management in shared `Modal` and unmigrated browser dialogs.
- **UX Impact:** Keyboard users can tab behind open modals; `alert()`/`prompt()` feel jarring and unbranded.
- **Applicability:** Desktop & Mobile.
- **Evidence:** Static code inspection of `Modal.tsx`, `CommitteesListPage.tsx`, `NivaranEFilesPage.tsx`.
- **Recommended Resolution Direction:** Add focus trap + `aria-labelledby` + scroll lock to `@vyasa/ui` `Modal` and replace `alert`/`prompt` with `ConfirmDialog` / `Toast`.

---

### ISS-025 — Orphaned Dark-Theme CSS & Duplicate Components
- **Severity / Category:** `P3 — Low` | `Architecture`
- **Affected Routes:** N/A (codebase clutter)
- **Affected Component:** `styles/index.css`, `components/common/Button.tsx`, `Card.tsx`, `ServicesMenu.tsx`, `ProfileMenu.tsx`, `VyasaPortalSidebar.tsx`, `ApplicantDashboardPage.tsx`, `AuthorityDashboard.tsx`, `NivaranNav.tsx`
- **File Path & Code Location:** `frontend/src/styles/index.css`; `frontend/src/components/common/{Button,Card,ServicesMenu,ProfileMenu}.tsx`; `frontend/src/admin/routes.tsx`.
- **Observed Problem:** Unreferenced legacy files coexist with `@vyasa/ui` and `UnifiedSidebar`.
- **Reproduction Steps:** Search imports across `frontend/src`.
- **Root Cause:** Incomplete cleanup after layout unification phases.
- **UX Impact:** Increases developer confusion and risk of importing wrong `Button`/`Card` (`vy-btn` vs `vyasa-btn`).
- **Applicability:** N/A.
- **Evidence:** Static code inspection (`components/common/index.ts` still re-exports legacy `Button` and `Card`).
- **Recommended Resolution Direction:** Audit and remove/archive dead components once verified unused.

---

### ISS-026 — `AdminSidebar` Logout Does Not Clear Redirect State & `AdminSidebar` Duplicates `Settings`/`Overview` Active State
- **Severity / Category:** `P3 — Low` | `Navigation`, `Interaction`
- **Affected Routes:** `/admin`
- **Affected Component:** `AdminSidebar`
- **File Path & Code Location:** `frontend/src/admin/components/AdminSidebar.tsx` L98–102, L341–344.
- **Observed Problem:** `AdminSidebar` logout omits `sessionStorage.setItem('vyasa_clear_redirect', '1')` (unlike `UnifiedSidebar.tsx` L352), and `System Settings` shares `path: '/admin'` with `Overview`.
- **Reproduction Steps:** Static inspection of `AdminSidebar.tsx` L98–102 & L341–344.
- **Root Cause:** Divergent sidebar implementation instead of shared account footer/logout helper.
- **UX Impact:** Two sidebar items highlight on `/admin`, and post-logout redirect behavior differs from `UnifiedSidebar`.
- **Applicability:** Desktop & Mobile.
- **Evidence:** Static code inspection of `AdminSidebar.tsx`.
- **Recommended Resolution Direction:** Share logout helper with `UnifiedSidebar` and give `System Settings` a dedicated target or remove duplicate `/admin` link.

---

### ISS-027 — Interactive `Card` Missing Keyboard `Enter`/`Space` Activation
- **Severity / Category:** `P3 — Low` | `Accessibility`
- **Affected Routes:** Any view using `<Card onClick={...}>`
- **Affected Component:** `Card` (`@vyasa/ui`)
- **File Path & Code Location:** `packages/ui/src/components/Card/Card.tsx` L32–38.
- **Observed Problem:** Assigns `role="button"` and `tabIndex={0}` when `onClick` is provided, without an `onKeyDown` handler for `Enter` or `Space`.
- **Reproduction Steps:** Static inspection of `Card.tsx` L35–38.
- **Root Cause:** Missing keyboard handler on clickable `div`.
- **UX Impact:** Keyboard-only users cannot activate clickable cards.
- **Applicability:** Desktop & Mobile.
- **Evidence:** `packages/ui/src/components/Card/Card.tsx` L35–38.
- **Recommended Resolution Direction:** Add `onKeyDown` triggering `onClick` on `Enter`/`Space` when `onClick` is passed.

---

### ISS-028 — Existing Frontend Vitest Suite Fails Collection Across All 98 Files
- **Severity / Category:** `P3 — Low` | `Architecture` (Tooling/Verification Gap)
- **Affected Routes:** N/A (test harness)
- **Affected Component:** `frontend/vite.config.ts` / Vitest v5 environment
- **File Path & Code Location:** `frontend/package.json` (`vitest: ^5.0.2`), `frontend/vite.config.ts`.
- **Observed Problem:** Running `npm run --prefix frontend test` fails in all 98 test files at `describe(...)` with `TypeError: Cannot read properties of undefined (reading 'config')`.
- **Reproduction Steps:** Run `npm run --prefix frontend test`.
- **Root Cause:** Test runner/environment incompatibility (not investigated further under strict audit-only rule).
- **UX Impact:** Prevents automated regression verification via `vitest run` until resolved.
- **Applicability:** Test suite.
- **Evidence:** Command output from `npm run --prefix c:\Projects\VYASA test:frontend` (98 failed test files, 0 executed tests).
- **Recommended Resolution Direction:** Resolve Vitest runner configuration before executing Phase 1 refactoring.
