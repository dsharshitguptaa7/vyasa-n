import React, { useState, useEffect, useRef } from 'react';
import { useNavigate, useLocation } from 'react-router-dom';
import { useAuth } from '../../context/AuthContext';
import {
  PersonaAuthContext,
  RouteLocationLike,
  buildPersonaAuthFromUser,
  formatLocationFrom,
  resolvePostLoginDestination,
} from '../../utils/personaRouting';
import { Card, Badge, Button, Input, PageContainer, AppIcon } from '@vyasa/ui';
import { CsjmuLogo } from '@vyasa/ui/branding';
import { VYASAWisdomModal } from '../../components/common/VYASAWisdomModal';
import { getNextWisdomShloka } from '../../services/wisdomService';
import { VedaShloka } from '../../types/wisdom';

import './Auth.css';

interface LocationState {
  from?: RouteLocationLike | string;
  portalSwitchHint?: 'shared' | string;
  registrationSuccess?: boolean;
  email?: string;
}

export const ApplicantLoginPage: React.FC = () => {
  const auth = useAuth();
  const { login, isAuthenticated, isApplicant, isAuthority, isLoading } = auth;
  const navigate = useNavigate();
  const location = useLocation();

  const locationState = location.state as LocationState | null;
  const [email, setEmail] = useState(locationState?.email || '');
  const [password, setPassword] = useState('');
  const [emailError, setEmailError] = useState('');
  const [passwordError, setPasswordError] = useState('');
  const [loginError, setLoginError] = useState<string | null>(null);
  const [successBanner, setSuccessBanner] = useState<string | null>(
    locationState?.registrationSuccess
      ? 'Registration successful! You may now sign in with your credentials.'
      : null
  );
  const [submitting, setSubmitting] = useState(false);
  const [wisdomShloka, setWisdomShloka] = useState<VedaShloka | null>(null);
  const [showWisdom, setShowWisdom] = useState(false);
  const pendingDestinationRef = useRef<string | null>(null);
  const resolvedAuthRef = useRef<PersonaAuthContext | null>(null);
  const isSubmittingRef = useRef<boolean>(false);
  const ignoreFromRedirectRef = useRef<boolean>(false);

  // If the user arrived here via explicit logout, clear any preserved `from` path so re-login goes to the role dashboard
  useEffect(() => {
    try {
      if (sessionStorage.getItem('vyasa_clear_redirect') === '1') {
        sessionStorage.removeItem('vyasa_clear_redirect');
        ignoreFromRedirectRef.current = true;
      }
    } catch {
      // Safe fallback
    }
  }, []);

  // If already authenticated with applicant role on initial visit, restore validated destination or /dashboard
  useEffect(() => {
    // If a login submission is actively in progress or Wisdom is showing, do not auto-redirect
    if (isSubmittingRef.current || showWisdom) {
      return;
    }

    if (isAuthenticated && !isLoading) {
      if (isApplicant) {
        const dest = resolvePostLoginDestination(
          auth,
          locationState?.from,
          ignoreFromRedirectRef.current
        );
        navigate(dest, { replace: true });
      } else if (isAuthority) {
        queueMicrotask(() => {
          setLoginError(
            'Access restricted: This account possesses institutional authority privileges. Please sign in via the Institutional Authority Console.'
          );
        });
      } else {
        const dest = resolvePostLoginDestination(
          auth,
          locationState?.from,
          ignoreFromRedirectRef.current
        );
        navigate(dest, { replace: true });
      }
    }
  }, [auth, isAuthenticated, isApplicant, isAuthority, isLoading, navigate, locationState?.from, showWisdom]);

  const validate = (): boolean => {
    let isValid = true;
    setEmailError('');
    setPasswordError('');

    const trimmedEmail = email.trim();
    if (!trimmedEmail) {
      setEmailError('Institutional email address is required.');
      isValid = false;
    } else if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(trimmedEmail)) {
      setEmailError('Please enter a valid institutional email address.');
      isValid = false;
    }

    if (!password) {
      setPasswordError('Institutional credential password is required.');
      isValid = false;
    }

    return isValid;
  };

  const handleDismissWisdom = () => {
    setShowWisdom(false);
    isSubmittingRef.current = false;
    const latestAuth = auth.isAuthenticated ? auth : resolvedAuthRef.current;
    const dest = latestAuth?.isAuthenticated
      ? resolvePostLoginDestination(latestAuth, locationState?.from, ignoreFromRedirectRef.current)
      : pendingDestinationRef.current || '/dashboard';
    navigate(dest, { replace: true });
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoginError(null);

    if (!validate()) {
      return;
    }

    isSubmittingRef.current = true;
    setSubmitting(true);

    const rawFrom = formatLocationFrom(locationState?.from);
    pendingDestinationRef.current = resolvePostLoginDestination(
      auth,
      locationState?.from,
      ignoreFromRedirectRef.current
    );

    // Concurrently pre-load Wisdom shloka to eliminate latency gap
    const wisdomPromise = getNextWisdomShloka().catch((err) => {
      console.warn('[VYASA Wisdom] Non-blocking shloka pre-fetch error:', err);
      return null;
    });

    try {
      const tokenRes = await login(email.trim(), password);
      const resolvedAuth = tokenRes?.user ? buildPersonaAuthFromUser(tokenRes.user) : auth;
      resolvedAuthRef.current = resolvedAuth;
      const destination = resolvePostLoginDestination(
        resolvedAuth,
        locationState?.from,
        ignoreFromRedirectRef.current
      );
      pendingDestinationRef.current = destination;

      // Await the pre-fetched shloka
      const shloka = await wisdomPromise;
      if (shloka) {
        setWisdomShloka(shloka);
        setShowWisdom(true);
        return;
      }

      // If shloka unavailable or failed: if role context resolved (or no deep link to validate), navigate directly;
      // otherwise let the authenticated useEffect validate `from` against the refreshed AuthContext profile.
      isSubmittingRef.current = false;
      if (resolvedAuth.isAuthenticated || !rawFrom || ignoreFromRedirectRef.current) {
        navigate(destination, { replace: true });
      }
    } catch (err: unknown) {
      isSubmittingRef.current = false;
      const errorObj = err as {
        status?: number;
        code?: string;
        message?: string;
        response?: { data?: { message?: string } };
      };

      if (errorObj?.status === 401 || errorObj?.code === 'UNAUTHORIZED' || errorObj?.code === 'INVALID_CREDENTIALS') {
        setLoginError("We couldn't sign you in. Please check your email and password.");
      } else if (errorObj?.status === 403) {
        setLoginError('Your account does not have permission for this portal.');
      } else if (errorObj?.message?.toLowerCase().includes('network') || errorObj?.code === 'NETWORK_ERROR') {
        setLoginError('Unable to connect to the server. Please check your internet connection.');
      } else if (errorObj?.message) {
        setLoginError(errorObj.message);
      } else {
        setLoginError('An unexpected error occurred while signing in. Please try again.');
      }
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <>
      {wisdomShloka && (
        <VYASAWisdomModal
          shloka={wisdomShloka}
          isOpen={showWisdom}
          onContinue={handleDismissWisdom}
          onSkip={handleDismissWisdom}
        />
      )}
      <PageContainer narrow className="vyasa-auth-page-container">
        {/* Institutional Masthead Header */}
        <div className="vyasa-auth-masthead">
          <div className="vyasa-auth-seal-wrap">
            <CsjmuLogo size={62} />
          </div>
          <h1 className="vyasa-auth-page-title">
            Research Scholar Login
          </h1>
          <p className="vyasa-auth-page-subtitle">
            Chhatrapati Shahu Ji Maharaj University, Kanpur &bull; VYASAᴺ Research Ecosystem Gateway
          </p>
        </div>

        <Card
          className="vyasa-auth-card vyasa-auth-card--applicant"
          title="Research Scholar Login"
          subtitle="Authenticate with your verified research scholar credentials"
          headerAction={<Badge variant="gold">Research Scholar</Badge>}
        >
          <form onSubmit={handleSubmit} noValidate>
            {locationState?.portalSwitchHint === 'shared' && (
              <div
                role="status"
                style={{
                  backgroundColor: '#eff5fa',
                  border: '1px solid #cbd5e1',
                  borderRadius: '6px',
                  padding: '10px 14px',
                  marginBottom: '16px',
                  fontSize: '12.5px',
                  color: '#0f2b48',
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'space-between',
                  gap: '10px',
                  flexWrap: 'wrap',
                }}
              >
                <span>Signing in as an Authority, Dean, VC, or Admin?</span>
                <button
                  type="button"
                  onClick={() =>
                    navigate('/authority/login', {
                      state: ignoreFromRedirectRef.current
                        ? undefined
                        : { from: locationState?.from },
                    })
                  }
                  style={{
                    background: 'none',
                    border: 'none',
                    padding: 0,
                    color: '#b2811a',
                    fontWeight: 700,
                    cursor: 'pointer',
                    textDecoration: 'underline',
                  }}
                >
                  Switch to Authority Console &rarr;
                </button>
              </div>
            )}
            {successBanner && (
              <div
                role="status"
                style={{
                  backgroundColor: 'rgba(40, 167, 69, 0.08)',
                  border: '1px solid rgba(40, 167, 69, 0.35)',
                  borderRadius: '6px',
                  padding: '12px 16px',
                  marginBottom: '20px',
                  color: '#155724',
                  fontSize: '13.5px',
                  display: 'flex',
                  alignItems: 'center',
                  gap: '8px',
                }}
              >
                <AppIcon name="check-circle" size={16} color="#155724" />
                <span style={{ flex: 1 }}>{successBanner}</span>
              </div>
            )}

            {loginError && (
              <div
                role="alert"
                style={{
                  backgroundColor: 'rgba(217, 83, 79, 0.08)',
                  border: '1px solid rgba(217, 83, 79, 0.3)',
                  borderRadius: '6px',
                  padding: '12px 16px',
                  marginBottom: '20px',
                  color: '#c9302c',
                  fontSize: '13.5px',
                  display: 'flex',
                  alignItems: 'flex-start',
                  gap: '8px',
                }}
              >
                <span style={{ fontWeight: 700 }}>&bull;</span>
                <span style={{ flex: 1 }}>{loginError}</span>
              </div>
            )}

            <div style={{ marginBottom: '18px' }}>
              <Input
                id="applicant-login-email"
                label="Institutional Email"
                placeholder="e.g. scholar@csjmu.ac.in"
                type="email"
                value={email}
                onChange={(e) => {
                  setEmail(e.target.value);
                  if (emailError) setEmailError('');
                  if (loginError) setLoginError(null);
                  if (successBanner) setSuccessBanner(null);
                }}
                error={emailError}
                disabled={submitting}
                required
                autoComplete="username"
              />
            </div>

            <div style={{ marginBottom: '24px' }}>
              <Input
                id="applicant-login-password"
                label="Security Credential"
                placeholder="Enter your password"
                type="password"
                value={password}
                onChange={(e) => {
                  setPassword(e.target.value);
                  if (passwordError) setPasswordError('');
                  if (loginError) setLoginError(null);
                  if (successBanner) setSuccessBanner(null);
                }}
                error={passwordError}
                disabled={submitting}
                required
                autoComplete="current-password"
              />
            </div>

            <div style={{ display: 'flex', flexDirection: 'column', gap: '10px' }}>
              <Button
                type="submit"
                variant="primary"
                size="md"
                disabled={submitting}
                style={{ width: '100%', justifyContent: 'center' }}
              >
                {submitting ? 'Verifying Credentials...' : 'Sign In as Research Scholar'}
              </Button>

              <Button
                type="button"
                variant="outline"
                size="sm"
                onClick={() => navigate('/applicant/register')}
                disabled={submitting}
                style={{ width: '100%', justifyContent: 'center' }}
              >
                New Research Scholar? Register here &rarr;
              </Button>

              <Button
                type="button"
                variant="outline"
                size="sm"
                onClick={() =>
                  navigate('/authority/login', {
                    state: ignoreFromRedirectRef.current
                      ? undefined
                      : { from: locationState?.from },
                  })
                }
                disabled={submitting}
                style={{ width: '100%', justifyContent: 'center' }}
              >
                Dean / Admin or VC? Switch to Authority Console &rarr;
              </Button>

              <Button
                type="button"
                variant="outline"
                size="sm"
                onClick={() => navigate('/')}
                disabled={submitting}
                style={{ width: '100%', justifyContent: 'center' }}
              >
                &larr; Return to Ecosystem Overview
              </Button>
            </div>

            <div className="vyasa-auth-protocol">
              <div className="vyasa-auth-protocol-title">
                <AppIcon name="shield" size={13} color="var(--vyasa-primary)" />
                <span>Doctoral Scholar Access Protocol</span>
              </div>
              <p style={{ margin: 0 }}>
                This portal is designated for registered doctoral research scholars and applicants. Access is authenticated via the central VYASAᴺ Core Identity Authority.
              </p>
            </div>
          </form>
        </Card>
      </PageContainer>
    </>
  );
};
