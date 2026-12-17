import { IconName } from '@vyasa/ui';
import { getNivaranDestination, getRoleDashboardDestination } from '../utils/personaRouting';

export { getRoleDashboardDestination };

export interface NavItemConfig {
  id: string;
  label: string;
  path: string;
  icon: IconName;
  badge?: string;
  badgeVariant?: 'primary' | 'teal' | 'gold' | 'saffron' | 'danger' | 'neutral';
  action?: string;
  subitems?: {
    id: string;
    label: string;
    path: string;
    action?: string;
  }[];
}

export interface NavSectionConfig {
  id: string;
  title: string;
  badge?: string;
  items: NavItemConfig[];
}

export interface PersonaNavigationOptions {
  activeTab?: string;
  onAddAuthority?: () => void;
}

/**
 * Returns canonical Platform items (Dashboard & Profile) tailored by persona.
 */
export function getPlatformNavItems(auth: any): NavItemConfig[] {
  const user = auth?.user;
  const userRoles = (user?.roles || []).map((r: string) => r.toLowerCase());
  const isAdministrator =
    auth?.isSuperAdmin ||
    auth?.isAdmin ||
    userRoles.includes('super_admin') ||
    userRoles.includes('administrator');

  return [
    {
      id: 'dashboard',
      label: 'Dashboard',
      path: isAdministrator ? '/admin' : '/dashboard',
      icon: 'layout-dashboard',
    },
    {
      id: 'profile',
      label: 'My Profile',
      path: '/profile',
      icon: 'user',
    },
  ];
}

/**
 * Returns canonical Atharva Veda (NIVARAN) menu items based on user's authorized role.
 */
