import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { AppIcon, Badge, Button, Card, LoadingState, Modal, PageContainer } from '@vyasa/ui';
import { executiveReportService } from '../services/executiveReportService';
import {
  CentralExecutiveReportDetailResponse,
  CentralExecutiveReportHistoryItem,
  ExecutiveScopeType,
  PillarComponentOption,
  PillarDescriptor,
  PillarSectionOption,
  ReportPlatformDiscoveryResponse,
} from '../types/executiveReport';
import './CaseReview.css';

const formatFileSize = (bytes?: number | null): string => {
  if (!bytes || bytes <= 0) return '—';
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
};

const getStatusBadgeVariant = (status: string): 'teal' | 'saffron' | 'neutral' | 'danger' => {
  switch (status) {
    case 'COMPLETED':
      return 'teal';
    case 'FAILED':
      return 'danger';
    default:
      return 'saffron';
  }
};

const buildDefaultFilters = (pillar: PillarDescriptor | undefined): Record<string, unknown> => {
  if (!pillar) return {};
  const defaults: Record<string, unknown> = {};
  for (const f of pillar.filters) {
    if (f.default_value !== undefined) {
      defaults[f.key] = f.default_value;
    }
  }
  return defaults;
};

const flattenSnapshotSummary = (snapshot?: Record<string, unknown> | null): Array<{ label: string; value: string }> => {
  if (!snapshot) return [];
  const entries: Array<{ label: string; value: string }> = [];

  // Handle NIVARAN nested executive_summary cleanly if present
  const nestedExec = snapshot.executive_summary as Record<string, unknown> | undefined;
  const source = nestedExec && typeof nestedExec === 'object' ? nestedExec : snapshot;

  for (const [key, val] of Object.entries(source)) {
    if (
      val === null ||
      val === undefined ||
      typeof val === 'object' ||
      key === 'pillar_key' ||
      key === 'scope_type'
    ) {
      continue;
    }
    const label = key
      .replace(/_/g, ' ')
      .replace(/\bpct\b/i, '%')
      .replace(/\binr\b/i, '(INR)')
      .replace(/\b\w/g, (c) => c.toUpperCase());
    entries.push({ label, value: String(val) });
    if (entries.length >= 9) break;
  }
  return entries;
};

