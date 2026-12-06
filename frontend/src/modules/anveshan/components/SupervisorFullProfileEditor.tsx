import React, { useEffect, useState } from 'react';
import { Button, Modal } from '@vyasa/ui';
import { config } from '../../../config';
import { anveshanService } from '../services/anveshanService';
import { ConfirmDialog } from './ConfirmDialog';
import type {
  EditorCanonicalScholarSearchItem,
  SupervisionRole,
  SupervisorAwardItem,
  SupervisorConsultancyItem,
  SupervisorCopyrightItem,
  SupervisorFellowshipItem,
  SupervisorFullEditorWorkspace,
  SupervisorMembershipItem,
  SupervisorPatentItem,
  SupervisorProjectItem,
  SupervisorPublicationItem,
  SupervisorScholarItem,
} from '../types/publicRepository';

type EditorSectionId =
  | 'basic'
  | 'research'
  | 'identifiers'
  | 'publications'
  | 'projects'
  | 'ip'
  | 'scholars'
  | 'awards'
  | 'cv'
  | 'preview';

const SECTIONS: { id: EditorSectionId; label: string; number: string }[] = [
  { id: 'basic', number: '1', label: 'Basic Profile & Photo' },
  { id: 'research', number: '2', label: 'Research Areas & Bio' },
  { id: 'identifiers', number: '3', label: 'Identifiers & Links' },
  { id: 'publications', number: '4', label: 'Publications' },
  { id: 'projects', number: '5', label: 'Projects & Grants' },
  { id: 'ip', number: '6', label: 'Patents, Copyrights & Consultancy' },
  { id: 'scholars', number: '7', label: 'Ph.D. Scholars & Supervision' },
  { id: 'awards', number: '8', label: 'Awards, Fellowships & Memberships' },
  { id: 'cv', number: '9', label: 'Achievements & CV' },
  { id: 'preview', number: '★', label: 'Final Profile Preview' },
];

interface SupervisorFullProfileEditorProps {
  csrfToken: string;
  initialWorkspace: SupervisorFullEditorWorkspace;
  onSessionExpired: () => void;
  onWorkspaceUpdated: () => Promise<void> | void;
}

function getErr(err: unknown, fallback: string): { status?: number; message: string } {
  if (typeof err === 'object' && err !== null) {
    const anyErr = err as {
      statusCode?: number;
      message?: string;
      response?: { status?: number; data?: { detail?: unknown; message?: unknown } };
    };
    const status = anyErr.statusCode ?? anyErr.response?.status;
    const detail = anyErr.response?.data?.detail;
    if (typeof detail === 'string') return { status, message: detail };
    if (typeof anyErr.response?.data?.message === 'string') {
      return { status, message: anyErr.response.data.message };
    }
    if (anyErr.message) return { status, message: anyErr.message };
  }
  return { message: fallback };
}

