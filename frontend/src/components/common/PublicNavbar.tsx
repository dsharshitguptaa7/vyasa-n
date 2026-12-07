import React, { useState, useEffect, useRef } from 'react';
import { createPortal } from 'react-dom';
import { useNavigate, useLocation } from 'react-router-dom';
import { VyasaLogo, AppIcon, DropdownChevron } from '@vyasa/ui';
import { UniversityBrand, CSJMU_INSTITUTION, VYASA_BRAND } from '@vyasa/ui/branding';
import { useAuth } from '../../context/AuthContext';
import { getNivaranDestination } from '../../utils/personaRouting';
import './PublicNavbar.css';

export interface PublicNavbarProps {
  currentTab?: string;
  onSelectTab?: (tabId: string) => void;
}

interface NavSection {
  id: string;
  label: string;
  hash: string;
  isOperational?: boolean;
}

const PUBLIC_SECTIONS: NavSection[] = [
  { id: 'overview', label: 'Overview', hash: '#overview' },
  { id: 'vision', label: 'The Vision', hash: '#vision' },
  { id: 'domains', label: 'Four Domains', hash: '#domains' },
  { id: 'anveshan', label: '1. शोधसेतु', hash: '#anveshan', isOperational: true },
  { id: 'anudaan', label: '2. अनुदान', hash: '#anudaan', isOperational: true },
  { id: 'samiksha', label: '3. समीक्षा', hash: '#samiksha', isOperational: true },
  { id: 'nivaran', label: '4. निवारण', hash: '#nivaran', isOperational: true },
  { id: 'contact-us', label: 'Contact Us', hash: '/contact-us' }
];

