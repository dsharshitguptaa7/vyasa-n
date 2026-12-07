# VYASAᴺ — Phase 2 / P2-C Implementation Report
## Breadcrumbs, Canonical Links & Authenticated Navigation Consistency

**Date:** 2026-12-03  
**Scope:** Strictly **Phase 2 / P2-C** (`NAV-005`, `NAV-008`, `NAV-014`, authenticated `UnifiedSidebar` matching under `NAV-010`, and canonical internal Nivaran links). All Phase 1, P2-A, and P2-B protections remain intact. `WorkspaceShell.tsx`, `PublicShell.tsx`, `<Outlet />` route topology, `NAV-001`, `NAV-009`, `NAV-011` (`AdminSidebar` cleanup), `ISS-028` (Vitest harness), and backend/database files were not modified. No commits or pushes were performed.

---

## 1. NAV Issues Addressed & Modified Files (26 Files)

| Issue | Resolution Summary | Modified Files |
|---|---|---|
| **`NAV-005`** | Replaced hardcoded role-unsafe breadcrumbs, header back buttons, and grievance dossier targets (`my-grievances`, `assistant-dean/dashboard`, `manager/review`, `assistant-dean/grievance`) with role-validated `getNivaranDestination(auth)`, `getRoleDashboardDestination(auth)`, and `getNivaranGrievanceDetailPath(auth, id)`; replaced `onSelectHelp` `/my-grievances` targets on authority dashboards with `/phd-admission`; added `isViceChancellor` handling in `ApplicantGrievanceDetailPage` & `StudentMasterRecordsPage`. | `frontend/src/utils/personaRouting.ts`, `frontend/src/features/dashboard/VyasaProfilePage.tsx`, `frontend/src/features/dashboard/components/VyasaPortalSidebar.tsx`, `frontend/src/modules/atharva-veda/nivaran/pages/{ApplicantGrievanceDetailPage,NivaranEFilesPage,CommitteesListPage,CommitteeWorkspacePage,StudentRecordSearchPage,StudentMasterRecordsPage,AssistantDeanDashboardPage,AssociateDeanDashboardPage,DeanExecutiveDashboardPage}.tsx` |
| **Canonical Links *(NAV-005 related)*** | Normalized internal `navigate(...)` and `<NavLink>` calls from legacy `/modules/atharva-veda/nivaran/*` aliases to canonical `/atharva-veda/*` paths across Nivaran views, navigation bars, workspace cards, and dashboard CTAs (keeping `App.tsx` legacy redirects alive). | `frontend/src/features/dashboard/VyasaDashboardPage.tsx`, `frontend/src/modules/atharva-veda/nivaran/components/{NivaranNav,NivaranWorkspaceCard}.tsx`, `frontend/src/modules/atharva-veda/nivaran/pages/{ApplicantGrievanceListPage,AssociateDeanGrievanceDetailPage,AuthorityCasesPage,GrievanceSubmitPage,ManagerClosureQueuePage,ManagerTriageQueuePage,MyStudentRecordPage,StudentMasterRecordDetailPage}.tsx` |
| **`NAV-008`** | Added `PhdAssistantRouteWrapper` on `/phd-admission` inside `App.tsx` so authenticated users stay inside `<WorkspaceShell currentTab="phd-admission">` while guests retain `<MainLayout currentTab="phd-admission">`; eliminated duplicate `Profile`/`Admin` routing and dual highlighting on `Settings` in `UnifiedSidebar.tsx` by rendering `Settings` only when an explicit `onSelectSettings` handler is passed and excluding `/profile`/`/admin` collision on `itemId === 'settings'`. | `frontend/src/App.tsx`, `frontend/src/components/layout/UnifiedSidebar.tsx` |
| **`NAV-010` *(UnifiedSidebar)*** | Added `/admin/anudaan` to `isInsideAnudaan`, scoped `handleNivaranToggle` / `handleSamikshaToggle` / `handleAnudaanToggle` checks to `!isInside*` so accordion toggles inside a pillar do not eject the user, added `exactMatchPaths` (`/dashboard`, `/admin`, `/profile`, `/phd-admission`, `/modules/yajur-veda/anudaan`, `/admin/anudaan`, `/modules/sama-veda`, `/admin/sama`, `/atharva-veda/workspace`) and `/`-segment prefix matching in `isPathActive`. | `frontend/src/components/layout/UnifiedSidebar.tsx` |
| **`NAV-014`** | Added `safeNavigateBack(navigate, fallbackPath)` in `personaRouting.ts` checking `window.history.state?.idx > 0 && window.history.length > 1`; applied it in `StudentMasterRecordDetailPage.tsx` (error `"← Go Back"` falling back to `getNivaranDestination(auth)` for applicants or `/atharva-veda/student-records` for authorities) and `PageHeader.tsx` (`handleBack` falling back to `roleDashboardPath || '/dashboard'`). | `frontend/src/utils/personaRouting.ts`, `frontend/src/components/common/PageHeader.tsx`, `frontend/src/modules/atharva-veda/nivaran/pages/StudentMasterRecordDetailPage.tsx` |

