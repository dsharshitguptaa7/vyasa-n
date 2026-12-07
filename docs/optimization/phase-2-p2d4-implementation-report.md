# VYASAᴺ — Phase 2 / P2-D4 Implementation Report
## AdminSidebar & Navigation Hygiene (`NAV-011`) + Knowledge Centre Breadcrumbs

**Date:** 2026-12-04  
**Scope:** Strictly **Phase 2 / P2-D4** (`NAV-011` AdminSidebar hygiene, mobile open-toggle touch target sizing, segment-safe active route matching, `/admin/anudaan/config` sidebar link, and accessible semantic breadcrumbs across the 5 Knowledge Centre subpages).  
**Exclusions Enforced:** P2-D3 `<AdminOutletLayout />` routing architecture in `App.tsx`, `WorkspaceShell`, `AdminShell`, `ShellContext`, `AdminRoute` guards, backend/database files, package lockfiles, and `ISS-028` (Vitest harness) were **not** modified. No commits or pushes performed.

---

## 1. Files Modified & Added in P2-D4 (7 Files)

| File | Change Summary |
|---|---|
| `frontend/src/admin/components/AdminSidebar.tsx` | Removed duplicate `"System Settings"` (`/admin`), `"Import / Bulk Upload"`, `"Role Assignments"`, and `"Assignment History"` links; added `"Showcase Configuration"` (`/admin/anudaan/config`, gated on `isAnudaanConfig`); replaced raw `startsWith` matching with `normalizeAdminPath` + `matchesAdminRoute` segment-boundary matching (`EXACT_MATCH_ADMIN_PATHS` for `/admin`, `/admin/sama`, `/admin/anudaan`, `/admin/knowledge-centre`); removed hardcoded `isAllSelected = sub.id === 'all-authorities'` in favor of `matchesAdminRoute` (`sub.action !== 'add-authority'`); updated mobile toggle button inline style to `minWidth: '44px'`, `minHeight: '44px'`. |
| `frontend/src/admin/pages/knowledge/KnowledgeBreadcrumb.tsx` *(New)* | Reusable semantic `<nav aria-label="Knowledge Centre breadcrumb">` + `<ol>` breadcrumb component rendering React Router `<Link>` navigation items, `aria-hidden="true"` `/` separators, keyboard focus ring styles, and `aria-current="page"` on the current page crumb. |
| `frontend/src/admin/pages/knowledge/ApprovalQueuePage.tsx` | Replaced non-semantic clickable `<span>` breadcrumb with `<KnowledgeBreadcrumb />`. |
| `frontend/src/admin/pages/knowledge/DocumentDetailPage.tsx` | Replaced non-semantic clickable `<span>` breadcrumbs (`Knowledge Centre`, `Documents`) with `<KnowledgeBreadcrumb />`. |
| `frontend/src/admin/pages/knowledge/FailedProcessingPage.tsx` | Replaced non-semantic clickable `<span>` breadcrumb with `<KnowledgeBreadcrumb />`. |
| `frontend/src/admin/pages/knowledge/ProcessingQueuePage.tsx` | Replaced non-semantic clickable `<span>` breadcrumb with `<KnowledgeBreadcrumb />`. |
| `frontend/src/admin/pages/knowledge/UploadDocumentPage.tsx` | Replaced non-semantic clickable `<span>` breadcrumbs (`Knowledge Centre`, `Documents`) with `<KnowledgeBreadcrumb />`. |

---

## 2. `NAV-011` Issue-Wise Findings & Resolutions

