import React, {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
} from 'react';
import { AuthenticatedUser, TokenResponse } from '../types/auth';
import { authService, TOKEN_STORAGE_KEY } from '../services/authService';

export interface AuthContextValue {
  user: AuthenticatedUser | null;
  token: string | null;
  isAuthenticated: boolean;
  isLoading: boolean;
  isAdmin: boolean;
  isSuperAdmin: boolean;
  isViceChancellor: boolean;
  isAuthority: boolean;
  isApplicant: boolean;
  isSupervisor: boolean;
  isManager: boolean;
  isAssistantDean: boolean;
  isAssociateDean: boolean;
  isDean: boolean;
  authorityRole: string | null;
  authorityId: string | null;
  authorityDesignation: string | null;
  persona: 'applicant' | 'supervisor' | 'admin' | 'vice_chancellor' | 'manager' | 'assistant_dean' | 'associate_dean' | 'dean' | 'authority' | 'guest';
  displayName: string;
  login: (email: string, password: string) => Promise<TokenResponse>;
  completeTwoFactorAuth: (tokenResponse: TokenResponse) => Promise<void>;
  logout: () => void;
  refreshUser: () => Promise<void>;
}

export const AuthContext = createContext<AuthContextValue | undefined>(undefined);

export const AuthProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [user, setUser] = useState<AuthenticatedUser | null>(null);
  const [token, setToken] = useState<string | null>(() => authService.getToken());
  const [isLoading, setIsLoading] = useState<boolean>(() => Boolean(authService.getToken()));

  // Super Admin: strictly role 'super_admin'
  const isSuperAdmin = useMemo(() => {
    if (!user || !user.roles) return false;
    return user.roles.some((r) => r.toLowerCase() === 'super_admin');
  }, [user]);

  // isAdmin is strictly unified to recognize only 'super_admin'
  const isAdmin = useMemo(() => {
    return isSuperAdmin;
  }, [isSuperAdmin]);

  // Vice Chancellor: strictly role 'vice_chancellor'
  const isViceChancellor = useMemo(() => {
    if (!user || !user.roles) return false;
    return user.roles.some((r) => r.toLowerCase() === 'vice_chancellor');
  }, [user]);

  // Appointed institutional authority profiles or generic platform role 'authority'
  const isAuthority = useMemo(() => {
    if (!user) return false;
    if (user.roles && user.roles.some((r) => r.toLowerCase() === 'authority')) {
      return true;
    }
    if (user.authority_role || user.authority_id) {
      return true;
    }
    return false;
  }, [user]);

  // Check generic VYASA role 'applicant'.
  const isApplicant = useMemo(() => {
    if (!user || !user.roles) return false;
    return user.roles.some((r) => r.toLowerCase() === 'applicant');
  }, [user]);

  const isSupervisor = useMemo(() => {
    if (!user || !user.roles) return false;
    return user.roles.some((r) => r.toLowerCase() === 'supervisor');
  }, [user]);

  const authorityRole = useMemo(() => {
    if (!user) return null;
    if (user.authority_role) return user.authority_role.toUpperCase();
    if (user.roles) {
      if (user.roles.some((r) => r.toLowerCase() === 'manager')) return 'MANAGER';
      if (user.roles.some((r) => r.toLowerCase() === 'assistant_dean')) return 'ASSISTANT_DEAN';
      if (user.roles.some((r) => r.toLowerCase() === 'associate_dean')) return 'ASSOCIATE_DEAN';
      if (user.roles.some((r) => r.toLowerCase() === 'dean')) return 'DEAN';
    }
    return null;
  }, [user]);

  const authorityId = useMemo(() => user?.authority_id || null, [user]);
  const authorityDesignation = useMemo(() => user?.authority_designation || null, [user]);

  const isManager = useMemo(() => authorityRole === 'MANAGER', [authorityRole]);
  const isAssistantDean = useMemo(() => authorityRole === 'ASSISTANT_DEAN', [authorityRole]);
  const isAssociateDean = useMemo(() => authorityRole === 'ASSOCIATE_DEAN', [authorityRole]);
  const isDean = useMemo(() => authorityRole === 'DEAN', [authorityRole]);

  const persona = useMemo<AuthContextValue['persona']>(() => {
    if (!user) return 'guest';
    if (authorityRole === 'MANAGER') return 'manager';
    if (authorityRole === 'ASSISTANT_DEAN') return 'assistant_dean';
    if (authorityRole === 'ASSOCIATE_DEAN') return 'associate_dean';
    if (authorityRole === 'DEAN') return 'dean';
    if (isViceChancellor && !authorityRole && !isAdmin) return 'vice_chancellor';
    if (isAdmin && !authorityRole) return 'admin';
    if (isSupervisor && !authorityRole && !isAdmin && !isViceChancellor) return 'supervisor';
    if (isApplicant && !isAuthority && !isAdmin) return 'applicant';
    if (isAdmin) return 'admin';
    if (isApplicant) return 'applicant';
    if (isAuthority) return 'authority';
    return 'guest';
  }, [user, authorityRole, isViceChancellor, isAdmin, isSupervisor, isApplicant, isAuthority]);

  const displayName = useMemo(() => {
    if (!user) return '';
    const parts = [user.first_name, user.last_name].filter(Boolean);
    if (parts.length > 0) return parts.join(' ');
    if (user.fullName) return user.fullName;
    return user.email;
  }, [user]);

  const refreshUser = useCallback(async () => {
    const currentToken = authService.getToken();
    if (!currentToken) {
      setUser(null);
      setToken(null);
      setIsLoading(false);
      return;
    }

    try {
      const profile = await authService.getCurrentUser();
      setUser(profile);
      setToken(currentToken);
    } catch {
      // Token invalid or expired: clear session
      authService.removeToken();
      setUser(null);
      setToken(null);
    } finally {
      setIsLoading(false);
    }
  }, []);

  useEffect(() => {
    let isMounted = true;
    const currentToken = authService.getToken();
    if (!currentToken) {
      return;
    }

    authService
      .getCurrentUser()
      .then((profile) => {
        if (isMounted) {
          setUser(profile);
          setToken(currentToken);
        }
      })
      .catch(() => {
        if (isMounted) {
          authService.removeToken();
          setUser(null);
          setToken(null);
        }
      })
      .finally(() => {
        if (isMounted) {
          setIsLoading(false);
        }
      });

    return () => {
      isMounted = false;
    };
  }, []);

  // Synchronize auth state when another browser tab logs out or switches tokens
  useEffect(() => {
    const handleStorageChange = (event: StorageEvent) => {
      if (event.key !== TOKEN_STORAGE_KEY) return;
      if (!event.newValue) {
        setUser(null);
        setToken(null);
        setIsLoading(false);
      } else if (event.newValue !== token) {
        void refreshUser();
      }
    };

    window.addEventListener('storage', handleStorageChange);
    return () => {
      window.removeEventListener('storage', handleStorageChange);
    };
  }, [token, refreshUser]);

  const login = async (email: string, password: string): Promise<TokenResponse> => {
    setIsLoading(true);
    try {
      const res = await authService.login(email, password);
      if (res.requires_two_factor || res.requires_password_change) {
        return res;
      }
      if (res.access_token) {
        setToken(res.access_token);
        const profile = await authService.getCurrentUser();
        setUser(profile);
      }
      return res;
    } finally {
      setIsLoading(false);
    }
  };

  const completeTwoFactorAuth = async (tokenResponse: TokenResponse) => {
    setIsLoading(true);
    try {
      if (tokenResponse.access_token) {
        authService.setToken(tokenResponse.access_token);
        setToken(tokenResponse.access_token);
        const profile = await authService.getCurrentUser();
        setUser(profile);
      }
    } finally {
      setIsLoading(false);
    }
  };

  const logout = () => {
    authService.logout();
    setUser(null);
    setToken(null);
  };

  const value = useMemo<AuthContextValue>(
    () => ({
      user,
      token,
      isAuthenticated: !!user && !!token,
      isLoading,
      isAdmin,
      isSuperAdmin,
      isViceChancellor,
      isAuthority,
      isApplicant,
      isSupervisor,
      isManager,
      isAssistantDean,
      isAssociateDean,
      isDean,
      authorityRole,
      authorityId,
      authorityDesignation,
      persona,
      displayName,
      login,
      completeTwoFactorAuth,
      logout,
      refreshUser,
    }),
    [
      user,
      token,
      isLoading,
      isAdmin,
      isSuperAdmin,
      isViceChancellor,
      isAuthority,
      isApplicant,
      isSupervisor,
      isManager,
      isAssistantDean,
      isAssociateDean,
      isDean,
      authorityRole,
      authorityId,
      authorityDesignation,
      persona,
      displayName,
      refreshUser,
    ]
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
};

const defaultAuthContextValue: AuthContextValue = {
  user: null,
  token: null,
  isAuthenticated: false,
  isLoading: false,
  isAdmin: false,
  isSuperAdmin: false,
  isViceChancellor: false,
  isAuthority: false,
  isApplicant: false,
  isSupervisor: false,
  isManager: false,
  isAssistantDean: false,
  isAssociateDean: false,
  isDean: false,
  authorityRole: null,
  authorityId: null,
  authorityDesignation: null,
  persona: 'guest',
  displayName: '',
  login: async () => ({ access_token: '', refresh_token: '', token_type: 'bearer', expires_in: 0 }),
  completeTwoFactorAuth: async () => {},
  logout: () => {},
  refreshUser: async () => {},
};

export const useAuth = (): AuthContextValue => {
  const context = useContext(AuthContext);
  if (!context) {
    return defaultAuthContextValue;
  }
  return context;
};
