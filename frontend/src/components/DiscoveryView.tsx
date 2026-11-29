import React, { useCallback, useEffect, useMemo, useState } from 'react';
import {
  AlertTriangle,
  ArrowRight,
  CheckCircle2,
  Database,
  FileSpreadsheet,
  KeyRound,
  Loader2,
  MapPin,
  Play,
  Radar,
  RefreshCw,
  ShieldAlert,
  Upload,
} from 'lucide-react';
import { api, ApiError, getViewCache } from '../api/client';
import type {
  DiscoveryOverview,
  DiscoveryProviderCatalogItem,
  DiscoveryRun,
  IdealCustomerProfile,
  IntegrationConfig,
  NavSection,
  Project,
} from '../types/api';

interface DiscoveryViewProps {
  activeProject: Project | null;
  onNavigate: (section: NavSection) => void;
  onDiscoveryComplete: () => Promise<void>;
}

function parseCsvText(raw: string): Record<string, string>[] {
  const lines = raw
    .split(/\r?\n/)
    .map((line) => line.trim())
    .filter(Boolean);
  if (lines.length < 2) return [];

  const splitRow = (line: string): string[] => {
    const out: string[] = [];
    let current = '';
    let inQuotes = false;
    for (let i = 0; i < line.length; i += 1) {
      const ch = line[i];
      if (ch === '"') {
        if (inQuotes && line[i + 1] === '"') {
          current += '"';
          i += 1;
        } else {
          inQuotes = !inQuotes;
        }
      } else if (ch === ',' && !inQuotes) {
        out.push(current.trim());
        current = '';
      } else {
        current += ch;
      }
    }
    out.push(current.trim());
    return out;
  };

  const headers = splitRow(lines[0]).map((h) => h.toLowerCase().replace(/\s+/g, '_'));
  const rows: Record<string, string>[] = [];
  for (let i = 1; i < lines.length; i += 1) {
    const values = splitRow(lines[i]);
    const row: Record<string, string> = {};
    headers.forEach((h, idx) => {
      if (h && values[idx] !== undefined && values[idx] !== '') {
        row[h] = values[idx];
      }
    });
    if (Object.keys(row).length > 0) {
      rows.push(row);
    }
  }
  return rows;
}

