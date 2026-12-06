import React, { useMemo, useState } from 'react';
import { Badge, Button, Card, EmptyState, Modal } from '@vyasa/ui';
import {
  PhdCandidateDetail,
  PhdEvaluationRecommendation,
  PhdEvaluationReportStatus,
  PhdExpertSlotItem,
} from '../types/phdTracking';
import { phdTrackingService } from '../services/phdTrackingService';

interface Props {
  candidate: PhdCandidateDetail;
  canManage: boolean;
  onRefresh: () => Promise<void>;
}

export const PhdExpertsAndVivaPanel: React.FC<Props> = ({ candidate, canManage, onRefresh }) => {
  const [busy, setBusy] = useState(false);
  const [errMsg, setErrMsg] = useState<string | null>(null);
  const [okMsg, setOkMsg] = useState<string | null>(null);

  const [dispatchForm, setDispatchForm] = useState({
    thesis_sent_date: candidate.thesis_sent_date || '',
    thesis_dispatch_reference: candidate.thesis_dispatch_reference || '',
    thesis_dispatch_document_id: candidate.thesis_dispatch_document_id || '',
    thesis_dispatch_remarks: candidate.thesis_dispatch_remarks || '',
  });

  const [expertModalSlot, setExpertModalSlot] = useState<1 | 2 | 3 | null>(null);
  const [expertForm, setExpertForm] = useState({
    expert_name: '',
    expert_designation: '',
    expert_institution: '',
    expert_email: '',
    expert_phone: '',
    expert_specialization: '',
    dispatch_date: candidate.thesis_sent_date || '',
    dispatch_reference: '',
    dispatch_document_id: '',
    replacement_reason: '',
  });

  const [reportTarget, setReportTarget] = useState<PhdExpertSlotItem | null>(null);
  const [reportForm, setReportForm] = useState({
    report_status: 'RECEIVED' as PhdEvaluationReportStatus,
    report_received_date: '',
    recommendation: 'RECOMMENDED_FOR_AWARD' as PhdEvaluationRecommendation,
    remarks: '',
    correction_reason: '',
    report_document_id: '',
    late_report_received_date: '',
    late_report_document_id: '',
    late_report_remarks: '',
  });

  const [vivaForm, setVivaForm] = useState({
    selected_expert_assignment_id: '',
    viva_date: '',
    viva_venue_or_mode: '',
    remarks: '',
    change_reason: '',
    supporting_document_id: '',
  });

  const currentSlots = useMemo(
    () => candidate.expert_slots.filter((s) => s.is_current).sort((a, b) => a.slot_number - b.slot_number),
    [candidate.expert_slots]
  );

  const replacedSlots = useMemo(
    () => candidate.expert_slots.filter((s) => !s.is_current),
    [candidate.expert_slots]
  );

  const receivedActiveExperts = useMemo(
    () => currentSlots.filter((s) => s.evaluation?.report_status === 'RECEIVED'),
    [currentSlots]
  );

  const canRecordViva = currentSlots.length === 3 && receivedActiveExperts.length === 3;
  const docOptions = candidate.documents || [];

  const handleDispatchSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setErrMsg(null);
    setOkMsg(null);
    try {
      await phdTrackingService.recordThesisDispatch(candidate.id, {
        thesis_sent_date: dispatchForm.thesis_sent_date,
        thesis_dispatch_reference: dispatchForm.thesis_dispatch_reference || null,
        thesis_dispatch_document_id: dispatchForm.thesis_dispatch_document_id || null,
        thesis_dispatch_remarks: dispatchForm.thesis_dispatch_remarks || null,
      });
      setOkMsg('Thesis dispatch details recorded.');
      await onRefresh();
    } catch (err: unknown) {
      setErrMsg(err instanceof Error ? err.message : 'Unable to save thesis dispatch.');
    } finally {
      setBusy(false);
    }
  };

  const openExpertModal = (slotNumber: 1 | 2 | 3) => {
    setExpertModalSlot(slotNumber);
    setExpertForm({
      expert_name: '',
      expert_designation: '',
      expert_institution: '',
      expert_email: '',
      expert_phone: '',
      expert_specialization: '',
      dispatch_date: candidate.thesis_sent_date || '',
      dispatch_reference: '',
      dispatch_document_id: '',
      replacement_reason: '',
    });
  };

  const handleExpertSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!expertModalSlot) return;
    setBusy(true);
    setErrMsg(null);
    setOkMsg(null);
    try {
      await phdTrackingService.assignOrReplaceExpert(candidate.id, {
        slot_number: expertModalSlot,
        expert_name: expertForm.expert_name,
        expert_designation: expertForm.expert_designation || null,
        expert_institution: expertForm.expert_institution,
        expert_email: expertForm.expert_email,
        expert_phone: expertForm.expert_phone || null,
        expert_specialization: expertForm.expert_specialization || null,
        dispatch_date: expertForm.dispatch_date,
        dispatch_reference: expertForm.dispatch_reference || null,
        dispatch_document_id: expertForm.dispatch_document_id || null,
        replacement_reason: expertForm.replacement_reason || null,
      });
      setExpertModalSlot(null);
      setOkMsg(`Expert slot ${expertModalSlot} updated.`);
      await onRefresh();
    } catch (err: unknown) {
      setErrMsg(err instanceof Error ? err.message : 'Unable to save expert assignment.');
    } finally {
      setBusy(false);
    }
  };

  const openReportModal = (slot: PhdExpertSlotItem) => {
    setReportTarget(slot);
    setReportForm({
      report_status: slot.is_current ? 'RECEIVED' : slot.evaluation?.report_status || 'SUPERSEDED_BY_REPLACEMENT',
      report_received_date: slot.evaluation?.report_received_date || '',
      recommendation: slot.evaluation?.recommendation || 'RECOMMENDED_FOR_AWARD',
      remarks: slot.evaluation?.remarks || '',
      correction_reason: '',
      report_document_id: slot.evaluation?.report_document_id || '',
      late_report_received_date: slot.evaluation?.late_report_received_date || '',
      late_report_document_id: slot.evaluation?.late_report_document_id || '',
      late_report_remarks: slot.evaluation?.late_report_remarks || '',
    });
  };

  const handleReportSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!reportTarget) return;
    setBusy(true);
    setErrMsg(null);
    setOkMsg(null);
    try {
      if (reportTarget.is_current) {
        await phdTrackingService.updateExpertReport(candidate.id, reportTarget.id, {
          report_status: reportForm.report_status,
          report_received_date:
            reportForm.report_status === 'RECEIVED' ? reportForm.report_received_date || null : null,
          recommendation:
            reportForm.report_status === 'RECEIVED' ? reportForm.recommendation : null,
          remarks: reportForm.remarks || null,
          correction_reason: reportForm.correction_reason || null,
          report_document_id: reportForm.report_document_id || null,
        });
      } else {
        await phdTrackingService.updateExpertReport(candidate.id, reportTarget.id, {
          report_status: 'SUPERSEDED_BY_REPLACEMENT',
          late_report_received_date: reportForm.late_report_received_date || null,
          late_report_document_id: reportForm.late_report_document_id || null,
          late_report_remarks: reportForm.late_report_remarks || null,
        });
      }
      setReportTarget(null);
      setOkMsg('Expert evaluation report updated.');
      await onRefresh();
    } catch (err: unknown) {
      setErrMsg(err instanceof Error ? err.message : 'Unable to update expert report.');
    } finally {
      setBusy(false);
    }
  };

  const handleVivaSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setErrMsg(null);
    setOkMsg(null);
    try {
      await phdTrackingService.recordVivaSchedule(candidate.id, {
        selected_expert_assignment_id: vivaForm.selected_expert_assignment_id,
        viva_date: vivaForm.viva_date,
        viva_venue_or_mode: vivaForm.viva_venue_or_mode || null,
        remarks: vivaForm.remarks || null,
        change_reason: vivaForm.change_reason || null,
        supporting_document_id: vivaForm.supporting_document_id || null,
      });
      setVivaForm({
        selected_expert_assignment_id: '',
        viva_date: '',
        viva_venue_or_mode: '',
        remarks: '',
        change_reason: '',
        supporting_document_id: '',
      });
      setOkMsg('VIVA examination schedule recorded.');
      await onRefresh();
    } catch (err: unknown) {
      setErrMsg(err instanceof Error ? err.message : 'Unable to record VIVA schedule.');
    } finally {
      setBusy(false);
    }
  };

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '1.25rem' }}>
      {errMsg && <div className="phd-banner-error">{errMsg}</div>}
      {okMsg && <div className="phd-banner-info">{okMsg}</div>}

      <Card
        title="Sent Details"
        subtitle="Record of when and how the thesis was sent externally"
      >
        {canManage ? (
          <form onSubmit={handleDispatchSave} style={{ display: 'flex', flexDirection: 'column', gap: '0.75rem' }}>
            <div className="phd-form-grid">
              <div className="phd-field">
                <label>Sent Date *</label>
                <input
                  required
                  type="date"
                  className="phd-input"
                  value={dispatchForm.thesis_sent_date}
                  onChange={(e) =>
                    setDispatchForm({ ...dispatchForm, thesis_sent_date: e.target.value })
                  }
                />
              </div>
              <div className="phd-field">
                <label>Reference Number</label>
                <input
                  className="phd-input"
                  value={dispatchForm.thesis_dispatch_reference}
                  onChange={(e) =>
                    setDispatchForm({
                      ...dispatchForm,
                      thesis_dispatch_reference: e.target.value,
                    })
                  }
                />
              </div>
              <div className="phd-field">
                <label>Supporting Document</label>
                <select
                  className="phd-select"
                  value={dispatchForm.thesis_dispatch_document_id}
                  onChange={(e) =>
                    setDispatchForm({
                      ...dispatchForm,
                      thesis_dispatch_document_id: e.target.value,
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
              <label>Remarks</label>
              <input
                className="phd-input"
                value={dispatchForm.thesis_dispatch_remarks}
                onChange={(e) =>
                  setDispatchForm({ ...dispatchForm, thesis_dispatch_remarks: e.target.value })
                }
              />
            </div>
            <div>
              <Button type="submit" size="sm" isLoading={busy}>
                Save Sent Details
              </Button>
            </div>
          </form>
        ) : (
          <dl className="phd-meta-dl">
            <div>
              <dt>Sent Date</dt>
              <dd>{candidate.thesis_sent_date || 'Not recorded'}</dd>
            </div>
            <div>
              <dt>Reference Number</dt>
              <dd>{candidate.thesis_dispatch_reference || '—'}</dd>
            </div>
            <div>
              <dt>Remarks</dt>
              <dd>{candidate.thesis_dispatch_remarks || '—'}</dd>
            </div>
          </dl>
        )}
      </Card>

      <Card
        title={`Expert Details (${receivedActiveExperts.length}/3 Active Reports Received)`}
        subtitle="Track expert assignments, replacements, and evaluation reports here."
      >
        <div className="phd-slot-grid">
          {([1, 2, 3] as const).map((slotNum) => {
            const active = currentSlots.find((s) => s.slot_number === slotNum);
            const ev = active?.evaluation;
            return (
              <div
                key={slotNum}
                style={{
                  border: '1px solid #cbd5e1',
                  borderRadius: '8px',
                  padding: '0.9rem',
                  background: '#ffffff',
                }}
              >
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.5rem' }}>
                  <strong>Expert Slot {slotNum}</strong>
                  {active ? (
                    ev?.report_status === 'RECEIVED' ? (
                      <Badge variant="success" size="sm">Report Received</Badge>
                    ) : active.is_overdue ? (
                      <Badge variant="danger" size="sm">Delayed ({active.days_pending}d)</Badge>
                    ) : (
                      <Badge variant="warning" size="sm">Waiting ({active.days_pending ?? 0}d)</Badge>
                    )
                  ) : (
                    <Badge variant="neutral" size="sm">Unassigned</Badge>
                  )}
                </div>

                {active ? (
                  <div style={{ fontSize: '0.85rem', display: 'flex', flexDirection: 'column', gap: '0.25rem' }}>
                    <div style={{ fontWeight: 600 }}>{active.expert_name}</div>
                    <div style={{ color: '#475569' }}>
                      {active.expert_designation ? `${active.expert_designation}, ` : ''}
                      {active.expert_institution}
                    </div>
                    <div style={{ color: '#64748b' }}>{active.expert_email}</div>
                    <div>Dispatched: {active.dispatch_date} (Seq #{active.assignment_sequence})</div>
                    {ev?.report_status === 'RECEIVED' && (
                      <div style={{ color: '#166534', fontWeight: 500 }}>
                        Received: {ev.report_received_date} • {ev.recommendation || 'Recorded'}
                      </div>
                    )}
                    {canManage && (
                      <div style={{ display: 'flex', gap: '0.5rem', marginTop: '0.5rem' }}>
                        <Button size="sm" variant="primary" onClick={() => openReportModal(active)}>
                          Update Report
                        </Button>
                        <Button size="sm" variant="outline" onClick={() => openExpertModal(slotNum)}>
                          Replace Expert
                        </Button>
                      </div>
                    )}
                  </div>
                ) : (
                  <div style={{ fontSize: '0.85rem', color: '#64748b' }}>
                    <p style={{ marginTop: 0 }}>No expert currently recorded in slot {slotNum}.</p>
                    {canManage && (
                      <Button size="sm" variant="outline" onClick={() => openExpertModal(slotNum)}>
                        + Assign Expert {slotNum}
                      </Button>
                    )}
                  </div>
                )}
              </div>
            );
          })}
        </div>
      </Card>

      {replacedSlots.length > 0 && (
        <Card title={`Previous Experts (${replacedSlots.length})`} subtitle="History of replaced expert assignments and late reports">
          <table className="phd-table">
            <thead>
              <tr>
                <th>Slot & Seq</th>
                <th>Expert</th>
                <th>Replacement Reason</th>
                <th>Late Report</th>
                <th>Action</th>
              </tr>
            </thead>
            <tbody>
              {replacedSlots.map((old) => (
                <tr key={old.id}>
                  <td>Slot {old.slot_number} (#{old.assignment_sequence})</td>
                  <td>
                    <div style={{ fontWeight: 600 }}>{old.expert_name}</div>
                    <div style={{ fontSize: '0.78rem', color: '#64748b' }}>{old.expert_institution}</div>
                  </td>
                  <td style={{ fontSize: '0.84rem' }}>{old.replacement_reason || '—'}</td>
                  <td style={{ fontSize: '0.82rem' }}>
                    {old.evaluation?.late_report_received_date
                      ? `Received ${old.evaluation.late_report_received_date}`
                      : 'None recorded'}
                  </td>
                  <td>
                    {canManage && (
                      <Button size="sm" variant="outline" onClick={() => openReportModal(old)}>
                        Archive Late Report
                      </Button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </Card>
      )}

      <Card
        title={`VIVA Details (${candidate.viva_schedules.length} records)`}
        subtitle="Enabled once all 3 active expert evaluation reports are received"
      >
        {!canRecordViva && (
          <div className="phd-banner-warn" style={{ marginBottom: '1rem' }}>
            Currently {receivedActiveExperts.length} of 3 active expert reports are marked{' '}
            <strong>received</strong>. VIVA details can be recorded once all 3 active reports are received.
          </div>
        )}

        {canManage && canRecordViva && (
          <form onSubmit={handleVivaSubmit} style={{ display: 'flex', flexDirection: 'column', gap: '0.75rem', marginBottom: '1rem' }}>
            <div className="phd-form-grid">
              <div className="phd-field">
                <label>Selected External Expert *</label>
                <select
                  required
                  className="phd-select"
                  value={vivaForm.selected_expert_assignment_id}
                  onChange={(e) =>
                    setVivaForm({ ...vivaForm, selected_expert_assignment_id: e.target.value })
                  }
                >
                  <option value="">Select Expert from 3 Received</option>
                  {receivedActiveExperts.map((ex) => (
                    <option key={ex.id} value={ex.id}>
                      Slot {ex.slot_number}: {ex.expert_name} ({ex.expert_institution})
                    </option>
                  ))}
                </select>
              </div>
              <div className="phd-field">
                <label>VIVA Date *</label>
                <input
                  required
                  type="date"
                  className="phd-input"
                  value={vivaForm.viva_date}
                  onChange={(e) => setVivaForm({ ...vivaForm, viva_date: e.target.value })}
                />
              </div>
              <div className="phd-field">
                <label>Venue / Mode</label>
                <input
                  className="phd-input"
                  placeholder="e.g. Hybrid / Senate Hall"
                  value={vivaForm.viva_venue_or_mode}
                  onChange={(e) =>
                    setVivaForm({ ...vivaForm, viva_venue_or_mode: e.target.value })
                  }
                />
              </div>
              <div className="phd-field">
                <label>Supporting Document</label>
                <select
                  className="phd-select"
                  value={vivaForm.supporting_document_id}
                  onChange={(e) =>
                    setVivaForm({ ...vivaForm, supporting_document_id: e.target.value })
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
              <label>{candidate.viva_schedules.length > 0 ? 'Reschedule / Change Reason & Remarks' : 'VIVA Remarks'}</label>
              <input
                className="phd-input"
                value={vivaForm.remarks}
                onChange={(e) =>
                  setVivaForm({
                    ...vivaForm,
                    remarks: e.target.value,
                    change_reason: e.target.value,
                  })
                }
              />
            </div>
            <div>
              <Button type="submit" size="sm" isLoading={busy}>
                {candidate.viva_schedules.length > 0 ? 'Record Updated VIVA' : 'Record VIVA Schedule'}
              </Button>
            </div>
          </form>
        )}

        {candidate.viva_schedules.length === 0 ? (
          <EmptyState title="No VIVA Recorded" description="VIVA details will appear here once recorded." />
        ) : (
          <table className="phd-table">
            <thead>
              <tr>
                <th>Seq</th>
                <th>VIVA Date</th>
                <th>Invited External Expert</th>
                <th>Venue & Remarks</th>
              </tr>
            </thead>
            <tbody>
              {candidate.viva_schedules.map((v) => (
                <tr key={v.id}>
                  <td>
                    #{v.reschedule_sequence}{' '}
                    {v.is_current && <Badge variant="success" size="sm">Current</Badge>}
                  </td>
                  <td style={{ fontWeight: 600 }}>{v.viva_date}</td>
                  <td>
                    <div>{v.selected_expert_name_snapshot}</div>
                    <div style={{ fontSize: '0.78rem', color: '#64748b' }}>
                      {v.selected_expert_institution_snapshot}
                    </div>
                  </td>
                  <td style={{ fontSize: '0.84rem' }}>
                    <div>{v.viva_venue_or_mode || '—'}</div>
                    {v.remarks && <div style={{ color: '#475569' }}>{v.remarks}</div>}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </Card>

      <Modal
        isOpen={expertModalSlot !== null}
        onClose={() => setExpertModalSlot(null)}
        className="vyasa-modal--lg"
        title={
          expertModalSlot && currentSlots.some((s) => s.slot_number === expertModalSlot)
            ? `Replace External Expert (Slot ${expertModalSlot})`
            : `Assign External Expert (Slot ${expertModalSlot || ''})`
        }
      >
        <form onSubmit={handleExpertSubmit} style={{ display: 'flex', flexDirection: 'column', gap: '0.75rem' }}>
          <div className="phd-form-grid">
            <div className="phd-field">
              <label>Expert Full Name *</label>
              <input
                required
                className="phd-input"
                value={expertForm.expert_name}
                onChange={(e) => setExpertForm({ ...expertForm, expert_name: e.target.value })}
              />
            </div>
            <div className="phd-field">
              <label>Designation</label>
              <input
                className="phd-input"
                value={expertForm.expert_designation}
                onChange={(e) =>
                  setExpertForm({ ...expertForm, expert_designation: e.target.value })
                }
              />
            </div>
            <div className="phd-field">
              <label>Institution *</label>
              <input
                required
                className="phd-input"
                value={expertForm.expert_institution}
                onChange={(e) =>
                  setExpertForm({ ...expertForm, expert_institution: e.target.value })
                }
              />
            </div>
            <div className="phd-field">
              <label>Email *</label>
              <input
                required
                type="email"
                className="phd-input"
                value={expertForm.expert_email}
                onChange={(e) => setExpertForm({ ...expertForm, expert_email: e.target.value })}
              />
            </div>
            <div className="phd-field">
              <label>Dispatch Date *</label>
              <input
                required
                type="date"
                className="phd-input"
                value={expertForm.dispatch_date}
                onChange={(e) => setExpertForm({ ...expertForm, dispatch_date: e.target.value })}
              />
            </div>
            <div className="phd-field">
              <label>Dispatch Reference</label>
              <input
                className="phd-input"
                value={expertForm.dispatch_reference}
                onChange={(e) =>
                  setExpertForm({ ...expertForm, dispatch_reference: e.target.value })
                }
              />
            </div>
          </div>
          {expertModalSlot && currentSlots.some((s) => s.slot_number === expertModalSlot) && (
            <div className="phd-field">
              <label>Replacement Reason *</label>
              <input
                required
                className="phd-input"
                value={expertForm.replacement_reason}
                onChange={(e) =>
                  setExpertForm({ ...expertForm, replacement_reason: e.target.value })
                }
              />
            </div>
          )}
          <div style={{ display: 'flex', justifyContent: 'flex-end', gap: '0.6rem' }}>
            <Button type="button" variant="outline" onClick={() => setExpertModalSlot(null)}>
              Cancel
            </Button>
            <Button type="submit" isLoading={busy}>
              Save Expert Slot
            </Button>
          </div>
        </form>
      </Modal>

      <Modal
        isOpen={reportTarget !== null}
        onClose={() => setReportTarget(null)}
        className="vyasa-modal--lg"
        title={
          reportTarget
            ? `${reportTarget.is_current ? 'Update Evaluation Report' : 'Archive Late Report'} — ${reportTarget.expert_name}`
            : 'Update Report'
        }
      >
        {reportTarget && (
          <form onSubmit={handleReportSubmit} style={{ display: 'flex', flexDirection: 'column', gap: '0.75rem' }}>
            {reportTarget.is_current ? (
              <>
                <div className="phd-form-grid">
                  <div className="phd-field">
                    <label>Report Status *</label>
                    <select
                      className="phd-select"
                      value={reportForm.report_status}
                      onChange={(e) =>
                        setReportForm({
                          ...reportForm,
                          report_status: e.target.value as PhdEvaluationReportStatus,
                        })
                      }
                    >
                      <option value="RECEIVED">Received</option>
                      <option value="PENDING">Pending</option>
                    </select>
                  </div>
                  {reportForm.report_status === 'RECEIVED' && (
                    <>
                      <div className="phd-field">
                        <label>Received Date *</label>
                        <input
                          required
                          type="date"
                          className="phd-input"
                          value={reportForm.report_received_date}
                          onChange={(e) =>
                            setReportForm({ ...reportForm, report_received_date: e.target.value })
                          }
                        />
                      </div>
                      <div className="phd-field">
                        <label>Recommendation</label>
                        <select
                          className="phd-select"
                          value={reportForm.recommendation}
                          onChange={(e) =>
                            setReportForm({
                              ...reportForm,
                              recommendation: e.target.value as PhdEvaluationRecommendation,
                            })
                          }
                        >
                          <option value="RECOMMENDED_FOR_AWARD">Recommended for Award</option>
                          <option value="MINOR_REVISION">Minor Revision</option>
                          <option value="MAJOR_REVISION">Major Revision</option>
                          <option value="NOT_RECOMMENDED">Not Recommended</option>
                          <option value="SEE_REMARKS">See Remarks</option>
                        </select>
                      </div>
                      <div className="phd-field">
                        <label>Report Vault Document</label>
                        <select
                          className="phd-select"
                          value={reportForm.report_document_id}
                          onChange={(e) =>
                            setReportForm({ ...reportForm, report_document_id: e.target.value })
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
                    </>
                  )}
                </div>
                <div className="phd-field">
                  <label>Remarks</label>
                  <textarea
                    className="phd-textarea"
                    value={reportForm.remarks}
                    onChange={(e) => setReportForm({ ...reportForm, remarks: e.target.value })}
                  />
                </div>
              </>
            ) : (
              <>
                <div className="phd-form-grid">
                  <div className="phd-field">
                    <label>Late Report Received Date *</label>
                    <input
                      required
                      type="date"
                      className="phd-input"
                      value={reportForm.late_report_received_date}
                      onChange={(e) =>
                        setReportForm({
                          ...reportForm,
                          late_report_received_date: e.target.value,
                        })
                      }
                    />
                  </div>
                  <div className="phd-field">
                    <label>Late Report Vault Document</label>
                    <select
                      className="phd-select"
                      value={reportForm.late_report_document_id}
                      onChange={(e) =>
                        setReportForm({
                          ...reportForm,
                          late_report_document_id: e.target.value,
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
                  <label>Archival Remarks</label>
                  <textarea
                    className="phd-textarea"
                    value={reportForm.late_report_remarks}
                    onChange={(e) =>
                      setReportForm({ ...reportForm, late_report_remarks: e.target.value })
                    }
                  />
                </div>
              </>
            )}
            <div style={{ display: 'flex', justifyContent: 'flex-end', gap: '0.6rem' }}>
              <Button type="button" variant="outline" onClick={() => setReportTarget(null)}>
                Cancel
              </Button>
              <Button type="submit" isLoading={busy}>
                Save Report Status
              </Button>
            </div>
          </form>
        )}
      </Modal>
    </div>
  );
};
