# VYASAᴺ — Phase 2 / P2-D3 Implementation Report
## Persistent Admin Route Migration (`NAV-001` Admin Control Plane Boundary)

**Date:** 2026-12-04  
**Scope:** Strictly **Phase 2 / P2-D3** (Persistent `<AdminOutletLayout />` route migration for `/admin` and all `/admin/*` routes in `frontend/src/App.tsx`).  
**Exclusions Enforced:** `NAV-011` (`AdminSidebar` navigation hygiene, duplicate Overview/System Settings, submenu structure, active matching, and `minHeight: '40px'` toggle touch target) was **not** modified and remains reserved for **P2-D4**. `ISS-028` (Vitest harness), backend/database files, and lockfiles were **not** modified. No commits or pushes performed.

---

## 1. Files Modified in P2-D3 (2 Files)

| File | Role in P2-D3 |
|---|---|
| `frontend/src/components/layout/OutletLayouts.tsx` | Updated `AdminOutletLayout` to check `useAuth().isAuthenticated`: mounts ONE persistent `<AdminShell>` (wrapping `<WorkspaceShell>` + `<AdminSidebar>` + header + `NotificationBellMenu` + `.vyasa-admin-canvas-inner`) while authenticated, and delegates unauthenticated visits directly to `<AdminRoute>` as bare `<Outlet />` without flashing an admin sidebar/shell before redirecting to `/authority/login`. |
| `frontend/src/App.tsx` | Imported `AdminOutletLayout`; migrated all 29 active `/admin` and `/admin/*` routes into `<Route element={<AdminOutletLayout />}>` while preserving every per-route `<AdminRoute allowedRoles={...} requiredPermission={...}>` wrapper; updated `DynamicParamRedirect` to preserve both `location.search` and `location.hash`; migrated `/admin/audit-logs` redirect to `<DynamicParamRedirect to={() => '/admin/atharva/audit-logs'} />`. |

---

## 2. Complete Admin Route Migration Matrix

All **29 active Admin routes** and **1 Admin legacy redirect** in `frontend/src/App.tsx` were audited and migrated cleanly (0 excluded Admin routes):

