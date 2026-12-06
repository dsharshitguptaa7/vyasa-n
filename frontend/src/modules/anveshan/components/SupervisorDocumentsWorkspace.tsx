import React, { useCallback, useEffect, useState } from 'react';
import { anveshanService } from '../services/anveshanService';
import {
  SupervisorDocument,
  SupervisorVaultCategory,
  VAULT_CATEGORY_LABELS,
} from '../types/anveshan';

const PHOTO_MAX_BYTES = 5 * 1024 * 1024;
const PDF_MAX_BYTES = 10 * 1024 * 1024;
const ALLOWED_PHOTO_TYPES = ['image/jpeg', 'image/png', 'image/webp'];

function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

function extractErr(err: unknown, fallback: string): string {
  if (typeof err === 'object' && err !== null) {
    const res = (err as { response?: { data?: { message?: string; detail?: string } } }).response;
    if (res?.data?.message) return res.data.message;
    if (res?.data?.detail) return res.data.detail;
  }
  if (err instanceof Error && err.message) return err.message;
  return fallback;
}

export const SupervisorDocumentsWorkspace: React.FC = () => {
  const [photoDoc, setPhotoDoc] = useState<SupervisorDocument | null>(null);
  const [cvDoc, setCvDoc] = useState<SupervisorDocument | null>(null);
  const [vaultDocs, setVaultDocs] = useState<SupervisorDocument[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [feedback, setFeedback] = useState<string | null>(null);
  const [busyKey, setBusyKey] = useState<string | null>(null);

  // CV form state
  const [cvFile, setCvFile] = useState<File | null>(null);
  const [cvNotes, setCvNotes] = useState('');
  const [cvOptInConfirm, setCvOptInConfirm] = useState(false);

  // Vault form state
  const [vaultCategory, setVaultCategory] =
    useState<SupervisorVaultCategory>('HIGHEST_QUALIFICATION');
  const [vaultTitle, setVaultTitle] = useState('');
  const [vaultDescription, setVaultDescription] = useState('');
  const [vaultFile, setVaultFile] = useState<File | null>(null);
  const [replaceFiles, setReplaceFiles] = useState<Record<string, File | null>>({});

  const loadAll = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [photo, cv, vault] = await Promise.all([
        anveshanService.getSupervisorPhotoStatus(),
        anveshanService.getSupervisorCv(),
        anveshanService.listSupervisorVaultDocuments(),
      ]);
      setPhotoDoc(photo);
      setCvDoc(cv);
      setVaultDocs(vault);
    } catch (err) {
      setError(extractErr(err, 'Unable to load Supervisor document workspace.'));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadAll();
  }, [loadAll]);

  const handlePhotoUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setError(null);
    setFeedback(null);
    if (!ALLOWED_PHOTO_TYPES.includes(file.type) && !/\.(jpe?g|png|webp)$/i.test(file.name)) {
      setError('Profile photograph must be JPEG, PNG, or WebP.');
      return;
    }
    if (file.size > PHOTO_MAX_BYTES) {
      setError('Profile photograph exceeds the 5 MB maximum upload limit.');
      return;
    }
    setBusyKey('photo');
    try {
      const updated = await anveshanService.uploadSupervisorPhoto(file);
      setPhotoDoc(updated);
      setFeedback('Profile photograph uploaded and sanitized.');
    } catch (err) {
      setError(extractErr(err, 'Failed to upload profile photograph.'));
    } finally {
      setBusyKey(null);
      e.target.value = '';
    }
  };

  const handlePhotoVisibilityToggle = async () => {
    if (!photoDoc) return;
    setBusyKey('photo-vis');
    setError(null);
    setFeedback(null);
    try {
      const updated = await anveshanService.setSupervisorPhotoVisibility(!photoDoc.is_photo_public);
      setPhotoDoc(updated);
      setFeedback(
        updated.is_photo_public
          ? 'Profile photograph is now enabled for public display (when your public profile is enabled).'
          : 'Profile photograph is now hidden from public display.',
      );
    } catch (err) {
      setError(extractErr(err, 'Failed to update photograph visibility.'));
    } finally {
      setBusyKey(null);
    }
  };

  const handleCvUpload = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!cvFile) {
      setError('Select a PDF file for your Academic CV.');
      return;
    }
    if (!cvFile.name.toLowerCase().endsWith('.pdf') && cvFile.type !== 'application/pdf') {
      setError('Academic CV must be a PDF document.');
      return;
    }
    if (cvFile.size > PDF_MAX_BYTES) {
      setError('Academic CV exceeds the 10 MB maximum upload limit.');
      return;
    }
    setBusyKey('cv-upload');
    setError(null);
    setFeedback(null);
    try {
      const updated = await anveshanService.uploadSupervisorCv(cvFile, cvNotes.trim() || undefined);
      setCvDoc(updated);
      setCvFile(null);
      setCvNotes('');
      setFeedback('New Academic CV version uploaded. Submit it for Manager review when ready.');
    } catch (err) {
      setError(extractErr(err, 'Failed to upload Academic CV.'));
    } finally {
      setBusyKey(null);
    }
  };

  const handleCvSubmit = async (versionId: string) => {
    setBusyKey(`cv-sub-${versionId}`);
    setError(null);
    setFeedback(null);
    try {
      await anveshanService.submitSupervisorCvVersion(versionId);
      await loadAll();
      setFeedback('Academic CV version submitted for Manager review.');
    } catch (err) {
      setError(extractErr(err, 'Failed to submit Academic CV version.'));
    } finally {
      setBusyKey(null);
    }
  };

  const handleCvVisibilityConfirm = async (nextOptIn: boolean) => {
    setBusyKey('cv-vis');
    setError(null);
    setFeedback(null);
    try {
      const updated = await anveshanService.setSupervisorCvVisibility(nextOptIn);
      setCvDoc(updated);
      setCvOptInConfirm(false);
      setFeedback(
        nextOptIn
          ? 'Public Academic CV opt-in enabled (served publicly only when an approved version and public profile are active).'
          : 'Public Academic CV opt-in disabled immediately.',
      );
    } catch (err) {
      setError(extractErr(err, 'Failed to update Academic CV visibility.'));
    } finally {
      setBusyKey(null);
    }
  };

  const handleVaultCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!vaultFile || vaultTitle.trim().length < 2) {
      setError('Provide a document title (minimum 2 characters) and a PDF file.');
      return;
    }
    if (!vaultFile.name.toLowerCase().endsWith('.pdf') && vaultFile.type !== 'application/pdf') {
      setError('Vault documents must be PDF files.');
      return;
    }
    if (vaultFile.size > PDF_MAX_BYTES) {
      setError('Vault document exceeds the 10 MB maximum upload limit.');
      return;
    }
    setBusyKey('vault-create');
    setError(null);
    setFeedback(null);
    try {
      await anveshanService.createSupervisorVaultDocument(
        vaultCategory,
        vaultTitle.trim(),
        vaultDescription,
        vaultFile,
      );
      setVaultTitle('');
      setVaultDescription('');
      setVaultFile(null);
      await loadAll();
      setFeedback('Vault document uploaded privately.');
    } catch (err) {
      setError(extractErr(err, 'Failed to upload vault document.'));
    } finally {
      setBusyKey(null);
    }
  };

  const handleVaultReplace = async (docId: string) => {
    const file = replaceFiles[docId];
    if (!file) {
      setError('Select a replacement PDF file first.');
      return;
    }
    if (file.size > PDF_MAX_BYTES) {
      setError('Replacement PDF exceeds the 10 MB maximum upload limit.');
      return;
    }
    setBusyKey(`vault-rep-${docId}`);
    setError(null);
    setFeedback(null);
    try {
      await anveshanService.uploadSupervisorVaultReplacement(docId, file);
      setReplaceFiles((prev) => ({ ...prev, [docId]: null }));
      await loadAll();
      setFeedback('Replacement version uploaded. Submit it for Manager review when ready.');
    } catch (err) {
      setError(extractErr(err, 'Failed to upload replacement version.'));
    } finally {
      setBusyKey(null);
    }
  };

  const handleVaultSubmit = async (docId: string, versionId: string) => {
    setBusyKey(`vault-sub-${versionId}`);
    setError(null);
    setFeedback(null);
    try {
      await anveshanService.submitSupervisorVaultVersion(docId, versionId);
      await loadAll();
      setFeedback('Vault document version submitted for Manager review.');
    } catch (err) {
      setError(extractErr(err, 'Failed to submit vault document.'));
    } finally {
      setBusyKey(null);
    }
  };

  if (loading) {
    return (
      <div className="rounded-xl border border-slate-200 bg-white p-5 text-xs text-slate-500">
        Loading Profile Photograph, Academic CV, and Document Vault...
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {error && (
        <div
          role="alert"
          className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-xs text-rose-800"
        >
          {error}
        </div>
      )}
      {feedback && (
        <div className="rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-xs text-emerald-800">
          {feedback}
        </div>
      )}

      {/* P2-M2: Profile Photograph */}
      <section className="rounded-xl border border-slate-200 bg-white p-5 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-100 pb-3">
          <div>
            <h2 className="text-sm font-semibold text-slate-900">Profile Photograph</h2>
            <p className="text-xs text-slate-500">
              JPEG, PNG, or WebP up to 5 MB. EXIF/GPS metadata is automatically stripped.
            </p>
          </div>
          {photoDoc && (
            <span className="rounded-full border border-emerald-200 bg-emerald-50 px-2.5 py-0.5 text-xs font-medium text-emerald-800">
              {photoDoc.is_photo_public ? 'Publicly Enabled' : 'Private Only'}
            </span>
          )}
        </div>

        <div className="flex flex-wrap items-center gap-4">
          <label className="inline-flex cursor-pointer items-center gap-2 rounded-lg bg-indigo-600 px-3.5 py-2 text-xs font-medium text-white hover:bg-indigo-700">
            <span>{busyKey === 'photo' ? 'Uploading...' : 'Upload / Replace Photograph'}</span>
            <input
              type="file"
              accept="image/jpeg,image/png,image/webp"
              onChange={handlePhotoUpload}
              disabled={busyKey === 'photo'}
              className="sr-only"
            />
          </label>

          {photoDoc && (
            <button
              type="button"
              disabled={busyKey === 'photo-vis'}
              onClick={handlePhotoVisibilityToggle}
              className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs font-medium text-slate-700 hover:bg-slate-50"
            >
              {photoDoc.is_photo_public ? 'Hide Photo from Public Profile' : 'Show Photo on Public Profile'}
            </button>
          )}
        </div>

        {photoDoc?.latest_version && (
          <p className="text-xs text-slate-600">
            Latest: <strong>{photoDoc.latest_version.original_filename}</strong> (
            {formatBytes(photoDoc.latest_version.file_size_bytes)}, v
            {photoDoc.latest_version.version_number})
          </p>
        )}
      </section>

      {/* P2-M3: Academic CV */}
      <section className="rounded-xl border border-slate-200 bg-white p-5 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-100 pb-3">
          <div>
            <h2 className="text-sm font-semibold text-slate-900">Academic CV (PDF Only)</h2>
            <p className="text-xs text-slate-500">
              Maximum 10 MB. Public download requires both Manager approval and your explicit opt-in.
            </p>
          </div>
          {cvDoc && (
            <span className="rounded-full border border-slate-200 bg-slate-50 px-2.5 py-0.5 text-xs font-medium text-slate-700">
              Public Opt-In: {cvDoc.is_public_opted_in ? 'ON' : 'OFF'}
            </span>
          )}
        </div>

        <form onSubmit={handleCvUpload} className="grid grid-cols-1 gap-3 sm:grid-cols-3">
          <div>
            <label htmlFor="cv-file-input" className="block text-xs font-medium text-slate-700">
              Select Academic CV (PDF)
            </label>
            <input
              id="cv-file-input"
              type="file"
              accept="application/pdf,.pdf"
              onChange={(e) => setCvFile(e.target.files?.[0] || null)}
              className="mt-1 block w-full text-xs text-slate-700"
            />
          </div>
          <div>
            <label htmlFor="cv-notes-input" className="block text-xs font-medium text-slate-700">
              Version Notes (optional)
            </label>
            <input
              id="cv-notes-input"
              type="text"
              value={cvNotes}
              onChange={(e) => setCvNotes(e.target.value)}
              placeholder="e.g., Added 2026 publications"
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-1.5 text-xs"
            />
          </div>
          <div className="flex items-end">
            <button
              type="submit"
              disabled={busyKey === 'cv-upload'}
              className="rounded-lg bg-indigo-600 px-3.5 py-2 text-xs font-medium text-white hover:bg-indigo-700 disabled:opacity-60"
            >
              {busyKey === 'cv-upload' ? 'Uploading...' : 'Upload New CV Version'}
            </button>
          </div>
        </form>

        {cvDoc && (
          <div className="space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg bg-slate-50 p-3 text-xs">
              <div>
                <span className="font-medium text-slate-800">Approved Version:</span>{' '}
                {cvDoc.current_approved_version
                  ? `v${cvDoc.current_approved_version.version_number} (${cvDoc.current_approved_version.original_filename})`
                  : 'None approved yet'}
              </div>
              {!cvOptInConfirm ? (
                <button
                  type="button"
                  onClick={() => setCvOptInConfirm(true)}
                  className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-100"
                >
                  {cvDoc.is_public_opted_in
                    ? 'Disable Public CV Visibility'
                    : 'Enable Public CV Visibility'}
                </button>
              ) : (
                <div className="flex items-center gap-2">
                  <span className="text-amber-800">
                    Confirm {cvDoc.is_public_opted_in ? 'hiding' : 'making public'} your approved CV?
                  </span>
                  <button
                    type="button"
                    disabled={busyKey === 'cv-vis'}
                    onClick={() => handleCvVisibilityConfirm(!cvDoc.is_public_opted_in)}
                    className="rounded bg-indigo-600 px-2.5 py-1 text-xs font-medium text-white"
                  >
                    Confirm
                  </button>
                  <button
                    type="button"
                    onClick={() => setCvOptInConfirm(false)}
                    className="rounded border border-slate-300 bg-white px-2.5 py-1 text-xs"
                  >
                    Cancel
                  </button>
                </div>
              )}
            </div>

            {cvDoc.versions.length > 0 && (
              <ul className="space-y-2 text-xs">
                {cvDoc.versions.map((ver) => (
                  <li
                    key={ver.id}
                    className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-slate-200 px-3 py-2"
                  >
                    <div>
                      <span className="font-semibold">v{ver.version_number}</span> ·{' '}
                      {ver.original_filename} ({formatBytes(ver.file_size_bytes)}) ·{' '}
                      <span className="font-medium text-indigo-700">{ver.review_status}</span>
                      {ver.review_comment && (
                        <div className="mt-0.5 text-[11px] text-slate-600">
                          Review note: {ver.review_comment}
                        </div>
                      )}
                    </div>
                    {ver.review_status === 'UPLOADED' && (
                      <button
                        type="button"
                        disabled={busyKey === `cv-sub-${ver.id}`}
                        onClick={() => handleCvSubmit(ver.id)}
                        className="rounded border border-indigo-300 bg-indigo-50 px-2.5 py-1 text-xs font-medium text-indigo-700 hover:bg-indigo-100"
                      >
                        Submit for Review
                      </button>
                    )}
                  </li>
                ))}
              </ul>
            )}
          </div>
        )}
      </section>

      {/* P2-M4: Academic Document Vault */}
      <section className="rounded-xl border border-slate-200 bg-white p-5 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-100 pb-3">
          <div>
            <h2 className="text-sm font-semibold text-slate-900">Academic Document Vault</h2>
            <p className="text-xs text-slate-500">
              Private institutional repository (PDF only, max 10 MB). Vault documents are never exposed publicly.
            </p>
          </div>
          <span className="rounded-full border border-slate-200 bg-slate-50 px-2.5 py-0.5 text-xs font-medium text-slate-700">
            Private Institutional Review Only
          </span>
        </div>

        <form onSubmit={handleVaultCreate} className="grid grid-cols-1 gap-3 sm:grid-cols-2">
          <div>
            <label htmlFor="vault-category" className="block text-xs font-medium text-slate-700">
              Document Category
            </label>
            <select
              id="vault-category"
              value={vaultCategory}
              onChange={(e) => setVaultCategory(e.target.value as SupervisorVaultCategory)}
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-1.5 text-xs"
            >
              {(Object.keys(VAULT_CATEGORY_LABELS) as SupervisorVaultCategory[]).map((cat) => (
                <option key={cat} value={cat}>
                  {VAULT_CATEGORY_LABELS[cat]}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label htmlFor="vault-title" className="block text-xs font-medium text-slate-700">
              Document Title
            </label>
            <input
              id="vault-title"
              type="text"
              value={vaultTitle}
              onChange={(e) => setVaultTitle(e.target.value)}
              placeholder="e.g., Ph.D. Degree Certificate"
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-1.5 text-xs"
            />
          </div>
          <div>
            <label htmlFor="vault-desc" className="block text-xs font-medium text-slate-700">
              Description (optional)
            </label>
            <input
              id="vault-desc"
              type="text"
              value={vaultDescription}
              onChange={(e) => setVaultDescription(e.target.value)}
              placeholder="Issuing university or year"
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-1.5 text-xs"
            />
          </div>
          <div>
            <label htmlFor="vault-file" className="block text-xs font-medium text-slate-700">
              PDF File (max 10 MB)
            </label>
            <input
              id="vault-file"
              type="file"
              accept="application/pdf,.pdf"
              onChange={(e) => setVaultFile(e.target.files?.[0] || null)}
              className="mt-1 block w-full text-xs text-slate-700"
            />
          </div>
          <div className="sm:col-span-2">
            <button
              type="submit"
              disabled={busyKey === 'vault-create'}
              className="rounded-lg bg-indigo-600 px-3.5 py-2 text-xs font-medium text-white hover:bg-indigo-700 disabled:opacity-60"
            >
              {busyKey === 'vault-create' ? 'Uploading...' : 'Upload Vault Document'}
            </button>
          </div>
        </form>

        {vaultDocs.length === 0 ? (
          <div className="rounded-lg bg-slate-50 p-4 text-xs text-slate-500">
            No supporting academic documents uploaded yet.
          </div>
        ) : (
          <ul className="space-y-3">
            {vaultDocs.map((doc) => {
              const latest = doc.latest_version;
              return (
                <li
                  key={doc.id}
                  className="rounded-lg border border-slate-200 p-3 text-xs space-y-2"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div>
                      <span className="font-semibold text-slate-900">{doc.title}</span> ·{' '}
                      <span className="text-slate-600">
                        {VAULT_CATEGORY_LABELS[doc.category as SupervisorVaultCategory] ||
                          doc.category}
                      </span>
                    </div>
                    {latest && (
                      <span className="rounded-full border border-slate-200 bg-slate-50 px-2.5 py-0.5 text-[11px] font-medium text-slate-700">
                        v{latest.version_number} · {latest.review_status}
                      </span>
                    )}
                  </div>

                  {latest?.review_comment && (
                    <div className="rounded border border-amber-200 bg-amber-50 px-2.5 py-1.5 text-[11px] text-amber-900">
                      Reviewer feedback: {latest.review_comment}
                    </div>
                  )}

                  <div className="flex flex-wrap items-center gap-2">
                    {latest?.review_status === 'UPLOADED' && (
                      <button
                        type="button"
                        disabled={busyKey === `vault-sub-${latest.id}`}
                        onClick={() => handleVaultSubmit(doc.id, latest.id)}
                        className="rounded border border-indigo-300 bg-indigo-50 px-2.5 py-1 text-xs font-medium text-indigo-700 hover:bg-indigo-100"
                      >
                        Submit for Review
                      </button>
                    )}

                    <input
                      type="file"
                      accept="application/pdf,.pdf"
                      aria-label={`Replacement PDF for ${doc.title}`}
                      onChange={(e) =>
                        setReplaceFiles((prev) => ({
                          ...prev,
                          [doc.id]: e.target.files?.[0] || null,
                        }))
                      }
                      className="text-[11px] text-slate-600"
                    />
                    <button
                      type="button"
                      disabled={busyKey === `vault-rep-${doc.id}`}
                      onClick={() => handleVaultReplace(doc.id)}
                      className="rounded border border-slate-300 bg-white px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-slate-50"
                    >
                      Upload Replacement
                    </button>
                  </div>
                </li>
              );
            })}
          </ul>
        )}
      </section>
    </div>
  );
};

export default SupervisorDocumentsWorkspace;
