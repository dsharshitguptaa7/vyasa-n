# VYASAᴺ — Phase 2 / P2-D1 Implementation Report
## Shell Foundation (`ShellContext`, Outlet Layouts & Canvas Scroll Reset)

**Date:** 2026-12-03  
**Scope:** Strictly **Phase 2 / P2-D1** (Shell Foundation). Route migration in `frontend/src/App.tsx` (`P2-D2` Workspace routes, `P2-D3` Admin routes), `AdminSidebar` cleanup (`P2-D4` / `NAV-011`), `ISS-028` (Vitest harness), and backend/database files were **not** modified. No commits or pushes performed.

---

## 1. Files Added & Modified (9 Files)

| File | Role in P2-D1 |
|---|---|
| `frontend/src/components/layout/ShellContext.tsx` *(New)* | Adds `ShellPresenceProvider`, `useShellContext`, and `useRegisterShellCallbacks` to track outer `WorkspaceShell` / `AdminShell` presence and bridge page-level sidebar callbacks (`onSelectHelp`, `onOpenHelp`, `onSelectProfile`, `onOpenProfile`, `onSelectSettings`, `onAddAuthority`) via ref + owner symbol tokens without render loops or stale closures. |
| `frontend/src/components/layout/OutletLayouts.tsx` *(New)* | Adds `PublicOutletLayout`, `DualModeOutletLayout`, `WorkspaceOutletLayout`, and `AdminOutletLayout` alongside `resolvePublicTabFromLocation` and `resolveWorkspaceTabFromLocation` ready for P2-D2/P2-D3 `<Outlet />` routing. |
| `frontend/src/components/layout/index.ts` | Re-exports `ShellContext` hooks/provider and all Outlet layout components/helpers. |
| `frontend/src/components/layout/WorkspaceShell.tsx` | Wraps outer mount in `<ShellPresenceProvider isWorkspaceShell>`; passes children through transparently if `isInsideWorkspaceShell` is already true (preventing nested duplicate shells); attaches `canvasRef` to `<main className="vyasa-workspace-canvas">` to reset scroll (`scrollTo({ top: 0, behavior: 'instant' })`) on `pathname` transitions, preserve scroll on query-only updates, and smoothly scroll in-canvas `#hash` targets. |
| `frontend/src/components/layout/AdminShell.tsx` | Wraps outer mount in `<ShellPresenceProvider isAdminShell>`; registers `onAddAuthority` and passes children through cleanly when `isInsideAdminShell` is already true. |
| `frontend/src/features/applicant/components/ApplicantLayout.tsx` | Registers `onOpenProfile` and `onOpenHelp` with `ShellContext` and avoids double-mounting `<WorkspaceShell>` / `<ApplicantSidebar>` when already inside a persistent `WorkspaceShell`. Preserves standalone wrapper behavior for isolated renders and pre-P2-D2 routes. |
| `frontend/src/features/dashboard/components/VyasaPortalLayout.tsx` | Registers `onSelectProfile`, `onSelectHelp`, and `onSelectSettings` with `ShellContext` and avoids double-mounting `<WorkspaceShell>` / `<UnifiedSidebar>` when already inside a persistent `WorkspaceShell`. Preserves standalone wrapper behavior. |
| `frontend/src/components/layout/UnifiedSidebar.tsx` | Reads registered fallback callbacks from `useShellContext()` (`getCallbacks()`, `hasSettingsCallback`) for `handleProfileClick`, `handleHelpClick`, and `handleSettingsClick` without duplicating `Settings` when no handler is provided (`NAV-008` preserved). |
| `frontend/src/admin/components/AdminSidebar.tsx` | Reads registered `onAddAuthority` fallback from `useShellContext()` inside `handleSubitemClick` so `"Add Authority"` continues triggering `AuthoritiesPage`'s modal across persistent `<AdminShell>` transitions. |

---

## 2. Key Architectural Behaviors Implemented