---

## 2. Root Cause & Before / After Behavior

### A. `NAV-005` (Role-Unsafe Breadcrumbs, Dossier Links & Canonical Paths)
- **Root Cause:** Shared and role-scoped Nivaran views hardcoded `'/modules/atharva-veda/nivaran/my-grievances'` (`ApplicantRoute`-protected), `'/modules/atharva-veda/nivaran/assistant-dean/dashboard'` (`ASSISTANT_DEAN`-protected), `'/modules/atharva-veda/nivaran/assistant-dean/grievance/:id'` (from `DeanExecutiveDashboardPage` ledger clicks), and `'/modules/atharva-veda/nivaran/manager/review/:id'` (Dean/VC fallback in `CommitteeWorkspacePage`). `AssistantDeanDashboardPage` and `AssociateDeanDashboardPage` also passed `onSelectHelp={() => navigate('/modules/atharva-veda/nivaran/my-grievances')}`.
- **Before:** Authorities viewing `ApplicantGrievanceDetailPage`, non-Assistant-Dean authorities clicking `"निवारण"` on E-Files/Committees/Student Records, or Deans/VCs clicking a committee grievance or ledger item were bounced into another tier's Access Denied card.
- **After:** Every breadcrumb, error recovery button, grievance dossier action (`getNivaranGrievanceDetailPath`), and `Back to Dashboard` link resolves safely for the caller's actual persona (`Applicant`, `Manager`, `Assistant Dean`, `Associate Dean`, `Dean`, `Vice Chancellor`, `Admin`) and targets canonical `/atharva-veda/*` routes.

