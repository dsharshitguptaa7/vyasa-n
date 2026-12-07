import React, { useEffect, useState } from 'react';
import { Card, LoadingState, PageContainer, SectionHeading } from '@vyasa/ui';
import { SupervisorDocumentsWorkspace } from '../components/SupervisorDocumentsWorkspace';
import { ScholarReviewsManager } from '../components/ScholarReviewsManager';
import { anveshanService } from '../services/anveshanService';
import type {
  SupervisorSelfAccessStatus,
  SupervisorSelfProfile,
} from '../types/anveshan';

export const SupervisorSelfServicePage: React.FC = () => {
  const [profile, setProfile] = useState<SupervisorSelfProfile | null>(null);
  const [accessStatus, setAccessStatus] = useState<SupervisorSelfAccessStatus | null>(null);
  const [loading, setLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);
  const [sessionRevokedOrExpired, setSessionRevokedOrExpired] = useState<boolean>(false);

  useEffect(() => {
    let active = true;
    const load = async () => {
      setLoading(true);
      setError(null);
      setSessionRevokedOrExpired(false);
      try {
        const [meProfile, meAccess] = await Promise.all([
          anveshanService.getAuthenticatedSupervisorProfile(),
          anveshanService.getAuthenticatedSupervisorAccessStatus(),
        ]);
        if (!active) return;
        setProfile(meProfile);
        setAccessStatus(meAccess);
      } catch (err: unknown) {
        if (!active) return;
        const status =
          (err as { response?: { status?: number }; status?: number })?.response?.status ??
          (err as { status?: number })?.status;
        if (status === 401 || status === 403) {
          setSessionRevokedOrExpired(true);
          setError(
            'Your session has expired or your Supervisor self-service access has been suspended or revoked. Please sign in again or contact the SHODHSETU Research Manager.',
          );
        } else {
          setError('Unable to load your Supervisor self-service profile.');
        }
      } finally {
        if (active) setLoading(false);
      }
    };
    void load();
    return () => {
      active = false;
    };
  }, []);

  if (loading) {
    return (
      <PageContainer>
        <LoadingState message="Loading Supervisor self-service portal..." />
      </PageContainer>
    );
  }

  if (error || !profile || !accessStatus) {
    return (
      <PageContainer>
        <div
          role="alert"
          className="space-y-3 rounded-xl border border-rose-200 bg-rose-50 p-4 text-sm text-rose-800"
        >
          <div>{error || 'Supervisor profile is currently unavailable.'}</div>
          {sessionRevokedOrExpired && (
            <div>
              <a
                href="/authority/login"
                className="inline-flex items-center rounded-lg border border-rose-300 bg-white px-3 py-1.5 text-xs font-medium text-rose-800 hover:bg-rose-100"
              >
                Return to Sign In
              </a>
            </div>
          )}
        </div>
      </PageContainer>
    );
  }

  return (
    <PageContainer>
      <div className="space-y-6">
        <SectionHeading
          eyebrow="1ST PILLAR • RIG VEDA • शोधसेतु (SHODHSETU)"
          title={profile.full_name}
          description="Supervisor Self-Service Portal"
        />
        <Card>
          <div className="flex flex-wrap items-start justify-between gap-4">
            <div className="space-y-1">
              <div className="inline-flex items-center gap-1.5 rounded-full bg-indigo-50 px-2.5 py-0.5 text-xs font-medium text-indigo-700">
                SHODHSETU Supervisor Self-Service Portal
              </div>
              <p className="text-sm text-slate-600">
              {profile.designation || 'Faculty Supervisor'}
              {profile.subject_name ? ` · ${profile.subject_name}` : ''}
            </p>
          </div>
          <div className="flex flex-wrap gap-2">
            <span className="inline-flex items-center rounded-full border border-emerald-200 bg-emerald-50 px-3 py-1 text-xs font-medium text-emerald-800">
              Account: {accessStatus.status}
            </span>
            <span className="inline-flex items-center rounded-full border border-slate-200 bg-slate-50 px-3 py-1 text-xs font-medium text-slate-700">
              Category: {profile.faculty_category}
            </span>
          </div>
        </div>
        </Card>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        <section className="rounded-xl border border-slate-200 bg-white p-5 space-y-4 lg:col-span-2">
          <div className="flex items-center gap-2 border-b border-slate-100 pb-3">
            <h2 className="text-sm font-semibold text-slate-900">
              Institutional Profile Overview (Read-Only)
            </h2>
          </div>

          <dl className="grid grid-cols-1 gap-4 text-xs sm:grid-cols-2">
            <div>
              <dt className="text-slate-500">Employee / Faculty Code</dt>
              <dd className="mt-0.5 font-medium text-slate-900">
                {profile.employee_or_faculty_code || '—'}
              </dd>
            </div>
            <div>
              <dt className="text-slate-500">Research Centre</dt>
              <dd className="mt-0.5 font-medium text-slate-900">
                {profile.research_centre_name || 'Unassigned / Pending Centre'}
              </dd>
            </div>
            <div>
              <dt className="text-slate-500">Campus / College</dt>
              <dd className="mt-0.5 font-medium text-slate-900">
                {profile.campus_or_college || profile.affiliation_name || '—'}
              </dd>
            </div>
            <div>
              <dt className="text-slate-500">Active Research Scholars</dt>
              <dd className="mt-0.5 font-medium text-slate-900">
                {profile.active_scholars_count}
              </dd>
            </div>
            <div>
              <dt className="text-slate-500">Verified Scopus Author ID</dt>
              <dd className="mt-0.5 font-medium text-slate-900">
                {profile.verified_scopus_id || 'Not linked'} ({profile.scopus_verification_status})
              </dd>
            </div>
            <div>
              <dt className="text-slate-500">Superannuation Date</dt>
              <dd className="mt-0.5 font-medium text-slate-900">
                {profile.effective_superannuation_date || 'Pending DOB review'}
              </dd>
            </div>
            <div className="sm:col-span-2">
              <dt className="text-slate-500">Academic Qualifications</dt>
              <dd className="mt-0.5 font-medium text-slate-900">
                {profile.academic_qualifications || '—'}
              </dd>
            </div>
            <div className="sm:col-span-2">
              <dt className="text-slate-500">Research Interests &amp; Expertise</dt>
              <dd className="mt-0.5 font-medium text-slate-900">
                {profile.research_interests || profile.research_expertise || '—'}
              </dd>
            </div>
          </dl>
        </section>

        <section className="rounded-xl border border-slate-200 bg-white p-5 space-y-4">
          <div className="flex items-center gap-2 border-b border-slate-100 pb-3">
            <h2 className="text-sm font-semibold text-slate-900">Access &amp; Contact</h2>
          </div>

          <dl className="space-y-3 text-xs">
            <div>
              <dt className="text-slate-500">Login Identifier (Employee ID)</dt>
              <dd className="mt-0.5 font-medium text-slate-900">
                {accessStatus.login_id || '—'}
              </dd>
            </div>
            <div>
              <dt className="text-slate-500">Platform Account Email</dt>
              <dd className="mt-0.5 font-medium text-slate-900">
                {accessStatus.linked_email || profile.email || '—'}
              </dd>
            </div>
            <div>
              <dt className="text-slate-500">Directory Visibility</dt>
              <dd className="mt-0.5 font-medium text-slate-900">
                {profile.is_public_visible ? 'Publicly Listed' : 'Internal Only'}
              </dd>
            </div>
            <div>
              <dt className="text-slate-500">Account Created</dt>
              <dd className="mt-0.5 font-medium text-slate-900">
                {accessStatus.account_created_at
                  ? new Date(accessStatus.account_created_at).toLocaleDateString()
                  : '—'}
              </dd>
            </div>
          </dl>
        </section>
      </div>

      <SupervisorDocumentsWorkspace />

      <ScholarReviewsManager />

      <section className="rounded-xl border border-indigo-200 bg-indigo-50/60 p-5 space-y-2">
        <div className="flex items-center gap-2 text-sm font-semibold text-indigo-950">
          Upcoming Self-Service Capabilities (Phases 3–4)
        </div>
        <p className="text-xs text-indigo-900">
          Your Phase 1 portal provides verified authentication and read-only institutional
          overview. Interactive profile editing and approval workflows are scheduled for upcoming
          phases:
        </p>
        <ul className="grid grid-cols-1 gap-2 pt-1 text-xs text-indigo-900 sm:grid-cols-2">
          {profile.upcoming_phases_notice.map((item) => (
            <li
              key={item}
              className="flex items-start gap-2 rounded-lg border border-indigo-100 bg-white/80 px-3 py-2"
            >
              <span>{item}</span>
            </li>
          ))}
        </ul>
      </section>
      </div>
    </PageContainer>
  );
};

export default SupervisorSelfServicePage;