1. **Zero Duplicate/Nested Shells:** Nesting `WorkspaceShell`, `AdminShell`, `AdminLayout`, `ApplicantLayout`, or `VyasaPortalLayout` inside a parent persistent `WorkspaceOutletLayout` or `AdminOutletLayout` renders children cleanly inside the existing shell canvas with `shellCount === 1`.
2. **Standalone Compatibility Preserved:** Because `App.tsx` has not yet been migrated (`P2-D2` / `P2-D3`) and unit tests mount individual pages/layouts without an Outlet parent, `ShellContext` defaults to `isInsideWorkspaceShell: false, isInsideAdminShell: false`, preserving existing wrapper behavior unchanged.
3. **Canvas Scroll Reset (`NAV-009`):**
   - `WorkspaceShell` targets `<main className="vyasa-workspace-canvas">` via `canvasRef`.
   - When navigating to a new `location.pathname` without a `#hash` target, any in-flight smooth scroll is cancelled immediately (`behavior: 'instant'` + `canvas.scrollTop = 0` + `requestAnimationFrame` guard).
   - Query-string-only filter updates (`?status=PENDING` on same `pathname`) preserve the user's current `scrollTop`.
   - `#hash` navigation computes target position relative to `canvasRef.current` and scrolls smoothly within the canvas container without moving `window.scrollY`.
   - Browser Back/Forward (`-1` `POP`) onto another `pathname` resets canvas `scrollTop` cleanly to `0`.

---

## 3. Build & Runtime Verification (Mocked Multi-Role Auth & API)

### A. Typecheck & Production Build (`npm run build:frontend`)
- **Command:** `npm run --prefix "c:\Projects\VYASA" build:frontend` (`tsc -b && vite build`)
- **Result:** **Passed** (`exit code 0`, `342 modules transformed`, built in `664ms`, 0 TypeScript errors).

### B. Automated Vitest Suite (`test:frontend`)
- **Scope Note:** Vitest global failure (`ISS-028` collection baseline) remains out of scope for Phase 2 / P2-D1.

### C. Playwright Verification (`phase2_p2d1_verify.mjs` against Live Dev Server)
Executed `node "C:\Users\harsh\.gemini\antigravity\brain\7e3260ac-cbc1-4e7e-9a67-30cb11d0fae1\scratch\phase2_p2d1_verify.mjs"` (`"ok": true`, **`unexpectedConsoleErrors: []`**, mocked JWT & API routes):

1. **Simulated Persistent `WorkspaceOutletLayout` Harness (`/dashboard` → `/atharva-veda/my-grievances` → `?status=PENDING` → `/profile#security-posture-section` → `Back (-1)`):**
   - **Mount Counts:** `initialShellCount: 1`, `nestedCountStep1: 1`, `sameNodesStep1: true`, `sameNodesStep2: true` — exact same `.vyasa-workspace-shell`, `<aside>`, `<header>`, and `.vyasa-workspace-canvas` DOM nodes stayed mounted (`1` mount across all 5 transitions).
   - **Subscription / Request Counts:** `wsOpens: 1`, `wsCloses: 1` (at unmount only), `wsTicketRequests: 1`, `notificationSummaryCount: 2` (`1` from `NotificationBellMenu` + `1` from `UnifiedSidebar`, zero per-route re-fetches).
   - **Callback Bridging:** `dashboardHelpCalls: 1` on `/dashboard` and `grievancesHelpCalls: 1` on `/atharva-veda/my-grievances` invoked via `UnifiedSidebar` `"Guidelines & Help"`.
   - **Canvas Scroll Behavior:** `scrollBeforeNav: 520` → `scrollAfterNav: 0`, `scrollAfterQueryOnly: 260` (preserved), `scrollAfterHash: 469`, `scrollAfterPop: 0`.
2. **Simulated Persistent `AdminOutletLayout` Harness (`/admin` → `/admin/atharva/authorities`):**
   - **Mount Counts:** `adminShellCount: 1`, `workspaceShellCount: 1`, `sameAdminNodes: true` (`1` mount of `AdminShell` and `AdminSidebar`).
   - **Scroll & Callback:** `scrollAfterNav: 0`, `addAuthCalls: 1` when clicking `"Add Authority"` inside `AdminSidebar`.
3. **Live Standalone Routes & Responsive Viewports (`1440px`, `768px`, `390px`):**
   - `/atharva-veda/my-grievances` (`1440px`, `768px`, `390px`) and `/admin` (`1440px`): `shellCount: 1`, `overflow: false`, `390px` mobile drawer `Close navigation menu` button `>= 44×44px` and `Escape` closing verified.
   - **Note:** Local WebSocket mock failures (`ws://localhost:8000/...`) against live backend with mock JWTs were filtered out only for live dev checks; inside the `WorkspaceOutletLayout` harness `window.WebSocket` was explicitly instrumented to verify open/close counts cleanly.

---

## 4. Gate Status

**P2-D1 (Shell Foundation) is complete.** Stopping here for your review and explicit approval before starting **P2-D2 (Workspace Migration)**.