export function getNivaranNavItems(auth: any): NavItemConfig[] {
  const user = auth?.user;
  const userRoles = (user?.roles || []).map((r: string) => r.toLowerCase());
  const isSuperAdmin = !!auth?.isSuperAdmin;
  const isAdmin = !!auth?.isAdmin;
  const isAdministrator =
    isSuperAdmin || isAdmin || userRoles.includes('super_admin') || userRoles.includes('administrator');
  const isManager = !!auth?.isManager;
  const isAssistantDean = !!auth?.isAssistantDean;
  const isAssociateDean = !!auth?.isAssociateDean;
  const isDean = !!auth?.isDean;
  const isAuthority = !!auth?.isAuthority;
  const nivaranDestination = getNivaranDestination(auth || { isAuthenticated: true, isApplicant: true });

  // 1. Central Administrator / Super Admin
  if (isAdministrator) {
    return [
      {
        id: 'authorities',
        label: 'Authorities Management',
        path: '/admin/atharva/authorities',
        icon: 'users',
        subitems: [
          { id: 'all-authorities', label: 'All Authorities', path: '/admin/atharva/authorities' },
          { id: 'add-authority', label: 'Add Authority', path: '/admin/atharva/authorities', action: 'add-authority' },
          { id: 'bulk-upload', label: 'Import / Bulk Upload', path: '/admin/atharva/authorities' },
          { id: 'role-assignments', label: 'Role Assignments', path: '/admin/atharva/authorities' },
          { id: 'assignment-history', label: 'Assignment History', path: '/admin/atharva/audit-logs' },
        ],
      },
      {
        id: 'applicants',
        label: 'Applicant Directory',
        path: '/admin/atharva/applicants',
        icon: 'users',
      },
      {
        id: 'categories',
        label: 'Grievance Categories',
        path: '/admin/atharva/categories',
        icon: 'grid',
      },
      {
        id: 'subject-clusters',
        label: 'Subject Clusters',
        path: '/admin/atharva/subject-clusters',
        icon: 'layers',
      },
      {
        id: 'subjects',
        label: 'Subjects',
        path: '/admin/atharva/subjects',
        icon: 'book-open',
      },
      {
        id: 'grievance-clusters',
        label: 'Grievance Clusters',
        path: '/admin/atharva/grievance-clusters',
        icon: 'shield',
      },
      {
        id: 'audit-logs',
        label: 'Audit Explorer',
        path: '/admin/atharva/audit-logs',
        icon: 'file-text',
      },
      {
        id: 'my-efiles',
        label: 'My E-Files',
        path: '/atharva-veda/e-files',
        icon: 'layers',
      },
    ];
  }

  // 2. Grievance Manager (Triage & Closure)
  if (isManager) {
    return [
      {
        id: 'manager-queue',
        label: 'Case Triage Queue',
        path: '/atharva-veda/manager/queue',
        icon: 'clipboard',
      },
      {
        id: 'closure-queue',
        label: 'Closure Review',
        path: '/atharva-veda/manager/closure-queue',
        icon: 'check-circle',
      },
      {
        id: 'my-efiles',
        label: 'My E-Files',
        path: '/atharva-veda/e-files',
        icon: 'layers',
      },
      {
        id: 'student-records',
        label: 'Student Records',
        path: '/atharva-veda/student-records',
        icon: 'search',
      },
      {
        id: 'applicant-directory',
        label: 'Applicant Directory',
        path: '/atharva-veda/applicants',
        icon: 'users',
      },
      {
        id: 'committees',
        label: 'Committees Workspace',
        path: '/atharva-veda/committees',
        icon: 'users',
      },
    ];
  }

  // 3. Assistant Dean Desk
  if (isAssistantDean) {
    return [
      {
        id: 'assigned-cases',
        label: 'Assigned Cases',
        path: '/atharva-veda/assistant-dean/dashboard',
        icon: 'clipboard',
      },
      {
        id: 'my-efiles',
        label: 'My E-Files',
        path: '/atharva-veda/e-files',
        icon: 'layers',
      },
      {
        id: 'student-records',
        label: 'Student Records',
        path: '/atharva-veda/student-records',
        icon: 'search',
      },
      {
        id: 'applicant-directory',
        label: 'Applicant Directory',
        path: '/atharva-veda/applicants',
        icon: 'users',
      },
      {
        id: 'committees',
        label: 'Committees Workspace',
        path: '/atharva-veda/committees',
        icon: 'users',
      },
    ];
  }

  // 4. Associate Dean Desk
  if (isAssociateDean) {
    return [
      {
        id: 'jurisdiction-cases',
        label: 'Jurisdictional Cases',
        path: '/atharva-veda/associate-dean/dashboard',
        icon: 'clipboard',
      },
      {
        id: 'my-efiles',
        label: 'My E-Files',
        path: '/atharva-veda/e-files',
        icon: 'layers',
      },
      {
        id: 'student-records',
        label: 'Student Records',
        path: '/atharva-veda/student-records',
        icon: 'search',
      },
      {
        id: 'applicant-directory',
        label: 'Applicant Directory',
        path: '/atharva-veda/applicants',
        icon: 'users',
      },
      {
        id: 'committees',
        label: 'Committees Workspace',
        path: '/atharva-veda/committees',
        icon: 'users',
      },
    ];
  }

  // 5. Dean / Vice Chancellor Executive Command Center
  if (isDean || userRoles.includes('vice_chancellor') || userRoles.includes('vc')) {
    return [
      {
        id: 'executive-review',
        label: 'Executive Command Center',
        path: '/atharva-veda/dean/dashboard',
        icon: 'clipboard',
      },
      {
        id: 'executive-reports',
        label: 'Executive Reports',
        path: '/atharva-veda/dean/reports',
        icon: 'file-text',
      },
      {
        id: 'my-efiles',
        label: 'My E-Files',
        path: '/atharva-veda/e-files',
        icon: 'layers',
      },
      {
        id: 'student-records',
        label: 'Student Records',
        path: '/atharva-veda/student-records',
        icon: 'search',
      },
      {
        id: 'applicant-directory',
        label: 'Applicant Directory',
        path: '/atharva-veda/applicants',
        icon: 'users',
      },
      {
        id: 'committees',
        label: 'Committees Workspace',
        path: '/atharva-veda/committees',
        icon: 'users',
      },
    ];
  }

  // 6. Generic Institutional Authority
  if (isAuthority) {
    return [
      {
        id: 'authority-cases',
        label: 'Authority Cases',
        path: nivaranDestination,
        icon: 'clipboard',
      },
      {
        id: 'my-efiles',
        label: 'My E-Files',
        path: '/atharva-veda/e-files',
        icon: 'layers',
      },
      {
        id: 'student-records',
        label: 'Student Records',
        path: '/atharva-veda/student-records',
        icon: 'search',
      },
      {
        id: 'applicant-directory',
        label: 'Applicant Directory',
        path: '/atharva-veda/applicants',
        icon: 'users',
      },
      {
        id: 'committees',
        label: 'Committees Workspace',
        path: '/atharva-veda/committees',
        icon: 'users',
      },
    ];
  }

  // 7. Default Scholar / Applicant Navigation
  return [
    {
      id: 'submit-grievance',
      label: 'Submit Grievance',
      path: '/atharva-veda/submit',
      icon: 'file-text',
    },
    {
      id: 'my-grievances',
      label: 'My Grievances',
      path: '/atharva-veda/my-grievances',
      icon: 'clipboard',
    },
    {
      id: 'my-efiles',
      label: 'My E-Files',
      path: '/atharva-veda/e-files',
      icon: 'layers',
    },
    {
      id: 'my-student-record',
      label: 'My Student Record',
      path: '/atharva-veda/student-records/me',
      icon: 'graduation-cap',
    },
  ];
}

