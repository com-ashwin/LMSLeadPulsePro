import React, { useCallback, useEffect, useMemo, useState } from 'react';
import {
  AlertTriangle,
  Archive,
  CheckCircle2,
  ExternalLink,
  HelpCircle,
  Lightbulb,
  Loader2,
  Radar,
  RefreshCw,
  RotateCcw,
  Sparkles,
} from 'lucide-react';
import { api, ApiError } from '../api/client';
import type { Lead, NavSection, Opportunity, Project } from '../types/api';

interface OpportunityViewProps {
  activeProject: Project | null;
  onNavigate: (section: NavSection) => void;
  onOpportunitiesUpdated: () => Promise<void>;
  onStartPitchForOpportunity: (leadId: string, opportunityId: string) => void;
}

const CLASSIFICATION_META: Record<string, { label: string; style: string }> = {
  observed_fact: {
    label: 'Observed Fact',
    style: 'bg-[#ECFDF5] text-[#065F46] border-[#10B981]/30',
  },
  hypothesis: {
    label: 'Investigation Hypothesis',
    style: 'bg-[#FFFBEB] text-[#92400E] border-[#F59E0B]/30',
  },
  unknown: {
    label: 'Unverified / Unavailable',
    style: 'bg-[#F4F4F0] text-[#5C605C] border-[#E6E4DD]',
  },
};