export const SupervisorFullProfileEditor: React.FC<SupervisorFullProfileEditorProps> = ({
  csrfToken,
  initialWorkspace,
  onSessionExpired,
  onWorkspaceUpdated,
}) => {
  const [ws, setWs] = useState<SupervisorFullEditorWorkspace>(initialWorkspace);
  const [activeSection, setActiveSection] = useState<EditorSectionId>('basic');
  const [busy, setBusy] = useState(false);
  const [dirty, setDirty] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [successMsg, setSuccessMsg] = useState<string | null>(null);

  // Section 1 state
  const [subjectId, setSubjectId] = useState(ws.subject_id || '');
  const [centreId, setCentreId] = useState(ws.research_centre_id || '');
  const [photoFile, setPhotoFile] = useState<File | null>(null);
  const [photoLocalPreview, setPhotoLocalPreview] = useState<string | null>(null);
  const [photoBlobUrl, setPhotoBlobUrl] = useState<string | null>(null);

  // Section 2 state
  const [primaryArea, setPrimaryArea] = useState(ws.primary_research_area || '');
  const [areasText, setAreasText] = useState((ws.research_areas || []).join(', '));
  const [expertise, setExpertise] = useState(ws.research_expertise || '');
  const [interests, setInterests] = useState(ws.research_interests || '');
  const [keywordsText, setKeywordsText] = useState((ws.research_keywords || []).join(', '));
  const [bio, setBio] = useState(ws.public_bio || '');

  // Section 3 state
  const [orcid, setOrcid] = useState(ws.orcid || '');
  const [scopusId, setScopusId] = useState(ws.scopus_author_id || '');
  const [wosId, setWosId] = useState(ws.wos_researcher_id || '');
  const [gsUrl, setGsUrl] = useState(ws.google_scholar_url || '');

  // Section 9 state
  const [achievements, setAchievements] = useState(ws.research_achievements || '');
  const [recognitions, setRecognitions] = useState(ws.professional_recognitions || '');
  const [cvFile, setCvFile] = useState<File | null>(null);

  // Repeatable inline forms
  const [editingPubId, setEditingPubId] = useState<string | null>(null);
  const [pubForm, setPubForm] = useState({
    publication_type: 'JOURNAL',
    title: '',
    authors: '',
    venue_name: '',
    publisher: '',
    publication_year: String(new Date().getFullYear()),
    volume: '',
    issue: '',
    page_numbers: '',
    doi: '',
    indexing: 'OTHER',
    issn_isbn: '',
    publication_url: '',
  });

  const [editingProjId, setEditingProjId] = useState<string | null>(null);
  const [projForm, setProjForm] = useState({
    title: '',
    role: 'PRINCIPAL_INVESTIGATOR',
    funding_agency: '',
    sanctioned_amount: '',
    currency: 'INR',
    start_date: '',
    end_date: '',
    duration: '',
    status: 'ONGOING',
    description: '',
  });

  const [editingPatentId, setEditingPatentId] = useState<string | null>(null);
  const [patentForm, setPatentForm] = useState({
    title: '',
    patent_number: '',
    inventors: '',
    filing_date: '',
    grant_date: '',
    current_status: 'Filed',
    country: 'India',
  });

  const [editingCopyrightId, setEditingCopyrightId] = useState<string | null>(null);
  const [copyrightForm, setCopyrightForm] = useState({
    title: '',
    registration_number: '',
    registration_date: '',
    category: 'Literary / Software',
    description: '',
  });

  const [editingConsultId, setEditingConsultId] = useState<string | null>(null);
  const [consultForm, setConsultForm] = useState({
    title: '',
    organization: '',
    supervisor_role: 'Lead Consultant',
    amount: '',
    currency: 'INR',
    duration: '',
    description: '',
  });

  const [editingHistScholarId, setEditingHistScholarId] = useState<string | null>(null);
  const [histScholarForm, setHistScholarForm] = useState({
    scholar_name: '',
    registration_number: '',
    department: '',
    research_topic: '',
    supervision_role: 'SUPERVISOR' as SupervisionRole,
    registration_date: '',
    thesis_submission_date: '',
    degree_award_date: '',
    current_status: 'CURRENTLY_ENROLLED',
  });

  const [linkSearchQuery, setLinkSearchQuery] = useState('');
  const [linkSearchResults, setLinkSearchResults] = useState<EditorCanonicalScholarSearchItem[]>([]);
  const [linkSearching, setLinkSearching] = useState(false);
  const [selectedLinkScholar, setSelectedLinkScholar] =
    useState<EditorCanonicalScholarSearchItem | null>(null);
  const [linkRole, setLinkRole] = useState<SupervisionRole>('SUPERVISOR');

  const [editingAwardId, setEditingAwardId] = useState<string | null>(null);
  const [awardForm, setAwardForm] = useState({
    award_name: '',
    awarding_organization: '',
    award_year: String(new Date().getFullYear()),
    description: '',
  });

  const [editingFellowId, setEditingFellowId] = useState<string | null>(null);
  const [fellowForm, setFellowForm] = useState({
    fellowship_name: '',
    funding_organization: '',
    award_year: String(new Date().getFullYear()),
    duration: '',
    description: '',
  });

  const [editingMemberId, setEditingMemberId] = useState<string | null>(null);
  const [memberForm, setMemberForm] = useState({
    organization: '',
    membership_type: 'Life Member',
    membership_id: '',
    start_date: '',
    expiry_date: '',
    current_status: 'ACTIVE',
  });

  const [pendingDelete, setPendingDelete] = useState<{
    resource:
      | 'publications'
      | 'projects'
      | 'patents'
      | 'copyrights'
      | 'consultancies'
      | 'historical-scholars'
      | 'scholar-links'
      | 'awards'
      | 'fellowships'
      | 'memberships';
    id: string;
    label: string;
    itemName: string;
    okText: string;
  } | null>(null);
  const [pendingSection, setPendingSection] = useState<EditorSectionId | null>(null);

  const syncFromWorkspace = (next: SupervisorFullEditorWorkspace) => {
    setWs(next);
    setSubjectId(next.subject_id || '');
    setCentreId(next.research_centre_id || '');
    setPrimaryArea(next.primary_research_area || '');
    setAreasText((next.research_areas || []).join(', '));
    setExpertise(next.research_expertise || '');
    setInterests(next.research_interests || '');
    setKeywordsText((next.research_keywords || []).join(', '));
    setBio(next.public_bio || '');
    setOrcid(next.orcid || '');
    setScopusId(next.scopus_author_id || '');
    setWosId(next.wos_researcher_id || '');
    setGsUrl(next.google_scholar_url || '');
    setAchievements(next.research_achievements || '');
    setRecognitions(next.professional_recognitions || '');
    setDirty(false);
  };

  useEffect(() => {
    let activeUrl: string | null = null;
    if (!ws.has_photo) {
      setPhotoBlobUrl(null);
      return;
    }
    void (async () => {
      try {
        const resp = await fetch(
          `${config.apiBaseUrl}/modules/anveshan/public/profile-editor/photo`,
          {
            credentials: 'include',
            headers: { 'X-Anveshan-Edit-Csrf': csrfToken },
          }
        );
        if (resp.ok) {
          const blob = await resp.blob();
          activeUrl = URL.createObjectURL(blob);
          setPhotoBlobUrl(activeUrl);
        }
      } catch {
        // Ignore preview error in restricted test environments.
      }
    })();
    return () => {
      if (activeUrl) URL.revokeObjectURL(activeUrl);
    };
  }, [ws.has_photo, ws.photo_preview_url, csrfToken]);

  useEffect(() => {
    if (!dirty) return;
    const handleBeforeUnload = (e: BeforeUnloadEvent) => {
      e.preventDefault();
      e.returnValue = '';
    };
    window.addEventListener('beforeunload', handleBeforeUnload);
    return () => window.removeEventListener('beforeunload', handleBeforeUnload);
  }, [dirty]);

  const runAction = async (
    fn: () => Promise<SupervisorFullEditorWorkspace>,
    okText: string
  ): Promise<boolean> => {
    setBusy(true);
    setErrorMsg(null);
    setSuccessMsg(null);
    try {
      const next = await fn();
      syncFromWorkspace(next);
      setSuccessMsg(okText);
      await onWorkspaceUpdated();
      return true;
    } catch (err) {
      const parsed = getErr(err, 'Unable to save changes.');
      if (parsed.status === 401) {
        onSessionExpired();
        return false;
      }
      setErrorMsg(parsed.message);
      return false;
    } finally {
      setBusy(false);
    }
  };

  const saveCurrentSection = async (): Promise<boolean> => {
    if (activeSection === 'basic') {
      return runAction(
        () =>
          anveshanService.patchEditorSection(csrfToken, 'basic', {
            subject_id: subjectId || null,
            research_centre_id: centreId || null,
          }),
        'Basic profile assignments saved.'
      );
    }
    if (activeSection === 'research') {
      return runAction(
        () =>
          anveshanService.patchEditorSection(csrfToken, 'research-areas', {
            primary_research_area: primaryArea.trim() || null,
            research_areas: areasText
              .split(',')
              .map((s) => s.trim())
              .filter(Boolean),
            research_expertise: expertise.trim() || null,
            research_interests: interests.trim() || null,
            research_keywords: keywordsText
              .split(',')
              .map((s) => s.trim())
              .filter(Boolean),
            public_bio: bio.trim() || null,
          }),
        'Research areas and academic biography saved.'
      );
    }
    if (activeSection === 'identifiers') {
      return runAction(
        () =>
          anveshanService.patchEditorSection(csrfToken, 'identifiers', {
            orcid: orcid.trim() || null,
            scopus_author_id: scopusId.trim() || null,
            wos_researcher_id: wosId.trim() || null,
            google_scholar_url: gsUrl.trim() || null,
          }),
        'Researcher identifiers saved.'
      );
    }
    if (activeSection === 'cv') {
      return runAction(
        () =>
          anveshanService.patchEditorSection(csrfToken, 'achievements', {
            research_achievements: achievements.trim() || null,
            professional_recognitions: recognitions.trim() || null,
          }),
        'Achievements & recognitions saved.'
      );
    }
    return true;
  };

  const handleSwitchSection = (sec: EditorSectionId) => {
    if (sec === activeSection) return;
    if (dirty) {
      setPendingSection(sec);
      return;
    }
    setErrorMsg(null);
    setSuccessMsg(null);
    setActiveSection(sec);
  };

  const isSectionComplete = (id: EditorSectionId): boolean => {
    switch (id) {
      case 'basic':
        return Boolean(ws.subject_id && ws.research_centre_id);
      case 'research':
        return Boolean(ws.primary_research_area || ws.research_interests || ws.public_bio);
      case 'identifiers':
        return Boolean(ws.orcid || ws.verified_scopus_id || ws.scopus_author_id || ws.google_scholar_url);
      case 'publications':
        return ws.publications.length > 0;
      case 'projects':
        return ws.projects.length > 0;
      case 'ip':
        return ws.patents.length + ws.copyrights.length + ws.consultancies.length > 0;
      case 'scholars':
        return ws.scholars.length > 0;
      case 'awards':
        return ws.awards.length + ws.fellowships.length + ws.memberships.length > 0;
      case 'cv':
        return Boolean(ws.has_cv || ws.research_achievements);
      default:
        return false;
    }
  };

  const handleCvPreview = async () => {
    setErrorMsg(null);
    try {
      const resp = await fetch(
        `${config.apiBaseUrl}/modules/anveshan/public/profile-editor/cv`,
        {
          credentials: 'include',
          headers: { 'X-Anveshan-Edit-Csrf': csrfToken },
        }
      );
      if (resp.status === 401) {
        onSessionExpired();
        return;
      }
      if (!resp.ok) throw new Error('Unable to download CV preview.');
      const blob = await resp.blob();
      const url = URL.createObjectURL(blob);
      window.open(url, '_blank', 'noopener,noreferrer');
    } catch (err) {
      setErrorMsg(getErr(err, 'Unable to preview CV.').message);
    }
  };

  const renderSection = () => {
    switch (activeSection) {
      case 'basic':
        return (
          <div className="space-y-4">
            <h4 className="text-sm font-semibold text-slate-900">
              Section 1: Basic Profile &amp; Personal Details
            </h4>
            <div className="rounded border border-slate-200 bg-slate-50 p-3 text-xs text-slate-700">
              Institutional HR fields (Full Name, Employee ID, Designation, Official Email, Contact Number) are Manager-governed and read-only here.
            </div>
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 min-w-0">
              <div className="phd-field min-w-0">
                <label htmlFor="ed-ro-fullname">Full Name (Read-Only)</label>
                <input id="ed-ro-fullname" className="phd-input w-full min-w-0" value={ws.full_name} disabled />
              </div>
              <div className="phd-field min-w-0">
                <label htmlFor="ed-ro-empid">Employee ID / Faculty Code (Read-Only)</label>
                <input id="ed-ro-empid" className="phd-input w-full min-w-0" value={ws.employee_or_faculty_code || '—'} disabled />
              </div>
              <div className="phd-field min-w-0">
                <label htmlFor="ed-ro-designation">Designation (Read-Only)</label>
                <input id="ed-ro-designation" className="phd-input w-full min-w-0" value={ws.designation || '—'} disabled />
              </div>
              <div className="phd-field min-w-0">
                <label htmlFor="ed-ro-email">Official Email (Read-Only)</label>
                <input id="ed-ro-email" className="phd-input w-full min-w-0" value={ws.email || '—'} disabled />
              </div>
              <div className="phd-field min-w-0">
                <label htmlFor="ed-ro-phone">Contact Number (Read-Only)</label>
                <input id="ed-ro-phone" className="phd-input w-full min-w-0" value={ws.phone || '—'} disabled />
              </div>
              <div className="phd-field min-w-0">
                <label htmlFor="ed-subject-id">Department / School</label>
                <select
                  id="ed-subject-id"
                  className="phd-select w-full min-w-0"
                  value={subjectId}
                  onChange={(e) => {
                    setSubjectId(e.target.value);
                    setDirty(true);
                  }}
                >
                  <option value="">-- Select Department / Subject --</option>
                  {ws.subjects.map((s) => (
                    <option key={s.id} value={s.id}>
                      {s.name}{s.code ? ` (${s.code})` : ''}
                    </option>
                  ))}
                </select>
              </div>
              <div className="phd-field min-w-0 sm:col-span-2">
                <label htmlFor="ed-centre-id">Research Centre</label>
                <select
                  id="ed-centre-id"
                  className="phd-select w-full min-w-0"
                  value={centreId}
                  onChange={(e) => {
                    setCentreId(e.target.value);
                    setDirty(true);
                  }}
                >
                  <option value="">-- Select Research Centre --</option>
                  {ws.research_centres.map((c) => (
                    <option key={c.id} value={c.id}>
                      {c.name}{c.city_or_campus ? ` • ${c.city_or_campus}` : ''}
                    </option>
                  ))}
                </select>
              </div>
            </div>
            <div>
              <button
                type="button"
                className="vyasa-btn vyasa-btn--primary vyasa-btn--sm"
                disabled={busy}
                onClick={() =>
                  void runAction(
                    () =>
                      anveshanService.patchEditorSection(csrfToken, 'basic', {
                        subject_id: subjectId || null,
                        research_centre_id: centreId || null,
                      }),
                    'Basic profile assignments saved.'
                  )
                }
              >
                {busy ? 'Saving...' : 'Save Section'}
              </button>
            </div>

            <div className="border-t border-slate-200 pt-4">
              <h5 className="text-xs font-semibold uppercase tracking-wide text-slate-700">
                Recent Photograph (JPEG, PNG, WebP • Max 5 MB • EXIF/GPS Stripped)
              </h5>
              <div className="mt-2 flex flex-wrap items-center gap-4">
                {(photoLocalPreview || photoBlobUrl) && (
                  <img
                    src={photoLocalPreview || photoBlobUrl || ''}
                    alt="Supervisor photograph preview"
                    className="h-20 w-20 rounded-full border border-slate-300 object-cover"
                  />
                )}
                <div className="flex flex-col gap-2">
                  <input
                    type="file"
                    aria-label="Upload Recent Photograph"
                    accept="image/jpeg,image/png,image/webp"
                    onChange={(e) => {
                      const f = e.target.files?.[0] || null;
                      setPhotoFile(f);
                      if (f) {
                        setPhotoLocalPreview(URL.createObjectURL(f));
                      } else {
                        setPhotoLocalPreview(null);
                      }
                    }}
                  />
                  <div className="flex items-center gap-2">
                    <button
                      type="button"
                      className="vyasa-btn vyasa-btn--outline vyasa-btn--sm"
                      disabled={busy || !photoFile}
                      onClick={() => {
                        if (!photoFile) return;
                        void runAction(async () => {
                          const updated = await anveshanService.uploadEditorPhoto(csrfToken, photoFile);
                          setPhotoFile(null);
                          setPhotoLocalPreview(null);
                          return updated;
                        }, 'Profile photograph uploaded & sanitized.');
                      }}
                    >
                      {ws.has_photo ? 'Replace Photograph' : 'Upload Photograph'}
                    </button>
                    <span className="text-[11px] text-slate-500">
                      Public visibility: {ws.is_photo_public ? 'Approved Public' : 'Private (Manager-controlled)'}
                    </span>
                  </div>
                </div>
              </div>
            </div>
          </div>
        );

      case 'research':
        return (
          <div className="space-y-3">
            <h4 className="text-sm font-semibold text-slate-900">
              Section 2: Research Areas &amp; Specialization
            </h4>
            <div className="phd-field">
              <label htmlFor="ed-primary-area">Primary Research Area</label>
              <input
                id="ed-primary-area"
                className="phd-input"
                value={primaryArea}
                onChange={(e) => {
                  setPrimaryArea(e.target.value);
                  setDirty(true);
                }}
              />
            </div>
            <div className="phd-field">
              <label htmlFor="ed-research-areas">Additional Research Areas (comma-separated)</label>
              <input
                id="ed-research-areas"
                className="phd-input"
                placeholder="Machine Learning, NLP, Data Systems"
                value={areasText}
                onChange={(e) => {
                  setAreasText(e.target.value);
                  setDirty(true);
                }}
              />
            </div>
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
              <div className="phd-field">
                <label htmlFor="ed-expertise">Area of Specialization</label>
                <textarea
                  id="ed-expertise"
                  className="phd-textarea"
                  rows={2}
                  value={expertise}
                  onChange={(e) => {
                    setExpertise(e.target.value);
                    setDirty(true);
                  }}
                />
              </div>
              <div className="phd-field">
                <label htmlFor="ed-interests">Research Interests</label>
                <textarea
                  id="ed-interests"
                  className="phd-textarea"
                  rows={2}
                  value={interests}
                  onChange={(e) => {
                    setInterests(e.target.value);
                    setDirty(true);
                  }}
                />
              </div>
            </div>
            <div className="phd-field">
              <label htmlFor="ed-keywords">Research Keywords (comma-separated)</label>
              <input
                id="ed-keywords"
                className="phd-input"
                placeholder="Transformers, Federated Learning, Healthcare AI"
                value={keywordsText}
                onChange={(e) => {
                  setKeywordsText(e.target.value);
                  setDirty(true);
                }}
              />
            </div>
            <div className="phd-field">
              <label htmlFor="ed-bio">Academic Biography</label>
              <textarea
                id="ed-bio"
                className="phd-textarea"
                rows={4}
                value={bio}
                onChange={(e) => {
                  setBio(e.target.value);
                  setDirty(true);
                }}
              />
            </div>
            <button
              type="button"
              className="vyasa-btn vyasa-btn--primary vyasa-btn--sm"
              disabled={busy}
              onClick={() =>
                void runAction(
                  () =>
                    anveshanService.patchEditorSection(csrfToken, 'research-areas', {
                      primary_research_area: primaryArea.trim() || null,
                      research_areas: areasText
                        .split(',')
                        .map((s) => s.trim())
                        .filter(Boolean),
                      research_expertise: expertise.trim() || null,
                      research_interests: interests.trim() || null,
                      research_keywords: keywordsText
                        .split(',')
                        .map((s) => s.trim())
                        .filter(Boolean),
                      public_bio: bio.trim() || null,
                    }),
                  'Research areas and academic biography saved.'
                )
              }
            >
              {busy ? 'Saving...' : 'Save Section'}
            </button>
          </div>
        );

      case 'identifiers':
        return (
          <div className="space-y-3">
            <h4 className="text-sm font-semibold text-slate-900">
              Section 3: Researcher Identifiers &amp; Academic Links
            </h4>
            {ws.verified_scopus_id && (
              <div className="rounded border border-emerald-200 bg-emerald-50 p-2.5 text-xs text-emerald-900">
                Institutional Verified Scopus ID: <strong>{ws.verified_scopus_id}</strong> ({ws.scopus_verification_status}) — preserved independently from manual links.
              </div>
            )}
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
              <div className="phd-field">
                <label htmlFor="ed-orcid">ORCID (0000-0000-0000-0000)</label>
                <input
                  id="ed-orcid"
                  className="phd-input"
                  placeholder="0000-0002-1825-0097"
                  value={orcid}
                  onChange={(e) => {
                    setOrcid(e.target.value);
                    setDirty(true);
                  }}
                />
              </div>
              <div className="phd-field">
                <label htmlFor="ed-scopus-link">Scopus Author ID (Profile Link)</label>
                <input
                  id="ed-scopus-link"
                  className="phd-input"
                  placeholder="e.g. 57201234567"
                  value={scopusId}
                  onChange={(e) => {
                    setScopusId(e.target.value);
                    setDirty(true);
                  }}
                />
              </div>
              <div className="phd-field">
                <label htmlFor="ed-wos">Web of Science ResearcherID</label>
                <input
                  id="ed-wos"
                  className="phd-input"
                  placeholder="e.g. AAB-1234-2020"
                  value={wosId}
                  onChange={(e) => {
                    setWosId(e.target.value);
                    setDirty(true);
                  }}
                />
              </div>
              <div className="phd-field">
                <label htmlFor="ed-gscholar">Google Scholar Profile URL</label>
                <input
                  id="ed-gscholar"
                  className="phd-input"
                  placeholder="https://scholar.google.com/citations?user=..."
                  value={gsUrl}
                  onChange={(e) => {
                    setGsUrl(e.target.value);
                    setDirty(true);
                  }}
                />
              </div>
            </div>
            <button
              type="button"
              className="vyasa-btn vyasa-btn--primary vyasa-btn--sm"
              disabled={busy}
              onClick={() =>
                void runAction(
                  () =>
                    anveshanService.patchEditorSection(csrfToken, 'identifiers', {
                      orcid: orcid.trim() || null,
                      scopus_author_id: scopusId.trim() || null,
                      wos_researcher_id: wosId.trim() || null,
                      google_scholar_url: gsUrl.trim() || null,
                    }),
                  'Researcher identifiers saved.'
                )
              }
            >
              {busy ? 'Saving...' : 'Save Section'}
            </button>
          </div>
        );

      case 'publications':
        return (
          <div className="space-y-4">
            <h4 className="text-sm font-semibold text-slate-900">
              Section 4: Publications &amp; Research Output ({ws.publications.length})
            </h4>
            <div className="space-y-2">
              {ws.publications.map((p: SupervisorPublicationItem) => (
                <div key={p.id} className="rounded border border-slate-200 p-3 text-xs">
                  <div className="flex flex-wrap items-start justify-between gap-2">
                    <div>
                      <span className="font-semibold text-slate-900">{p.title}</span>
                      <span
                        className={`ml-2 rounded px-1.5 py-0.5 text-[10px] font-medium ${
                          p.is_verified
                            ? 'bg-emerald-100 text-emerald-800'
                            : 'bg-slate-100 text-slate-700'
                        }`}
                      >
                        {p.is_verified ? `Verified (${p.source})` : 'Self-Entered'}
                      </span>
                      <div className="mt-0.5 text-slate-600">
                        {p.authors} • {p.venue_name} ({p.publication_year || '—'}) • {p.publication_type}
                        {p.doi ? ` • DOI: ${p.doi}` : ''}
                      </div>
                    </div>
                    {p.is_editable && (
                      <div className="flex gap-1.5">
                        <button
                          type="button"
                          className="vyasa-btn vyasa-btn--outline vyasa-btn--sm"
                          onClick={() => {
                            setEditingPubId(p.id);
                            setPubForm({
                              publication_type: p.publication_type || 'JOURNAL',
                              title: p.title,
                              authors: p.authors || '',
                              venue_name: p.venue_name || '',
                              publisher: p.publisher || '',
                              publication_year: String(p.publication_year || new Date().getFullYear()),
                              volume: p.volume || '',
                              issue: p.issue || '',
                              page_numbers: p.page_numbers || '',
                              doi: p.doi || '',
                              indexing: p.indexing || 'OTHER',
                              issn_isbn: p.issn_isbn || '',
                              publication_url: p.publication_url || '',
                            });
                          }}
                        >
                          Edit
                        </button>
                        <button
                          type="button"
                          className="vyasa-btn vyasa-btn--outline vyasa-btn--sm"
                          onClick={() =>
                            setPendingDelete({
                              resource: 'publications',
                              id: p.id,
                              label: 'Publication',
                              itemName: p.title,
                              okText: 'Publication removed.',
                            })
                          }
                        >
                          Remove
                        </button>
                      </div>
                    )}
                  </div>
                </div>
              ))}
            </div>

            <div className="rounded border border-slate-200 bg-slate-50 p-3 space-y-2.5">
              <div className="text-xs font-semibold text-slate-800">
                {editingPubId ? 'Edit Publication' : 'Add Another Publication'}
              </div>
              <div className="grid grid-cols-1 gap-2 sm:grid-cols-3">
                <select
                  aria-label="Publication Type"
                  className="phd-input"
                  value={pubForm.publication_type}
                  onChange={(e) => setPubForm({ ...pubForm, publication_type: e.target.value })}
                >
                  <option value="JOURNAL">Journal</option>
                  <option value="BOOK">Book</option>
                  <option value="BOOK_CHAPTER">Book Chapter</option>
                  <option value="CONFERENCE_PAPER">Conference Paper</option>
                </select>
                <select
                  aria-label="Indexing"
                  className="phd-input"
                  value={pubForm.indexing}
                  onChange={(e) => setPubForm({ ...pubForm, indexing: e.target.value })}
                >
                  <option value="SCOPUS">Scopus</option>
                  <option value="WEB_OF_SCIENCE">Web of Science</option>
                  <option value="UGC_CARE">UGC-CARE</option>
                  <option value="OTHER">Other</option>
                </select>
                <input
                  aria-label="Publication Year"
                  type="number"
                  className="phd-input"
                  placeholder="Year"
                  value={pubForm.publication_year}
                  onChange={(e) => setPubForm({ ...pubForm, publication_year: e.target.value })}
                />
              </div>
              <input
                aria-label="Publication Title"
                className="phd-input"
                placeholder="Publication Title *"
                value={pubForm.title}
                onChange={(e) => setPubForm({ ...pubForm, title: e.target.value })}
              />
              <input
                aria-label="Authors / Co-authors"
                className="phd-input"
                placeholder="Authors / Co-authors *"
                value={pubForm.authors}
                onChange={(e) => setPubForm({ ...pubForm, authors: e.target.value })}
              />
              <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
                <input
                  aria-label="Journal / Book / Conference Name"
                  className="phd-input"
                  placeholder="Journal / Book / Conference Name *"
                  value={pubForm.venue_name}
                  onChange={(e) => setPubForm({ ...pubForm, venue_name: e.target.value })}
                />
                <input
                  aria-label="Publisher"
                  className="phd-input"
                  placeholder="Publisher"
                  value={pubForm.publisher}
                  onChange={(e) => setPubForm({ ...pubForm, publisher: e.target.value })}
                />
                <input
                  aria-label="Volume"
                  className="phd-input"
                  placeholder="Volume"
                  value={pubForm.volume}
                  onChange={(e) => setPubForm({ ...pubForm, volume: e.target.value })}
                />
                <input
                  aria-label="Issue"
                  className="phd-input"
                  placeholder="Issue"
                  value={pubForm.issue}
                  onChange={(e) => setPubForm({ ...pubForm, issue: e.target.value })}
                />
                <input
                  aria-label="Page Numbers"
                  className="phd-input"
                  placeholder="Page Numbers"
                  value={pubForm.page_numbers}
                  onChange={(e) => setPubForm({ ...pubForm, page_numbers: e.target.value })}
                />
                <input
                  aria-label="DOI"
                  className="phd-input"
                  placeholder="DOI (e.g. 10.1000/xyz)"
                  value={pubForm.doi}
                  onChange={(e) => setPubForm({ ...pubForm, doi: e.target.value })}
                />
                <input
                  aria-label="ISSN / ISBN"
                  className="phd-input"
                  placeholder="ISSN / ISBN"
                  value={pubForm.issn_isbn}
                  onChange={(e) => setPubForm({ ...pubForm, issn_isbn: e.target.value })}
                />
                <input
                  aria-label="Publication URL"
                  className="phd-input"
                  placeholder="Publication URL (https://...)"
                  value={pubForm.publication_url}
                  onChange={(e) => setPubForm({ ...pubForm, publication_url: e.target.value })}
                />
              </div>
              <div className="flex gap-2">
                <button
                  type="button"
                  className="vyasa-btn vyasa-btn--primary vyasa-btn--sm"
                  disabled={busy || !pubForm.title.trim() || !pubForm.authors.trim() || !pubForm.venue_name.trim()}
                  onClick={() => {
                    const payload = {
                      ...pubForm,
                      publication_year: Number(pubForm.publication_year) || new Date().getFullYear(),
                      publisher: pubForm.publisher.trim() || null,
                      volume: pubForm.volume.trim() || null,
                      issue: pubForm.issue.trim() || null,
                      page_numbers: pubForm.page_numbers.trim() || null,
                      doi: pubForm.doi.trim() || null,
                      issn_isbn: pubForm.issn_isbn.trim() || null,
                      publication_url: pubForm.publication_url.trim() || null,
                    };
                    void runAction(async () => {
                      const next = editingPubId
                        ? await anveshanService.updateEditorRecord(csrfToken, 'publications', editingPubId, payload)
                        : await anveshanService.createEditorRecord(csrfToken, 'publications', payload);
                      setEditingPubId(null);
                      setPubForm({
                        publication_type: 'JOURNAL',
                        title: '',
                        authors: '',
                        venue_name: '',
                        publisher: '',
                        publication_year: String(new Date().getFullYear()),
                        volume: '',
                        issue: '',
                        page_numbers: '',
                        doi: '',
                        indexing: 'OTHER',
                        issn_isbn: '',
                        publication_url: '',
                      });
                      return next;
                    }, editingPubId ? 'Publication updated.' : 'Publication added.');
                  }}
                >
                  {editingPubId ? 'Save Publication' : 'Add Publication'}
                </button>
                {editingPubId && (
                  <button
                    type="button"
                    className="vyasa-btn vyasa-btn--outline vyasa-btn--sm"
                    onClick={() => setEditingPubId(null)}
                  >
                    Cancel Edit
                  </button>
                )}
              </div>
            </div>
          </div>
        );

      case 'projects':
        return (
          <div className="space-y-4">
            <h4 className="text-sm font-semibold text-slate-900">
              Section 5: Research Projects &amp; Grants ({ws.projects.length})
            </h4>
            {ws.projects.map((pr: SupervisorProjectItem) => (
              <div key={pr.id} className="rounded border border-slate-200 p-3 text-xs flex justify-between gap-2">
                <div>
                  <div className="font-semibold text-slate-900">{pr.title}</div>
                  <div className="text-slate-600">
                    {pr.role} • {pr.funding_agency} • {pr.status}
                    {pr.sanctioned_amount ? ` • ${pr.currency} ${pr.sanctioned_amount}` : ''}
                  </div>
                </div>
                <div className="flex gap-1.5 shrink-0">
                  <button
                    type="button"
                    className="vyasa-btn vyasa-btn--outline vyasa-btn--sm"
                    onClick={() => {
                      setEditingProjId(pr.id);
                      setProjForm({
                        title: pr.title,
                        role: pr.role,
                        funding_agency: pr.funding_agency,
                        sanctioned_amount: pr.sanctioned_amount ? String(pr.sanctioned_amount) : '',
                        currency: pr.currency || 'INR',
                        start_date: pr.start_date || '',
                        end_date: pr.end_date || '',
                        duration: pr.duration || '',
                        status: pr.status,
                        description: pr.description || '',
                      });
                    }}
                  >
                    Edit
                  </button>
                  <button
                    type="button"
                    className="vyasa-btn vyasa-btn--outline vyasa-btn--sm"
                    onClick={() =>
                      setPendingDelete({
                        resource: 'projects',
                        id: pr.id,
                        label: 'Project / Grant',
                        itemName: pr.title,
                        okText: 'Project removed.',
                      })
                    }
                  >
                    Remove
                  </button>
                </div>
              </div>
            ))}
            <div className="rounded border border-slate-200 bg-slate-50 p-3 space-y-2">
              <div className="text-xs font-semibold text-slate-800">
                {editingProjId ? 'Edit Project' : 'Add Another Project'}
              </div>
              <input
                aria-label="Project Title"
                className="phd-input"
                placeholder="Project Title *"
                value={projForm.title}
                onChange={(e) => setProjForm({ ...projForm, title: e.target.value })}
              />
              <div className="grid grid-cols-1 gap-2 sm:grid-cols-3">
                <select
                  aria-label="Project Role"
                  className="phd-input"
                  value={projForm.role}
                  onChange={(e) => setProjForm({ ...projForm, role: e.target.value })}
                >
                  <option value="PRINCIPAL_INVESTIGATOR">Principal Investigator</option>
                  <option value="CO_PI">Co-PI</option>
                  <option value="COLLABORATOR">Collaborator</option>
                </select>
                <input
                  aria-label="Funding Agency"
                  className="phd-input"
                  placeholder="Funding Agency *"
                  value={projForm.funding_agency}
                  onChange={(e) => setProjForm({ ...projForm, funding_agency: e.target.value })}
                />
                <select
                  aria-label="Project Status"
                  className="phd-input"
                  value={projForm.status}
                  onChange={(e) => setProjForm({ ...projForm, status: e.target.value })}
                >
                  <option value="ONGOING">Ongoing</option>
                  <option value="COMPLETED">Completed</option>
                </select>
                <input
                  aria-label="Sanctioned Amount"
                  type="number"
                  className="phd-input"
                  placeholder="Sanctioned Amount"
                  value={projForm.sanctioned_amount}
                  onChange={(e) => setProjForm({ ...projForm, sanctioned_amount: e.target.value })}
                />
                <input
                  aria-label="Currency"
                  className="phd-input"
                  placeholder="Currency (INR)"
                  value={projForm.currency}
                  onChange={(e) => setProjForm({ ...projForm, currency: e.target.value })}
                />
                <input
                  aria-label="Duration"
                  className="phd-input"
                  placeholder="Duration (e.g. 3 Years)"
                  value={projForm.duration}
                  onChange={(e) => setProjForm({ ...projForm, duration: e.target.value })}
                />
                <input
                  aria-label="Project Start Date"
                  type="date"
                  className="phd-input"
                  value={projForm.start_date}
                  onChange={(e) => setProjForm({ ...projForm, start_date: e.target.value })}
                />
                <input
                  aria-label="Project End Date"
                  type="date"
                  className="phd-input"
                  value={projForm.end_date}
                  onChange={(e) => setProjForm({ ...projForm, end_date: e.target.value })}
                />
              </div>
              <textarea
                aria-label="Project Description"
                className="phd-textarea"
                rows={2}
                placeholder="Project Description"
                value={projForm.description}
                onChange={(e) => setProjForm({ ...projForm, description: e.target.value })}
              />
              <button
                type="button"
                className="vyasa-btn vyasa-btn--primary vyasa-btn--sm"
                disabled={busy || !projForm.title.trim() || !projForm.funding_agency.trim()}
                onClick={() => {
                  const payload = {
                    ...projForm,
                    sanctioned_amount: projForm.sanctioned_amount ? Number(projForm.sanctioned_amount) : null,
                    start_date: projForm.start_date || null,
                    end_date: projForm.end_date || null,
                    duration: projForm.duration.trim() || null,
                    description: projForm.description.trim() || null,
                  };
                  void runAction(async () => {
                    const next = editingProjId
                      ? await anveshanService.updateEditorRecord(csrfToken, 'projects', editingProjId, payload)
                      : await anveshanService.createEditorRecord(csrfToken, 'projects', payload);
                    setEditingProjId(null);
                    setProjForm({
                      title: '',
                      role: 'PRINCIPAL_INVESTIGATOR',
                      funding_agency: '',
                      sanctioned_amount: '',
                      currency: 'INR',
                      start_date: '',
                      end_date: '',
                      duration: '',
                      status: 'ONGOING',
                      description: '',
                    });
                    return next;
                  }, editingProjId ? 'Project updated.' : 'Project added.');
                }}
              >
                {editingProjId ? 'Save Project' : 'Add Project'}
              </button>
            </div>
          </div>
        );

      case 'ip':
        return (
          <div className="space-y-5">
            <h4 className="text-sm font-semibold text-slate-900">
              Section 6: Patents, Copyrights &amp; Consultancy
            </h4>

            {/* A. Patents */}
            <div className="space-y-2">
              <div className="text-xs font-semibold text-slate-800">A. Patents ({ws.patents.length})</div>
              {ws.patents.map((pt: SupervisorPatentItem) => (
                <div key={pt.id} className="rounded border border-slate-200 p-2.5 text-xs flex justify-between gap-2">
                  <div>
                    <strong>{pt.title}</strong> ({pt.current_status}, {pt.country})
                    {pt.patent_number ? ` • No: ${pt.patent_number}` : ''}
                  </div>
                  <div className="flex gap-1.5">
                    <button
                      type="button"
                      className="vyasa-btn vyasa-btn--outline vyasa-btn--sm"
                      onClick={() => {
                        setEditingPatentId(pt.id);
                        setPatentForm({
                          title: pt.title,
                          patent_number: pt.patent_number || '',
                          inventors: pt.inventors,
                          filing_date: pt.filing_date || '',
                          grant_date: pt.grant_date || '',
                          current_status: pt.current_status,
                          country: pt.country,
                        });
                      }}
                    >
                      Edit
                    </button>
                    <button
                      type="button"
                      className="vyasa-btn vyasa-btn--outline vyasa-btn--sm"
                      onClick={() =>
                        setPendingDelete({
                          resource: 'patents',
                          id: pt.id,
                          label: 'Patent',
                          itemName: pt.title,
                          okText: 'Patent removed.',
                        })
                      }
                    >
                      Remove
                    </button>
                  </div>
                </div>
              ))}
              <div className="rounded border border-slate-200 bg-slate-50 p-2.5 space-y-2">
                <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
                  <input aria-label="Patent Title" className="phd-input" placeholder="Patent Title *" value={patentForm.title} onChange={(e) => setPatentForm({ ...patentForm, title: e.target.value })} />
                  <input aria-label="Patent Number" className="phd-input" placeholder="Patent Number" value={patentForm.patent_number} onChange={(e) => setPatentForm({ ...patentForm, patent_number: e.target.value })} />
                  <input aria-label="Patent Inventors" className="phd-input" placeholder="Inventors *" value={patentForm.inventors} onChange={(e) => setPatentForm({ ...patentForm, inventors: e.target.value })} />
                  <input aria-label="Patent Status" className="phd-input" placeholder="Current Status *" value={patentForm.current_status} onChange={(e) => setPatentForm({ ...patentForm, current_status: e.target.value })} />
                  <input aria-label="Patent Country" className="phd-input" placeholder="Country *" value={patentForm.country} onChange={(e) => setPatentForm({ ...patentForm, country: e.target.value })} />
                  <input aria-label="Patent Filing Date" type="date" className="phd-input" value={patentForm.filing_date} onChange={(e) => setPatentForm({ ...patentForm, filing_date: e.target.value })} />
                  <input aria-label="Patent Grant Date" type="date" className="phd-input" value={patentForm.grant_date} onChange={(e) => setPatentForm({ ...patentForm, grant_date: e.target.value })} />
                </div>
                <button
                  type="button"
                  className="vyasa-btn vyasa-btn--outline vyasa-btn--sm"
                  disabled={busy || !patentForm.title.trim() || !patentForm.inventors.trim()}
                  onClick={() => {
                    const payload = {
                      ...patentForm,
                      patent_number: patentForm.patent_number.trim() || null,
                      filing_date: patentForm.filing_date || null,
                      grant_date: patentForm.grant_date || null,
                    };
                    void runAction(async () => {
                      const next = editingPatentId
                        ? await anveshanService.updateEditorRecord(csrfToken, 'patents', editingPatentId, payload)
                        : await anveshanService.createEditorRecord(csrfToken, 'patents', payload);
                      setEditingPatentId(null);
                      setPatentForm({ title: '', patent_number: '', inventors: '', filing_date: '', grant_date: '', current_status: 'Filed', country: 'India' });
                      return next;
                    }, 'Patent saved.');
                  }}
                >
                  {editingPatentId ? 'Save Patent' : 'Add Patent'}
                </button>
              </div>
            </div>

            {/* B. Copyrights */}
            <div className="space-y-2">
              <div className="text-xs font-semibold text-slate-800">B. Copyrights ({ws.copyrights.length})</div>
              {ws.copyrights.map((cp: SupervisorCopyrightItem) => (
                <div key={cp.id} className="rounded border border-slate-200 p-2.5 text-xs flex justify-between gap-2">
                  <div><strong>{cp.title}</strong> ({cp.category})</div>
                  <div className="flex gap-1.5">
                    <button type="button" className="vyasa-btn vyasa-btn--outline vyasa-btn--sm" onClick={() => { setEditingCopyrightId(cp.id); setCopyrightForm({ title: cp.title, registration_number: cp.registration_number || '', registration_date: cp.registration_date || '', category: cp.category, description: cp.description || '' }); }}>Edit</button>
                    <button type="button" className="vyasa-btn vyasa-btn--outline vyasa-btn--sm" onClick={() => setPendingDelete({ resource: 'copyrights', id: cp.id, label: 'Copyright', itemName: cp.title, okText: 'Copyright removed.' })}>Remove</button>
                  </div>
                </div>
              ))}
              <div className="rounded border border-slate-200 bg-slate-50 p-2.5 space-y-2">
                <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
                  <input aria-label="Copyright Title" className="phd-input" placeholder="Work / Copyright Title *" value={copyrightForm.title} onChange={(e) => setCopyrightForm({ ...copyrightForm, title: e.target.value })} />
                  <input aria-label="Copyright Registration Number" className="phd-input" placeholder="Registration Number" value={copyrightForm.registration_number} onChange={(e) => setCopyrightForm({ ...copyrightForm, registration_number: e.target.value })} />
                  <input aria-label="Copyright Category" className="phd-input" placeholder="Category *" value={copyrightForm.category} onChange={(e) => setCopyrightForm({ ...copyrightForm, category: e.target.value })} />
                  <input aria-label="Copyright Registration Date" type="date" className="phd-input" value={copyrightForm.registration_date} onChange={(e) => setCopyrightForm({ ...copyrightForm, registration_date: e.target.value })} />
                </div>
                <button
                  type="button"
                  className="vyasa-btn vyasa-btn--outline vyasa-btn--sm"
                  disabled={busy || !copyrightForm.title.trim()}
                  onClick={() => {
                    const payload = {
                      ...copyrightForm,
                      registration_number: copyrightForm.registration_number.trim() || null,
                      registration_date: copyrightForm.registration_date || null,
                      description: copyrightForm.description.trim() || null,
                    };
                    void runAction(async () => {
                      const next = editingCopyrightId
                        ? await anveshanService.updateEditorRecord(csrfToken, 'copyrights', editingCopyrightId, payload)
                        : await anveshanService.createEditorRecord(csrfToken, 'copyrights', payload);
                      setEditingCopyrightId(null);
                      setCopyrightForm({ title: '', registration_number: '', registration_date: '', category: 'Literary / Software', description: '' });
                      return next;
                    }, 'Copyright saved.');
                  }}
                >
                  {editingCopyrightId ? 'Save Copyright' : 'Add Copyright'}
                </button>
              </div>
            </div>

            {/* C. Consultancy */}
            <div className="space-y-2">
              <div className="text-xs font-semibold text-slate-800">C. Consultancy ({ws.consultancies.length})</div>
              {ws.consultancies.map((cn: SupervisorConsultancyItem) => (
                <div key={cn.id} className="rounded border border-slate-200 p-2.5 text-xs flex justify-between gap-2">
                  <div><strong>{cn.title}</strong> • {cn.organization} ({cn.supervisor_role})</div>
                  <div className="flex gap-1.5">
                    <button type="button" className="vyasa-btn vyasa-btn--outline vyasa-btn--sm" onClick={() => { setEditingConsultId(cn.id); setConsultForm({ title: cn.title, organization: cn.organization, supervisor_role: cn.supervisor_role, amount: cn.amount ? String(cn.amount) : '', currency: cn.currency || 'INR', duration: cn.duration || '', description: cn.description || '' }); }}>Edit</button>
                    <button type="button" className="vyasa-btn vyasa-btn--outline vyasa-btn--sm" onClick={() => setPendingDelete({ resource: 'consultancies', id: cn.id, label: 'Consultancy', itemName: cn.title, okText: 'Consultancy removed.' })}>Remove</button>
                  </div>
                </div>
              ))}
              <div className="rounded border border-slate-200 bg-slate-50 p-2.5 space-y-2">
                <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
                  <input aria-label="Consultancy Title" className="phd-input" placeholder="Consultancy Project Title *" value={consultForm.title} onChange={(e) => setConsultForm({ ...consultForm, title: e.target.value })} />
                  <input aria-label="Consultancy Organization" className="phd-input" placeholder="Organization *" value={consultForm.organization} onChange={(e) => setConsultForm({ ...consultForm, organization: e.target.value })} />
                  <input aria-label="Consultancy Role" className="phd-input" placeholder="Supervisor's Role *" value={consultForm.supervisor_role} onChange={(e) => setConsultForm({ ...consultForm, supervisor_role: e.target.value })} />
                  <input aria-label="Consultancy Amount" type="number" className="phd-input" placeholder="Amount" value={consultForm.amount} onChange={(e) => setConsultForm({ ...consultForm, amount: e.target.value })} />
                  <input aria-label="Consultancy Duration" className="phd-input" placeholder="Duration" value={consultForm.duration} onChange={(e) => setConsultForm({ ...consultForm, duration: e.target.value })} />
                </div>
                <button
                  type="button"
                  className="vyasa-btn vyasa-btn--outline vyasa-btn--sm"
                  disabled={busy || !consultForm.title.trim() || !consultForm.organization.trim()}
                  onClick={() => {
                    const payload = {
                      ...consultForm,
                      amount: consultForm.amount ? Number(consultForm.amount) : null,
                      duration: consultForm.duration.trim() || null,
                      description: consultForm.description.trim() || null,
                    };
                    void runAction(async () => {
                      const next = editingConsultId
                        ? await anveshanService.updateEditorRecord(csrfToken, 'consultancies', editingConsultId, payload)
                        : await anveshanService.createEditorRecord(csrfToken, 'consultancies', payload);
                      setEditingConsultId(null);
                      setConsultForm({ title: '', organization: '', supervisor_role: 'Lead Consultant', amount: '', currency: 'INR', duration: '', description: '' });
                      return next;
                    }, 'Consultancy saved.');
                  }}
                >
                  {editingConsultId ? 'Save Consultancy' : 'Add Consultancy'}
                </button>
              </div>
            </div>
          </div>
        );

      case 'scholars':
        const supervisorScholars = ws.scholars.filter(
          (s: SupervisorScholarItem) => (s.supervision_role || 'SUPERVISOR').toUpperCase() === 'SUPERVISOR'
        );
        const coSupervisorScholars = ws.scholars.filter(
          (s: SupervisorScholarItem) => (s.supervision_role || '').toUpperCase() === 'CO_SUPERVISOR'
        );

        const renderScholarRow = (s: SupervisorScholarItem) => (
          <div key={s.id} className="rounded border border-slate-200 p-2.5 text-xs flex flex-wrap justify-between gap-2">
            <div>
              <div className="flex flex-wrap items-center gap-1.5">
                <strong>{s.scholar_name}</strong>
                <span
                  className={`rounded px-1.5 py-0.5 text-[10px] font-semibold ${
                    (s.supervision_role || '').toUpperCase() === 'CO_SUPERVISOR'
                      ? 'bg-amber-50 text-amber-800'
                      : 'bg-sky-50 text-sky-800'
                  }`}
                >
                  {(s.supervision_role || '').toUpperCase() === 'CO_SUPERVISOR'
                    ? 'Co-Supervisor'
                    : 'Supervisor'}
                </span>
                <span
                  className={`rounded px-1.5 py-0.5 text-[10px] ${
                    s.is_editable ? 'bg-slate-100 text-slate-700' : 'bg-indigo-50 text-indigo-800'
                  }`}
                >
                  {s.is_editable ? 'Historical (Self-Reported)' : 'Institutional Record (Read-Only)'}
                </span>
                <span className="rounded bg-slate-100 px-1.5 py-0.5 text-[10px] text-slate-700">
                  {s.status_group.replace(/_/g, ' ')}
                </span>
                {s.source === 'INSTITUTIONAL_CANONICAL' && s.is_current === false && (
                  <span className="rounded bg-slate-200 px-1.5 py-0.5 text-[10px] text-slate-600">
                    Past Supervision
                  </span>
                )}
              </div>
              <div className="mt-1 text-slate-600">
                Reg: {s.registration_number || '—'} • {s.department || '—'} • {s.research_topic || '—'}
              </div>
            </div>
            <div className="flex gap-1.5 items-start">
              {!s.is_editable && s.supervision_id && s.is_current !== false && (
                <button
                  type="button"
                  className="vyasa-btn vyasa-btn--outline vyasa-btn--sm"
                  onClick={() =>
                    setPendingDelete({
                      resource: 'scholar-links',
                      id: s.supervision_id!,
                      label: 'Scholar Supervision Link',
                      itemName: s.scholar_name,
                      okText: 'Scholar unlinked (historical record preserved).',
                    })
                  }
                >
                  Unlink
                </button>
              )}
              {s.is_editable && (
                <>
                  <button
                    type="button"
                    className="vyasa-btn vyasa-btn--outline vyasa-btn--sm"
                    onClick={() => {
                      setEditingHistScholarId(s.id);
                      setHistScholarForm({
                        scholar_name: s.scholar_name,
                        registration_number: s.registration_number || '',
                        department: s.department || '',
                        research_topic: s.research_topic || '',
                        supervision_role:
                          (s.supervision_role || '').toUpperCase() === 'CO_SUPERVISOR'
                            ? 'CO_SUPERVISOR'
                            : 'SUPERVISOR',
                        registration_date: s.registration_date || '',
                        thesis_submission_date: s.thesis_submission_date || '',
                        degree_award_date: s.degree_award_date || '',
                        current_status: s.status_group,
                      });
                    }}
                  >
                    Edit
                  </button>
                  <button
                    type="button"
                    className="vyasa-btn vyasa-btn--outline vyasa-btn--sm"
                    onClick={() =>
                      setPendingDelete({
                        resource: 'historical-scholars',
                        id: s.id,
                        label: 'Historical Scholar Record',
                        itemName: s.scholar_name,
                        okText: 'Historical scholar removed.',
                      })
                    }
                  >
                    Remove
                  </button>
                </>
              )}
            </div>
          </div>
        );

        const handleSearchCanonicalScholars = async () => {
          setLinkSearching(true);
          setErrorMsg(null);
          try {
            const results = await anveshanService.searchEditorCanonicalScholars(
              csrfToken,
              linkSearchQuery,
              20
            );
            setLinkSearchResults(results);
          } catch (err: any) {
            setErrorMsg(
              err?.response?.data?.message || err?.message || 'Unable to search research scholars.'
            );
          } finally {
            setLinkSearching(false);
          }
        };

        return (
          <div className="space-y-4">
            <h4 className="text-sm font-semibold text-slate-900">
              Section 7: Ph.D. Scholars &amp; Research Supervision ({ws.scholars.length})
            </h4>
            <div className="rounded border border-slate-200 bg-slate-50 p-2.5 text-xs text-slate-700">
              Official institutional scholar fields are read-only here. Link existing ANVESHAN Research Scholars under Supervisor or Co-Supervisor roles, or add external/historical records separately below.
            </div>

            <div className="space-y-2">
              <div className="text-xs font-semibold text-slate-800">
                As Supervisor ({supervisorScholars.length})
              </div>
              {supervisorScholars.length === 0 ? (
                <div className="text-xs text-slate-500">No scholars linked as Supervisor.</div>
              ) : (
                supervisorScholars.map(renderScholarRow)
              )}
            </div>

            <div className="space-y-2">
              <div className="text-xs font-semibold text-slate-800">
                As Co-Supervisor ({coSupervisorScholars.length})
              </div>
              {coSupervisorScholars.length === 0 ? (
                <div className="text-xs text-slate-500">No scholars linked as Co-Supervisor.</div>
              ) : (
                coSupervisorScholars.map(renderScholarRow)
              )}
            </div>

            {/* Workflow A: Link Existing ANVESHAN Research Scholar */}
            <div className="rounded border border-slate-200 bg-white p-3 space-y-2.5">
              <div className="text-xs font-semibold text-slate-900">
                A. Link Existing Research Scholar (ANVESHAN Repository)
              </div>
              <div className="grid grid-cols-1 gap-2 sm:grid-cols-3">
                <select
                  aria-label="Link Relationship Role"
                  className="phd-input"
                  value={linkRole}
                  onChange={(e) => setLinkRole(e.target.value as SupervisionRole)}
                >
                  <option value="SUPERVISOR">Supervisor</option>
                  <option value="CO_SUPERVISOR">Co-Supervisor</option>
                </select>
                <input
                  aria-label="Search Canonical Research Scholar"
                  className="phd-input sm:col-span-2"
                  placeholder="Search by scholar name or registration number..."
                  value={linkSearchQuery}
                  onChange={(e) => setLinkSearchQuery(e.target.value)}
                />
              </div>
              <div className="flex gap-2">
                <button
                  type="button"
                  className="vyasa-btn vyasa-btn--outline vyasa-btn--sm"
                  disabled={busy || linkSearching}
                  onClick={() => void handleSearchCanonicalScholars()}
                >
                  {linkSearching ? 'Searching...' : 'Search Scholars'}
                </button>
              </div>

              {linkSearchResults.length > 0 && (
                <div className="space-y-1.5 max-h-56 overflow-y-auto pt-1">
                  {linkSearchResults.map((item) => {
                    const isSelected = selectedLinkScholar?.scholar_key === item.scholar_key;
                    const alreadyHasRole = item.already_linked_roles.includes(linkRole);
                    return (
                      <div
                        key={item.scholar_key}
                        className={`rounded border p-2 text-xs flex flex-wrap justify-between items-center gap-2 ${
                          isSelected ? 'border-slate-900 bg-slate-50' : 'border-slate-200'
                        }`}
                      >
                        <div>
                          <strong>{item.scholar_name}</strong>
                          <span className="ml-2 text-slate-600">
                            Reg: {item.registration_number || '—'}
                          </span>
                          <div className="text-slate-600">
                            {item.department || '—'} • {item.research_centre_name || 'University Centre'} •{' '}
                            {item.current_status}
                          </div>
                          {item.existing_primary_supervisor_name && (
                            <div className="text-[11px] text-slate-500">
                              Primary Supervisor: {item.existing_primary_supervisor_name}
                            </div>
                          )}
                        </div>
                        <button
                          type="button"
                          className="vyasa-btn vyasa-btn--outline vyasa-btn--sm"
                          disabled={alreadyHasRole}
                          onClick={() => setSelectedLinkScholar(item)}
                        >
                          {alreadyHasRole ? `Linked (${linkRole})` : isSelected ? 'Selected' : 'Select'}
                        </button>
                      </div>
                    );
                  })}
                </div>
              )}

              {selectedLinkScholar && (
                <div className="rounded border border-indigo-200 bg-indigo-50 p-2.5 text-xs flex flex-wrap justify-between items-center gap-2">
                  <div>
                    <strong>Selected:</strong> {selectedLinkScholar.scholar_name} (Reg:{' '}
                    {selectedLinkScholar.registration_number || '—'}) as{' '}
                    <strong>{linkRole === 'CO_SUPERVISOR' ? 'Co-Supervisor' : 'Supervisor'}</strong>
                  </div>
                  <div className="flex gap-1.5">
                    <button
                      type="button"
                      className="vyasa-btn vyasa-btn--primary vyasa-btn--sm"
                      disabled={busy}
                      onClick={() => {
                        const target = selectedLinkScholar;
                        void runAction(async () => {
                          const next = await anveshanService.linkEditorCanonicalScholar(csrfToken, {
                            scholar_key: target.scholar_key,
                            supervision_role: linkRole,
                          });
                          setSelectedLinkScholar(null);
                          setLinkSearchResults([]);
                          setLinkSearchQuery('');
                          return next;
                        }, 'Research scholar linked.');
                      }}
                    >
                      Link Scholar
                    </button>
                    <button
                      type="button"
                      className="vyasa-btn vyasa-btn--outline vyasa-btn--sm"
                      onClick={() => setSelectedLinkScholar(null)}
                    >
                      Clear
                    </button>
                  </div>
                </div>
              )}
            </div>

            {/* Workflow B: Add Historical / External Supervision Record */}
            <div className="rounded border border-slate-200 bg-slate-50 p-3 space-y-2">
              <div className="text-xs font-semibold text-slate-800">
                {editingHistScholarId
                  ? 'B. Edit Historical / External Supervision Record'
                  : 'B. Add Historical / External Scholar (Not in Repository)'}
              </div>
              <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
                <input
                  aria-label="Historical Scholar Name"
                  className="phd-input"
                  placeholder="Scholar Name *"
                  value={histScholarForm.scholar_name}
                  onChange={(e) => setHistScholarForm({ ...histScholarForm, scholar_name: e.target.value })}
                />
                <input
                  aria-label="Historical Registration Number"
                  className="phd-input"
                  placeholder="Registration Number"
                  value={histScholarForm.registration_number}
                  onChange={(e) =>
                    setHistScholarForm({ ...histScholarForm, registration_number: e.target.value })
                  }
                />
                <input
                  aria-label="Historical Department"
                  className="phd-input"
                  placeholder="Department"
                  value={histScholarForm.department}
                  onChange={(e) => setHistScholarForm({ ...histScholarForm, department: e.target.value })}
                />
                <select
                  aria-label="Historical Supervision Role"
                  className="phd-input"
                  value={histScholarForm.supervision_role}
                  onChange={(e) =>
                    setHistScholarForm({
                      ...histScholarForm,
                      supervision_role: e.target.value as SupervisionRole,
                    })
                  }
                >
                  <option value="SUPERVISOR">Supervisor</option>
                  <option value="CO_SUPERVISOR">Co-Supervisor</option>
                </select>
                <select
                  aria-label="Historical Scholar Status"
                  className="phd-input"
                  value={histScholarForm.current_status}
                  onChange={(e) => setHistScholarForm({ ...histScholarForm, current_status: e.target.value })}
                >
                  <option value="CURRENTLY_ENROLLED">Currently Enrolled</option>
                  <option value="THESIS_SUBMITTED">Thesis Submitted</option>
                  <option value="DEGREE_AWARDED">Degree Awarded</option>
                </select>
                <input
                  aria-label="Historical Research Topic"
                  className="phd-input"
                  placeholder="Research Topic"
                  value={histScholarForm.research_topic}
                  onChange={(e) => setHistScholarForm({ ...histScholarForm, research_topic: e.target.value })}
                />
              </div>
              <button
                type="button"
                className="vyasa-btn vyasa-btn--primary vyasa-btn--sm"
                disabled={busy || !histScholarForm.scholar_name.trim()}
                onClick={() => {
                  const payload = {
                    ...histScholarForm,
                    registration_number: histScholarForm.registration_number.trim() || null,
                    department: histScholarForm.department.trim() || null,
                    research_topic: histScholarForm.research_topic.trim() || null,
                    registration_date: histScholarForm.registration_date || null,
                    thesis_submission_date: histScholarForm.thesis_submission_date || null,
                    degree_award_date: histScholarForm.degree_award_date || null,
                  };
                  void runAction(async () => {
                    const next = editingHistScholarId
                      ? await anveshanService.updateEditorRecord(
                          csrfToken,
                          'historical-scholars',
                          editingHistScholarId,
                          payload
                        )
                      : await anveshanService.createEditorRecord(
                          csrfToken,
                          'historical-scholars',
                          payload
                        );
                    setEditingHistScholarId(null);
                    setHistScholarForm({
                      scholar_name: '',
                      registration_number: '',
                      department: '',
                      research_topic: '',
                      supervision_role: 'SUPERVISOR',
                      registration_date: '',
                      thesis_submission_date: '',
                      degree_award_date: '',
                      current_status: 'CURRENTLY_ENROLLED',
                    });
                    return next;
                  }, 'Historical supervision record saved.');
                }}
              >
                {editingHistScholarId ? 'Save Record' : 'Add Historical Scholar'}
              </button>
            </div>
          </div>
        );

      case 'awards':
        return (
          <div className="space-y-5">
            <h4 className="text-sm font-semibold text-slate-900">
              Section 8: Awards, Fellowships &amp; Professional Memberships
            </h4>

            {/* A. Awards */}
            <div className="space-y-2">
              <div className="text-xs font-semibold text-slate-800">A. Awards ({ws.awards.length})</div>
              {ws.awards.map((aw: SupervisorAwardItem) => (
                <div key={aw.id} className="rounded border border-slate-200 p-2.5 text-xs flex justify-between gap-2">
                  <div><strong>{aw.award_name}</strong> • {aw.awarding_organization} ({aw.award_year})</div>
                  <div className="flex gap-1.5">
                    <button type="button" className="vyasa-btn vyasa-btn--outline vyasa-btn--sm" onClick={() => { setEditingAwardId(aw.id); setAwardForm({ award_name: aw.award_name, awarding_organization: aw.awarding_organization, award_year: String(aw.award_year), description: aw.description || '' }); }}>Edit</button>
                    <button type="button" className="vyasa-btn vyasa-btn--outline vyasa-btn--sm" onClick={() => setPendingDelete({ resource: 'awards', id: aw.id, label: 'Award', itemName: aw.award_name, okText: 'Award removed.' })}>Remove</button>
                  </div>
                </div>
              ))}
              <div className="rounded border border-slate-200 bg-slate-50 p-2.5 grid grid-cols-1 gap-2 sm:grid-cols-3">
                <input aria-label="Award Name" className="phd-input" placeholder="Award Name *" value={awardForm.award_name} onChange={(e) => setAwardForm({ ...awardForm, award_name: e.target.value })} />
                <input aria-label="Awarding Organization" className="phd-input" placeholder="Organization *" value={awardForm.awarding_organization} onChange={(e) => setAwardForm({ ...awardForm, awarding_organization: e.target.value })} />
                <input aria-label="Award Year" type="number" className="phd-input" placeholder="Year" value={awardForm.award_year} onChange={(e) => setAwardForm({ ...awardForm, award_year: e.target.value })} />
                <button
                  type="button"
                  className="vyasa-btn vyasa-btn--outline vyasa-btn--sm sm:col-span-3 justify-self-start"
                  disabled={busy || !awardForm.award_name.trim() || !awardForm.awarding_organization.trim()}
                  onClick={() => {
                    const payload = { ...awardForm, award_year: Number(awardForm.award_year) || new Date().getFullYear(), description: awardForm.description.trim() || null };
                    void runAction(async () => {
                      const next = editingAwardId
                        ? await anveshanService.updateEditorRecord(csrfToken, 'awards', editingAwardId, payload)
                        : await anveshanService.createEditorRecord(csrfToken, 'awards', payload);
                      setEditingAwardId(null);
                      setAwardForm({ award_name: '', awarding_organization: '', award_year: String(new Date().getFullYear()), description: '' });
                      return next;
                    }, 'Award saved.');
                  }}
                >
                  {editingAwardId ? 'Save Award' : 'Add Award'}
                </button>
              </div>
            </div>

            {/* B. Fellowships */}
            <div className="space-y-2">
              <div className="text-xs font-semibold text-slate-800">B. Fellowships ({ws.fellowships.length})</div>
              {ws.fellowships.map((fw: SupervisorFellowshipItem) => (
                <div key={fw.id} className="rounded border border-slate-200 p-2.5 text-xs flex justify-between gap-2">
                  <div><strong>{fw.fellowship_name}</strong> • {fw.funding_organization} ({fw.award_year})</div>
                  <div className="flex gap-1.5">
                    <button type="button" className="vyasa-btn vyasa-btn--outline vyasa-btn--sm" onClick={() => { setEditingFellowId(fw.id); setFellowForm({ fellowship_name: fw.fellowship_name, funding_organization: fw.funding_organization, award_year: String(fw.award_year), duration: fw.duration || '', description: fw.description || '' }); }}>Edit</button>
                    <button type="button" className="vyasa-btn vyasa-btn--outline vyasa-btn--sm" onClick={() => setPendingDelete({ resource: 'fellowships', id: fw.id, label: 'Fellowship', itemName: fw.fellowship_name, okText: 'Fellowship removed.' })}>Remove</button>
                  </div>
                </div>
              ))}
              <div className="rounded border border-slate-200 bg-slate-50 p-2.5 grid grid-cols-1 gap-2 sm:grid-cols-3">
                <input aria-label="Fellowship Name" className="phd-input" placeholder="Fellowship Name *" value={fellowForm.fellowship_name} onChange={(e) => setFellowForm({ ...fellowForm, fellowship_name: e.target.value })} />
                <input aria-label="Fellowship Funding Organization" className="phd-input" placeholder="Funding Organization *" value={fellowForm.funding_organization} onChange={(e) => setFellowForm({ ...fellowForm, funding_organization: e.target.value })} />
                <input aria-label="Fellowship Year" type="number" className="phd-input" placeholder="Year" value={fellowForm.award_year} onChange={(e) => setFellowForm({ ...fellowForm, award_year: e.target.value })} />
                <button
                  type="button"
                  className="vyasa-btn vyasa-btn--outline vyasa-btn--sm sm:col-span-3 justify-self-start"
                  disabled={busy || !fellowForm.fellowship_name.trim() || !fellowForm.funding_organization.trim()}
                  onClick={() => {
                    const payload = { ...fellowForm, award_year: Number(fellowForm.award_year) || new Date().getFullYear(), duration: fellowForm.duration.trim() || null, description: fellowForm.description.trim() || null };
                    void runAction(async () => {
                      const next = editingFellowId
                        ? await anveshanService.updateEditorRecord(csrfToken, 'fellowships', editingFellowId, payload)
                        : await anveshanService.createEditorRecord(csrfToken, 'fellowships', payload);
                      setEditingFellowId(null);
                      setFellowForm({ fellowship_name: '', funding_organization: '', award_year: String(new Date().getFullYear()), duration: '', description: '' });
                      return next;
                    }, 'Fellowship saved.');
                  }}
                >
                  {editingFellowId ? 'Save Fellowship' : 'Add Fellowship'}
                </button>
              </div>
            </div>

            {/* C. Memberships */}
            <div className="space-y-2">
              <div className="text-xs font-semibold text-slate-800">C. Professional Memberships ({ws.memberships.length})</div>
              {ws.memberships.map((mb: SupervisorMembershipItem) => (
                <div key={mb.id} className="rounded border border-slate-200 p-2.5 text-xs flex justify-between gap-2">
                  <div><strong>{mb.organization}</strong> • {mb.membership_type} ({mb.current_status})</div>
                  <div className="flex gap-1.5">
                    <button type="button" className="vyasa-btn vyasa-btn--outline vyasa-btn--sm" onClick={() => { setEditingMemberId(mb.id); setMemberForm({ organization: mb.organization, membership_type: mb.membership_type, membership_id: mb.membership_id || '', start_date: mb.start_date || '', expiry_date: mb.expiry_date || '', current_status: mb.current_status }); }}>Edit</button>
                    <button type="button" className="vyasa-btn vyasa-btn--outline vyasa-btn--sm" onClick={() => setPendingDelete({ resource: 'memberships', id: mb.id, label: 'Membership', itemName: mb.organization, okText: 'Membership removed.' })}>Remove</button>
                  </div>
                </div>
              ))}
              <div className="rounded border border-slate-200 bg-slate-50 p-2.5 grid grid-cols-1 gap-2 sm:grid-cols-3">
                <input aria-label="Membership Organization" className="phd-input" placeholder="Organization *" value={memberForm.organization} onChange={(e) => setMemberForm({ ...memberForm, organization: e.target.value })} />
                <input aria-label="Membership Type" className="phd-input" placeholder="Type (e.g. Fellow / Life Member) *" value={memberForm.membership_type} onChange={(e) => setMemberForm({ ...memberForm, membership_type: e.target.value })} />
                <input aria-label="Membership ID" className="phd-input" placeholder="Membership ID" value={memberForm.membership_id} onChange={(e) => setMemberForm({ ...memberForm, membership_id: e.target.value })} />
                <button
                  type="button"
                  className="vyasa-btn vyasa-btn--outline vyasa-btn--sm sm:col-span-3 justify-self-start"
                  disabled={busy || !memberForm.organization.trim() || !memberForm.membership_type.trim()}
                  onClick={() => {
                    const payload = { ...memberForm, membership_id: memberForm.membership_id.trim() || null, start_date: memberForm.start_date || null, expiry_date: memberForm.expiry_date || null };
                    void runAction(async () => {
                      const next = editingMemberId
                        ? await anveshanService.updateEditorRecord(csrfToken, 'memberships', editingMemberId, payload)
                        : await anveshanService.createEditorRecord(csrfToken, 'memberships', payload);
                      setEditingMemberId(null);
                      setMemberForm({ organization: '', membership_type: 'Life Member', membership_id: '', start_date: '', expiry_date: '', current_status: 'ACTIVE' });
                      return next;
                    }, 'Membership saved.');
                  }}
                >
                  {editingMemberId ? 'Save Membership' : 'Add Membership'}
                </button>
              </div>
            </div>
          </div>
        );

      case 'cv':
        return (
          <div className="space-y-4">
            <h4 className="text-sm font-semibold text-slate-900">
              Section 9: Academic Achievements &amp; CV
            </h4>
            <div className="phd-field">
              <label htmlFor="ed-achievements">Academic Achievements</label>
              <textarea
                id="ed-achievements"
                className="phd-textarea"
                rows={3}
                value={achievements}
                onChange={(e) => {
                  setAchievements(e.target.value);
                  setDirty(true);
                }}
              />
            </div>
            <div className="phd-field">
              <label htmlFor="ed-recognitions">Professional Recognitions</label>
              <textarea
                id="ed-recognitions"
                className="phd-textarea"
                rows={3}
                value={recognitions}
                onChange={(e) => {
                  setRecognitions(e.target.value);
                  setDirty(true);
                }}
              />
            </div>
            <button
              type="button"
              className="vyasa-btn vyasa-btn--primary vyasa-btn--sm"
              disabled={busy}
              onClick={() =>
                void runAction(
                  () =>
                    anveshanService.patchEditorSection(csrfToken, 'achievements', {
                      research_achievements: achievements.trim() || null,
                      professional_recognitions: recognitions.trim() || null,
                    }),
                  'Achievements & recognitions saved.'
                )
              }
            >
              {busy ? 'Saving...' : 'Save Section'}
            </button>

            <div className="border-t border-slate-200 pt-4 space-y-3" data-testid="editor-cv-section">
              <h5 className="text-xs font-semibold uppercase tracking-wide text-slate-700">
                Academic CV (PDF • Max 10 MB • Private Until Opt-In &amp; Manager Approval)
              </h5>
              <div className="text-xs text-slate-600 space-y-1">
                {ws.has_cv ? (
                  <>
                    <div>
                      Current File: <strong>{ws.cv_filename}</strong>
                      {ws.cv_version_number ? ` (v${ws.cv_version_number})` : ''} • Review Status:{' '}
                      <strong>{ws.cv_review_status}</strong> • Last Updated:{' '}
                      {ws.cv_last_updated_at ? new Date(ws.cv_last_updated_at).toLocaleString() : '—'}
                    </div>
                    <div className="flex flex-wrap items-center gap-2 pt-0.5">
                      <span>
                        Supervisor Opt-In:{' '}
                        <strong>{ws.cv_is_public_opted_in ? 'Public Display Requested' : 'Private (default)'}</strong>
                      </span>
                      <span>•</span>
                      <span>
                        Manager Approval:{' '}
                        <strong>{ws.cv_has_approved_version ? 'Approved' : 'Pending / Not Approved'}</strong>
                      </span>
                      <span>•</span>
                      <span>
                        Public Visibility:{' '}
                        <strong>{ws.cv_is_publicly_accessible ? 'Publicly Visible' : 'Private'}</strong>
                      </span>
                    </div>
                    {ws.cv_review_comment && (
                      <div className="rounded border border-amber-200 bg-amber-50 px-2.5 py-1.5 text-amber-900">
                        Manager Feedback: {ws.cv_review_comment}
                      </div>
                    )}
                  </>
                ) : (
                  'No Academic CV uploaded yet.'
                )}
              </div>
              <div className="flex flex-wrap items-center gap-2">
                <input
                  type="file"
                  aria-label="Upload Academic CV PDF"
                  accept="application/pdf,.pdf"
                  onChange={(e) => setCvFile(e.target.files?.[0] || null)}
                />
                <button
                  type="button"
                  className="vyasa-btn vyasa-btn--outline vyasa-btn--sm"
                  disabled={busy || !cvFile}
                  onClick={() => {
                    if (!cvFile) return;
                    void runAction(async () => {
                      const next = await anveshanService.uploadEditorCv(csrfToken, cvFile);
                      setCvFile(null);
                      return next;
                    }, 'Academic CV uploaded privately.');
                  }}
                >
                  {ws.has_cv ? 'Replace CV' : 'Upload CV'}
                </button>
                {ws.has_cv && (
                  <button type="button" className="vyasa-btn vyasa-btn--outline vyasa-btn--sm" onClick={() => void handleCvPreview()}>
                    Preview CV
                  </button>
                )}
              </div>

              {ws.has_cv && (
                <div className="rounded border border-slate-200 bg-slate-50 p-3 space-y-2">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div>
                      <div className="text-xs font-semibold text-slate-800">Public CV Visibility</div>
                      <div className="text-[11px] text-slate-600">
                        Your CV remains private until you request public display and your ANVESHAN Research Manager approves the current version.
                      </div>
                    </div>
                    <div className="flex flex-wrap gap-2">
                      <button
                        type="button"
                        className={`vyasa-btn vyasa-btn--sm ${
                          !ws.cv_is_public_opted_in ? 'vyasa-btn--primary' : 'vyasa-btn--outline'
                        }`}
                        disabled={busy || !ws.cv_is_public_opted_in}
                        onClick={() =>
                          void runAction(
                            () => anveshanService.setEditorCvVisibility(csrfToken, false),
                            'Public CV opt-in withdrawn. CV is now private.'
                          )
                        }
                      >
                        {ws.cv_is_public_opted_in ? 'Withdraw Public Opt-In' : 'Private (default)'}
                      </button>
                      <button
                        type="button"
                        className={`vyasa-btn vyasa-btn--sm ${
                          ws.cv_is_public_opted_in ? 'vyasa-btn--primary' : 'vyasa-btn--outline'
                        }`}
                        disabled={busy || ws.cv_is_public_opted_in}
                        onClick={() =>
                          void runAction(
                            () => anveshanService.setEditorCvVisibility(csrfToken, true),
                            'Public CV display requested and submitted for Manager approval.'
                          )
                        }
                      >
                        Request Public Display
                      </button>
                    </div>
                  </div>
                </div>
              )}
            </div>
          </div>
        );

      case 'preview':
        return (
          <div className="space-y-3 text-xs">
            <h4 className="text-sm font-semibold text-slate-900">Final Profile Preview</h4>
            <div className="rounded border border-slate-200 bg-slate-50 p-3">
              <div className="font-semibold text-slate-900">{ws.full_name}</div>
              <div className="text-slate-600">
                {ws.designation || 'Supervisor'} • {ws.subject_name || '—'} • {ws.research_centre_name || '—'}
              </div>
              {ws.public_bio && <p className="mt-2 text-slate-700">{ws.public_bio}</p>}
            </div>
            <div className="grid grid-cols-2 gap-2 sm:grid-cols-3">
              <div className="rounded border border-slate-200 p-2">Publications: <strong>{ws.publications.length}</strong></div>
              <div className="rounded border border-slate-200 p-2">Projects: <strong>{ws.projects.length}</strong></div>
              <div className="rounded border border-slate-200 p-2">Patents: <strong>{ws.patents.length}</strong></div>
              <div className="rounded border border-slate-200 p-2">Copyrights: <strong>{ws.copyrights.length}</strong></div>
              <div className="rounded border border-slate-200 p-2">Consultancies: <strong>{ws.consultancies.length}</strong></div>
              <div className="rounded border border-slate-200 p-2">Scholars: <strong>{ws.scholars.length}</strong></div>
              <div className="rounded border border-slate-200 p-2">Awards: <strong>{ws.awards.length}</strong></div>
              <div className="rounded border border-slate-200 p-2">Fellowships: <strong>{ws.fellowships.length}</strong></div>
              <div className="rounded border border-slate-200 p-2">Memberships: <strong>{ws.memberships.length}</strong></div>
            </div>
          </div>
        );
    }
  };

  return (
    <div data-testid="supervisor-full-profile-editor" className="mt-2 min-w-0 overflow-x-hidden">
      <div className="mb-3 flex flex-wrap items-center justify-between gap-2 rounded border border-slate-200 bg-slate-50 px-3 py-2 text-xs text-slate-700">
        <span>
          Public visibility remains governed by your ANVESHAN Research Manager. Private CVs and contact numbers are never exposed publicly.
        </span>
        {dirty && (
          <span
            data-testid="unsaved-changes-indicator"
            className="rounded-full bg-amber-100 px-2.5 py-0.5 font-semibold text-amber-900"
          >
            Unsaved changes in current section
          </span>
        )}
      </div>

      {errorMsg && <div className="phd-banner-error mb-3" role="alert">{errorMsg}</div>}
      {successMsg && <div className="phd-banner-info mb-3">{successMsg}</div>}

      <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem', minWidth: 0 }}>
        <div
          role="tablist"
          aria-label="Profile Editor Sections"
          data-testid="profile-editor-section-nav"
          className="phd-tabs-bar"
          style={{
            display: 'flex',
            flexWrap: 'wrap',
            gap: '0.4rem',
            borderBottom: '2px solid #e2e8f0',
            paddingBottom: '0.65rem',
          }}
        >
          {SECTIONS.map((sec) => {
            const active = activeSection === sec.id;
            const complete = isSectionComplete(sec.id);
            return (
              <button
                key={sec.id}
                role="tab"
                type="button"
                aria-selected={active}
                onClick={() => handleSwitchSection(sec.id)}
                className={`phd-tab-btn ${active ? 'is-active' : ''}`}
                style={{
                  display: 'inline-flex',
                  alignItems: 'center',
                  gap: '0.4rem',
                  padding: '0.4rem 0.7rem',
                  fontSize: '0.78rem',
                  fontWeight: 600,
                  borderRadius: '6px',
                  border: active ? '1px solid #0f2b48' : '1px solid #cbd5e1',
                  background: active ? '#0f2b48' : '#ffffff',
                  color: active ? '#ffffff' : '#334155',
                  cursor: 'pointer',
                  whiteSpace: 'nowrap',
                }}
              >
                <span>
                  {sec.number}. {sec.label}
                </span>
                {sec.id !== 'preview' && (
                  <span
                    aria-hidden="true"
                    style={{
                      display: 'inline-block',
                      width: '7px',
                      height: '7px',
                      borderRadius: '9999px',
                      backgroundColor: complete ? '#22c55e' : active ? '#94a3b8' : '#cbd5e1',
                    }}
                    title={complete ? 'Completed' : 'Incomplete'}
                  />
                )}
              </button>
            );
          })}
        </div>

        <div style={{ minWidth: 0 }}>{renderSection()}</div>
      </div>

      <ConfirmDialog
        isOpen={Boolean(pendingDelete)}
        title={`Remove ${pendingDelete?.label || 'Record'}?`}
        message={
          pendingDelete
            ? `Are you sure you want to remove "${pendingDelete.itemName}"? This action cannot be undone.`
            : ''
        }
        confirmLabel="Remove"
        variant="danger"
        isLoading={busy}
        onConfirm={() => {
          if (!pendingDelete) return;
          const target = pendingDelete;
          void runAction(
            () =>
              target.resource === 'scholar-links'
                ? anveshanService.unlinkEditorCanonicalScholar(csrfToken, target.id)
                : anveshanService.deleteEditorRecord(csrfToken, target.resource, target.id),
            target.okText
          ).then((ok) => {
            if (ok) setPendingDelete(null);
          });
        }}
        onCancel={() => {
          if (!busy) setPendingDelete(null);
        }}
      />

      <Modal
        isOpen={Boolean(pendingSection)}
        onClose={() => {
          if (!busy) setPendingSection(null);
        }}
        title="Unsaved Changes"
        footer={
          <div style={{ display: 'flex', justifyContent: 'flex-end', gap: '0.5rem', flexWrap: 'wrap' }}>
            <Button
              type="button"
              variant="outline"
              size="sm"
              disabled={busy}
              onClick={() => setPendingSection(null)}
            >
              Cancel
            </Button>
            <Button
              type="button"
              variant="primary"
              size="sm"
              style={{ background: '#dc2626', borderColor: '#dc2626', color: '#ffffff' }}
              disabled={busy}
              onClick={() => {
                if (!pendingSection) return;
                const nextSec = pendingSection;
                syncFromWorkspace(ws);
                setErrorMsg(null);
                setSuccessMsg(null);
                setActiveSection(nextSec);
                setPendingSection(null);
              }}
            >
              Discard &amp; Switch
            </Button>
            {(['basic', 'research', 'identifiers', 'cv'] as EditorSectionId[]).includes(activeSection) && (
              <Button
                type="button"
                variant="primary"
                size="sm"
                isLoading={busy}
                disabled={busy}
                onClick={() => {
                  if (!pendingSection) return;
                  const nextSec = pendingSection;
                  void saveCurrentSection().then((ok) => {
                    if (ok) {
                      setActiveSection(nextSec);
                      setPendingSection(null);
                    }
                  });
                }}
              >
                Save &amp; Switch
              </Button>
            )}
          </div>
        }
      >
        <p style={{ margin: 0, fontSize: '0.9rem', color: '#334155', lineHeight: 1.55 }}>
          You have unsaved changes in the current section. Save your changes before switching sections, or discard them.
        </p>
      </Modal>
    </div>
  );
};
