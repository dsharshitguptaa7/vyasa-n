import React, { useState, useEffect, useMemo, useRef } from 'react';
import { NavLink, useNavigate, useLocation } from 'react-router-dom';
import { AppIcon, IconName } from '@vyasa/ui';
import { useAuth } from '../../context/AuthContext';
import { getNivaranDestination } from '../../utils/personaRouting';
import { notificationService } from '../../services/notificationService';
import {
  DIRECTIVES_UNREAD_CHANGED_EVENT,
  vcDirectiveService,
} from '../../services/vcDirectiveService';
import {
  getAnveshanNavItems,
  getNivaranNavItems,
  getSamikshaNavItems,
  getAnudaanNavItems,
} from '../../config/navigation';
import { useShellContext } from './ShellContext';

export interface UnifiedSidebarProps {
  activeItem?: string;
  activeTab?: string;
  onSelectProfile?: () => void;
  onOpenProfile?: () => void;
  onSelectHelp?: () => void;
  onOpenHelp?: () => void;
  onSelectSettings?: () => void;
  onAddAuthority?: () => void;
  className?: string;
  style?: React.CSSProperties;
}

export const UnifiedSidebar: React.FC<UnifiedSidebarProps> = ({
  activeItem,
  activeTab,
  onSelectProfile,
  onOpenProfile,
  onSelectHelp,
  onOpenHelp,
  onSelectSettings,
  className = '',
  style,
}) => {
  let auth: any = null;
  try {
    auth = useAuth();
  } catch {
    // Safe fallback in isolated test environments
  }

  let navigate: any = () => {};
  let location: any = { pathname: '' };
  try {
    navigate = useNavigate();
    location = useLocation();
  } catch {
    // Safe fallback in isolated test environments
  }

  const user = auth?.user;
  const displayName =
    auth?.displayName ||
    (user?.first_name ? `${user.first_name} ${user.last_name || ''}`.trim() : 'Scholar');
  const logout = auth?.logout;

  const isApplicant = !!auth?.isApplicant;
  const isAuthority = !!auth?.isAuthority;
  const isManager = !!auth?.isManager;
  const isAssistantDean = !!auth?.isAssistantDean;
  const isAssociateDean = !!auth?.isAssociateDean;
  const isDean = !!auth?.isDean;
  const isSuperAdmin = !!auth?.isSuperAdmin;
  const isAdmin = !!auth?.isAdmin;

  const userRoles = useMemo(() => (user?.roles || []).map((r: string) => r.toLowerCase()), [user]);
  const isVcUser =
    !!auth?.isViceChancellor || userRoles.includes('vice_chancellor') || userRoles.includes('vc');
  const isEligibleAuthorityUser =
    !isVcUser &&
    (isAuthority ||
      isDean ||
      isAssociateDean ||
      isAssistantDean ||
      isManager ||
      userRoles.some((r: string) =>
        [
          'authority',
          'dean',
          'associate_dean',
          'assistant_dean',
          'manager',
          'sama_content_admin',
          'sama_content_editor',
          'anudaan_admin',
          'anudaan_finance_officer',
          'anudaan_gallery_editor',
        ].includes(r)
      ));
  const isAdministrator =
    isSuperAdmin || isAdmin || userRoles.includes('super_admin') || userRoles.includes('administrator');

  // Derive human-readable institutional role label
  const roleLabel = useMemo(() => {
    if (isSuperAdmin) return 'Super Administrator';
    if (isAdministrator) return 'Administrator';
    if (auth?.authorityDesignation) return auth.authorityDesignation;
    if (userRoles.includes('vice_chancellor') || userRoles.includes('vc')) return 'Vice Chancellor';
    if (isDean) return 'Dean R&D';
    if (isAssociateDean) return 'Associate Dean';
    if (isAssistantDean) return 'Assistant Dean';
    if (isManager) return 'Grievance Manager';
    if (isAuthority) return 'Institutional Officer';
    if (isApplicant) return 'Doctoral Scholar';
    return 'Authenticated User';
  }, [
    isSuperAdmin,
    isAdministrator,
    userRoles,
    isDean,
    isAssociateDean,
    isAssistantDean,
    isManager,
    isAuthority,
    isApplicant,
    auth?.authorityDesignation,
  ]);

  // Context detection
  const isInsideNivaran = Boolean(
    location?.pathname &&
      (location.pathname.startsWith('/atharva-veda') ||
        location.pathname.startsWith('/modules/atharva-veda/nivaran') ||
        location.pathname.startsWith('/atharva-veda/nivaran') ||
        location.pathname.startsWith('/nivaran') ||
        location.pathname.startsWith('/admin/atharva'))
  );

  const isInsideAnveshan = Boolean(
    location?.pathname &&
      (location.pathname.startsWith('/modules/anveshan') ||
        location.pathname.startsWith('/anveshan'))
  );

  const isInsideSamiksha = Boolean(
    location?.pathname &&
      (location.pathname.startsWith('/modules/sama-veda') ||
        location.pathname.startsWith('/sama-veda') ||
        location.pathname.startsWith('/felicitation') ||
        location.pathname.startsWith('/admin/sama'))
  );

  const isInsideAnudaan = Boolean(
    location?.pathname &&
      (location.pathname.startsWith('/modules/yajur-veda') ||
        location.pathname.startsWith('/yajur-veda') ||
        location.pathname.startsWith('/anudaan') ||
        location.pathname.startsWith('/admin/anudaan'))
  );

  const [isAnveshanOpen, setIsAnveshanOpen] = useState(isInsideAnveshan);
  const [isNivaranOpen, setIsNivaranOpen] = useState(true);
  const [isSamikshaOpen, setIsSamikshaOpen] = useState(isInsideSamiksha);
  const [isAnudaanOpen, setIsAnudaanOpen] = useState(isInsideAnudaan);
  const [isMobileOpen, setIsMobileOpen] = useState(false);
  const [unreadCount, setUnreadCount] = useState<number>(0);
  const [directivesUnreadCount, setDirectivesUnreadCount] = useState<number>(0);

  const mobileToggleRef = useRef<HTMLButtonElement>(null);
  const mobileDrawerRef = useRef<HTMLDivElement>(null);

  // Body scroll locking & focus management when drawer is open
  useEffect(() => {
    if (isMobileOpen) {
      const originalOverflow = document.body.style.overflow;
      document.body.style.overflow = 'hidden';
      const focusables = mobileDrawerRef.current?.querySelectorAll<HTMLElement>(
        'button, [href], input, select, textarea, [tabindex]:not([tabindex="-1"])'
      );
      if (focusables && focusables.length > 0) {
        focusables[0].focus();
      }
      return () => {
        document.body.style.overflow = originalOverflow;
      };
    }
  }, [isMobileOpen]);

  // Focus trap inside drawer
  const handleDrawerKeyDown = (e: React.KeyboardEvent<HTMLDivElement>) => {
    if (e.key === 'Escape') {
      setIsMobileOpen(false);
      mobileToggleRef.current?.focus();
      return;
    }
    if (e.key === 'Tab' && mobileDrawerRef.current) {
      const focusables = mobileDrawerRef.current.querySelectorAll<HTMLElement>(
        'button, [href], input, select, textarea, [tabindex]:not([tabindex="-1"])'
      );
      if (!focusables || focusables.length === 0) return;
      const first = focusables[0];
      const last = focusables[focusables.length - 1];
      if (e.shiftKey) {
        if (document.activeElement === first) {
          e.preventDefault();
          last.focus();
        }
      } else {
        if (document.activeElement === last) {
          e.preventDefault();
          first.focus();
        }
      }
    }
  };

  // Sync accordion expansion on route changes
  useEffect(() => {
    if (isInsideAnveshan) setIsAnveshanOpen(true);
    if (isInsideNivaran) setIsNivaranOpen(true);
    if (isInsideSamiksha) setIsSamikshaOpen(true);
    if (isInsideAnudaan) setIsAnudaanOpen(true);
    setIsMobileOpen(false);
  }, [location?.pathname, isInsideAnveshan, isInsideNivaran, isInsideSamiksha, isInsideAnudaan]);

  // Notifications live polling — strictly gated on authenticated session readiness
  useEffect(() => {
    if (!auth?.isAuthenticated || auth?.isLoading) {
      if (!auth?.isAuthenticated) {
        setUnreadCount(0);
      }
      return;
    }

    let isMounted = true;
    notificationService
      .getSummary()
      .then((res) => {
        if (isMounted && res && typeof res.unread_count === 'number') {
          setUnreadCount(res.unread_count);
        }
      })
      .catch(() => {
        // Non-fatal
      });
    return () => {
      isMounted = false;
    };
  }, [auth?.isAuthenticated, auth?.isLoading, auth?.user?.id]);

  // VC Directives role-specific unread count fetch + navigation/event sync + live WebSocket
  const shouldTrackDirectivesUnread = Boolean(
    auth?.isAuthenticated && (isVcUser || isEligibleAuthorityUser)
  );

  useEffect(() => {
    if (!shouldTrackDirectivesUnread) {
      setDirectivesUnreadCount(0);
      return;
    }
    let isMounted = true;
    const refreshDirectivesCount = () => {
      vcDirectiveService
        .getUnreadCount()
        .then((res) => {
          if (isMounted && res && typeof res.unread_count === 'number') {
            setDirectivesUnreadCount(res.unread_count);
          }
        })
        .catch(() => {
          // Non-fatal
        });
    };

    refreshDirectivesCount();

    const handleLocalUnreadChange = (event: Event) => {
      const custom = event as CustomEvent<{ unreadCount?: number } | undefined>;
      if (typeof custom.detail?.unreadCount === 'number') {
        setDirectivesUnreadCount(custom.detail.unreadCount);
      } else {
        refreshDirectivesCount();
      }
    };

    window.addEventListener(DIRECTIVES_UNREAD_CHANGED_EVENT, handleLocalUnreadChange);
    return () => {
      isMounted = false;
      window.removeEventListener(DIRECTIVES_UNREAD_CHANGED_EVENT, handleLocalUnreadChange);
    };
  }, [shouldTrackDirectivesUnread, location?.pathname, auth?.user?.id]);

  useEffect(() => {
    if (!shouldTrackDirectivesUnread || typeof WebSocket === 'undefined') {
      return;
    }

    let isMounted = true;
    let ws: WebSocket | null = null;
    let reconnectTimer: ReturnType<typeof setTimeout> | null = null;
    let reconnectAttempts = 0;

    const connectBadgeWs = async () => {
      if (!isMounted) return;
      try {
        const ticket = await vcDirectiveService.getUnreadWsTicket();
        if (!isMounted) return;
        const wsUrl = vcDirectiveService.getUnreadWsUrl(ticket);
        ws = new WebSocket(wsUrl);

        ws.onopen = () => {
          reconnectAttempts = 0;
        };

        ws.onmessage = (event) => {
          if (!isMounted) return;
          try {
            const frame = JSON.parse(event.data);
            if (frame?.type === 'unread_count_updated' && typeof frame.unread_count === 'number') {
              setDirectivesUnreadCount(frame.unread_count);
            }
          } catch {
            // Ignore malformed socket frames
          }
        };

        ws.onclose = (closeEvent) => {
          if (!isMounted) return;
          if ([1008, 4401, 4403].includes(closeEvent.code)) return;
          const delay = Math.min(3000 * Math.pow(1.5, reconnectAttempts), 30000);
          reconnectAttempts += 1;
          reconnectTimer = setTimeout(connectBadgeWs, delay);
        };
      } catch {
        // Non-fatal if WS ticket or socket unavailable
      }
    };

    connectBadgeWs();

    return () => {
      isMounted = false;
      if (reconnectTimer) clearTimeout(reconnectTimer);
      if (ws) ws.close();
    };
  }, [shouldTrackDirectivesUnread, auth?.user?.id]);

  // Keyboard accessibility: Escape closes mobile drawer and restores focus
  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape' && isMobileOpen) {
        setIsMobileOpen(false);
        mobileToggleRef.current?.focus();
      }
    };
    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [isMobileOpen]);

  // Role-appropriate Logout action
  const handleLogout = (e?: React.MouseEvent) => {
    if (e) e.preventDefault();
    setIsMobileOpen(false);
    const wasApplicant = isApplicant;
    try {
      sessionStorage.setItem('vyasa_clear_redirect', '1');
    } catch {
      // Safe fallback when storage is unavailable
    }
    // Navigate before clearing auth state so route guards do not preserve the prior protected path in location.state.from
    navigate(wasApplicant ? '/applicant/login' : '/authority/login', { replace: true });
    if (logout) {
      try {
        logout();
      } catch {
        // Safe fallback
      }
    }
  };

  const { getCallbacks, hasSettingsCallback } = useShellContext();

  const handleProfileClick = (e?: React.MouseEvent) => {
    setIsMobileOpen(false);
    const registered = getCallbacks();
    const targetSelectProfile = onSelectProfile ?? registered.onSelectProfile;
    const targetOpenProfile = onOpenProfile ?? registered.onOpenProfile;
    if (targetSelectProfile) {
      if (e) e.preventDefault();
      targetSelectProfile();
    } else if (targetOpenProfile) {
      if (e) e.preventDefault();
      targetOpenProfile();
    }
  };

  const handleHelpClick = (e?: React.MouseEvent) => {
    setIsMobileOpen(false);
    const registered = getCallbacks();
    const targetSelectHelp = onSelectHelp ?? registered.onSelectHelp;
    const targetOpenHelp = onOpenHelp ?? registered.onOpenHelp;
    if (targetSelectHelp) {
      if (e) e.preventDefault();
      targetSelectHelp();
    } else if (targetOpenHelp) {
      if (e) e.preventDefault();
      targetOpenHelp();
    }
  };

  const handleSettingsClick = (e?: React.MouseEvent) => {
    setIsMobileOpen(false);
    const targetSelectSettings = onSelectSettings ?? getCallbacks().onSelectSettings;
    if (targetSelectSettings) {
      if (e) e.preventDefault();
      targetSelectSettings();
    }
  };

  const nivaranDestination = useMemo(() => {
    return getNivaranDestination(auth || { isAuthenticated: true, isApplicant: true });
  }, [auth]);

  const handleNivaranToggle = (e: React.MouseEvent) => {
    e.preventDefault();
    setIsNivaranOpen((prev) => !prev);
    if (!isInsideNivaran && location?.pathname !== nivaranDestination) {
      navigate(nivaranDestination);
    }
  };

  const handleAnveshanToggle = (e: React.MouseEvent) => {
    e.preventDefault();
    setIsAnveshanOpen((prev) => !prev);
    if (!isInsideAnveshan) {
      navigate('/modules/anveshan/supervisors');
    }
  };

  const handleSamikshaToggle = (e: React.MouseEvent) => {
    e.preventDefault();
    setIsSamikshaOpen((prev) => !prev);
    if (!isInsideSamiksha) {
      navigate('/modules/sama-veda');
    }
  };

  const handleAnudaanToggle = (e: React.MouseEvent) => {
    e.preventDefault();
    setIsAnudaanOpen((prev) => !prev);
    if (!isInsideAnudaan) {
      navigate('/modules/yajur-veda/anudaan');
    }
  };

  // Overview / landing base paths that must match exactly so child routes don't dual-highlight
  const exactMatchPaths = useMemo(
    () =>
      new Set([
        '/dashboard',
        '/admin',
        '/profile',
        '/phd-admission',
        '/modules/anveshan',
        '/modules/yajur-veda/anudaan',
        '/admin/anudaan',
        '/modules/sama-veda',
        '/admin/sama',
        '/atharva-veda/workspace',
      ]),
    []
  );

  // Helper to determine active state
  const isPathActive = (targetPath: string, itemId?: string) => {
    if (activeItem && itemId && activeItem === itemId) return true;
    if (activeTab && itemId && activeTab === itemId) return true;

    const normalizedTarget = targetPath.length > 1 ? targetPath.replace(/\/+$/, '') : targetPath;
    if (itemId === 'settings' && (normalizedTarget === '/profile' || normalizedTarget === '/admin')) {
      return false;
    }

    const rawPath = location?.pathname || '';
    const currentPath = rawPath.length > 1 ? rawPath.replace(/\/+$/, '') : rawPath;
    if (!currentPath) return false;
    if (currentPath === normalizedTarget) return true;

    if (
      itemId === 'anveshan-supervisors' &&
      (currentPath === '/modules/anveshan' || currentPath === '/modules/anveshan/supervisors')
    ) {
      return true;
    }
    if (
      (itemId === 'certificates' || itemId === 'felicitation') &&
      (currentPath === '/modules/sama-veda/certificates' || currentPath === '/modules/sama-veda/felicitation')
    ) {
      return true;
    }
    if (!exactMatchPaths.has(normalizedTarget) && currentPath.startsWith(`${normalizedTarget}/`)) {
      return true;
    }
    return false;
  };

  // Centralized Navigation Configurations
  const anveshanItems = useMemo(() => getAnveshanNavItems(auth), [auth]);
  const nivaranItems = useMemo(() => getNivaranNavItems(auth), [auth]);
  const samikshaItems = useMemo(() => getSamikshaNavItems(auth), [auth]);
  const anudaanItems = useMemo(() => getAnudaanNavItems(auth), [auth]);

  // Initials
  const initials = useMemo(() => {
    if (!displayName) return 'VY';
    const parts = displayName.trim().split(/\s+/);
    if (parts.length >= 2) {
      return `${parts[0][0]}${parts[parts.length - 1][0]}`.toUpperCase();
    }
    return parts[0].substring(0, 2).toUpperCase();
  }, [displayName]);

  // Render a NavLink item
  const renderNavLink = (
    id: string,
    label: string,
    path: string,
    icon: IconName,
    onClick?: (e?: React.MouseEvent) => void,
    testId?: string,
    badgeCount?: number
  ) => {
    const isActive = isPathActive(path, id);
    const formattedBadge =
      typeof badgeCount === 'number' && badgeCount > 0
        ? badgeCount > 99
          ? '99+'
          : String(badgeCount)
        : null;
    return (
      <NavLink
        key={id}
        to={path}
        data-testid={testId}
        onClick={(e) => {
          setIsMobileOpen(false);
          if (onClick) onClick(e);
        }}
        style={{
          display: 'flex',
          alignItems: 'center',
          gap: '11px',
          padding: '8px 12px',
          borderRadius: '7px',
          backgroundColor: isActive ? 'var(--vyasa-primary-surface, #eff5fa)' : 'transparent',
          color: isActive ? 'var(--vyasa-primary, #0f2b48)' : 'var(--vyasa-text-secondary, #4b5565)',
          fontWeight: isActive ? 600 : 500,
          fontSize: '13px',
          border: isActive
            ? '1px solid var(--vyasa-primary-border, #cadbef)'
            : '1px solid transparent',
          textDecoration: 'none',
          textAlign: 'left',
          width: '100%',
          boxSizing: 'border-box',
          boxShadow: isActive ? '0 1px 2px rgba(15, 43, 72, 0.06)' : 'none',
          transition: 'all 0.15s cubic-bezier(0.16, 1, 0.3, 1)',
        }}
      >
        <AppIcon
          name={icon}
          size={16}
          color={isActive ? 'var(--vyasa-primary, #0f2b48)' : 'var(--vyasa-text-muted, #64748b)'}
        />
        <span style={{ flex: 1, whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis' }}>
          {label}
        </span>
        {formattedBadge && (
          <span
            data-testid={testId ? `${testId}-badge` : `${id}-unread-badge`}
            aria-label={`${formattedBadge} unread messages`}
            style={{
              padding: '1px 6px',
              backgroundColor: 'var(--vyasa-danger, #b91c1c)',
              color: '#ffffff',
              fontSize: '10.5px',
              fontWeight: 700,
              borderRadius: '9999px',
              flexShrink: 0,
              lineHeight: 1.4,
            }}
          >
            {formattedBadge}
          </span>
        )}
      </NavLink>
    );
  };

  const sidebarMarkup = (
    <aside
      className={`vyasa-unified-sidebar ${className}`}
      style={{
        width: '260px',
        height: '100%',
        backgroundColor: '#ffffff',
        borderRight: '1px solid var(--vyasa-border, #e3dcd1)',
        display: 'flex',
        flexDirection: 'column',
        padding: '16px 12px',
        boxSizing: 'border-box',
        flexShrink: 0,
        overflowY: 'auto',
        ...style,
      }}
    >
      {/* 1. PRIMARY NAVIGATION */}
      <div style={{ display: 'flex', flexDirection: 'column', gap: '3px', marginBottom: '14px' }}>
        <div
          style={{
            fontSize: '10.5px',
            fontWeight: 700,
            color: '#94a3b8',
            textTransform: 'uppercase',
            letterSpacing: '0.06em',
            padding: '2px 8px 6px',
          }}
        >
          PLATFORM
        </div>
        {renderNavLink(
          'dashboard',
          'Dashboard',
          isAdministrator ? '/admin' : '/dashboard',
          'layout-dashboard'
        )}
        {renderNavLink('profile', 'My Profile', '/profile', 'user', handleProfileClick, 'sidebar-nav-profile')}
        {isVcUser &&
          renderNavLink(
            'vc-directives',
            'VC Directives & Communications',
            '/vc/directives',
            'mail',
            undefined,
            'sidebar-nav-vc-directives',
            directivesUnreadCount
          )}
        {isEligibleAuthorityUser &&
          renderNavLink(
            'authority-vc-directives',
            'VC Directives',
            '/directives',
            'mail',
            undefined,
            'sidebar-nav-authority-directives',
            directivesUnreadCount
          )}
      </div>

      {/* 2. SERVICES SECTION */}
      <div style={{ display: 'flex', flexDirection: 'column', gap: '4px', marginBottom: '14px' }}>
        <div
          style={{
            fontSize: '10.5px',
            fontWeight: 700,
            color: '#94a3b8',
            textTransform: 'uppercase',
            letterSpacing: '0.06em',
            padding: '2px 8px 6px',
          }}
        >
          SERVICES
        </div>

        {/* ANVESHAN Accordion (First Pillar: Research & Knowledge Creation) */}
        {anveshanItems.length > 0 && (
          <div style={{ display: 'flex', flexDirection: 'column', gap: '2px', marginBottom: '4px' }}>
            <div
              style={{
                display: 'flex',
                alignItems: 'center',
                width: '100%',
                borderRadius: '7px',
                backgroundColor: isInsideAnveshan ? 'rgba(15, 43, 72, 0.06)' : 'transparent',
                transition: 'all 0.15s ease',
              }}
            >
              <NavLink
                to="/modules/anveshan/supervisors"
                data-testid="sidebar-anveshan-link"
                onClick={() => setIsMobileOpen(false)}
                style={{
                  display: 'flex',
                  alignItems: 'center',
                  gap: '11px',
                  flex: 1,
                  padding: '8px 8px 8px 12px',
                  color: isInsideAnveshan ? 'var(--vyasa-primary, #0f2b48)' : 'var(--vyasa-text-secondary, #4b5565)',
                  fontWeight: 600,
                  fontSize: '13px',
                  textDecoration: 'none',
                }}
              >
                <AppIcon name="book-open" size={16} color="var(--vyasa-primary, #0f2b48)" />
                <div style={{ display: 'flex', flexDirection: 'column', lineHeight: 1.2 }}>
                  <span>शोधसेतु (SHODHSETU)</span>
                  <span style={{ fontSize: '10.5px', fontWeight: 500, color: 'var(--vyasa-text-muted, #64748b)' }}>
                    Research &amp; Knowledge Creation
                  </span>
                </div>
              </NavLink>
              <button
                type="button"
                data-testid="sidebar-anveshan-toggle"
                aria-label="Toggle SHODHSETU शोधसेतु sections"
                aria-expanded={isAnveshanOpen}
                onClick={handleAnveshanToggle}
                style={{
                  background: 'transparent',
                  border: 'none',
                  padding: '8px 10px',
                  cursor: 'pointer',
                  display: 'flex',
                  alignItems: 'center',
                  color: 'var(--vyasa-text-muted, #64748b)',
                }}
              >
                <AppIcon
                  name={isAnveshanOpen ? 'chevron-up' : 'chevron-down'}
                  size={14}
                  color="var(--vyasa-text-muted, #64748b)"
                />
              </button>
            </div>

            {isAnveshanOpen && (
              <div
                style={{
                  marginLeft: '16px',
                  paddingLeft: '10px',
                  borderLeft: '1.5px solid var(--vyasa-border, #e3dcd1)',
                  display: 'flex',
                  flexDirection: 'column',
                  gap: '2px',
                  marginTop: '2px',
                }}
              >
                {anveshanItems.map((item) =>
                  renderNavLink(item.id, item.label, item.path, item.icon)
                )}
              </div>
            )}
          </div>
        )}

        {/* NIVARAN Accordion */}
        <div style={{ display: 'flex', flexDirection: 'column', gap: '2px' }}>
          <button
            type="button"
            data-testid="sidebar-services-toggle"
            aria-expanded={isNivaranOpen}
            onClick={handleNivaranToggle}
            style={{
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'space-between',
              width: '100%',
              padding: '8px 12px',
              borderRadius: '7px',
              backgroundColor: isInsideNivaran ? 'rgba(15, 43, 72, 0.05)' : 'transparent',
              color: isInsideNivaran ? 'var(--vyasa-primary, #0f2b48)' : 'var(--vyasa-text-secondary, #4b5565)',
              fontWeight: 600,
              fontSize: '13px',
              border: 'none',
              textAlign: 'left',
              cursor: 'pointer',
              transition: 'all 0.15s ease',
            }}
          >
            <div style={{ display: 'flex', alignItems: 'center', gap: '11px' }}>
              <AppIcon name="shield" size={16} color="var(--vyasa-primary, #0f2b48)" />
              <span>निवारण</span>
            </div>
            <AppIcon
              name={isNivaranOpen ? 'chevron-up' : 'chevron-down'}
              size={14}
              color="var(--vyasa-text-muted, #64748b)"
            />
          </button>

          {isNivaranOpen && (
            <div
              style={{
                marginLeft: '16px',
                paddingLeft: '10px',
                borderLeft: '1.5px solid var(--vyasa-border, #e3dcd1)',
                display: 'flex',
                flexDirection: 'column',
                gap: '2px',
                marginTop: '2px',
              }}
            >
              {nivaranItems.map((item) =>
                renderNavLink(item.id, item.label, item.path, item.icon)
              )}
            </div>
          )}
        </div>

        {/* SAMIKSHA Accordion */}
        <div style={{ display: 'flex', flexDirection: 'column', gap: '2px', marginTop: '4px' }}>
          <div
            style={{
              display: 'flex',
              alignItems: 'center',
              width: '100%',
              borderRadius: '7px',
              backgroundColor: isInsideSamiksha ? 'rgba(13, 118, 110, 0.06)' : 'transparent',
              transition: 'all 0.15s ease',
            }}
          >
            <NavLink
              to="/modules/sama-veda"
              onClick={() => setIsMobileOpen(false)}
              style={{
                display: 'flex',
                alignItems: 'center',
                gap: '11px',
                flex: 1,
                padding: '8px 8px 8px 12px',
                color: isInsideSamiksha ? '#0f766e' : 'var(--vyasa-text-secondary, #4b5565)',
                fontWeight: 600,
                fontSize: '13px',
                textDecoration: 'none',
              }}
            >
              <AppIcon name="book-open" size={16} color="#0f766e" />
              <span>समीक्षा Research</span>
            </NavLink>
            <button
              type="button"
              aria-label="Toggle SAMIKSHA समीक्षा sections"
              aria-expanded={isSamikshaOpen}
              onClick={handleSamikshaToggle}
              style={{
                background: 'transparent',
                border: 'none',
                padding: '8px 10px',
                cursor: 'pointer',
                display: 'flex',
                alignItems: 'center',
                color: 'var(--vyasa-text-muted, #64748b)',
              }}
            >
              <AppIcon
                name={isSamikshaOpen ? 'chevron-up' : 'chevron-down'}
                size={14}
                color="var(--vyasa-text-muted, #64748b)"
              />
            </button>
          </div>

          {isSamikshaOpen && (
            <div
              style={{
                marginLeft: '16px',
                paddingLeft: '10px',
                borderLeft: '1.5px solid var(--vyasa-border, #e3dcd1)',
                display: 'flex',
                flexDirection: 'column',
                gap: '2px',
                marginTop: '2px',
              }}
            >
              {samikshaItems.map((item) =>
                renderNavLink(item.id, item.label, item.path, item.icon)
              )}
            </div>
          )}
        </div>

        {/* ANUDAAN Accordion */}
        <div style={{ display: 'flex', flexDirection: 'column', gap: '2px', marginTop: '4px' }}>
          <div
            style={{
              display: 'flex',
              alignItems: 'center',
              width: '100%',
              borderRadius: '7px',
              backgroundColor: isInsideAnudaan ? 'rgba(200, 86, 2, 0.08)' : 'transparent',
              transition: 'all 0.15s ease',
            }}
          >
            <NavLink
              to="/modules/yajur-veda/anudaan"
              onClick={() => setIsMobileOpen(false)}
              style={{
                display: 'flex',
                alignItems: 'center',
                gap: '11px',
                flex: 1,
                padding: '8px 8px 8px 12px',
                color: isInsideAnudaan ? 'var(--vyasa-saffron, #c85602)' : 'var(--vyasa-text-secondary, #4b5565)',
                fontWeight: 600,
                fontSize: '13px',
                textDecoration: 'none',
              }}
            >
              <AppIcon name="building" size={16} color="var(--vyasa-saffron, #c85602)" />
              <div style={{ display: 'flex', flexDirection: 'column', lineHeight: 1.2 }}>
                <span>अनुदान</span>
                <span style={{ fontSize: '10.5px', fontWeight: 500, color: 'var(--vyasa-text-muted, #64748b)' }}>
                  Research Publication Incentives
                </span>
              </div>
            </NavLink>
            <button
              type="button"
              aria-label="Toggle अनुदान sections"
              aria-expanded={isAnudaanOpen}
              onClick={handleAnudaanToggle}
              style={{
                background: 'transparent',
                border: 'none',
                padding: '8px 10px',
                cursor: 'pointer',
                display: 'flex',
                alignItems: 'center',
                color: 'var(--vyasa-text-muted, #64748b)',
              }}
            >
              <AppIcon
                name={isAnudaanOpen ? 'chevron-up' : 'chevron-down'}
                size={14}
                color="var(--vyasa-text-muted, #64748b)"
              />
            </button>
          </div>

          {isAnudaanOpen && (
            <div
              style={{
                marginLeft: '16px',
                paddingLeft: '10px',
                borderLeft: '1.5px solid var(--vyasa-border, #e3dcd1)',
                display: 'flex',
                flexDirection: 'column',
                gap: '2px',
                marginTop: '2px',
              }}
            >
              {anudaanItems.map((item) =>
                renderNavLink(item.id, item.label, item.path, item.icon)
              )}
            </div>
          )}
        </div>
      </div>

      {/* 3. UTILITIES & NAVIGATION */}
      <div style={{ display: 'flex', flexDirection: 'column', gap: '3px', marginBottom: '14px' }}>
        <div
          style={{
            fontSize: '10.5px',
            fontWeight: 700,
            color: '#94a3b8',
            textTransform: 'uppercase',
            letterSpacing: '0.06em',
            padding: '2px 8px 6px',
          }}
        >
          UTILITIES
        </div>

        {/* Notifications */}
        <NavLink
          to="/notifications"
          onClick={() => setIsMobileOpen(false)}
          style={{
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'space-between',
            padding: '8px 12px',
            borderRadius: '7px',
            backgroundColor: isPathActive('/notifications', 'notifications')
              ? 'var(--vyasa-primary-surface, #eff5fa)'
              : 'transparent',
            color: isPathActive('/notifications', 'notifications')
              ? 'var(--vyasa-primary, #0f2b48)'
              : 'var(--vyasa-text-secondary, #4b5565)',
            fontWeight: isPathActive('/notifications', 'notifications') ? 600 : 500,
            fontSize: '13px',
            border: isPathActive('/notifications', 'notifications')
              ? '1px solid var(--vyasa-primary-border, #cadbef)'
              : '1px solid transparent',
            textDecoration: 'none',
            textAlign: 'left',
            width: '100%',
            boxSizing: 'border-box',
            transition: 'all 0.15s ease',
          }}
        >
          <div style={{ display: 'flex', alignItems: 'center', gap: '11px' }}>
            <AppIcon
              name="bell"
              size={16}
              color={
                isPathActive('/notifications', 'notifications')
                  ? 'var(--vyasa-primary, #0f2b48)'
                  : 'var(--vyasa-text-muted, #64748b)'
              }
            />
            <span>Notifications</span>
          </div>
          {unreadCount > 0 && (
            <span
              style={{
                padding: '1px 6px',
                backgroundColor: 'var(--vyasa-danger, #b91c1c)',
                color: '#ffffff',
                fontSize: '10.5px',
                fontWeight: 700,
                borderRadius: '9999px',
              }}
            >
              {unreadCount}
            </span>
          )}
        </NavLink>

        {/* Settings (only shown when a dedicated handler is provided to avoid duplicating Profile/Admin routes) */}
        {Boolean(onSelectSettings || hasSettingsCallback) &&
          renderNavLink('settings', 'Settings', isAdministrator ? '/admin' : '/profile', 'settings', handleSettingsClick)}

        {/* Guidelines & Help */}
        {renderNavLink('help', 'Guidelines & Help', '/phd-admission', 'info', handleHelpClick)}
      </div>

      {/* 4. ACCOUNT SECTION — ALWAYS ANCHORED AT THE BOTTOM */}
      <div
        className="vyasa-sidebar-account-section"
        style={{
          marginTop: 'auto',
          paddingTop: '14px',
          borderTop: '1px solid var(--vyasa-border, #e3dcd1)',
        }}
      >
        <div
          style={{
            fontSize: '10.5px',
            fontWeight: 700,
            color: '#94a3b8',
            textTransform: 'uppercase',
            letterSpacing: '0.06em',
            padding: '0 4px 8px',
          }}
        >
          ACCOUNT
        </div>

        {/* User Identity Preview */}
        <div style={{ display: 'flex', alignItems: 'center', gap: '10px', marginBottom: '10px' }}>
          <div
            data-testid="sidebar-account-initials"
            style={{
              width: '34px',
              height: '34px',
              borderRadius: '50%',
              backgroundColor: 'var(--vyasa-primary-surface, #eff5fa)',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              color: 'var(--vyasa-primary, #0f2b48)',
              fontWeight: 700,
              fontSize: '12px',
              border: '1px solid #d3e2ef',
              flexShrink: 0,
            }}
          >
            {initials}
          </div>
          <div style={{ minWidth: 0, flex: 1 }}>
            <div
              data-testid="sidebar-account-name"
              style={{
                fontSize: '13px',
                fontWeight: 700,
                color: 'var(--vyasa-primary, #0f2b48)',
                overflow: 'hidden',
                textOverflow: 'ellipsis',
                whiteSpace: 'nowrap',
              }}
              title={displayName}
            >
              {displayName}
            </div>
            <div
              data-testid="sidebar-account-role"
              style={{
                fontSize: '11px',
                color: 'var(--vyasa-text-muted, #64748b)',
                marginTop: '1px',
                overflow: 'hidden',
                textOverflow: 'ellipsis',
                whiteSpace: 'nowrap',
              }}
            >
              {roleLabel}
            </div>
          </div>
        </div>

        {/* Action Controls: Profile & Logout */}
        <div style={{ display: 'flex', gap: '6px' }}>
          <NavLink
            to="/profile"
            data-testid="sidebar-profile-action"
            onClick={handleProfileClick}
            style={{
              flex: 1,
              display: 'inline-flex',
              alignItems: 'center',
              justifyContent: 'center',
              gap: '6px',
              padding: '6px 8px',
              borderRadius: '6px',
              backgroundColor: '#f8fafc',
              border: '1px solid var(--vyasa-border, #e2e8f0)',
              color: 'var(--vyasa-text-secondary, #475569)',
              fontSize: '12px',
              fontWeight: 600,
              textDecoration: 'none',
              cursor: 'pointer',
              transition: 'all 0.15s ease',
            }}
          >
            <AppIcon name="user" size={13} color="currentColor" />
            <span>Profile</span>
          </NavLink>

          <button
            type="button"
            data-testid="sidebar-logout-btn"
            onClick={handleLogout}
            style={{
              flex: 1,
              display: 'inline-flex',
              alignItems: 'center',
              justifyContent: 'center',
              gap: '6px',
              padding: '6px 8px',
              borderRadius: '6px',
              backgroundColor: '#fff5f5',
              border: '1px solid #fed7d7',
              color: '#c53030',
              fontSize: '12px',
              fontWeight: 600,
              cursor: 'pointer',
              transition: 'all 0.15s ease',
            }}
          >
            <AppIcon name="log-out" size={13} color="currentColor" />
            <span>Logout</span>
          </button>
        </div>
      </div>
    </aside>
  );

  return (
    <>
      {/* Mobile Drawer Toggle (visible only on small viewports via CSS) */}
      <button
        ref={mobileToggleRef}
        type="button"
        className="vyasa-sidebar-mobile-toggle"
        aria-label="Toggle navigation menu"
        aria-expanded={isMobileOpen}
        onClick={() => setIsMobileOpen((prev) => !prev)}
        style={{
          position: 'fixed',
          bottom: '18px',
          left: '18px',
          zIndex: 70,
          width: '44px',
          height: '44px',
          alignItems: 'center',
          justifyContent: 'center',
          borderRadius: '50%',
          backgroundColor: 'var(--vyasa-primary, #0f2b48)',
          color: '#ffffff',
          border: 'none',
          boxShadow: '0 4px 12px rgba(15, 43, 72, 0.3)',
          cursor: 'pointer',
        }}
      >
        <AppIcon name={isMobileOpen ? 'close' : 'menu'} size={20} color="#ffffff" />
      </button>

      {/* Desktop Sidebar (hidden below 1025px via CSS) */}
      <div className="vyasa-sidebar-desktop-container">
        {sidebarMarkup}
      </div>

      {/* Mobile Drawer */}
      {isMobileOpen && (
        <div
          className="vyasa-sidebar-mobile-overlay"
          style={{
            position: 'fixed',
            inset: 0,
            zIndex: 80,
            display: 'flex',
          }}
        >
          <div
            className="vyasa-mobile-backdrop"
            onClick={() => {
              setIsMobileOpen(false);
              mobileToggleRef.current?.focus();
            }}
            aria-hidden="true"
            style={{
              position: 'absolute',
              inset: 0,
              backgroundColor: 'rgba(15, 23, 42, 0.45)',
              backdropFilter: 'blur(2px)',
              zIndex: 85,
            }}
          />
          <div
            ref={mobileDrawerRef}
            tabIndex={-1}
            onKeyDown={handleDrawerKeyDown}
            role="dialog"
            aria-modal="true"
            aria-label="Navigation Menu"
            style={{
              position: 'relative',
              width: '280px',
              maxWidth: '85vw',
              height: '100%',
              display: 'flex',
              flexDirection: 'column',
              backgroundColor: '#ffffff',
              boxShadow: '4px 0 24px rgba(0,0,0,0.2)',
              zIndex: 90,
              outline: 'none',
            }}
          >
            <div
              style={{
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'space-between',
                padding: '12px 16px',
                borderBottom: '1px solid var(--vyasa-border, #e3dcd1)',
                flexShrink: 0,
              }}
            >
              <span
                style={{
                  fontSize: '13px',
                  fontWeight: 700,
                  color: 'var(--vyasa-primary, #0f2b48)',
                }}
              >
                VYASAⁿ Navigation
              </span>
              <button
                type="button"
                aria-label="Close navigation menu"
                onClick={() => {
                  setIsMobileOpen(false);
                  mobileToggleRef.current?.focus();
                }}
                style={{
                  width: '44px',
                  height: '44px',
                  display: 'inline-flex',
                  alignItems: 'center',
                  justifyContent: 'center',
                  borderRadius: '6px',
                  border: '1px solid var(--vyasa-border, #e2e8f0)',
                  backgroundColor: '#f8fafc',
                  color: 'var(--vyasa-primary, #0f2b48)',
                  cursor: 'pointer',
                }}
              >
                <AppIcon name="close" size={16} color="currentColor" />
              </button>
            </div>
            <div style={{ flex: 1, minHeight: 0, overflowY: 'auto' }}>
              {sidebarMarkup}
            </div>
          </div>
        </div>
      )}
    </>
  );
};