export const DeanExecutiveReportsPage: React.FC = () => {
  const navigate = useNavigate();

  // Platform Discovery & Centralized History State
  const [discovery, setDiscovery] = useState<ReportPlatformDiscoveryResponse | null>(null);
  const [historyItems, setHistoryItems] = useState<CentralExecutiveReportHistoryItem[]>([]);
  const [historyTotal, setHistoryTotal] = useState(0);
  const [historyPage, setHistoryPage] = useState(1);
  const [historyTotalPages, setHistoryTotalPages] = useState(1);

  const [initialLoading, setInitialLoading] = useState(true);
  const [historyLoading, setHistoryLoading] = useState(false);
  const [loadError, setLoadError] = useState<string | null>(null);

  // Dynamic Generator Configuration State
  const [scopeType, setScopeType] = useState<ExecutiveScopeType>('ECOSYSTEM');
  const [selectedPillarKey, setSelectedPillarKey] = useState<string>('');
  const [reportType, setReportType] = useState<string>('ECOSYSTEM_CONSOLIDATED');
  const [sectionType, setSectionType] = useState<string>('');
  const [sectionId, setSectionId] = useState<string>('');
  const [periodPreset, setPeriodPreset] = useState<string>('LAST_30_DAYS');
  const [startDate, setStartDate] = useState<string>('');
  const [endDate, setEndDate] = useState<string>('');
  const [pillarFilters, setPillarFilters] = useState<Record<string, unknown>>({});
  const [selectedComponents, setSelectedComponents] = useState<string[]>([]);
  const [customTitle, setCustomTitle] = useState<string>('');

  // Generation State
  const [generating, setGenerating] = useState(false);
  const [validationError, setValidationError] = useState<string | null>(null);
  const [latestGenerated, setLatestGenerated] =
    useState<CentralExecutiveReportDetailResponse | null>(null);

  // History Filters State
  const [searchQuery, setSearchQuery] = useState('');
  const [filterPillar, setFilterPillar] = useState<string>('ALL');
  const [filterScope, setFilterScope] = useState<string>('ALL');
  const [filterStatus, setFilterStatus] = useState<string>('ALL');

  // Detail & PDF Preview Modals
  const [detailReport, setDetailReport] = useState<CentralExecutiveReportDetailResponse | null>(
    null
  );
  const [detailLoading, setDetailLoading] = useState(false);
  const [previewReport, setPreviewReport] = useState<CentralExecutiveReportHistoryItem | null>(
    null
  );
  const [previewBlobUrl, setPreviewBlobUrl] = useState<string | null>(null);
  const [previewLoading, setPreviewLoading] = useState(false);
  const [previewError, setPreviewError] = useState<string | null>(null);
  const [downloadingId, setDownloadingId] = useState<string | null>(null);

  const selectedPillar = useMemo<PillarDescriptor | undefined>(() => {
    if (!discovery || !selectedPillarKey) return undefined;
    return discovery.pillars.find((p) => p.pillar_key === selectedPillarKey);
  }, [discovery, selectedPillarKey]);

  const applyPillarSelection = useCallback(
    (
      nextScope: ExecutiveScopeType,
      nextPillarKey: string,
      disc: ReportPlatformDiscoveryResponse | null
    ) => {
      setScopeType(nextScope);
      setValidationError(null);
      if (nextScope === 'ECOSYSTEM') {
        setSelectedPillarKey('');
        setReportType(disc?.ecosystem_report_types[0]?.key || 'ECOSYSTEM_CONSOLIDATED');
        setSectionType('');
        setSectionId('');
        setPillarFilters({});
        setSelectedComponents(
          (disc?.ecosystem_components || [])
            .filter((c) => c.default_selected)
            .map((c) => c.key)
        );
        return;
      }

      const pillar = disc?.pillars.find((p) => p.pillar_key === nextPillarKey) || disc?.pillars[0];
      if (!pillar) return;
      setSelectedPillarKey(pillar.pillar_key);

      if (nextScope === 'SECTION') {
        setReportType('SECTION');
        const defaultSecType = pillar.section_types[0]?.value || '';
        setSectionType(defaultSecType);
        const firstSection = pillar.sections.find((s) => s.section_type === defaultSecType);
        setSectionId(firstSection?.id || '');
      } else {
        const nonSecRt = pillar.report_types.find((rt) => !rt.requires_section);
        setReportType(nonSecRt?.key || pillar.report_types[0]?.key || 'OVERALL');
        setSectionType('');
        setSectionId('');
      }

      setPillarFilters(buildDefaultFilters(pillar));
      setSelectedComponents(
        pillar.components.filter((c) => c.default_selected).map((c) => c.key)
      );
    },
    []
  );

  const loadHistory = useCallback(
    async (
      targetPage: number = historyPage,
      searchVal: string = searchQuery,
      pillarVal: string = filterPillar,
      scopeVal: string = filterScope,
      statusVal: string = filterStatus
    ) => {
      try {
        setHistoryLoading(true);
        const res = await executiveReportService.listReports({
          page: targetPage,
          page_size: 10,
          search: searchVal.trim() || undefined,
          pillar_key: pillarVal !== 'ALL' ? pillarVal : undefined,
          scope_type: scopeVal !== 'ALL' ? scopeVal : undefined,
          status: statusVal !== 'ALL' ? statusVal : undefined,
        });
        setHistoryItems(res.items);
        setHistoryTotal(res.total);
        setHistoryPage(res.page);
        setHistoryTotalPages(res.total_pages || 1);
      } catch (err: unknown) {
        setLoadError(
          err instanceof Error ? err.message : 'Failed to load executive report history.'
        );
      } finally {
        setHistoryLoading(false);
      }
    },
    [historyPage, searchQuery, filterPillar, filterScope, filterStatus]
  );

  useEffect(() => {
    const init = async () => {
      try {
        setInitialLoading(true);
        setLoadError(null);
        const [discRes, histRes] = await Promise.all([
          executiveReportService.getPlatformDiscovery(),
          executiveReportService.listReports({ page: 1, page_size: 10 }),
        ]);
        setDiscovery(discRes);
        applyPillarSelection('ECOSYSTEM', discRes.pillars[0]?.pillar_key || '', discRes);
        setHistoryItems(histRes.items);
        setHistoryTotal(histRes.total);
        setHistoryPage(histRes.page);
        setHistoryTotalPages(histRes.total_pages || 1);
      } catch (err: unknown) {
        setLoadError(
          err instanceof Error
            ? err.message
            : 'Unable to load VYASAⁿ Executive Intelligence platform.'
        );
      } finally {
        setInitialLoading(false);
      }
    };
    init();
  }, [applyPillarSelection]);

  const activeComponentOptions = useMemo<PillarComponentOption[]>(() => {
    if (!discovery) return [];
    if (scopeType === 'ECOSYSTEM') return discovery.ecosystem_components;
    return selectedPillar?.components || [];
  }, [discovery, scopeType, selectedPillar]);

  const sectionsForSelectedType = useMemo<PillarSectionOption[]>(() => {
    if (!selectedPillar || !sectionType) return [];
    return selectedPillar.sections.filter((s) => s.section_type === sectionType);
  }, [selectedPillar, sectionType]);

  const handleSectionTypeChange = (nextSecType: string) => {
    setSectionType(nextSecType);
    const matches = (selectedPillar?.sections || []).filter(
      (s) => s.section_type === nextSecType
    );
    setSectionId(matches[0]?.id || '');
  };

  const toggleComponent = (key: string) => {
    if (key === 'methodology') return;
    setSelectedComponents((prev) =>
      prev.includes(key) ? prev.filter((item) => item !== key) : [...prev, key]
    );
  };

  const handleGenerate = async () => {
    setValidationError(null);

    if (scopeType !== 'ECOSYSTEM' && !selectedPillarKey) {
      setValidationError('Please select a target VYASAⁿ pillar.');
      return;
    }
    if (scopeType === 'SECTION' && (!sectionType || !sectionId)) {
      setValidationError('Please select a valid section type and target section.');
      return;
    }
    if (periodPreset === 'CUSTOM') {
      if (!startDate || !endDate) {
        setValidationError('Please provide both start date and end date for a custom period.');
        return;
      }
      if (startDate > endDate) {
        setValidationError('Start date cannot be later than end date.');
        return;
      }
    }

    try {
      setGenerating(true);
      const created = await executiveReportService.generateReport({
        scope_type: scopeType,
        pillar_key: scopeType === 'ECOSYSTEM' ? null : selectedPillarKey,
        report_type: reportType,
        section_type: scopeType === 'SECTION' ? sectionType : null,
        section_id: scopeType === 'SECTION' ? sectionId : null,
        period_preset: periodPreset,
        start_date: periodPreset === 'CUSTOM' ? startDate : null,
        end_date: periodPreset === 'CUSTOM' ? endDate : null,
        filters: scopeType === 'ECOSYSTEM' ? {} : pillarFilters,
        selected_components: selectedComponents,
        title: customTitle.trim() || null,
      });
      setLatestGenerated(created);
      await loadHistory(1, searchQuery, filterPillar, filterScope, filterStatus);
    } catch (err: unknown) {
      setValidationError(err instanceof Error ? err.message : 'Report generation failed.');
      await loadHistory(1, searchQuery, filterPillar, filterScope, filterStatus);
    } finally {
      setGenerating(false);
    }
  };

  const handleOpenDetail = async (item: CentralExecutiveReportHistoryItem) => {
    try {
      setDetailLoading(true);
      const detail = await executiveReportService.getReportDetail(item.id);
      setDetailReport(detail);
    } catch (err: unknown) {
      setValidationError(
        err instanceof Error ? err.message : 'Unable to load report details.'
      );
    } finally {
      setDetailLoading(false);
    }
  };

  const handleOpenPreview = async (item: CentralExecutiveReportHistoryItem) => {
    setPreviewReport(item);
    setPreviewError(null);
    setPreviewLoading(true);
    if (previewBlobUrl) {
      window.URL.revokeObjectURL(previewBlobUrl);
      setPreviewBlobUrl(null);
    }
    try {
      const blob = await executiveReportService.fetchReportPdfBlob(item.id, true);
      const url = window.URL.createObjectURL(blob);
      setPreviewBlobUrl(url);
    } catch (err: unknown) {
      setPreviewError(err instanceof Error ? err.message : 'Unable to stream PDF preview.');
    } finally {
      setPreviewLoading(false);
    }
  };

  const handleClosePreview = () => {
    if (previewBlobUrl) {
      window.URL.revokeObjectURL(previewBlobUrl);
      setPreviewBlobUrl(null);
    }
    setPreviewReport(null);
    setPreviewError(null);
  };

  const handleDownload = async (item: CentralExecutiveReportHistoryItem) => {
    try {
      setDownloadingId(item.id);
      await executiveReportService.downloadReportPdf(item.id, item.file_name);
    } catch (err: unknown) {
      setValidationError(err instanceof Error ? err.message : 'Failed to download PDF.');
    } finally {
      setDownloadingId(null);
    }
  };

  useEffect(() => {
    return () => {
      if (previewBlobUrl) {
        window.URL.revokeObjectURL(previewBlobUrl);
      }
    };
  }, [previewBlobUrl]);

  if (initialLoading) {
    return (
      <PageContainer style={{ padding: '32px 0 60px' }}>
        <LoadingState message="Discovering VYASAⁿ governance pillars and loading central report history..." />
      </PageContainer>
    );
  }

  return (
    <PageContainer style={{ padding: '32px 0 60px' }}>
      {/* HEADER */}
      <div
        style={{
          display: 'flex',
          flexWrap: 'wrap',
          justifyContent: 'space-between',
          alignItems: 'flex-start',
          gap: '16px',
          marginBottom: '24px',
          paddingBottom: '20px',
          borderBottom: '1px solid #e2e8f0',
        }}
      >
        <div>
          <div style={{ display: 'flex', alignItems: 'center', gap: '10px', marginBottom: '6px' }}>
            <Badge variant="primary" size="sm">
              VYASAⁿ EXECUTIVE INTELLIGENCE
            </Badge>
            <Badge variant="teal" size="sm">
              {discovery?.pillars.length || 0} ACTIVE PILLARS &bull; IST ({discovery?.timezone || 'Asia/Kolkata'})
            </Badge>
          </div>
          <h1
            style={{
              margin: '0 0 6px',
              fontSize: '26px',
              fontWeight: 800,
              color: 'var(--vyasa-navy, #0f2b48)',
              letterSpacing: '-0.02em',
            }}
          >
            Centralized Multi-Pillar Executive Reports
          </h1>
          <p style={{ margin: 0, fontSize: '14px', color: '#475569', maxWidth: '780px' }}>
            Generate verified institutional PDF dossiers across the complete VYASAⁿ ecosystem or
            individual pillars (SAMIKSHA, NIVARAN, ANUDAAN, Knowledge Centre) using live database
            records, dynamic pillar-specific filters, and immutable archived PDF history.
          </p>
        </div>

        <div style={{ display: 'flex', gap: '10px', flexWrap: 'wrap' }}>
          <Button
            variant="outline"
            size="sm"
            onClick={() => navigate('/atharva-veda/dean/dashboard')}
          >
            <AppIcon name="arrow-left" size={15} style={{ marginRight: '6px' }} />
            Back to Command Center
          </Button>
        </div>
      </div>

      {loadError && (
        <div
          role="alert"
          style={{
            marginBottom: '20px',
            padding: '12px 16px',
            borderRadius: '8px',
            backgroundColor: '#fef2f2',
            border: '1px solid #fecaca',
            color: '#991b1b',
            fontSize: '13px',
            fontWeight: 600,
          }}
        >
          {loadError}
        </div>
      )}

      {/* GENERATOR WORKSPACE */}
      <Card
        style={{
          marginBottom: '28px',
          padding: '24px',
          border: '1px solid #cbd5e1',
          boxShadow: '0 2px 10px rgba(15, 43, 72, 0.05)',
        }}
      >
        <div
          style={{
            display: 'flex',
            justifyContent: 'space-between',
            alignItems: 'center',
            marginBottom: '18px',
            flexWrap: 'wrap',
            gap: '8px',
          }}
        >
          <div>
            <h2
              style={{
                margin: 0,
                fontSize: '18px',
                fontWeight: 700,
                color: 'var(--vyasa-navy, #0f2b48)',
              }}
            >
              Generate Executive Report
            </h2>
            <p style={{ margin: '2px 0 0', fontSize: '13px', color: '#64748b' }}>
              Select ecosystem or an individual registered pillar; configuration filters update
              dynamically per pillar.
            </p>
          </div>
        </div>

        {/* 1. Primary Scope Selector */}
        <div style={{ marginBottom: '18px' }}>
          <div
            style={{
              fontSize: '12px',
              fontWeight: 700,
              color: '#334155',
              textTransform: 'uppercase',
              letterSpacing: '0.04em',
              marginBottom: '8px',
            }}
          >
            1. Reporting Scope
          </div>
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))', gap: '12px' }}>
            <button
              type="button"
              onClick={() =>
                applyPillarSelection(
                  'ECOSYSTEM',
                  selectedPillarKey || discovery?.pillars[0]?.pillar_key || '',
                  discovery
                )
              }
              style={{
                textAlign: 'left',
                padding: '14px 16px',
                borderRadius: '8px',
                cursor: 'pointer',
                border:
                  scopeType === 'ECOSYSTEM'
                    ? '2px solid var(--vyasa-navy, #0f2b48)'
                    : '1px solid #cbd5e1',
                backgroundColor: scopeType === 'ECOSYSTEM' ? '#f0f7ff' : '#ffffff',
              }}
            >
              <div style={{ fontWeight: 700, fontSize: '14px', color: '#0f2b48' }}>
                Complete VYASAⁿ Ecosystem
              </div>
              <div style={{ fontSize: '12px', color: '#475569', marginTop: '4px' }}>
                Consolidated cross-pillar summary without mixing incompatible units.
              </div>
            </button>

            <button
              type="button"
              onClick={() =>
                applyPillarSelection(
                  'PILLAR',
                  selectedPillarKey || discovery?.pillars[0]?.pillar_key || '',
                  discovery
                )
              }
              style={{
                textAlign: 'left',
                padding: '14px 16px',
                borderRadius: '8px',
                cursor: 'pointer',
                border:
                  scopeType === 'PILLAR'
                    ? '2px solid var(--vyasa-navy, #0f2b48)'
                    : '1px solid #cbd5e1',
                backgroundColor: scopeType === 'PILLAR' ? '#f0f7ff' : '#ffffff',
              }}
            >
              <div style={{ fontWeight: 700, fontSize: '14px', color: '#0f2b48' }}>
                Individual VYASAⁿ Pillar
              </div>
              <div style={{ fontSize: '12px', color: '#475569', marginTop: '4px' }}>
                Deep pillar-native report (SAMIKSHA, NIVARAN, ANUDAAN, or Knowledge Centre).
              </div>
            </button>

            <button
              type="button"
              onClick={() =>
                applyPillarSelection(
                  'SECTION',
                  selectedPillarKey || discovery?.pillars[0]?.pillar_key || '',
                  discovery
                )
              }
              style={{
                textAlign: 'left',
                padding: '14px 16px',
                borderRadius: '8px',
                cursor: 'pointer',
                border:
                  scopeType === 'SECTION'
                    ? '2px solid var(--vyasa-navy, #0f2b48)'
                    : '1px solid #cbd5e1',
                backgroundColor: scopeType === 'SECTION' ? '#f0f7ff' : '#ffffff',
              }}
            >
              <div style={{ fontWeight: 700, fontSize: '14px', color: '#0f2b48' }}>
                Individual Pillar Section
              </div>
              <div style={{ fontSize: '12px', color: '#475569', marginTop: '4px' }}>
                Drill down into one Department, Cluster, Category, Bulletin, or Domain.
              </div>
            </button>
          </div>
        </div>

        {/* 2. Dynamic Pillar Selector (when PILLAR or SECTION) */}
        {scopeType !== 'ECOSYSTEM' && discovery && (
          <div style={{ marginBottom: '18px' }}>
            <div
              style={{
                fontSize: '12px',
                fontWeight: 700,
                color: '#334155',
                textTransform: 'uppercase',
                letterSpacing: '0.04em',
                marginBottom: '8px',
              }}
            >
              2. Select Active Pillar
            </div>
            <div
              style={{
                display: 'grid',
                gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))',
                gap: '10px',
              }}
            >
              {discovery.pillars.map((p) => {
                const isSelected = p.pillar_key === selectedPillarKey;
                return (
                  <button
                    key={p.pillar_key}
                    type="button"
                    onClick={() => applyPillarSelection(scopeType, p.pillar_key, discovery)}
                    style={{
                      textAlign: 'left',
                      padding: '12px 14px',
                      borderRadius: '8px',
                      cursor: 'pointer',
                      border: isSelected ? '2px solid #0f766e' : '1px solid #cbd5e1',
                      backgroundColor: isSelected ? '#f0fdfa' : '#ffffff',
                    }}
                  >
                    <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: '6px' }}>
                      <span style={{ fontWeight: 700, fontSize: '13.5px', color: '#0f2b48' }}>
                        {p.pillar_name}
                      </span>
                      <Badge variant={isSelected ? 'teal' : 'neutral'} size="sm">
                        {p.short_code}
                      </Badge>
                    </div>
                    <div style={{ fontSize: '11.5px', color: '#64748b', marginTop: '4px' }}>
                      {p.tagline}
                    </div>
                  </button>
                );
              })}
            </div>

            {discovery.planned_pillars.length > 0 && (
              <div style={{ marginTop: '8px', fontSize: '12px', color: '#64748b' }}>
                Planned / Non-Operational Modules:{' '}
                {discovery.planned_pillars
                  .map((pp) => `${pp.pillar_name} (${pp.status})`)
                  .join(', ')}{' '}
                — excluded from analytics until operational models exist.
              </div>
            )}
          </div>
        )}

        {/* 3. Dynamic Section Drilldown (when SECTION) */}
        {scopeType === 'SECTION' && selectedPillar && (
          <div
            style={{
              marginBottom: '18px',
              padding: '14px',
              borderRadius: '8px',
              backgroundColor: '#f8fafc',
              border: '1px solid #e2e8f0',
              display: 'grid',
              gridTemplateColumns: 'repeat(auto-fit, minmax(240px, 1fr))',
              gap: '12px',
            }}
          >
            <div>
              <label
                htmlFor="central-section-type"
                style={{ display: 'block', fontSize: '12px', fontWeight: 700, marginBottom: '4px', color: '#334155' }}
              >
                Section Dimension ({selectedPillar.short_code})
              </label>
              <select
                id="central-section-type"
                value={sectionType}
                onChange={(e) => handleSectionTypeChange(e.target.value)}
                style={{
                  width: '100%',
                  padding: '8px 10px',
                  borderRadius: '6px',
                  border: '1px solid #cbd5e1',
                  fontSize: '13px',
                  backgroundColor: '#ffffff',
                }}
              >
                {selectedPillar.section_types.map((st) => (
                  <option key={st.value} value={st.value}>
                    {st.label}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label
                htmlFor="central-section-id"
                style={{ display: 'block', fontSize: '12px', fontWeight: 700, marginBottom: '4px', color: '#334155' }}
              >
                Target Section ({sectionsForSelectedType.length} available)
              </label>
              <select
                id="central-section-id"
                value={sectionId}
                onChange={(e) => setSectionId(e.target.value)}
                style={{
                  width: '100%',
                  padding: '8px 10px',
                  borderRadius: '6px',
                  border: '1px solid #cbd5e1',
                  fontSize: '13px',
                  backgroundColor: '#ffffff',
                }}
              >
                <option value="">-- Select Section --</option>
                {sectionsForSelectedType.map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.code_or_number ? `${s.code_or_number} — ` : ''}
                    {s.name} ({s.total_records} total / {s.active_records} active)
                    {!s.is_active ? ' [Inactive]' : ''}
                  </option>
                ))}
              </select>
            </div>
          </div>
        )}

        {/* 4. Dynamic Pillar-Specific Filters (NEVER rendered for another pillar or ECOSYSTEM) */}
        {scopeType !== 'ECOSYSTEM' && selectedPillar && selectedPillar.filters.length > 0 && (
          <div
            style={{
              marginBottom: '18px',
              padding: '14px',
              borderRadius: '8px',
              backgroundColor: '#f8fafc',
              border: '1px solid #e2e8f0',
            }}
          >
            <div
              style={{
                fontSize: '12px',
                fontWeight: 700,
                color: '#334155',
                textTransform: 'uppercase',
                letterSpacing: '0.04em',
                marginBottom: '10px',
              }}
            >
              3. {selectedPillar.short_code}-Specific Analytical Filters
            </div>
            <div
              style={{
                display: 'grid',
                gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))',
                gap: '12px',
              }}
            >
              {selectedPillar.filters.map((f) => {
                const currentVal = pillarFilters[f.key] ?? f.default_value;
                if (f.field_type === 'boolean') {
                  return (
                    <label
                      key={f.key}
                      style={{
                        display: 'flex',
                        alignItems: 'flex-start',
                        gap: '8px',
                        padding: '8px 10px',
                        backgroundColor: '#ffffff',
                        borderRadius: '6px',
                        border: '1px solid #cbd5e1',
                        cursor: 'pointer',
                        fontSize: '12.5px',
                      }}
                    >
                      <input
                        type="checkbox"
                        checked={Boolean(currentVal)}
                        onChange={(e) =>
                          setPillarFilters((prev) => ({ ...prev, [f.key]: e.target.checked }))
                        }
                        style={{ marginTop: '2px' }}
                      />
                      <span>
                        <strong style={{ display: 'block', color: '#0f2b48' }}>{f.label}</strong>
                        {f.description && (
                          <span style={{ fontSize: '11px', color: '#64748b' }}>
                            {f.description}
                          </span>
                        )}
                      </span>
                    </label>
                  );
                }

                return (
                  <div key={f.key}>
                    <label
                      htmlFor={`filter-${f.key}`}
                      style={{
                        display: 'block',
                        fontSize: '12px',
                        fontWeight: 700,
                        marginBottom: '4px',
                        color: '#334155',
                      }}
                    >
                      {f.label}
                    </label>
                    <select
                      id={`filter-${f.key}`}
                      value={String(currentVal ?? '')}
                      onChange={(e) =>
                        setPillarFilters((prev) => ({ ...prev, [f.key]: e.target.value }))
                      }
                      style={{
                        width: '100%',
                        padding: '8px 10px',
                        borderRadius: '6px',
                        border: '1px solid #cbd5e1',
                        fontSize: '13px',
                        backgroundColor: '#ffffff',
                      }}
                    >
                      {f.options.map((opt) => (
                        <option key={opt.value} value={opt.value}>
                          {opt.label}
                        </option>
                      ))}
                    </select>
                  </div>
                );
              })}
            </div>
          </div>
        )}

        {/* 5. Reporting Period & Custom Title */}
        <div
          style={{
            display: 'grid',
            gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))',
            gap: '12px',
            marginBottom: '18px',
          }}
        >
          <div>
            <label
              htmlFor="central-period-preset"
              style={{ display: 'block', fontSize: '12px', fontWeight: 700, marginBottom: '4px', color: '#334155' }}
            >
              Reporting Period (IST)
            </label>
            <select
              id="central-period-preset"
              value={periodPreset}
              onChange={(e) => setPeriodPreset(e.target.value)}
              style={{
                width: '100%',
                padding: '8px 10px',
                borderRadius: '6px',
                border: '1px solid #cbd5e1',
                fontSize: '13px',
              }}
            >
              {(discovery?.period_presets || []).map((p) => (
                <option key={p.key} value={p.key}>
                  {p.label}
                </option>
              ))}
            </select>
          </div>

          {periodPreset === 'CUSTOM' && (
            <>
              <div>
                <label
                  htmlFor="central-start-date"
                  style={{ display: 'block', fontSize: '12px', fontWeight: 700, marginBottom: '4px', color: '#334155' }}
                >
                  Start Date (IST)
                </label>
                <input
                  id="central-start-date"
                  type="date"
                  value={startDate}
                  onChange={(e) => setStartDate(e.target.value)}
                  style={{
                    width: '100%',
                    padding: '7px 10px',
                    borderRadius: '6px',
                    border: '1px solid #cbd5e1',
                    fontSize: '13px',
                  }}
                />
              </div>
              <div>
                <label
                  htmlFor="central-end-date"
                  style={{ display: 'block', fontSize: '12px', fontWeight: 700, marginBottom: '4px', color: '#334155' }}
                >
                  End Date (IST)
                </label>
                <input
                  id="central-end-date"
                  type="date"
                  value={endDate}
                  onChange={(e) => setEndDate(e.target.value)}
                  style={{
                    width: '100%',
                    padding: '7px 10px',
                    borderRadius: '6px',
                    border: '1px solid #cbd5e1',
                    fontSize: '13px',
                  }}
                />
              </div>
            </>
          )}

          <div>
            <label
              htmlFor="central-custom-title"
              style={{ display: 'block', fontSize: '12px', fontWeight: 700, marginBottom: '4px', color: '#334155' }}
            >
              Custom Report Title (Optional)
            </label>
            <input
              id="central-custom-title"
              type="text"
              placeholder="Auto-generated if left blank"
              value={customTitle}
              onChange={(e) => setCustomTitle(e.target.value)}
              maxLength={255}
              style={{
                width: '100%',
                padding: '8px 10px',
                borderRadius: '6px',
                border: '1px solid #cbd5e1',
                fontSize: '13px',
              }}
            />
          </div>
        </div>

        {/* 6. Dynamic Report Components */}
        <div style={{ marginBottom: '18px' }}>
          <div
            style={{
              fontSize: '12px',
              fontWeight: 700,
              color: '#334155',
              textTransform: 'uppercase',
              letterSpacing: '0.04em',
              marginBottom: '8px',
            }}
          >
            Report Components ({selectedComponents.length} selected)
          </div>
          <div
            style={{
              display: 'grid',
              gridTemplateColumns: 'repeat(auto-fit, minmax(230px, 1fr))',
              gap: '8px',
            }}
          >
            {activeComponentOptions.map((c) => {
              const checked = selectedComponents.includes(c.key);
              const locked = c.key === 'methodology';
              return (
                <label
                  key={c.key}
                  style={{
                    display: 'flex',
                    alignItems: 'flex-start',
                    gap: '8px',
                    padding: '8px 10px',
                    borderRadius: '6px',
                    border: checked ? '1px solid #0f766e' : '1px solid #e2e8f0',
                    backgroundColor: checked ? '#f0fdfa' : '#ffffff',
                    cursor: locked ? 'not-allowed' : 'pointer',
                    fontSize: '12px',
                  }}
                >
                  <input
                    type="checkbox"
                    checked={checked}
                    disabled={locked}
                    onChange={() => toggleComponent(c.key)}
                    style={{ marginTop: '2px' }}
                  />
                  <span>
                    <strong style={{ display: 'block', color: '#0f2b48' }}>
                      {c.label}
                      {locked ? ' (Required)' : ''}
                    </strong>
                    <span style={{ color: '#64748b', fontSize: '11px' }}>{c.description}</span>
                  </span>
                </label>
              );
            })}
          </div>
        </div>

        {selectedPillar && selectedPillar.date_filter_basis && (
          <div
            style={{
              marginBottom: '14px',
              padding: '8px 12px',
              borderRadius: '6px',
              backgroundColor: '#fffbeb',
              border: '1px solid #fde68a',
              fontSize: '12px',
              color: '#92400e',
            }}
          >
            <strong>Data Provenance Note:</strong> {selectedPillar.date_filter_basis}
          </div>
        )}

        {validationError && (
          <div
            role="alert"
            style={{
              marginBottom: '14px',
              padding: '10px 14px',
              borderRadius: '6px',
              backgroundColor: '#fef2f2',
              border: '1px solid #fecaca',
              color: '#991b1b',
              fontSize: '13px',
              fontWeight: 600,
            }}
          >
            {validationError}
          </div>
        )}

        <div style={{ display: 'flex', justifyContent: 'flex-end', gap: '12px', alignItems: 'center' }}>
          <Button variant="primary" onClick={handleGenerate} disabled={generating}>
            {generating ? 'Generating Vector PDF Dossier...' : 'Generate Executive Report PDF'}
          </Button>
        </div>

        {latestGenerated && (
          <div
            style={{
              marginTop: '16px',
              padding: '14px 16px',
              borderRadius: '8px',
              backgroundColor: '#f0fdf4',
              border: '1px solid #bbf7d0',
              display: 'flex',
              flexWrap: 'wrap',
              justifyContent: 'space-between',
              alignItems: 'center',
              gap: '12px',
            }}
          >
            <div>
              <div style={{ fontWeight: 700, fontSize: '14px', color: '#166534' }}>
                Generated: {latestGenerated.report_code} — {latestGenerated.title}
              </div>
              <div style={{ fontSize: '12px', color: '#15803d', marginTop: '2px' }}>
                {latestGenerated.pillar_name} &bull; {latestGenerated.page_count || 0} pages &bull;{' '}
                {formatFileSize(latestGenerated.file_size_bytes)}
              </div>
            </div>
            <div style={{ display: 'flex', gap: '8px' }}>
              <Button variant="outline" size="sm" onClick={() => handleOpenDetail(latestGenerated)}>
                Details
              </Button>
              <Button variant="outline" size="sm" onClick={() => handleOpenPreview(latestGenerated)}>
                Preview PDF
              </Button>
              <Button variant="primary" size="sm" onClick={() => handleDownload(latestGenerated)}>
                Download PDF
              </Button>
            </div>
          </div>
        )}
      </Card>

      {/* CENTRALIZED MULTI-PILLAR REPORT HISTORY */}
      <Card style={{ padding: '24px', border: '1px solid #cbd5e1' }}>
        <div
          style={{
            display: 'flex',
            flexWrap: 'wrap',
            justifyContent: 'space-between',
            alignItems: 'center',
            gap: '12px',
            marginBottom: '16px',
          }}
        >
          <div>
            <h2
              style={{
                margin: 0,
                fontSize: '18px',
                fontWeight: 700,
                color: 'var(--vyasa-navy, #0f2b48)',
              }}
            >
              Centralized Report Archive ({historyTotal})
            </h2>
            <p style={{ margin: '2px 0 0', fontSize: '13px', color: '#64748b' }}>
              Immutable historical PDF archive across all VYASAⁿ pillars. Downloads always serve the
              original snapshot PDF without regenerating from live records.
            </p>
          </div>
        </div>

        {/* History Filter Bar */}
        <div
          style={{
            display: 'grid',
            gridTemplateColumns: 'repeat(auto-fit, minmax(180px, 1fr))',
            gap: '10px',
            marginBottom: '16px',
          }}
        >
          <input
            type="text"
            aria-label="Search report archive"
            placeholder="Search code, title, pillar..."
            value={searchQuery}
            onChange={(e) => {
              const val = e.target.value;
              setSearchQuery(val);
              loadHistory(1, val, filterPillar, filterScope, filterStatus);
            }}
            style={{
              padding: '8px 10px',
              borderRadius: '6px',
              border: '1px solid #cbd5e1',
              fontSize: '13px',
            }}
          />

          <select
            aria-label="Filter archive by pillar"
            value={filterPillar}
            onChange={(e) => {
              const val = e.target.value;
              setFilterPillar(val);
              loadHistory(1, searchQuery, val, filterScope, filterStatus);
            }}
            style={{
              padding: '8px 10px',
              borderRadius: '6px',
              border: '1px solid #cbd5e1',
              fontSize: '13px',
            }}
          >
            <option value="ALL">All Pillars &amp; Ecosystem</option>
            <option value="ecosystem">Complete Ecosystem</option>
            {(discovery?.pillars || []).map((p) => (
              <option key={p.pillar_key} value={p.pillar_key}>
                {p.pillar_name}
              </option>
            ))}
          </select>

          <select
            aria-label="Filter archive by scope type"
            value={filterScope}
            onChange={(e) => {
              const val = e.target.value;
              setFilterScope(val);
              loadHistory(1, searchQuery, filterPillar, val, filterStatus);
            }}
            style={{
              padding: '8px 10px',
              borderRadius: '6px',
              border: '1px solid #cbd5e1',
              fontSize: '13px',
            }}
          >
            <option value="ALL">All Scope Levels</option>
            <option value="ECOSYSTEM">Ecosystem-Wide</option>
            <option value="PILLAR">Pillar-Wide</option>
            <option value="SECTION">Individual Section</option>
          </select>

          <select
            aria-label="Filter archive by status"
            value={filterStatus}
            onChange={(e) => {
              const val = e.target.value;
              setFilterStatus(val);
              loadHistory(1, searchQuery, filterPillar, filterScope, val);
            }}
            style={{
              padding: '8px 10px',
              borderRadius: '6px',
              border: '1px solid #cbd5e1',
              fontSize: '13px',
            }}
          >
            <option value="ALL">All Statuses</option>
            <option value="COMPLETED">Completed</option>
            <option value="FAILED">Failed</option>
            <option value="GENERATING">Generating</option>
          </select>
        </div>

        {/* History Table */}
        {historyLoading ? (
          <LoadingState message="Refreshing report archive..." />
        ) : historyItems.length === 0 ? (
          <div style={{ textAlign: 'center', padding: '28px 12px', color: '#64748b', fontSize: '13.5px' }}>
            No executive reports matched your filters.
          </div>
        ) : (
          <div style={{ overflowX: 'auto' }}>
            <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: '13px' }}>
              <thead>
                <tr style={{ backgroundColor: '#f8fafc', borderBottom: '1px solid #e2e8f0', textAlign: 'left' }}>
                  <th style={{ padding: '10px 8px' }}>Report</th>
                  <th style={{ padding: '10px 8px' }}>Pillar &amp; Scope</th>
                  <th style={{ padding: '10px 8px' }}>Period</th>
                  <th style={{ padding: '10px 8px' }}>Generated</th>
                  <th style={{ padding: '10px 8px' }}>Status</th>
                  <th style={{ padding: '10px 8px', textAlign: 'right' }}>Actions</th>
                </tr>
              </thead>
              <tbody>
                {historyItems.map((item) => (
                  <tr key={item.id} style={{ borderBottom: '1px solid #f1f5f9' }}>
                    <td style={{ padding: '10px 8px' }}>
                      <div style={{ fontWeight: 700, color: '#0f2b48' }}>{item.report_code}</div>
                      <div style={{ fontSize: '12px', color: '#475569' }}>{item.title}</div>
                      <div style={{ fontSize: '11px', color: '#94a3b8' }}>
                        {item.page_count ? `${item.page_count}p` : ''} &bull;{' '}
                        {formatFileSize(item.file_size_bytes)}
                      </div>
                    </td>
                    <td style={{ padding: '10px 8px' }}>
                      <Badge variant={item.scope_type === 'ECOSYSTEM' ? 'primary' : 'teal'} size="sm">
                        {item.pillar_name || (item.scope_type === 'ECOSYSTEM' ? 'Ecosystem' : 'Pillar')}
                      </Badge>
                      <div style={{ fontSize: '11.5px', color: '#64748b', marginTop: '4px' }}>
                        {item.section_name || item.report_type}
                      </div>
                    </td>
                    <td style={{ padding: '10px 8px', fontSize: '12px', color: '#334155' }}>
                      {item.period_display}
                    </td>
                    <td style={{ padding: '10px 8px', fontSize: '12px', color: '#334155' }}>
                      <div>{item.created_at_display}</div>
                      <div style={{ fontSize: '11px', color: '#64748b' }}>
                        {item.generated_by_name}
                      </div>
                    </td>
                    <td style={{ padding: '10px 8px' }}>
                      <Badge variant={getStatusBadgeVariant(item.status)} size="sm">
                        {item.status}
                      </Badge>
                    </td>
                    <td style={{ padding: '10px 8px', textAlign: 'right' }}>
                      <div style={{ display: 'inline-flex', gap: '6px' }}>
                        <Button
                          variant="ghost"
                          size="sm"
                          onClick={() => handleOpenDetail(item)}
                        >
                          Details
                        </Button>
                        {item.status === 'COMPLETED' && (
                          <>
                            <Button
                              variant="outline"
                              size="sm"
                              onClick={() => handleOpenPreview(item)}
                            >
                              View PDF
                            </Button>
                            <Button
                              variant="primary"
                              size="sm"
                              disabled={downloadingId === item.id}
                              onClick={() => handleDownload(item)}
                            >
                              {downloadingId === item.id ? 'Saving...' : 'Download'}
                            </Button>
                          </>
                        )}
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}

        {/* Pagination */}
        {historyTotalPages > 1 && (
          <div
            style={{
              marginTop: '14px',
              display: 'flex',
              justifyContent: 'space-between',
              alignItems: 'center',
              fontSize: '12.5px',
              color: '#475569',
            }}
          >
            <span>
              Page {historyPage} of {historyTotalPages} ({historyTotal} total reports)
            </span>
            <div style={{ display: 'flex', gap: '8px' }}>
              <Button
                variant="outline"
                size="sm"
                disabled={historyPage <= 1}
                onClick={() =>
                  loadHistory(historyPage - 1, searchQuery, filterPillar, filterScope, filterStatus)
                }
              >
                Previous
              </Button>
              <Button
                variant="outline"
                size="sm"
                disabled={historyPage >= historyTotalPages}
                onClick={() =>
                  loadHistory(historyPage + 1, searchQuery, filterPillar, filterScope, filterStatus)
                }
              >
                Next
              </Button>
            </div>
          </div>
        )}
      </Card>

      {/* REPORT DETAIL MODAL */}
      <Modal
        isOpen={Boolean(detailReport) || detailLoading}
        onClose={() => setDetailReport(null)}
        title={detailReport ? `Report Dossier — ${detailReport.report_code}` : 'Report Details'}
        footer={
          detailReport && (
            <div style={{ display: 'flex', gap: '8px', justifyContent: 'flex-end' }}>
              {detailReport.status === 'COMPLETED' && (
                <Button variant="primary" size="sm" onClick={() => handleDownload(detailReport)}>
                  Download Original PDF
                </Button>
              )}
              <Button variant="ghost" size="sm" onClick={() => setDetailReport(null)}>
                Close
              </Button>
            </div>
          )
        }
      >
        {detailLoading ? (
          <LoadingState message="Loading archived snapshot metadata..." />
        ) : (
          detailReport && (
            <div style={{ display: 'flex', flexDirection: 'column', gap: '12px', fontSize: '13px' }}>
              <div
                style={{
                  display: 'grid',
                  gridTemplateColumns: 'repeat(auto-fit, minmax(210px, 1fr))',
                  gap: '8px',
                  padding: '12px',
                  backgroundColor: '#f8fafc',
                  borderRadius: '6px',
                  border: '1px solid #e2e8f0',
                }}
              >
                <div>
                  <strong>Pillar:</strong>{' '}
                  {detailReport.pillar_name || detailReport.scope_type}
                </div>
                <div>
                  <strong>Scope:</strong>{' '}
                  {detailReport.section_name || detailReport.report_type}
                </div>
                <div>
                  <strong>Period:</strong> {detailReport.period_display}
                </div>
                <div>
                  <strong>Generated By:</strong> {detailReport.generated_by_name}
                </div>
                <div>
                  <strong>Generated At:</strong> {detailReport.created_at_display}
                </div>
                <div>
                  <strong>Document:</strong> {detailReport.page_count || 0} pages &bull;{' '}
                  {formatFileSize(detailReport.file_size_bytes)}
                </div>
              </div>

              {detailReport.filters_snapshot &&
                Object.keys(detailReport.filters_snapshot).length > 0 && (
                  <div style={{ fontSize: '12px', color: '#334155' }}>
                    <strong>Applied Pillar Filters:</strong>{' '}
                    {Object.entries(detailReport.filters_snapshot)
                      .map(([k, v]) => `${k}=${String(v)}`)
                      .join(', ')}
                  </div>
                )}

              {detailReport.content_hash && (
                <div style={{ fontSize: '11px', color: '#475569', wordBreak: 'break-all' }}>
                  <strong>SHA-256 Integrity Checksum:</strong> <code>{detailReport.content_hash}</code>
                </div>
              )}

              {detailReport.error_details && (
                <div
                  style={{
                    padding: '10px 12px',
                    backgroundColor: '#fef2f2',
                    border: '1px solid #fecaca',
                    borderRadius: '6px',
                    color: '#991b1b',
                  }}
                >
                  <strong>Generation Error:</strong> {detailReport.error_details}
                </div>
              )}

              {flattenSnapshotSummary(detailReport.summary_metrics_snapshot).length > 0 && (
                <div>
                  <h4 style={{ margin: '0 0 8px', fontSize: '13px', color: 'var(--vyasa-navy, #0f2b48)' }}>
                    Frozen Point-in-Time Snapshot Metrics
                  </h4>
                  <div
                    style={{
                      display: 'grid',
                      gridTemplateColumns: 'repeat(auto-fit, minmax(145px, 1fr))',
                      gap: '8px',
                    }}
                  >
                    {flattenSnapshotSummary(detailReport.summary_metrics_snapshot).map((m) => (
                      <div
                        key={m.label}
                        style={{
                          padding: '8px 10px',
                          backgroundColor: '#ffffff',
                          border: '1px solid #e2e8f0',
                          borderRadius: '6px',
                        }}
                      >
                        <div style={{ fontSize: '10.5px', color: '#64748b', fontWeight: 700 }}>
                          {m.label}
                        </div>
                        <div
                          style={{
                            fontSize: '15px',
                            fontWeight: 800,
                            color: 'var(--vyasa-navy, #0f2b48)',
                          }}
                        >
                          {m.value}
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </div>
          )
        )}
      </Modal>

      {/* INLINE PDF PREVIEW MODAL */}
      <Modal
        isOpen={Boolean(previewReport)}
        onClose={handleClosePreview}
        title={previewReport ? `PDF Preview — ${previewReport.report_code}` : 'PDF Preview'}
        footer={
          previewReport && (
            <div style={{ display: 'flex', gap: '8px', justifyContent: 'flex-end' }}>
              <Button variant="primary" size="sm" onClick={() => handleDownload(previewReport)}>
                Download PDF
              </Button>
              <Button variant="ghost" size="sm" onClick={handleClosePreview}>
                Close
              </Button>
            </div>
          )
        }
      >
        {previewLoading ? (
          <LoadingState message="Streaming archived PDF..." />
        ) : previewError ? (
          <div style={{ color: '#991b1b', fontSize: '13px', padding: '12px' }}>{previewError}</div>
        ) : previewBlobUrl ? (
          <iframe
            src={previewBlobUrl}
            title={previewReport?.title || 'Executive Report PDF'}
            style={{
              width: '100%',
              minWidth: '520px',
              height: '65vh',
              border: '1px solid #cbd5e1',
              borderRadius: '6px',
            }}
          />
        ) : null}
      </Modal>
    </PageContainer>
  );
};

export default DeanExecutiveReportsPage;