export const PublicNavbar: React.FC<PublicNavbarProps> = ({
  currentTab = 'overview',
  onSelectTab,
}) => {
  const navigate = useNavigate();
  const location = useLocation();
  const auth = useAuth();

  const [isScrolled, setIsScrolled] = useState(false);
  const [activeSection, setActiveSection] = useState<string>(currentTab || 'overview');
  const [isLoginOpen, setIsLoginOpen] = useState(false);
  const [isRegisterOpen, setIsRegisterOpen] = useState(false);
  const [isMobileMenuOpen, setIsMobileMenuOpen] = useState(false);

  const loginTimeoutRef = useRef<number | null>(null);
  const registerTimeoutRef = useRef<number | null>(null);
  const loginContainerRef = useRef<HTMLDivElement>(null);
  const registerContainerRef = useRef<HTMLDivElement>(null);
  const loginBtnRef = useRef<HTMLButtonElement>(null);
  const registerBtnRef = useRef<HTMLButtonElement>(null);
  const mobileToggleRef = useRef<HTMLButtonElement>(null);
  const mobileDrawerRef = useRef<HTMLDivElement>(null);

  const isAuthPage =
    location.pathname.startsWith('/applicant/login') ||
    location.pathname.startsWith('/applicant/register') ||
    location.pathname.startsWith('/authority/login');

  // 1. Sticky Navigation & Compact Header on Scroll
  useEffect(() => {
    const handleScroll = () => {
      setIsScrolled(window.scrollY > 20);
    };

    window.addEventListener('scroll', handleScroll, { passive: true });
    handleScroll();
    return () => window.removeEventListener('scroll', handleScroll);
  }, []);

  // 1b. Pathname & Module-Aware Active Tab Detection
  useEffect(() => {
    const p = location.pathname.toLowerCase();
    if (
      p.startsWith('/modules/sama-veda') ||
      p.startsWith('/sama-veda') ||
      p.startsWith('/felicitation')
    ) {
      setActiveSection('samiksha');
    } else if (
      p.startsWith('/modules/atharva-veda/nivaran') ||
      p.startsWith('/atharva-veda/workspace') ||
      p.startsWith('/atharva-veda/nivaran') ||
      p.startsWith('/atharva-veda/submit') ||
      p.startsWith('/atharva-veda/my-grievances') ||
      p.startsWith('/atharva-veda/grievance') ||
      p.startsWith('/nivaran')
    ) {
      setActiveSection('nivaran');
    } else if (
      p.startsWith('/modules/yajur-veda') ||
      p.startsWith('/yajur-veda') ||
      p.startsWith('/anudaan')
    ) {
      setActiveSection('anudaan');
    } else if (
      p === '/anveshan' ||
      p.startsWith('/anveshan/') ||
      p.startsWith('/modules/rig-veda') ||
      p.startsWith('/rig-veda')
    ) {
      setActiveSection('anveshan');
    } else if (p === '/contact-us' || p.startsWith('/contact-us/')) {
      setActiveSection('contact-us');
    } else if (p === '/') {
      if (location.hash) {
        const hashId = location.hash.replace('#', '');
        if (PUBLIC_SECTIONS.some((s) => s.id === hashId)) {
          setActiveSection(hashId);
          return;
        }
      }
      setActiveSection('overview');
    } else {
      setActiveSection(currentTab || '');
    }
  }, [location.pathname, location.hash, currentTab]);

  // Close mobile drawer automatically on route changes
  useEffect(() => {
    setIsMobileMenuOpen(false);
  }, [location.pathname]);

  // Mobile drawer accessibility: initial focus transfer, Escape listener, body scroll lock, focus restoration
  useEffect(() => {
    if (!isMobileMenuOpen) return;

    const originalOverflow = document.body.style.overflow;
    document.body.style.overflow = 'hidden';

    const focusables = mobileDrawerRef.current?.querySelectorAll<HTMLElement>(
      'button:not([disabled]), [href], input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])'
    );
    if (focusables && focusables.length > 0) {
      focusables[0].focus();
    } else {
      mobileDrawerRef.current?.focus();
    }

    const onWindowKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        setIsMobileMenuOpen(false);
        mobileToggleRef.current?.focus();
      }
    };
    window.addEventListener('keydown', onWindowKeyDown);

    return () => {
      document.body.style.overflow = originalOverflow;
      window.removeEventListener('keydown', onWindowKeyDown);
    };
  }, [isMobileMenuOpen]);

  const closeMobileMenu = (restoreFocus = false) => {
    setIsMobileMenuOpen(false);
    if (restoreFocus) {
      mobileToggleRef.current?.focus();
    }
  };

  const handleDrawerKeyDown = (e: React.KeyboardEvent<HTMLDivElement>) => {
    if (e.key === 'Escape') {
      e.stopPropagation();
      closeMobileMenu(true);
      return;
    }
    if (e.key === 'Tab' && mobileDrawerRef.current) {
      const focusables = mobileDrawerRef.current.querySelectorAll<HTMLElement>(
        'button:not([disabled]), [href], input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])'
      );
      if (!focusables || focusables.length === 0) return;
      const first = focusables[0];
      const last = focusables[focusables.length - 1];
      if (e.shiftKey) {
        if (
          document.activeElement === first ||
          !mobileDrawerRef.current.contains(document.activeElement)
        ) {
          e.preventDefault();
          last.focus();
        }
      } else if (
        document.activeElement === last ||
        !mobileDrawerRef.current.contains(document.activeElement)
      ) {
        e.preventDefault();
        first.focus();
      }
    }
  };

  // 2. Scroll-Aware Active Section Detection using IntersectionObserver
  useEffect(() => {
    if (typeof IntersectionObserver === 'undefined') return;

    const sectionElements = [
      document.getElementById('overview') || document.getElementById('hero'),
      document.getElementById('vision'),
      document.getElementById('domains'),
      document.getElementById('anudaan'),
      document.getElementById('samiksha'),
      document.getElementById('nivaran'),
      document.getElementById('innovation') || document.getElementById('research'),
    ].filter(Boolean) as HTMLElement[];

    if (sectionElements.length === 0) return;

    const observer = new IntersectionObserver(
      (entries) => {
        entries.forEach((entry) => {
          if (entry.isIntersecting) {
            const id = entry.target.id;
            if (id === 'hero' || id === 'overview') {
              setActiveSection('overview');
            } else if (id === 'research' || id === 'innovation') {
              setActiveSection('innovation');
            } else {
              setActiveSection(id);
            }
          }
        });
      },
      {
        rootMargin: '-80px 0px -40% 0px',
        threshold: 0.15,
      }
    );

    sectionElements.forEach((el) => observer.observe(el));
    return () => observer.disconnect();
  }, [location.pathname]);

  // 3. Close Dropdowns on Click Outside
  useEffect(() => {
    const handleClickOutside = (e: MouseEvent | TouchEvent) => {
      const target = e.target as Node;
      if (
        loginContainerRef.current &&
        !loginContainerRef.current.contains(target)
      ) {
        setIsLoginOpen(false);
      }
      if (
        registerContainerRef.current &&
        !registerContainerRef.current.contains(target)
      ) {
        setIsRegisterOpen(false);
      }
    };

    document.addEventListener('mousedown', handleClickOutside);
    document.addEventListener('touchstart', handleClickOutside);

    return () => {
      document.removeEventListener('mousedown', handleClickOutside);
      document.removeEventListener('touchstart', handleClickOutside);
      if (loginTimeoutRef.current) clearTimeout(loginTimeoutRef.current);
      if (registerTimeoutRef.current) clearTimeout(registerTimeoutRef.current);
    };
  }, []);

  // 4. Keyboard Navigation (Escape Closes Menus)
  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === 'Escape') {
      if (isLoginOpen) {
        setIsLoginOpen(false);
        loginBtnRef.current?.focus();
      }
      if (isRegisterOpen) {
        setIsRegisterOpen(false);
        registerBtnRef.current?.focus();
      }
      if (isMobileMenuOpen) {
        closeMobileMenu(true);
      }
    }
  };

  // Hover Handlers with safe debounce to prevent flickering
  const handleLoginMouseEnter = () => {
    if (loginTimeoutRef.current) clearTimeout(loginTimeoutRef.current);
    setIsLoginOpen(true);
    setIsRegisterOpen(false);
  };

  const handleLoginMouseLeave = () => {
    loginTimeoutRef.current = window.setTimeout(() => {
      setIsLoginOpen(false);
    }, 180);
  };

  const handleRegisterMouseEnter = () => {
    if (registerTimeoutRef.current) clearTimeout(registerTimeoutRef.current);
    setIsRegisterOpen(true);
    setIsLoginOpen(false);
  };

  const handleRegisterMouseLeave = () => {
    registerTimeoutRef.current = window.setTimeout(() => {
      setIsRegisterOpen(false);
    }, 180);
  };

  // Navigation Click Handlers
  const handleSectionClick = (section: NavSection, e: React.MouseEvent) => {
    e.preventDefault();
    setIsMobileMenuOpen(false);

    // Section 15 Requirement: Clicking NIVARAN respects authentication
    if (section.id === 'nivaran') {
      const dest = getNivaranDestination(auth);
      navigate(dest);
      return;
    }

    // SAMIKSHA Navigation: Direct access to public institutional research portal
    if (section.id === 'samiksha') {
      if (onSelectTab) {
        onSelectTab('samiksha');
      }
      navigate('/modules/sama-veda');
      return;
    }

    // ANVESHAN (Rig Veda) Public Research Directory & Repository Navigation
    if (section.id === 'anveshan' || section.id === 'rig-veda') {
      if (onSelectTab) {
        onSelectTab('anveshan');
      }
      navigate('/anveshan');
      return;
    }

    // ANUDAAN Navigation: Direct access to public institutional incentive portal
    if (section.id === 'anudaan') {
      if (onSelectTab) {
        onSelectTab('anudaan');
      }
      navigate('/modules/yajur-veda/anudaan');
      return;
    }

    // Contact Us: Direct access to public Contact Us page
    if (section.id === 'contact-us') {
      if (onSelectTab) {
        onSelectTab('contact-us');
      }
      navigate('/contact-us');
      return;
    }

    if (location.pathname !== '/') {
      if (onSelectTab) {
        onSelectTab(section.id);
      } else {
        navigate(section.id === 'overview' ? '/' : `/${section.hash}`);
      }
      return;
    }

    if (section.id === 'overview') {
      if (onSelectTab) {
        onSelectTab('overview');
      }
      window.scrollTo({ top: 0, behavior: 'smooth' });
      setActiveSection('overview');
      return;
    }

    if (onSelectTab) {
      onSelectTab(section.id);
    }

    const targetEl =
      document.getElementById(section.id) ||
      (section.id === 'innovation' ? document.getElementById('research') : null);

    if (targetEl) {
      targetEl.scrollIntoView({ behavior: 'smooth' });
      setActiveSection(section.id);
    }
  };

  const handleLogoClick = () => {
    if (onSelectTab) {
      onSelectTab('overview');
    }
    setActiveSection('overview');
    if (location.pathname === '/') {
      window.scrollTo({ top: 0, behavior: 'smooth' });
    } else {
      navigate('/');
    }
  };

  const mobileOverlay = (
    <>
      {/* Mobile Drawer Backdrop */}
      {isMobileMenuOpen && (
        <div
          className="vyasa-public-mobile-backdrop"
          data-testid="mobile-nav-backdrop"
          aria-hidden="true"
          onClick={() => closeMobileMenu(true)}
        />
      )}

      {/* Mobile Navigation Drawer */}
      <div
        id="vyasa-public-mobile-drawer"
        ref={mobileDrawerRef}
        tabIndex={-1}
        role={isMobileMenuOpen ? 'dialog' : undefined}
        aria-modal={isMobileMenuOpen ? true : undefined}
        aria-label={isMobileMenuOpen ? 'Mobile navigation menu' : undefined}
        onKeyDown={handleDrawerKeyDown}
        className={`vyasa-mobile-drawer ${isMobileMenuOpen ? 'is-open' : ''}`}
        data-testid="mobile-nav-drawer"
      >
        <div className="vyasa-mobile-drawer-header">
          <span className="vyasa-mobile-drawer-title">VYASAᴺ Menu</span>
          <button
            type="button"
            className="vyasa-mobile-drawer-close"
            aria-label="Close navigation menu"
            onClick={() => closeMobileMenu(true)}
          >
            <AppIcon name="close" size={18} color="#ffffff" />
          </button>
        </div>
        {isAuthPage ? (
          <ul className="vyasa-mobile-nav-list">
            <li>
              <button
                type="button"
                className="vyasa-mobile-nav-link is-active"
                onClick={() => {
                  setIsMobileMenuOpen(false);
                  navigate('/');
                }}
                style={{ display: 'flex', alignItems: 'center', gap: '8px' }}
              >
                <AppIcon name="arrow-left" size={15} color="var(--vyasa-gold, #d4a017)" />
                <span>Return to Ecosystem Portal</span>
              </button>
            </li>
          </ul>
        ) : (
          <ul className="vyasa-mobile-nav-list">
            {PUBLIC_SECTIONS.map((sec) => (
              <li key={sec.id}>
                <button
                  type="button"
                  className={`vyasa-mobile-nav-link ${sec.id === 'samiksha' ? 'vyasa-mobile-nav-link--samiksha' : ''} ${sec.id === 'anudaan' ? 'vyasa-mobile-nav-link--anudaan' : ''} ${activeSection === sec.id ? 'is-active' : ''}`}
                  onClick={(e) => handleSectionClick(sec, e)}
                >
                  <span>{sec.label}</span>
                  {sec.isOperational && (
                    <span className="vyasa-operational-indicator">Live</span>
                  )}
                </button>
              </li>
            ))}
          </ul>
        )}

        <div className="vyasa-mobile-divider" />

        <div className="vyasa-mobile-access-group">
          <div className="vyasa-mobile-access-heading">LOGIN</div>
          <button
            type="button"
            className="vyasa-mobile-access-btn"
            onClick={() => {
              setIsMobileMenuOpen(false);
              navigate('/applicant/login');
            }}
          >
            <AppIcon name="graduation-cap" size={17} color="#ffffff" />
            <span>Applicant / Scholar</span>
          </button>
          <button
            type="button"
            className="vyasa-mobile-access-btn"
            onClick={() => {
              setIsMobileMenuOpen(false);
              navigate('/authority/login');
            }}
          >
            <AppIcon name="building" size={17} color="#ffffff" />
            <span>Authority</span>
          </button>

          <div className="vyasa-mobile-access-heading" style={{ marginTop: '8px' }}>
            REGISTER
          </div>
          <button
            type="button"
            className="vyasa-mobile-access-btn vyasa-mobile-access-btn--register"
            onClick={() => {
              setIsMobileMenuOpen(false);
              navigate('/applicant/register');
            }}
          >
            <AppIcon name="graduation-cap" size={17} color="#ffffff" />
            <span>Applicant / Scholar (Create Account)</span>
          </button>
        </div>
      </div>
    </>
  );

  return (
    <header
      className={`vyasa-public-header ${isScrolled ? 'is-scrolled' : ''}`}
      onKeyDown={handleKeyDown}
      role="banner"
    >
      {/* 1. CSJMU Institutional Affiliation Bar */}
      <div className="csjmu-top-bar">
        <div className="vyasa-page-container csjmu-top-bar__inner">
          <UniversityBrand size="md" showAccreditation={true} theme="dark" />
          <div className="csjmu-top-bar__meta">
            <span className="csjmu-top-bar__location">{CSJMU_INSTITUTION.location}</span>
          </div>
        </div>
      </div>

      {/* 2. Solid Antique Gold Accent Divider Line */}
      <div className="vyasa-masthead-divider" aria-hidden="true" />

      {/* 3. Primary Ecosystem Masthead */}
      <div className="vyasa-public-masthead">
        <div className="vyasa-page-container vyasa-public-masthead__inner">
          {/* VYASA Logo & Horizontal Brand Lockup */}
          <div
            className="vyasa-public-logo-lockup"
            onClick={handleLogoClick}
            role="button"
            tabIndex={0}
            aria-label={`${VYASA_BRAND.productName} - ${VYASA_BRAND.taglineHindi}`}
          >
            <VyasaLogo size={isScrolled ? 42 : 48} />
            <div className="vyasa-public-logo-text">
              <span className="vyasa-public-logo-title">VYASAᴺ ECOSYSTEM</span>
              <span className="vyasa-public-logo-tagline" lang="hi">
                {VYASA_BRAND.taglineHindi}
              </span>
            </div>
          </div>

          {/* Desktop Navigation Links */}
          {isAuthPage ? (
            <nav aria-label="Authentication navigation" className="vyasa-public-nav-container">
              <button
                type="button"
                className="vyasa-auth-return-link"
                onClick={() => navigate('/')}
              >
                <AppIcon name="arrow-left" size={13} color="var(--vyasa-gold, #d4a017)" />
                <span>Return to Ecosystem Portal</span>
              </button>
            </nav>
          ) : (
            <nav aria-label="Ecosystem section navigation" className="vyasa-public-nav-container">
              <ul className="vyasa-public-nav-list">
                {PUBLIC_SECTIONS.map((sec) => {
                  const isActive = activeSection === sec.id;
                  const isSamiksha = sec.id === 'samiksha';
                  const isAnudaan = sec.id === 'anudaan';
                  return (
                    <li key={sec.id} className="vyasa-public-nav-item">
                      <button
                        type="button"
                        className={`vyasa-public-nav-link ${isSamiksha ? 'vyasa-public-nav-link--samiksha' : ''} ${isAnudaan ? 'vyasa-public-nav-link--anudaan' : ''} ${isActive ? 'is-active' : ''}`}
                        onClick={(e) => handleSectionClick(sec, e)}
                        aria-current={isActive ? 'page' : undefined}
                      >
                        <span>{sec.label}</span>
                        {sec.isOperational && (
                          <span className="vyasa-operational-indicator" title="Operational Domain">
                            Live
                          </span>
                        )}
                      </button>
                    </li>
                  );
                })}
              </ul>
            </nav>
          )}

          {/* Divider between Navigation and Action Buttons */}
          <div className="vyasa-nav-vertical-divider" aria-hidden="true" />

          {/* Contextual Access Dropdowns (LOGIN ▾ & REGISTER ▾) */}
          <div className="vyasa-public-actions">
            {/* LOGIN ▾ Dropdown */}
            <div
              ref={loginContainerRef}
              className="vyasa-dropdown-wrap"
              onMouseEnter={handleLoginMouseEnter}
              onMouseLeave={handleLoginMouseLeave}
            >
              <button
                ref={loginBtnRef}
                type="button"
                className={`vyasa-access-btn vyasa-access-btn--login ${isLoginOpen ? 'is-open' : ''}`}
                aria-haspopup="menu"
                aria-expanded={isLoginOpen}
                onClick={() => setIsLoginOpen((prev) => !prev)}
              >
                <AppIcon name="user" size={13} color="#ffffff" />
                <span>LOGIN</span>
                <DropdownChevron isOpen={isLoginOpen} size={11} color="#ffffff" />
              </button>

              {isLoginOpen && (
                <div
                  className="vyasa-access-menu"
                  role="menu"
                  aria-label="Login options"
                  data-testid="login-dropdown-menu"
                >
                  <div className="vyasa-access-menu-header">LOGIN</div>

                  <button
                    type="button"
                    role="menuitem"
                    className="vyasa-access-menu-item"
                    onClick={() => {
                      setIsLoginOpen(false);
                      navigate('/applicant/login');
                    }}
                  >
                    <span className="vyasa-access-menu-icon" aria-hidden="true">
                      <AppIcon name="graduation-cap" size={16} color="var(--vyasa-gold, #b2811a)" />
                    </span>
                    <div>
                      <div className="vyasa-access-menu-title">Applicant / Scholar</div>
                      <div className="vyasa-access-menu-desc">Access Scholar Workspace</div>
                    </div>
                  </button>

                  <button
                    type="button"
                    role="menuitem"
                    className="vyasa-access-menu-item"
                    onClick={() => {
                      setIsLoginOpen(false);
                      navigate('/authority/login');
                    }}
                  >
                    <span className="vyasa-access-menu-icon" aria-hidden="true">
                      <AppIcon name="building" size={16} color="var(--vyasa-primary, #0f2b48)" />
                    </span>
                    <div>
                      <div className="vyasa-access-menu-title">Authority</div>
                      <div className="vyasa-access-menu-desc">Institutional Authority Sign In</div>
                    </div>
                  </button>
                </div>
              )}
            </div>

            {/* REGISTER ▾ Dropdown */}
            <div
              ref={registerContainerRef}
              className="vyasa-dropdown-wrap"
              onMouseEnter={handleRegisterMouseEnter}
              onMouseLeave={handleRegisterMouseLeave}
            >
              <button
                ref={registerBtnRef}
                type="button"
                className={`vyasa-access-btn vyasa-access-btn--register ${isRegisterOpen ? 'is-open' : ''}`}
                aria-haspopup="menu"
                aria-expanded={isRegisterOpen}
                onClick={() => setIsRegisterOpen((prev) => !prev)}
              >
                <span>REGISTER</span>
                <DropdownChevron isOpen={isRegisterOpen} size={11} color="#ffffff" />
              </button>

              {isRegisterOpen && (
                <div
                  className="vyasa-access-menu"
                  role="menu"
                  aria-label="Register options"
                  data-testid="register-dropdown-menu"
                >
                  <div className="vyasa-access-menu-header">REGISTER</div>

                  <button
                    type="button"
                    role="menuitem"
                    className="vyasa-access-menu-item"
                    onClick={() => {
                      setIsRegisterOpen(false);
                      navigate('/applicant/register');
                    }}
                  >
                    <span className="vyasa-access-menu-icon" aria-hidden="true">
                      <AppIcon name="graduation-cap" size={16} color="var(--vyasa-gold, #b2811a)" />
                    </span>
                    <div>
                      <div className="vyasa-access-menu-title">Applicant / Scholar</div>
                      <div className="vyasa-access-menu-desc">Create Scholar Account</div>
                    </div>
                  </button>

                  {/* NOTE: Strictly NO Authority Registration option per institutional security protocol */}
                </div>
              )}
            </div>
          </div>

          {/* Mobile Hamburger Menu Toggle Button */}
          <button
            ref={mobileToggleRef}
            type="button"
            className="vyasa-mobile-toggle"
            aria-label="Toggle navigation menu"
            aria-expanded={isMobileMenuOpen}
            aria-controls="vyasa-public-mobile-drawer"
            onClick={() => setIsMobileMenuOpen((prev) => !prev)}
          >
            <AppIcon name={isMobileMenuOpen ? "close" : "menu"} size={18} color="#ffffff" />
          </button>
        </div>
      </div>
      {typeof document !== 'undefined' ? createPortal(mobileOverlay, document.body) : mobileOverlay}
    </header>
  );
};

export default PublicNavbar;