/**
 * Returns canonical Yajur Veda (ANUDAAN) navigation items.
 */
export function getAnudaanNavItems(auth?: any): NavItemConfig[] {
  const user = auth?.user;
  const userRoles = ((user?.roles as string[]) || []).map((r: string) => r.toLowerCase());
  const userPermissions = (((user?.permissions as string[]) || []).map((p: string) => p.toLowerCase()));
  const isSuperAdmin = !!auth?.isSuperAdmin;
  const isAdmin = !!auth?.isAdmin;
  const isAdministrator =
    isSuperAdmin || isAdmin || userRoles.includes('super_admin') || userRoles.includes('administrator');
  const isAnudaanAdmin = isAdministrator || userRoles.includes('anudaan_admin');
  const isAnudaanFinance = isAnudaanAdmin || userRoles.includes('anudaan_finance_officer') || userPermissions.includes('anudaan:finance:manage');
  const isAnudaanGallery = isAnudaanAdmin || userRoles.includes('anudaan_gallery_editor') || userPermissions.includes('anudaan:gallery:edit');
  const isAnudaanConfig = isAnudaanAdmin || userPermissions.includes('anudaan:config:manage');

  const items: NavItemConfig[] = [
    {
      id: 'anudaan-portal',
      label: 'Incentive Portal',
      path: '/modules/yajur-veda/anudaan',
      icon: 'building',
    },
    {
      id: 'anudaan-apply',
      label: 'Apply for Incentive',
      path: '/modules/yajur-veda/anudaan/apply',
      icon: 'file-text',
    },
    {
      id: 'anudaan-track',
      label: 'Track Application',
      path: '/modules/yajur-veda/anudaan/track',
      icon: 'search',
    },
  ];

  if (isAnudaanFinance) {
    items.push({
      id: 'anudaan-admin-impact',
      label: 'Incentive Impact & Finance',
      path: '/admin/anudaan',
      icon: 'layout-dashboard',
    });
  }

  if (isAnudaanGallery) {
    items.push({
      id: 'anudaan-admin-gallery',
      label: 'Researcher Gallery CMS',
      path: '/admin/anudaan/gallery',
      icon: 'layers',
    });
  }

  if (isAnudaanConfig) {
    items.push({
      id: 'anudaan-admin-config',
      label: 'Showcase Configuration',
      path: '/admin/anudaan/config',
      icon: 'settings',
    });
  }

  return items;
}

