import React, { useCallback, useEffect, useState } from 'react';
import { Badge, Button, Card, Modal } from '@vyasa/ui';
import { anveshanService } from '../services/anveshanService';
import type {
  SupervisorProfileKeyIssued,
  SupervisorProfileKeyStatus,
} from '../types/publicRepository';

interface SupervisorProfileKeyPanelProps {
  supervisorId: string;
  canManage: boolean;
}

function extractErr(err: unknown, fallback: string): string {
  if (typeof err === 'object' && err !== null) {
    const resp = (err as { response?: { data?: { detail?: unknown; message?: unknown } } }).response;
    if (typeof resp?.data?.detail === 'string') return resp.data.detail;
    if (typeof resp?.data?.message === 'string') return resp.data.message;
  }
  if (err instanceof Error && err.message) return err.message;
  return fallback;
}

export const SupervisorProfileKeyPanel: React.FC<SupervisorProfileKeyPanelProps> = ({
  supervisorId,
  canManage,
}) => {
  const [status, setStatus] = useState<SupervisorProfileKeyStatus | null>(null);
  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [feedback, setFeedback] = useState<string | null>(null);
  const [issuedKey, setIssuedKey] = useState<SupervisorProfileKeyIssued | null>(null);
  const [copied, setCopied] = useState(false);
  const [confirmAction, setConfirmAction] = useState<'regenerate' | 'revoke' | null>(null);

  const loadStatus = useCallback(async () => {
    if (!canManage) {
      setLoading(false);
      return;
    }
    setLoading(true);
    setError(null);
    try {
      const data = await anveshanService.getSupervisorProfileKeyStatus(supervisorId);
      setStatus(data);
    } catch (err) {
      setError(extractErr(err, 'Unable to load profile Secret Key status.'));
    } finally {
      setLoading(false);
    }
  }, [supervisorId, canManage]);

  useEffect(() => {
    void loadStatus();
  }, [loadStatus]);

  if (!canManage) {
    return null;
  }

  const handleGenerate = async () => {
    setSubmitting(true);
    setError(null);
    setFeedback(null);
    setIssuedKey(null);
    try {
      const data = await anveshanService.generateSupervisorProfileKey(supervisorId);
      setStatus(data.status);
      setIssuedKey(data);
      setFeedback('8-character Secret Key generated. Share it securely with the Supervisor.');
    } catch (err) {
      setError(extractErr(err, 'Unable to generate Secret Key.'));
    } finally {
      setSubmitting(false);
    }
  };

  const handleRegenerate = async () => {
    setSubmitting(true);
    setError(null);
    setFeedback(null);
    setIssuedKey(null);
    setConfirmAction(null);
    try {
      const data = await anveshanService.regenerateSupervisorProfileKey(supervisorId);
      setStatus(data.status);
      setIssuedKey(data);
      setFeedback('Secret Key regenerated. Any previous key and active editing sessions are invalidated.');
    } catch (err) {
      setError(extractErr(err, 'Unable to regenerate Secret Key.'));
    } finally {
      setSubmitting(false);
    }
  };

  const handleRevoke = async () => {
    setSubmitting(true);
    setError(null);
    setFeedback(null);
    setIssuedKey(null);
    setConfirmAction(null);
    try {
      const data = await anveshanService.revokeSupervisorProfileKey(supervisorId);
      setStatus(data);
      setFeedback('Secret Key revoked. Public profile verification is now disabled.');
    } catch (err) {
      setError(extractErr(err, 'Unable to revoke Secret Key.'));
    } finally {
      setSubmitting(false);
    }
  };

  const handleCopy = async (val: string) => {
    try {
      await navigator.clipboard.writeText(val);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch {
      // Clipboard may be unavailable; ignore silently.
    }
  };

  return (
    <div
      data-testid="supervisor-profile-key-panel"
      className="rounded-lg border border-slate-200 bg-white p-4 shadow-sm"
    >
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div>
          <h4 className="text-sm font-semibold text-slate-900">
            Public Profile Direct-Update Secret Key
          </h4>
          <p className="mt-0.5 text-xs text-slate-600">
            Issues a one-time 8-character alphanumeric key enabling the Supervisor to update their
            academic profile directly from the public profile page after verifying their Employee ID.
          </p>
        </div>

        {status && (
          <div className="flex items-center gap-2">
            <span
              data-testid="secret-key-status-badge"
              className={`inline-flex items-center rounded-full border px-2.5 py-0.5 text-xs font-medium ${
                status.is_configured
                  ? 'border-emerald-200 bg-emerald-50 text-emerald-800'
                  : status.revoked_at
                  ? 'border-rose-200 bg-rose-50 text-rose-800'
                  : 'border-slate-200 bg-slate-100 text-slate-700'
              }`}
            >
              {status.is_configured ? 'Active' : status.revoked_at ? 'Revoked' : 'Not Configured'}
            </span>
            {status.is_locked && (
              <span className="inline-flex items-center rounded-full border border-rose-200 bg-rose-50 px-2.5 py-0.5 text-xs font-medium text-rose-800">
                Verification Locked
              </span>
            )}
          </div>
        )}
      </div>

      {loading ? (
        <div className="mt-3 text-xs text-slate-500">Loading Secret Key status...</div>
      ) : (
        <>
          {error && (
            <div className="mt-3 rounded border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-800">
              {error}
            </div>
          )}
          {feedback && (
            <div className="mt-3 rounded border border-emerald-200 bg-emerald-50 px-3 py-2 text-xs text-emerald-800">
              {feedback}
            </div>
          )}

          {issuedKey && (
            <div
              data-testid="issued-secret-key-box"
              className="mt-3 rounded-md border border-amber-300 bg-amber-50 p-3"
            >
              <div className="text-xs font-semibold text-amber-900">
                One-Time Secret Key (Shown Once — Not Stored in Plaintext)
              </div>
              <div className="mt-2 flex flex-wrap items-center gap-2">
                <code
                  data-testid="issued-secret-key-value"
                  className="rounded border border-amber-300 bg-white px-3 py-1 font-mono text-base font-bold tracking-wider text-slate-900"
                >
                  {issuedKey.secret_key}
                </code>
                <button
                  type="button"
                  onClick={() => void handleCopy(issuedKey.secret_key)}
                  className="rounded border border-amber-400 bg-white px-2.5 py-1 text-xs font-medium text-amber-900 hover:bg-amber-100"
                >
                  {copied ? 'Copied' : 'Copy Key'}
                </button>
              </div>
              <p className="mt-1.5 text-[11px] text-amber-800">
                {issuedKey.one_time_notice} You will not be able to view this plaintext key again after closing.
              </p>
            </div>
          )}

          {status && (
            <div className="mt-3 grid grid-cols-1 gap-2 text-xs text-slate-600 sm:grid-cols-3">
              <div>
                <span className="font-medium text-slate-700">Employee ID:</span>{' '}
                {status.employee_or_faculty_code || 'Missing (required to generate)'}
              </div>
              <div>
                <span className="font-medium text-slate-700">Issued At:</span>{' '}
                {status.issued_at ? new Date(status.issued_at).toLocaleString() : '—'}
              </div>
              <div>
                <span className="font-medium text-slate-700">Last Verified:</span>{' '}
                {status.last_verified_at ? new Date(status.last_verified_at).toLocaleString() : '—'}
              </div>
            </div>
          )}

          {confirmAction && (
            <div
              data-testid="secret-key-confirm-box"
              className="mt-3 rounded-md border border-amber-200 bg-amber-50 p-3 text-xs text-amber-900"
            >
              <div className="font-semibold">
                {confirmAction === 'regenerate'
                  ? 'Confirm Secret Key Regeneration'
                  : 'Confirm Secret Key Revocation'}
              </div>
              <p className="mt-1 text-amber-800">
                {confirmAction === 'regenerate'
                  ? 'Regenerating will immediately invalidate the previous Secret Key and any active editing sessions.'
                  : 'Revoking will immediately disable public profile verification for this Supervisor.'}
              </p>
              <div className="mt-2 flex gap-2">
                <button
                  type="button"
                  disabled={submitting}
                  onClick={() =>
                    void (confirmAction === 'regenerate' ? handleRegenerate() : handleRevoke())
                  }
                  className={`rounded px-2.5 py-1 text-xs font-semibold text-white ${
                    confirmAction === 'regenerate'
                      ? 'bg-amber-600 hover:bg-amber-700'
                      : 'bg-rose-600 hover:bg-rose-700'
                  } disabled:opacity-50`}
                >
                  {submitting
                    ? 'Processing...'
                    : confirmAction === 'regenerate'
                    ? 'Confirm Regenerate'
                    : 'Confirm Revoke'}
                </button>
                <button
                  type="button"
                  disabled={submitting}
                  onClick={() => setConfirmAction(null)}
                  className="rounded border border-slate-300 bg-white px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-slate-50"
                >
                  Cancel
                </button>
              </div>
            </div>
          )}

          <div className="mt-3 flex flex-wrap gap-2">
            {!status?.is_configured ? (
              <button
                type="button"
                disabled={submitting || !status?.employee_or_faculty_code}
                onClick={() => void handleGenerate()}
                className="rounded-md bg-indigo-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-indigo-700 disabled:cursor-not-allowed disabled:opacity-50"
              >
                {submitting
                  ? 'Generating...'
                  : status?.revoked_at
                  ? 'Generate New Key'
                  : 'Generate Secret Key'}
              </button>
            ) : (
              <>
                <button
                  type="button"
                  disabled={submitting}
                  onClick={() => setConfirmAction('regenerate')}
                  className="rounded-md bg-amber-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-amber-700 disabled:opacity-50"
                >
                  {submitting ? 'Regenerating...' : 'Regenerate'}
                </button>
                <button
                  type="button"
                  disabled={submitting}
                  onClick={() => setConfirmAction('revoke')}
                  className="rounded-md border border-rose-300 bg-white px-3 py-1.5 text-xs font-semibold text-rose-700 hover:bg-rose-50 disabled:opacity-50"
                >
                  {submitting ? 'Revoking...' : 'Revoke'}
                </button>
              </>
            )}
          </div>
        </>
      )}
    </div>
  );
};

interface SupervisorSecretKeyModalProps {
  isOpen: boolean;
  supervisorId: string | null;
  supervisorName: string;
  canManage: boolean;
  onClose: () => void;
}

export const SupervisorSecretKeyModal: React.FC<SupervisorSecretKeyModalProps> = ({
  isOpen,
  supervisorId,
  supervisorName,
  canManage,
  onClose,
}) => {
  if (!isOpen || !supervisorId || !canManage) {
    return null;
  }

  return (
    <Modal
      isOpen={isOpen}
      onClose={onClose}
      title={`Manage Secret Key — ${supervisorName}`}
      className="vyasa-modal--lg"
      footer={
        <Button
          type="button"
          variant="outline"
          size="sm"
          aria-label="Close Secret Key modal"
          onClick={onClose}
        >
          Close
        </Button>
      }
    >
      <div data-testid="supervisor-secret-key-modal">
        <p style={{ margin: '0 0 0.75rem', fontSize: '0.78rem', color: '#475569' }}>
          Manager-only credential governance for direct public profile updates.
        </p>

        <SupervisorProfileKeyPanel
          key={supervisorId}
          supervisorId={supervisorId}
          canManage={canManage}
        />
      </div>
    </Modal>
  );
};