### A. Duplicate `Overview` and `System Settings`
- **Investigation:** Both `{ id: 'overview', path: '/admin' }` and `{ id: 'settings', path: '/admin' }` pointed directly to `AdminDashboardPage` (`/admin`). No `/admin/settings` route or `?tab=settings` panel exists in `App.tsx` or `AdminDashboardPage.tsx` (platform module toggles live directly on `AdminDashboardPage`, while showcase visibility settings live at `/admin/anudaan/config`). Having both links caused simultaneous double-highlighting in `Core Governance` whenever visiting `/admin`.
- **Resolution:** Removed the duplicate `"System Settings"` (`/admin`) item from `Core Governance`, leaving `"Overview"` (`/admin`), `"VC Account Governance"` (`/admin/vc`), and `"Audit Explorer"` (`/admin/atharva/audit-logs`) cleanly without inventing any speculative route.

### B. Authorities Submenu Destination Mapping
| Pre-P2-D4 Subitem | Original Destination | Audit Finding | Post-P2-D4 Action |
|---|---|---|---|
| `all-authorities` (`All Authorities`) | `/admin/atharva/authorities` | Real directory route (`AuthoritiesPage`). | **Kept** (`/admin/atharva/authorities`, exact match). |
| `add-authority` (`Add Authority`) | `/admin/atharva/authorities` (`action: 'add-authority'`) | Triggers `"Provision Institutional Authority"` modal via `ShellContext` / `onAddAuthority` (fallback navigates to `/admin/atharva/authorities`). | **Kept** (`action: 'add-authority'`). |
| `bulk-upload` (`Import / Bulk Upload`) | `/admin/atharva/authorities` | `AuthoritiesPage.tsx` has no CSV/bulk upload modal or endpoint; label misled administrators and duplicated `All Authorities`. | **Removed** (no speculative destination created). |
| `role-assignments` (`Role Assignments`) | `/admin/atharva/authorities` | Duplicated `All Authorities`; role assignments to clusters already have dedicated sibling sidebar items (`/admin/atharva/subject-clusters`, `/admin/atharva/grievance-clusters`). | **Removed** duplicate stub. |
| `assignment-history` (`Assignment History`) | `/admin/atharva/audit-logs` | Exact duplicate destination of `Core Governance → Audit Explorer`. | **Removed** duplicate (see C below). |

- Also replaced the hardcoded `const isAllSelected = sub.id === 'all-authorities'` check (`AdminSidebar.tsx` L673 prior) with route-aware `const isSubActive = sub.action !== 'add-authority' && matchesAdminRoute(location.pathname, sub.path)` and `<NavLink end />`.

### C. `Assignment History` vs. `Audit Explorer`
- **Investigation:** `AuditLogsPage.tsx` initializes `moduleFilter` to `'atharva_veda'` and does not parse URL query overrides; both `Audit Explorer` and `Assignment History` opened `/admin/atharva/audit-logs` identically.
- **Resolution:** Retained `"Audit Explorer"` (`/admin/atharva/audit-logs`) inside `Core Governance` as the single canonical audit entry and removed the duplicate `"Assignment History"` subitem under `Authorities`.

### D. Before / After Admin Navigation Matrix
| Section | Before P2-D4 | After P2-D4 | Route Validated in `App.tsx` |
|---|---|---|---|
| **Core Governance** | `Overview` (`/admin`), `VC Account Governance` (`/admin/vc`), `Audit Explorer` (`/admin/atharva/audit-logs`), `System Settings` (`/admin`) | `Overview` (`/admin`), `VC Account Governance` (`/admin/vc`), `Audit Explorer` (`/admin/atharva/audit-logs`) | Yes |
| **SAMIKSHA (Sama Veda)** | `Overview` (`/admin/sama`), `Publications`, `Authors & Scopus`, `Bulletins`, `Certificates`, `CAM-AI Schemes`, `Spotlights`, `Data Import` | Unchanged (matches verified routes; exact matching on `/admin/sama`) | Yes |
| **NIVARAN (Atharva Veda)** | `Authorities` (+ 5 duplicate/stub subitems), `Applicant Directory`, `Grievance Categories`, `Subject Clusters`, `Subjects`, `Grievance Clusters` | `Authorities` (+ `All Authorities` & `Add Authority`), `Applicant Directory`, `Grievance Categories`, `Subject Clusters`, `Subjects`, `Grievance Clusters` | Yes |
| **अनुदान MANAGEMENT** | `Incentive Sanction Register` (`/admin/anudaan`), `Felicitation Management` (`/admin/anudaan/felicitations`), `Researcher Gallery` (`/admin/anudaan/gallery`) *(missing `/admin/anudaan/config` despite `isAnudaanConfig` section gate)* | Adds `Showcase Configuration` (`/admin/anudaan/config`, icon `settings`, gated on `isAnudaanConfig`) alongside existing items | Yes (`App.tsx:969`) |
| **AI KNOWLEDGE CENTRE** | 6 items (`Knowledge Dashboard`, `Document Library`, `Upload Document`, `Approval Queue`, `Processing Queue`, `Failed Extractions`) | Unchanged destinations; segment-aware matching highlights `Document Library` on nested `/admin/knowledge-centre/documents/:documentId` | Yes |

