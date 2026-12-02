import React, { useEffect, useState } from 'react';
import {
  AppIcon,
  Badge,
  Button,
  Card,
  EmptyState,
  Input,
  LoadingState,
  Modal,
  formatDateTimeIST,
} from '@vyasa/ui';
import { AdminLayout } from '../../components/AdminLayout';
import { vcAdminService } from '../../services/vcAdminService';
import {
  CreateVcAccountPayload,
  ResetVcCredentialsPayload,
  VcAccount,
  VcAccountSummary,
} from '../../types/vc';

export const VcAccountManagementPage: React.FC = () => {
  const [accounts, setAccounts] = useState<VcAccount[]>([]);
  const [summary, setSummary] = useState<VcAccountSummary>({ total: 0, active: 0, disabled: 0 });
  const [loading, setLoading] = useState(true);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [bannerMsg, setBannerMsg] = useState<string | null>(null);

  // Create VC Modal
  const [isCreateOpen, setIsCreateOpen] = useState(false);
  const [creating, setCreating] = useState(false);
  const [createError, setCreateError] = useState<string | null>(null);
  const [autoGenerateCreatePwd, setAutoGenerateCreatePwd] = useState(true);
  const [createForm, setCreateForm] = useState<CreateVcAccountPayload>({
    full_name: '',
    email: '',
    login_id: '',
    phone: '',
    initial_password: '',
    require_password_change: false,
  });

  // Disable / Reactivate Modal
  const [statusTarget, setStatusTarget] = useState<VcAccount | null>(null);
  const [statusReason, setStatusReason] = useState('');
  const [updatingStatus, setUpdatingStatus] = useState(false);
  const [statusError, setStatusError] = useState<string | null>(null);

  // Reset Credentials Modal
  const [resetTarget, setResetTarget] = useState<VcAccount | null>(null);
  const [resetting, setResetting] = useState(false);
  const [resetError, setResetError] = useState<string | null>(null);
  const [autoGenerateResetPwd, setAutoGenerateResetPwd] = useState(true);
  const [resetForm, setResetForm] = useState<ResetVcCredentialsPayload>({
    new_password: '',
    new_login_id: '',
    require_password_change: false,
    reason: '',
  });

  // One-Time Generated Credential Reveal Modal
  const [credentialReveal, setCredentialReveal] = useState<{
    title: string;
    account: VcAccount;
    temporaryPassword: string;
    sessionsInvalidated: boolean;
  } | null>(null);
  const [copiedSecret, setCopiedSecret] = useState(false);

  useEffect(() => {
    return () => {
      setCredentialReveal(null);
      setCopiedSecret(false);
    };
  }, []);

  const fetchAccounts = async () => {
    try {
      setLoading(true);
      setErrorMsg(null);
      const res = await vcAdminService.listAccounts();
      setAccounts(res.accounts || []);
      setSummary(res.summary || { total: 0, active: 0, disabled: 0 });
    } catch (err: unknown) {
      setErrorMsg(err instanceof Error ? err.message : 'Failed to load Vice Chancellor accounts.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchAccounts();
  }, []);

  const openCreateModal = () => {
    setCreateForm({
      full_name: '',
      email: '',
      login_id: '',
      phone: '',
      initial_password: '',
      require_password_change: false,
    });
    setAutoGenerateCreatePwd(true);
    setCreateError(null);
    setIsCreateOpen(true);
  };

  const handleCreateSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setCreateError(null);

    if (!createForm.full_name.trim() || !createForm.email.trim() || !createForm.login_id.trim()) {
      setCreateError('Full name, official email, and unique Login ID are required.');
      return;
    }
    if (!autoGenerateCreatePwd && (!createForm.initial_password || createForm.initial_password.length < 8)) {
      setCreateError('Initial password must be at least 8 characters with uppercase, lowercase, and numeric characters.');
      return;
    }

    try {
      setCreating(true);
      const payload: CreateVcAccountPayload = {
        full_name: createForm.full_name.trim(),
        email: createForm.email.trim().toLowerCase(),
        login_id: createForm.login_id.trim(),
        phone: createForm.phone?.trim() || undefined,
        initial_password: autoGenerateCreatePwd ? undefined : createForm.initial_password,
        require_password_change: Boolean(createForm.require_password_change),
      };
      const result = await vcAdminService.createAccount(payload);
      setIsCreateOpen(false);
      await fetchAccounts();

      if (result.generated_temporary_password) {
        setCopiedSecret(false);
        setCredentialReveal({
          title: 'Vice Chancellor Account Provisioned',
          account: result.account,
          temporaryPassword: result.generated_temporary_password,
          sessionsInvalidated: false,
        });
      }
      setBannerMsg(`Vice Chancellor account "${result.account.login_id}" created successfully.`);
    } catch (err: unknown) {
      setCreateError(err instanceof Error ? err.message : 'Failed to create Vice Chancellor account.');
    } finally {
      setCreating(false);
    }
  };

  const handleStatusConfirm = async () => {
    if (!statusTarget) return;
    setStatusError(null);
    try {
      setUpdatingStatus(true);
      if (statusTarget.is_active) {
        const updated = await vcAdminService.disableAccount(statusTarget.id, statusReason);
        setBannerMsg(
          `Account "${updated.login_id || updated.email}" has been disabled and all active sessions were invalidated.`
        );
      } else {
        const updated = await vcAdminService.reactivateAccount(statusTarget.id, statusReason);
        setBannerMsg(`Account "${updated.login_id || updated.email}" has been reactivated.`);
      }
      setStatusTarget(null);
      setStatusReason('');
      await fetchAccounts();
    } catch (err: unknown) {
      setStatusError(err instanceof Error ? err.message : 'Failed to update account status.');
    } finally {
      setUpdatingStatus(false);
    }
  };

  const openResetModal = (acc: VcAccount) => {
    setResetTarget(acc);
    setAutoGenerateResetPwd(true);
    setResetForm({
      new_password: '',
      new_login_id: acc.login_id || '',
      require_password_change: false,
      reason: '',
    });
    setResetError(null);
  };

  const handleResetSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!resetTarget) return;
    setResetError(null);

    if (!autoGenerateResetPwd && (!resetForm.new_password || resetForm.new_password.length < 8)) {
      setResetError('New password must be at least 8 characters with uppercase, lowercase, and numeric characters.');
      return;
    }

    try {
      setResetting(true);
      const trimmedNewLoginId = resetForm.new_login_id?.trim();
      const payload: ResetVcCredentialsPayload = {
        new_password: autoGenerateResetPwd ? undefined : resetForm.new_password,
        new_login_id:
          trimmedNewLoginId && trimmedNewLoginId !== (resetTarget.login_id || '')
            ? trimmedNewLoginId
            : undefined,
        require_password_change: Boolean(resetForm.require_password_change),
        reason: resetForm.reason?.trim() || undefined,
      };
      const result = await vcAdminService.resetCredentials(resetTarget.id, payload);
      setResetTarget(null);
      await fetchAccounts();

      if (result.generated_temporary_password) {
        setCopiedSecret(false);
        setCredentialReveal({
          title: 'Vice Chancellor Credentials Reset',
          account: result.account,
          temporaryPassword: result.generated_temporary_password,
          sessionsInvalidated: result.sessions_invalidated,
        });
      }
      setBannerMsg(
        `Credentials reset for "${result.account.login_id || result.account.email}". All prior sessions have been invalidated.`
      );
    } catch (err: unknown) {
      setResetError(err instanceof Error ? err.message : 'Failed to reset VC credentials.');
    } finally {
      setResetting(false);
    }
  };

  const handleCopySecret = async (text: string) => {
    try {
      await navigator.clipboard.writeText(text);
      setCopiedSecret(true);
    } catch {
      setCopiedSecret(false);
    }
  };

  if (loading) {
    return (
      <AdminLayout activeTab="vc-accounts">
        <LoadingState message="Loading Vice Chancellor Account Governance..." />
      </AdminLayout>
    );
  }

  return (
    <AdminLayout activeTab="vc-accounts">
      <div style={{ display: 'flex', flexDirection: 'column', gap: '24px' }}>
        {/* Header Bar */}
        <div
          style={{
            display: 'flex',
            justifyContent: 'space-between',
            alignItems: 'flex-start',
            flexWrap: 'wrap',
            gap: '16px',
          }}
        >
          <div>
            <div
              style={{
                fontSize: '11px',
                fontWeight: 700,
                letterSpacing: '0.08em',
                textTransform: 'uppercase',
                color: 'var(--vyasa-gold, #b2811a)',
                marginBottom: '4px',
              }}
            >
              Super Admin Exclusive • Supreme Executive Identity
            </div>
            <h1
              style={{
                margin: 0,
                fontSize: '22px',
                fontWeight: 700,
                color: 'var(--vyasa-primary, #0f2b48)',
                fontFamily: 'var(--vyasa-font-scholarly, serif)',
              }}
            >
              VC Account Governance
            </h1>
            <p style={{ margin: '4px 0 0', fontSize: '13.5px', color: 'var(--vyasa-text-muted, #64748b)' }}>
              Provision, suspend, reactivate, and reset Vice Chancellor Login ID credentials. VC accounts authenticate without TOTP and remain isolated from Dean case routing.
            </p>
          </div>

          <Button
            variant="primary"
            size="md"
            leftIcon={<AppIcon name="user" size={16} />}
            onClick={openCreateModal}
          >
            Create VC Account
          </Button>
        </div>

        {/* Feedback Banners */}
        {bannerMsg && (
          <div
            role="status"
            style={{
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'space-between',
              gap: '12px',
              padding: '12px 16px',
              borderRadius: '8px',
              backgroundColor: '#f0fdf4',
              border: '1px solid #bbf7d0',
              color: '#166534',
              fontSize: '13.5px',
            }}
          >
            <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
              <AppIcon name="check-circle" size={16} color="#15803d" />
              <span>{bannerMsg}</span>
            </div>
            <button
              type="button"
              onClick={() => setBannerMsg(null)}
              style={{
                background: 'none',
                border: 'none',
                color: '#166534',
                cursor: 'pointer',
                fontWeight: 600,
              }}
            >
              Dismiss
            </button>
          </div>
        )}

        {errorMsg && (
          <div
            role="alert"
            style={{
              display: 'flex',
              alignItems: 'center',
              gap: '8px',
              padding: '12px 16px',
              borderRadius: '8px',
              backgroundColor: '#fef2f2',
              border: '1px solid #fecaca',
              color: '#b91c1c',
              fontSize: '13.5px',
            }}
          >
            <AppIcon name="alert-circle" size={16} color="#b91c1c" />
            <span>{errorMsg}</span>
          </div>
        )}

        {/* KPI Summary Strip */}
        <div
          style={{
            display: 'grid',
            gridTemplateColumns: 'repeat(auto-fit, minmax(200px, 1fr))',
            gap: '16px',
          }}
        >
          <Card>
            <div style={{ fontSize: '12px', color: 'var(--vyasa-text-muted, #64748b)', fontWeight: 600 }}>
              Total VC Accounts
            </div>
            <div style={{ fontSize: '26px', fontWeight: 700, color: 'var(--vyasa-primary, #0f2b48)', marginTop: '4px' }}>
              {summary.total}
            </div>
          </Card>
          <Card>
            <div style={{ fontSize: '12px', color: 'var(--vyasa-text-muted, #64748b)', fontWeight: 600 }}>
              Active Accounts
            </div>
            <div style={{ fontSize: '26px', fontWeight: 700, color: 'var(--vyasa-success, #15803d)', marginTop: '4px' }}>
              {summary.active}
            </div>
          </Card>
          <Card>
            <div style={{ fontSize: '12px', color: 'var(--vyasa-text-muted, #64748b)', fontWeight: 600 }}>
              Disabled Accounts
            </div>
            <div style={{ fontSize: '26px', fontWeight: 700, color: 'var(--vyasa-danger, #b91c1c)', marginTop: '4px' }}>
              {summary.disabled}
            </div>
          </Card>
          <Card>
            <div style={{ fontSize: '12px', color: 'var(--vyasa-text-muted, #64748b)', fontWeight: 600 }}>
              Authentication Policy
            </div>
            <div style={{ marginTop: '8px', display: 'flex', gap: '6px', flexWrap: 'wrap' }}>
              <Badge variant="gold">Login ID + Password</Badge>
              <Badge variant="teal">No TOTP</Badge>
            </div>
          </Card>
        </div>

        {/* VC Account Directory */}
        <Card
          title="Vice Chancellor Account Directory"
          subtitle="All executive actions are logged to the immutable governance audit trail"
          headerAction={
            <Button variant="outline" size="sm" onClick={fetchAccounts}>
              Refresh
            </Button>
          }
        >
          {accounts.length === 0 ? (
            <EmptyState
              title="No Vice Chancellor Accounts Provisioned"
              description="Create the Vice Chancellor executive account using the button above. Public self-registration is strictly disabled."
              action={
                <Button variant="primary" size="sm" onClick={openCreateModal}>
                  Create VC Account
                </Button>
              }
            />
          ) : (
            <div className="vyasa-table-responsive">
              <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: '13.5px' }}>
                <thead>
                  <tr
                    style={{
                      textAlign: 'left',
                      borderBottom: '1px solid var(--vyasa-border, #e3dcd1)',
                      color: 'var(--vyasa-text-muted, #64748b)',
                      fontSize: '12px',
                      textTransform: 'uppercase',
                      letterSpacing: '0.04em',
                    }}
                  >
                    <th style={{ padding: '10px 12px' }}>Vice Chancellor</th>
                    <th style={{ padding: '10px 12px' }}>Login ID</th>
                    <th style={{ padding: '10px 12px' }}>Official Email</th>
                    <th style={{ padding: '10px 12px' }}>Status</th>
                    <th style={{ padding: '10px 12px' }}>Session</th>
                    <th style={{ padding: '10px 12px' }}>Created (IST)</th>
                    <th style={{ padding: '10px 12px', textAlign: 'right' }}>Governance Actions</th>
                  </tr>
                </thead>
                <tbody>
                  {accounts.map((acc) => (
                    <tr
                      key={acc.id}
                      style={{
                        borderBottom: '1px solid var(--vyasa-border, #e3dcd1)',
                        backgroundColor: acc.is_active ? '#ffffff' : '#fef2f2',
                      }}
                    >
                      <td style={{ padding: '12px' }}>
                        <div style={{ fontWeight: 600, color: 'var(--vyasa-primary, #0f2b48)' }}>
                          {acc.full_name}
                        </div>
                        {acc.phone && (
                          <div style={{ fontSize: '12px', color: 'var(--vyasa-text-muted, #64748b)' }}>
                            {acc.phone}
                          </div>
                        )}
                      </td>
                      <td style={{ padding: '12px' }}>
                        <code
                          style={{
                            fontFamily: 'var(--vyasa-font-mono, monospace)',
                            backgroundColor: 'var(--vyasa-primary-surface, #eff5fa)',
                            color: 'var(--vyasa-primary, #0f2b48)',
                            padding: '3px 8px',
                            borderRadius: '4px',
                            fontSize: '12.5px',
                            fontWeight: 600,
                          }}
                        >
                          {acc.login_id || '—'}
                        </code>
                      </td>
                      <td style={{ padding: '12px', color: 'var(--vyasa-text, #19202a)' }}>
                        {acc.email}
                      </td>
                      <td style={{ padding: '12px' }}>
                        <div style={{ display: 'flex', flexDirection: 'column', gap: '4px', alignItems: 'flex-start' }}>
                          <Badge variant={acc.is_active ? 'teal' : 'danger'}>
                            {acc.is_active ? 'Active' : 'Disabled'}
                          </Badge>
                          {acc.must_change_password && (
                            <Badge variant="saffron">Password Change Pending</Badge>
                          )}
                          {!acc.is_active && acc.suspension_reason && (
                            <span style={{ fontSize: '11.5px', color: '#991b1b' }}>
                              Reason: {acc.suspension_reason}
                            </span>
                          )}
                        </div>
                      </td>
                      <td style={{ padding: '12px' }}>
                        <span style={{ fontSize: '12.5px', color: 'var(--vyasa-text-muted, #64748b)' }}>
                          v{acc.token_version}
                        </span>
                      </td>
                      <td style={{ padding: '12px', fontSize: '12.5px', color: 'var(--vyasa-text-muted, #64748b)' }}>
                        {formatDateTimeIST(acc.created_at)}
                      </td>
                      <td style={{ padding: '12px', textAlign: 'right' }}>
                        <div style={{ display: 'inline-flex', gap: '8px', flexWrap: 'wrap', justifyContent: 'flex-end' }}>
                          <Button
                            variant="outline"
                            size="sm"
                            onClick={() => openResetModal(acc)}
                          >
                            Reset Credentials
                          </Button>
                          {acc.is_active ? (
                            <Button
                              variant="outline"
                              size="sm"
                              onClick={() => {
                                setStatusTarget(acc);
                                setStatusReason('');
                                setStatusError(null);
                              }}
                              style={{ color: '#b91c1c', borderColor: '#fca5a5' }}
                            >
                              Disable
                            </Button>
                          ) : (
                            <Button
                              variant="primary"
                              size="sm"
                              onClick={() => {
                                setStatusTarget(acc);
                                setStatusReason('');
                                setStatusError(null);
                              }}
                            >
                              Reactivate
                            </Button>
                          )}
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </Card>
      </div>

      {/* Create VC Account Modal */}
      <Modal
        isOpen={isCreateOpen}
        onClose={() => !creating && setIsCreateOpen(false)}
        title="Create Vice Chancellor Account"
        footer={
          <div style={{ display: 'flex', justifyContent: 'flex-end', gap: '10px' }}>
            <Button variant="outline" onClick={() => setIsCreateOpen(false)} disabled={creating}>
              Cancel
            </Button>
            <Button variant="primary" onClick={handleCreateSubmit} isLoading={creating} disabled={creating}>
              {creating ? 'Provisioning...' : 'Create VC Account'}
            </Button>
          </div>
        }
      >
        <form onSubmit={handleCreateSubmit} style={{ display: 'flex', flexDirection: 'column', gap: '14px' }}>
          {createError && (
            <div
              role="alert"
              style={{
                padding: '10px 12px',
                borderRadius: '6px',
                backgroundColor: '#fef2f2',
                border: '1px solid #fecaca',
                color: '#b91c1c',
                fontSize: '13px',
              }}
            >
              {createError}
            </div>
          )}

          <Input
            id="vc-full-name"
            label="Full Name"
            placeholder="e.g. Prof. Vinay Kumar Pathak"
            value={createForm.full_name}
            onChange={(e) => setCreateForm((p) => ({ ...p, full_name: e.target.value }))}
            required
          />

          <Input
            id="vc-official-email"
            label="Official Email"
            type="email"
            placeholder="e.g. vc@csjmu.ac.in"
            value={createForm.email}
            onChange={(e) => setCreateForm((p) => ({ ...p, email: e.target.value }))}
            required
          />

          <Input
            id="vc-login-id"
            label="Unique Login ID"
            placeholder="e.g. VC-CSJMU-01"
            value={createForm.login_id}
            onChange={(e) => setCreateForm((p) => ({ ...p, login_id: e.target.value }))}
            required
          />

          <Input
            id="vc-phone"
            label="Contact Phone (Optional)"
            placeholder="e.g. +91-512-2581280"
            value={createForm.phone || ''}
            onChange={(e) => setCreateForm((p) => ({ ...p, phone: e.target.value }))}
          />

          <label style={{ display: 'flex', alignItems: 'center', gap: '8px', fontSize: '13px', cursor: 'pointer' }}>
            <input
              type="checkbox"
              checked={autoGenerateCreatePwd}
              onChange={(e) => setAutoGenerateCreatePwd(e.target.checked)}
            />
            <span>Auto-generate a secure 16-character temporary password</span>
          </label>

          {!autoGenerateCreatePwd && (
            <Input
              id="vc-initial-password"
              label="Initial Password"
              type="password"
              placeholder="Minimum 8 chars (upper, lower, number)"
              value={createForm.initial_password || ''}
              onChange={(e) => setCreateForm((p) => ({ ...p, initial_password: e.target.value }))}
              required
            />
          )}

          <label style={{ display: 'flex', alignItems: 'center', gap: '8px', fontSize: '13px', cursor: 'pointer' }}>
            <input
              type="checkbox"
              checked={Boolean(createForm.require_password_change)}
              onChange={(e) =>
                setCreateForm((p) => ({ ...p, require_password_change: e.target.checked }))
              }
            />
            <span>Require password change on first login</span>
          </label>
        </form>
      </Modal>

      {/* Disable / Reactivate Confirmation Modal */}
      <Modal
        isOpen={Boolean(statusTarget)}
        onClose={() => !updatingStatus && setStatusTarget(null)}
        title={statusTarget?.is_active ? 'Disable Vice Chancellor Account' : 'Reactivate Vice Chancellor Account'}
        footer={
          <div style={{ display: 'flex', justifyContent: 'flex-end', gap: '10px' }}>
            <Button variant="outline" onClick={() => setStatusTarget(null)} disabled={updatingStatus}>
              Cancel
            </Button>
            <Button
              variant="primary"
              onClick={handleStatusConfirm}
              isLoading={updatingStatus}
              disabled={updatingStatus}
              style={statusTarget?.is_active ? { backgroundColor: '#b91c1c', borderColor: '#b91c1c' } : undefined}
            >
              {statusTarget?.is_active ? 'Confirm Disable' : 'Confirm Reactivate'}
            </Button>
          </div>
        }
      >
        <div style={{ display: 'flex', flexDirection: 'column', gap: '14px' }}>
          {statusError && (
            <div
              role="alert"
              style={{
                padding: '10px 12px',
                borderRadius: '6px',
                backgroundColor: '#fef2f2',
                border: '1px solid #fecaca',
                color: '#b91c1c',
                fontSize: '13px',
              }}
            >
              {statusError}
            </div>
          )}

          <p style={{ margin: 0, fontSize: '13.5px', lineHeight: 1.5 }}>
            {statusTarget?.is_active
              ? `Disabling "${statusTarget?.full_name}" (${statusTarget?.login_id || statusTarget?.email}) will immediately block sign-in and invalidate all active JWT sessions by incrementing token_version.`
              : `Reactivating "${statusTarget?.full_name}" (${statusTarget?.login_id || statusTarget?.email}) will restore login access using existing credentials.`}
          </p>

          <Input
            id="vc-status-reason"
            label="Administrative Reason (Optional)"
            placeholder="Record reason for governance audit log"
            value={statusReason}
            onChange={(e) => setStatusReason(e.target.value)}
          />
        </div>
      </Modal>

      {/* Reset Credentials Modal */}
      <Modal
        isOpen={Boolean(resetTarget)}
        onClose={() => !resetting && setResetTarget(null)}
        title="Reset Vice Chancellor Credentials"
        footer={
          <div style={{ display: 'flex', justifyContent: 'flex-end', gap: '10px' }}>
            <Button variant="outline" onClick={() => setResetTarget(null)} disabled={resetting}>
              Cancel
            </Button>
            <Button variant="primary" onClick={handleResetSubmit} isLoading={resetting} disabled={resetting}>
              {resetting ? 'Resetting...' : 'Reset Credentials & Revoke Sessions'}
            </Button>
          </div>
        }
      >
        <form onSubmit={handleResetSubmit} style={{ display: 'flex', flexDirection: 'column', gap: '14px' }}>
          {resetError && (
            <div
              role="alert"
              style={{
                padding: '10px 12px',
                borderRadius: '6px',
                backgroundColor: '#fef2f2',
                border: '1px solid #fecaca',
                color: '#b91c1c',
                fontSize: '13px',
              }}
            >
              {resetError}
            </div>
          )}

          <div
            style={{
              padding: '10px 12px',
              borderRadius: '6px',
              backgroundColor: '#fffbeb',
              border: '1px solid #fde68a',
              color: '#92400e',
              fontSize: '12.5px',
            }}
          >
            Resetting credentials increments <strong>token_version</strong> and immediately invalidates all active sessions for{' '}
            <strong>{resetTarget?.full_name}</strong>.
          </div>

          <Input
            id="vc-reset-login-id"
            label="Login ID (Leave unchanged or enter new Login ID)"
            value={resetForm.new_login_id || ''}
            onChange={(e) => setResetForm((p) => ({ ...p, new_login_id: e.target.value }))}
          />

          <label style={{ display: 'flex', alignItems: 'center', gap: '8px', fontSize: '13px', cursor: 'pointer' }}>
            <input
              type="checkbox"
              checked={autoGenerateResetPwd}
              onChange={(e) => setAutoGenerateResetPwd(e.target.checked)}
            />
            <span>Auto-generate a new 16-character temporary password</span>
          </label>

          {!autoGenerateResetPwd && (
            <Input
              id="vc-reset-password"
              label="New Password"
              type="password"
              placeholder="Minimum 8 chars (upper, lower, number)"
              value={resetForm.new_password || ''}
              onChange={(e) => setResetForm((p) => ({ ...p, new_password: e.target.value }))}
              required
            />
          )}

          <label style={{ display: 'flex', alignItems: 'center', gap: '8px', fontSize: '13px', cursor: 'pointer' }}>
            <input
              type="checkbox"
              checked={Boolean(resetForm.require_password_change)}
              onChange={(e) =>
                setResetForm((p) => ({ ...p, require_password_change: e.target.checked }))
              }
            />
            <span>Require password change on next login</span>
          </label>

          <Input
            id="vc-reset-reason"
            label="Audit Reason (Optional)"
            placeholder="e.g. Scheduled credential rotation"
            value={resetForm.reason || ''}
            onChange={(e) => setResetForm((p) => ({ ...p, reason: e.target.value }))}
          />
        </form>
      </Modal>

      {/* One-Time Temporary Credential Display Modal */}
      <Modal
        isOpen={Boolean(credentialReveal)}
        onClose={() => setCredentialReveal(null)}
        title={credentialReveal?.title || 'VC Credential Provisioned'}
        footer={
          <div style={{ display: 'flex', justifyContent: 'flex-end' }}>
            <Button variant="primary" onClick={() => setCredentialReveal(null)}>
              I Have Recorded This Credential
            </Button>
          </div>
        }
      >
        {credentialReveal && (
          <div style={{ display: 'flex', flexDirection: 'column', gap: '14px' }}>
            <div
              style={{
                padding: '12px',
                borderRadius: '6px',
                backgroundColor: '#fffbeb',
                border: '1px solid #fde68a',
                color: '#92400e',
                fontSize: '13px',
              }}
            >
              <strong>One-Time Security Notice:</strong> Store or securely deliver this password now. It is hashed immediately and will never be shown again.
            </div>

            <div style={{ fontSize: '13.5px', display: 'flex', flexDirection: 'column', gap: '6px' }}>
              <div>
                <strong>Account:</strong> {credentialReveal.account.full_name}
              </div>
              <div>
                <strong>Login ID:</strong>{' '}
                <code>{credentialReveal.account.login_id}</code>
              </div>
              <div>
                <strong>Official Email:</strong> {credentialReveal.account.email}
              </div>
              {credentialReveal.sessionsInvalidated && (
                <div style={{ color: '#0d766e', fontWeight: 600 }}>
                  All previous active sessions have been invalidated.
                </div>
              )}
            </div>

            <div
              style={{
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'space-between',
                gap: '10px',
                padding: '12px',
                borderRadius: '6px',
                backgroundColor: '#f8fafc',
                border: '1px solid #cbd5e1',
              }}
            >
              <code
                style={{
                  fontFamily: 'var(--vyasa-font-mono, monospace)',
                  fontSize: '15px',
                  fontWeight: 700,
                  letterSpacing: '0.04em',
                  color: '#0f2b48',
                }}
              >
                {credentialReveal.temporaryPassword}
              </code>
              <Button
                variant="outline"
                size="sm"
                onClick={() => handleCopySecret(credentialReveal.temporaryPassword)}
              >
                {copiedSecret ? 'Copied' : 'Copy'}
              </Button>
            </div>
          </div>
        )}
      </Modal>
    </AdminLayout>
  );
};
