import { describe, it, expect } from 'vitest';
import {
  getRoleDashboardDestination,
  getNivaranDestination,
  getLoginDefaultDestination,
  isDestinationAllowedForAuth,
  resolvePostLoginDestination,
  PersonaAuthContext,
} from '../personaRouting';

describe('AUD-P2-02: Anudaan Config-Only Persona Routing', () => {
  const configOnlyAuthority: PersonaAuthContext = {
    isAuthenticated: true,
    isAuthority: true,
    user: {
      roles: ['authority'],
      permissions: ['anudaan:config:manage'],
    },
  };

  const configOnlyPermUser: PersonaAuthContext = {
    isAuthenticated: true,
    user: {
      roles: [],
      permissions: ['anudaan:config:manage'],
    },
  };

  const galleryEditorAuthority: PersonaAuthContext = {
    isAuthenticated: true,
    isAuthority: true,
    user: {
      roles: ['authority', 'anudaan_gallery_editor'],
      permissions: ['anudaan:gallery:edit'],
    },
  };

  const galleryAndConfigUser: PersonaAuthContext = {
    isAuthenticated: true,
    user: {
      roles: ['authority'],
      permissions: ['anudaan:gallery:edit', 'anudaan:config:manage'],
    },
  };

  const financeOfficerAuthority: PersonaAuthContext = {
    isAuthenticated: true,
    isAuthority: true,
    user: {
      roles: ['authority', 'anudaan_finance_officer'],
      permissions: ['anudaan:finance:manage'],
    },
  };

  const anudaanAdminUser: PersonaAuthContext = {
    isAuthenticated: true,
    isAuthority: true,
    user: {
      roles: ['anudaan_admin'],
      permissions: [],
    },
  };

  it('routes config-only authority users to /admin/anudaan/config instead of /admin/anudaan', () => {
    expect(getRoleDashboardDestination(configOnlyAuthority)).toBe('/admin/anudaan/config');
    expect(getNivaranDestination(configOnlyAuthority)).toBe('/admin/anudaan/config');
  });

  it('routes permission-only config users without authority role to /admin/anudaan/config', () => {
    expect(getRoleDashboardDestination(configOnlyPermUser)).toBe('/admin/anudaan/config');
    expect(getNivaranDestination(configOnlyPermUser)).toBe('/admin/anudaan/config');
    expect(getLoginDefaultDestination(configOnlyPermUser)).toBe('/admin/anudaan/config');
  });

  it('prevents config-only users from being bounced into /admin/anudaan after login', () => {
    expect(isDestinationAllowedForAuth('/admin/anudaan/config', configOnlyAuthority)).toBe(true);
    expect(isDestinationAllowedForAuth('/admin/anudaan', configOnlyAuthority)).toBe(false);
    expect(isDestinationAllowedForAuth('/admin/anudaan/felicitations', configOnlyAuthority)).toBe(false);
    expect(isDestinationAllowedForAuth('/admin/anudaan/gallery', configOnlyAuthority)).toBe(false);
    expect(resolvePostLoginDestination(configOnlyAuthority, '/admin/anudaan')).toBe('/dashboard');
    expect(resolvePostLoginDestination(configOnlyPermUser, '/admin/anudaan')).toBe('/admin/anudaan/config');
    expect(resolvePostLoginDestination(configOnlyAuthority, '/admin/anudaan/config')).toBe('/admin/anudaan/config');
  });

  it('preserves gallery, finance, and anudaan_admin destinations accurately', () => {
    expect(getRoleDashboardDestination(galleryEditorAuthority)).toBe('/admin/anudaan/gallery');
    expect(getNivaranDestination(galleryEditorAuthority)).toBe('/admin/anudaan/gallery');

    expect(getRoleDashboardDestination(galleryAndConfigUser)).toBe('/admin/anudaan/gallery');
    expect(isDestinationAllowedForAuth('/admin/anudaan/config', galleryAndConfigUser)).toBe(true);
    expect(isDestinationAllowedForAuth('/admin/anudaan/gallery', galleryAndConfigUser)).toBe(true);
    expect(isDestinationAllowedForAuth('/admin/anudaan', galleryAndConfigUser)).toBe(false);

    expect(getRoleDashboardDestination(financeOfficerAuthority)).toBe('/admin/anudaan');
    expect(isDestinationAllowedForAuth('/admin/anudaan/config', financeOfficerAuthority)).toBe(false);

    expect(getRoleDashboardDestination(anudaanAdminUser)).toBe('/admin/anudaan');
    expect(isDestinationAllowedForAuth('/admin/anudaan/config', anudaanAdminUser)).toBe(true);
  });
});
