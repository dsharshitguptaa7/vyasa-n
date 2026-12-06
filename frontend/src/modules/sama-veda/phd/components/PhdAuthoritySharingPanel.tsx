import React, { useState } from 'react';
import { Badge, Button, Card, EmptyState, formatDateIST } from '@vyasa/ui';
import {
  PhdCandidateDetail,
  PhdDirectivePriority,
  PhdDirectiveStatus,
  PhdDocumentCategory,
  PhdDocumentItem,
  PhdInstructionThread,
} from '../types/phdTracking';
import { phdTrackingService } from '../services/phdTrackingService';

interface Props {
  candidate: PhdCandidateDetail;
  canManage: boolean;
  isDean: boolean;
  isAssistantDean: boolean;
  onRefresh: () => Promise<void>;
  onInstructionUpdated?: (thread: PhdInstructionThread) => void;
}

const CATEGORY_LABELS: Record<PhdDocumentCategory, string> = {
  QUALITY_CHECK_DOSSIER: 'Initial Record Check File',
  COMMITTEE_REVIEW_MINUTES: 'Committee Meeting Minutes',
  PLAGIARISM_REPORT: 'Plagiarism Check Report',
  DEAN_SUPPORTING: 'Dean Review Supporting Letter',
  VC_EOFFICE_PROOF: 'VC Office Approval Proof',
  THESIS_DISPATCH_PROOF: 'Thesis Sent Receipt / Proof',
  EXPERT_DISPATCH_PROOF: 'Expert Copy Sent Proof',
  EXPERT_REPORT: 'External Expert Evaluation Report',
  REPLACED_EXPERT_LATE_REPORT: 'Late Report (Replaced Expert)',
  DIRECTIVE_ATTACHMENT: 'Instruction Attachment',
  VIVA_SUPPORTING: 'VIVA Supporting Document',
  OTHER: 'Other Document',
};

const DOC_CATEGORIES: PhdDocumentCategory[] = [
  'QUALITY_CHECK_DOSSIER',
  'COMMITTEE_REVIEW_MINUTES',
  'PLAGIARISM_REPORT',
  'DEAN_SUPPORTING',
  'VC_EOFFICE_PROOF',
  'THESIS_DISPATCH_PROOF',
  'EXPERT_DISPATCH_PROOF',
  'EXPERT_REPORT',
  'REPLACED_EXPERT_LATE_REPORT',
  'DIRECTIVE_ATTACHMENT',
  'VIVA_SUPPORTING',
  'OTHER',
];

