import React, { useCallback, useEffect, useState } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import {
  Badge,
  Button,
  Card,
  LoadingState,
  Modal,
  PageContainer,
  SectionHeading,
  formatDateIST,
} from '@vyasa/ui';
import { useAuth } from '../../../../context/AuthContext';
import { phdTrackingService } from '../services/phdTrackingService';
import {
  PhdCandidateDetail,
  PhdInstructionThread,
  PhdRoutingSubject,
} from '../types/phdTracking';
import { PhdStageBadge } from '../components/PhdStageBadge';
import { PhdTimelinePanel } from '../components/PhdTimelinePanel';
import { PhdExpertsAndVivaPanel } from '../components/PhdExpertsAndVivaPanel';
import { PhdAuthoritySharingPanel } from '../components/PhdAuthoritySharingPanel';
import '../components/phdTracking.css';

type DetailTab = 'overview' | 'timeline' | 'experts' | 'sharing';

export const PhdCandidateDetailPage: React.FC = () => {
  const { candidateId } = useParams<{ candidateId: string }>();
  const navigate = useNavigate();
  const { isManager, isDean, isAssistantDean, isViceChancellor } = useAuth();

  const [candidate, setCandidate] = useState<PhdCandidateDetail | null>(null);
  const [subjects, setSubjects] = useState<PhdRoutingSubject[]>([]);
  const [tab, setTab] = useState<DetailTab>('overview');
  const [loading, setLoading] = useState(true);
  const [errMsg, setErrMsg] = useState<string | null>(null);

  const [isEditOpen, setIsEditOpen] = useState(false);
  const [savingEdit, setSavingEdit] = useState(false);
  const [editForm, setEditForm] = useState({
    candidate_name: '',
    candidate_email: '',
    candidate_phone: '',
    thesis_title: '',
    subject_id: '',
    edit_reason: '',
  });

  const loadCandidate = useCallback(async () => {
    if (!candidateId) return;
    setLoading(true);
    setErrMsg(null);
    try {
      const data = await phdTrackingService.getCandidateDetail(candidateId);
      setCandidate(data);
    } catch (err: unknown) {
      setErrMsg(err instanceof Error ? err.message : 'Unable to load candidate dossier.');
    } finally {
      setLoading(false);
    }
  }, [candidateId]);

  useEffect(() => {
    void loadCandidate();
  }, [loadCandidate]);

  const handleInstructionUpdated = useCallback((updatedThread: PhdInstructionThread) => {
    setCandidate((prev) => {
      if (!prev) return prev;
      const exists = prev.instructions.some((ins) => ins.id === updatedThread.id);
      const instructions = exists
        ? prev.instructions.map((ins) => (ins.id === updatedThread.id ? updatedThread : ins))
        : [updatedThread, ...prev.instructions];
      return { ...prev, instructions };
    });
  }, []);

  const openEditModal = async () => {
    if (!candidate) return;
    setEditForm({
      candidate_name: candidate.candidate_name,
      candidate_email: candidate.candidate_email,
      candidate_phone: candidate.candidate_phone || '',
      thesis_title: candidate.thesis_title || '',
      subject_id: candidate.subject_id,
      edit_reason: '',
    });
    setIsEditOpen(true);
    try {
      const list = await phdTrackingService.listRoutingSubjects(true);
      setSubjects(list);
    } catch {
      // ignore optional subject list failure
    }
  };

  const handleSaveEdit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!candidate) return;
    setSavingEdit(true);
    setErrMsg(null);
    try {
      const updated = await phdTrackingService.updateCandidateMetadata(candidate.id, {
        expected_version: candidate.version,
        edit_reason: editForm.edit_reason || null,
        candidate_name: editForm.candidate_name,
        candidate_email: editForm.candidate_email,
        candidate_phone: editForm.candidate_phone || null,
        thesis_title: editForm.thesis_title || null,
        subject_id: editForm.subject_id || null,
      });
      setCandidate(updated);
      setIsEditOpen(false);
    } catch (err: unknown) {
      setErrMsg(err instanceof Error ? err.message : 'Unable to save dossier updates.');
    } finally {
      setSavingEdit(false);
    }
  };

  if (loading && !candidate) {
    return (
      <PageContainer fluid>
        <LoadingState message="Loading candidate record..." />
      </PageContainer>
    );
  }

  return (
    <PageContainer fluid>
      <div className="phd-module-wrap">
        <div className="phd-hero-row">
          <div>
            <SectionHeading
              eyebrow={`SAMIKSHA | CANDIDATE RECORD ${candidate?.case_code || ''}`}
              title={candidate ? candidate.candidate_name : 'Ph.D. Candidate Record'}
              description={
                candidate
                  ? `Reg. No: ${candidate.registration_number} • Subject: ${candidate.subject_name_snapshot}`
                  : undefined
              }
            />
            {candidate && (
              <div style={{ display: 'flex', gap: '0.5rem', flexWrap: 'wrap' }}>
                <PhdStageBadge stage={candidate.workflow_stage} size="md" />
                <Badge variant="neutral" size="sm">Revision {candidate.version}</Badge>
                {isViceChancellor && (
                  <Badge variant="gold" size="sm">Vice Chancellor Read-Only Overview</Badge>
                )}
              </div>
            )}
          </div>
          <div className="phd-hero-actions">
            <Button variant="outline" size="sm" onClick={() => navigate('/modules/sama-veda/phd')}>
              Process Overview
            </Button>
            <Button variant="outline" size="sm" onClick={() => navigate('/modules/sama-veda/phd/candidates')}>
              Candidate Register
            </Button>
            {isManager && candidate && candidate.workflow_stage !== 'CLOSED' && candidate.workflow_stage !== 'CANCELLED' && (
              <Button variant="primary" size="sm" onClick={() => void openEditModal()}>
                Edit Record Details
              </Button>
            )}
          </div>
        </div>

        {errMsg && <div className="phd-banner-error">{errMsg}</div>}

        {candidate && candidate.live_routing && !candidate.live_routing.is_routable && (
          <div className="phd-banner-warn">
            <strong>Subject Routing Notice:</strong> {candidate.live_routing.routing_issue_message}
          </div>
        )}

        {candidate && (
          <>
            <div className="phd-tabs-bar" role="tablist" aria-label="Candidate Record Sections">
              <button
                type="button"
                className={`phd-tab-btn ${tab === 'overview' ? 'is-active' : ''}`}
                onClick={() => setTab('overview')}
              >
                Overview
              </button>
              <button
                type="button"
                className={`phd-tab-btn ${tab === 'timeline' ? 'is-active' : ''}`}
                onClick={() => setTab('timeline')}
              >
                Progress & Timeline ({candidate.stage_history.length})
              </button>
              <button
                type="button"
                className={`phd-tab-btn ${tab === 'experts' ? 'is-active' : ''}`}
                onClick={() => setTab('experts')}
              >
                Sent Details, Experts & VIVA
              </button>
              <button
                type="button"
                className={`phd-tab-btn ${tab === 'sharing' ? 'is-active' : ''}`}
                onClick={() => setTab('sharing')}
              >
                Instructions & Documents ({candidate.documents.length})
              </button>
            </div>

            {tab === 'overview' && (
              <div className="phd-split-grid">
                <Card title="Candidate & Academic Details">
                  <dl className="phd-meta-dl">
                    <div>
                      <dt>Registration No.</dt>
                      <dd>{candidate.registration_number}</dd>
                    </div>
                    <div>
                      <dt>Enrollment No.</dt>
                      <dd>{candidate.enrollment_number || '—'}</dd>
                    </div>
                    <div>
                      <dt>Email / Phone</dt>
                      <dd>
                        {candidate.candidate_email}
                        {candidate.candidate_phone ? ` • ${candidate.candidate_phone}` : ''}
                      </dd>
                    </div>
                    <div>
                      <dt>Admission Batch & Mode</dt>
                      <dd>
                        {candidate.admission_batch} ({candidate.research_mode})
                      </dd>
                    </div>
                    <div>
                      <dt>Research Centre</dt>
                      <dd>{candidate.research_centre_name_snapshot}</dd>
                    </div>
                    <div>
                      <dt>Supervisor</dt>
                      <dd>
                        {candidate.supervisor_name_snapshot}
                        {candidate.supervisor_designation_snapshot
                          ? ` (${candidate.supervisor_designation_snapshot})`
                          : ''}
                      </dd>
                    </div>
                    <div style={{ gridColumn: '1 / -1' }}>
                      <dt>Thesis Title</dt>
                      <dd>{candidate.thesis_title || 'Not specified'}</dd>
                    </div>
                  </dl>
                </Card>

                <Card title="Subject Routing & Status">
                  <dl className="phd-meta-dl">
                    <div>
                      <dt>Subject</dt>
                      <dd>{candidate.subject_name_snapshot}</dd>
                    </div>
                    <div>
                      <dt>Subject Cluster</dt>
                      <dd>{candidate.live_routing?.cluster_name || 'Unmapped Cluster'}</dd>
                    </div>
                    <div>
                      <dt>Assigned Assistant Dean</dt>
                      <dd>{candidate.live_routing?.assistant_dean_name || 'Not Assigned'}</dd>
                    </div>
                    <div>
                      <dt>Sent Date</dt>
                      <dd>{candidate.thesis_sent_date || 'Not recorded'}</dd>
                    </div>
                    <div>
                      <dt>Last Updated (IST)</dt>
                      <dd>{formatDateIST(candidate.updated_at)}</dd>
                    </div>
                  </dl>
                </Card>
              </div>
            )}

            {tab === 'timeline' && (
              <PhdTimelinePanel
                candidate={candidate}
                canManage={isManager}
                canRecordDeanOrVc={isManager || isDean}
                onRefresh={loadCandidate}
              />
            )}

            {tab === 'experts' && (
              <PhdExpertsAndVivaPanel
                candidate={candidate}
                canManage={isManager}
                onRefresh={loadCandidate}
              />
            )}

            {tab === 'sharing' && (
              <PhdAuthoritySharingPanel
                candidate={candidate}
                canManage={isManager}
                isDean={isDean}
                isAssistantDean={isAssistantDean}
                onRefresh={loadCandidate}
                onInstructionUpdated={handleInstructionUpdated}
              />
            )}
          </>
        )}

        <Modal
          isOpen={isEditOpen}
          onClose={() => setIsEditOpen(false)}
          title="Update Candidate Record"
          className="vyasa-modal--lg"
        >
          <form onSubmit={handleSaveEdit} style={{ display: 'flex', flexDirection: 'column', gap: '0.75rem' }}>
            <div className="phd-form-grid">
              <div className="phd-field">
                <label>Candidate Name *</label>
                <input
                  required
                  className="phd-input"
                  value={editForm.candidate_name}
                  onChange={(e) => setEditForm({ ...editForm, candidate_name: e.target.value })}
                />
              </div>
              <div className="phd-field">
                <label>Email *</label>
                <input
                  required
                  type="email"
                  className="phd-input"
                  value={editForm.candidate_email}
                  onChange={(e) => setEditForm({ ...editForm, candidate_email: e.target.value })}
                />
              </div>
              <div className="phd-field">
                <label>Phone</label>
                <input
                  className="phd-input"
                  value={editForm.candidate_phone}
                  onChange={(e) => setEditForm({ ...editForm, candidate_phone: e.target.value })}
                />
              </div>
              {subjects.length > 0 && (
                <div className="phd-field">
                  <label>Subject</label>
                  <select
                    className="phd-select"
                    value={editForm.subject_id}
                    onChange={(e) => setEditForm({ ...editForm, subject_id: e.target.value })}
                  >
                    {subjects.map((s) => (
                      <option key={s.subject_id} value={s.subject_id}>
                        {s.subject_name}
                      </option>
                    ))}
                  </select>
                </div>
              )}
            </div>
            <div className="phd-field">
              <label>Thesis Title</label>
              <input
                className="phd-input"
                value={editForm.thesis_title}
                onChange={(e) => setEditForm({ ...editForm, thesis_title: e.target.value })}
              />
            </div>
            <div className="phd-field">
              <label>Update Note (Optional)</label>
              <input
                className="phd-input"
                placeholder="Reason for correction / update"
                value={editForm.edit_reason}
                onChange={(e) => setEditForm({ ...editForm, edit_reason: e.target.value })}
              />
            </div>
            <div style={{ display: 'flex', justifyContent: 'flex-end', gap: '0.6rem' }}>
              <Button type="button" variant="outline" onClick={() => setIsEditOpen(false)}>
                Cancel
              </Button>
              <Button type="submit" isLoading={savingEdit}>
                Save Changes
              </Button>
            </div>
          </form>
        </Modal>
      </div>
    </PageContainer>
  );
};
