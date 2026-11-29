import React, { useEffect, useState } from 'react';
import {
  AlertTriangle,
  CheckCircle2,
  Globe,
  Loader2,
  Save,
  ShieldCheck,
  Sparkles,
  Target,
} from 'lucide-react';
import { api, ApiError, getViewCache } from '../api/client';
import type {
  IdealCustomerProfile,
  IntelligenceOverview,
  NavSection,
  Project,
  WebsiteAnalysis,
} from '../types/api';

interface IntelligenceViewProps {
  activeProject: Project | null;
  onUpdated: () => Promise<void>;
  onNavigate: (section: NavSection) => void;
}

const TagEditor: React.FC<{
  label: string;
  items: string[];
  onChange: (next: string[]) => void;
  placeholder?: string;
}> = ({ label, items, onChange, placeholder }) => {
  const [draft, setDraft] = useState(items.join(', '));

  useEffect(() => {
    setDraft(items.join(', '));
  }, [items]);

  const commit = (val: string) => {
    setDraft(val);
    onChange(
      val
        .split(',')
        .map((s) => s.trim())
        .filter(Boolean),
    );
  };

  return (
    <div>
      <label className="block text-[11px] font-mono uppercase tracking-wider text-[#5C605C] mb-1">
        {label}
      </label>
      <input
        type="text"
        value={draft}
        onChange={(e) => commit(e.target.value)}
        placeholder={placeholder ?? 'Comma-separated values...'}
        className="w-full h-9 px-3 rounded-lg bg-[#FAF9F6] border border-[#E6E4DD] text-xs text-[#1C1B18] focus:outline-none focus:border-[#1C1B18]"
      />
      {items.length > 0 && (
        <div className="flex flex-wrap gap-1.5 mt-1.5">
          {items.map((item, idx) => (
            <span
              key={`${item}-${idx}`}
              className="px-2 py-0.5 rounded-full text-[11px] bg-[#EDEEEA] text-[#1C1B18]"
            >
              {item}
            </span>
          ))}
        </div>
      )}
    </div>
  );
};

