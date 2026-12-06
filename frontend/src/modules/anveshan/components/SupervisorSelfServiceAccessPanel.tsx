import React, { useCallback, useEffect, useState } from 'react';
import { anveshanService } from '../services/anveshanService';
import type {
  SupervisorAccessProvisioningState,
  SupervisorAccessStatus,
  SupervisorCredentialIssuance,
} from '../types/anveshan';

interface SupervisorSelfServiceAccessPanelProps {
  supervisorId: string;
  canManage: boolean;
}

const STATUS_BADGE_MAP: Record<
  SupervisorAccessProvisioningState,
  { label: string; className: string }
> = {
  NOT_PROVISIONED: {
    label: 'Not Provisioned',
    className: 'bg-slate-100 text-slate-700 border-slate-200',
  },
  PENDING_PASSWORD_CHANGE: {
    label: 'Pending First-Login Password Setup',
    className: 'bg-amber-50 text-amber-800 border-amber-200',
  },
  ACTIVE: {
    label: 'Active',
    className: 'bg-emerald-50 text-emerald-800 border-emerald-200',
  },
  SUSPENDED: {
    label: 'Suspended',
    className: 'bg-rose-50 text-rose-800 border-rose-200',
  },
};

function extractApiErrorMessage(err: unknown, fallback: string): string {
  if (typeof err === 'object' && err !== null) {
    const response = (err as { response?: { data?: { detail?: unknown; message?: unknown } } })
      .response;
    const detail = response?.data?.detail;
    if (typeof detail === 'string') return detail;
    if (typeof detail === 'object' && detail !== null && 'message' in detail) {
      const msg = (detail as { message?: unknown }).message;
      if (typeof msg === 'string') return msg;
    }
    if (typeof response?.data?.message === 'string') return response.data.message;
  }
  if (err instanceof Error && err.message) return err.message;
  return fallback;
}

export const SupervisorSelfServiceAccessPanel: React.FC<
  SupervisorSelfServiceAccessPanelProps
