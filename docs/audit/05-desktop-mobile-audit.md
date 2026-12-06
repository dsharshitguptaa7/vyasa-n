# Report 5 — Desktop & Mobile Responsive Audit

## 1. Runtime Viewport Matrix (Live Public & Unguarded Routes)

Measured via Edge/Playwright across `1440×900`, `1280×800`, `768×1024`, `390×844`, and `360×800` (`audit_public_results.json` & `audit_journeys.json`):

| Route | 1440px (Desktop) | 1280px (Desktop) | 768px (Tablet) | 390px (Mobile) | 360px (Mobile) |
|---|---|---|---|---|---|
| `/` (Landing) | Header `130px`, 7 nav links `<32px` tall | Header `130px`, compressed nav (`11.5px`) | Header `162px` (drawer toggle) | Header `144px`; **`.vyasa-pillar-card--anudaan` overflows (`404px`) & clips** | Header `132px`; **`.vyasa-pillar-card--anudaan` overflows (`374px`) & clips** |
| `/phd-admission` | Auto-scrolls to `mainTop: -575` | Auto-scrolls to `mainTop: -675` | Auto-scrolls to `mainTop: -582` | Auto-scrolls to `mainTop: -1451` | Auto-scrolls to `mainTop: -1526` |
| `/applicant/login`, `/applicant/register`, `/authority/login` | Centered `720px`/`860px` card, `0` overflow | Same, `0` overflow | Header `162px`, `0` overflow | Header `156px`, 1-col form, `0` overflow | Header `132px`, 1-col form, `0` overflow |
| `/modules/sama-veda` | `1240px` root, `0` overflow | `1240px` root, `0` overflow | **Tab bar overflows (`r=895px`, 2 tabs hidden w/o scrollbar)** | **Auto-scrolls (`mainTop: -43`), glow orb `280px` clipped** | **Auto-scrolls (`mainTop: -107`), glow orb clipped** |
| `/modules/yajur-veda/anudaan` | Double container padding (`56px` top, `52px` side) | Same | Double padding (`36px` top, `32px` side) | **Double padding (`48px` top, `32px` side) squeezes hero (`anudaan-portal__mobile-390.png`)** | Same double squeeze |
| `/atharva-veda/grievance/test-id` (`WorkspaceShell`) | **0px content padding; floating mobile toggle overlaps `Profile` button** | Same | Unverified live at 768 (same CSS <=1024px) | **P0: 260px `UnifiedSidebar` stays open, leaving `130px` for `<main>` (`grievance-unauth-shell__mobile-390.png`)** | **260px sidebar leaves `100px` for `<main>` (by CSS)** |
| `/modules/yajur-veda/anudaan/sanction/test-id` | **P0: 3 headers, 2 sidebars, floating toggle overlaps sidebar** | Same | Same | Double shell + 260px sidebar squeeze | Same |

## 2. Key Desktop & Mobile Findings

1. **Workshell Collapse Failure (`<= 1024px`):**
   - **Code Cause 1:** `UnifiedSidebar.tsx` (L1043, L1065) uses `.vyasa-sidebar-desktop-container` and `.vyasa-sidebar-mobile-toggle`, which have **zero CSS definitions** anywhere in the repo.
   - **Code Cause 2:** `index.css` (L346–388) applies `flex-direction: column !important` to `.vyasa-portal-workspace-layout`, `.vyasa-admin-layout`, and `.vyasa-applicant-workspace-layout` (the outer `100vh` shell) instead of `.vyasa-workspace-body` (the row container holding `<aside>` and `<main>`).
   - **Evidence:** [grievance-unauth-shell__mobile-390.png](./screenshots/grievance-unauth-shell__mobile-390.png) shows `UnifiedSidebar` at `260px` and `.vyasa-workspace-canvas` clipped to `130px` (`x: 260..390`).

2. **Mobile Pillar Card Clipping on Landing (`<= 390px`):**
   - **Code Cause:** `LandingPage.css` L2944 sets `.vyasa-signature-pillars__grid { grid-template-columns: 1fr; }` instead of `minmax(0, 1fr)`, allowing `.vyasa-pillar-card--anudaan` to expand to `404px` on `390px` and `374px` on `360px`, silently clipped by `html, body, #root { overflow-x: hidden }`.
   - **Evidence:** [landing-pillars__mobile-390.png](./screenshots/landing-pillars__mobile-390.png).

3. **Heavy Public Header & Small Touch Targets:**
   - At `768px` and `390px`, the 2-tier public header consumes **`144px–162px`** (`17%–19%` of viewport height).
   - Mobile hamburger toggle `.vyasa-mobile-toggle` measures **`36×32px`** (390px) and **`34×30px`** (360px), below the `44×44px` minimum touch target guideline.
   - Desktop `PublicNavbar` nav links measure `22px–31px` height (`1280px`/`1440px`).

4. **Unresponsive Split-Panes (Verified by Code Inspection):**
   - `VcDirectivesPage.tsx` (L454) and `AuthorityDirectivesPage.tsx` (L360) use inline `gridTemplateColumns: 'minmax(310px, 370px) minmax(0, 1fr)'` with no responsive media query, which cannot stack vertically on `<768px` screens.

5. **Hidden Horizontal Scroll Tabs on Tablet (`768px`):**
   - `.samiksha-nav-bar` (`samiksha.css` L89–104) hides scrollbars (`scrollbar-width: none; display: none`) with no left/right fade or scroll affordance, clipping `CAM-AI Projects` and `Fellowship Schemes` off-screen ([samiksha__tablet-768.png](./screenshots/samiksha__tablet-768.png)).

## 3. Visual Evidence Index

- [Cold-load VedicInvocation overlay](./screenshots/cold-load-invocation.png)
- [Landing desktop 1440px](./screenshots/landing__desktop-1440.png) & [1280px](./screenshots/landing__desktop-1280.png)
- [Landing mobile 360px](./screenshots/landing__mobile-360.png) & [Landing pillar card clipped at 390px](./screenshots/landing-pillars__mobile-390.png)
- [Public mobile drawer 390px](./screenshots/mobile-drawer__mobile-390.png)
- [PhD Assistant auto-scrolled past header 1440px](./screenshots/phd-admission__desktop-1440.png)
- [Samiksha 1440px](./screenshots/samiksha__desktop-1440.png), [Tablet 768px clipped tabs](./screenshots/samiksha__tablet-768.png), & [Mobile 390px auto-scrolled](./screenshots/samiksha__mobile-390.png)
- [Anudaan Portal 1440px dual active nav](./screenshots/anudaan-portal__desktop-1440.png) & [Mobile 390px double padding](./screenshots/anudaan-portal__mobile-390.png)
- [Anudaan Sanction nested double shell 1440px](./screenshots/sanction-double-shell__desktop-1440.png)
- [Grievance unguarded shell 1440px](./screenshots/grievance-unauth-shell__desktop-1440.png) & [Mobile 390px 130px content squeeze](./screenshots/grievance-unauth-shell__mobile-390.png)
