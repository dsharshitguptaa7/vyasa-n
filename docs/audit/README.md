# VYASAᴺ — Full Platform UI/UX, Workshell & Experience Audit

**Audit Date:** 2026-12-02  
**Scope:** VYASAᴺ Frontend (`frontend/src/`, `packages/ui/src/`)  
**Mode:** Strict Investigation-Only Audit (Zero source, CSS, routing, schema, or dependency changes)  
**Environment Observed:** Live Vite dev server (`http://localhost:5173`) + backend (`http://localhost:8000`) inspected via Edge/Playwright across `1440×900`, `1280×800`, `768×1024`, `390×844`, and `360×800`; static inspection of routes, shells, styles, and modules; Vitest (`npm run --prefix frontend test`) attempted (failed at collection across 98 test files due to `TypeError: Cannot read properties of undefined (reading 'config')`).

## Deliverables Index

1. [Report 1 — Executive Summary](./01-executive-summary.md)
2. [Report 2 — Architecture Audit](./02-architecture-audit.md)
3. [Report 3 — Workshell Audit](./03-workshell-audit.md)
4. [Report 4 — Page-by-Page Audit](./04-page-by-page-audit.md)
5. [Report 5 — Desktop & Mobile Audit](./05-desktop-mobile-audit.md)
6. [Report 6 — Performance Audit](./06-performance-audit.md)
7. [Report 7 — Issue Register](./07-issue-register.md)
8. [Report 8 — Optimization Roadmap](./08-optimization-roadmap.md)

## Quick Summary of Root Causes

The platform feels fragmented not because individual features are broken, but because of **five systemic architectural fractures**:

1. **Fragmented Shell & Padding Ownership:** `WorkspaceShell` (`frontend/src/components/layout/WorkspaceShell.tsx`) renders a bare `<main className="vyasa-workspace-canvas">` with zero padding, while sub-shells (`VyasaPortalLayout`, `ApplicantLayout`, `AdminShell`) wrap zero-padding `<div>`s and individual pages inconsistently apply `PageContainer` (`24px 32px 32px 32px`), `padding: '32px 0 60px'` (wiping horizontal padding), `padding: '24px 20px 48px'`, or `0px` padding.
2. **Broken Mobile Breakpoint Selectors in Workshell & Sidebars:** `UnifiedSidebar.tsx` uses `.vyasa-sidebar-desktop-container` and `.vyasa-sidebar-mobile-toggle`, neither of which has CSS rules anywhere in `frontend/src` or `packages/ui/src`. On 390px mobile, the 260px sidebar remains open alongside a 130px content column, and the floating mobile button overlaps the desktop sidebar's Profile button. Meanwhile, `index.css` applies `flex-direction: column` to `.vyasa-admin-layout` / `.vyasa-applicant-workspace-layout` / `.vyasa-portal-workspace-layout` (the outer shell, already a column) instead of `.vyasa-workspace-body` (the row flex container), and targets a dead selector `.vyasa-admin-main-canvas`.
3. **Nested & Unguarded Shells:** `/modules/yajur-veda/anudaan/sanction/:id` renders `WorkspaceShell` inside `PublicShell` (3 headers + 2 sidebars observed live); `/atharva-veda/student-records` for applicants renders `ApplicantLayout` (`WorkspaceShell`) inside `App.tsx`'s `WorkspaceShell`; `/atharva-veda/grievance/:id` lacks a route guard and exposes `ApplicantLayout`/`WorkspaceShell` to unauthenticated visitors.
4. **Competing Design Systems & Unscoped Global CSS:** Three active visual sub-systems coexist (`@vyasa/ui` ivory/navy `#0f2b48`, SAMIKSHA dark electric teal `#051329`/`#0d9488`, ANUDAAN `#0B2545`/`#B45309` with `--font-heading`), alongside dead dark-theme CSS (`frontend/src/styles/index.css`) + orphaned `components/common/Button.tsx` & `Card.tsx`. Additionally, `KnowledgeCenter.css` is imported globally in `frontend/src/index.css` and overrides `input[type="text"]`, `select`, `textarea`, `table`, `th`, `td`, and `.hidden` app-wide.
5. **Cold-Load Ceremony & Zero Route Splitting:** `VedicInvocation.tsx` blocks initial view for `minDuration = 6800ms` (+ 750ms fade; `9,586ms` measured on cold load), while `App.tsx` statically imports every page, admin console, and pillar (transferring `17.73 MB` across `250` dev requests on `/`, with `module-admin` at `922.8 KB` and `module-atharva-veda` at `545.0 KB` in `frontend/dist/assets`).
