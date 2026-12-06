import React, { useEffect, useRef } from 'react';
import { useLocation } from 'react-router-dom';
import { Navbar } from '../common/Navbar';
import { UnifiedSidebar } from './UnifiedSidebar';
import { ShellPresenceProvider, useShellContext } from './ShellContext';

export interface WorkspaceShellProps {
  children: React.ReactNode;
  sidebar?: React.ReactNode;
  currentTab?: string;
  onSelectTab?: (tabId: string) => void;
  className?: string;
  style?: React.CSSProperties;
}

/**
 * WorkspaceShell: Full-viewport application layout for authenticated scholars, authorities, and managers.
 * Enforces a fixed-height container (100vh) with an independently scrolling content canvas.
 * Prevents double scrollbars and never renders the heavy marketing footer.
 * When nested inside a persistent Outlet WorkspaceShell, renders children transparently without double-wrapping.
 */
export const WorkspaceShell: React.FC<WorkspaceShellProps> = ({
  children,
  sidebar,
  currentTab = 'governance',
  onSelectTab,
  className = '',
  style,
}) => {
  const { isInsideWorkspaceShell } = useShellContext();
  const canvasRef = useRef<HTMLElement>(null);

  let location: ReturnType<typeof useLocation> | null = null;
  try {
    location = useLocation();
  } catch {
    // Safe fallback in isolated router-less unit tests
  }

  const lastPathnameRef = useRef<string | undefined>(location?.pathname);
  const lastHashRef = useRef<string | undefined>(location?.hash);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas || !location) return;

    const pathnameChanged = location.pathname !== lastPathnameRef.current;
    const hashChanged = location.hash !== lastHashRef.current;
    lastPathnameRef.current = location.pathname;
    lastHashRef.current = location.hash;

    if (location.hash) {
      const targetId = location.hash.replace(/^#/, '');
      const rafId = window.requestAnimationFrame(() => {
        const el = targetId ? document.getElementById(targetId) : null;
        if (el && canvas.contains(el)) {
          const targetTop =
            el.getBoundingClientRect().top - canvas.getBoundingClientRect().top + canvas.scrollTop;
          canvas.scrollTo({ top: Math.max(0, targetTop), left: 0, behavior: 'smooth' });
        } else if (pathnameChanged) {
          canvas.scrollTo({ top: 0, left: 0, behavior: 'instant' as ScrollBehavior });
          canvas.scrollTop = 0;
        }
      });
      return () => window.cancelAnimationFrame(rafId);
    }

    if (pathnameChanged || hashChanged) {
      canvas.scrollTo({ top: 0, left: 0, behavior: 'instant' as ScrollBehavior });
      canvas.scrollTop = 0;
      const rafId = window.requestAnimationFrame(() => {
        canvas.scrollTo({ top: 0, left: 0, behavior: 'instant' as ScrollBehavior });
        canvas.scrollTop = 0;
      });
      return () => window.cancelAnimationFrame(rafId);
    }
  }, [location?.pathname, location?.hash]);

  if (isInsideWorkspaceShell) {
    return <>{children}</>;
  }

  const effectiveSidebar = sidebar !== undefined ? sidebar : <UnifiedSidebar activeTab={currentTab} />;

  return (
    <ShellPresenceProvider isWorkspaceShell>
      <div
        className={`vyasa-workspace-shell ${className}`}
        style={{
          height: '100vh',
          maxHeight: '100vh',
          width: '100%',
          overflow: 'hidden',
          display: 'flex',
          flexDirection: 'column',
          backgroundColor: '#f8fafc',
          ...style,
        }}
      >
        {/* 1. Universal Top Header (Fixed at top) */}
        <header style={{ flexShrink: 0, zIndex: 50 }}>
          <Navbar
            currentTab={currentTab}
            onSelectTab={onSelectTab}
          />
        </header>

        {/* 2. Workspace Body: Sidebar + Main Canvas */}
        <div
          className="vyasa-workspace-body"
          style={{
            flex: 1,
            minHeight: 0,
            display: 'flex',
            overflow: 'hidden',
            width: '100%',
          }}
        >
          {effectiveSidebar && (
            <div className="vyasa-workspace-sidebar-slot">
              {effectiveSidebar}
            </div>
          )}

          <main
            ref={canvasRef}
            className="vyasa-workspace-canvas"
            style={{
              flex: 1,
              minWidth: 0,
              height: '100%',
              overflowY: 'auto',
              overflowX: 'hidden',
              boxSizing: 'border-box',
            }}
          >
            {children}
          </main>
        </div>
      </div>
    </ShellPresenceProvider>
  );
};