/**
 * Returns canonical Rig Veda (ANVESHAN) navigation items for authorized directory actors.
 * Enforces personal-data privacy and excludes super_admin, applicant, and associate_dean accounts.
 */
export function getAnveshanNavItems(auth: any): NavItemConfig[] {
  const user = auth?.user;
  const userRoles = (user?.roles || []).map((r: string) => r.toLowerCase());
  const isSuperAdmin = !!auth?.isSuperAdmin || userRoles.includes('super_admin');
  const isSupervisor =
    !isSuperAdmin && (Boolean(auth?.isSupervisor) || userRoles.includes('supervisor'));
  const authorityRole = (auth?.authorityRole || user?.authority_role || '').toUpperCase();
  const isAnveshanDirectoryActor =
    !isSuperAdmin &&
    (Boolean(auth?.isManager) ||
      Boolean(auth?.isAssistantDean) ||
      Boolean(auth?.isDean) ||
      Boolean(auth?.isViceChancellor) ||
      ['MANAGER', 'ASSISTANT_DEAN', 'DEAN', 'VICE_CHANCELLOR'].includes(authorityRole) ||
      userRoles.includes('vice_chancellor'));

  if (!isAnveshanDirectoryActor) {
    if (isSupervisor) {
      return [
        {
          id: 'anveshan-supervisor-portal',
          label: 'My Supervisor Profile',
          path: '/modules/anveshan/supervisor',
          icon: 'user',
        },
      ];
    }
    return [];
  }

  return [
    {
      id: 'anveshan-researcher-repository',
      label: 'Researcher Repository',
      path: '/modules/anveshan/researchers',
      icon: 'users',
    },
    {
      id: 'anveshan-supervisors',
      label: 'Supervisor Directory',
      path: '/modules/anveshan/supervisors',
      icon: 'users',
    },
    {
      id: 'anveshan-research-centres',
      label: 'Research Centre Directory',
      path: '/modules/anveshan/research-centres',
      icon: 'building',
    },
    {
      id: 'anveshan-research-scholars',
      label: 'Research Scholars Directory',
      path: '/modules/anveshan/scholars',
      icon: 'users',
    },
    {
      id: 'anveshan-research-analytics',
      label: 'Research Analytics',
      path: '/modules/anveshan/analytics',
      icon: 'bar-chart',
    },
    {
      id: 'anveshan-document-review-queue',
      label: 'Document Review Queue',
      path: '/modules/anveshan/documents/reviews',
      icon: 'file-text',
    },
    ...(Boolean(auth?.isManager) || authorityRole === 'MANAGER'
      ? ([
          {
            id: 'anveshan-bulk-import',
            label: 'Bulk Entry & Import',
            path: '/modules/anveshan/bulk-import',
            icon: 'upload',
          },
        ] satisfies NavItemConfig[])
      : []),
  ];
}

/**
 * Returns canonical Sama Veda (SAMIKSHA) navigation items.
 */
