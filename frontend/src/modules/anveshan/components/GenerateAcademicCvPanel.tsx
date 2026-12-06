import React, { useEffect, useRef, useState } from 'react';
import { anveshanService } from '../services/anveshanService';
import type { SupervisorCvCompleteness, SupervisorDocument } from '../types/anveshan';
import { PdfDocumentViewer } from './PdfDocumentViewer';

export interface GenerateAcademicCvPanelProps {
  existingCv: SupervisorDocument | null;
  onCvPublished: (updatedCv: SupervisorDocument) => void;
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

export const GenerateAcademicCvPanel: React.FC<GenerateAcademicCvPanelProps> = ({
  existingCv,
  onCvPublished,
}) => {
  const [generating, setGenerating] = useState(false);
  const [publishing, setPublishing] = useState(false);
  const [completeness, setCompleteness] = useState<SupervisorCvCompleteness | null>(null);
  const [previewBlobUrl, setPreviewBlobUrl] = useState<string | null>(null);
  const [previewOpen, setPreviewOpen] = useState(false);
  const [confirmReplaceOpen, setConfirmReplaceOpen] = useState(false);
  const [publishNotes, setPublishNotes] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [feedback, setFeedback] = useState<string | null>(null);

  const blobUrlRef = useRef<string | null>(null);

  useEffect(() => {
    return () => {
      if (blobUrlRef.current) {
        URL.revokeObjectURL(blobUrlRef.current);
        blobUrlRef.current = null;
      }
    };
  }, []);

  const hasExistingCv = Boolean(existingCv?.current_approved_version || existingCv?.latest_version);

  const handleGenerate = async () => {
    setGenerating(true);
    setError(null);
    setFeedback(null);
    setConfirmReplaceOpen(false);
    try {
      const [comp, blob] = await Promise.all([
        anveshanService.getSupervisorCvCompleteness(),
        anveshanService.fetchSupervisorGeneratedCvBlob(false),
      ]);
      if (blobUrlRef.current) {
        URL.revokeObjectURL(blobUrlRef.current);
      }
      const nextUrl = URL.createObjectURL(blob);
      blobUrlRef.current = nextUrl;
      setCompleteness(comp);
      setPreviewBlobUrl(nextUrl);
      setPreviewOpen(true);
    } catch (err) {
      setError(extractErr(err, 'Unable to generate Academic CV from portal records.'));
    } finally {
      setGenerating(false);
    }
  };

  const handleDownloadPdf = () => {
    if (!previewBlobUrl) return;
    const safeName = (completeness?.supervisor_name || 'supervisor')
      .toLowerCase()
      .replace(/[^a-z0-9]+/g, '-')
      .replace(/^-|-$/g, '');
    const a = document.createElement('a');
    a.href = previewBlobUrl;
    a.download = `${safeName || 'academic'}-academic-cv.pdf`;
    document.body.appendChild(a);
    a.click();
    a.remove();
  };

  const executePublish = async () => {
    setPublishing(true);
    setError(null);
    setFeedback(null);
    try {
      const updated = await anveshanService.publishSupervisorGeneratedCv(
        publishNotes.trim() || undefined,
      );
      onCvPublished(updated);
      setConfirmReplaceOpen(false);
      setPublishNotes('');
      setFeedback(
        'Generated Academic CV has been published and is now your current public CV.',
      );
    } catch (err) {
      setError(extractErr(err, 'Failed to publish generated Academic CV. Your previous CV remains active.'));
    } finally {
      setPublishing(false);
    }
  };

  const handlePublishClick = () => {
    if (hasExistingCv) {
      setConfirmReplaceOpen(true);
    } else {
      void executePublish();
    }
  };

  return (
    <div className="rounded-xl border border-indigo-200 bg-gradient-to-br from-slate-50 to-indigo-50/40 p-4 space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <div className="flex items-center gap-2">
            <h3 className="text-sm font-semibold text-slate-900">
              AI-Assisted Academic CV Generator
            </h3>
            <span className="rounded-full border border-indigo-200 bg-white px-2 py-0.5 text-[11px] font-medium text-indigo-700">
              Portal Data Sync
            </span>
          </div>
          <p className="mt-0.5 text-xs text-slate-600">
            Automatically compile your photograph, qualifications, publications, Scopus metrics,
            projects, Ph.D. supervision, and awards into a publication-ready multi-page PDF.
          </p>
        </div>

        <button
          type="button"
          onClick={() => void handleGenerate()}
          disabled={generating || publishing}
          className="rounded-lg bg-[#0f2b48] px-4 py-2 text-xs font-semibold text-white shadow-sm hover:bg-[#1e3a5f] disabled:opacity-60"
        >
          {generating
            ? 'Generating Academic CV...'
            : previewBlobUrl
              ? 'Regenerate Academic CV'
              : 'Generate Academic CV'}
        </button>
      </div>

      {error && (
        <div
          role="alert"
          className="rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-800"
        >
          {error}
        </div>
      )}

      {feedback && (
        <div className="rounded-lg border border-emerald-200 bg-emerald-50 px-3 py-2 text-xs text-emerald-800">
          {feedback}
        </div>
      )}

      {completeness && (
        <div className="rounded-lg border border-slate-200 bg-white p-3.5 space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 pb-2">
            <div className="text-xs font-semibold text-slate-800">
              Data Completeness &amp; Quality Check
            </div>
            <div className="flex flex-wrap items-center gap-2 text-[11px]">
              <span className="rounded-full bg-indigo-50 px-2.5 py-0.5 font-semibold text-indigo-800">
                {completeness.completeness_percentage}% Complete ({completeness.available_sections_count}/
                {completeness.total_sections_count} sections)
              </span>
              <span className="text-slate-500">
                Coverage as of: <strong>{completeness.data_coverage_date}</strong>
              </span>
            </div>
          </div>

          <div className="grid grid-cols-1 gap-2 sm:grid-cols-2 lg:grid-cols-3">
            {completeness.sections.map((sec) => (
              <div
                key={sec.key}
                className={`flex items-center justify-between rounded-md border px-2.5 py-1.5 text-xs ${
                  sec.available
                    ? 'border-emerald-200 bg-emerald-50/50 text-emerald-900'
                    : 'border-amber-200 bg-amber-50/40 text-amber-900'
                }`}
              >
                <span className="truncate font-medium">{sec.label}</span>
                <span className="ml-2 shrink-0 text-[11px] font-semibold">{sec.status_text}</span>
              </div>
            ))}
          </div>

          {completeness.missing_guidance.length > 0 && (
            <div className="rounded-md border border-amber-200 bg-amber-50/50 p-2.5 text-[11px] text-amber-900">
              <div className="font-semibold">Optional Profile Enhancements:</div>
              <ul className="mt-1 list-disc pl-4 space-y-0.5">
                {completeness.missing_guidance.map((tip) => (
                  <li key={tip}>{tip}</li>
                ))}
              </ul>
            </div>
          )}
        </div>
      )}

      {previewOpen && previewBlobUrl && (
        <div className="rounded-lg border border-slate-200 bg-white p-3.5 space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <div className="text-xs font-semibold text-slate-900">
                Generated Academic CV Preview (Draft — Not Yet Published)
              </div>
              {completeness && (
                <div className="text-[11px] text-slate-500">
                  Generated on {new Date(completeness.generated_at).toLocaleString()}
                </div>
              )}
            </div>

            <div className="flex flex-wrap items-center gap-2">
              <button
                type="button"
                onClick={handleDownloadPdf}
                className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
              >
                Download PDF
              </button>
              <button
                type="button"
                onClick={handlePublishClick}
                disabled={publishing}
                className="rounded-lg bg-emerald-700 px-3.5 py-1.5 text-xs font-semibold text-white hover:bg-emerald-800 disabled:opacity-60"
              >
                {publishing
                  ? 'Publishing...'
                  : hasExistingCv
                    ? 'Publish / Replace Current CV'
                    : 'Publish as Current CV'}
              </button>
            </div>
          </div>

          <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
            <div>
              <label
                htmlFor="generated-cv-notes"
                className="block text-[11px] font-medium text-slate-600"
              >
                Publish Notes (optional)
              </label>
              <input
                id="generated-cv-notes"
                type="text"
                value={publishNotes}
                onChange={(e) => setPublishNotes(e.target.value)}
                placeholder="e.g., Updated with latest Scopus publications"
                className="mt-1 w-full rounded-md border border-slate-300 px-2.5 py-1 text-xs"
              />
            </div>
          </div>

          {confirmReplaceOpen && (
            <div
              role="dialog"
              aria-label="Confirm Replace Current Academic CV"
              className="rounded-lg border border-amber-300 bg-amber-50 p-3 text-xs text-amber-950 space-y-2"
            >
              <p className="font-semibold">Replace your current public Academic CV?</p>
              <p>
                Your existing CV (
                <strong>
                  {existingCv?.current_approved_version?.original_filename ||
                    existingCv?.latest_version?.original_filename ||
                    'Current CV'}
                </strong>
                {existingCv?.current_approved_version?.version_number
                  ? `, v${existingCv.current_approved_version.version_number}`
                  : ''}
                ) will be superseded immediately and the generated CV will become your public CV.
              </p>
              <div className="flex flex-wrap gap-2">
                <button
                  type="button"
                  onClick={() => void executePublish()}
                  disabled={publishing}
                  className="rounded-md bg-emerald-700 px-3 py-1.5 text-xs font-semibold text-white hover:bg-emerald-800 disabled:opacity-60"
                >
                  {publishing ? 'Publishing...' : 'Confirm & Replace Public CV'}
                </button>
                <button
                  type="button"
                  onClick={() => setConfirmReplaceOpen(false)}
                  disabled={publishing}
                  className="rounded-md border border-slate-300 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
                >
                  Cancel
                </button>
              </div>
            </div>
          )}

          <div className="max-h-[700px] overflow-auto rounded-lg border border-slate-200">
            <PdfDocumentViewer
              url={previewBlobUrl}
              downloadUrl={previewBlobUrl}
              title={`${completeness?.supervisor_name || 'Supervisor'} — Generated Academic CV`}
              updatedAt={completeness?.generated_at}
              filename="generated-academic-cv.pdf"
            />
          </div>
        </div>
      )}
    </div>
  );
};

export default GenerateAcademicCvPanel;