export const DiscoveryView: React.FC<DiscoveryViewProps> = ({
  activeProject,
  onNavigate,
  onDiscoveryComplete,
}) => {
  const [providers, setProviders] = useState<DiscoveryProviderCatalogItem[]>([]);
  const [integrations, setIntegrations] = useState<IntegrationConfig[]>([]);
  const [latestIcp, setLatestIcp] = useState<IdealCustomerProfile | null>(null);
  const [runs, setRuns] = useState<DiscoveryRun[]>([]);
  const [loading, setLoading] = useState(false);
  const [running, setRunning] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [lastRun, setLastRun] = useState<DiscoveryRun | null>(null);

  const [selectedProvider, setSelectedProvider] = useState<string>('openstreetmap');
  const [industry, setIndustry] = useState('');
  const [location, setLocation] = useState('');
  const [businessCategory, setBusinessCategory] = useState('');
  const [companySize, setCompanySize] = useState('');
  const [keywordsText, setKeywordsText] = useState('');
  const [targetCount, setTargetCount] = useState<number>(20);
  const [csvText, setCsvText] = useState('');
  const [expandedRunId, setExpandedRunId] = useState<string | null>(null);

  const parsedCsvRows = useMemo(() => parseCsvText(csvText), [csvText]);

  const applyOverview = useCallback(
    (overview: DiscoveryOverview, proj: Project) => {
      setProviders(overview.providers);
      setLatestIcp(overview.icp);
      setRuns(overview.runs);
      setIntegrations(overview.discovery_integrations);

      if (overview.icp) {
        setIndustry((prev) => prev || overview.icp!.target_industries[0] || proj.industry || '');
        setLocation((prev) => prev || overview.icp!.geographic_locations[0] || proj.geo_targets[0] || '');
        setBusinessCategory((prev) => prev || overview.icp!.business_categories[0] || '');
        setCompanySize(
          (prev) => prev || overview.icp!.company_sizes[0] || proj.target_company_sizes[0] || '',
        );
      } else {
        setIndustry((prev) => prev || proj.industry || '');
        setLocation((prev) => prev || proj.geo_targets[0] || '');
      }
    },
    [],
  );

  const loadContext = useCallback(async () => {
    if (!activeProject) return;
    const cached = getViewCache<DiscoveryOverview>(`discovery:${activeProject.id}`);
    if (cached) {
      applyOverview(cached, activeProject);
      setLoading(false);
    } else {
      setLoading(true);
    }
    setError(null);
    try {
      const overview = await api.getDiscoveryOverview(activeProject.id);
      applyOverview(overview, activeProject);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Failed to load discovery configuration');
    } finally {
      setLoading(false);
    }
  }, [activeProject, applyOverview]);

  useEffect(() => {
    setLastRun(null);
    setIndustry('');
    setLocation('');
    setBusinessCategory('');
    setCompanySize('');
  }, [activeProject?.id]);

  useEffect(() => {
    void loadContext();
  }, [loadContext]);

  const configuredKeys = useMemo(() => {
    const map = new Map<string, IntegrationConfig>();
    for (const item of integrations) {
      if (item.category === 'discovery' && item.is_active && item.has_api_key) {
        map.set(item.provider, item);
      }
    }
    return map;
  }, [integrations]);

  const selectedProviderMeta = providers.find((p) => p.id === selectedProvider);
  const providerMissingKey = Boolean(
    selectedProviderMeta?.requires_api_key && !configuredKeys.has(selectedProvider),
  );

  const handleCsvFileUpload = (event: React.ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0];
    if (!file) return;
    const reader = new FileReader();
    reader.onload = () => {
      if (typeof reader.result === 'string') {
        setCsvText(reader.result);
      }
    };
    reader.readAsText(file);
  };

  const handleRunDiscovery = async () => {
    if (!activeProject) return;
    setError(null);
    setRunning(true);
    try {
      const keywords = keywordsText
        .split(',')
        .map((k) => k.trim())
        .filter(Boolean);

      const run = await api.createDiscoveryRun(activeProject.id, {
        provider: selectedProvider,
        industry: industry.trim() || undefined,
        location: location.trim() || undefined,
        business_category: businessCategory.trim() || undefined,
        company_size: companySize.trim() || undefined,
        keywords,
        target_count: targetCount,
        csv_rows: selectedProvider === 'csv_import' ? parsedCsvRows : [],
      });
      setLastRun(run);
      const updatedRuns = await api.listDiscoveryRuns(activeProject.id);
      setRuns(updatedRuns);
      await onDiscoveryComplete();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Discovery run failed');
    } finally {
      setRunning(false);
    }
  };

  if (!activeProject) {
    return (
      <div className="bg-white rounded-2xl border border-[#E6E4DD] p-8 text-center">
        <Radar className="w-8 h-8 text-[#5C605C] mx-auto mb-3" />
        <h2 className="text-base font-semibold text-[#1C1B18]">No Active Project Selected</h2>
        <p className="text-xs text-[#5C605C] mt-1 mb-4">
          Select or create a project workspace before discovering leads.
        </p>
        <button
          onClick={() => onNavigate('projects')}
          className="px-4 py-2 rounded-lg bg-[#1C1B18] text-white text-xs font-medium hover:bg-[#33322D]"
        >
          Go to Projects
        </button>
      </div>
    );
  }

  const icpApproved = Boolean(latestIcp?.is_approved);

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <p className="text-[11px] font-mono uppercase tracking-wider text-[#5C605C]">
            Phase 3 &middot; Intelligent Discovery
          </p>
          <h1 className="text-2xl font-bold tracking-tight text-[#1C1B18]">
            Lead Discovery Engine
          </h1>
          <p className="text-xs text-[#5C605C] mt-1">
            Discover real companies for <span className="font-medium text-[#1C1B18]">{activeProject.name}</span> strictly anchored to your approved Ideal Customer Profile.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <button
            onClick={() => void loadContext()}
            disabled={loading}
            className="h-9 px-3 rounded-lg border border-[#E6E4DD] bg-white text-xs font-medium text-[#1C1B18] hover:bg-[#FAF9F6] inline-flex items-center gap-1.5"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${loading ? 'animate-spin' : ''}`} />
            Refresh
          </button>
          <button
            onClick={() => onNavigate('lead-database')}
            className="h-9 px-3.5 rounded-lg border border-[#E6E4DD] bg-white text-xs font-medium text-[#1C1B18] hover:bg-[#FAF9F6] inline-flex items-center gap-1.5"
          >
            <Database className="w-3.5 h-3.5" />
            Lead Database
          </button>
        </div>
      </div>

      {/* Approved ICP Gate Banner */}
      {!loading && !icpApproved && (
        <div className="rounded-2xl border border-[#F59E0B]/40 bg-[#FFFBEB] p-5 flex flex-col sm:flex-row sm:items-center justify-between gap-4">
          <div className="flex items-start gap-3">
            <ShieldAlert className="w-5 h-5 text-[#D97706] shrink-0 mt-0.5" />
            <div>
              <h3 className="text-sm font-semibold text-[#92400E]">
                Approved Ideal Customer Profile Required
              </h3>
              <p className="text-xs text-[#92400E]/90 mt-0.5 leading-relaxed">
                LeadPulse prevents uncalibrated keyword scraping. Generate and approve an Ideal Customer Profile in Website Intel & ICP first so discovery queries align with your target customers.
              </p>
            </div>
          </div>
          <button
            onClick={() => onNavigate('website-intelligence')}
            className="shrink-0 px-4 py-2 rounded-lg bg-[#1C1B18] text-white text-xs font-medium hover:bg-[#33322D] inline-flex items-center gap-1.5"
          >
            Open Website Intel & ICP
            <ArrowRight className="w-3.5 h-3.5" />
          </button>
        </div>
      )}

      {icpApproved && latestIcp && (
        <div className="rounded-2xl border border-[#10B981]/30 bg-white p-4 flex flex-col lg:flex-row lg:items-center justify-between gap-3">
          <div className="flex items-start gap-2.5">
            <CheckCircle2 className="w-4 h-4 text-[#059669] shrink-0 mt-0.5" />
            <div>
              <div className="flex flex-wrap items-center gap-2">
                <span className="text-xs font-semibold text-[#1C1B18]">
                  Active ICP v{latestIcp.version} Approved
                </span>
                {latestIcp.target_industries.slice(0, 3).map((ind) => (
                  <span
                    key={ind}
                    className="px-2 py-0.5 rounded-full text-[10px] bg-[#EDEEEA] text-[#1C1B18]"
                  >
                    {ind}
                  </span>
                ))}
                {latestIcp.geographic_locations.slice(0, 3).map((geo) => (
                  <span
                    key={geo}
                    className="px-2 py-0.5 rounded-full text-[10px] bg-[#EEF2FF] text-[#3730A3] inline-flex items-center gap-1"
                  >
                    <MapPin className="w-2.5 h-2.5" />
                    {geo}
                  </span>
                ))}
              </div>
              <p className="text-[11px] text-[#5C605C] mt-1">
                Query inputs below are pre-seeded from your approved ICP and can be refined per batch.
              </p>
            </div>
          </div>
          <button
            onClick={() => onNavigate('website-intelligence')}
            className="text-xs font-medium text-[#5C605C] hover:text-[#1C1B18] underline shrink-0 text-left"
          >
            Edit ICP Filters
          </button>
        </div>
      )}

      {error && (
        <div className="rounded-xl border border-[#EF4444]/30 bg-[#FEF2F2] p-3.5 flex items-start gap-2 text-xs text-[#991B1B]">
          <AlertTriangle className="w-4 h-4 shrink-0 mt-0.5" />
          <span>{error}</span>
        </div>
      )}

      {lastRun && (
        <div className="rounded-xl border border-[#E6E4DD] bg-white p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div>
            <div className="flex items-center gap-2">
              <span className="text-xs font-semibold text-[#1C1B18]">
                Discovery Run Finished ({lastRun.provider})
              </span>
              <span className="px-2 py-0.5 rounded-full text-[10px] font-mono uppercase bg-[#ECFDF5] text-[#065F46]">
                {lastRun.status}
              </span>
            </div>
            <p className="text-xs text-[#5C605C] mt-1">
              Discovered <strong className="text-[#1C1B18]">{lastRun.found_count}</strong> new lead(s)
              {lastRun.deduped_count > 0 ? ` · skipped ${lastRun.deduped_count} duplicate(s)` : ''}
              {lastRun.warnings.length > 0 ? ` · ${lastRun.warnings.length} warning(s)` : ''}.
            </p>
          </div>
          <button
            onClick={() => onNavigate('lead-database')}
            className="px-3.5 py-2 rounded-lg bg-[#1C1B18] text-white text-xs font-medium hover:bg-[#33322D] inline-flex items-center gap-1.5 shrink-0"
          >
            Inspect & Enrich Leads
            <ArrowRight className="w-3.5 h-3.5" />
          </button>
        </div>
      )}

      {/* Provider Selection + Query Config */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
        <div className="lg:col-span-5 bg-white rounded-2xl border border-[#E6E4DD] p-5 space-y-3">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-semibold text-[#1C1B18]">1. Discovery Source</h2>
            <button
              onClick={() => onNavigate('integrations')}
              className="text-[11px] font-medium text-[#5C605C] hover:text-[#1C1B18] inline-flex items-center gap-1"
            >
              <KeyRound className="w-3 h-3" />
              Manage API Keys
            </button>
          </div>

          <div className="space-y-2">
            {providers.map((prov) => {
              const selected = prov.id === selectedProvider;
              const hasKey = !prov.requires_api_key || configuredKeys.has(prov.id);
              return (
                <button
                  key={prov.id}
                  type="button"
                  onClick={() => setSelectedProvider(prov.id)}
                  className={`w-full text-left p-3.5 rounded-xl border transition-all ${
                    selected
                      ? 'border-[#1C1B18] bg-[#FAF9F6] shadow-xs'
                      : 'border-[#E6E4DD] bg-white hover:border-[#C9C6BC]'
                  }`}
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-xs font-semibold text-[#1C1B18]">{prov.name}</span>
                    {!prov.requires_api_key ? (
                      <span className="px-2 py-0.5 rounded-full text-[10px] font-mono bg-[#ECFDF5] text-[#065F46]">
                        FREE / NO KEY
                      </span>
                    ) : hasKey ? (
                      <span className="px-2 py-0.5 rounded-full text-[10px] font-mono bg-[#ECFDF5] text-[#065F46]">
                        KEY READY
                      </span>
                    ) : (
                      <span className="px-2 py-0.5 rounded-full text-[10px] font-mono bg-[#FFFBEB] text-[#92400E]">
                        NEEDS KEY
                      </span>
                    )}
                  </div>
                  <p className="text-[11px] text-[#5C605C] mt-1 leading-relaxed">{prov.note}</p>
                </button>
              );
            })}
          </div>
        </div>

        <div className="lg:col-span-7 bg-white rounded-2xl border border-[#E6E4DD] p-5 space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-semibold text-[#1C1B18]">
              2. ICP Targeting & Batch Parameters
            </h2>
            <span className="text-[11px] font-mono text-[#5C605C]">
              Strict Source Attribution
            </span>
          </div>

          {providerMissingKey && (
            <div className="rounded-xl border border-[#F59E0B]/40 bg-[#FFFBEB] p-3.5 flex flex-wrap items-center justify-between gap-3">
              <p className="text-xs text-[#92400E]">
                <strong>{selectedProviderMeta?.name}</strong> requires an active discovery API key in your Project Vault.
              </p>
              <button
                onClick={() => onNavigate('integrations')}
                className="px-3 py-1.5 rounded-lg bg-[#1C1B18] text-white text-[11px] font-medium shrink-0"
              >
                Configure Key
              </button>
            </div>
          )}

          {selectedProvider === 'csv_import' ? (
            <div className="space-y-3">
              <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 p-3 rounded-xl bg-[#FAF9F6] border border-[#E6E4DD]">
                <div className="flex items-start gap-2 text-xs text-[#5C605C] min-w-0 flex-1">
                  <FileSpreadsheet className="w-4 h-4 text-[#1C1B18] shrink-0 mt-0.5" />
                  <span className="min-w-0 break-words">
                    Upload or paste CSV with columns:{' '}
                    <code className="font-mono text-[11px] text-[#1C1B18] break-all">
                      company_name, website_url, industry, category, location, description, company_size, email, phone
                    </code>
                  </span>
                </div>
                <label className="cursor-pointer px-3 py-1.5 rounded-lg border border-[#E6E4DD] bg-white text-xs font-medium text-[#1C1B18] hover:bg-[#FAF9F6] inline-flex items-center gap-1.5 shrink-0">
                  <Upload className="w-3.5 h-3.5" />
                  Load .CSV File
                  <input
                    type="file"
                    accept=".csv,text/csv"
                    onChange={handleCsvFileUpload}
                    className="hidden"
                  />
                </label>
              </div>
              <textarea
                rows={7}
                value={csvText}
                onChange={(e) => setCsvText(e.target.value)}
                placeholder={'company_name,website_url,industry,category,location,description,company_size,email,phone\nAcme Dental,https://acmedental.example,Dental Clinics,Dentist,"Austin, TX",Family dental care,11-50,hello@acmedental.example,+15125550101'}
                className="w-full p-3 rounded-xl bg-[#FAF9F6] border border-[#E6E4DD] text-xs font-mono text-[#1C1B18] focus:outline-none focus:border-[#1C1B18]"
              />
              <div className="flex items-center justify-between text-xs text-[#5C605C]">
                <span>Parsed rows ready to import: <strong className="text-[#1C1B18]">{parsedCsvRows.length}</strong></span>
                <div className="flex items-center gap-2">
                  <span>Import Limit:</span>
                  <input
                    type="number"
                    min={1}
                    max={100}
                    value={targetCount}
                    onChange={(e) => setTargetCount(Math.max(1, Math.min(100, Number(e.target.value) || 20)))}
                    className="w-20 h-8 px-2 rounded-lg border border-[#E6E4DD] bg-[#FAF9F6] text-xs text-[#1C1B18] font-mono"
                  />
                </div>
              </div>
            </div>
          ) : (
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3.5">
              <div>
                <label className="block text-[11px] font-mono uppercase tracking-wider text-[#5C605C] mb-1">
                  Target Industry
                </label>
                <input
                  type="text"
                  value={industry}
                  onChange={(e) => setIndustry(e.target.value)}
                  placeholder="e.g., Dental Clinics, SaaS, Logistics"
                  className="w-full h-9 px-3 rounded-lg bg-[#FAF9F6] border border-[#E6E4DD] text-xs text-[#1C1B18] focus:outline-none focus:border-[#1C1B18]"
                />
              </div>
              <div>
                <label className="block text-[11px] font-mono uppercase tracking-wider text-[#5C605C] mb-1">
                  Geographic Location
                </label>
                <input
                  type="text"
                  value={location}
                  onChange={(e) => setLocation(e.target.value)}
                  placeholder="e.g., Austin, TX or London, UK"
                  className="w-full h-9 px-3 rounded-lg bg-[#FAF9F6] border border-[#E6E4DD] text-xs text-[#1C1B18] focus:outline-none focus:border-[#1C1B18]"
                />
              </div>
              <div>
                <label className="block text-[11px] font-mono uppercase tracking-wider text-[#5C605C] mb-1">
                  Business Category
                </label>
                <input
                  type="text"
                  value={businessCategory}
                  onChange={(e) => setBusinessCategory(e.target.value)}
                  placeholder="e.g., dentist, accounting, healthcare"
                  className="w-full h-9 px-3 rounded-lg bg-[#FAF9F6] border border-[#E6E4DD] text-xs text-[#1C1B18] focus:outline-none focus:border-[#1C1B18]"
                />
              </div>
              <div>
                <label className="block text-[11px] font-mono uppercase tracking-wider text-[#5C605C] mb-1">
                  Company Size Filter
                </label>
                <input
                  type="text"
                  value={companySize}
                  onChange={(e) => setCompanySize(e.target.value)}
                  placeholder="e.g., 11-50 or 51-200"
                  className="w-full h-9 px-3 rounded-lg bg-[#FAF9F6] border border-[#E6E4DD] text-xs text-[#1C1B18] focus:outline-none focus:border-[#1C1B18]"
                />
              </div>
              <div className="sm:col-span-2">
                <label className="block text-[11px] font-mono uppercase tracking-wider text-[#5C605C] mb-1">
                  Additional Keywords (comma-separated)
                </label>
                <input
                  type="text"
                  value={keywordsText}
                  onChange={(e) => setKeywordsText(e.target.value)}
                  placeholder="e.g., B2B, clinic, multi-location"
                  className="w-full h-9 px-3 rounded-lg bg-[#FAF9F6] border border-[#E6E4DD] text-xs text-[#1C1B18] focus:outline-none focus:border-[#1C1B18]"
                />
              </div>
              <div className="sm:col-span-2 flex flex-wrap items-center justify-between gap-3 pt-1">
                <div>
                  <label className="block text-[11px] font-mono uppercase tracking-wider text-[#5C605C] mb-1">
                    Target Leads Per Run (1–100)
                  </label>
                  <div className="flex items-center gap-2">
                    {[10, 20, 50].map((preset) => (
                      <button
                        key={preset}
                        type="button"
                        onClick={() => setTargetCount(preset)}
                        className={`px-2.5 py-1 rounded-md text-xs font-mono border ${
                          targetCount === preset
                            ? 'border-[#1C1B18] bg-[#1C1B18] text-white'
                            : 'border-[#E6E4DD] bg-[#FAF9F6] text-[#5C605C] hover:text-[#1C1B18]'
                        }`}
                      >
                        {preset}
                      </button>
                    ))}
                    <input
                      type="number"
                      min={1}
                      max={100}
                      value={targetCount}
                      onChange={(e) =>
                        setTargetCount(Math.max(1, Math.min(100, Number(e.target.value) || 20)))
                      }
                      className="w-20 h-8 px-2.5 rounded-lg border border-[#E6E4DD] bg-[#FAF9F6] text-xs font-mono text-[#1C1B18]"
                    />
                  </div>
                </div>
              </div>
            </div>
          )}

          <div className="pt-2 border-t border-[#E6E4DD] flex flex-col sm:flex-row sm:items-center justify-between gap-3">
            <p className="text-[11px] text-[#5C605C]">
              Duplicates across domain or company + city are automatically skipped.
            </p>
            <button
              type="button"
              disabled={
                running ||
                !icpApproved ||
                providerMissingKey ||
                (selectedProvider === 'csv_import' && parsedCsvRows.length === 0)
              }
              onClick={() => void handleRunDiscovery()}
              className="h-10 px-5 rounded-xl bg-[#1C1B18] text-white text-xs font-semibold hover:bg-[#33322D] disabled:opacity-40 disabled:cursor-not-allowed inline-flex items-center justify-center gap-2 shrink-0"
            >
              {running ? (
                <>
                  <Loader2 className="w-4 h-4 animate-spin" />
                  Discovering Leads...
                </>
              ) : (
                <>
                  <Play className="w-3.5 h-3.5" />
                  Run Discovery ({targetCount} target)
                </>
              )}
            </button>
          </div>
        </div>
      </div>

      {/* Discovery Run Ledger */}
      <div className="bg-white rounded-2xl border border-[#E6E4DD] overflow-hidden">
        <div className="px-5 py-4 border-b border-[#E6E4DD] flex items-center justify-between">
          <div>
            <h2 className="text-sm font-semibold text-[#1C1B18]">Discovery Run Ledger</h2>
            <p className="text-[11px] text-[#5C605C]">
              Every run records its source adapter, parameters, yield, deduplication count, and API warnings.
            </p>
          </div>
          <span className="text-[11px] font-mono text-[#5C605C]">{runs.length} runs</span>
        </div>

        {runs.length === 0 ? (
          <div className="p-8 text-center text-xs text-[#5C605C]">
            No discovery runs yet for this project. Choose OpenStreetMap or CSV Import above to discover your first batch of leads.
          </div>
        ) : (
          <div className="divide-y divide-[#E6E4DD]">
            {runs.map((run) => {
              const qp = run.query_params as Record<string, string | undefined>;
              const isExpanded = expandedRunId === run.id;
              return (
                <div key={run.id} className="px-5 py-3.5 hover:bg-[#FAF9F6]/60 transition-colors">
                  <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
                    <div className="flex flex-wrap items-center gap-2.5">
                      <span className="px-2 py-0.5 rounded-md text-[11px] font-mono bg-[#EDEEEA] text-[#1C1B18]">
                        {run.provider}
                      </span>
                      <span className="text-xs font-medium text-[#1C1B18]">
                        {[qp.industry, qp.business_category, qp.location].filter(Boolean).join(' · ') || 'ICP Defaults'}
                      </span>
                      <span
                        className={`px-2 py-0.5 rounded-full text-[10px] font-mono ${
                          run.status === 'failed'
                            ? 'bg-[#FEF2F2] text-[#991B1B]'
                            : run.status === 'completed_with_warnings'
                            ? 'bg-[#FFFBEB] text-[#92400E]'
                            : 'bg-[#ECFDF5] text-[#065F46]'
                        }`}
                      >
                        {run.status}
                      </span>
                    </div>
                    <div className="flex items-center gap-4 text-xs font-mono text-[#5C605C]">
                      <span>
                        Found <strong className="text-[#1C1B18]">{run.found_count}</strong> / {run.target_count}
                      </span>
                      <span>Deduped {run.deduped_count}</span>
                      <span>{new Date(run.started_at).toLocaleString()}</span>
                      {run.warnings.length > 0 && (
                        <button
                          type="button"
                          onClick={() => setExpandedRunId(isExpanded ? null : run.id)}
                          className="text-[11px] font-sans font-medium text-[#D97706] underline"
                        >
                          {run.warnings.length} warning{run.warnings.length > 1 ? 's' : ''}
                        </button>
                      )}
                    </div>
                  </div>
                  {isExpanded && run.warnings.length > 0 && (
                    <ul className="mt-2.5 pl-4 list-disc space-y-1 text-[11px] text-[#92400E] bg-[#FFFBEB] rounded-lg p-2.5">
                      {run.warnings.map((w, idx) => (
                        <li key={idx}>{w}</li>
                      ))}
                    </ul>
                  )}
                  {run.error_message && (
                    <p className="mt-2 text-xs text-[#991B1B]">{run.error_message}</p>
                  )}
                </div>
              );
            })}
          </div>
        )}
      </div>
    </div>
  );
};
