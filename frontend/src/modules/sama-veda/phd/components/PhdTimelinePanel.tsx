import React, { useState } from 'react';
import { Badge, Button, Card, EmptyState, formatDateIST } from '@vyasa/ui';
import {
  PhdCandidateDetail,
  PhdCommitteeOutcome,
  PhdStep1ApprovalDecision,
  PhdVcEofficeStatus,
  PhdWorkflowStage,
} from '../types/phdTracking';
import { phdTrackingService } from '../services/phdTrackingService';
import { ALL_PHD_STAGES, PHD_STAGE_LABELS, PhdStageBadge } from './PhdStageBadge';

interface Props {
  candidate: PhdCandidateDetail;
  canManage: boolean;
  canRecordDeanOrVc: boolean;
  onRefresh: () => Promise<void>;
}

export const PhdTimelinePanel: React.FC<Props> = ({
  candidate,
  canManage,
  canRecordDeanOrVc,
  onRefresh,
}) => {
  const [busy, setBusy] = useState(false);
  const [errMsg, setErrMsg] = useState<string | null>(null);
  const [okMsg, setOkMsg] = useState<string | null>(null);

  const [stageForm, setStageForm] = useState({
    target_stage: candidate.workflow_stage,
    activity_date: '',
    reference_number: '',
    supporting_document_id: '',
    remarks: '',
  });

  const [committeeForm, setCommitteeForm] = useState({
    committee_name: '',
    meeting_date: '',
    review_outcome: 'RECOMMENDED' as PhdCommitteeOutcome,
    remarks: '',
    supporting_document_id: '',
  });

  const [deanForm, setDeanForm] = useState({
    decision: 'APPROVED' as PhdStep1ApprovalDecision,
    activity_date: '',
    submission_remarks: '',
    decision_remarks: '',
  });

  const [vcForm, setVcForm] = useState({
    eoffice_file_number: '',
    sent_to_vc_date: '',
    vc_status: 'VC_EOFFICE_PENDING' as PhdVcEofficeStatus,
    vc_decision_date: '',
    proof_document_id: '',
    initiation_remarks: '',
    decision_remarks: '',
  });

  const runAction = async (fn: () => Promise<void>, successText: string) => {
    setBusy(true);
    setErrMsg(null);
    setOkMsg(null);
    try {
      await fn();
      setOkMsg(successText);
      await onRefresh();
    } catch (err: unknown) {
      setErrMsg(err instanceof Error ? err.message : 'Unable to save timeline record.');
    } finally {
      setBusy(false);
    }
  };

  const handleManualStage = async (e: React.FormEvent) => {
    e.preventDefault();
    await runAction(async () => {
      await phdTrackingService.recordManualStageUpdate(candidate.id, {
        expected_version: candidate.version,
        target_stage: stageForm.target_stage,
        activity_date: stageForm.activity_date || null,
        reference_number: stageForm.reference_number || null,
        supporting_document_id: stageForm.supporting_document_id || null,
        remarks: stageForm.remarks,
      });
      setStageForm((prev) => ({ ...prev, reference_number: '', remarks: '' }));
    }, 'Process stage updated and logged.');
  };

  const handleCommittee = async (e: React.FormEvent) => {
    e.preventDefault();
    await runAction(async () => {
      await phdTrackingService.recordCommitteeReview(candidate.id, {
        committee_name: committeeForm.committee_name,
        meeting_date: committeeForm.meeting_date,
        review_outcome: committeeForm.review_outcome,
        remarks: committeeForm.remarks,
        supporting_document_id: committeeForm.supporting_document_id || null,
      });
      setCommitteeForm({
        committee_name: '',
        meeting_date: '',
        review_outcome: 'RECOMMENDED',
        remarks: '',
        supporting_document_id: '',
      });
    }, 'Committee / RAC record saved.');
  };

  const handleDean = async (e: React.FormEvent) => {
    e.preventDefault();
    await runAction(async () => {
      await phdTrackingService.recordDeanScrutiny(candidate.id, {
        decision: deanForm.decision,
        activity_date: deanForm.activity_date || null,
        submission_remarks: deanForm.submission_remarks || null,
        decision_remarks: deanForm.decision_remarks || null,
      });
      setDeanForm({
        decision: 'APPROVED',
        activity_date: '',
        submission_remarks: '',
        decision_remarks: '',
      });
    }, 'Dean scrutiny record logged.');
  };

  const handleVc = async (e: React.FormEvent) => {
    e.preventDefault();
    await runAction(async () => {
      await phdTrackingService.recordVcEoffice(candidate.id, {
        eoffice_file_number: vcForm.eoffice_file_number,
        sent_to_vc_date: vcForm.sent_to_vc_date,
        vc_status: vcForm.vc_status,
        vc_decision_date: vcForm.vc_decision_date || null,
        proof_document_id: vcForm.proof_document_id || null,
        initiation_remarks: vcForm.initiation_remarks || null,
        decision_remarks: vcForm.decision_remarks || null,
      });
      setVcForm({
        eoffice_file_number: '',
        sent_to_vc_date: '',
        vc_status: 'VC_EOFFICE_PENDING',
        vc_decision_date: '',
        proof_document_id: '',
        initiation_remarks: '',
        decision_remarks: '',
      });
    }, 'VC e-Office round saved.');
  };

  const docOptions = candidate.documents || [];

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '1.25rem' }}>
      {errMsg && <div className="phd-banner-error">{errMsg}</div>}
      {okMsg && <div className="phd-banner-info">{okMsg}</div>}

      {(canManage || canRecordDeanOrVc) && (
        <div className="phd-split-grid">
          {canManage && (
            <Card title="Update Progress" subtitle="Move to the next stage or record an offline activity">
              <form onSubmit={handleManualStage} style={{ display: 'flex', flexDirection: 'column', gap: '0.7rem' }}>
                <div className="phd-form-grid">
                  <div className="phd-field">
                    <label>Target Stage *</label>
                    <select
                      className="phd-select"
                      value={stageForm.target_stage}
                      onChange={(e) =>
                        setStageForm({
                          ...stageForm,
                          target_stage: e.target.value as PhdWorkflowStage,
                        })
                      }
                    >
                      {ALL_PHD_STAGES.map((st) => (
                        <option key={st} value={st}>
                          {PHD_STAGE_LABELS[st]}
                        </option>
                      ))}
                    </select>
                  </div>
                  <div className="phd-field">
                    <label>Activity Date</label>
                    <input
                      type="date"
                      className="phd-input"
                      value={stageForm.activity_date}
                      onChange={(e) => setStageForm({ ...stageForm, activity_date: e.target.value })}
                    />
                  </div>
                  <div className="phd-field">
                    <label>Reference / File No.</label>
                    <input
                      className="phd-input"
                      value={stageForm.reference_number}
                      onChange={(e) =>
                        setStageForm({ ...stageForm, reference_number: e.target.value })
                      }
                    />
                  </div>
                  <div className="phd-field">
                    <label>Supporting Document</label>
                    <select
                      className="phd-select"
                      value={stageForm.supporting_document_id}
                      onChange={(e) =>
                        setStageForm({ ...stageForm, supporting_document_id: e.target.value })
                      }
                    >
                      <option value="">None</option>
                      {docOptions.map((d) => (
                        <option key={d.id} value={d.id}>
                          {d.title} (v{d.version_number})
                        </option>
                      ))}
                    </select>
                  </div>
                </div>
                <div className="phd-field">
                  <label>Remarks *</label>
                  <textarea
                    required
                    className="phd-textarea"
                    value={stageForm.remarks}
                    onChange={(e) => setStageForm({ ...stageForm, remarks: e.target.value })}
                  />
                </div>
                <div>
                  <Button type="submit" size="sm" isLoading={busy}>
                    Update Stage
                  </Button>
                </div>
              </form>
            </Card>
          )}

          {canManage && (
            <Card title="Record RAC / Committee Meeting" subtitle="Log physical committee review outcomes">
              <form onSubmit={handleCommittee} style={{ display: 'flex', flexDirection: 'column', gap: '0.7rem' }}>
                <div className="phd-form-grid">
                  <div className="phd-field">
                    <label>Committee Name *</label>
                    <input
                      required
                      className="phd-input"
                      placeholder="e.g. DRC / RAC Committee"
                      value={committeeForm.committee_name}
                      onChange={(e) =>
                        setCommitteeForm({ ...committeeForm, committee_name: e.target.value })
                      }
                    />
                  </div>
                  <div className="phd-field">
                    <label>Meeting Date *</label>
                    <input
                      required
                      type="date"
                      className="phd-input"
                      value={committeeForm.meeting_date}
                      onChange={(e) =>
                        setCommitteeForm({ ...committeeForm, meeting_date: e.target.value })
                      }
                    />
                  </div>
                  <div className="phd-field">
                    <label>Outcome *</label>
                    <select
                      className="phd-select"
                      value={committeeForm.review_outcome}
                      onChange={(e) =>
                        setCommitteeForm({
                          ...committeeForm,
                          review_outcome: e.target.value as PhdCommitteeOutcome,
                        })
                      }
                    >
                      <option value="RECOMMENDED">Recommended</option>
                      <option value="RECOMMENDED_WITH_MODIFICATIONS">
                        Recommended with Modifications
                      </option>
                      <option value="DEFERRED">Deferred</option>
                      <option value="NOT_RECOMMENDED">Not Recommended</option>
                    </select>
                  </div>
                  <div className="phd-field">
                    <label>Minutes Document</label>
                    <select
                      className="phd-select"
                      value={committeeForm.supporting_document_id}
                      onChange={(e) =>
                        setCommitteeForm({
                          ...committeeForm,
                          supporting_document_id: e.target.value,
                        })
                      }
                    >
                      <option value="">None</option>
                      {docOptions.map((d) => (
                        <option key={d.id} value={d.id}>
                          {d.title} (v{d.version_number})
                        </option>
                      ))}
                    </select>
                  </div>
                </div>
                <div className="phd-field">
                  <label>Committee Remarks *</label>
                  <textarea
                    required
                    className="phd-textarea"
                    value={committeeForm.remarks}
                    onChange={(e) =>
                      setCommitteeForm({ ...committeeForm, remarks: e.target.value })
                    }
                  />
                </div>
                <div>
                  <Button type="submit" size="sm" isLoading={busy}>
                    Log Committee Review
                  </Button>
                </div>
              </form>
            </Card>
          )}

          {canRecordDeanOrVc && (
            <Card title="Record Dean Review" subtitle="Record the Dean's review decision from the physical file">
              <form onSubmit={handleDean} style={{ display: 'flex', flexDirection: 'column', gap: '0.7rem' }}>
                <div className="phd-form-grid">
                  <div className="phd-field">
                    <label>Decision *</label>
                    <select
                      className="phd-select"
                      value={deanForm.decision}
                      onChange={(e) =>
                        setDeanForm({
                          ...deanForm,
                          decision: e.target.value as PhdStep1ApprovalDecision,
                        })
                      }
                    >
                      <option value="PENDING">Sent / Under Review</option>
                      <option value="APPROVED">Approved by Dean</option>
                      <option value="RETURNED">Returned for Clarification</option>
                      <option value="REJECTED">Not Approved by Dean</option>
                    </select>
                  </div>
                  <div className="phd-field">
                    <label>Activity Date</label>
                    <input
                      type="date"
                      className="phd-input"
                      value={deanForm.activity_date}
                      onChange={(e) => setDeanForm({ ...deanForm, activity_date: e.target.value })}
                    />
                  </div>
                </div>
                <div className="phd-field">
                  <label>Remarks</label>
                  <textarea
                    className="phd-textarea"
                    value={deanForm.decision_remarks}
                    onChange={(e) =>
                      setDeanForm({ ...deanForm, decision_remarks: e.target.value })
                    }
                  />
                </div>
                <div>
                  <Button type="submit" size="sm" isLoading={busy}>
                    Save Dean Review
                  </Button>
                </div>
              </form>
            </Card>
          )}

          {canRecordDeanOrVc && (
            <Card title="Record VC Office Update" subtitle="Record status of the file sent to the Vice Chancellor's office">
              <form onSubmit={handleVc} style={{ display: 'flex', flexDirection: 'column', gap: '0.7rem' }}>
                <div className="phd-form-grid">
                  <div className="phd-field">
                    <label>Office File No. *</label>
                    <input
                      required
                      className="phd-input"
                      value={vcForm.eoffice_file_number}
                      onChange={(e) =>
                        setVcForm({ ...vcForm, eoffice_file_number: e.target.value })
                      }
                    />
                  </div>
                  <div className="phd-field">
                    <label>Sent to VC Date *</label>
                    <input
                      required
                      type="date"
                      className="phd-input"
                      value={vcForm.sent_to_vc_date}
                      onChange={(e) => setVcForm({ ...vcForm, sent_to_vc_date: e.target.value })}
                    />
                  </div>
                  <div className="phd-field">
                    <label>VC Office Status *</label>
                    <select
                      className="phd-select"
                      value={vcForm.vc_status}
                      onChange={(e) =>
                        setVcForm({
                          ...vcForm,
                          vc_status: e.target.value as PhdVcEofficeStatus,
                        })
                      }
                    >
                      <option value="VC_EOFFICE_PENDING">With VC Office</option>
                      <option value="VC_APPROVED">VC Approved (Proof Required)</option>
                      <option value="VC_RETURNED">Returned by VC Office</option>
                      <option value="VC_REJECTED">Not Approved by VC</option>
                    </select>
                  </div>
                  <div className="phd-field">
                    <label>Decision Date</label>
                    <input
                      type="date"
                      className="phd-input"
                      value={vcForm.vc_decision_date}
                      onChange={(e) =>
                        setVcForm({ ...vcForm, vc_decision_date: e.target.value })
                      }
                    />
                  </div>
                  <div className="phd-field">
                    <label>VC Approval Proof Document</label>
                    <select
                      className="phd-select"
                      value={vcForm.proof_document_id}
                      onChange={(e) =>
                        setVcForm({ ...vcForm, proof_document_id: e.target.value })
                      }
                    >
                      <option value="">Select Proof Document</option>
                      {docOptions.map((d) => (
                        <option key={d.id} value={d.id}>
                          {d.title} (v{d.version_number})
                        </option>
                      ))}
                    </select>
                  </div>
                </div>
                <div className="phd-field">
                  <label>Remarks</label>
                  <textarea
                    className="phd-textarea"
                    value={vcForm.decision_remarks || vcForm.initiation_remarks}
                    onChange={(e) =>
                      setVcForm({
                        ...vcForm,
                        initiation_remarks: e.target.value,
                        decision_remarks: e.target.value,
                      })
                    }
                  />
                </div>
                <div>
                  <Button type="submit" size="sm" isLoading={busy}>
                    Save VC Office Record
                  </Button>
                </div>
              </form>
            </Card>
          )}
        </div>
      )}

      <div className="phd-split-grid">
        <Card title={`Committee Reviews (${candidate.committee_reviews.length})`}>
          {candidate.committee_reviews.length === 0 ? (
            <EmptyState title="No committee reviews yet" description="No committee meetings recorded yet." />
          ) : (
            <table className="phd-table">
              <thead>
                <tr>
                  <th>Cycle & Committee</th>
                  <th>Date</th>
                  <th>Outcome & Remarks</th>
                </tr>
              </thead>
              <tbody>
                {candidate.committee_reviews.map((r) => (
                  <tr key={r.id}>
                    <td>
                      <div style={{ fontWeight: 600 }}>#{r.review_cycle_number} {r.committee_name}</div>
                    </td>
                    <td>{r.meeting_date}</td>
                    <td>
                      <Badge size="sm" variant="info">{r.review_outcome}</Badge>
                      <div style={{ fontSize: '0.82rem', marginTop: '0.2rem' }}>{r.remarks}</div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </Card>

        <Card title={`VC Office Records (${candidate.vc_eoffice_records.length})`}>
          {candidate.vc_eoffice_records.length === 0 ? (
            <EmptyState title="No VC office records yet" description="No VC office file movements recorded yet." />
          ) : (
            <table className="phd-table">
              <thead>
                <tr>
                  <th>Record & File No.</th>
                  <th>Status</th>
                  <th>Dates & Remarks</th>
                </tr>
              </thead>
              <tbody>
                {candidate.vc_eoffice_records.map((v) => (
                  <tr key={v.id}>
                    <td>
                      <div style={{ fontWeight: 600 }}>Entry #{v.eoffice_round_number}</div>
                      <div style={{ fontSize: '0.8rem', color: '#475569' }}>{v.eoffice_file_number}</div>
                    </td>
                    <td>
                      <Badge
                        size="sm"
                        variant={
                          v.vc_status === 'VC_APPROVED'
                            ? 'success'
                            : v.vc_status === 'VC_REJECTED'
                            ? 'danger'
                            : 'gold'
                        }
                      >
                        {v.vc_status}
                      </Badge>
                    </td>
                    <td style={{ fontSize: '0.82rem' }}>
                      <div>Sent: {v.sent_to_vc_date}</div>
                      {v.vc_decision_date && <div>Decision: {v.vc_decision_date}</div>}
                      {v.decision_remarks && <div>{v.decision_remarks}</div>}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </Card>
      </div>

      <Card title={`Activity History (${candidate.stage_history.length})`}>
        <table className="phd-table">
          <thead>
            <tr>
              <th>Timestamp (IST)</th>
              <th>Action</th>
              <th>Transition</th>
              <th>Actor</th>
              <th>Remarks</th>
            </tr>
          </thead>
          <tbody>
            {candidate.stage_history.map((h) => (
              <tr key={h.id}>
                <td style={{ fontSize: '0.8rem' }}>{formatDateIST(h.created_at)}</td>
                <td>
                  <Badge variant="neutral" size="sm">{h.action_name}</Badge>
                </td>
                <td>
                  {h.from_stage ? `${h.from_stage} -> ` : ''}
                  <PhdStageBadge stage={h.to_stage} />
                </td>
                <td style={{ fontSize: '0.82rem' }}>
                  <div>{h.actor_name_snapshot}</div>
                  <div style={{ color: '#64748b' }}>{h.actor_role_snapshot}</div>
                </td>
                <td style={{ fontSize: '0.84rem' }}>{h.remarks || '—'}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </Card>
    </div>
  );
};
