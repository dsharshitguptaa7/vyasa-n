import React, { useCallback, useEffect, useState } from 'react';
import { Badge, Button, Card, EmptyState, TableCard } from '@vyasa/ui';
import { anveshanService } from '../services/anveshanService';
import { ScholarScopusDetail } from '../types/scopus';
import { formatScholarDate } from '../pages/AnveshanResearchScholarsPage';
import { ScopusLinkModal } from './ScopusLinkModal';
import { ConfirmDialog } from './ConfirmDialog';

interface ScholarScopusSectionProps {
  scholarId: string;
  scholarName: string;
  canManage: boolean;
}

export const ScholarScopusSection: React.FC<ScholarScopusSectionProps> = ({
  scholarId,
  scholarName,
  canManage,
}) => {
  const [scopus, setScopus] = useState<ScholarScopusDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [busyAction, setBusyAction] = useState<string | null>(null);
  const [errMsg, setErrMsg] = useState<string | null>(null);
  const [okMsg, setOkMsg] = useState<string | null>(null);
  const [linkModalOpen, setLinkModalOpen] = useState(false);
  const [confirmUnlinkOpen, setConfirmUnlinkOpen] = useState(false);

  const loadScopus = useCallback(async () => {
    setLoading(true);
    setErrMsg(null);
    try {
      const res = await anveshanService.getScholarScopus(scholarId);
      setScopus(res);
    } catch (err: any) {
      setErrMsg(err?.response?.data?.message || err?.message || 'Unable to load Scopus profile.');
    } finally {
      setLoading(false);
    }
  }, [scholarId]);

  useEffect(() => {
    void loadScopus();
  }, [loadScopus]);

  const handleVerifyDecision = async (approve: boolean) => {
    setBusyAction(approve ? 'verify' : 'reject');
    setErrMsg(null);
    setOkMsg(null);
    try {
      const updated = await anveshanService.verifyScholarScopus(scholarId, {
        approve,
        is_public_enabled: true,
        notes: approve ? 'Verified by Research Manager' : 'Rejected after profile review',
      });
      setScopus(updated);
      setOkMsg(approve ? 'Scopus Author ID verified.' : 'Pending Scopus submission rejected.');
    } catch (err: any) {
      setErrMsg(err?.response?.data?.message || err?.message || 'Verification action failed.');
    } finally {
      setBusyAction(null);
    }
  };

  const handleManualSync = async () => {
    setBusyAction('sync');
    setErrMsg(null);
    setOkMsg(null);
    try {
      const updated = await anveshanService.syncScholarScopus(scholarId);
      setScopus(updated);
      setOkMsg('Scopus publications and metrics refresh completed.');
    } catch (err: any) {
      setErrMsg(err?.response?.data?.message || err?.message || 'Unable to refresh Scopus data.');
    } finally {
      setBusyAction(null);
    }
  };

  const handleUnlink = async () => {
    setBusyAction('unlink');
    setErrMsg(null);
    setOkMsg(null);
    try {
      const updated = await anveshanService.unlinkScholarScopus(scholarId, 'Unlinked by Research Manager');
      setScopus(updated);
      setOkMsg('Scopus Author ID unlinked. Historical records were preserved.');
      setConfirmUnlinkOpen(false);
    } catch (err: any) {
      setErrMsg(err?.response?.data?.message || err?.message || 'Unable to unlink Scopus ID.');
    } finally {
      setBusyAction(null);
    }
  };

  const pendingId = scopus?.pending_review_scopus_id || (
    scopus?.verification_status !== 'VERIFIED' ? scopus?.candidate_submitted_scopus_id : null
  );

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '1.25rem' }}>
      <Card
        title="Scopus Research Output & Metrics"
        subtitle="Verified external bibliometric data sourced from Elsevier Scopus (distinct from institutional records)"
        headerAction={
          <div style={{ display: 'flex', gap: '0.5rem', flexWrap: 'wrap', alignItems: 'center' }}>
            {scopus && (
              <Badge
                variant={
                  scopus.verification_status === 'VERIFIED'
                    ? 'success'
                    : scopus.verification_status === 'PENDING_VERIFICATION'
                    ? 'warning'
                    : 'neutral'
                }
                size="sm"
              >
                {scopus.verification_status.replace(/_/g, ' ')}
              </Badge>
            )}
            {canManage && (
              <>
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  onClick={() => setLinkModalOpen(true)}
                  disabled={busyAction !== null}
                >
                  {scopus?.verified_scopus_id ? 'Reassign Scopus ID' : 'Link / Assign Scopus ID'}
                </Button>
                {scopus?.verification_status === 'VERIFIED' && (
                  <>
                    <Button
                      type="button"
                      variant="primary"
                      size="sm"
                      onClick={handleManualSync}
                      disabled={busyAction !== null}
                    >
                      {busyAction === 'sync' ? 'Syncing...' : 'Refresh Scopus Data'}
                    </Button>
                    <Button
                      type="button"
                      variant="outline"
                      size="sm"
                      onClick={() => setConfirmUnlinkOpen(true)}
                      disabled={busyAction !== null}
                    >
                      Unlink
                    </Button>
                  </>
                )}
              </>
            )}
          </div>
        }
      >
        {errMsg && <div className="phd-banner-error" role="alert" style={{ marginBottom: '0.75rem' }}>{errMsg}</div>}
        {okMsg && <div className="phd-banner-info" style={{ marginBottom: '0.75rem' }}>{okMsg}</div>}

        {loading ? (
          <div style={{ padding: '1rem', color: '#64748b' }}>Loading Scopus integration profile...</div>
        ) : !scopus || (scopus.verification_status === 'UNLINKED' && !pendingId && scopus.link_history.length === 0) ? (
          <EmptyState
            title="No Scopus Author ID linked"
            description="Assign or verify this scholar's Scopus Author ID to synchronize publications and research metrics."
          />
        ) : (
          <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
            {pendingId && (
              <div
                style={{
                  padding: '0.85rem 1rem',
                  borderRadius: '8px',
                  background: '#fffbeb',
                  border: '1px solid #f59e0b',
                  display: 'flex',
                  justifyContent: 'space-between',
                  alignItems: 'center',
                  flexWrap: 'wrap',
                  gap: '0.75rem',
                }}
              >
                <div>
                  <strong>Pending Review Scopus Author ID: {pendingId}</strong>
                  <div style={{ fontSize: '0.84rem', color: '#78350f' }}>
                    {scopus.scopus_author_name
                      ? `Scopus Match: ${scopus.scopus_author_name}${
                          scopus.scopus_affiliation_name ? ` (${scopus.scopus_affiliation_name})` : ''
                        }`
                      : 'Awaiting Research Manager verification before public profile display.'}
                  </div>
                  {scopus.possible_mismatch_warning && (
                    <div style={{ fontSize: '0.82rem', color: '#b91c1c', marginTop: '0.25rem' }}>
                      {scopus.possible_mismatch_warning}
                    </div>
                  )}
                </div>
                {canManage && (
                  <div style={{ display: 'flex', gap: '0.5rem' }}>
                    <Button
                      type="button"
                      variant="primary"
                      size="sm"
                      disabled={busyAction !== null}
                      onClick={() => handleVerifyDecision(true)}
                    >
                      {busyAction === 'verify' ? 'Verifying...' : 'Approve & Verify'}
                    </Button>
                    <Button
                      type="button"
                      variant="outline"
                      size="sm"
                      disabled={busyAction !== null}
                      onClick={() => handleVerifyDecision(false)}
                    >
                      Reject
                    </Button>
                  </div>
                )}
              </div>
            )}

            {scopus.last_sync_error && (
              <div className="phd-banner-error">
                Last sync warning ({scopus.sync_status}): {scopus.last_sync_error}. Last verified data preserved.
              </div>
            )}

            {scopus.last_entitlement_note && (
              <div
                role="note"
                style={{
                  padding: '0.65rem 0.85rem',
                  borderRadius: '6px',
                  background: '#f8fafc',
                  border: '1px solid #e2e8f0',
                  fontSize: '0.84rem',
                  color: '#334155',
                }}
              >
                Entitlement Note: {scopus.last_entitlement_note}
              </div>
            )}

            <dl className="phd-meta-dl">
              <div>
                <dt>Verified Scopus Author ID</dt>
                <dd>
                  {scopus.verified_scopus_id ? (
                    scopus.scopus_profile_url ? (
                      <a href={scopus.scopus_profile_url} target="_blank" rel="noreferrer">
                        {scopus.verified_scopus_id}
                      </a>
                    ) : (
                      scopus.verified_scopus_id
                    )
                  ) : (
                    'Not yet verified'
                  )}
                </dd>
              </div>
              <div>
                <dt>Scopus Matched Name &amp; Affiliation</dt>
                <dd>
                  {scopus.scopus_author_name || '—'}
                  {scopus.scopus_affiliation_name ? ` • ${scopus.scopus_affiliation_name}` : ''}
                </dd>
              </div>
              <div>
                <dt>Total Publications</dt>
                <dd>{scopus.total_publications ?? '—'}</dd>
              </div>
              <div>
                <dt>Total Citations</dt>
                <dd>{scopus.total_citations ?? '—'}</dd>
              </div>
              <div>
                <dt>H-Index</dt>
                <dd>
                  {scopus.h_index !== null && scopus.h_index !== undefined
                    ? scopus.h_index
                    : scopus.metrics_entitlement_status === 'ENTITLEMENT_RESTRICTED'
                    ? 'Restricted under current API key entitlement'
                    : '—'}
                </dd>
              </div>
              <div>
                <dt>Last Successful Sync</dt>
                <dd>
                  {formatScholarDate(scopus.last_successful_sync_at)}
                  {scopus.sync_status ? ` (${scopus.sync_status})` : ''}
                </dd>
              </div>
              <div>
                <dt>Public Profile Visibility</dt>
                <dd>{scopus.is_public_visible ? 'Visible on Public SHODHSETU Profile' : 'Internal Only (Unverified or Disabled)'}</dd>
              </div>
              <div>
                <dt>Attribution</dt>
                <dd>{scopus.attribution}</dd>
              </div>
            </dl>

            {scopus.yearly_trends.length > 0 && (
              <div>
                <h4 className="phd-form-section__title">Publications &amp; Citations by Year</h4>
                <div className="phd-table-scroll">
                  <table className="phd-table">
                    <thead>
                      <tr>
                        <th>Year</th>
                        <th>Publications</th>
                        <th>Citations</th>
                      </tr>
                    </thead>
                    <tbody>
                      {scopus.yearly_trends.map((t) => (
                        <tr key={t.year}>
                          <td>{t.year}</td>
                          <td>{t.publications}</td>
                          <td>{t.citations ?? '—'}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            )}
          </div>
        )}
      </Card>

      {scopus && scopus.publications.length > 0 && (
        <TableCard
          title={`Scopus Publications (${scopus.publications.length})`}
          subtitle={`${scopus.attribution} — Deduplicated by EID and DOI`}
        >
          <div className="phd-table-scroll">
            <table className="phd-table">
              <thead>
                <tr>
                  <th>Title &amp; Co-Authors</th>
                  <th>Journal / Source</th>
                  <th>Year</th>
                  <th>Type</th>
                  <th>DOI</th>
                  <th>Citations</th>
                </tr>
              </thead>
              <tbody>
                {scopus.publications.map((pub) => (
                  <tr key={pub.id}>
                    <td>
                      {pub.scopus_link_url ? (
                        <a href={pub.scopus_link_url} target="_blank" rel="noreferrer" style={{ fontWeight: 600 }}>
                          {pub.title}
                        </a>
                      ) : (
                        <strong>{pub.title}</strong>
                      )}
                      {pub.co_authors.length > 0 && (
                        <div style={{ fontSize: '0.78rem', color: '#64748b' }}>
                          {pub.co_authors
                            .map((a) => a.authname || `${a.given_name || ''} ${a.surname || ''}`.trim())
                            .filter(Boolean)
                            .join(', ')}
                        </div>
                      )}
                    </td>
                    <td>{pub.source_title || '—'}</td>
                    <td>{pub.publication_year ?? '—'}</td>
                    <td>{pub.document_type || '—'}</td>
                    <td style={{ fontFamily: 'monospace', fontSize: '0.8rem' }}>{pub.doi || '—'}</td>
                    <td style={{ fontWeight: 600 }}>{pub.cited_by_count}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </TableCard>
      )}

      {scopus && scopus.link_history.length > 0 && (
        <TableCard
          title="Scopus Linking & Verification History"
          subtitle="Immutable audit history of candidate submissions, verifications, and reassignments"
        >
          <div className="phd-table-scroll">
            <table className="phd-table">
              <thead>
                <tr>
                  <th>Action</th>
                  <th>Previous ID</th>
                  <th>New ID</th>
                  <th>Status Change</th>
                  <th>Reason</th>
                  <th>Timestamp</th>
                </tr>
              </thead>
              <tbody>
                {scopus.link_history.map((h) => (
                  <tr key={h.id}>
                    <td><strong>{h.action_type}</strong></td>
                    <td>{h.previous_scopus_id || '—'}</td>
                    <td>{h.new_scopus_id || '—'}</td>
                    <td>{h.new_status || '—'}</td>
                    <td>{h.reason || '—'}</td>
                    <td>{formatScholarDate(h.created_at)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </TableCard>
      )}

      <ScopusLinkModal
        isOpen={linkModalOpen}
        scholarId={scholarId}
        scholarName={scholarName}
        currentScopus={scopus}
        onClose={() => setLinkModalOpen(false)}
        onSaved={(updated, msg) => {
          setScopus(updated);
          setOkMsg(msg);
        }}
      />

      <ConfirmDialog
        isOpen={confirmUnlinkOpen}
        title="Unlink Scopus Author ID?"
        message={`Unlinking Scopus Author ID ${scopus?.verified_scopus_id || ''} from ${scholarName} will stop automatic bibliometric syncing. Existing link history will be preserved.`}
        confirmLabel="Unlink Scopus ID"
        variant="danger"
        isLoading={busyAction === 'unlink'}
        onConfirm={() => void handleUnlink()}
        onCancel={() => {
          if (busyAction !== 'unlink') setConfirmUnlinkOpen(false);
        }}
      />
    </div>
  );
};