### E. Active Route Matching (`normalizeAdminPath` + `matchesAdminRoute`)
- Replaced raw `location.pathname.startsWith(item.path)` with segment-boundary matching:
  - Trailing slashes are stripped via `normalizeAdminPath`.
  - Exact portal roots (`EXACT_MATCH_ADMIN_PATHS`: `'/admin'`, `'/admin/sama'`, `'/admin/anudaan'`, `'/admin/knowledge-centre'`) require `current === target`.
  - Nested hierarchical items match `current === target || current.startsWith(\`\${target}/\`)`, ensuring `/admin/atharva/applicants/:userId` highlights `Applicant Directory`, `/admin/knowledge-centre/documents/:documentId` highlights `Document Library`, `/admin/atharva/subjects` does not collide with `/admin/atharva/subject-clusters`, and `/admin/anudaan/config` highlights `Showcase Configuration` exclusively.
  - When explicit `activeTab` prop is passed (standalone tests), `isCurrentActive` matches strictly `activeTab === item.id`; when omitted (inside `<AdminOutletLayout />`), `matchesAdminRoute(location.pathname, item.path)` drives active highlighting dynamically.

### F. Mobile Accessibility Measurements (`390×844` and `768×900`)
- Updated `AdminSidebar` mobile trigger button (`[aria-label="Toggle admin navigation menu"]`) from `minHeight: '40px'` to `minWidth: '44px', minHeight: '44px'`.
- Preserved drawer focus initialization, `Shift+Tab` / `Tab` keyboard trap, backdrop click close, `Escape`-to-close, and focus restoration back to `[aria-label="Toggle admin navigation menu"]`.

### G. Knowledge Centre Breadcrumb Modernization
- Created `KnowledgeBreadcrumb.tsx` and replaced non-semantic `<span onClick={() => navigate(...)}>` breadcrumbs across all 5 Knowledge Centre pages (`ApprovalQueuePage`, `DocumentDetailPage`, `FailedProcessingPage`, `ProcessingQueuePage`, `UploadDocumentPage`) with semantic `<nav aria-label="Knowledge Centre breadcrumb">`, React Router `<Link>` navigation controls, and `aria-current="page"` on the current leaf label while keeping visual typography consistent.

---

## 3. Build & Playwright Verification Results

> **Mocked Auth/API Note:** Live backend database credentials were not executed; automated browser checks (`phase2_p2d4_verify.mjs`) stubbed `/api/**` and `window.WebSocket` against `http://localhost:5173`.

### A. TypeScript Typecheck & Production Build (`npm run build:frontend`)
- **Command:** `npm run --prefix "c:\Projects\VYASA" build:frontend` (`tsc -b && vite build`)
- **Result:** **Passed** (`exit code 0`, `355` modules transformed, built in `1.23s`, `0` errors).

