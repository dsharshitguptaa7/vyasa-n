# Report 6 — Performance & Smoothness Audit

## 1. Measured Runtime Performance (Cold Load on `/`, 1440×900)

Measured via Playwright against local Vite dev server + backend (`audit_public_results.json`):

| Metric | Measured Value | Notes |
|---|---|---|
| `first-paint` | `1,024 ms` | Dev server |
| `first-contentful-paint` (FCP) | `2,344 ms` | Dev server |
| `domContentLoaded` | `1,011 ms` | Dev server |
| `VedicInvocation` Dismiss Time | **`9,586 ms`** | Blocks all UI behind full-screen overlay (`minDuration = 6800ms` + `750ms` exit fade + hydration) |
| Total Requests on `/` | `250` | Unsplit eager imports across all routes |
| Total Transfer Size on `/` (Dev) | `17.73 MB` | Includes `CertificatesPage.tsx` (`1.07 MB` unminified), `DeanExecutiveDashboardPage.tsx` (`362 KB`), `AuthoritiesPage.tsx` (`336 KB`), etc. |

### Production Bundle Analysis (`frontend/dist/assets`)

Inspected existing production build artifacts in `c:\Projects\VYASA\frontend\dist\assets`:
- `module-admin-apGtiiL3.js`: **`922.77 KB`** (exceeds Vite's `chunkSizeWarningLimit: 600`)
- `module-atharva-veda-CZGUvIiu.js`: **`545.02 KB`**
- `index-B6KQbghW.js`: **`458.35 KB`**
- `vendor-react-Bh8hd34H.js`: **`207.13 KB`**
- `module-sama-veda-Cs0Oj5DQ.js`: **`199.27 KB`**
- `index-BcPveIjv.css`: **`182.49 KB`**
- Uncompressed raster assets: `vyasa_assistant-CI6ZEgfb.png` (`802.13 KB`), `vyasa-logo-CkDRBXfG.png` (`502.59 KB`), `csjmu-logo-CEyXT0ZU.png` (`392.09 KB`), `dr-namita-DLOPT_EB.jpg` (`108.07 KB`).

## 2. Navigation & Perceived Sluggishness Causes

1. **Ceremonial Blocking Splash (`VedicInvocation.tsx` L104, L154–158):**
   - Even when auth & routes finish in `<500ms`, `VedicInvocation` forces every fresh browser tab/session to wait **`6,800ms + 750ms = 7,550ms`** minimum (`9,586ms` observed end-to-end).
   - Renders an SVG containing 12 rays, 24 ticks, 8 lotus petals, 2 polygons, 3 particle orbits, and two `<feGaussianBlur>` filters (`vyasaTextGlow`, `vyasaParticleGlow`).
2. **Zero Route-Level Lazy Loading (`App.tsx` L14–87):**
   - All 50+ pages (including 6,295-line `CertificatesPage.tsx`, 2,463-line `AuthoritiesPage.tsx`, 2,382-line `CommitteeWorkspacePage.tsx`, 2,164-line `DeanExecutiveDashboardPage.tsx`) are statically imported in `App.tsx`.
   - `vite.config.ts` defines `manualChunks`, which separates code into files, **but without `React.lazy()` / dynamic `import()`, initial routes still pay parse/eval cost for admin & pillar consoles**.
3. **Post-Login Friction (`ApplicantLoginPage.tsx` L127–132 & `AuthorityLoginPage.tsx`):**
   - Login awaits `getNextWisdomShloka()` and blocks transition to `/dashboard` behind `VYASAWisdomModal` until the user clicks Continue/Skip.
4. **Abrupt Scroll Jumps & Missing Scroll Restoration:**
   - `PhdAssistantPage.tsx` (L77–78) and `SamaVedaDashboardPage.tsx` (L98–106) call `scrollIntoView` on initial mount, causing an immediate vertical jump after render.
   - Navigating between routes inside `WorkspaceShell` (`<main className="vyasa-workspace-canvas">` scroll container) preserves the previous page's scroll offset because no scroll-reset effect runs on `location.pathname` changes.

## 3. Network & Redundant Data Fetching

- **Observed Duplicate API Calls on Public Routes (Playwright):**
  - On `/`: `POST/GET /api/public/visitor-track` and `GET /api/modules/atharva-veda/nivaran/public/stats` each fired **2×** per load (`StrictMode` double-invocation of `useEffect` without request deduplication or abort/cache).
  - On `/phd-admission`: `/api/public/phd-admission/suggested-questions` fired **2×**.
  - On `/modules/sama-veda`: Fires **7 parallel requests** on every visit (`getBulletins`, `getCamProjects`, `getFellowships`, `getSpotlights`, `getPublications(limit=100)`, `getAuthors(limit=100)`, `getOverviewAnalytics`) with zero caching across tab/route navigation (`SamaVedaDashboardPage.tsx` L157–165).
  - On `/modules/yajur-veda/anudaan`: `getPublicSanctions({ limit: 500 })` + `getPublicImpactStats` + `getPublicShowcaseCycles` + `getPublicGallery` + `getPublicConfig` fire on mount (`AnudaanPortalPage.tsx` L94–197).

## 4. Rendering & Layout Shift Risks (Code-Level Observations)

- **Shell Unmount Layout Shift (`AdminDashboardPage.tsx` L54–56):** Returning `<LoadingState />` outside `<AdminLayout>` unmounts the header and sidebar while fetching, then mounts the entire Workshell once loaded.
- **Unstable/Duplicate React Keys:** `PublicNavbar.tsx` L25–26 emits duplicate key `"anudaan"` (`console.error` observed twice per mount on every public page).
- **Large Monolithic Components:** `CertificatesPage.tsx` (6,295 lines), `AuthoritiesPage.tsx` (2,463 lines), `CommitteeWorkspacePage.tsx` (2,382 lines), `DeanExecutiveDashboardPage.tsx` (2,164 lines), `ApplicantGrievanceListPage.tsx` (1,890 lines), `VyasaDashboardPage.tsx` (1,461 lines), and `AnudaanPortalPage.tsx` (1,401 lines) hold extensive inline state and JSX without subcomponent memoization, increasing re-render scope on filter/input changes.
- **Repeated Unauthenticated Polling Risk (Authenticated Sidebar):** `UnifiedSidebar.tsx` L243–333 triggers a `vcDirectiveService.getUnreadCount()` request on **every** `location.pathname` change (`[shouldTrackDirectivesUnread, location?.pathname, auth?.user?.id]`) alongside a WebSocket connection that already pushes `unread_count_updated` frames.
