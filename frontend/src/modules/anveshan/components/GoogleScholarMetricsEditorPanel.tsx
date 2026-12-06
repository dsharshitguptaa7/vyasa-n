import React, { useState } from 'react';
import { anveshanService } from '../services/anveshanService';
import type {
  GoogleScholarFetchPreview,
  GoogleScholarMetrics,
  SupervisorFullEditorWorkspace,
} from '../types/anveshan';

export interface GoogleScholarMetricsEditorPanelProps {
  csrfToken: string;
  gsUrl: string;
  savedMetrics?: GoogleScholarMetrics | null;
  latestAttempt?: GoogleScholarMetrics | null;
  onWorkspaceUpdated: (ws: SupervisorFullEditorWorkspace) => void;
}

function toOptInt(raw: string): number | null {
  const trimmed = raw.trim();
  if (!trimmed) return null;
  const n = Number(trimmed);
  if (!Number.isInteger(n) || n < 0) return null;
  return n;
}

function fmtVal(val?: number | null): string {
  return val !== null && val !== undefined ? String(val) : '—';
}

export const GoogleScholarMetricsEditorPanel: React.FC<GoogleScholarMetricsEditorPanelProps> = ({
  csrfToken,
  gsUrl,
  savedMetrics,
  latestAttempt,
  onWorkspaceUpdated,
}) => {
  const [fetching, setFetching] = useState(false);
  const [saving, setSaving] = useState(false);
  const [preview, setPreview] = useState<GoogleScholarFetchPreview | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [feedback, setFeedback] = useState<string | null>(null);
  const [confirmed, setConfirmed] = useState(false);

  const [formVals, setFormVals] = useState({
    h_index_all: '',
    h_index_since_2021: '',
    citations_all: '',
    citations_since_2021: '',
    i10_index_all: '',
    i10_index_since_2021: '',
  });

  const handleFetch = async () => {
    setError(null);
    setFeedback(null);
    setConfirmed(false);
    if (!gsUrl.trim()) {
      setError('Enter your Google Scholar Profile URL first.');
      return;
    }
    setFetching(true);
    try {
      const res = await anveshanService.fetchEditorGoogleScholarMetrics(csrfToken, gsUrl.trim());
      setPreview(res);
      setFormVals({
        h_index_all: res.h_index_all !== null && res.h_index_all !== undefined ? String(res.h_index_all) : '',
        h_index_since_2021:
          res.h_index_since_2021 !== null && res.h_index_since_2021 !== undefined
            ? String(res.h_index_since_2021)
            : '',
        citations_all: res.citations_all !== null && res.citations_all !== undefined ? String(res.citations_all) : '',
        citations_since_2021:
          res.citations_since_2021 !== null && res.citations_since_2021 !== undefined
            ? String(res.citations_since_2021)
            : '',
        i10_index_all: res.i10_index_all !== null && res.i10_index_all !== undefined ? String(res.i10_index_all) : '',
        i10_index_since_2021:
          res.i10_index_since_2021 !== null && res.i10_index_since_2021 !== undefined
            ? String(res.i10_index_since_2021)
            : '',
      });
    } catch (err: unknown) {
      const msg =
        err instanceof Error && err.message
          ? err.message
          : 'Unable to validate or fetch Google Scholar metrics.';
      setError(msg);
    } finally {
      setFetching(false);
    }
  };

  const handleSave = async () => {
    if (!preview) return;
    setError(null);
    setFeedback(null);
    if (!confirmed) {
      setError('Please confirm that the metrics were checked against your Google Scholar profile.');
      return;
    }
    setSaving(true);
    try {
      const nextWs = await anveshanService.saveEditorGoogleScholarMetrics(csrfToken, {
        google_scholar_url: preview.canonical_profile_url,
        h_index_all: toOptInt(formVals.h_index_all),
        h_index_since_2021: toOptInt(formVals.h_index_since_2021),
        citations_all: toOptInt(formVals.citations_all),
        citations_since_2021: toOptInt(formVals.citations_since_2021),
        i10_index_all: toOptInt(formVals.i10_index_all),
        i10_index_since_2021: toOptInt(formVals.i10_index_since_2021),
        retrieval_method: preview.retrieval_method,
        confirmed_by_supervisor: true,
      });
      onWorkspaceUpdated(nextWs);
      setPreview(null);
      setConfirmed(false);
      setFeedback('Google Scholar metrics snapshot saved and published.');
    } catch (err: unknown) {
      const msg =
        err instanceof Error && err.message
          ? err.message
          : 'Failed to save Google Scholar metrics.';
      setError(msg);
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="rounded-lg border border-slate-200 bg-slate-50/70 p-3.5 space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <div className="text-xs font-semibold text-slate-900">
            Google Scholar H-Index &amp; Citation Metrics
          </div>
          <div className="text-[11px] text-slate-600">
            Stored separately from Scopus metrics. Updates take effect immediately without Manager approval.
          </div>
        </div>
        <button
          type="button"
          className="vyasa-btn vyasa-btn--outline vyasa-btn--sm"
          disabled={fetching || saving}
          onClick={() => void handleFetch()}
        >
          {fetching ? 'Fetching Google Scholar Metrics...' : 'Fetch Google Scholar Metrics'}
        </button>
      </div>

      {error && (
        <div role="alert" className="rounded border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-800">
          {error}
        </div>
      )}
      {feedback && (
        <div className="rounded border border-emerald-200 bg-emerald-50 px-3 py-2 text-xs text-emerald-800">
          {feedback}
        </div>
      )}

      {savedMetrics && (
        <div className="rounded border border-emerald-200 bg-white p-3 space-y-2 text-xs">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <span className="font-semibold text-emerald-900">
              Latest Saved Google Scholar Snapshot
            </span>
            <span className="text-[11px] text-slate-500">
              Source: Google Scholar ({savedMetrics.retrieval_method === 'AUTOMATICALLY_FETCHED' ? 'Automatically Fetched' : 'Self-Reported'}) • Updated{' '}
              {new Date(savedMetrics.fetched_at).toLocaleString()}
            </span>
          </div>
          <div className="grid grid-cols-2 gap-2 sm:grid-cols-3 lg:grid-cols-6">
            <div className="rounded bg-slate-50 p-2">
              <div className="text-[10px] text-slate-500">H-index (All)</div>
              <div className="font-semibold text-slate-900">{fmtVal(savedMetrics.h_index_all)}</div>
            </div>
            <div className="rounded bg-slate-50 p-2">
              <div className="text-[10px] text-slate-500">H-index (Since 2021)</div>
              <div className="font-semibold text-slate-900">{fmtVal(savedMetrics.h_index_since_2021)}</div>
            </div>
            <div className="rounded bg-slate-50 p-2">
              <div className="text-[10px] text-slate-500">Total Citations (All)</div>
              <div className="font-semibold text-slate-900">{fmtVal(savedMetrics.citations_all)}</div>
            </div>
            <div className="rounded bg-slate-50 p-2">
              <div className="text-[10px] text-slate-500">Total Citations (Since 2021)</div>
              <div className="font-semibold text-slate-900">{fmtVal(savedMetrics.citations_since_2021)}</div>
            </div>
            <div className="rounded bg-slate-50 p-2">
              <div className="text-[10px] text-slate-500">i10-index (All)</div>
              <div className="font-semibold text-slate-900">{fmtVal(savedMetrics.i10_index_all)}</div>
            </div>
            <div className="rounded bg-slate-50 p-2">
              <div className="text-[10px] text-slate-500">i10-index (Since 2021)</div>
              <div className="font-semibold text-slate-900">{fmtVal(savedMetrics.i10_index_since_2021)}</div>
            </div>
          </div>
        </div>
      )}

      {latestAttempt && latestAttempt.status !== 'SUCCESS' && (
        <div className="rounded border border-amber-200 bg-amber-50/70 px-3 py-2 text-[11px] text-amber-900">
          Latest Automated Attempt ({latestAttempt.status}): {latestAttempt.error_message || 'Unavailable'} —{' '}
          {new Date(latestAttempt.fetched_at).toLocaleString()}. Previous saved metrics remain preserved.
        </div>
      )}

      {preview && (
        <div className="rounded border border-indigo-200 bg-white p-3.5 space-y-3 text-xs">
          <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 pb-2">
            <div>
              <div className="font-semibold text-slate-900">
                {preview.manual_fallback_required
                  ? 'Self-Reported Google Scholar Metrics (Manual Verification)'
                  : 'Review Retrieved Google Scholar Metrics'}
              </div>
              <div className="text-[11px] text-slate-600">{preview.message}</div>
            </div>
            <a
              href={preview.canonical_profile_url}
              target="_blank"
              rel="noreferrer"
              className="text-[11px] font-semibold text-indigo-700 underline"
            >
              Open Google Scholar Profile ↗
            </a>
          </div>

          <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-3">
            <label className="phd-field">
              <span>H-index (All)</span>
              <input
                type="number"
                min={0}
                className="phd-input"
                value={formVals.h_index_all}
                readOnly={!preview.manual_fallback_required}
                onChange={(e) => setFormVals({ ...formVals, h_index_all: e.target.value })}
              />
            </label>
            <label className="phd-field">
              <span>H-index (Since 2021)</span>
              <input
                type="number"
                min={0}
                className="phd-input"
                value={formVals.h_index_since_2021}
                readOnly={!preview.manual_fallback_required}
                onChange={(e) => setFormVals({ ...formVals, h_index_since_2021: e.target.value })}
              />
            </label>
            <label className="phd-field">
              <span>Total Citations (All)</span>
              <input
                type="number"
                min={0}
                className="phd-input"
                value={formVals.citations_all}
                readOnly={!preview.manual_fallback_required}
                onChange={(e) => setFormVals({ ...formVals, citations_all: e.target.value })}
              />
            </label>
            <label className="phd-field">
              <span>Total Citations (Since 2021)</span>
              <input
                type="number"
                min={0}
                className="phd-input"
                value={formVals.citations_since_2021}
                readOnly={!preview.manual_fallback_required}
                onChange={(e) => setFormVals({ ...formVals, citations_since_2021: e.target.value })}
              />
            </label>
            <label className="phd-field">
              <span>i10-index (All)</span>
              <input
                type="number"
                min={0}
                className="phd-input"
                value={formVals.i10_index_all}
                readOnly={!preview.manual_fallback_required}
                onChange={(e) => setFormVals({ ...formVals, i10_index_all: e.target.value })}
              />
            </label>
            <label className="phd-field">
              <span>i10-index (Since 2021)</span>
              <input
                type="number"
                min={0}
                className="phd-input"
                value={formVals.i10_index_since_2021}
                readOnly={!preview.manual_fallback_required}
                onChange={(e) => setFormVals({ ...formVals, i10_index_since_2021: e.target.value })}
              />
            </label>
          </div>

          <div className="text-[11px] text-slate-500">
            Source: <strong>Google Scholar</strong> • Retrieval Method:{' '}
            <strong>
              {preview.retrieval_method === 'AUTOMATICALLY_FETCHED'
                ? 'AUTOMATICALLY_FETCHED'
                : 'SELF_REPORTED'}
            </strong>{' '}
            • Status: <strong>{preview.status}</strong> • Timestamp:{' '}
            {new Date(preview.fetched_at).toLocaleString()}
          </div>

          <label className="flex items-start gap-2 text-xs text-slate-700">
            <input
              type="checkbox"
              checked={confirmed}
              onChange={(e) => setConfirmed(e.target.checked)}
              className="mt-0.5"
            />
            <span>
              I confirm these metrics accurately match my Google Scholar profile ({preview.canonical_profile_url}).
            </span>
          </label>

          <div className="flex flex-wrap gap-2">
            <button
              type="button"
              className="vyasa-btn vyasa-btn--primary vyasa-btn--sm"
              disabled={saving}
              onClick={() => void handleSave()}
            >
              {saving
                ? 'Saving Snapshot...'
                : preview.retrieval_method === 'AUTOMATICALLY_FETCHED'
                  ? 'Confirm & Save Fetched Metrics'
                  : 'Confirm & Save Self-Reported Metrics'}
            </button>
            <button
              type="button"
              className="vyasa-btn vyasa-btn--outline vyasa-btn--sm"
              disabled={saving}
              onClick={() => setPreview(null)}
            >
              Cancel
            </button>
          </div>
        </div>
      )}
    </div>
  );
};

export default GoogleScholarMetricsEditorPanel;
