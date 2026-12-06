# VYASAⁿ — Phase 2 / P2-A Implementation Report
## Role Routing Truth & Authentication Redirect Safety

**Date:** 2026-12-03  
**Scope:** Strictly **Phase 2 / P2-A** (`NAV-004`, `NAV-006`, loop & logout alignment). Phase 1 fixes (`ISS-001`–`004`, `ISS-007`, `DEF-P1-01`, `DEF-P1-02`) preserved untouched; `WorkspaceShell`, `PublicShell`, `App.tsx` `<Outlet />` topology, `P2-B`, `P2-C`, `P2-D`, and `P2-E` were not started. No commits or pushes performed.

---

## 1. Exact Files Modified in P2-A (13 Files)

| File | Summary of Change |
|---|---|
| `frontend/src/utils/personaRouting.ts` | Established single canonical role/destination resolver (`normalizePersonaRoles`, `buildPersonaAuthFromUser`, `getRoleDashboardDestination`, `getNivaranDestination`, `getLoginDefaultDestination`, `formatLocationFrom`, `isSafePostLoginPath`, `isDestinationAllowedForAuth`, `resolvePostLoginDestination`, `getSharedAuthLoginPath`). |
| `frontend/src/config/navigation.ts` | Removed duplicate `getRoleDashboardDestination` implementation; re-exported canonical `getRoleDashboardDestination` from `../utils/personaRouting`. |
| `frontend/src/components/common/PageHeader.tsx` | Removed divergent local `getRoleDashboardDestination` implementation (which previously mapped VC to `/atharva-veda/dean/dashboard` and Applicants to `/atharva-veda/my-grievances`); imported and re-exported `personaRouting.ts` implementation. |
| `frontend/src/components/auth/AuthenticatedRoute.tsx` | Preserved full `state={{ from: location }}` (`pathname + search + hash`) and separated shared scholar/authority routing (`getSharedAuthLoginPath(location.pathname)`) with `portalSwitchHint: 'shared'` instead of blindly redirecting all guests to `/login -> /authority/login`. |
| `frontend/src/components/auth/ApplicantRoute.tsx` | Passed `state={{ from: location }}` on unauthenticated redirect to `/applicant/login`; updated Access Denied Sign Out to set `vyasa_clear_redirect` and navigate before calling `logout()`. |
| `frontend/src/components/auth/AdminRoute.tsx` | Passed `state={{ from: location }}` on unauthenticated redirect to `/authority/login`; updated Access Denied Sign Out ordering with `vyasa_clear_redirect` while preserving exact `allowedRoles` / `requiredPermission` authorization checks. |
| `frontend/src/components/auth/AuthorityScopedRoute.tsx` | Passed `state={{ from: location }}` on redirect; aligned Access Denied Sign Out ordering and replaced `/authority` return bounce with `getRoleDashboardDestination(auth)`. |
| `frontend/src/components/auth/ManagerRoute.tsx` | Passed `state={{ from: location }}` on redirect; aligned Access Denied Sign Out ordering and replaced `/authority` return bounce with `getRoleDashboardDestination(auth)`. |
| `frontend/src/components/auth/AuthorityRoute.tsx` | Preserved `/login` compatibility target for existing tests while passing `state={{ from: location }}`; aligned Access Denied Sign Out ordering with `vyasa_clear_redirect`. |
| `frontend/src/features/auth/ApplicantLoginPage.tsx` | Added `vyasa_clear_redirect` handling matching `AuthorityLoginPage`, full `pathname + search + hash` deep-link restoration & authorization validation via `resolvePostLoginDestination` (including post-`VYASAWisdomModal`), and shared-route `"Authority / Officer"` portal switcher preserving `state.from`. |
| `frontend/src/features/auth/AuthorityLoginPage.tsx` | Replaced `pathname`-only redirect with `resolvePostLoginDestination` (`pathname + search + hash` preservation, role authorization validation, loop protection, admin/scoped-admin defaults, VC `/dashboard` preservation), and added `"Doctoral Scholar / Applicant? Switch to Applicant Login"` button preserving `state.from` without introducing any `/register/i` text. |
| `frontend/src/admin/components/AdminSidebar.tsx` | Aligned `handleLogout` with `UnifiedSidebar.tsx`: closes mobile drawer, sets `sessionStorage.setItem('vyasa_clear_redirect', '1')`, and calls `navigate('/authority/login', { replace: true })` **before** calling `logout()`. |
| `frontend/src/__tests__/phase2LayoutUnification.test.tsx` | Updated stale unit test assertion on line 156 from dead `'/applicant/dashboard'` to canonical `'/dashboard'` and added VC & generic Authority coverage (`getRoleDashboardDestination`). |