| Route | Group | Guard Preserved | Shell Ownership | Unauthenticated | Authenticated (Allowed Role) | Authenticated (Unauthorized Role) |
|---|---|---|---|---|---|---|
| `/admin/audit-logs` | Legacy Redirect | None (`DynamicParamRedirect`) | Root `<Routes>` redirect → `/admin/atharva/audit-logs` (preserves query + hash) | Lands on `/admin/atharva/audit-logs` → `/authority/login` | Lands on `/admin/atharva/audit-logs` inside persistent `AdminShell` | Lands on `/admin/atharva/audit-logs` → `Access Denied` |
| `/admin` | Core Governance | `<AdminRoute>` | `<AdminOutletLayout>` (outer `AdminShell`, inner `AdminLayout` passes through) | Redirects to `/authority/login` with `state.from` (0 shell flash) | Renders inside ONE persistent `AdminShell` (even during `loading`) | Shows `Administrative Control Plane Restricted` inside `AdminShell` |
| `/admin/vc` | Core Governance | `<AdminRoute allowedRoles={['super_admin']}>` | `<AdminOutletLayout>` | Redirects to `/authority/login` with `state.from` | Persistent `AdminShell` across `loading` and loaded states | Shows `Access Denied` inside persistent `AdminShell` |
| `/admin/atharva/authorities` | Atharva Admin | `<AdminRoute>` | `<AdminOutletLayout>` + `ShellContext` (`onAddAuthority`) | Redirects to `/authority/login` | Persistent `AdminShell`; `AdminSidebar` `Add Authority` opens modal via `ShellContext` | Shows `Access Denied` inside persistent `AdminShell` |
| `/admin/atharva/applicants` | Atharva Admin | `<AdminRoute>` | `<AdminOutletLayout>` | Redirects to `/authority/login` | Persistent `AdminShell` | Shows `Access Denied` |
| `/admin/atharva/applicants/:userId` | Atharva Admin | `<AdminRoute>` | `<AdminOutletLayout>` | Redirects to `/authority/login` | Persistent `AdminShell` (survives direct reload) | Shows `Access Denied` |
| `/admin/atharva/subject-clusters` | Atharva Admin | `<AdminRoute>` | `<AdminOutletLayout>` | Redirects to `/authority/login` | Persistent `AdminShell` | Shows `Access Denied` |
| `/admin/atharva/subjects` | Atharva Admin | `<AdminRoute>` | `<AdminOutletLayout>` | Redirects to `/authority/login` | Persistent `AdminShell` | Shows `Access Denied` |
| `/admin/atharva/grievance-clusters` | Atharva Admin | `<AdminRoute>` | `<AdminOutletLayout>` | Redirects to `/authority/login` | Persistent `AdminShell` | Shows `Access Denied` |
| `/admin/atharva/categories` | Atharva Admin | `<AdminRoute>` | `<AdminOutletLayout>` | Redirects to `/authority/login` | Persistent `AdminShell` | Shows `Access Denied` |
| `/admin/atharva/audit-logs` | Atharva Admin | `<AdminRoute>` | `<AdminOutletLayout>` | Redirects to `/authority/login` | Persistent `AdminShell` (preserves `?action=...#hash`) | Shows `Access Denied` |
| `/admin/sama` | Sama CMS | `<AdminRoute allowedRoles={['super_admin', 'administrator', 'sama_content_admin', 'sama_content_editor']}>` | `<AdminOutletLayout>` | Redirects to `/authority/login` | Persistent `AdminShell` | Shows `Access Denied` |
| `/admin/sama/publications` | Sama CMS | Same 4 roles | `<AdminOutletLayout>` | Redirects to `/authority/login` | Persistent `AdminShell` | Shows `Access Denied` |
| `/admin/sama/authors` | Sama CMS | Same 4 roles | `<AdminOutletLayout>` | Redirects to `/authority/login` | Persistent `AdminShell` | Shows `Access Denied` |
| `/admin/sama/bulletins` | Sama CMS | Same 4 roles | `<AdminOutletLayout>` | Redirects to `/authority/login` | Persistent `AdminShell` | Shows `Access Denied` |
| `/admin/sama/certificates` | Sama CMS | Same 4 roles | `<AdminOutletLayout>` | Redirects to `/authority/login` | Persistent `AdminShell` | Shows `Access Denied` |
| `/admin/sama/cam-projects` | Sama CMS | Same 4 roles | `<AdminOutletLayout>` | Redirects to `/authority/login` | Persistent `AdminShell` | Shows `Access Denied` |
| `/admin/sama/spotlights` | Sama CMS | Same 4 roles | `<AdminOutletLayout>` | Redirects to `/authority/login` | Persistent `AdminShell` | Shows `Access Denied` |
| `/admin/sama/import` | Sama CMS | `<AdminRoute allowedRoles={['super_admin', 'administrator', 'sama_content_admin']}>` | `<AdminOutletLayout>` | Redirects to `/authority/login` | Persistent `AdminShell` | Shows `Access Denied` |
| `/admin/anudaan` | Anudaan CMS | `<AdminRoute allowedRoles={['super_admin', 'administrator', 'anudaan_admin', 'anudaan_finance_officer']} requiredPermission="anudaan:finance:manage">` | `<AdminOutletLayout>` | Redirects to `/authority/login` | Persistent `AdminShell` | Shows `Required permission: anudaan:finance:manage` inside `AdminShell` |
| `/admin/anudaan/felicitations` | Anudaan CMS | Same 4 roles + `anudaan:finance:manage` | `<AdminOutletLayout>` | Redirects to `/authority/login` | Persistent `AdminShell` | Shows `Access Denied` |
| `/admin/anudaan/gallery` | Anudaan CMS | `<AdminRoute allowedRoles={['super_admin', 'administrator', 'anudaan_admin', 'anudaan_gallery_editor']} requiredPermission="anudaan:gallery:edit">` | `<AdminOutletLayout>` | Redirects to `/authority/login` | Persistent `AdminShell` | Shows `Access Denied` |
| `/admin/anudaan/config` | Anudaan CMS | `<AdminRoute allowedRoles={['super_admin', 'administrator', 'anudaan_admin']} requiredPermission="anudaan:config:manage">` | `<AdminOutletLayout>` | Redirects to `/authority/login` | Persistent `AdminShell` | Shows `Access Denied` |
| `/admin/knowledge-centre` | AI Knowledge | `<AdminRoute allowedRoles={['super_admin']}>` | `<AdminOutletLayout>` | Redirects to `/authority/login` | Persistent `AdminShell` | Shows `Access Denied` |
| `/admin/knowledge-centre/documents` | AI Knowledge | `<AdminRoute allowedRoles={['super_admin']}>` | `<AdminOutletLayout>` | Redirects to `/authority/login` | Persistent `AdminShell` | Shows `Access Denied` |
| `/admin/knowledge-centre/upload` | AI Knowledge | `<AdminRoute allowedRoles={['super_admin']}>` | `<AdminOutletLayout>` | Redirects to `/authority/login` | Persistent `AdminShell` | Shows `Access Denied` |
| `/admin/knowledge-centre/documents/:documentId` | AI Knowledge | `<AdminRoute allowedRoles={['super_admin']}>` | `<AdminOutletLayout>` | Redirects to `/authority/login` | Persistent `AdminShell` across `loading`, error (`invalid UUID`/`404`), & loaded views | Shows `Access Denied` |
| `/admin/knowledge-centre/approvals` | AI Knowledge | `<AdminRoute allowedRoles={['super_admin']}>` | `<AdminOutletLayout>` | Redirects to `/authority/login` | Persistent `AdminShell` | Shows `Access Denied` |
| `/admin/knowledge-centre/processing` | AI Knowledge | `<AdminRoute allowedRoles={['super_admin']}>` | `<AdminOutletLayout>` | Redirects to `/authority/login` | Persistent `AdminShell` | Shows `Access Denied` |
| `/admin/knowledge-centre/failed` | AI Knowledge | `<AdminRoute allowedRoles={['super_admin']}>` | `<AdminOutletLayout>` | Redirects to `/authority/login` | Persistent `AdminShell` | Shows `Access Denied` |