### B. `NAV-008` (`/phd-admission` Shell Ejection & Duplicate Settings Route)
- **Root Cause:** `/phd-admission` in `App.tsx` unconditionally rendered `<MainLayout>`, ejecting authenticated users out of `WorkspaceShell` (`UnifiedSidebar`) when opening `"Guidelines & Help"`. Simultaneously, `UnifiedSidebar.tsx` rendered `"Settings"` pointing to `isAdministrator ? '/admin' : '/profile'`, duplicating `"My Profile"` (`/profile`) or `"Dashboard"` (`/admin`) and activating two sidebar items at once.
- **Before:** Clicking `"Guidelines & Help"` left the authenticated workspace shell; visiting `/profile` lit up both `"My Profile"` and `"Settings"`.
- **After:** Guests on `/phd-admission` keep `<MainLayout>` with `<Footer />` ([phd-admission-authed-desktop.png](file:///c:/Projects/VYASA/docs/optimization/screenshots/phase2-p2c/phd-admission-authed-desktop.png)), while authenticated users stay inside `<WorkspaceShell currentTab="phd-admission">` with only `"Guidelines & Help"` highlighted; duplicate `"Settings"` links are removed (`settingsCount: 0`).

### C. `NAV-010` (`UnifiedSidebar` Active Matching & `isInsideAnudaan`)
- **Root Cause:** `isPathActive` ran `location.pathname.startsWith(targetPath)` for every path except `/dashboard`, `/admin`, and `/profile`, without `/` segment boundaries, causing `/modules/yajur-veda/anudaan` and `/admin/anudaan` overview items to stay highlighted alongside child routes (`/apply`, `/track`, `/sanction/:id`, `/admin/anudaan/config`, `/admin/anudaan/gallery`). `isInsideAnudaan` also omitted `/admin/anudaan`.
- **Before:** Visiting `/modules/yajur-veda/anudaan/apply` or `/admin/anudaan/config` dual-highlighted overview + child items, while `/admin/anudaan/*` collapsed the `अनुदान` accordion.
- **After:** `exactMatchPaths` restricts overview routes to exact matches; detail routes (`/atharva-veda/committees/:id`, `/atharva-veda/student-records/:id`) continue highlighting their parent item via segment-boundary matching (`currentPath.startsWith(\`\${normalizedTarget}/\`)`) ([subroute-active-committees.png](file:///c:/Projects/VYASA/docs/optimization/screenshots/phase2-p2c/subroute-active-committees.png)); `/admin/anudaan*` keeps the `अनुदान` accordion open (`anudaanOpen: true`).

### D. `NAV-014` (Safe Back Navigation on Direct Entry)
- **Root Cause:** `StudentMasterRecordDetailPage.tsx` error `"← Go Back"` and `PageHeader.tsx` `handleBack` called `navigate(-1)` unconditionally even when entering a route directly (`window.history.state?.idx === 0`).
- **Before:** Clicking `"← Go Back"` on a direct-entry 404 could navigate off-app or to an unrelated browser tab history entry.
- **After:** `safeNavigateBack` executes `navigate(-1)` only when `window.history.state?.idx > 0 && window.history.length > 1`, otherwise replacing to a role-safe fallback (`getNivaranDestination(auth)` / `/atharva-veda/student-records` / `roleDashboardPath`).

---

## 3. Build, Runtime & Verification Results

### A. Typecheck & Production Build (`npm run build:frontend`)
- **Command:** `npm run --prefix "c:\Projects\VYASA" build:frontend` (`tsc -b && vite build`)
- **Result:** **Passed** (`exit code 0`, `340 modules transformed`, built in `783ms`, 0 TypeScript errors).

### B. Automated Vitest Suite (`test:frontend`)
- **Scope Note:** Global Vitest failure (`ISS-028` baseline — `TypeError: Cannot read properties of undefined (reading 'config')` during suite collection) remains unchanged and is explicitly out of scope for Phase 2 / P2-C.

### C. Playwright Runtime Verification (Mocked Multi-Role Auth & API against Live Dev Server)
Executed `node "C:\Users\harsh\.gemini\antigravity\brain\7e3260ac-cbc1-4e7e-9a67-30cb11d0fae1\scratch\phase2_p2c_verify.mjs"` (`"ok": true`, **`unexpectedErrorsCount: 0`**, **note:** unmocked `ws://localhost:8000/...` WebSocket handshakes fail with HTTP 403 against the local server when using mock JWTs):
- **`getNivaranGrievanceDetailPath`:** Verified `ASSISTANT_DEAN` → `/atharva-veda/assistant-dean/grievance/G1`, `ASSOCIATE_DEAN` → `/atharva-veda/associate-dean/grievance/G1`, `MANAGER` → `/atharva-veda/manager/review/G1`, `DEAN` / `VC` / `APPLICANT` → `/atharva-veda/grievance/G1`.
- **`NAV-008` (`/phd-admission` & Profile/Admin):**
  - Guest `/phd-admission`: `guestHasWorkspace: 0`, `guestHasSidebar: 0`, `guestHasFooter: 1`.
  - Authenticated `/atharva-veda/submit` → `"Guidelines & Help"` → `/phd-admission`: `authHasWorkspace: 1`, single active item `["Guidelines & Help"]`, `settingsCount: 0`.
- **`NAV-010` (`UnifiedSidebar` live browser React mount + routed `WorkspaceShell`):**
  - Verified exact single active link & `aria-expanded` across all 12 matrix routes (`/modules/yajur-veda/anudaan`, `/apply`, `/track`, `/sanction/SAN-1`, `/admin/anudaan`, `/admin/anudaan/config`, `/admin/anudaan/gallery`, `/modules/sama-veda/publications`, `/admin/sama/import`, `/admin`, `/profile`, `/phd-admission`).
  - Live `WorkspaceShell` detail subroutes (`/atharva-veda/committees/C1`, `/atharva-veda/student-records/S1`): parent item stays uniquely active.
- **`NAV-005` (Multi-role Breadcrumbs & Links):**
  - **Dean** on `/atharva-veda/grievance/GRV-1` renders `WorkspaceShell`, omits `"My Grievances"`, routes `"निवारण Dashboard"` → `/atharva-veda/dean/dashboard`; `"Related Grievance"` inside `/atharva-veda/committees/C1` → `/atharva-veda/grievance/GRV-1`.
  - **VC** on `/atharva-veda/grievance/GRV-1` renders `WorkspaceShell`, `"Back to List"` → `/atharva-veda/dean/dashboard`.
  - **Manager** `"निवारण"` crumb on `/atharva-veda/e-files` → `/atharva-veda/manager/queue`.
  - **Associate Dean** `"निवारण"` crumb on `/atharva-veda/committees` → `/atharva-veda/associate-dean/dashboard`.
  - **Applicant** `VyasaDashboardPage` `"Open निवारण"` CTA → canonical `/atharva-veda/my-grievances`.
- **`NAV-014` (Direct Entry vs In-App History):**
  - Direct-entry 404 `/atharva-veda/student-records/NONEXISTENT`: `"← Go Back"` falls back to `/atharva-veda/student-records` (`ASSISTANT_DEAN`) and `/atharva-veda/my-grievances` (`Applicant`).
  - In-app history (`idxBeforeError: 1` after navigating `/atharva-veda/committees` → `/atharva-veda/student-records`): `safeNavigateBack` restores `/atharva-veda/committees`.
- **Responsive Viewports (`768px`, `390px`):** Authenticated `/phd-admission` keeps `WorkspaceShell` (`workspacePresent: 1`) with `overflow: false` ([phd-admission-authed-390px.png](file:///c:/Projects/VYASA/docs/optimization/screenshots/phase2-p2c/phd-admission-authed-390px.png)).

---

## 4. Next Gate

**Phase 2 / P2-C implementation is complete.** Awaiting acceptance review before proceeding to **P2-D** (`NAV-001`, `NAV-009`, `NAV-011`, etc.).
