# VYASAⁿ — Phase 2 / P2-B Implementation Report
## Public Navigation, Mobile Accessibility & Entry Experience

**Date:** 2026-12-03  
**Scope:** Strictly **Phase 2 / P2-B** (`NAV-002`, `NAV-003`, `NAV-007`, `NAV-012`, `NAV-013`, and public navigation highlighting portion of `NAV-010`). Phase 1 and P2-A protections were preserved untouched; `WorkspaceShell`, `PublicShell`, `App.tsx` `<Outlet />` route topology, `P2-C`, `P2-D`, `P2-E`, `ISS-028`, and backend files were not modified. No commits or pushes performed.

---

## 1. NAV Issues Addressed & Exact Files Modified (8 Files)

| Issue | Resolution Summary | Modified Files |
|---|---|---|
| **`NAV-002`** | Deduplicated `PUBLIC_SECTIONS` ID (`'1. जल्दी आ रहा है'` updated from duplicate `id: 'anudaan'` to `id: 'rig-veda'`), routed it to `/modules/rig-veda`, and eliminated all React duplicate-key console errors and dual active borders. | `frontend/src/components/common/PublicNavbar.tsx` |
| **`NAV-010` *(Public Nav)*** | Added `/modules/rig-veda`, `/atharva-veda/workspace`, `/atharva-veda/submit`, `/atharva-veda/my-grievances`, `/atharva-veda/grievance` active-state matchers and `/` overview reset in `PublicNavbar.tsx`. *(UnifiedSidebar prefix/anudaan work remains deferred to `P2-C` per scope.)* | `frontend/src/components/common/PublicNavbar.tsx`, `frontend/src/App.tsx` *(tab prop on `/modules/rig-veda` & `/modules/yajur-veda/anudaan*`)* |
| **`NAV-012`** | Upgraded `.vyasa-mobile-toggle` and all drawer controls (including explicit `44×44px` close button) to `>= 44×44px`; added clickable backdrop overlay, initial focus transfer into the open drawer, `Tab` / `Shift+Tab` focus trap, `Escape` closing, route-change auto-close, body scroll lock, and toggle focus restoration. | `frontend/src/components/common/PublicNavbar.tsx`, `frontend/src/components/common/PublicNavbar.css` |
| **`NAV-003`** | Stopped unconditional mount `scrollIntoView()` in `PhdAssistantPage.tsx` (now scrolls only on chat interaction/loading) and replaced vertical `scrollIntoView()` in `SamaVedaDashboardPage.tsx` with horizontal-only `.samiksha-nav-bar` `scrollTo` (skipped on initial `overview` mount). | `frontend/src/features/phd-rag/PhdAssistantPage.tsx`, `frontend/src/modules/sama-veda/pages/SamaVedaDashboardPage.tsx` |
| **`NAV-007`** | Added shared `handlePublicTabSelect` across subroutes and `?tab=` + `#hash` hydration/anchor scrolling inside `EcosystemHome` (without changing `App.tsx` `<Outlet />` topology or `PublicShell`), restoring Footer intents (`System Diagnostics`, `Applicant Portal`, `Institutional Authority`, `Modular Pillars`) and header hash jumps (`/#vision`, `/#domains`, etc.) from any subpage. | `frontend/src/App.tsx` |
| **`NAV-013`** | Reduced cold-boot `VedicInvocation` minimum sequence (`6800ms` → `500ms`, `200ms` under `prefers-reduced-motion`), aligned wordmark/tagline/intel animations cleanly inside the intro window, added `44×44px` `"Skip Intro →"` button + `Escape` + click-to-dismiss (`0ms` exit), and bypassed the splash completely when cold-entering non-root subroutes (`/phd-admission`, `/modules/*`, `/atharva-veda/*`, etc.) while auth is not loading. | `frontend/src/components/common/VedicInvocation.tsx`, `frontend/src/components/common/VedicInvocation.css`, `frontend/src/components/common/VedicInvocationWrapper.tsx` |

---

## 2. Root Cause & Before / After Behavior

