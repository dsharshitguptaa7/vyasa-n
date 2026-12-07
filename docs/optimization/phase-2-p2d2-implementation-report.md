# VYASAᴺ — Phase 2 / P2-D2 Implementation Report
## Persistent Workspace Route Migration (`NAV-001` Workspace & Dual-Mode Boundary)

**Date:** 2026-12-03  
**Scope:** Strictly **Phase 2 / P2-D2** (Public auth `PublicOutletLayout`, Dual-Mode `DualModeOutletLayout`, and Workspace persistent `Outlet` route migration in `frontend/src/App.tsx`, building directly on `P2-D1`).  
**Exclusions Enforced:** `/admin*` route tree (`P2-D3`), `AdminSidebar` cleanup (`P2-D4` / `NAV-011`), `ISS-028` (Vitest harness), and backend/database/lockfiles were **not** modified. No commits or pushes performed.

---

## 1. Files Modified in P2-D2 (3 Files)

| File | Role in P2-D2 |
|---|---|
| `frontend/src/components/layout/OutletLayouts.tsx` | Added `PersistentWorkspaceOrGuestOutlet`; updated `DualModeOutletLayout` to check `useShellContext().isInsideWorkspaceShell` and pass `<Outlet />` through cleanly when authenticated inside the shared persistent `WorkspaceShell`; aligned `usePublicTabNavigation` `'innovation'` branch to `/#innovation`. |
| `frontend/src/components/layout/index.ts` | Re-exported `PersistentWorkspaceOrGuestOutlet`. |
| `frontend/src/App.tsx` | Migrated Pure Public auth routes onto `<Route element={<PublicOutletLayout />}>`, migrated Dual-Mode and Authenticated Workspace routes onto `<Route element={<PersistentWorkspaceOrGuestOutlet />}>`, removed per-route inline `<WorkspaceShell>` wrappers, and kept all P2-A role guards, `PhdAssistantRouteWrapper`, `DynamicParamRedirect`, legacy redirects, and `/admin*` routes intact. |

---

## 2. Route Migration Matrix