---

## 3. Before vs. After Admin Shell Architecture

```text
BEFORE P2-D3 (Per-Route AdminShell Mounting):
  /admin                  -> AdminRoute -> AdminDashboardPage (no shell while loading -> AdminLayout -> AdminShell #1 -> WorkspaceShell #1 -> AdminSidebar #1)
  -- navigate('/admin/vc') -> [UNMOUNT AdminShell #1 + WorkspaceShell #1 + AdminSidebar #1 + Header #1 + Bell #1]
  /admin/vc               -> AdminRoute -> VcAccountManagementPage -> AdminLayout -> AdminShell #2 -> WorkspaceShell #2 -> AdminSidebar #2
  -- navigate('/admin/knowledge-centre/documents/:id') -> [UNMOUNT #2 -> REMOUNT #3 across loading/error/data]

AFTER P2-D3 (Persistent AdminOutletLayout Boundary):
  <Route element={<AdminOutletLayout />}>  (renders <AdminShell> when isAuthenticated === true)
    └── ONE AdminShell + ONE WorkspaceShell + ONE AdminSidebar + ONE Header + ONE NotificationBellMenu + ONE .vyasa-workspace-canvas + ONE .vyasa-admin-canvas-inner
          └── <Outlet /> swaps ONLY the active AdminRoute + page body:
                /admin <-> /admin/vc <-> /admin/atharva/* <-> /admin/sama/* <-> /admin/anudaan/* <-> /admin/knowledge-centre/*
                (Page-level <AdminLayout> detects isInsideAdminShell === true via ShellContext,
                 registers callbacks like onAddAuthority cleanly, and passes <>{children}</> through with ZERO nested shells.)
```

- **Standalone Test Preservation:** Existing Admin page unit tests that mount pages outside `<AdminOutletLayout>` (where `isInsideAdminShell === false` or `AdminLayout` is mocked) continue to render `<AdminLayout>` identically with zero changes required to individual page files.