### A. `NAV-002` & `NAV-010` (Public Navbar Keys & Active Highlighting)
- **Root Cause:** `PUBLIC_SECTIONS` in `PublicNavbar.tsx` L25–26 assigned `id: 'anudaan'` to both `'1. जल्दी आ रहा है'` and `'2. अनुदान'`, while route detection checked `/modules/atharva-veda/nivaran` and `/nivaran` but omitted canonical `/atharva-veda/workspace`.
- **Before:** Console logged `22` duplicate-key errors; clicking `'1. जल्दी आ रहा है'` navigated to `/modules/yajur-veda/anudaan` and highlighted both buttons (`["1. जल्दी आ रहा है", "2. अनुदानLive"]`); visiting `/atharva-veda/workspace` left zero items active.
- **After:** Zero console errors (`consoleErrors: []`); `'1. जल्दी आ रहा है'` routes to `/modules/rig-veda` (`rigVedaActive: ["1. जल्दी आ रहा है"]`); `/modules/yajur-veda/anudaan` highlights only `["2. अनुदानLive"]` ([anudaan-single-active__1440.png](file:///c:/Projects/VYASA/docs/optimization/screenshots/phase2-p2b/anudaan-single-active__1440.png)).

### B. `NAV-012` (PublicNavbar Mobile Drawer Accessibility)
- **Root Cause:** `.vyasa-mobile-toggle` (`36×32px`) and drawer items (`38–41px`) fell under `44×44px`; the drawer lacked a backdrop, focus transfer, focus trap, and focus restoration on close.
- **Before:** Opening the mobile drawer kept focus behind the drawer on the toggle button with no backdrop or keyboard containment.
- **After:** Toggle button (`44×44px`), drawer close button (`44×44px`), and all 11 interactive drawer items meet `>= 44×44px`; opening focuses inside `[data-testid="mobile-nav-drawer"]` (`role="dialog"`, `aria-modal="true"`), renders `[data-testid="mobile-nav-backdrop"]`, traps `Tab` / `Shift+Tab`, and restores focus to `.vyasa-mobile-toggle` on `Escape` / backdrop / close ([public-mobile-drawer-fixed__390.png](file:///c:/Projects/VYASA/docs/optimization/screenshots/phase2-p2b/public-mobile-drawer-fixed__390.png)).

### C. `NAV-003` (Mount Auto-Scroll on PhD Assistant & Mobile Samiksha)
- **Root Cause:** `PhdAssistantPage.tsx` L76–80 ran `messagesEndRef.current?.scrollIntoView()` unconditionally on initial empty mount (`scrollY: 673`), and `SamaVedaDashboardPage.tsx` L98–106 ran `activeTabRef.current?.scrollIntoView()` vertically on initial mount (`scrollY: 188` at `390px`, `scrollY: 304` at `360px`).
- **Before:** Both pages jumped past top headers immediately upon load.
- **After:** Initial `scrollY` is `0` on `/phd-admission`, `/modules/sama-veda`, and `/` across **`1440px`, `768px`, `390px`, and `360px`** with zero horizontal overflow ([phd-admission-fixed__1440.png](file:///c:/Projects/VYASA/docs/optimization/screenshots/phase2-p2b/phd-admission-fixed__1440.png), [samiksha-fixed__390.png](file:///c:/Projects/VYASA/docs/optimization/screenshots/phase2-p2b/samiksha-fixed__390.png)). User message sending still scrolls chat to bottom smoothly, and Samiksha tab selection scrolls horizontally within `.samiksha-nav-bar`.

### D. `NAV-007` (Footer & Hash Navigation Continuity)
- **Root Cause:** Non-`/` routes passed `onSelectTab={() => navigate('/')}` dropping `'system'`, `'applicant'`, `'governance'`, and section intents, while `EcosystemHome` ignored `location.hash` on mount.
- **Before:** Clicking `"• System Diagnostics (/system)"` in Footer on `/phd-admission` dropped to `/` landing; clicking `"The Vision"` from `/modules/yajur-veda/anudaan` navigated to `/#vision` at `scrollY: 0`.
- **After:** Clicking `"• System Diagnostics (/system)"` from `/phd-admission` navigates to `/?tab=system` and renders System Diagnostics (`hasDiagnosticsHeading: true`); clicking `"The Vision"` from `/modules/yajur-veda/anudaan` navigates to `/#vision` and scrolls directly to `#vision` (`visionScrollY: 739`).

### E. `NAV-013` (VedicInvocation Cold-Boot Entry Experience)
- **Root Cause:** `VedicInvocationWrapper` blocked every initial tab load—including direct utility deep links—for `6800ms + 750ms = 7550ms` with no skip affordance, while wordmark/tagline animations waited `5.1s–5.8s` to appear.
- **Before:** Fresh Playwright navigations to `/` or `/phd-admission` had pointer events intercepted for `>4000ms` by `[data-testid="vyasa-vedic-invocation"]`.
- **After:** Direct cold visit to `/phd-admission` renders **0ms** splash (`phdColdOverlay: 0`); cold visit to `/` displays the full VYASA mandala & wordmark immediately with an accessible **`"Skip Intro →"` button (`115×44px`)**, `Escape` / click dismissal (`0ms`), and compact **`~1403ms`** full auto-dismiss lifecycle (`500ms` minDuration + exit transition with `pointer-events: none`).

---

## 3. Verification Evidence (`1440px`, `768px`, `390px`, `360px`)

### Playwright Live Verification (`phase2_p2b_verify.mjs`, `task-1188`)
- **Console Errors:** `0` across landing, `/modules/rig-veda`, `/modules/yajur-veda/anudaan`, `/phd-admission`, `/?tab=system`.
- **Scroll & Overflow Matrix (`1440px`, `768px`, `390px`, `360px`):** All `12` `(viewport × route)` checks on `/modules/sama-veda`, `/phd-admission`, and `/` measured `scrollY === 0` and `overflowX: false` (`scrollWidth === innerWidth`).
- **Mobile Drawer Accessibility (`768px`, `390px`, `360px`):**
  - Toggle button: `44×44px` across all three viewports.
  - Open drawer: `hasBackdrop: true`, `role="dialog"`, `aria-modal="true"`, initial focus landed on `Close navigation menu` (`44×44px`), `0` of `11` interactive drawer items failed `<44px`, `Shift+Tab` wrapped focus cleanly inside the drawer, and `Escape` closed the drawer while restoring focus to `.vyasa-mobile-toggle`.
- **VedicInvocation Verification:** Cold `/phd-admission` `phdColdOverlay === 0`, `phdColdScrollY === 0`; cold `/` Skip button `114.95×44px` dismissed overlay immediately (`afterSkipCount === 0`); unskipped cold `/` overlay detached in `1403ms` (vs prior `7550ms`).
- **Phase 1 & P2-A Regression Checks:** Verified unauthenticated `/atharva-veda/grievance/GRV-001?tab=notes#x` still redirects to `/applicant/login` with full `from` preserved (`ISS-003` + `P2-A` intact); Phase 1 `UnifiedSidebar` & `AdminSidebar` drawer accessibility untouched.

### Visual Screenshots (`docs/optimization/screenshots/phase2-p2b/`)
- [anudaan-single-active__1440.png](file:///c:/Projects/VYASA/docs/optimization/screenshots/phase2-p2b/anudaan-single-active__1440.png) — Single active highlight on `2. अनुदान LIVE`.
- [phd-admission-fixed__1440.png](file:///c:/Projects/VYASA/docs/optimization/screenshots/phase2-p2b/phd-admission-fixed__1440.png) — `/phd-admission` mounted cleanly at top (`scrollY: 0`).
- [samiksha-fixed__390.png](file:///c:/Projects/VYASA/docs/optimization/screenshots/phase2-p2b/samiksha-fixed__390.png) — `/modules/sama-veda` at `390px` mounted cleanly at top (`scrollY: 0`).
- [public-mobile-drawer-fixed__390.png](file:///c:/Projects/VYASA/docs/optimization/screenshots/phase2-p2b/public-mobile-drawer-fixed__390.png) — Mobile drawer with backdrop, `44×44px` close button, focus indicator, and `>= 44px` touch items.

---

## 4. Build & Test Results

| Check | Command | Result |
|---|---|---|
| **Frontend Production Build** | `npm run --prefix "c:\Projects\VYASA" build:frontend` (`tsc -b && vite build`) | **PASSED** after final edits (`340 modules transformed`, `✓ built in 671ms`). |
| **Playwright P2-B Suite** | `phase2_p2b_verify.mjs` (`task-1188`) against Vite `localhost:5173` | **PASSED** (`exit code 0`, `0` console errors across desktop/tablet/mobile). |
| **Vitest Unit Suite (`ISS-028`)** | Not re-modified; per P2-A & P2-B scope boundaries | **PRE-EXISTING BLOCK (`ISS-028`)** — `vitest v5.0.2` suite remains unrunnable until `ISS-028` is approved separately (`TypeError: Cannot read properties of undefined (reading 'config')` at `describe(...)`). |

---

## 5. Remaining Risks & Deferred Items

1. **Deferred to P2-C / P2-D / P2-E (Per Scope):**
   - `UnifiedSidebar` Anudaan prefix highlighting collision & `/admin/anudaan` scope boundary (`NAV-010` internal workspace portion) and `"Guidelines & Help"` ejecting authenticated users out of `WorkspaceShell` (`NAV-008`) — deferred to **`P2-C`**.
   - Role-unsafe breadcrumbs & legacy internal links (`NAV-005`) — deferred to **`P2-C`**.
   - Persistent `<Outlet />` shell migration (`NAV-001`), `WorkspaceShell` canvas scroll reset (`NAV-009`), and `AdminSidebar` hygiene (`NAV-011`) — deferred to **`P2-D` / `P2-E`**.
2. **Untested Unit File Run Notice:** `vedicInvocation.test.tsx`, `publicNavbar.test.tsx`, and `anudaanHomepageVisibility.test.tsx` were checked statically, but could not be executed via Vitest due to pre-existing `ISS-028`. *(Note: `publicNavbar.test.tsx` L316–324 and `anudaanHomepageVisibility.test.tsx` predate the `'1. जल्दी आ रहा है'` label update already present in the codebase before P2-B.)*

---

**P2-B Complete — Stopped awaiting review and approval before starting P2-C.**