| Route Group | Routes Included | Persistent Layout Boundary | Unauthenticated Guest Behavior | Authenticated Behavior |
|---|---|---|---|---|
| **Standalone Landing** | `/` (`EcosystemHome`) | Standalone (Unchanged) | Renders `EcosystemHome` (`MainLayout` + hero + invocation) | Same |
| **Pure Public Auth** | `/applicant/login`, `/applicant/register`, `/authority/login` | `<PublicOutletLayout />` | Shared persistent `MainLayout` navbar/footer across auth switching | Redirects to `/dashboard` / preserved `from` via login pages |
| **Dual-Mode Veda Portals** | `/phd-admission`, `/verify/:token`, `/certificates/verify/:token`, `/modules/sama-veda/verify/:token`, `/modules/rig-veda`, `/modules/yajur-veda`, `/modules/yajur-veda/anudaan`, `/modules/yajur-veda/anudaan/apply`, `/modules/yajur-veda/anudaan/track`, `/modules/yajur-veda/anudaan/sanction/:id`, `/modules/sama-veda`, `/modules/sama-veda/:tab`, `/atharva-veda/workspace` | `<PersistentWorkspaceOrGuestOutlet />` → `<DualModeOutletLayout />` (or `PhdAssistantRouteWrapper` / `PublicCertificateVerificationPage`) | `isAuthenticated === false` → `DualModeOutletLayout` renders `PublicShell` (`PublicNavbar` + `Footer`, zero `WorkspaceShell`) | `isAuthenticated === true` → outer `PersistentWorkspaceOrGuestOutlet` mounts ONE `WorkspaceShell`; inner `DualModeOutletLayout` / `PhdAssistantRouteWrapper` passes through via `ShellContext` (`shellCount === 1`) |
| **Authenticated Platform Workspace** | `/dashboard`, `/profile`, `/notifications`, `/vc/directives`, `/directives` | `<PersistentWorkspaceOrGuestOutlet />` + Route Guard (`AuthenticatedRoute`, `VcRoute`) | `PersistentWorkspaceOrGuestOutlet` renders bare `<Outlet />` → per-route P2-A guard redirects to `/applicant/login` or `/authority/login` with full `state.from` (`pathname + search + hash`) | Guard passes inside the SAME persistent `WorkspaceShell` (`UnifiedSidebar`, header, `NotificationBellMenu`, `.vyasa-workspace-canvas`) |
| **Authenticated Atharva Veda (NIVARAN)** | `/atharva-veda/submit`, `/atharva-veda/my-grievances`, `/atharva-veda/grievance/:id`, `/atharva-veda/manager/*`, `/atharva-veda/assistant-dean/*`, `/atharva-veda/associate-dean/*`, `/atharva-veda/dean/*`, `/atharva-veda/e-files`, `/atharva-veda/student-records*`, `/atharva-veda/applicants*`, `/atharva-veda/committees*` | `<PersistentWorkspaceOrGuestOutlet />` + Role Guard (`ApplicantRoute`, `ManagerRoute`, `AuthorityScopedRoute`, `AuthenticatedRoute`) | Guard redirects to `/applicant/login` (applicant/generic) or `/authority/login` (manager/dean/authority) preserving deep-link `state.from` | Guard passes (or renders role denial card) **inside** the SAME persistent `WorkspaceShell` (`shellCount === 1`) |
| **Compatibility & Legacy Redirects** | `/login`, `/register`, `/phd`, `/vyasa-assistant`, `/assistant`, `/authority`, `/applicant`, `/scholar`, `/atharva-veda`, `/anudaan*`, `/sama-veda*`, `/felicitation*`, `/nivaran*`, `/modules/atharva-veda*` | Root `<Routes>` (Unchanged) | Evaluates canonical redirect (with `DynamicParamRedirect` search preservation) before landing in target route group | Same |
| **Institutional Admin Console (`EXCLUDED`)** | `/admin` and all `/admin/*` routes (`App.tsx` lines 738–992) | **Untouched (Unmigrated)** — per-route `<AdminRoute>` + page `<AdminShell>` | Preserved for **P2-D3** | Preserved for **P2-D3** |

---

## 3. Architectural Decisions & Why `PersistentWorkspaceOrGuestOutlet` Was Chosen

1. **Preserving Role-Specific Login Portals & Dual-Mode Access Under One Shared Shell:**
   - Moving `<AuthenticatedRoute>` above a grouped `<Route>` would have forced Manager, Dean, and VC deep links to `/applicant/login` or stripped unauthenticated access from Dual-Mode portals (`/phd-admission`, `/modules/*`).
   - Instead, `PersistentWorkspaceOrGuestOutlet` reads `useAuth().isAuthenticated`:
     - When `isAuthenticated === false`, it renders `<Outlet />` directly so each route hits its exact P2-A guard (`ApplicantRoute`, `ManagerRoute`, `AuthorityScopedRoute`, `VcRoute`, `AuthenticatedRoute`) or guest `DualModeOutletLayout` (`PublicShell`) unchanged.
     - When `isAuthenticated === true`, it wraps the entire Workspace + Dual-Mode tree in ONE `<WorkspaceShell>` (`ShellPresenceProvider`), and inner `DualModeOutletLayout` / `PhdAssistantRouteWrapper` / per-page `WorkspaceShell` / `ApplicantLayout` / `VyasaPortalLayout` instances detect `isInsideWorkspaceShell === true` via `ShellContext` (implemented in P2-D1) and pass children through with **zero** nested shells.

2. **Preserving Page-Specific Sidebar Callbacks (`ShellContext`):**
   - Pages like `VyasaDashboardPage`, `ApplicantGrievanceListPage`, `VyasaProfilePage`, and `NotificationCenterPage` continue registering local handlers (`onOpenHelp`, `onSelectProfile`, `onSelectSettings`) with the single outer `UnifiedSidebar` via `useRegisterShellCallbacks` cleanly, while pages without local `onOpenHelp` fall back to navigating to `/phd-admission` inside the same persistent shell.

---

## 4. Before vs. After Shell Ownership

