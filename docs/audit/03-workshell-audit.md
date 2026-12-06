# Report 3 — Workshell Deep Audit

**Primary Files Audited:**
- `frontend/src/components/layout/WorkspaceShell.tsx`
- `frontend/src/components/layout/UnifiedSidebar.tsx`
- `frontend/src/components/layout/AdminShell.tsx` & `frontend/src/admin/components/AdminSidebar.tsx`
- `frontend/src/features/applicant/components/ApplicantLayout.tsx` & `ApplicantSidebar.tsx`
- `frontend/src/features/dashboard/components/VyasaPortalLayout.tsx`
- `frontend/src/components/common/Navbar.tsx` & `packages/ui/src/branding/InstitutionalHeader.tsx`
- `frontend/src/index.css` & `packages/ui/src/styles/components.css`

---

## 1. Structural Consistency

### Header & Navigation Dimensions
- **Authenticated Top Bar (`InstitutionalHeader` with `authenticatedMode={true}`):**
  - Renders Tier 1 (`csjmu-top-bar`, `#081726`, `minHeight: 52px`) + `1.5px` antique gold divider (`#b2811a`). Total height ~`53.5px` on desktop.
  - Inside `WorkspaceShell.tsx` (L44-49), `<Navbar />` is wrapped in `<header style={{ flexShrink: 0, zIndex: 50 }}>`, and `Navbar.tsx` (L30) adds `<div className="vyasa-authenticated-header-wrapper" style={{ position: 'sticky', top: 0, zIndex: 60 }}>`, and `InstitutionalHeader.tsx` (L43) adds `style={{ position: 'sticky', top: 0, zIndex: 60 }}` — **three nested sticky/header wrappers** inside a `100vh` `overflow: hidden` flex column where the header doesn't even scroll!
- **Public Header (`PublicNavbar.tsx` + `PublicNavbar.css`):**
  - Measured live heights: **`130px`** at 1440px/1280px (`64px` Tier 1 + `1.5px` divider + `64px` Tier 2), **`162px`** at 768px tablet, **`144px–157px`** at 390px mobile, **`132px–137px`** at 360px mobile. Shrinks to `114px` on desktop when `window.scrollY > 20` (observed on `/phd-admission`).

### Sidebar Dimensions & Nesting Defects
- **Double `<aside>` Nesting:** `WorkspaceShell.tsx` (L63-71) wraps `effectiveSidebar` in `<aside style={{ height: '100%', overflowY: 'auto', flexShrink: 0 }}>`, while `UnifiedSidebar.tsx` (L550) and `AdminSidebar.tsx` (L347) ALSO render `<aside ...>` (`width: '260px'`).
- **Missing Responsive CSS for `UnifiedSidebar`:**
  - `UnifiedSidebar.tsx` (L1043 & L1065) relies on `.vyasa-sidebar-mobile-toggle` and `.vyasa-sidebar-desktop-container`.
  - **Code Search Verification:** Neither class exists in `frontend/src/index.css` or `packages/ui/src/styles/components.css`!
  - **Runtime Consequence (Verified at 1440px & 390px):**
    - On **1440px desktop** (`sanction-double-shell__desktop-1440.png`, `grievance-unauth-shell__desktop-1440.png`), the `40×40px` fixed circular mobile menu button (`bottom: 18px; left: 18px; z-index: 70`) is **permanently visible** and overlaps the sidebar's `Profile` button.
    - On **390px mobile** (`grievance-unauth-shell__mobile-390.png`), `.vyasa-sidebar-desktop-container` stays visible at `width: 260px`, squeezing `.vyasa-workspace-canvas` (`<main>`) into `width: 130px` (`x: 260..390`).
- **Broken Mobile Flex Direction for `AdminLayout`, `ApplicantLayout`, `VyasaPortalLayout`:**
  - `index.css` (L346–388) applies `flex-direction: column !important` to `.vyasa-portal-workspace-layout`, `.vyasa-admin-layout`, and `.vyasa-applicant-workspace-layout` at `max-width: 1024px`.
  - Those classes sit on `WorkspaceShell`'s outer container (`display: flex; flex-direction: column` already!), NOT on `.vyasa-workspace-body` (which is `display: flex` row). Consequently, `<aside>` and `<main>` stay side-by-side on mobile/tablet; in `AdminLayout`, `.vyasa-admin-mobile-bar` becomes a vertical left column beside `<main>`.

### Viewport Width & Overflow
- `WorkspaceShell.tsx` (L35) uses `width: '100vw'` instead of `100%`. On OS/browser configurations with visible classic scrollbars, `100vw` exceeds available document width.
- `WorkspaceShell.tsx` (L33-36) locks `height: '100vh'; overflow: 'hidden'` and places scroll on `<main className="vyasa-workspace-canvas">`. Consequence: `window.scrollY` stays `0`, so `window.scrollTo({ top: 0 })` (used in `AnudaanWizardPage.tsx` L124 and `App.tsx` L114) has **no effect** inside `WorkspaceShell`.

## 2. Content Placement, Padding & Max-Width Inconsistency

`WorkspaceShell`'s `<main>` has **0px padding**, and sub-shells (`VyasaPortalLayout`, `ApplicantLayout`, `AdminShell`) also apply **0px padding** on desktop (plus `index.css` L369 targets `.vyasa-admin-main-canvas`, whereas `AdminShell.tsx` L38 renders `.vyasa-admin-canvas-inner`!). As a result, spacing between the top header/sidebar and page content varies wildly across routes:

| Layout / Page | Container Pattern | Desktop Top Padding | Desktop Horizontal Padding | Max Width |
|---|---|---|---|---|
| `VyasaDashboardPage`, `VyasaProfilePage`, `AssistantDeanDashboardPage`, `AssociateDeanDashboardPage` | `VyasaPortalLayout` + `<div style={{ maxWidth: 1200 }}>` | **0px** | **0px** | `1200px` |
| `ApplicantGrievanceListPage`, `GrievanceSubmitPage`, `MyStudentRecordPage`, `ApplicantGrievanceDetailPage` (applicant) | `ApplicantLayout` (0px desktop; `16px 14px` <=1024px) | **0px** | **0px** | Unconstrained (`100%`) |
| `AdminDashboardPage`, `AuthoritiesPage`, `AdminApplicantsPage`, `SamaOverviewPage`, `PublicationsPage`, `VcAccountManagementPage` | `AdminLayout` → `AdminShell` (`.vyasa-admin-canvas-inner`) | **0px** | **0px** | Unconstrained (`100%`) |
| `KnowledgeDashboardPage`, `DocumentLibraryPage`, etc. | `AdminLayout` + `.vyasa-kc-page.p-6.max-w-7xl.mx-auto` | `24px` | `24px` | `1280px` |
| `NotificationCenterPage`, `DeanExecutiveDashboardPage`, `DeanExecutiveReportsPage` | `WorkspaceShell` + `<PageContainer style={{ padding: '32px 0 60px' }}>` | `32px` | **0px** (inline override wipes `32px`) | `1200px` |
| `ManagerTriageQueuePage`, `ManagerClosureQueuePage`, `AuthorityCasesPage` | `WorkspaceShell` + `<PageContainer style={{ padding: '40px 0' }}>` | `40px` | **0px** (inline override wipes `32px`) | `1200px` |
| `VcDirectivesPage`, `AuthorityDirectivesPage` | `WorkspaceShell` + `<PageContainer style={{ paddingTop: 20, paddingBottom: 28 }}>` | `20px` | `32px` | `1200px` |
| `AssociateDeanGrievanceDetailPage` | `WorkspaceShell` + `<PageContainer>` | `24px` | `32px` | `1200px` |
| `CommitteesListPage`, `NivaranEFilesPage` (authority) | `WorkspaceShell` + `<div>` | `24px` | `20px` | `1200px` |
| `ApplicantDirectoryPage` | `WorkspaceShell` + `<div>` | `24px` | `20px` | `1240px` |
| `ApplicantGrievanceDetailPage` (authority) | `WorkspaceShell` + `<div>` | `24px` | `28px` | Unconstrained (`100%`) |
| `SamaVedaDashboardPage` | `PublicShell` (`WorkspaceShell` if auth) + `.samiksha-root-container` | `24px` | `20px` | `1240px` |
| `AnudaanPortalPage` | `PublicShell` (`WorkspaceShell` if auth) + `PageContainer` + `.anudaan-portal-container` | **`56px`** (`24+32`) | **`52px`** (`32+20`) | `1200px` |

This single table explains why users report that **content sits too close to the navbar/sidebar on some screens and shifts margins/widths on every route change**.

## 3. Navigation Experience Inside Workshell

- **Dashboard → Pillar / Module:**
  - `UnifiedSidebar` has collapsible `निवारण`, `समीक्षा Research`, and `अनुदान` accordions (`UnifiedSidebar.tsx` L624-825).
  - Switching into `/admin/*` swaps `UnifiedSidebar` for `AdminSidebar` (`AdminShell`), which removes `निवारण`, `समीक्षा`, `अनुदान`, `Notifications`, `VC Directives`, and `Guidelines & Help` links and replaces them with a single `← VYASAᴺ Dashboard` pill button + CSJMU seal + Admin CMS sections.
  - Clicking `Settings` in `UnifiedSidebar` (L900) navigates to `/profile` (non-admin) or `/admin` (admin), while clicking `Guidelines & Help` (L903) navigates to `/phd-admission`, which uses `MainLayout` (exiting `WorkspaceShell` completely!).
- **Nested Shell Breakdown:**
  - Visiting `/modules/yajur-veda/anudaan/sanction/:id` mounts `PublicShell` → `WorkspaceShell` (confirmed live: `headersCount: 3`, `sidebarsCount: 2`!).
  - Applicant visiting `/atharva-veda/student-records` mounts `WorkspaceShell` (`App.tsx` L625) → `MyStudentRecordPage` → `ApplicantLayout` → `WorkspaceShell` (double header + double sidebar by code inspection).
- **Back Navigation & Breadcrumbs:**
  - `PageHeader.tsx` exists (`frontend/src/components/common/PageHeader.tsx`) with role-aware breadcrumbs and back button, **but almost no pages use it**: pages hand-code `<nav aria-label="Breadcrumb">` with varying links (`VYASA Dashboard` vs `Dashboard` vs `Back to Dashboard` vs `/modules/atharva-veda/nivaran/...` redirect aliases) and conflicting separators (`›` vs `/`).
- **Active Nav Highlighting Gaps:**
  - In `UnifiedSidebar.tsx` (L446-453), `isPathActive` uses `location.pathname.startsWith(targetPath)`. For `/modules/yajur-veda/anudaan`, ALL sub-routes (`/apply`, `/track`) also highlight `"Incentive Portal"` simultaneously because `'/modules/yajur-veda/anudaan/track'.startsWith('/modules/yajur-veda/anudaan')` is true!
  - In `AdminSidebar.tsx` (L318-324), `Settings` has `path: '/admin'`, so on `/admin` BOTH `Overview` and `System Settings` appear highlighted simultaneously.
