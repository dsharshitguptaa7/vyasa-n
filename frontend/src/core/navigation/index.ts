export interface ModuleNavItem {
  key: string;
  name: string;
  path: string;
  vedaDomain: 'rig-veda' | 'yajur-veda' | 'sama-veda' | 'atharva-veda' | 'admin';
  description: string;
  requiredRoles?: string[];
  isEnabled: boolean;
}

export const VEDA_MODULE_NAV: ModuleNavItem[] = [
  {
    key: 'rig-veda',
    name: 'Rig Veda (अन्वेषण)',
    path: '/modules/anveshan',
    vedaDomain: 'rig-veda',
    description: 'Research & Knowledge Creation',
    isEnabled: true,
  },
  {
    key: 'yajur-veda',
    name: 'Yajur Veda (अनुदान)',
    path: '/admin/anudaan',
    vedaDomain: 'yajur-veda',
    description: 'Research Administration & Publication Incentives',
    isEnabled: true,
  },
  {
    key: 'sama-veda',
    name: 'Sama Veda (समीक्षा)',
    path: '/modules/sama-veda',
    vedaDomain: 'sama-veda',
    description: 'Research Recognition & Communication',
    isEnabled: true,
  },
  {
    key: 'atharva-veda',
    name: 'Atharva Veda (निवारण)',
    path: '/modules/atharva-veda/nivaran',
    vedaDomain: 'atharva-veda',
    description: 'Grievance Redressal & Institutional Well-Being',
    isEnabled: true,
  },
];