---

## 4. Verification Results & Mandatory Evidence

> **Mocked Auth/API Note:** Live backend database credentials were not executed; the Playwright verification suite (`phase2_p2d3_verify.mjs`) stubbed `/api/**` and `window.WebSocket` at the Chromium context boundary against the local Vite dev server (`http://localhost:5173`, React `<StrictMode>` active in `main.tsx`).

### A. TypeScript Typecheck & Production Build (`npm run build:frontend`)
- **Command:** `npm run --prefix "c:\Projects\VYASA" build:frontend` (`tsc -b && vite build`)
- **Result:** **Passed** (`exit code 0`, `354` modules transformed, built in `725ms`, `0` TypeScript or bundler errors).

### B. `AdminShell`, `WorkspaceShell`, and `AdminSidebar` Mount-Count & DOM Identity Evidence
Across the 28-transition `super_admin` tour covering **all 5 Admin route groups** (`/admin` → `/admin/vc` → `/admin/atharva/{authorities, applicants, categories, subject-clusters, subjects, grievance-clusters, audit-logs}` → `/admin/sama/{, publications, authors, bulletins, certificates, cam-projects, spotlights, import}` → `/admin/anudaan/{, felicitations, gallery, config}` → `/admin/knowledge-centre/{, documents, upload, approvals, processing, failed}` → `/admin/atharva/applicants/app-1` → `/admin/knowledge-centre/documents/00000000-0000-0000-0000-000000000001`):
- `adminShellCount === 1` at every single route.
- `workspaceShellCount === 1` at every single route.
- `adminSidebarCount === 1` at every single route.
- `adminInnerCount === 1` (`.vyasa-admin-canvas-inner`) at every single route (zero duplicate/nested shells).
- Strict JavaScript reference identity (`===`) remained `true` across all 28 transitions + Browser Back (`/admin/atharva/authorities`) + Browser Forward (`/admin`):
  - `sameAdminShell: true`
  - `sameWorkspaceShell: true`
  - `sameSidebar: true`
  - `sameHeader: true`
  - `sameBell: true`
  - `sameCanvas: true`
  - `sameAdminInner: true`
- **WebSocket & Notification Polling:** `wsOpensDelta === 0`, `wsClosesDelta === 0`, and `notifications/summary` delta `=== 0` across every single Admin route transition.
- **Horizontal Overflow:** `overflow: false` on every route at `1440×900`, `768×900`, and `390×844`.

### C. Loading, Error State & Direct URL Refresh Verification
- **`AdminDashboardPage` Loading State:** With `/api/v1/admin/atharva/summary` delayed by `400ms`, `"Loading institutional governance console..."` rendered inside the single persistent shell (`adminShellCount: 1`, `workspaceShellCount: 1`, `adminSidebarCount: 1`).
- **`DocumentDetailPage` Error States Inside Persistent Shell:**
  - `/admin/knowledge-centre/documents/invalid-id` rendered `"Invalid Document Identifier"` with `sameAdminShell: true`, `sameWorkspaceShell: true`, `sameSidebar: true`, `sameHeader: true`, `sameCanvas: true`.
  - `/admin/knowledge-centre/documents/00000000-0000-0000-0000-000000000404` (`404`) rendered `"Document Not Found"` with `sameAdminShell: true`, `sameWorkspaceShell: true`, `sameSidebar: true`, `sameHeader: true`, `sameCanvas: true`. *(Expected HTTP 404 resource console message during the explicit 404 test case was filtered; all other console/page error counts were `0`.)*
- **Direct URL Navigation & Hard Browser Refresh (`page.reload()`):** Verified on `/admin/vc`, `/admin/atharva/authorities`, `/admin/sama/publications`, `/admin/anudaan/gallery`, and `/admin/knowledge-centre/documents/not-a-uuid` — every reload rendered `adminShellCount: 1`, `workspaceShellCount: 1`, `adminSidebarCount: 1`.
- **Legacy Admin Redirect (`/admin/audit-logs?action=UPDATE#top`):** Redirected cleanly to `/admin/atharva/audit-logs?action=UPDATE#top` preserving both query and hash parameters.

