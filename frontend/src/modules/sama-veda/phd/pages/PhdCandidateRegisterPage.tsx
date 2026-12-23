import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { Link, useNavigate, useSearchParams } from 'react-router-dom';
import {
  Badge,
  Button,
  Modal,
  PageContainer,
  SectionHeading,
  TableCard,
  formatDateIST,
} from '@vyasa/ui';
import { useAuth } from '../../../../context/AuthContext';
import { phdTrackingService } from '../services/phdTrackingService';
import {
  PhdCandidateSummary,
  PhdResearchCentre,
  PhdResearchMode,
  PhdRoutingSubject,
  PhdSupervisor,
  PhdWorkflowStage,
} from '../types/phdTracking';
import { ALL_PHD_STAGES, PHD_STAGE_LABELS, PhdStageBadge } from '../components/PhdStageBadge';
import '../components/phdTracking.css';

export const PhdCandidateRegisterPage: React.FC = () => {
  const navigate = useNavigate();
  const [searchParams, setSearchParams] = useSearchParams();
  const { isManager } = useAuth();

  const [candidates, setCandidates] = useState<PhdCandidateSummary[]>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [totalPages, setTotalPages] = useState(1);
  const [search, setSearch] = useState('');
  const [stageFilter, setStageFilter] = useState<PhdWorkflowStage | ''>('');
  const [batchFilter, setBatchFilter] = useState('');
  const [loading, setLoading] = useState(true);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const [subjects, setSubjects] = useState<PhdRoutingSubject[]>([]);
  const [centres, setCentres] = useState<PhdResearchCentre[]>([]);
  const [supervisors, setSupervisors] = useState<PhdSupervisor[]>([]);
  const [isCreateOpen, setIsCreateOpen] = useState(searchParams.get('create') === '1');
  const [creating, setCreating] = useState(false);
  const [createError, setCreateError] = useState<string | null>(null);

  const [form, setForm] = useState({
    registration_number: '',
    enrollment_number: '',
    candidate_name: '',
    candidate_email: '',
    candidate_phone: '',
    subject_id: '',
    research_centre_id: '',
    research_centre_name_snapshot: '',
    supervisor_id: '',
    supervisor_name_snapshot: '',
    supervisor_email_snapshot: '',
    supervisor_designation_snapshot: '',
    co_supervisor_name: '',
    admission_batch: '2026',
    admission_date: '',
    research_mode: 'FULL_TIME' as PhdResearchMode,
    thesis_title: '',
  });

  const loadCandidates = useCallback(async () => {
    setLoading(true);
    setErrorMsg(null);
    try {
      const res = await phdTrackingService.listCandidates({
        page,
        page_size: 20,
        search: search.trim() || undefined,
        workflow_stage: stageFilter || undefined,
        admission_batch: batchFilter.trim() || undefined,
      });
      setCandidates(res.items || []);
      setTotal(res.total || 0);
      setTotalPages(Math.max(1, res.total_pages || 1));
    } catch (err: unknown) {
      setErrorMsg(err instanceof Error ? err.message : 'Unable to fetch Ph.D. candidate register.');
    } finally {
      setLoading(false);
    }
  }, [page, search, stageFilter, batchFilter]);

  useEffect(() => {
    void loadCandidates();
  }, [loadCandidates]);

  useEffect(() => {
    if (!isCreateOpen) return;
    let active = true;
    void (async () => {
      try {
        const [subjList, centrePage, supPage] = await Promise.all([
          phdTrackingService.listRoutingSubjects(true),
          phdTrackingService.listResearchCentres({ active_only: true, page_size: 100 }),
          phdTrackingService.listSupervisors({ active_only: true, page_size: 100 }),
        ]);
        if (!active) return;
        setSubjects(subjList);
        setCentres(centrePage.items || []);
        setSupervisors(supPage.items || []);
      } catch {
        // Optional dropdown preload failure handled on manual inputs
      }
    })();
    return () => {
      active = false;
    };
  }, [isCreateOpen]);

  const selectedRouting = useMemo(
    () => subjects.find((s) => s.subject_id === form.subject_id) || null,
    [subjects, form.subject_id]
  );

  const closeCreateModal = () => {
    setIsCreateOpen(false);
    if (searchParams.get('create')) {
      setSearchParams({});
    }
  };

  const handleCreateSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setCreateError(null);
    setCreating(true);
    try {
      const created = await phdTrackingService.createCandidate({
        registration_number: form.registration_number,
        enrollment_number: form.enrollment_number || null,
        candidate_name: form.candidate_name,
        candidate_email: form.candidate_email,
        candidate_phone: form.candidate_phone || null,
        subject_id: form.subject_id,
        research_centre_id: form.research_centre_id || null,
        research_centre_name_snapshot: form.research_centre_id
          ? null
          : form.research_centre_name_snapshot || null,
        supervisor_id: form.supervisor_id || null,
        supervisor_name_snapshot: form.supervisor_id ? null : form.supervisor_name_snapshot || null,
        supervisor_email_snapshot: form.supervisor_id
          ? null
          : form.supervisor_email_snapshot || null,
        supervisor_designation_snapshot: form.supervisor_id
          ? null
          : form.supervisor_designation_snapshot || null,
        co_supervisor_name: form.co_supervisor_name || null,
        admission_batch: form.admission_batch,
        admission_date: form.admission_date || null,
        research_mode: form.research_mode,
        thesis_title: form.thesis_title || null,
      });
      closeCreateModal();
      navigate(`/modules/sama-veda/phd/candidates/${created.id}`);
    } catch (err: unknown) {
      setCreateError(err instanceof Error ? err.message : 'Unable to create candidate record.');
    } finally {
      setCreating(false);
    }
  };

  return (
    <PageContainer fluid>
      <div className="phd-module-wrap">
        <div className="phd-hero-row">
          <div>
            <SectionHeading
              eyebrow="SAMIKSHA | PH.D. CANDIDATE REGISTER"
              title="Ph.D. Candidate Register"
              description="Central university register to record and follow every Ph.D. candidate's progress."
            />
          </div>
          <div className="phd-hero-actions">
            <Button variant="outline" size="sm" onClick={() => navigate('/modules/sama-veda/phd')}>
              Process Overview
            </Button>
            <Button variant="outline" size="sm" onClick={() => navigate('/modules/anveshan/supervisors')}>
              SHODHSETU Directories
            </Button>
            {isManager && (
              <Button variant="primary" size="sm" onClick={() => setIsCreateOpen(true)}>
                + Add Candidate Record
              </Button>
            )}
          </div>
        </div>

        <div className="phd-kpi-card" style={{ padding: '0.9rem 1rem' }}>
          <div className="phd-form-grid">
            <div className="phd-field">
              <label>Search Name / Reg. No. / Reference</label>
              <input
                className="phd-input"
                placeholder="e.g. PHD/2026 or Sharma..."
                value={search}
                onChange={(e) => {
                  setSearch(e.target.value);
                  setPage(1);
                }}
              />
            </div>
            <div className="phd-field">
              <label>Current Stage</label>
              <select
                className="phd-select"
                value={stageFilter}
                onChange={(e) => {
                  setStageFilter(e.target.value as PhdWorkflowStage | '');
                  setPage(1);
                }}
              >
                <option value="">All Stages</option>
                {ALL_PHD_STAGES.map((st) => (
                  <option key={st} value={st}>
                    {PHD_STAGE_LABELS[st]}
                  </option>
                ))}
              </select>
            </div>
            <div className="phd-field">
              <label>Admission Batch</label>
              <input
                className="phd-input"
                placeholder="e.g. 2026"
                value={batchFilter}
                onChange={(e) => {
                  setBatchFilter(e.target.value);
                  setPage(1);
                }}
              />
            </div>
          </div>
        </div>

        {errorMsg && <div className="phd-banner-error">{errorMsg}</div>}

        <TableCard
          title={`Candidate Records (${total})`}
          subtitle="Click a candidate name to view progress, expert reports, instructions, and supporting documents"
          loading={loading}
          isEmpty={!loading && candidates.length === 0}
          emptyTitle="No matching candidate records"
          emptyDescription="Adjust filters or add a new Ph.D. candidate record."
        >
          <table className="phd-table">
            <thead>
              <tr>
                <th>Reference & Reg. No.</th>
                <th>Candidate</th>
                <th>Subject & Assistant Dean</th>
                <th>Centre & Supervisor</th>
                <th>Current Stage</th>
                <th>Thesis Sent / Updated</th>
              </tr>
            </thead>
            <tbody>
              {candidates.map((cand) => (
                <tr key={cand.id}>
                  <td>
                    <Link
                      to={`/modules/sama-veda/phd/candidates/${cand.id}`}
                      style={{ fontWeight: 700, color: '#7c2d12' }}
                    >
                      {cand.case_code}
                    </Link>
                    <div style={{ fontSize: '0.78rem', color: '#475569' }}>
                      {cand.registration_number}
                    </div>
                  </td>
                  <td>
                    <Link to={`/modules/sama-veda/phd/candidates/${cand.id}`} style={{ fontWeight: 600 }}>
                      {cand.candidate_name}
                    </Link>
                    <div style={{ fontSize: '0.78rem', color: '#64748b' }}>
                      {cand.candidate_email} • Batch {cand.admission_batch}
                    </div>
                  </td>
                  <td>
                    <div>{cand.subject_name_snapshot}</div>
                    <div style={{ fontSize: '0.78rem', color: '#64748b' }}>
                      {cand.live_routing?.is_routable ? (
                        `Assistant Dean: ${cand.live_routing.assistant_dean_name} (${cand.live_routing.cluster_name})`
                      ) : (
                        <Badge variant="warning" size="sm">
                          No Cluster Route
                        </Badge>
                      )}
                    </div>
                  </td>
                  <td>
                    <div>{cand.research_centre_name_snapshot}</div>
                    <div style={{ fontSize: '0.78rem', color: '#64748b' }}>
                      Supervisor: {cand.supervisor_name_snapshot}
                    </div>
                  </td>
                  <td>
                    <PhdStageBadge stage={cand.workflow_stage} />
                  </td>
                  <td style={{ fontSize: '0.8rem' }}>
                    <div>Sent: {cand.thesis_sent_date || '—'}</div>
                    <div style={{ color: '#64748b' }}>Updated: {formatDateIST(cand.updated_at)}</div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>

          {totalPages > 1 && (
            <div style={{ display: 'flex', justifyContent: 'space-between', padding: '0.75rem' }}>
              <span style={{ fontSize: '0.85rem', color: '#475569' }}>
                Page {page} of {totalPages}
              </span>
              <div style={{ display: 'flex', gap: '0.5rem' }}>
                <Button
                  size="sm"
                  variant="outline"
                  disabled={page <= 1}
                  onClick={() => setPage((p) => Math.max(1, p - 1))}
                >
                  Previous
                </Button>
                <Button
                  size="sm"
                  variant="outline"
                  disabled={page >= totalPages}
                  onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
                >
                  Next
                </Button>
              </div>
            </div>
          )}
        </TableCard>

        <Modal
          isOpen={isCreateOpen}
          onClose={closeCreateModal}
          title="Register Internal Ph.D. Record"
          className="vyasa-modal--lg"
          footer={
            <>
              <Button type="button" variant="outline" onClick={closeCreateModal} disabled={creating}>
                Cancel
              </Button>
              <Button
                type="submit"
                form="phd-create-record-form"
                variant="primary"
                isLoading={creating}
              >
                Save Dossier
              </Button>
            </>
          }
        >
          <form id="phd-create-record-form" onSubmit={handleCreateSubmit} className="phd-modal-form">
            {createError && <div className="phd-banner-error">{createError}</div>}

            <div className="phd-form-section">
              <h4 className="phd-form-section__title">Scholar Identity & Subject Routing</h4>
              <div className="phd-form-grid">
                <div className="phd-field">
                  <label htmlFor="phd-create-reg">Registration Number *</label>
                  <input
                    id="phd-create-reg"
                    required
                    className="phd-input"
                    placeholder="e.g. PHD/2026/001"
                    value={form.registration_number}
                    onChange={(e) => setForm({ ...form, registration_number: e.target.value })}
                  />
                </div>
                <div className="phd-field">
                  <label htmlFor="phd-create-enr">Enrollment Number</label>
                  <input
                    id="phd-create-enr"
                    className="phd-input"
                    placeholder="Optional university enrollment no."
                    value={form.enrollment_number}
                    onChange={(e) => setForm({ ...form, enrollment_number: e.target.value })}
                  />
                </div>
                <div className="phd-field">
                  <label htmlFor="phd-create-name">Candidate Name *</label>
                  <input
                    id="phd-create-name"
                    required
                    className="phd-input"
                    placeholder="Full name as per official record"
                    value={form.candidate_name}
                    onChange={(e) => setForm({ ...form, candidate_name: e.target.value })}
                  />
                </div>
                <div className="phd-field">
                  <label htmlFor="phd-create-email">Candidate Email *</label>
                  <input
                    id="phd-create-email"
                    required
                    type="email"
                    className="phd-input"
                    placeholder="scholar@university.ac.in"
                    value={form.candidate_email}
                    onChange={(e) => setForm({ ...form, candidate_email: e.target.value })}
                  />
                </div>
                <div className="phd-field">
                  <label htmlFor="phd-create-phone">Phone</label>
                  <input
                    id="phd-create-phone"
                    className="phd-input"
                    placeholder="Optional contact number"
                    value={form.candidate_phone}
                    onChange={(e) => setForm({ ...form, candidate_phone: e.target.value })}
                  />
                </div>
                <div className="phd-field">
                  <label htmlFor="phd-create-subject">Subject (Cluster Routing) *</label>
                  <select
                    id="phd-create-subject"
                    required
                    className="phd-select"
                    value={form.subject_id}
                    onChange={(e) => setForm({ ...form, subject_id: e.target.value })}
                  >
                    <option value="">Select Subject</option>
                    {subjects.map((s) => (
                      <option key={s.subject_id} value={s.subject_id}>
                        {s.subject_name} {s.cluster_name ? `(${s.cluster_name})` : '(Unmapped)'}
                      </option>
                    ))}
                  </select>
                </div>
              </div>

              {selectedRouting &&
                (selectedRouting.is_routable ? (
                  <div className="phd-routing-preview">
                    <Badge variant="teal" size="sm">
                      Cluster Route Active
                    </Badge>
                    <span>
                      <strong>{selectedRouting.cluster_name}</strong> — Assistant Dean:{' '}
                      {selectedRouting.assistant_dean_name}
                    </span>
                  </div>
                ) : (
                  <div className="phd-banner-warn">
                    <strong>Routing Warning:</strong> {selectedRouting.routing_issue_message}{' '}
                    Manual record registration is still permitted.
                  </div>
                ))}
            </div>

            <div className="phd-form-section">
              <h4 className="phd-form-section__title">Research Centre & Supervisor</h4>
              <div className="phd-form-grid">
                <div className="phd-field">
                  <label htmlFor="phd-create-centre-sel">Registered Research Centre</label>
                  <select
                    id="phd-create-centre-sel"
                    className="phd-select"
                    value={form.research_centre_id}
                    onChange={(e) => setForm({ ...form, research_centre_id: e.target.value })}
                  >
                    <option value="">-- Enter Manually --</option>
                    {centres.map((c) => (
                      <option key={c.id} value={c.id}>
                        {c.name}
                      </option>
                    ))}
                  </select>
                </div>
                {!form.research_centre_id ? (
                  <div className="phd-field">
                    <label htmlFor="phd-create-centre-man">Research Centre Name (Manual) *</label>
                    <input
                      id="phd-create-centre-man"
                      required
                      className="phd-input"
                      placeholder="Department or affiliated college centre"
                      value={form.research_centre_name_snapshot}
                      onChange={(e) =>
                        setForm({ ...form, research_centre_name_snapshot: e.target.value })
                      }
                    />
                  </div>
                ) : (
                  <div className="phd-field" />
                )}

                <div className="phd-field">
                  <label htmlFor="phd-create-sup-sel">Registered Supervisor</label>
                  <select
                    id="phd-create-sup-sel"
                    className="phd-select"
                    value={form.supervisor_id}
                    onChange={(e) => setForm({ ...form, supervisor_id: e.target.value })}
                  >
                    <option value="">-- Enter Manually --</option>
                    {supervisors
                      .filter((sup) => {
                        if (!form.subject_id) return true;
                        const supIds =
                          sup.subject_ids && sup.subject_ids.length > 0
                            ? sup.subject_ids
                            : sup.subject_id
                            ? [sup.subject_id]
                            : [];
                        return supIds.includes(form.subject_id);
                      })
                      .map((sup) => (
                        <option key={sup.id} value={sup.id}>
                          {sup.full_name} {sup.designation ? `(${sup.designation})` : ''}
                        </option>
                      ))}
                  </select>
                </div>
                <div className="phd-field">
                  <label htmlFor="phd-create-cosup">Co-Supervisor Name</label>
                  <input
                    id="phd-create-cosup"
                    className="phd-input"
                    placeholder="Optional co-supervisor"
                    value={form.co_supervisor_name}
                    onChange={(e) => setForm({ ...form, co_supervisor_name: e.target.value })}
                  />
                </div>

                {!form.supervisor_id && (
                  <>
                    <div className="phd-field">
                      <label htmlFor="phd-create-sup-man">Supervisor Name (Manual) *</label>
                      <input
                        id="phd-create-sup-man"
                        required
                        className="phd-input"
                        placeholder="e.g. Prof. A. K. Verma"
                        value={form.supervisor_name_snapshot}
                        onChange={(e) =>
                          setForm({ ...form, supervisor_name_snapshot: e.target.value })
                        }
                      />
                    </div>
                    <div className="phd-field">
                      <label htmlFor="phd-create-sup-email">Supervisor Email</label>
                      <input
                        id="phd-create-sup-email"
                        type="email"
                        className="phd-input"
                        placeholder="supervisor@university.ac.in"
                        value={form.supervisor_email_snapshot}
                        onChange={(e) =>
                          setForm({ ...form, supervisor_email_snapshot: e.target.value })
                        }
                      />
                    </div>
                  </>
                )}
              </div>
            </div>

            <div className="phd-form-section">
              <h4 className="phd-form-section__title">Admission & Thesis Details</h4>
              <div className="phd-form-grid--3">
                <div className="phd-field">
                  <label htmlFor="phd-create-batch">Admission Batch *</label>
                  <input
                    id="phd-create-batch"
                    required
                    className="phd-input"
                    placeholder="e.g. 2026"
                    value={form.admission_batch}
                    onChange={(e) => setForm({ ...form, admission_batch: e.target.value })}
                  />
                </div>
                <div className="phd-field">
                  <label htmlFor="phd-create-date">Admission Date</label>
                  <input
                    id="phd-create-date"
                    type="date"
                    className="phd-input"
                    value={form.admission_date}
                    onChange={(e) => setForm({ ...form, admission_date: e.target.value })}
                  />
                </div>
                <div className="phd-field">
                  <label htmlFor="phd-create-mode">Research Mode</label>
                  <select
                    id="phd-create-mode"
                    className="phd-select"
                    value={form.research_mode}
                    onChange={(e) =>
                      setForm({ ...form, research_mode: e.target.value as PhdResearchMode })
                    }
                  >
                    <option value="FULL_TIME">Full Time</option>
                    <option value="PART_TIME">Part Time</option>
                    <option value="OTHER">Other</option>
                  </select>
                </div>
              </div>

              <div className="phd-field">
                <label htmlFor="phd-create-thesis">Thesis Title</label>
                <textarea
                  id="phd-create-thesis"
                  rows={2}
                  className="phd-textarea"
                  placeholder="Approved or proposed doctoral research thesis title"
                  value={form.thesis_title}
                  onChange={(e) => setForm({ ...form, thesis_title: e.target.value })}
                />
              </div>
            </div>
          </form>
        </Modal>
      </div>
    </PageContainer>
  );
};