export const IntelligenceView: React.FC<IntelligenceViewProps> = ({
  activeProject,
  onUpdated,
  onNavigate,
}) => {
  const [websiteUrl, setWebsiteUrl] = useState('');
  const [description, setDescription] = useState('');
  const [productDetails, setProductDetails] = useState('');
  const [maxPages, setMaxPages] = useState(6);
  const [useAi, setUseAi] = useState(true);

  const [analysis, setAnalysis] = useState<WebsiteAnalysis | null>(null);
  const [icp, setIcp] = useState<IdealCustomerProfile | null>(null);
  const [icpGuidance, setIcpGuidance] = useState('');

  const [loadingInitial, setLoadingInitial] = useState(false);
  const [analyzing, setAnalyzing] = useState(false);
  const [savingAnalysis, setSavingAnalysis] = useState(false);
  const [generatingIcp, setGeneratingIcp] = useState(false);
  const [savingIcp, setSavingIcp] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  useEffect(() => {
    if (!activeProject) {
      setAnalysis(null);
      setIcp(null);
      return;
    }
    setWebsiteUrl(activeProject.website_url ?? '');
    setDescription(activeProject.business_description ?? '');
    setProductDetails(activeProject.product_details ?? '');
    setError(null);
    setNotice(null);

    const cached = getViewCache<IntelligenceOverview>(`intel:${activeProject.id}`);
    if (cached) {
      setAnalysis(cached.analysis);
      setIcp(cached.icp);
      setLoadingInitial(false);
    } else {
      setLoadingInitial(true);
    }

    let cancelled = false;
    api
      .getIntelligenceOverview(activeProject.id)
      .then((res) => {
        if (cancelled) return;
        setAnalysis(res.analysis);
        setIcp(res.icp);
      })
      .catch((err) => {
        if (!cancelled) {
          setError(err instanceof Error ? err.message : 'Failed loading intelligence data.');
        }
      })
      .finally(() => {
        if (!cancelled) setLoadingInitial(false);
      });
    return () => {
      cancelled = true;
    };
  }, [activeProject?.id]);

  if (!activeProject) {
    return (
      <div className="bg-white border border-[#E6E4DD] rounded-2xl p-8 text-center">
        <p className="font-headline text-sm font-semibold text-[#1C1B18]">
          Select or create a project first
        </p>
        <p className="text-xs text-[#5C605C] mt-1 mb-4">
          Website Intelligence and ICP profiles are isolated per project workspace.
        </p>
        <button
          type="button"
          onClick={() => onNavigate('projects')}
          className="px-4 py-2 rounded-full text-xs font-medium bg-[#1C1B18] text-white"
        >
          Go to Projects
        </button>
      </div>
    );
  }

  const handleAnalyze = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setNotice(null);
    setAnalyzing(true);
    try {
      const res = await api.analyzeBusiness(activeProject.id, {
        website_url: websiteUrl.trim() || null,
        business_description: description.trim(),
        product_details: productDetails.trim(),
        max_pages: maxPages,
        use_ai: useAi,
      });
      setAnalysis(res);
      setNotice(
        `Analyzed ${res.pages_crawled.length} page(s) (${res.generation_mode}). Review, edit, and approve below before generating your ICP.`,
      );
      await onUpdated();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Business analysis failed.');
    } finally {
      setAnalyzing(false);
    }
  };

  const handleSaveAnalysis = async (approveFlag?: boolean) => {
    if (!analysis) return;
    setError(null);
    setNotice(null);
    setSavingAnalysis(true);
    try {
      const updated = await api.updateAnalysis(activeProject.id, analysis.id, {
        summary: analysis.summary,
        business_model: analysis.business_model,
        target_audience: analysis.target_audience,
        core_functionalities: analysis.core_functionalities,
        products_services: analysis.products_services,
        value_propositions: analysis.value_propositions,
        problems_solved: analysis.problems_solved,
        industries_served: analysis.industries_served,
        keywords: analysis.keywords,
        customer_segments: analysis.customer_segments,
        approve: approveFlag,
      });
      setAnalysis(updated);
      setNotice(
        updated.is_approved
          ? 'Business Analysis approved! You can now generate your Ideal Customer Profile.'
          : 'Business Analysis edits saved.',
      );
      await onUpdated();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Failed saving analysis.');
    } finally {
      setSavingAnalysis(false);
    }
  };

  const handleGenerateICP = async () => {
    if (!analysis) return;
    setError(null);
    setNotice(null);
    setGeneratingIcp(true);
    try {
      const res = await api.generateICP(activeProject.id, {
        analysis_id: analysis.id,
        custom_guidance: icpGuidance.trim(),
        use_ai: useAi,
      });
      setIcp(res);
      setNotice(
        `Generated ICP v${res.version} (${res.generation_mode}). Edit any segment and approve to lock targets for Lead Discovery.`,
      );
      await onUpdated();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Failed generating ICP.');
    } finally {
      setGeneratingIcp(false);
    }
  };

  const handleSaveICP = async (approveFlag?: boolean) => {
    if (!icp) return;
    setError(null);
    setNotice(null);
    setSavingIcp(true);
    try {
      const updated = await api.updateICP(activeProject.id, icp.id, {
        target_industries: icp.target_industries,
        target_company_types: icp.target_company_types,
        company_sizes: icp.company_sizes,
        geographic_locations: icp.geographic_locations,
        business_categories: icp.business_categories,
        decision_maker_roles: icp.decision_maker_roles,
        business_characteristics: icp.business_characteristics,
        pain_points: icp.pain_points,
        buying_signals: icp.buying_signals,
        exclusion_criteria: icp.exclusion_criteria,
        notes: icp.notes,
        approve: approveFlag,
      });
      setIcp(updated);
      setNotice(
        updated.is_approved
          ? 'Ideal Customer Profile approved and synced to project workspace!'
          : 'ICP edits saved.',
      );
      await onUpdated();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Failed saving ICP.');
    } finally {
      setSavingIcp(false);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-4">
        <div>
          <span className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-[11px] font-mono bg-[#EDEEEA] text-[#1C1B18] mb-2">
            <Globe className="w-3 h-3 text-[#0053DC]" />
            Phase 2 · Website Intelligence &amp; ICP
          </span>
          <h1 className="font-headline text-2xl font-semibold text-[#1C1B18] tracking-tight">
            Understand Business &amp; Define Ideal Customers
          </h1>
          <p className="text-xs text-[#5C605C] mt-1">
            Crawl public pages safely (SSRF &amp; robots.txt protected) or describe{' '}
            <span className="font-semibold text-[#1C1B18]">{activeProject.name}</span> in plain
            English, review the extracted intelligence, and approve your ICP.
          </p>
        </div>
      </div>

      {error && (
        <div className="px-4 py-3 rounded-xl bg-[#FFF4F1] border border-[#F5C2B4] text-xs text-[#9E422C] flex items-center gap-2">
          <AlertTriangle className="w-4 h-4 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      {notice && (
        <div className="px-4 py-3 rounded-xl bg-[#E6F4EE] border border-[#A7DFC8] text-xs text-[#006D4B] flex items-center gap-2">
          <CheckCircle2 className="w-4 h-4 shrink-0" />
          <span>{notice}</span>
        </div>
      )}

      {/* Step A: Crawl & Business Input */}
      <form
        onSubmit={handleAnalyze}
        className="bg-white border border-[#E6E4DD] rounded-2xl p-6 space-y-4"
      >
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 className="font-headline text-base font-semibold text-[#1C1B18]">
            1. Website URL &amp; Business Context
          </h2>
          <span className="inline-flex items-center gap-1.5 text-[11px] font-mono text-[#006D4B]">
            <ShieldCheck className="w-3.5 h-3.5" /> SSRF &amp; robots.txt guarded
          </span>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
          <div className="md:col-span-2">
            <label className="block text-xs font-medium text-[#1C1B18] mb-1">
              Website URL (optional if manual description provided)
            </label>
            <input
              type="text"
              value={websiteUrl}
              onChange={(e) => setWebsiteUrl(e.target.value)}
              placeholder="https://yourcompany.com"
              className="w-full h-9 px-3 rounded-lg bg-[#FAF9F6] border border-[#E6E4DD] text-xs focus:outline-none focus:border-[#1C1B18]"
            />
          </div>

          <div>
            <label className="block text-xs font-medium text-[#1C1B18] mb-1">
              Max Pages to Crawl (1–8)
            </label>
            <input
              type="number"
              min={1}
              max={8}
              value={maxPages}
              onChange={(e) => setMaxPages(Math.min(8, Math.max(1, Number(e.target.value) || 1)))}
              className="w-full h-9 px-3 rounded-lg bg-[#FAF9F6] border border-[#E6E4DD] text-xs font-mono focus:outline-none focus:border-[#1C1B18]"
            />
          </div>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <div>
            <label className="block text-xs font-medium text-[#1C1B18] mb-1">
              Business Description (Plain English)
            </label>
            <textarea
              rows={3}
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              placeholder="Explain what your business offers, who buys it, and the main problems you solve..."
              className="w-full p-3 rounded-lg bg-[#FAF9F6] border border-[#E6E4DD] text-xs focus:outline-none focus:border-[#1C1B18]"
            />
          </div>

          <div>
            <label className="block text-xs font-medium text-[#1C1B18] mb-1">
              Product / Service Details
            </label>
            <textarea
              rows={3}
              value={productDetails}
              onChange={(e) => setProductDetails(e.target.value)}
              placeholder="Key products, services, capabilities, pricing model..."
              className="w-full p-3 rounded-lg bg-[#FAF9F6] border border-[#E6E4DD] text-xs focus:outline-none focus:border-[#1C1B18]"
            />
          </div>
        </div>

        <div className="flex flex-wrap items-center justify-between gap-3 pt-2">
          <label className="inline-flex items-center gap-2 text-xs text-[#5C605C] cursor-pointer">
            <input
              type="checkbox"
              checked={useAi}
              onChange={(e) => setUseAi(e.target.checked)}
              className="rounded border-[#E6E4DD]"
            />
            <span>
              Use configured Cloud AI provider (falls back cleanly to deterministic extraction if no key is set)
            </span>
          </label>

          <button
            type="submit"
            disabled={analyzing}
            className="inline-flex items-center gap-2 px-5 py-2 rounded-full text-xs font-medium bg-[#1C1B18] text-white hover:opacity-90 disabled:opacity-60"
          >
            {analyzing ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Sparkles className="w-3.5 h-3.5" />}
            <span>{analyzing ? 'Crawling & Analyzing...' : 'Analyze Business'}</span>
          </button>
        </div>
      </form>

      {loadingInitial && (
        <div className="text-xs font-mono text-[#5C605C] p-4">Loading saved intelligence...</div>
      )}

      {/* Step B: Editable & Approvable Business Analysis */}
      {analysis && (
        <div className="bg-white border border-[#E6E4DD] rounded-2xl p-6 space-y-5">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <div className="flex items-center gap-2">
                <h2 className="font-headline text-base font-semibold text-[#1C1B18]">
                  2. Structured Business Analysis Report
                </h2>
                <span
                  className={`px-2 py-0.5 rounded-full text-[10px] font-mono ${
                    analysis.is_approved
                      ? 'bg-[#E6F4EE] text-[#006D4B]'
                      : 'bg-[#FFFBEB] text-[#92400E]'
                  }`}
                >
                  {analysis.is_approved ? 'APPROVED' : 'PENDING REVIEW'}
                </span>
                <span className="px-2 py-0.5 rounded-full text-[10px] font-mono bg-[#F4F4F0] text-[#5C605C]">
                  {analysis.generation_mode}
                </span>
              </div>
              <p className="text-xs text-[#5C605C] mt-0.5">
                Crawled {analysis.pages_crawled.length} page(s). Edit any field below and approve to unlock ICP generation.
              </p>
            </div>

            <div className="flex items-center gap-2">
              <button
                type="button"
                disabled={savingAnalysis}
                onClick={() => void handleSaveAnalysis(undefined)}
                className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-full text-xs font-medium border border-[#E6E4DD] hover:bg-[#F4F4F0]"
              >
                <Save className="w-3.5 h-3.5" />
                <span>Save Edits</span>
              </button>
              <button
                type="button"
                disabled={savingAnalysis}
                onClick={() => void handleSaveAnalysis(true)}
                className="inline-flex items-center gap-1.5 px-4 py-1.5 rounded-full text-xs font-medium bg-[#006D4B] text-white hover:opacity-90"
              >
                <CheckCircle2 className="w-3.5 h-3.5" />
                <span>{analysis.is_approved ? 'Approved' : 'Approve Analysis'}</span>
              </button>
            </div>
          </div>

          {analysis.pages_crawled.length > 0 && (
            <div className="bg-[#FAF9F6] border border-[#F4F4F0] rounded-xl p-3.5 space-y-2">
              <p className="text-[10px] font-mono uppercase tracking-wider text-[#5C605C]">
                Crawled Pages &amp; Sources
              </p>
              <div className="flex flex-wrap gap-2">
                {analysis.pages_crawled.map((pg) => (
                  <span
                    key={pg.url}
                    className="px-2.5 py-1 rounded-lg bg-white border border-[#E6E4DD] text-[11px] font-mono text-[#1C1B18]"
                  >
                    [{pg.page_type}] {pg.url} ({pg.word_count}w)
                  </span>
                ))}
              </div>
              {analysis.crawl_warnings.length > 0 && (
                <p className="text-[11px] text-[#92400E]">
                  Warnings: {analysis.crawl_warnings.join(' · ')}
                </p>
              )}
            </div>
          )}

          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div className="md:col-span-2">
              <label className="block text-[11px] font-mono uppercase text-[#5C605C] mb-1">
                Executive Summary
              </label>
              <textarea
                rows={2}
                value={analysis.summary}
                onChange={(e) => setAnalysis({ ...analysis, summary: e.target.value })}
                className="w-full p-3 rounded-lg bg-[#FAF9F6] border border-[#E6E4DD] text-xs"
              />
            </div>

            <div>
              <label className="block text-[11px] font-mono uppercase text-[#5C605C] mb-1">
                Business Model
              </label>
              <input
                type="text"
                value={analysis.business_model}
                onChange={(e) => setAnalysis({ ...analysis, business_model: e.target.value })}
                className="w-full h-9 px-3 rounded-lg bg-[#FAF9F6] border border-[#E6E4DD] text-xs"
              />
            </div>

            <div>
              <label className="block text-[11px] font-mono uppercase text-[#5C605C] mb-1">
                Target Audience
              </label>
              <input
                type="text"
                value={analysis.target_audience}
                onChange={(e) => setAnalysis({ ...analysis, target_audience: e.target.value })}
                className="w-full h-9 px-3 rounded-lg bg-[#FAF9F6] border border-[#E6E4DD] text-xs"
              />
            </div>

            <TagEditor
              label="Products & Services"
              items={analysis.products_services}
              onChange={(products_services) => setAnalysis({ ...analysis, products_services })}
            />
            <TagEditor
              label="Core Functionalities"
              items={analysis.core_functionalities}
              onChange={(core_functionalities) => setAnalysis({ ...analysis, core_functionalities })}
            />
            <TagEditor
              label="Value Propositions"
              items={analysis.value_propositions}
              onChange={(value_propositions) => setAnalysis({ ...analysis, value_propositions })}
            />
            <TagEditor
              label="Problems Solved"
              items={analysis.problems_solved}
              onChange={(problems_solved) => setAnalysis({ ...analysis, problems_solved })}
            />
            <TagEditor
              label="Industries Served"
              items={analysis.industries_served}
              onChange={(industries_served) => setAnalysis({ ...analysis, industries_served })}
            />
            <TagEditor
              label="Customer Segments"
              items={analysis.customer_segments}
              onChange={(customer_segments) => setAnalysis({ ...analysis, customer_segments })}
            />
            <div className="md:col-span-2">
              <TagEditor
                label="Business Keywords"
                items={analysis.keywords}
                onChange={(keywords) => setAnalysis({ ...analysis, keywords })}
              />
            </div>
          </div>

          <div className="pt-4 border-t border-[#E6E4DD] flex flex-col sm:flex-row sm:items-center justify-between gap-3">
            <input
              type="text"
              value={icpGuidance}
              onChange={(e) => setIcpGuidance(e.target.value)}
              placeholder="Optional guidance before generating ICP (e.g., focus on UK clinics with 10-50 staff)..."
              className="flex-1 h-9 px-3 rounded-lg bg-[#FAF9F6] border border-[#E6E4DD] text-xs"
            />
            <button
              type="button"
              disabled={!analysis.is_approved || generatingIcp}
              onClick={() => void handleGenerateICP()}
              className="inline-flex items-center gap-2 px-5 py-2 rounded-full text-xs font-medium bg-[#1C1B18] text-white hover:opacity-90 disabled:opacity-50 shrink-0"
            >
              {generatingIcp ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Target className="w-3.5 h-3.5" />}
              <span>
                {!analysis.is_approved
                  ? 'Approve Analysis First'
                  : generatingIcp
                    ? 'Generating ICP...'
                    : 'Generate Editable ICP'}
              </span>
            </button>
          </div>
        </div>
      )}

      {/* Step C: Editable & Approvable ICP */}
      {icp && (
        <div className="bg-white border border-[#E6E4DD] rounded-2xl p-6 space-y-5">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <div className="flex items-center gap-2">
                <h2 className="font-headline text-base font-semibold text-[#1C1B18]">
                  3. Ideal Customer Profile (v{icp.version})
                </h2>
                <span
                  className={`px-2 py-0.5 rounded-full text-[10px] font-mono ${
                    icp.is_approved
                      ? 'bg-[#E6F4EE] text-[#006D4B]'
                      : 'bg-[#FFFBEB] text-[#92400E]'
                  }`}
                >
                  {icp.is_approved ? 'APPROVED FOR DISCOVERY' : 'DRAFT'}
                </span>
              </div>
              <p className="text-xs text-[#5C605C] mt-0.5">
                Lead Discovery (Phase 3) uses these approved targets, roles, signals, and exclusions.
              </p>
            </div>

            <div className="flex items-center gap-2">
              <button
                type="button"
                disabled={savingIcp}
                onClick={() => void handleSaveICP(undefined)}
                className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-full text-xs font-medium border border-[#E6E4DD] hover:bg-[#F4F4F0]"
              >
                <Save className="w-3.5 h-3.5" />
                <span>Save Draft</span>
              </button>
              <button
                type="button"
                disabled={savingIcp}
                onClick={() => void handleSaveICP(true)}
                className="inline-flex items-center gap-1.5 px-4 py-1.5 rounded-full text-xs font-medium bg-[#006D4B] text-white hover:opacity-90"
              >
                <CheckCircle2 className="w-3.5 h-3.5" />
                <span>{icp.is_approved ? 'ICP Approved' : 'Approve ICP'}</span>
              </button>
            </div>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <TagEditor
              label="Target Industries"
              items={icp.target_industries}
              onChange={(target_industries) => setIcp({ ...icp, target_industries })}
            />
            <TagEditor
              label="Target Company Types"
              items={icp.target_company_types}
              onChange={(target_company_types) => setIcp({ ...icp, target_company_types })}
            />
            <TagEditor
              label="Company Sizes"
              items={icp.company_sizes}
              onChange={(company_sizes) => setIcp({ ...icp, company_sizes })}
            />
            <TagEditor
              label="Geographic Locations"
              items={icp.geographic_locations}
              onChange={(geographic_locations) => setIcp({ ...icp, geographic_locations })}
            />
            <TagEditor
              label="Business Categories"
              items={icp.business_categories}
              onChange={(business_categories) => setIcp({ ...icp, business_categories })}
            />
            <TagEditor
              label="Decision-Maker Roles"
              items={icp.decision_maker_roles}
              onChange={(decision_maker_roles) => setIcp({ ...icp, decision_maker_roles })}
            />
            <TagEditor
              label="Business Characteristics"
              items={icp.business_characteristics}
              onChange={(business_characteristics) => setIcp({ ...icp, business_characteristics })}
            />
            <TagEditor
              label="Customer Pain Points"
              items={icp.pain_points}
              onChange={(pain_points) => setIcp({ ...icp, pain_points })}
            />
            <TagEditor
              label="Buying Signals"
              items={icp.buying_signals}
              onChange={(buying_signals) => setIcp({ ...icp, buying_signals })}
            />
            <TagEditor
              label="Exclusion Criteria"
              items={icp.exclusion_criteria}
              onChange={(exclusion_criteria) => setIcp({ ...icp, exclusion_criteria })}
            />
          </div>

          <div>
            <label className="block text-[11px] font-mono uppercase text-[#5C605C] mb-1">
              ICP Strategy Notes
            </label>
            <textarea
              rows={2}
              value={icp.notes}
              onChange={(e) => setIcp({ ...icp, notes: e.target.value })}
              className="w-full p-3 rounded-lg bg-[#FAF9F6] border border-[#E6E4DD] text-xs"
            />
          </div>
        </div>
      )}
    </div>
  );
};