### D. Role & Permission Verification Matrix
| Persona / Role | Test Case | Observed Outcome |
|---|---|---|
| **Guest** (unauthenticated) | Visit `/admin/vc?tab=audit#sec` | Redirected to `/authority/login` preserving `state.from === '/admin/vc?tab=audit#sec'` with `guestShellCount === 0` (zero shell flash). |
| **`applicant`** | Visit `/admin` | `AdminRoute` rendered `"Administrative Control Plane Restricted"` (`Access Denied`). |
| **`sama_content_admin`** | `/admin/sama` → `/admin/sama/import` → `/admin/vc` | Navigated `/admin/sama` → `/admin/sama/import` cleanly inside ONE persistent `AdminShell`; `/admin/vc` rendered `Access Denied` inside the SAME persistent `AdminShell` (`sameShellPreserved: true`). |
| **`anudaan_gallery_editor`** (`anudaan:gallery:edit`) | `/admin/anudaan/gallery` → `/admin/anudaan` | Allowed on `/admin/anudaan/gallery`; `/admin/anudaan` rendered `"Required permission: anudaan:finance:manage"` inside the single `AdminShell` (`adminShellCount === 1`). |
| **`super_admin`** | Full 28-route Admin tour | All Core, Atharva, Sama, Anudaan, and Knowledge Centre routes accessible inside one persistent `AdminShell`. |

### E. `Add Authority` Callback & Logout Lifecycle Verification
- **`Add Authority` Callback (`ShellContext`):** On `/admin/atharva/authorities`, clicking `"Add Authority"` inside the persistent `AdminSidebar` opened the `"Provision Institutional Authority"` modal (`modalOpenedSameShell: true`, `sameAdminShell: true`). Navigating away to `/admin` unregistered the callback cleanly (`cleanedUpOnLeave: true`, `sameAdminShell: true`).
- **Logout Lifecycle:** Clicking `"Logout"` in `AdminSidebar` set `sessionStorage.vyasa_clear_redirect === '1'`, cleared `vyasa_access_token` (`tokenCleared: true`), unmounted `AdminShell` (`shellAfterLogout === 0`), and landed on `/authority/login`.

### F. Mobile Drawer Accessibility (`390×844` and `768×900`)
- Zero horizontal overflow (`overflow: false`) on both viewports.
- Drawer open button (`[aria-label="Toggle admin navigation menu"]`) measured `160.52×40px` (`NAV-011` / `AdminSidebar` untouched in P2-D3).
- Drawer close button (`[aria-label="Close admin navigation menu"]`) measured `44×44px`.
- `Shift+Tab` inside `[role="dialog"][aria-label="Admin Navigation Menu"]` remained trapped inside the drawer (`insideDrawer: true`).
- Pressing `Escape` closed the drawer and restored focus to the toggle button (`focusRestored: true`).
- Zero console errors (`consoleErrorsCount: 0`) and zero uncaught page errors across the complete suite.

---

## 5. Known Limitations & Outstanding Risks
- **Mocked Backend Verification:** Automated Playwright tests above ran against browser-context `/api/**` and `WebSocket` mocks rather than live PostgreSQL/FastAPI endpoints.
- **Vitest Baseline (`ISS-028`):** Global Vitest collection infrastructure remains pre-existing and out of scope for P2-D3.
- **`AdminSidebar` Mobile Open Toggle Height (`40px`):** Pre-existing inline `minHeight: '40px'` on the `"Admin Navigation"` mobile toggle button in `AdminSidebar.tsx` was left untouched due to the strict `P2-D3` scope freeze on `AdminSidebar.tsx`.

---

## 6. Confirmation of Scope Stoppage
- All **P2-D3** Admin persistent `AdminOutletLayout` route migrations in `App.tsx` are complete and verified.
- **`NAV-011` (`AdminSidebar` cleanup, duplicate `Overview`/`System Settings`, and active matching adjustments) was NOT performed** in P2-D3 and remains reserved for **P2-D4**.
- No commits or pushes were performed. Waiting for explicit approval before **P2-D4**.
