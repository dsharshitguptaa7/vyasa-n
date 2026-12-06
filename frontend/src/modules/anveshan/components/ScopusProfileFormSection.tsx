import React, { useState } from 'react';
import { Badge, Button } from '@vyasa/ui';
import { anveshanService } from '../services/anveshanService';
import { ScopusAuthorPreview } from '../types/scopus';

interface ScopusProfileFormSectionProps {
  targetType: 'SUPERVISOR' | 'FACULTY_RESEARCHER' | 'SCHOLAR';
  targetId?: string;
  scopusAuthorId: string;
  onChangeScopusAuthorId: (value: string) => void;
  verifyImmediately: boolean;
  onChangeVerifyImmediately: (checked: boolean) => void;
  isPublicEnabled: boolean;
  onChangeIsPublicEnabled: (checked: boolean) => void;
  canVerify?: boolean;
  existingStatus?: string | null;
  existingVerifiedId?: string | null;
  existingPendingId?: string | null;
  sharedAcrossDirectories?: boolean;
  onSaveScopusOnly?: () => Promise<void>;
  savingScopusOnly?: boolean;
}

export const ScopusProfileFormSection: React.FC<ScopusProfileFormSectionProps> = ({
  targetType,
  targetId,
  scopusAuthorId,
  onChangeScopusAuthorId,
  verifyImmediately,
  onChangeVerifyImmediately,
  isPublicEnabled,
  onChangeIsPublicEnabled,
  canVerify = true,
  existingStatus,
  existingVerifiedId,
  existingPendingId,
  sharedAcrossDirectories,
  onSaveScopusOnly,
  savingScopusOnly = false,
}) => {
  const [preview, setPreview] = useState<ScopusAuthorPreview | null>(null);
  const [lookingUp, setLookingUp] = useState(false);
  const [lookupError, setLookupError] = useState<string | null>(null);

  const previewSucceeded = Boolean(
    preview &&
      (preview.lookup_status === 'MATCHED' ||
        preview.lookup_status === 'PARTIAL_SEARCH_FALLBACK')
  );
  const canCheckVerify = Boolean(canVerify && (previewSucceeded || existingStatus === 'VERIFIED'));
  const canCheckPublic = Boolean(verifyImmediately || existingStatus === 'VERIFIED');

  const handleFetchProfile = async () => {
    const trimmed = scopusAuthorId.trim();
    if (!/^\d{8,12}$/.test(trimmed)) {
      setLookupError('Scopus Author ID must be an 8 to 12-digit numeric identifier.');
      setPreview(null);
      return;
    }
    setLookingUp(true);
    setLookupError(null);
    try {
      const targetArg =
        targetId && (targetType === 'SUPERVISOR' || targetType === 'FACULTY_RESEARCHER')
          ? { supervisorId: targetId }
          : targetId && targetType === 'SCHOLAR'
          ? { scholarId: targetId }
          : undefined;
      const res = await anveshanService.lookupScopusAuthor(trimmed, targetArg);
      setPreview(res);
    } catch (err: any) {
      setLookupError(err?.response?.data?.message || err?.message || 'Unable to fetch Scopus profile preview.');
      setPreview(null);
    } finally {
      setLookingUp(false);
    }
  };

  return (
    <div
      className="phd-form-section"
      data-testid={`scopus-form-section-${targetType.toLowerCase()}`}
      style={{
        marginTop: '0.75rem',
        padding: '0.85rem',
        borderRadius: '8px',
        background: '#f8fafc',
        border: '1px solid #cbd5e1',
      }}
    >
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: '0.5rem', flexWrap: 'wrap' }}>
        <h4 className="phd-form-section__title" style={{ margin: 0 }}>
          Scopus Research Profile
        </h4>
        <div style={{ display: 'flex', gap: '0.35rem', alignItems: 'center', flexWrap: 'wrap' }}>
          {existingStatus && existingStatus !== 'UNLINKED' && (
            <Badge
              variant={existingStatus === 'VERIFIED' ? 'success' : existingStatus === 'CONFLICT' ? 'danger' : 'warning'}
              size="sm"
            >
              {existingStatus}
            </Badge>
          )}
          {sharedAcrossDirectories && (
            <Badge variant="info" size="sm">
              Shared Scholar &amp; Supervisor Scopus Link
            </Badge>
          )}
        </div>
      </div>

      <p style={{ fontSize: '0.78rem', color: '#475569', margin: '0.35rem 0 0.65rem' }}>
        Source: Scopus (Elsevier). Fetched bibliometric data is stored separately and never overwrites verified institutional directory records.
        {existingVerifiedId ? ` Currently verified ID: ${existingVerifiedId}.` : ''}
        {!existingVerifiedId && existingPendingId ? ` Pending verification ID: ${existingPendingId}.` : ''}
      </p>

      {lookupError && (
        <div className="phd-banner-error" style={{ marginBottom: '0.6rem' }}>
          {lookupError}
        </div>
      )}

      <div style={{ display: 'flex', gap: '0.5rem', alignItems: 'flex-end', flexWrap: 'wrap' }}>
        <div className="phd-field" style={{ flex: 1, minWidth: '210px', marginBottom: 0 }}>
          <label htmlFor={`scopus-id-input-${targetType.toLowerCase()}`}>Scopus Author ID</label>
          <input
            id={`scopus-id-input-${targetType.toLowerCase()}`}
            className="phd-input"
            placeholder="e.g. 57201234567"
            value={scopusAuthorId}
            onChange={(e) => onChangeScopusAuthorId(e.target.value)}
          />
        </div>
        <Button
          type="button"
          variant="outline"
          size="sm"
          onClick={handleFetchProfile}
          disabled={lookingUp}
        >
          {lookingUp ? 'Fetching Scopus Profile...' : 'Fetch Scopus Profile'}
        </Button>
        {targetId && onSaveScopusOnly && (
          <Button
            type="button"
            variant="teal"
            size="sm"
            onClick={() => void onSaveScopusOnly()}
            disabled={savingScopusOnly || !scopusAuthorId.trim()}
          >
            {savingScopusOnly ? 'Saving Scopus ID...' : 'Save Scopus ID'}
          </Button>
        )}
      </div>

      {preview && (
        <div
          data-testid="scopus-author-preview-box"
          style={{
            marginTop: '0.65rem',
            padding: '0.75rem',
            borderRadius: '6px',
            background: '#ffffff',
            border: '1px solid #94a3b8',
            fontSize: '0.82rem',
          }}
        >
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.35rem', flexWrap: 'wrap', gap: '0.35rem' }}>
            <strong>Preview Fetched Author Information</strong>
            <Badge
              variant={
                preview.lookup_status === 'MATCHED'
                  ? 'success'
                  : preview.lookup_status === 'PARTIAL_SEARCH_FALLBACK'
                  ? 'warning'
                  : preview.lookup_status === 'NOT_FOUND' ||
                    preview.lookup_status.startsWith('SCOPUS_')
                  ? 'danger'
                  : 'warning'
              }
              size="sm"
            >
              {preview.lookup_status}
            </Badge>
          </div>
          {preview.publication_derived_metrics && (
            <div style={{ color: '#92400e', background: '#fef3c7', padding: '0.45rem 0.6rem', borderRadius: '4px', marginBottom: '0.45rem' }}>
              Partial Scopus Search Fallback: Author Retrieval API returned HTTP {preview.http_status || 401} ({preview.elsevier_error_code || 'AUTHORIZATION_ERROR'}). Values below reflect accessible Scopus Search &amp; Abstract META endpoints only.
            </div>
          )}
          <dl className="phd-meta-dl" style={{ marginBottom: '0.35rem' }}>
            <div>
              <dt>Scopus Author Name</dt>
              <dd>{preview.scopus_author_name || 'Unavailable under current API entitlement'}</dd>
            </div>
            <div>
              <dt>Author ID</dt>
              <dd style={{ fontFamily: 'monospace' }}>{preview.scopus_author_id}</dd>
            </div>
            <div>
              <dt>Affiliation</dt>
              <dd>{preview.scopus_affiliation_name || 'Unavailable under current API entitlement'}</dd>
            </div>
            <div>
              <dt>Document Count</dt>
              <dd>{preview.total_publications ?? '—'}</dd>
            </div>
            <div>
              <dt>Citation Count</dt>
              <dd>{preview.total_citations ?? '—'}</dd>
            </div>
            <div>
              <dt>h-index</dt>
              <dd>
                {preview.h_index !== null && preview.h_index !== undefined
                  ? preview.h_index
                  : `Unavailable (${preview.metrics_entitlement_status || 'RESTRICTED'})`}
              </dd>
            </div>
          </dl>
          {preview.duplicate_conflict_scholar_name && !preview.duplicate_is_same_person && (
            <div style={{ color: '#b91c1c', fontWeight: 500, marginTop: '0.25rem' }}>
              Duplicate Conflict: Scopus Author ID is already linked to {preview.duplicate_conflict_scholar_name}.
            </div>
          )}
          {preview.duplicate_is_same_person && (
            <div style={{ color: '#0f766e', fontWeight: 500, marginTop: '0.25rem' }}>
              Same person detected ({preview.duplicate_conflict_scholar_name}): saving links both directories to one shared Scopus profile.
            </div>
          )}
          {preview.possible_mismatch_warning && (
            <div style={{ color: '#b45309', marginTop: '0.25rem' }}>
              Notice: {preview.possible_mismatch_warning}
            </div>
          )}
          {preview.elsevier_error_message && preview.lookup_status !== 'MATCHED' && (
            <div style={{ color: '#991b1b', marginTop: '0.25rem' }}>
              Elsevier Diagnostic (HTTP {preview.http_status || '—'}): {preview.elsevier_error_message}
            </div>
          )}
          {preview.entitlement_note && (
            <div style={{ color: '#475569', marginTop: '0.2rem' }}>{preview.entitlement_note}</div>
          )}
          {preview.co_authors && preview.co_authors.length > 0 && (
            <div style={{ color: '#334155', marginTop: '0.35rem' }}>
              <strong>Sample Co-Authors:</strong> {preview.co_authors.slice(0, 6).join(', ')}
            </div>
          )}
          {preview.recent_publications && preview.recent_publications.length > 0 && (
            <div style={{ marginTop: '0.4rem' }}>
              <strong>Recent Publications ({preview.recent_publications.length}):</strong>
              <ul style={{ margin: '0.25rem 0 0 1rem', padding: 0, color: '#334155' }}>
                {preview.recent_publications.map((pub, idx) => (
                  <li key={`${pub.scopus_eid || pub.title}-${idx}`}>
                    {pub.title}
                    {pub.publication_year ? ` (${pub.publication_year})` : ''}
                    {pub.source_title ? ` — ${pub.source_title}` : ''}
                  </li>
                ))}
              </ul>
            </div>
          )}
        </div>
      )}

      <div style={{ display: 'flex', flexDirection: 'column', gap: '0.45rem', marginTop: '0.65rem', fontSize: '0.82rem' }}>
        <div style={{ display: 'flex', gap: '1.1rem', flexWrap: 'wrap' }}>
          <label
            style={{
              display: 'flex',
              alignItems: 'center',
              gap: '0.35rem',
              cursor: canCheckVerify ? 'pointer' : 'not-allowed',
              opacity: canCheckVerify ? 1 : 0.65,
            }}
          >
            <input
              type="checkbox"
              checked={verifyImmediately && canCheckVerify}
              disabled={!canCheckVerify}
              onChange={(e) => {
                const checked = e.target.checked;
                onChangeVerifyImmediately(checked);
                if (!checked && existingStatus !== 'VERIFIED') {
                  onChangeIsPublicEnabled(false);
                }
              }}
            />
            <span>Verify Scopus profile upon saving (Manager verification required)</span>
          </label>
          <label
            style={{
              display: 'flex',
              alignItems: 'center',
              gap: '0.35rem',
              cursor: canCheckPublic ? 'pointer' : 'not-allowed',
              opacity: canCheckPublic ? 1 : 0.65,
            }}
          >
            <input
              type="checkbox"
              checked={isPublicEnabled && canCheckPublic}
              disabled={!canCheckPublic}
              onChange={(e) => onChangeIsPublicEnabled(e.target.checked)}
            />
            <span>Show verified Scopus profile on public pages</span>
          </label>
        </div>
        <div style={{ fontSize: '0.75rem', color: '#64748b' }}>
          Unverified or API-failed Scopus IDs remain Pending Verification and are hidden from public pages.
        </div>
      </div>
    </div>
  );
};
