import React, { useCallback, useState } from 'react';
import { Button, Modal } from '@vyasa/ui';
import { anveshanService } from '../services/anveshanService';
import type { SupervisorFullEditorWorkspace } from '../types/publicRepository';
import { SupervisorFullProfileEditor } from './SupervisorFullProfileEditor';

interface PublicProfileUpdateModalProps {
  idOrSlug: string;
  supervisorName: string;
  isOpen: boolean;
  onClose: () => void;
  onProfileUpdated: () => Promise<void> | void;
}

function extractApiError(err: unknown, fallback: string): { status?: number; message: string } {
  if (typeof err === 'object' && err !== null) {
    const anyErr = err as {
      statusCode?: number;
      message?: string;
      response?: { status?: number; data?: { detail?: unknown; message?: unknown } };
    };
    const status = anyErr.statusCode ?? anyErr.response?.status;
    const detail = anyErr.response?.data?.detail;
    if (typeof detail === 'string') return { status, message: detail };
    if (typeof anyErr.response?.data?.message === 'string') {
      return { status, message: anyErr.response.data.message };
    }
    if (anyErr.message) return { status, message: anyErr.message };
  }
  return { message: fallback };
}

export const PublicProfileUpdateModal: React.FC<PublicProfileUpdateModalProps> = ({
  idOrSlug,
  supervisorName,
  isOpen,
  onClose,
  onProfileUpdated,
}) => {
  const [employeeId, setEmployeeId] = useState('');
  const [secretKey, setSecretKey] = useState('');
  const [showKey, setShowKey] = useState(false);

  const [verifying, setVerifying] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const [csrfToken, setCsrfToken] = useState<string | null>(null);
  const [workspace, setWorkspace] = useState<SupervisorFullEditorWorkspace | null>(null);

  const handleClose = useCallback(async () => {
    if (csrfToken) {
      try {
        await anveshanService.logoutPublicProfileEditorSession(csrfToken);
      } catch {
        // Ignore cleanup errors on close.
      }
    }
    setCsrfToken(null);
    setWorkspace(null);
    setEmployeeId('');
    setSecretKey('');
    setErrorMsg(null);
    onClose();
  }, [csrfToken, onClose]);

  const handleCloseClick = useCallback(() => {
    void handleClose();
  }, [handleClose]);

  const handleVerify = async (e: React.FormEvent) => {
    e.preventDefault();
    setVerifying(true);
    setErrorMsg(null);
    try {
      const res = await anveshanService.verifyPublicSupervisorProfileKey(idOrSlug, {
        employee_id: employeeId.trim(),
        secret_key: secretKey.trim(),
      });
      if (!res.verified) {
        setErrorMsg('Identity verification failed.');
        return;
      }
      const fullWs = await anveshanService.getFullProfileEditorWorkspace(res.csrf_token);
      setCsrfToken(res.csrf_token);
      setWorkspace(fullWs);
      setSecretKey('');
    } catch (err) {
      const parsed = extractApiError(err, 'Invalid Employee ID or Secret Key.');
      if (parsed.status === 429) {
        setErrorMsg(`Too many failed attempts: ${parsed.message}`);
      } else {
        setErrorMsg(parsed.message);
      }
    } finally {
      setVerifying(false);
    }
  };

  return (
    <Modal
      isOpen={isOpen}
      onClose={handleCloseClick}
      title={
        workspace
          ? `Academic & Research Profile Editor — ${workspace.full_name}`
          : `Verify Identity — ${supervisorName}`
      }
      className={workspace ? 'vyasa-modal--xl' : 'vyasa-modal--md'}
      footer={
        <Button
          type="button"
          variant="outline"
          size="sm"
          aria-label="Close profile update modal"
          onClick={handleCloseClick}
          disabled={verifying}
        >
          Close
        </Button>
      }
    >
      <div data-testid="public-profile-update-modal">
        <p style={{ margin: '0 0 0.75rem', fontSize: '0.78rem', color: '#475569' }}>
          {workspace
            ? `Limited editing session active until ${new Date(workspace.session_expires_at).toLocaleTimeString()}.`
            : 'Enter your institutional Employee ID and the 8-character Secret Key issued by your ANVESHAN Research Manager.'}
        </p>

        {errorMsg && (
          <div className="phd-banner-error" role="alert" style={{ marginBottom: '0.75rem' }}>
            {errorMsg}
          </div>
        )}

        {!workspace || !csrfToken ? (
          <form onSubmit={(e) => void handleVerify(e)} style={{ display: 'flex', flexDirection: 'column', gap: '0.85rem' }}>
            <div className="phd-field">
              <label htmlFor="verify-employee-id">Employee ID</label>
              <input
                id="verify-employee-id"
                className="phd-input"
                required
                autoComplete="off"
                placeholder="e.g. EMP-1042"
                value={employeeId}
                onChange={(e) => setEmployeeId(e.target.value)}
                disabled={verifying}
              />
            </div>

            <div className="phd-field">
              <label htmlFor="verify-secret-key">8-Character Secret Key</label>
              <div style={{ display: 'flex', gap: '0.4rem', alignItems: 'center' }}>
                <input
                  id="verify-secret-key"
                  className="phd-input"
                  type={showKey ? 'text' : 'password'}
                  required
                  minLength={8}
                  maxLength={8}
                  autoComplete="off"
                  placeholder="Enter 8-character key"
                  value={secretKey}
                  onChange={(e) => setSecretKey(e.target.value)}
                  disabled={verifying}
                />
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  onClick={() => setShowKey((prev) => !prev)}
                >
                  {showKey ? 'Hide' : 'Show'}
                </Button>
              </div>
            </div>

            <div style={{ display: 'flex', justifyContent: 'flex-end', gap: '0.5rem', marginTop: '0.25rem' }}>
              <Button
                type="button"
                variant="outline"
                size="sm"
                onClick={handleCloseClick}
                disabled={verifying}
              >
                Cancel
              </Button>
              <Button
                type="submit"
                variant="primary"
                size="sm"
                isLoading={verifying}
                disabled={verifying || !employeeId.trim() || secretKey.trim().length !== 8}
              >
                {verifying ? 'Verifying...' : 'Verify & Continue'}
              </Button>
            </div>
          </form>
        ) : (
          <SupervisorFullProfileEditor
            csrfToken={csrfToken}
            initialWorkspace={workspace}
            onSessionExpired={() => {
              setCsrfToken(null);
              setWorkspace(null);
              setErrorMsg('Your editing session has expired or been invalidated. Please verify again.');
            }}
            onWorkspaceUpdated={onProfileUpdated}
          />
        )}
      </div>
    </Modal>
  );
};
