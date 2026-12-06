import React, { useEffect, useState } from 'react';
import { Badge, Button, Modal } from '@vyasa/ui';
import { anveshanService } from '../services/anveshanService';
import { ScholarScopusDetail, ScopusAuthorPreview } from '../types/scopus';

interface ScopusLinkModalProps {
  isOpen: boolean;
  scholarId: string;
  scholarName: string;
  currentScopus: ScholarScopusDetail | null;
  onClose: () => void;
  onSaved: (updated: ScholarScopusDetail, msg: string) => void;
}

export const ScopusLinkModal: React.FC<ScopusLinkModalProps> = ({
  isOpen,
  scholarId,
  scholarName,
  currentScopus,
  onClose,
  onSaved,
}) => {
  const [scopusId, setScopusId] = useState('');
  const [verifyImmediately, setVerifyImmediately] = useState(false);
  const [isPublicEnabled, setIsPublicEnabled] = useState(false);
  const [notes, setNotes] = useState('');
  const [preview, setPreview] = useState<ScopusAuthorPreview | null>(null);
  const [lookingUp, setLookingUp] = useState(false);
  const [saving, setSaving] = useState(false);
  const [errMsg, setErrMsg] = useState<string | null>(null);

  useEffect(() => {
    if (!isOpen) return;
    setErrMsg(null);
    setPreview(null);
    setScopusId(
      currentScopus?.pending_review_scopus_id ||
        currentScopus?.verified_scopus_id ||
        currentScopus?.candidate_submitted_scopus_id ||
        ''
    );
    const alreadyVerified = currentScopus?.verification_status === 'VERIFIED';
    setVerifyImmediately(false);
    setIsPublicEnabled(Boolean(alreadyVerified && currentScopus?.is_public_enabled));
    setNotes('');
  }, [isOpen, currentScopus]);

  const handleLookup = async () => {
    const clean = scopusId.trim();
    if (!/^\d{8,12}$/.test(clean)) {
      setErrMsg('Scopus Author ID must be an 8 to 12-digit numeric identifier.');
      return;
    }
    setLookingUp(true);
    setErrMsg(null);
    try {
      const res = await anveshanService.lookupScopusAuthor(clean, scholarId);
      setPreview(res);
    } catch (err: any) {
      setErrMsg(err?.response?.data?.message || err?.message || 'Unable to look up Scopus Author.');
    } finally {
      setLookingUp(false);
    }
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    const clean = scopusId.trim();
    if (!/^\d{8,12}$/.test(clean)) {
      setErrMsg('Scopus Author ID must be an 8 to 12-digit numeric identifier.');
      return;
    }
    setSaving(true);
    setErrMsg(null);
    try {
      const updated = await anveshanService.linkScholarScopus(scholarId, {
        scopus_author_id: clean,
        verify_immediately: verifyImmediately,
        is_public_enabled: isPublicEnabled,
        notes: notes.trim() || undefined,
      });
      onSaved(
        updated,
        verifyImmediately
          ? `Scopus Author ID ${clean} verified for ${scholarName}.`
          : `Scopus Author ID ${clean} staged for review.`
      );
      onClose();
    } catch (err: any) {
      setErrMsg(err?.response?.data?.message || err?.message || 'Unable to save Scopus Author ID.');
    } finally {
      setSaving(false);
    }
  };

  return (
    <Modal
      isOpen={isOpen}
      onClose={onClose}
      title={currentScopus?.verified_scopus_id ? 'Reassign / Update Scopus Author ID' : 'Link Scopus Author ID'}
      className="vyasa-modal--lg"
      footer={
        <>
          <Button type="button" variant="outline" onClick={onClose} disabled={saving}>
            Cancel
          </Button>
          <Button
            type="submit"
            form="anveshan-scopus-link-form"
            variant="primary"
            disabled={saving}
          >
            {saving ? 'Saving...' : verifyImmediately ? 'Verify & Link Scopus ID' : 'Save as Pending'}
          </Button>
        </>
      }
    >
      <form id="anveshan-scopus-link-form" className="phd-modal-form" onSubmit={handleSubmit}>
        <div className="phd-profile-banner">
          <div>
            <strong style={{ color: '#0f2b48' }}>{scholarName}</strong>
            {currentScopus?.verified_scopus_id && (
              <div style={{ fontSize: '0.82rem', color: '#475569' }}>
                Current Verified Scopus ID: <strong>{currentScopus.verified_scopus_id}</strong>
              </div>
            )}
          </div>
          <Badge variant="info" size="sm">
            Manager Verification
          </Badge>
        </div>

        {errMsg && <div className="phd-banner-error">{errMsg}</div>}

        <div style={{ display: 'flex', gap: '0.5rem', alignItems: 'flex-end', flexWrap: 'wrap' }}>
          <label className="phd-field" style={{ flex: '1 1 240px' }}>
            <span>Scopus Author ID (8-12 digits) *</span>
            <input
              type="text"
              className="phd-input"
              value={scopusId}
              onChange={(e) => setScopusId(e.target.value)}
              placeholder="e.g. 57200000001"
              required
            />
          </label>
          <Button
            type="button"
            variant="outline"
            size="sm"
            onClick={handleLookup}
            disabled={lookingUp || saving}
          >
            {lookingUp ? 'Checking Scopus...' : 'Preview Author Match'}
          </Button>
        </div>

        {preview && (
          <div
            style={{
              padding: '0.85rem',
              borderRadius: '8px',
              background: '#f8fafc',
              border: '1px solid #cbd5e1',
              fontSize: '0.86rem',
            }}
          >
            <div style={{ display: 'flex', justifyContent: 'space-between', flexWrap: 'wrap', gap: '0.4rem' }}>
              <strong>Scopus Preview ({preview.lookup_status})</strong>
              <Badge variant={preview.lookup_status === 'MATCHED' ? 'success' : 'warning'} size="sm">
                {preview.lookup_status}
              </Badge>
            </div>
            {preview.scopus_author_name && (
              <div style={{ marginTop: '0.4rem' }}>
                Name: <strong>{preview.scopus_author_name}</strong>
                {preview.scopus_affiliation_name ? ` • Affiliation: ${preview.scopus_affiliation_name}` : ''}
              </div>
            )}
            {(preview.total_publications !== null && preview.total_publications !== undefined) && (
              <div style={{ marginTop: '0.25rem', color: '#334155' }}>
                Documents: <strong>{preview.total_publications}</strong>
                {preview.total_citations !== null && preview.total_citations !== undefined
                  ? ` • Citations: ${preview.total_citations}`
                  : ''}
                {preview.h_index !== null && preview.h_index !== undefined
                  ? ` • H-index: ${preview.h_index}`
                  : ''}
              </div>
            )}
            {preview.possible_mismatch_warning && (
              <div className="phd-banner-error" style={{ marginTop: '0.5rem' }}>
                {preview.possible_mismatch_warning}
              </div>
            )}
            {preview.duplicate_conflict_scholar_id && (
              <div className="phd-banner-error" style={{ marginTop: '0.5rem' }}>
                Duplicate Mapping Conflict: Already linked to{' '}
                <strong>{preview.duplicate_conflict_scholar_name || preview.duplicate_conflict_scholar_id}</strong>.
              </div>
            )}
            {preview.entitlement_note && (
              <div style={{ marginTop: '0.4rem', fontSize: '0.8rem', color: '#475569' }}>
                {preview.entitlement_note}
              </div>
            )}
          </div>
        )}

        <div className="phd-form-grid">
          <label style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', fontSize: '0.88rem' }}>
            <input
              type="checkbox"
              checked={verifyImmediately}
              disabled={
                !preview ||
                (preview.lookup_status !== 'MATCHED' &&
                  preview.lookup_status !== 'PARTIAL_SEARCH_FALLBACK')
              }
              onChange={(e) => {
                const checked = e.target.checked;
                setVerifyImmediately(checked);
                if (!checked && currentScopus?.verification_status !== 'VERIFIED') {
                  setIsPublicEnabled(false);
                }
              }}
            />
            <span>Verify &amp; run initial Scopus sync upon saving (Manager verification)</span>
          </label>
          <label style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', fontSize: '0.88rem' }}>
            <input
              type="checkbox"
              checked={isPublicEnabled}
              disabled={!verifyImmediately && currentScopus?.verification_status !== 'VERIFIED'}
              onChange={(e) => setIsPublicEnabled(e.target.checked)}
            />
            <span>Display verified summary on public SHODHSETU profile</span>
          </label>
        </div>

        <label className="phd-field">
          <span>Verification / Assignment Note</span>
          <textarea
            rows={2}
            value={notes}
            onChange={(e) => setNotes(e.target.value)}
            placeholder="Optional audit note explaining verification or reassignment"
          />
        </label>
      </form>
    </Modal>
  );
};