```text
BEFORE (Per-Page Shell Mounting):
  Route A (/dashboard)             -> WorkspaceShell #1 -> UnifiedSidebar #1 -> Navbar #1 -> Bell #1 -> Canvas #1
  -- navigate('/notifications') -> [UNMOUNT #1 + CLOSE WS + REMOUNT #2]
  Route B (/notifications)         -> WorkspaceShell #2 -> UnifiedSidebar #2 -> Navbar #2 -> Bell #2 -> Canvas #2
  -- navigate('/phd-admission') -> [UNMOUNT #2 + REMOUNT #3]
  Route C (/phd-admission)         -> WorkspaceShell #3 -> UnifiedSidebar #3 -> Navbar #3 -> Bell #3 -> Canvas #3

AFTER P2-D2 (Persistent Outlet Boundary):
  PersistentWorkspaceOrGuestOutlet (authenticated)
    └── ONE WorkspaceShell + UnifiedSidebar + Navbar + NotificationBellMenu + <main.vyasa-workspace-canvas>
          └── <Outlet /> swaps ONLY active page body:
                /dashboard <-> /atharva-veda/* <-> /notifications <-> /profile <-> /phd-admission <-> /modules/*
```

---

## 5. Verification Results (Typecheck, Build & Playwright Runtime Suite)

> **Mocked Auth/API Note:** Live backend database credentials were not used during browser automation; the Playwright verification suite (`phase2_p2d2_verify.mjs`) stubbed `/api/**` and `window.WebSocket` at the browser context boundary using Vite dev server (`http://localhost:5173`, React `<StrictMode>` active in `main.tsx`) across four personas (`applicant`, `vice_chancellor`, `manager`, `assistantDean`, `super_admin`, plus unauthenticated guest). Live server API calls were not executed.

### A. Typecheck & Production Build (`npm run build:frontend`)
- **Command:** `npm run --prefix "c:\Projects\VYASA" build:frontend` (`tsc -b && vite build`)
- **Result:** **Passed** (`exit code 0`, `342` modules transformed, built in `2.29s`, `0` TypeScript or bundler errors).

### B. Applicant Workspace & Help Tour (Desktop `1440x900`)
Route sequence executed: `/dashboard` → `/atharva-veda/my-grievances` → `/atharva-veda/submit` → `/notifications` → `/profile` → `/notifications` → `/phd-admission` → Browser Back (`/notifications`) → Browser Forward (`/phd-admission`) → Logout.

- **DOM Identity Evidence (`===` exact element reference across all 8 post-mount checks):**
  - `shellCount: 1` on every step (zero duplicate/nested shells).
  - `sameShell: true`, `sameSidebar: true`, `sameHeader: true`, `sameBell: true`, `sameCanvas: true` on every single navigation and browser Back/Forward transition.
- **Canvas Scroll Reset (`NAV-009`):** Scrolled `.vyasa-workspace-canvas` on `/dashboard` (`scrollTop: 276`), automatically reset to `scrollTop: 0` on `/atharva-veda/my-grievances` and every subsequent route transition; `overflow: false` throughout.
- **Page-Specific Callbacks & Logout:** Sidebar `Guidelines & Help` opened page modals on `/dashboard`, `/atharva-veda/my-grievances`, and `/profile`, while `/notifications` navigated cleanly to `/phd-admission` inside the same shell. Logout cleared session, set `sessionStorage.vyasa_clear_redirect === '1'`, and redirected to `/applicant/login`.
- **Notification Summary Request Delta:** `notifDelta === 0` on `/atharva-veda/my-grievances`, `/atharva-veda/submit`, `/profile`, `/phd-admission`, and Forward `/phd-admission` (no `NotificationBellMenu` remount). `notifDelta === 2` occurred only when mounting `NotificationCenterPage` itself at `/notifications` (which explicitly calls `getSummary()`, multiplied by 2 in React dev `<StrictMode>`).

### C. Vice Chancellor Lifecycle & WebSocket Persistence Tour (Desktop `1440x900`)
Route sequence executed: `/dashboard` → `/atharva-veda/dean/dashboard` → `/atharva-veda/dean/reports` → `/atharva-veda/committees` → `/atharva-veda/e-files` → `/atharva-veda/student-records` → `/phd-admission` → `/modules/yajur-veda/anudaan`.

