import React, { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from 'react';

export interface ShellPageCallbacks {
  onSelectProfile?: () => void;
  onOpenProfile?: () => void;
  onSelectHelp?: () => void;
  onOpenHelp?: () => void;
  onSelectSettings?: () => void;
  onAddAuthority?: () => void;
}

interface ShellContextValue {
  isInsideWorkspaceShell: boolean;
  isInsideAdminShell: boolean;
  hasSettingsCallback: boolean;
  getCallbacks: () => ShellPageCallbacks;
  registerCallbacks: (owner: symbol, callbacks: ShellPageCallbacks) => void;
  unregisterCallbacks: (owner: symbol) => void;
}

const DEFAULT_SHELL_CONTEXT: ShellContextValue = {
  isInsideWorkspaceShell: false,
  isInsideAdminShell: false,
  hasSettingsCallback: false,
  getCallbacks: () => ({}),
  registerCallbacks: () => {},
  unregisterCallbacks: () => {},
};

const ShellContext = createContext<ShellContextValue>(DEFAULT_SHELL_CONTEXT);

interface ShellPresenceProviderProps {
  children: React.ReactNode;
  isWorkspaceShell?: boolean;
  isAdminShell?: boolean;
}

/**
 * Tracks persistent outer WorkspaceShell / AdminShell ownership and lets routed child pages
 * bridge page-level sidebar callbacks (e.g. Help modals or Add Authority triggers) without
 * mounting duplicate nested shells.
 */
export const ShellPresenceProvider: React.FC<ShellPresenceProviderProps> = ({
  children,
  isWorkspaceShell = false,
  isAdminShell = false,
}) => {
  const parent = useContext(ShellContext);
  const ownerRef = useRef<symbol | null>(null);
  const callbacksRef = useRef<ShellPageCallbacks>({});
  const [hasSettingsCallback, setHasSettingsCallback] = useState(false);

  const registerCallbacks = useCallback((owner: symbol, next: ShellPageCallbacks) => {
    ownerRef.current = owner;
    callbacksRef.current = next;
    const nextHasSettings = Boolean(next.onSelectSettings);
    setHasSettingsCallback((prev) => (prev === nextHasSettings ? prev : nextHasSettings));
  }, []);

  const unregisterCallbacks = useCallback((owner: symbol) => {
    if (ownerRef.current !== owner) return;
    ownerRef.current = null;
    callbacksRef.current = {};
    setHasSettingsCallback((prev) => (prev ? false : prev));
  }, []);

  const getCallbacks = useCallback(() => callbacksRef.current, []);

  // Delegate registration to an outer persistent provider when nested so callbacks reach the active sidebar
  const effectiveGetCallbacks = parent.isInsideWorkspaceShell || parent.isInsideAdminShell
    ? parent.getCallbacks
    : getCallbacks;
  const effectiveRegister = parent.isInsideWorkspaceShell || parent.isInsideAdminShell
    ? parent.registerCallbacks
    : registerCallbacks;
  const effectiveUnregister = parent.isInsideWorkspaceShell || parent.isInsideAdminShell
    ? parent.unregisterCallbacks
    : unregisterCallbacks;
  const effectiveHasSettings = parent.isInsideWorkspaceShell || parent.isInsideAdminShell
    ? parent.hasSettingsCallback
    : hasSettingsCallback;

  const value = useMemo<ShellContextValue>(
    () => ({
      isInsideWorkspaceShell: parent.isInsideWorkspaceShell || isWorkspaceShell,
      isInsideAdminShell: parent.isInsideAdminShell || isAdminShell,
      hasSettingsCallback: effectiveHasSettings,
      getCallbacks: effectiveGetCallbacks,
      registerCallbacks: effectiveRegister,
      unregisterCallbacks: effectiveUnregister,
    }),
    [
      parent.isInsideWorkspaceShell,
      parent.isInsideAdminShell,
      isWorkspaceShell,
      isAdminShell,
      effectiveHasSettings,
      effectiveGetCallbacks,
      effectiveRegister,
      effectiveUnregister,
    ]
  );

  return <ShellContext.Provider value={value}>{children}</ShellContext.Provider>;
};

export function useShellContext(): ShellContextValue {
  return useContext(ShellContext);
}

/**
 * Registers page-scoped sidebar action callbacks with the enclosing persistent shell
 * and safely unregisters them on unmount without causing re-render loops.
 */
export function useRegisterShellCallbacks(
  active: boolean,
  callbacks: ShellPageCallbacks
): void {
  const { registerCallbacks, unregisterCallbacks } = useShellContext();
  const ownerRef = useRef<symbol>(Symbol('shell-callback-owner'));
  const latestRef = useRef<ShellPageCallbacks>(callbacks);
  latestRef.current = callbacks;

  const hasSelectSettings = Boolean(callbacks.onSelectSettings);
  const hasSelectHelp = Boolean(callbacks.onSelectHelp);
  const hasOpenHelp = Boolean(callbacks.onOpenHelp);
  const hasSelectProfile = Boolean(callbacks.onSelectProfile);
  const hasOpenProfile = Boolean(callbacks.onOpenProfile);
  const hasAddAuthority = Boolean(callbacks.onAddAuthority);

  useEffect(() => {
    if (!active) return;
    const owner = ownerRef.current;
    registerCallbacks(owner, {
      onSelectProfile: hasSelectProfile ? () => latestRef.current.onSelectProfile?.() : undefined,
      onOpenProfile: hasOpenProfile ? () => latestRef.current.onOpenProfile?.() : undefined,
      onSelectHelp: hasSelectHelp ? () => latestRef.current.onSelectHelp?.() : undefined,
      onOpenHelp: hasOpenHelp ? () => latestRef.current.onOpenHelp?.() : undefined,
      onSelectSettings: hasSelectSettings ? () => latestRef.current.onSelectSettings?.() : undefined,
      onAddAuthority: hasAddAuthority ? () => latestRef.current.onAddAuthority?.() : undefined,
    });
    return () => {
      unregisterCallbacks(owner);
    };
  }, [
    active,
    hasSelectSettings,
    hasSelectHelp,
    hasOpenHelp,
    hasSelectProfile,
    hasOpenProfile,
    hasAddAuthority,
    registerCallbacks,
    unregisterCallbacks,
  ]);
}
