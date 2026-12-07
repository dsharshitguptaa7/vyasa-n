import React, { useCallback, useMemo } from 'react';
import { Outlet, useLocation, useNavigate } from 'react-router-dom';
import { useAuth } from '../../context/AuthContext';
import { MainLayout } from './MainLayout';
import { PublicShell } from './PublicShell';
import { WorkspaceShell } from './WorkspaceShell';
import { AdminShell } from './AdminShell';
import { useShellContext } from './ShellContext';

const HOME_SPECIAL_TABS = new Set(['system', 'applicant', 'governance', 'phd-admission']);

/**
 * Resolves the active navigation tab identifier for public and dual-mode shells
 * directly from router location state so Outlet layouts stay stateless on navigation.
 */
export function resolvePublicTabFromLocation(pathname: string, search: string = ''): string {
  const path = pathname.toLowerCase();
  if (path === '/' && search) {
    const params = new URLSearchParams(search);
    const tab = params.get('tab');
    if (tab && HOME_SPECIAL_TABS.has(tab)) return tab;
  }
  if (path === '/phd-admission') return 'phd-admission';
  if (path.startsWith('/applicant/')) return 'applicant';
  if (path.startsWith('/authority/')) return 'governance';
  if (path.startsWith('/modules/rig-veda')) return 'rig-veda';
  if (path.startsWith('/modules/yajur-veda/anudaan') || path.startsWith('/anudaan')) return 'anudaan';
  if (path.startsWith('/modules/yajur-veda')) return 'pillars';
  if (
    path.startsWith('/modules/sama-veda') ||
    path.startsWith('/sama-veda') ||
    path.startsWith('/felicitation') ||
    path.startsWith('/verify/') ||
    path.startsWith('/certificates/verify/')
  ) {
    return 'samiksha';
  }
  if (path.startsWith('/atharva-veda/workspace')) return 'nivaran';
  if (path === '/contact-us' || path.startsWith('/contact-us/')) return 'contact-us';
  return 'overview';
}

/**
 * Resolves WorkspaceShell header tab context from the current route path.
 */
export function resolveWorkspaceTabFromLocation(pathname: string): string {
  const path = pathname.toLowerCase();
  if (path.startsWith('/notifications')) return 'notifications';
  if (path.startsWith('/vc/directives')) return 'vc-directives';
  if (path.startsWith('/directives')) return 'directives';
  if (path === '/phd-admission') return 'phd-admission';
  return 'governance';
}

function usePublicTabNavigation() {
  const navigate = useNavigate();

  return useCallback(
    (tabId: string) => {
      switch (tabId) {
        case 'overview':
          navigate('/');
          break;
        case 'vision':
        case 'values':
        case 'institution':
        case 'domains':
        case 'nivaran':
          navigate(`/#${tabId}`);
          break;
        case 'innovation':
          navigate('/#innovation');
          break;
        case 'pillars':
          navigate('/#domains');
          break;
        case 'applicant':
        case 'governance':
        case 'system':
        case 'phd-admission':
          navigate(`/?tab=${encodeURIComponent(tabId)}`);
          break;
        case 'contact-us':
          navigate('/contact-us');
          break;
        default:
          navigate('/');
      }
    },
    [navigate]
  );
}

/**
 * Persistent React Router Outlet wrapper for guest-only public pages (/applicant/login, /authority/login, etc.).
 */
export const PublicOutletLayout: React.FC = () => {
  const location = useLocation();
  const navigate = useNavigate();
  const handlePublicTabSelect = usePublicTabNavigation();
  const currentTab = useMemo(
    () => resolvePublicTabFromLocation(location.pathname, location.search),
    [location.pathname, location.search]
  );

  return (
    <MainLayout
      currentTab={currentTab}
      onSelectTab={handlePublicTabSelect}
      onSignInClick={() => navigate('/applicant/login')}
    >
      <Outlet />
    </MainLayout>
  );
};

/**
 * Persistent React Router Outlet wrapper for dual-mode routes (/phd-admission, /modules/*, /atharva-veda/workspace)
 * preserving PublicShell guest chrome for unauthenticated visitors and persistent WorkspaceShell when authenticated.
 */
export const DualModeOutletLayout: React.FC = () => {
  const { isInsideWorkspaceShell } = useShellContext();
  const location = useLocation();
  const navigate = useNavigate();
  const handlePublicTabSelect = usePublicTabNavigation();
  const currentTab = useMemo(
    () => resolvePublicTabFromLocation(location.pathname, location.search),
    [location.pathname, location.search]
  );

  if (isInsideWorkspaceShell) {
    return <Outlet />;
  }

  return (
    <PublicShell
      currentTab={currentTab}
      onSelectTab={handlePublicTabSelect}
      onSignInClick={() => navigate('/applicant/login')}
    >
      <Outlet />
    </PublicShell>
  );
};

/**
 * Shared persistent shell boundary wrapping both authenticated Workspace routes and Dual-mode routes.
 * When authenticated, keeps a single WorkspaceShell/UnifiedSidebar/Navbar/NotificationBellMenu mounted across
 * transitions between dashboards, grievances, notifications, profile, /phd-admission, and module portals.
 * When unauthenticated, delegates directly to each child route's P2-A guard or DualModeOutletLayout without altering login redirects.
 */
export const PersistentWorkspaceOrGuestOutlet: React.FC = () => {
  let isAuthenticated = false;
  try {
    const auth = useAuth();
    isAuthenticated = Boolean(auth?.isAuthenticated);
  } catch {
    // Safe fallback
  }

  const location = useLocation();
  const handlePublicTabSelect = usePublicTabNavigation();

  if (isAuthenticated) {
    const currentTab = resolveWorkspaceTabFromLocation(location.pathname);
    return (
      <WorkspaceShell currentTab={currentTab} onSelectTab={handlePublicTabSelect}>
        <Outlet />
      </WorkspaceShell>
    );
  }

  return <Outlet />;
};

/**
 * Persistent React Router Outlet wrapper for authenticated scholar, authority, manager, and VC workspaces.
 */
export const WorkspaceOutletLayout: React.FC = () => {
  const location = useLocation();
  const currentTab = useMemo(
    () => resolveWorkspaceTabFromLocation(location.pathname),
    [location.pathname]
  );

  return (
    <WorkspaceShell currentTab={currentTab}>
      <Outlet />
    </WorkspaceShell>
  );
};

/**
 * Persistent React Router Outlet wrapper for the Administrative Control Plane (/admin/*).
 * Mounts ONE persistent AdminShell / AdminSidebar / WorkspaceShell / Navbar / NotificationBellMenu
 * while authenticated, and delegates unauthenticated visits directly to AdminRoute without flashing the shell.
 */
export const AdminOutletLayout: React.FC = () => {
  let isAuthenticated = false;
  try {
    const auth = useAuth();
    isAuthenticated = Boolean(auth?.isAuthenticated);
  } catch {
    // Safe fallback
  }

  if (isAuthenticated) {
    return (
      <AdminShell>
        <Outlet />
      </AdminShell>
    );
  }

  return <Outlet />;
};