- **DOM Identity Evidence:** `shellCount: 1`, `sameShell: true` across all 7 route transitions (including dual-mode `/phd-admission` and `/modules/yajur-veda/anudaan`); `sameSidebar`, `sameHeader`, `sameBell`, `sameCanvas` verified `true` on steps 1–6.
- **WebSocket & Polling Lifecycle Evidence:**
  - Initial `/dashboard` mount opened `wsOpens: 3`, `wsCloses: 0`, `wsTicket: 2`, `notificationSummary: 4` (under dev `<StrictMode>`).
  - Across **all 7 subsequent route transitions** (`dean/dashboard`, `dean/reports`, `committees`, `e-files`, `student-records`, `phd-admission`, `modules/yajur-veda/anudaan`): `wsOpens` remained constant at `3`, `wsCloses` remained `0`, `wsTicket` remained `2` (zero extra ticket fetches), and `notificationSummary` remained `4` (zero extra summary fetches).

### D. Route Guards, Deep-Link Preservation, Reload & Dual-Mode Guest Checks
- **Role Guards Inside Persistent Shell:**
  - `manager` visiting `/atharva-veda/my-grievances` rendered `"Applicant Role Required"` inside the persistent `WorkspaceShell` (`shellCount === 1`).
  - `assistantDean` visiting `/atharva-veda/associate-dean/dashboard` rendered `"Access Denied"` inside the persistent `WorkspaceShell` (`shellCount === 1`).
- **Direct Reload:** Reloading `/atharva-veda/e-files` rendered cleanly with `shellCount === 1`.
- **Guest Deep-Link Redirects & Legacy Params:**
  - `/atharva-veda/manager/queue?sort=sla#top` → redirected to `/authority/login` with `state.from === '/atharva-veda/manager/queue?sort=sla#top'`.
  - `/atharva-veda/submit?cat=1#form` → redirected to `/applicant/login` with `state.from === '/atharva-veda/submit?cat=1#form'`.
  - `/modules/atharva-veda/nivaran/grievance/GRV-1?tab=docs` → redirected through `DynamicParamRedirect` to `/applicant/login` with `state.from === '/atharva-veda/grievance/GRV-1?tab=docs'`.
- **Guest Dual-Mode Chrome:** `/phd-admission`, `/modules/yajur-veda/anudaan`, `/modules/sama-veda` each rendered `wsCount: 0` (zero `WorkspaceShell`) and `footerCount: 1` (`PublicShell` / `MainLayout`).

### E. Mobile Viewports (`390x844`, `768x900`) & Accessibility
- Both viewports had `overflow: false` (zero horizontal scroll).
- Mobile sidebar toggle button measured `44x44px`; close button measured `44x44px`.
- Pressing `Escape` closed the mobile drawer and restored focus to `.vyasa-sidebar-mobile-toggle` (`focusRestored: true`).

### F. Zero Console / Page Errors & Admin Non-Regression
- `consoleErrorsCount: 0`, `consoleErrors: []` across the full automated suite.
- Visiting `/admin` as `super_admin` confirmed `adminShellCount: 1`, `adminSidebarCount: 1` cleanly (no `/admin*` routes were migrated in P2-D2).

### G. Known Limitations & Test Scope Notes
- **Vitest (`ISS-028`):** Global Vitest collection baseline remains pre-existing and out of scope for P2-D2.
- **Auth/API Mocking:** Automated Playwright assertions above ran against mocked `/api/**` and mocked `WebSocket` constructors on localhost Vite dev server rather than a live PostgreSQL/FastAPI session.

---

## 6. Confirmation of Scope Stoppage
- All **P2-D2** Workspace, Public-Auth, and Dual-Mode route migrations are complete and verified.
- **No `/admin*` routes were migrated** (`P2-D3`), **no `AdminSidebar` changes were made** (`P2-D4` / `NAV-011`), and **no commits/pushes were performed**.
- Ready for review before authorizing **P2-D3**.