export function getSamikshaNavItems(auth: any): NavItemConfig[] {
  const user = auth?.user;
  const userRoles = (user?.roles || []).map((r: string) => r.toLowerCase());
  const isSuperAdmin = !!auth?.isSuperAdmin || userRoles.includes('super_admin');
  const isAdmin = !!auth?.isAdmin;
  const isAdministrator =
    isSuperAdmin || isAdmin || userRoles.includes('super_admin') || userRoles.includes('administrator');
  const isSamaAdmin = isAdministrator || userRoles.includes('sama_content_admin');
  const isSamaEditor = isSamaAdmin || userRoles.includes('sama_content_editor');
  const authorityRole = (auth?.authorityRole || user?.authority_role || '').toUpperCase();
  const isPhdTrackerActor =
    !isSuperAdmin &&
    (Boolean(auth?.isManager) ||
      Boolean(auth?.isAssistantDean) ||
      Boolean(auth?.isDean) ||
      Boolean(auth?.isViceChancellor) ||
      ['MANAGER', 'ASSISTANT_DEAN', 'DEAN', 'VICE_CHANCELLOR'].includes(authorityRole) ||
      userRoles.includes('vice_chancellor'));

  const items: NavItemConfig[] = [
    {
      id: 'publications',
      label: 'Research Publications',
      path: '/modules/sama-veda/publications',
      icon: 'file-text',
    },
    {
      id: 'bulletins',
      label: 'Research Bulletins',
      path: '/modules/sama-veda/bulletins',
      icon: 'bell',
    },
    {
      id: 'certificates',
      label: 'Certificate Verification',
      path: '/modules/sama-veda/certificates',
      icon: 'check-circle',
    },
    {
      id: 'cam-projects',
      label: 'CAM-AI Projects',
      path: '/modules/sama-veda/cam-projects',
      icon: 'grid',
    },
    {
      id: 'fellowships',
      label: 'Fellowship Schemes',
      path: '/modules/sama-veda/fellowships',
      icon: 'graduation-cap',
    },
  ];

  if (isPhdTrackerActor) {
    items.unshift(
      {
        id: 'phd-dashboard',
        label: 'Ph.D. Process Overview',
        path: '/modules/sama-veda/phd',
        icon: 'clipboard',
      },
      {
        id: 'phd-register',
        label: 'Ph.D. Candidate Register',
        path: '/modules/sama-veda/phd/candidates',
        icon: 'book-open',
      }
    );
  }

  if (isSamaEditor) {
    items.push({
      id: 'sama-cms',
      label: 'समीक्षा CMS',
      path: '/admin/sama',
      icon: 'edit',
    });
  }

  if (isSamaAdmin) {
    items.push({
      id: 'sama-import',
      label: 'Data Ingestion',
      path: '/admin/sama/import',
      icon: 'layers',
    });
  }

  return items;
}

/**
 * Returns Veda Governance & Research Portals.
 */
export function getVedaPortalsNavItems(): NavItemConfig[] {
  return [
    {
      id: 'atharva-veda',
      label: 'Atharva Veda (निवारण)',
      path: '/atharva-veda/workspace',
      icon: 'shield',
    },
    {
      id: 'sama-veda',
      label: 'Sama Veda (समीक्षा)',
      path: '/modules/sama-veda',
      icon: 'book-open',
    },
    {
      id: 'yajur-veda',
      label: 'Yajur Veda (अनुदान)',
      path: '/modules/yajur-veda/anudaan',
      icon: 'scale',
    },
    {
      id: 'rig-veda',
      label: 'Rig Veda (शोधसेतु)',
      path: '/modules/rig-veda',
      icon: 'file-text',
    },
  ];
}

/**
 * Returns Utilities navigation items (Notifications, Settings, Guidelines).
 */
export function getUtilitiesNavItems(auth: any): NavItemConfig[] {
  const user = auth?.user;
  const userRoles = (user?.roles || []).map((r: string) => r.toLowerCase());
  const isAdministrator =
    auth?.isSuperAdmin ||
    auth?.isAdmin ||
    userRoles.includes('super_admin') ||
    userRoles.includes('administrator');

  return [
    {
      id: 'notifications',
      label: 'Notifications',
      path: '/notifications',
      icon: 'bell',
    },
    {
      id: 'settings',
      label: 'Settings',
      path: isAdministrator ? '/admin' : '/profile',
      icon: 'settings',
    },
    {
      id: 'help',
      label: 'Guidelines & Help',
      path: '/phd-admission',
      icon: 'info',
    },
  ];
}

export function getVcNavItems(auth: any): NavItemConfig[] {
  const userRoles = ((auth?.user?.roles as string[]) || []).map((r) => r.toLowerCase());
  const isVc = Boolean(
    auth?.isViceChancellor || userRoles.includes('vice_chancellor') || userRoles.includes('vc')
  );
  if (isVc) {
    return [
      {
        id: 'vc-directives',
        label: 'VC Directives & Communications',
        path: '/vc/directives',
        icon: 'mail',
      },
    ];
  }
  return [];
}