### B. Playwright `NAV-011`, Breadcrumb & Regression Results (`phase2_p2d4_verify.mjs`)
- **Deduplication Check (`super_admin` on `/admin`):** `hasSystemSettings: false`, `hasAssignmentHistory: false`, `hasBulkUpload: false`, `hasRoleAssignments: false`, `hasAnudaanConfig: true`, `overviewCount: 1`, `auditCount: 1`.
- **Exact, Nested & Sibling Route Active Matching (13 test cases):**
  - Routes tested: `/admin`, `/admin/vc`, `/admin/atharva/audit-logs`, `/admin/atharva/authorities`, `/admin/atharva/applicants/app-1`, `/admin/atharva/subjects`, `/admin/atharva/subject-clusters`, `/admin/sama`, `/admin/sama/publications`, `/admin/anudaan`, `/admin/anudaan/config`, `/admin/knowledge-centre`, `/admin/knowledge-centre/documents/00000000-0000-0000-0000-000000000001`.
  - Every single route resolved **strictly 1** active nav item matching its expected canonical label/href (`ariaCurrent: "page"`, `weight: "600"`).
  - Persistent shell regression checks at every step: `adminShellCount: 1`, `workspaceShellCount: 1`, `adminSidebarCount: 1`, `sameAdminShell: true`, `sameWorkspaceShell: true`, `sameSidebar: true`.
- **`/admin/anudaan/config` Direct Click & Permission-Only User (`anudaan:config:manage`):**
  - Direct sidebar click for `super_admin` navigated cleanly to `/admin/anudaan/config` with `Showcase Configuration` uniquely highlighted.
  - Permission-only officer (`roles: ['authority'], permissions: ['anudaan:config:manage']`) saw `ANUDAAN MANAGEMENT → Showcase Configuration` (`visible: true`, uniquely active at `/admin/anudaan/config`).
- **Authorities Submenu & Modal Callback:**
  - Verified strictly 2 subitems on `/admin/atharva/authorities`: `• All Authorities` and `Add Authority` (both `/admin/atharva/authorities`).
  - Clicking `Add Authority` opened `"Provision Institutional Authority"` modal cleanly via `ShellContext` without shell remount.
- **Knowledge Centre Semantic Breadcrumbs & Keyboard Activation:**
  - Verified across all 5 pages (`approvals`, `failed`, `processing`, `upload`, `documents/:documentId`): `<nav aria-label="Knowledge Centre breadcrumb">`, `[aria-current="page"]` exact leaf match, semantic `<Link>` focus + `Enter` navigation landed on expected targets (`/admin/knowledge-centre` or `/admin/knowledge-centre/documents`), and `stillSameShell: true` on all 5 transitions.
- **Mobile Drawer A11y (`390×844` & `768×900`):**
  - Both viewports measured `overflow: false`.
  - Toggle button measured `160.52 × 44px` (`≥ 44×44px`) on both viewports.
  - Close button measured `44 × 44px` on both viewports.
  - `Shift+Tab` stayed trapped inside `[role="dialog"][aria-label="Admin Navigation Menu"]` (`focusTrapped: true`); backdrop click closed drawer (`backdropClosed: true`); `Escape` closed drawer and restored focus to `[aria-label="Toggle admin navigation menu"]` (`focusRestored: true`).
- **Console / Page Errors:** `consoleErrorsCount: 0` across the complete Playwright run.

---

## 4. Known Limitations & Risks
- **Mocked Backend Verification:** Playwright runtime verification used mocked `/api/**` JSON payloads and mocked WebSocket connections rather than a live PostgreSQL/FastAPI session.
- **Vitest Baseline (`ISS-028`):** Global Vitest collection infrastructure remains pre-existing and out of scope for P2-D4.

---

## 5. Stop Condition Confirmation
- All **P2-D4** (`NAV-011` and Knowledge Centre breadcrumb) work is complete and verified.
- Stopping here without initiating additional optimization phases pending explicit approval.