> = ({ supervisorId, canManage }) => {
  const [status, setStatus] = useState<SupervisorAccessStatus | null>(null);
  const [loading, setLoading] = useState<boolean>(true);
  const [submitting, setSubmitting] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);
  const [feedback, setFeedback] = useState<string | null>(null);

  const [alternateEmail, setAlternateEmail] = useState<string>('');
  const [enableNotes, setEnableNotes] = useState<string>('');
  const [actionReason, setActionReason] = useState<string>('');
  const [issuedCredential, setIssuedCredential] = useState<SupervisorCredentialIssuance | null>(
    null,
  );
  const [copiedField, setCopiedField] = useState<'login' | 'password' | null>(null);

  const loadStatus = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await anveshanService.getSupervisorSelfServiceStatus(supervisorId);
      setStatus(data);
    } catch (err) {
      setError(extractApiErrorMessage(err, 'Unable to load self-service access status.'));
    } finally {
      setLoading(false);
    }
  }, [supervisorId]);

  useEffect(() => {
    void loadStatus();
  }, [loadStatus]);

  const handleCopy = async (value: string, field: 'login' | 'password') => {
    try {
      await navigator.clipboard.writeText(value);
      setCopiedField(field);
      setTimeout(() => setCopiedField(null), 2000);
    } catch {
      // Clipboard API may be unavailable in restricted contexts; ignore silently.
    }
  };

  const handleEnable = async (e: React.FormEvent) => {
    e.preventDefault();
    setSubmitting(true);
    setError(null);
    setFeedback(null);
    try {
      const result = await anveshanService.enableSupervisorSelfService(supervisorId, {
        alternate_email: alternateEmail.trim() || null,
        notes: enableNotes.trim() || null,
      });
      setIssuedCredential(result);
      setStatus(result.access_status);
      setAlternateEmail('');
      setEnableNotes('');
      setFeedback('Self-service account activated. Share the one-time credential securely.');
    } catch (err) {
      setError(extractApiErrorMessage(err, 'Failed to activate supervisor self-service access.'));
    } finally {
      setSubmitting(false);
    }
  };

  const requireReason = (): string | null => {
    const trimmed = actionReason.trim();
    if (trimmed.length < 3) {
      setError('Please enter a reason (at least 3 characters) for this lifecycle action.');
      return null;
    }
    return trimmed;
  };

  const handleReissue = async () => {
    const reason = requireReason();
    if (!reason) return;
    setSubmitting(true);
    setError(null);
    setFeedback(null);
    try {
      const result = await anveshanService.reissueSupervisorCredential(supervisorId, reason);
      setIssuedCredential(result);
      setStatus(result.access_status);
      setActionReason('');
      setFeedback('Temporary credential reissued. Previous sessions have been invalidated.');
    } catch (err) {
      setError(extractApiErrorMessage(err, 'Failed to reissue temporary credential.'));
    } finally {
      setSubmitting(false);
    }
  };

  const handleSuspend = async () => {
    const reason = requireReason();
    if (!reason) return;
    setSubmitting(true);
    setError(null);
    setFeedback(null);
    try {
      const updated = await anveshanService.suspendSupervisorSelfService(supervisorId, reason);
      setStatus(updated);
      setIssuedCredential(null);
      setActionReason('');
      setFeedback('Self-service access suspended.');
    } catch (err) {
      setError(extractApiErrorMessage(err, 'Failed to suspend self-service access.'));
    } finally {
      setSubmitting(false);
    }
  };

  const handleRestore = async () => {
    const reason = requireReason();
    if (!reason) return;
    setSubmitting(true);
    setError(null);
    setFeedback(null);
    try {
      const updated = await anveshanService.restoreSupervisorSelfService(supervisorId, reason);
      setStatus(updated);
      setActionReason('');
      setFeedback('Self-service access restored.');
    } catch (err) {
      setError(extractApiErrorMessage(err, 'Failed to restore self-service access.'));
    } finally {
      setSubmitting(false);
    }
  };

  const handleRevoke = async () => {
    const reason = requireReason();
    if (!reason) return;
    setSubmitting(true);
    setError(null);
    setFeedback(null);
    try {
      const updated = await anveshanService.revokeSupervisorSelfService(supervisorId, reason);
      setStatus(updated);
      setIssuedCredential(null);
      setActionReason('');
      setFeedback(
        'Self-service account permanently revoked. Institutional supervisor record remains intact.',
      );
    } catch (err) {
      setError(extractApiErrorMessage(err, 'Failed to revoke self-service access.'));
    } finally {
      setSubmitting(false);
    }
  };

  if (loading && !status) {
    return (
      <div className="rounded-xl border border-slate-200 bg-white p-5">
        <div className="text-sm text-slate-500">Loading self-service access status...</div>
      </div>
    );
  }

  const badge = status
    ? STATUS_BADGE_MAP[status.status]
    : STATUS_BADGE_MAP.NOT_PROVISIONED;

  return (
    <section
      aria-label="Supervisor Self-Service Access"
      className="rounded-xl border border-slate-200 bg-white p-5 space-y-4"
    >
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-100 pb-3">
        <div className="flex items-center gap-2.5">
          <div className="rounded-lg bg-indigo-50 p-2 text-indigo-700" aria-hidden="true">
            <span className="text-base">🛡️</span>
          </div>
          <div>
            <h3 className="text-sm font-semibold text-slate-900">
              Supervisor Self-Service Account &amp; Access
            </h3>
            <p className="text-xs text-slate-500">
              Manager-controlled Employee ID login provisioning and credential lifecycle.
            </p>
          </div>
        </div>
        <span
          className={`inline-flex items-center rounded-full border px-2.5 py-0.5 text-xs font-medium ${badge.className}`}
        >
          {badge.label}
        </span>
      </div>

      {error && (
        <div
          role="alert"
          className="flex items-start gap-2 rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-800"
        >
          <span aria-hidden="true">⚠</span>
          <span>{error}</span>
        </div>
      )}

      {feedback && (
        <div className="flex items-start gap-2 rounded-lg border border-emerald-200 bg-emerald-50 px-3 py-2 text-xs text-emerald-800">
          <span aria-hidden="true">✓</span>
          <span>{feedback}</span>
        </div>
      )}

      {issuedCredential && (
        <div className="rounded-lg border border-amber-300 bg-amber-50 p-4 space-y-3">
          <div className="flex items-start gap-2 text-xs font-semibold text-amber-900">
            <span aria-hidden="true">🔑</span>
            <div>
              <div>One-Time Temporary Credential Issued</div>
              <p className="mt-0.5 font-normal text-amber-800">
                {issuedCredential.one_time_notice}
              </p>
            </div>
          </div>

          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <div className="rounded border border-amber-200 bg-white px-3 py-2">
              <div className="text-[11px] font-medium uppercase tracking-wide text-slate-500">
                Employee Login ID
              </div>
              <div className="mt-1 flex items-center justify-between gap-2">
                <code className="text-xs font-semibold text-slate-900">
                  {issuedCredential.login_identifier}
                </code>
                <button
                  type="button"
                  onClick={() => handleCopy(issuedCredential.login_identifier, 'login')}
                  className="inline-flex items-center gap-1 rounded border border-slate-200 px-2 py-0.5 text-[11px] font-medium text-slate-700 hover:bg-slate-50"
                >
                  {copiedField === 'login' ? '✓ Copied' : 'Copy'}
                </button>
              </div>
            </div>

            <div className="rounded border border-amber-200 bg-white px-3 py-2">
              <div className="text-[11px] font-medium uppercase tracking-wide text-slate-500">
                Temporary Password
              </div>
              <div className="mt-1 flex items-center justify-between gap-2">
                <code className="text-xs font-semibold text-slate-900">
                  {issuedCredential.temporary_credential}
                </code>
                <button
                  type="button"
                  onClick={() => handleCopy(issuedCredential.temporary_credential, 'password')}
                  className="inline-flex items-center gap-1 rounded border border-slate-200 px-2 py-0.5 text-[11px] font-medium text-slate-700 hover:bg-slate-50"
                >
                  {copiedField === 'password' ? '✓ Copied' : 'Copy'}
                </button>
              </div>
            </div>
          </div>
        </div>
      )}

      {status && (
        <dl className="grid grid-cols-1 gap-3 rounded-lg bg-slate-50 p-3 text-xs sm:grid-cols-2 lg:grid-cols-4">
          <div>
            <dt className="text-slate-500">Employee / Faculty Code</dt>
            <dd className="mt-0.5 font-medium text-slate-900">
              {status.employee_or_faculty_code || 'Not assigned'}
            </dd>
          </div>
          <div>
            <dt className="text-slate-500">Linked Login ID</dt>
            <dd className="mt-0.5 font-medium text-slate-900">
              {status.linked_login_id || '—'}
            </dd>
          </div>
          <div>
            <dt className="text-slate-500">Platform Account Email</dt>
            <dd className="mt-0.5 font-medium text-slate-900">
              {status.linked_email || '—'}
            </dd>
          </div>
          <div>
            <dt className="text-slate-500">Session Token Version</dt>
            <dd className="mt-0.5 font-medium text-slate-900">
              {status.token_version ?? '—'}
            </dd>
          </div>
        </dl>
      )}

      {status?.suspension_reason && status.status === 'SUSPENDED' && (
        <div className="rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-800">
          <span className="font-semibold">Suspension reason:</span> {status.suspension_reason}
        </div>
      )}

      {canManage && status && !status.is_provisioned && (
        <form onSubmit={handleEnable} className="space-y-3 border-t border-slate-100 pt-3">
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <div>
              <label
                htmlFor="sup-alt-email"
                className="block text-xs font-medium text-slate-700"
              >
                Alternate / Verified Platform Email (optional)
              </label>
              <input
                id="sup-alt-email"
                type="email"
                value={alternateEmail}
                onChange={(e) => setAlternateEmail(e.target.value)}
                placeholder="Required only if profile email is missing or collides"
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-1.5 text-xs text-slate-900 focus:border-indigo-500 focus:outline-none"
              />
            </div>
            <div>
              <label
                htmlFor="sup-enable-notes"
                className="block text-xs font-medium text-slate-700"
              >
                Provisioning Notes (optional)
              </label>
              <input
                id="sup-enable-notes"
                type="text"
                value={enableNotes}
                onChange={(e) => setEnableNotes(e.target.value)}
                placeholder="e.g., Activated on departmental verification"
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-1.5 text-xs text-slate-900 focus:border-indigo-500 focus:outline-none"
              />
            </div>
          </div>
          <button
            type="submit"
            disabled={submitting}
            className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-3.5 py-2 text-xs font-medium text-white hover:bg-indigo-700 disabled:opacity-60"
          >
            {submitting ? 'Provisioning...' : 'Enable Self-Service Access'}
          </button>
        </form>
      )}

      {canManage && status && status.is_provisioned && (
        <div className="space-y-3 border-t border-slate-100 pt-3">
          <div>
            <label
              htmlFor="sup-lifecycle-reason"
              className="block text-xs font-medium text-slate-700"
            >
              Reason for Lifecycle Action (required for reissue, suspend, restore, or revoke)
            </label>
            <input
              id="sup-lifecycle-reason"
              type="text"
              value={actionReason}
              onChange={(e) => setActionReason(e.target.value)}
              placeholder="Enter audit reason (minimum 3 characters)"
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-1.5 text-xs text-slate-900 focus:border-indigo-500 focus:outline-none"
            />
          </div>

          <div className="flex flex-wrap gap-2">
            {status.status !== 'SUSPENDED' && (
              <button
                type="button"
                disabled={submitting}
                onClick={handleReissue}
                className="inline-flex items-center gap-1.5 rounded-lg border border-amber-300 bg-amber-50 px-3 py-1.5 text-xs font-medium text-amber-900 hover:bg-amber-100 disabled:opacity-60"
              >
                Reissue Credential
              </button>
            )}

            {status.status !== 'SUSPENDED' ? (
              <button
                type="button"
                disabled={submitting}
                onClick={handleSuspend}
                className="inline-flex items-center gap-1.5 rounded-lg border border-rose-300 bg-rose-50 px-3 py-1.5 text-xs font-medium text-rose-800 hover:bg-rose-100 disabled:opacity-60"
              >
                Suspend Access
              </button>
            ) : (
              <button
                type="button"
                disabled={submitting}
                onClick={handleRestore}
                className="inline-flex items-center gap-1.5 rounded-lg border border-emerald-300 bg-emerald-50 px-3 py-1.5 text-xs font-medium text-emerald-800 hover:bg-emerald-100 disabled:opacity-60"
              >
                Restore Access
              </button>
            )}

            <button
              type="button"
              disabled={submitting}
              onClick={handleRevoke}
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-60"
            >
              Revoke Access
            </button>
          </div>
        </div>
      )}

      {status && status.recent_activity.length > 0 && (
        <div className="border-t border-slate-100 pt-3">
          <div className="mb-2 flex items-center gap-1.5 text-xs font-semibold text-slate-700">
            Recent Access Audit Activity
          </div>
          <ul className="space-y-1.5 text-xs text-slate-600">
            {status.recent_activity.map((item) => (
              <li
                key={item.id}
                className="flex flex-wrap items-center justify-between gap-2 rounded border border-slate-100 bg-slate-50 px-2.5 py-1.5"
              >
                <span className="font-medium text-slate-800">{item.action}</span>
                <span className="text-[11px] text-slate-500">
                  {new Date(item.created_at).toLocaleString()}
                </span>
              </li>
            ))}
          </ul>
        </div>
      )}
    </section>
  );
};

export default SupervisorSelfServiceAccessPanel;