export const PhdAuthoritySharingPanel: React.FC<Props> = ({
  candidate,
  canManage,
  isDean,
  isAssistantDean,
  onRefresh,
  onInstructionUpdated,
}) => {
  const [busy, setBusy] = useState(false);
  const [replyingThreadId, setReplyingThreadId] = useState<string | null>(null);
  const [errMsg, setErrMsg] = useState<string | null>(null);
  const [okMsg, setOkMsg] = useState<string | null>(null);

  const [insForm, setInsForm] = useState({
    subject_title: '',
    priority: 'NORMAL' as PhdDirectivePriority,
    body: '',
    attachment_document_id: '',
  });
  const [replyBodies, setReplyBodies] = useState<Record<string, string>>({});
  const [noteForm, setNoteForm] = useState({
    remarks: '',
    activity_date: '',
    reference_number: '',
    supporting_document_id: '',
  });

  const [uploadForm, setUploadForm] = useState({
    category: (isDean ? 'DEAN_SUPPORTING' : isAssistantDean ? 'DIRECTIVE_ATTACHMENT' : 'QUALITY_CHECK_DOSSIER') as PhdDocumentCategory,
    document_group_key: 'general_doc',
    title: '',
  });
  const [uploadFile, setUploadFile] = useState<File | null>(null);

  const docOptions = candidate.documents || [];
  const canUpload = canManage || isDean || isAssistantDean;

  const handleIssueInstruction = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setErrMsg(null);
    setOkMsg(null);
    try {
      await phdTrackingService.issueInstruction(candidate.id, {
        subject_title: insForm.subject_title,
        priority: insForm.priority,
        body: insForm.body,
        attachment_document_id: insForm.attachment_document_id || null,
      });
      setInsForm({ subject_title: '', priority: 'NORMAL', body: '', attachment_document_id: '' });
      setOkMsg('Dean instruction posted.');
      await onRefresh();
    } catch (err: unknown) {
      setErrMsg(err instanceof Error ? err.message : 'Unable to post instruction.');
    } finally {
      setBusy(false);
    }
  };

  const handleReply = async (directiveId: string, statusUpdate?: PhdDirectiveStatus | null) => {
    const body = (replyBodies[directiveId] || '').trim();
    if (!body || replyingThreadId !== null || busy) return;
    setReplyingThreadId(directiveId);
    setErrMsg(null);
    setOkMsg(null);
    try {
      const updatedThread = await phdTrackingService.replyToInstruction(directiveId, {
        body,
        status_update: statusUpdate || null,
      });
      setReplyBodies((prev) => ({ ...prev, [directiveId]: '' }));
      onInstructionUpdated?.(updatedThread);
      setOkMsg('Response saved.');
      if (!onInstructionUpdated) {
        await onRefresh();
      }
    } catch (err: unknown) {
      setErrMsg(err instanceof Error ? err.message : 'Unable to save reply.');
    } finally {
      setReplyingThreadId(null);
    }
  };

  const handleNoteSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setErrMsg(null);
    setOkMsg(null);
    try {
      await phdTrackingService.recordManagerNote(candidate.id, {
        remarks: noteForm.remarks,
        activity_date: noteForm.activity_date || null,
        reference_number: noteForm.reference_number || null,
        supporting_document_id: noteForm.supporting_document_id || null,
      });
      setNoteForm({
        remarks: '',
        activity_date: '',
        reference_number: '',
        supporting_document_id: '',
      });
      setOkMsg('Manager process note added to dossier history.');
      await onRefresh();
    } catch (err: unknown) {
      setErrMsg(err instanceof Error ? err.message : 'Unable to record process note.');
    } finally {
      setBusy(false);
    }
  };

  const handleUpload = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!uploadFile) return;
    setBusy(true);
    setErrMsg(null);
    setOkMsg(null);
    try {
      await phdTrackingService.uploadDocument(candidate.id, {
        category: uploadForm.category,
        document_group_key: uploadForm.document_group_key,
        title: uploadForm.title,
        file: uploadFile,
      });
      setUploadForm((prev) => ({ ...prev, title: '' }));
      setUploadFile(null);
      setOkMsg('Document uploaded and versioned securely in private vault.');
      await onRefresh();
    } catch (err: unknown) {
      setErrMsg(err instanceof Error ? err.message : 'Unable to upload document.');
    } finally {
      setBusy(false);
    }
  };

  const handleDownload = async (doc: PhdDocumentItem) => {
    try {
      await phdTrackingService.downloadDocument(candidate.id, doc);
    } catch (err: unknown) {
      setErrMsg(err instanceof Error ? err.message : 'Download failed.');
    }
  };

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '1.25rem' }}>
      {errMsg && <div className="phd-banner-error">{errMsg}</div>}
      {okMsg && <div className="phd-banner-info">{okMsg}</div>}

      <div className="phd-split-grid">
        {isDean && (
          <Card title="Send Instruction" subtitle="Formal instruction to the cluster Assistant Dean">
            <form onSubmit={handleIssueInstruction} style={{ display: 'flex', flexDirection: 'column', gap: '0.7rem' }}>
              <div className="phd-form-grid">
                <div className="phd-field">
                  <label>Subject Title *</label>
                  <input
                    required
                    className="phd-input"
                    value={insForm.subject_title}
                    onChange={(e) => setInsForm({ ...insForm, subject_title: e.target.value })}
                  />
                </div>
                <div className="phd-field">
                  <label>Priority</label>
                  <select
                    className="phd-select"
                    value={insForm.priority}
                    onChange={(e) =>
                      setInsForm({
                        ...insForm,
                        priority: e.target.value as PhdDirectivePriority,
                      })
                    }
                  >
                    <option value="NORMAL">Normal</option>
                    <option value="HIGH">High</option>
                    <option value="URGENT">Urgent</option>
                  </select>
                </div>
              </div>
              <div className="phd-field">
                <label>Message *</label>
                <textarea
                  required
                  className="phd-textarea"
                  value={insForm.body}
                  onChange={(e) => setInsForm({ ...insForm, body: e.target.value })}
                />
              </div>
              <div>
                <Button type="submit" size="sm" isLoading={busy}>
                  Send Instruction
                </Button>
              </div>
            </form>
          </Card>
        )}

        {canManage && (
          <Card title="Add Process Update Note" subtitle="Shared note added to the candidate activity history">
            <form onSubmit={handleNoteSubmit} style={{ display: 'flex', flexDirection: 'column', gap: '0.7rem' }}>
              <div className="phd-form-grid">
                <div className="phd-field">
                  <label>Activity Date</label>
                  <input
                    type="date"
                    className="phd-input"
                    value={noteForm.activity_date}
                    onChange={(e) => setNoteForm({ ...noteForm, activity_date: e.target.value })}
                  />
                </div>
                <div className="phd-field">
                  <label>Reference No.</label>
                  <input
                    className="phd-input"
                    value={noteForm.reference_number}
                    onChange={(e) => setNoteForm({ ...noteForm, reference_number: e.target.value })}
                  />
                </div>
              </div>
              <div className="phd-field">
                <label>Update / Remark *</label>
                <textarea
                  required
                  className="phd-textarea"
                  value={noteForm.remarks}
                  onChange={(e) => setNoteForm({ ...noteForm, remarks: e.target.value })}
                />
              </div>
              <div>
                <Button type="submit" size="sm" isLoading={busy}>
                  Record Note
                </Button>
              </div>
            </form>
          </Card>
        )}
      </div>

      <Card title={`Dean <-> Assistant Dean Instructions (${candidate.instructions.length})`}>
        {candidate.instructions.length === 0 ? (
          <EmptyState
            title="No Instruction Threads"
            description="Dean instructions and cluster Assistant Dean updates will appear here."
          />
        ) : (
          <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
            {candidate.instructions.map((ins) => (
              <div
                key={ins.id}
                style={{
                  border: '1px solid #cbd5e1',
                  borderRadius: '8px',
                  padding: '0.9rem',
                  background: '#ffffff',
                }}
              >
                <div style={{ display: 'flex', justifyContent: 'space-between', flexWrap: 'wrap', gap: '0.5rem' }}>
                  <div>
                    <strong>{ins.subject_title}</strong>{' '}
                    <span style={{ fontSize: '0.78rem', color: '#64748b' }}>({ins.directive_code})</span>
                  </div>
                  <div style={{ display: 'flex', gap: '0.4rem' }}>
                    <Badge size="sm" variant={ins.priority === 'URGENT' ? 'danger' : 'gold'}>
                      {ins.priority}
                    </Badge>
                    <Badge size="sm" variant={ins.status === 'CLOSED' ? 'neutral' : 'teal'}>
                      {ins.status}
                    </Badge>
                  </div>
                </div>
                <div style={{ fontSize: '0.78rem', color: '#64748b', marginTop: '0.2rem' }}>
                  From: {ins.initiated_by_name_snapshot} • To: {ins.target_name_snapshot || 'Cluster Assistant Dean'}
                </div>

                <div style={{ display: 'flex', flexDirection: 'column', gap: '0.5rem', marginTop: '0.75rem' }}>
                  {ins.messages.map((m) => (
                    <div
                      key={m.id}
                      style={{
                        background: '#f8fafc',
                        borderRadius: '6px',
                        padding: '0.55rem 0.75rem',
                        fontSize: '0.85rem',
                      }}
                    >
                      <div style={{ fontWeight: 600, fontSize: '0.78rem', color: '#334155' }}>
                        {m.sender_name_snapshot} ({m.sender_role_snapshot}) • {formatDateIST(m.created_at)}
                      </div>
                      <div style={{ marginTop: '0.2rem' }}>{m.body}</div>
                    </div>
                  ))}
                </div>

                {(isDean || isAssistantDean) && ins.status !== 'CLOSED' && (
                  <div style={{ marginTop: '0.75rem', display: 'flex', gap: '0.5rem', flexWrap: 'wrap' }}>
                    <input
                      className="phd-input"
                      style={{ flex: 1, minWidth: '220px' }}
                      placeholder="Write a response or status update..."
                      disabled={busy || replyingThreadId !== null}
                      value={replyBodies[ins.id] || ''}
                      onChange={(e) =>
                        setReplyBodies((prev) => ({ ...prev, [ins.id]: e.target.value }))
                      }
                    />
                    <Button
                      size="sm"
                      variant="primary"
                      isLoading={replyingThreadId === ins.id}
                      disabled={busy || replyingThreadId !== null || !(replyBodies[ins.id] || '').trim()}
                      onClick={() => void handleReply(ins.id)}
                    >
                      Send Reply
                    </Button>
                    {isDean && (
                      <Button
                        size="sm"
                        variant="outline"
                        isLoading={replyingThreadId === ins.id}
                        disabled={busy || replyingThreadId !== null || !(replyBodies[ins.id] || '').trim()}
                        onClick={() => void handleReply(ins.id, 'CLOSED')}
                      >
                        Close Thread
                      </Button>
                    )}
                  </div>
                )}
              </div>
            ))}
          </div>
        )}
      </Card>

      <Card
        title={`Documents (${docOptions.length})`}
        subtitle="Versioned candidate documents accessible only to authorized university officials"
      >
        {canUpload && (
          <form onSubmit={handleUpload} style={{ display: 'flex', flexDirection: 'column', gap: '0.7rem', marginBottom: '1rem' }}>
            <div className="phd-form-grid">
              <div className="phd-field">
                <label>Category *</label>
                <select
                  className="phd-select"
                  value={uploadForm.category}
                  onChange={(e) =>
                    setUploadForm({
                      ...uploadForm,
                      category: e.target.value as PhdDocumentCategory,
                    })
                  }
                >
                  {(isAssistantDean
                    ? (['DIRECTIVE_ATTACHMENT', 'OTHER'] as PhdDocumentCategory[])
                    : isDean
                    ? (['DEAN_SUPPORTING', 'VC_EOFFICE_PROOF', 'DIRECTIVE_ATTACHMENT', 'OTHER'] as PhdDocumentCategory[])
                    : DOC_CATEGORIES
                  ).map((cat) => (
                    <option key={cat} value={cat}>
                      {CATEGORY_LABELS[cat] || cat}
                    </option>
                  ))}
                </select>
              </div>
              <div className="phd-field">
                <label>Supporting Document Name / Key *</label>
                <input
                  required
                  className="phd-input"
                  value={uploadForm.document_group_key}
                  onChange={(e) =>
                    setUploadForm({ ...uploadForm, document_group_key: e.target.value })
                  }
                />
              </div>
              <div className="phd-field">
                <label>Document Title *</label>
                <input
                  required
                  className="phd-input"
                  value={uploadForm.title}
                  onChange={(e) => setUploadForm({ ...uploadForm, title: e.target.value })}
                />
              </div>
              <div className="phd-field">
                <label>File (PDF / DOCX / PNG / JPG) *</label>
                <input
                  required
                  type="file"
                  accept=".pdf,.docx,.png,.jpg,.jpeg"
                  onChange={(e) => setUploadFile(e.target.files?.[0] || null)}
                />
              </div>
            </div>
            <div>
              <Button type="submit" size="sm" isLoading={busy}>
                Upload Document
              </Button>
            </div>
          </form>
        )}

        {docOptions.length === 0 ? (
          <EmptyState title="No Documents Uploaded" description="Supporting proofs, minutes, and reports appear here." />
        ) : (
          <table className="phd-table">
            <thead>
              <tr>
                <th>Title</th>
                <th>Category</th>
                <th>Version</th>
                <th>Uploaded By</th>
                <th>Action</th>
              </tr>
            </thead>
            <tbody>
              {docOptions.map((d) => (
                <tr key={d.id}>
                  <td>
                    <div style={{ fontWeight: 600 }}>{d.title}</div>
                    <div style={{ fontSize: '0.78rem', color: '#64748b' }}>
                      {d.original_filename} ({Math.max(1, Math.round(d.file_size_bytes / 1024))} KB)
                    </div>
                  </td>
                  <td>{CATEGORY_LABELS[d.category] || d.category}</td>
                  <td>
                    v{d.version_number}{' '}
                    {d.is_current && <Badge variant="success" size="sm">Current</Badge>}
                  </td>
                  <td style={{ fontSize: '0.82rem' }}>
                    {d.uploaded_by_role_snapshot} • {formatDateIST(d.created_at)}
                  </td>
                  <td>
                    <Button size="sm" variant="outline" onClick={() => void handleDownload(d)}>
                      Download
                    </Button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </Card>
    </div>
  );
};
