export { MainLayout } from './MainLayout';
export { PublicShell } from './PublicShell';
export { WorkspaceShell } from './WorkspaceShell';
export { AdminShell } from './AdminShell';
export { UnifiedSidebar } from './UnifiedSidebar';
export {
  ShellPresenceProvider,
  useShellContext,
  useRegisterShellCallbacks,
} from './ShellContext';
export {
  PublicOutletLayout,
  DualModeOutletLayout,
  PersistentWorkspaceOrGuestOutlet,
  WorkspaceOutletLayout,
  AdminOutletLayout,
  resolvePublicTabFromLocation,
  resolveWorkspaceTabFromLocation,
} from './OutletLayouts';