*(Note: `VcRoute.tsx` already passed `state={{ from: location }}` and preserves `vcDirectives.test.tsx`'s `/dashboard` non-VC redirect fallback cleanly, so no edit was required.)*

---

## 2. Before / After Routing Behavior

| Area | Before P2-A | After P2-A |
|---|---|---|
| **Role Dashboard Resolver Truth** | Three divergent `getRoleDashboardDestination` functions (`navigation.ts`, `PageHeader.tsx`, and `personaRouting.ts` for Nivaran) with inconsistent VC, Applicant, and Authority outputs. | Single authoritative implementation in `personaRouting.ts` re-exported by `navigation.ts` and `PageHeader.tsx`. |
| **Applicant Dashboard Destination** | `navigation.ts` returned non-existent `'/applicant/dashboard'` (falling through `* -> /`); `PageHeader.tsx` returned `'/atharva-veda/my-grievances'`. | `getRoleDashboardDestination` returns canonical `'/dashboard'`; `getNivaranDestination` returns `'/atharva-veda/my-grievances'`. |
| **Generic Authority Self-Loop** | `getRoleDashboardDestination` and `getNivaranDestination` returned `'/authority'`, which `<Navigate>`d back to `'/dashboard'` (bounce loop from `VyasaDashboardPage` `"Open निवारण"`). | Generic `isAuthority` (without scoped grievance role) resolves directly to `'/dashboard'`. |
| **VC vs Dean Separation** | `PageHeader.tsx` conflated VC with Dean (`/atharva-veda/dean/dashboard`), whereas `navigation.ts` returned `'/dashboard'`. | Explicitly separated: `getRoleDashboardDestination(vc)` = `'/dashboard'`, `getRoleDashboardDestination(dean)` = `'/atharva-veda/dean/dashboard'`, while `getNivaranDestination(vc)` preserves `'/atharva-veda/dean/dashboard'` per `AuthorityScopedRoute`. |
| **Auth Redirect Deep Links** | All guards except `VcRoute` omitted `state={{ from: location }}`; login pages read only `.pathname` and dropped query `?` and `#hash`. | All 6 guards pass `state={{ from: location }}`; `formatLocationFrom` restores full `pathname + search + hash` post-login and post-`VYASAWisdomModal`. |
| **Shared Route Login Separation** | `AuthenticatedRoute` forced every unauthenticated visitor (including Applicants hitting `/dashboard` or `/atharva-veda/grievance/:id`) to `/login` → `/authority/login`. | `getSharedAuthLoginPath` routes `/dashboard`, `/profile`, `/notifications`, `/atharva-veda/grievance/:id` to `/applicant/login` with a shared-portal switch banner (`state.from` preserved); authority-owned `/directives`, `/e-files`, `/student-records` continue to `/authority/login` with an Applicant switch link. |
| **Unauthorized Deep-Link & Logout Order** | Logged-in user could restore into an unauthorized `from` route and hit Access Denied; `AdminSidebar` called `logout()` before `navigate()`, without `vyasa_clear_redirect`; `ApplicantLoginPage` never checked `vyasa_clear_redirect`. | `isDestinationAllowedForAuth` validates restored paths before navigation (falling back to role login home on mismatch); both sidebars set `vyasa_clear_redirect` and navigate before `logout()`, and both login pages honor `vyasa_clear_redirect`. |

---

## 3. Verified Role Destination Matrix

*(Verified synchronously against live Vite-served `/src/utils/personaRouting.ts`, `/src/config/navigation.ts`, and `/src/components/common/PageHeader.tsx` exports via Playwright `page.evaluate` in `task-1079`.)*

| Persona / Role | `getRoleDashboardDestination` | `getNivaranDestination` | `getLoginDefaultDestination` |
|---|---|---|---|
| **Guest (`!isAuthenticated`)** | `/` | `/applicant/login` | `/dashboard` |
| **Applicant / Scholar** | `/dashboard` | `/atharva-veda/my-grievances` | `/dashboard` |
| **Grievance Manager** | `/atharva-veda/manager/queue` | `/atharva-veda/manager/queue` | `/dashboard` |
| **Assistant Dean** | `/atharva-veda/assistant-dean/dashboard` | `/atharva-veda/assistant-dean/dashboard` | `/dashboard` |
| **Associate Dean** | `/atharva-veda/associate-dean/dashboard` | `/atharva-veda/associate-dean/dashboard` | `/dashboard` |
| **Dean** | `/atharva-veda/dean/dashboard` | `/atharva-veda/dean/dashboard` | `/dashboard` |
| **Vice Chancellor (`!isAdmin`)** | `/dashboard` | `/atharva-veda/dean/dashboard` | `/dashboard` |
| **Super Admin / Full Admin** | `/admin` | `/admin` | `/admin` |
| **Sama Content Admin** | `/admin/sama` | `/admin/sama` | `/admin/sama` |
| **Anudaan Admin / Finance** | `/admin/anudaan` | `/admin/anudaan` | `/admin/anudaan` |
| **Anudaan Gallery Editor** | `/admin/anudaan/gallery` | `/admin/anudaan/gallery` | `/admin/anudaan/gallery` |
| **Generic Authority (`isAuthority`)** | `/dashboard` | `/dashboard` | `/dashboard` |
| **Multi-Role (`applicant` + `DEAN`)** | `/atharva-veda/dean/dashboard` | `/atharva-veda/dean/dashboard` | `/dashboard` |

---

## 4. Deep-Link Restoration & Redirect Verification Evidence

### A. Unauthenticated Redirect & Portal Switching (Live Vite Dev Server `http://localhost:5173`)
Verified in headless Chromium (`task-1079`) with zero API mocks:
- `/atharva-veda/grievance/GRV-999?tab=docs#sec` → landed on `/applicant/login` with `from = /atharva-veda/grievance/GRV-999?tab=docs#sec` and `portalSwitchHint = "shared"`.
- `/dashboard?view=compact` → `/applicant/login` (`from` preserved, `portalSwitchHint: "shared"`).
- `/notifications?filter=UNREAD` → `/applicant/login` (`from` preserved, `portalSwitchHint: "shared"`).
- `/atharva-veda/submit?cat=exam` → `/applicant/login` (`from` preserved).
- `/directives?conv=12`, `/atharva-veda/e-files?page=2`, `/admin?panel=audit`, `/atharva-veda/manager/queue?status=PENDING`, `/vc/directives?conversation=abc` → `/authority/login` (`from` preserved with exact query string).
- Portal switch `/applicant/login` ↔ `/authority/login` preserved `state.from = /atharva-veda/grievance/GRV-999?tab=docs#sec`, and `AuthorityLoginPage` `<main>` confirmed zero `/register/i` text (`ApplicantAuth.test.tsx` constraint preserved).

### B. Full Login, `VYASAWisdomModal`, Logout & Authorization Checks *(Playwright `/api/**` Network Route Stubs)*
*(Note: Executed in real Chromium against live React Router + `AuthContext` using Playwright `page.route('**/api/**', ...)` network stubs because seeded DB credentials are not provisioned in this environment.)*
- **Applicant Deep-Link + Wisdom Modal:** Guest visited `/atharva-veda/submit?src=mail#form` → signed in → dismissed `VYASAWisdomModal` → restored exact `http://localhost:5173/atharva-veda/submit?src=mail#form`.
- **UnifiedSidebar Logout:** Clicking `sidebar-logout-btn` navigated to `/applicant/login`, consumed `vyasa_clear_redirect`, and subsequent sign-in routed to `/dashboard` (not prior deep link).
- **Super Admin Login & `AdminSidebar` Logout:** Direct sign-in routed to `/admin`; clicking `Logout` navigated cleanly to `/authority/login` with `vyasa_clear_redirect` set before token clear.
- **Manager Deep-Link & RBAC Boundary:** Manager guest at `/atharva-veda/manager/queue?sort=sla#top` restored full URL with query+hash after login; subsequent visit to `/atharva-veda/my-grievances` rendered `ApplicantRoute` `"Applicant Role Required"` Access Denied card cleanly.
- **Unauthorized Deep-Link Prevention:** Dean signing in with `from = /admin/vc` had `/admin/vc` rejected by `isDestinationAllowedForAuth` and landed safely on `/dashboard` without Access Denied bounce.
- **VC Login:** Signing in via `VC Login` tab navigated to `/dashboard`.
- **Unit Helper Assertions:** `resolvePostLoginDestination` verified loop rejection (`/applicant/login`, `/authority`) and query+hash preservation for `/atharva-veda/grievance/GRV-123?tab=history#reply` and `/vc/directives?conversation=c1`.

---

## 5. Build and Test Results

| Check | Command | Result |
|---|---|---|
| **Frontend Production Build** | `npm run --prefix "c:\Projects\VYASA" build:frontend` (`tsc -b && vite build`) | **PASSED** (`340 modules transformed`, `✓ built in 2.00s`). |
| **Vitest Unit Suite (`ISS-028`)** | `npm run --prefix "c:\Projects\VYASA" test:frontend` (`vitest run` v5.0.2) | **BLOCKED (Pre-existing `ISS-028`):** `98 / 98` test files failed collection (`0` tests executed) with `TypeError: Cannot read properties of undefined (reading 'config')` at `describe(...)`. No test code changes caused this failure. |
| **Playwright P2-A Suite** | Live Vite `localhost:5173` Chromium probe (`phase2_p2a_verify.mjs`, `task-1079`) | **PASSED** (all live helper checks, unauthenticated deep-link redirects, portal switch checks, and `/api/**`-stubbed login/logout/RBAC flows exited cleanly with code `0`). |

---

## 6. Remaining Risks & Open Boundaries

1. **Live Provisioned-Credential Verification Pending:** Although Playwright verified full React Router / `AuthProvider` / Wisdom flows with `/api/**` stubs, end-to-end authentication with live backend JWT/2FA challenges across all roles remains pending provisioned credentials.
2. **Legacy `<Navigate>` Query Loss in `App.tsx` (P2-D / Later Scope):** Parameterless `<Navigate>` redirects in `App.tsx` (outside P2-A scope) only match static paths, whereas `DynamicParamRedirect` preserves `location.search`; parameterized legacy routes already work cleanly with P2-A guards.
3. **Vitest Runner (`ISS-028`):** Unit specs (`ApplicantAuth.test.tsx`, `AuthorityAuth.test.tsx`, `AdminRoute.test.tsx`, `vcDashboardSidebarNavigation.test.tsx`, `phase2LayoutUnification.test.tsx`) were checked structurally and statically compiled via `tsc -b`, but cannot run under `vitest run` until `ISS-028` (`describe` config runtime error) is repaired separately.

---

**P2-A Complete — Stopped awaiting review and approval before starting P2-B.**