export const OpportunityView: React.FC<OpportunityViewProps> = ({
  activeProject,
  onNavigate,
  onOpportunitiesUpdated,
  onStartPitchForOpportunity,
}) => {
  const [leads, setLeads] = useState<Lead[]>([]);
  const [opportunities, setOpportunities] = useState<Opportunity[]>([]);
  const [selectedLeadId, setSelectedLeadId] = useState<string>('');
  const [filterMode, setFilterMode] = useState<'all' | 'observed_fact' | 'hypothesis' | 'dismissed'>('all');
  const [loading, setLoading] = useState(false);
  const [analyzingSingle, setAnalyzingSingle] = useState(false);
  const [analyzingBatch, setAnalyzingBatch] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const loadData = useCallback(async () => {
    if (!activeProject) return;
    setLoading(true);
    setError(null);
    try {
      const [leadRes, oppList] = await Promise.all([
        api.listLeads(activeProject.id, { limit: 100, offset: 0 }),
        api.listOpportunities(activeProject.id, { includeDismissed: true }),
      ]);
      setLeads(leadRes.items);
      setOpportunities(oppList);
      if (leadRes.items.length > 0) {
        setSelectedLeadId((prev) =>
          prev && leadRes.items.some((l) => l.id === prev) ? prev : leadRes.items[0].id,
        );
      } else {
        setSelectedLeadId('');
      }
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Failed to load opportunity intelligence');
    } finally {
      setLoading(false);
    }
  }, [activeProject]);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  const leadMap = useMemo(() => {
    const m = new Map<string, Lead>();
    leads.forEach((l) => m.set(l.id, l));
    return m;
  }, [leads]);

  const visibleOpportunities = useMemo(() => {
    return opportunities.filter((opp) => {
      if (filterMode === 'dismissed') return opp.is_dismissed;
      if (opp.is_dismissed) return false;
      if (filterMode === 'observed_fact') return opp.fact_classification === 'observed_fact';
      if (filterMode === 'hypothesis') return opp.fact_classification === 'hypothesis';
      return true;
    });
  }, [opportunities, filterMode]);

  const activeCount = useMemo(
    () => opportunities.filter((o) => !o.is_dismissed).length,
    [opportunities],
  );
  const observedCount = useMemo(
    () => opportunities.filter((o) => !o.is_dismissed && o.fact_classification === 'observed_fact').length,
    [opportunities],
  );
  const hypothesisCount = useMemo(
    () => opportunities.filter((o) => !o.is_dismissed && o.fact_classification === 'hypothesis').length,
    [opportunities],
  );

  const handleAnalyzeSelected = async () => {
    if (!activeProject || !selectedLeadId) return;
    setAnalyzingSingle(true);
    setError(null);
    setNotice(null);
    try {
      const res = await api.analyzeLeadOpportunities(activeProject.id, selectedLeadId, {
        use_ai: true,
        max_pages: 3,
      });
      const lead = leadMap.get(selectedLeadId);
      setNotice(
        `Analyzed ${lead?.company_name ?? 'lead'}: detected ${res.length} cited opportunity insight(s).`,
      );
      await loadData();
      await onOpportunitiesUpdated();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Opportunity inspection failed');
    } finally {
      setAnalyzingSingle(false);
    }
  };

  const handleBatchAnalyze = async () => {
    if (!activeProject) return;
    setAnalyzingBatch(true);
    setError(null);
    setNotice(null);
    try {
      const res = await api.batchAnalyzeOpportunities(activeProject.id, {
        limit: 10,
        use_ai: true,
      });
      setNotice(
        `Batch complete: inspected ${res.processed} lead(s), generated ${res.opportunities_created} new opportunity record(s)${
          res.warnings_count > 0 ? ` (${res.warnings_count} site fetch warning(s))` : ''
        }.`,
      );
      await loadData();
      await onOpportunitiesUpdated();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Batch opportunity scan failed');
    } finally {
      setAnalyzingBatch(false);
    }
  };

  const handleToggleDismiss = async (opp: Opportunity) => {
    if (!activeProject) return;
    try {
      const updated = await api.updateOpportunity(activeProject.id, opp.id, {
        is_dismissed: !opp.is_dismissed,
      });
      setOpportunities((prev) => prev.map((item) => (item.id === updated.id ? updated : item)));
      await onOpportunitiesUpdated();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Failed to update opportunity status');
    }
  };

  if (!activeProject) {
    return (
      <div className="bg-white rounded-2xl border border-[#E6E4DD] p-8 text-center">
        <Lightbulb className="w-8 h-8 text-[#5C605C] mx-auto mb-3" />
        <h2 className="text-base font-semibold text-[#1C1B18]">No Active Project Selected</h2>
        <p className="text-xs text-[#5C605C] mt-1 mb-4">
          Select or create a project workspace before analyzing prospect opportunities.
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

  return (
    <div className="space-y-6">
      <div className="flex flex-col lg:flex-row lg:items-center lg:justify-between gap-4">
        <div>
          <p className="text-[11px] font-mono uppercase tracking-wider text-[#5C605C]">
            Phase 4 &middot; Differentiated Sales Intelligence
          </p>
          <h1 className="text-2xl font-bold tracking-tight text-[#1C1B18]">
            Opportunity Intelligence Engine
          </h1>
          <p className="text-xs text-[#5C605C] mt-1">
            Inspect prospect websites passively for factual UX, booking, and workflow gaps — strictly separating observed facts from hypotheses.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={() => void loadData()}
            disabled={loading}
            className="h-9 px-3 rounded-lg border border-[#E6E4DD] bg-white text-xs font-medium text-[#1C1B18] hover:bg-[#FAF9F6] inline-flex items-center gap-1.5"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${loading ? 'animate-spin' : ''}`} />
            Refresh
          </button>
          <button
            type="button"
            disabled={analyzingBatch || leads.length === 0}
            onClick={() => void handleBatchAnalyze()}
            className="h-9 px-4 rounded-lg bg-[#1C1B18] text-white text-xs font-medium hover:bg-[#33322D] disabled:opacity-40 inline-flex items-center gap-1.5"
          >
            {analyzingBatch ? (
              <Loader2 className="w-3.5 h-3.5 animate-spin" />
            ) : (
              <Sparkles className="w-3.5 h-3.5" />
            )}
            Analyze Top 10 Leads
          </button>
        </div>
      </div>

      {/* Single-Lead Inspector Bar */}
      {leads.length === 0 ? (
        <div className="bg-white rounded-2xl border border-[#E6E4DD] p-8 text-center">
          <Radar className="w-7 h-7 text-[#5C605C] mx-auto mb-2.5" />
          <h2 className="text-sm font-semibold text-[#1C1B18]">Discover Leads First</h2>
          <p className="text-xs text-[#5C605C] mt-1 mb-4">
            Add companies in Lead Discovery before scanning them for website and workflow opportunities.
          </p>
          <button
            onClick={() => onNavigate('lead-discovery')}
            className="px-4 py-2 rounded-lg bg-[#1C1B18] text-white text-xs font-medium hover:bg-[#33322D]"
          >
            Open Lead Discovery
          </button>
        </div>
      ) : (
        <div className="bg-white rounded-2xl border border-[#E6E4DD] p-4 flex flex-col md:flex-row md:items-end justify-between gap-3">
          <div className="flex-1 min-w-0">
            <label className="block text-[11px] font-mono uppercase tracking-wider text-[#5C605C] mb-1">
              Inspect Individual Prospect Website ({leads.length} discovered)
            </label>
            <select
              value={selectedLeadId}
              onChange={(e) => setSelectedLeadId(e.target.value)}
              className="w-full h-9 px-3 rounded-lg bg-[#FAF9F6] border border-[#E6E4DD] text-xs text-[#1C1B18]"
            >
              {leads.map((l) => (
                <option key={l.id} value={l.id}>
                  {l.company_name} ({l.domain || l.website_url || 'No public URL'}) · Score{' '}
                  {l.score ? l.score.overall_score.toFixed(0) : '—'}
                </option>
              ))}
            </select>
          </div>
          <button
            type="button"
            disabled={analyzingSingle || !selectedLeadId}
            onClick={() => void handleAnalyzeSelected()}
            className="h-9 px-4 rounded-lg border border-[#1C1B18] bg-[#FAF9F6] text-xs font-semibold text-[#1C1B18] hover:bg-[#EDEEEA] disabled:opacity-40 inline-flex items-center gap-1.5 shrink-0"
          >
            {analyzingSingle ? (
              <Loader2 className="w-3.5 h-3.5 animate-spin" />
            ) : (
              <Lightbulb className="w-3.5 h-3.5" />
            )}
            Inspect Selected Lead
          </button>
        </div>
      )}

      {error && (
        <div className="rounded-xl border border-[#EF4444]/30 bg-[#FEF2F2] p-3.5 flex items-center gap-2 text-xs text-[#991B1B]">
          <AlertTriangle className="w-4 h-4 shrink-0" />
          <span>{error}</span>
        </div>
      )}
      {notice && (
        <div className="rounded-xl border border-[#10B981]/30 bg-[#ECFDF5] p-3.5 flex items-center gap-2 text-xs text-[#065F46]">
          <CheckCircle2 className="w-4 h-4 shrink-0" />
          <span>{notice}</span>
        </div>
      )}

      {/* Filter Bar & KPI strip */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-1.5">
          {[
            { id: 'all' as const, label: `Active (${activeCount})` },
            { id: 'observed_fact' as const, label: `Observed Facts (${observedCount})` },
            {
              id: 'hypothesis' as const,
              label: `Hypotheses (${hypothesisCount})`,
            },
            {
              id: 'dismissed' as const,
              label: `Dismissed (${opportunities.length - activeCount})`,
            },
          ].map((tab) => (
            <button
              key={tab.id}
              type="button"
              onClick={() => setFilterMode(tab.id)}
              className={`px-3 py-1.5 rounded-full text-xs font-medium border transition-colors ${
                filterMode === tab.id
                  ? 'border-[#1C1B18] bg-[#1C1B18] text-white'
                  : 'border-[#E6E4DD] bg-white text-[#5C605C] hover:text-[#1C1B18]'
              }`}
            >
              {tab.label}
            </button>
          ))}
        </div>

        <span className="text-[11px] font-mono text-[#5C605C] inline-flex items-center gap-1.5">
          <HelpCircle className="w-3.5 h-3.5" />
          Evidence citations prevent fabricated outreach claims.
        </span>
      </div>

      {/* Opportunity Cards */}
      {visibleOpportunities.length === 0 ? (
        <div className="bg-white rounded-2xl border border-[#E6E4DD] p-10 text-center text-xs text-[#5C605C]">
          No opportunity insights matching this filter yet. Click &ldquo;Inspect Selected Lead&rdquo; or &ldquo;Analyze Top 10 Leads&rdquo; to detect real website &amp; workflow signals.
        </div>
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
          {visibleOpportunities.map((opp) => {
            const lead = leadMap.get(opp.lead_id);
            const clsMeta =
              CLASSIFICATION_META[opp.fact_classification] ?? CLASSIFICATION_META.unknown;

            return (
              <div
                key={opp.id}
                className="bg-white rounded-2xl border border-[#E6E4DD] p-5 flex flex-col justify-between space-y-4"
              >
                <div className="space-y-3">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="text-xs font-semibold text-[#1C1B18]">
                      {lead?.company_name ?? 'Prospect'}
                      {lead?.domain ? (
                        <span className="font-mono text-[11px] text-[#5C605C] ml-1.5">
                          ({lead.domain})
                        </span>
                      ) : null}
                    </span>
                    <div className="flex items-center gap-1.5">
                      <span
                        className={`px-2 py-0.5 rounded-full text-[10px] font-mono border ${clsMeta.style}`}
                      >
                        {clsMeta.label}
                      </span>
                      <span className="px-2 py-0.5 rounded-full text-[10px] font-mono bg-[#F4F4F0] text-[#5C605C]">
                        {opp.confidence_level} conf
                      </span>
                    </div>
                  </div>

                  <h3 className="text-sm font-bold text-[#1C1B18] leading-snug">{opp.title}</h3>

                  <div className="p-3 rounded-xl bg-[#FAF9F6] border border-[#E6E4DD] space-y-1">
                    <p className="text-[10px] font-mono uppercase tracking-wider text-[#5C605C]">
                      Observed Evidence
                    </p>
                    <p className="text-xs text-[#1C1B18] leading-relaxed">{opp.observed_evidence}</p>
                    {opp.source_url && (
                      <a
                        href={opp.source_url}
                        target="_blank"
                        rel="noreferrer"
                        className="inline-flex items-center gap-1 text-[11px] font-mono text-[#1C1B18] underline pt-0.5"
                      >
                        {opp.source_url}
                        <ExternalLink className="w-3 h-3" />
                      </a>
                    )}
                  </div>

                  <div className="space-y-2 text-xs">
                    <div>
                      <span className="font-semibold text-[#1C1B18]">Why this matters: </span>
                      <span className="text-[#5C605C]">{opp.explanation}</span>
                    </div>
                    <div>
                      <span className="font-semibold text-[#1C1B18]">
                        How {activeProject.name} helps:{' '}
                      </span>
                      <span className="text-[#5C605C]">{opp.how_product_helps}</span>
                    </div>
                    <div>
                      <span className="font-semibold text-[#1C1B18]">Recommended Angle: </span>
                      <span className="text-[#1C1B18] italic">&ldquo;{opp.recommended_pitch_angle}&rdquo;</span>
                    </div>
                  </div>
                </div>

                <div className="pt-3 border-t border-[#E6E4DD] flex flex-wrap items-center justify-between gap-2">
                  <button
                    type="button"
                    onClick={() => void handleToggleDismiss(opp)}
                    className="px-2.5 py-1.5 rounded-lg border border-[#E6E4DD] bg-white text-[11px] font-medium text-[#5C605C] hover:text-[#1C1B18] inline-flex items-center gap-1"
                  >
                    {opp.is_dismissed ? (
                      <>
                        <RotateCcw className="w-3 h-3" />
                        Restore
                      </>
                    ) : (
                      <>
                        <Archive className="w-3 h-3" />
                        Dismiss
                      </>
                    )}
                  </button>

                  {!opp.is_dismissed && (
                    <button
                      type="button"
                      onClick={() => onStartPitchForOpportunity(opp.lead_id, opp.id)}
                      className="px-3.5 py-1.5 rounded-lg bg-[#1C1B18] text-white text-[11px] font-semibold hover:bg-[#33322D] inline-flex items-center gap-1.5"
                    >
                      <Sparkles className="w-3 h-3" />
                      Generate Pitch from Angle
                    </button>
                  )}
                </div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
};
