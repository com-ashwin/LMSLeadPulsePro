import React, { useCallback, useEffect, useMemo, useState } from 'react';
import {
  AlertTriangle,
  Check,
  CheckCircle2,
  Copy,
  Download,
  ExternalLink,
  Loader2,
  RefreshCw,
  Save,
  ShieldCheck,
  Sparkles,
  Trash2,
} from 'lucide-react';
import { api, ApiError } from '../api/client';
import type {
  ExportFormat,
  Lead,
  NavSection,
  Opportunity,
  Pitch,
  PitchCatalog,
  Project,
} from '../types/api';

interface PitchStudioViewProps {
  activeProject: Project | null;
  initialLeadId?: string | null;
  initialOpportunityId?: string | null;
  onNavigate: (section: NavSection) => void;
  onPitchUpdated: () => Promise<void>;
}

export const PitchStudioView: React.FC<PitchStudioViewProps> = ({
  activeProject,
  initialLeadId,
  initialOpportunityId,
  onNavigate,
  onPitchUpdated,
}) => {
  const [catalog, setCatalog] = useState<PitchCatalog | null>(null);
  const [leads, setLeads] = useState<Lead[]>([]);
  const [opportunities, setOpportunities] = useState<Opportunity[]>([]);
  const [pitches, setPitches] = useState<Pitch[]>([]);

  const [leadId, setLeadId] = useState<string>('');
  const [opportunityId, setOpportunityId] = useState<string>('');
  const [tone, setTone] = useState<string>('consultative');
  const [pitchFormat, setPitchFormat] = useState<string>('cold_email');
  const [customToneInstruction, setCustomToneInstruction] = useState('');
  const [additionalContext, setAdditionalContext] = useState('');

  const [activePitch, setActivePitch] = useState<Pitch | null>(null);
  const [subjectDraft, setSubjectDraft] = useState('');
  const [bodyDraft, setBodyDraft] = useState('');
  const [ctaDraft, setCtaDraft] = useState('');

  const [loading, setLoading] = useState(false);
  const [generating, setGenerating] = useState(false);
  const [saving, setSaving] = useState(false);
  const [copied, setCopied] = useState(false);
  const [exporting, setExporting] = useState<ExportFormat | null>(null);
  const [statusFilter, setStatusFilter] = useState<'all' | 'draft' | 'approved'>('all');
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const loadWorkspace = useCallback(async () => {
    if (!activeProject) return;
    setLoading(true);
    setError(null);
    try {
      const [cat, leadRes, oppList, pitchList] = await Promise.all([
        api.getPitchCatalog(),
        api.listLeads(activeProject.id, { limit: 100, offset: 0 }),
        api.listOpportunities(activeProject.id, { includeDismissed: false }),
        api.listPitches(activeProject.id),
      ]);
      setCatalog(cat);
      setLeads(leadRes.items);
      setOpportunities(oppList);
      setPitches(pitchList);

      const defaultLead =
        initialLeadId && leadRes.items.some((l) => l.id === initialLeadId)
          ? initialLeadId
          : leadRes.items[0]?.id ?? '';
      setLeadId((prev) => (initialLeadId ? defaultLead : prev || defaultLead));

      if (initialOpportunityId) {
        setOpportunityId(initialOpportunityId);
      }
      if (!activePitch && pitchList.length > 0) {
        const match = initialLeadId
          ? pitchList.find((p) => p.lead_id === initialLeadId) ?? pitchList[0]
          : pitchList[0];
        setActivePitch(match);
        setSubjectDraft(match.subject_line);
        setBodyDraft(match.body);
        setCtaDraft(match.call_to_action);
      }
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Failed to load Pitch Studio');
    } finally {
      setLoading(false);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [activeProject, initialLeadId, initialOpportunityId]);

  useEffect(() => {
    void loadWorkspace();
  }, [loadWorkspace]);

  const leadMap = useMemo(() => {
    const m = new Map<string, Lead>();
    leads.forEach((l) => m.set(l.id, l));
    return m;
  }, [leads]);

  const leadOpportunities = useMemo(
    () => opportunities.filter((o) => o.lead_id === leadId),
    [opportunities, leadId],
  );

  useEffect(() => {
    if (initialOpportunityId && leadOpportunities.some((o) => o.id === initialOpportunityId)) {
      setOpportunityId(initialOpportunityId);
      return;
    }
    if (leadOpportunities.length > 0 && !leadOpportunities.some((o) => o.id === opportunityId)) {
      setOpportunityId(leadOpportunities[0].id);
    } else if (leadOpportunities.length === 0) {
      setOpportunityId('');
    }
  }, [leadId, leadOpportunities, opportunityId, initialOpportunityId]);

  const selectPitchIntoEditor = (p: Pitch) => {
    setActivePitch(p);
    setSubjectDraft(p.subject_line);
    setBodyDraft(p.body);
    setCtaDraft(p.call_to_action);
    setError(null);
  };

  const handleGenerate = async () => {
    if (!activeProject || !leadId) return;
    setGenerating(true);
    setError(null);
    setNotice(null);
    try {
      const created = await api.generatePitch(activeProject.id, leadId, {
        tone,
        pitch_format: pitchFormat,
        opportunity_id: opportunityId || null,
        custom_tone_instruction: tone === 'custom' ? customToneInstruction.trim() || null : null,
        additional_context: additionalContext.trim() || null,
        use_ai: true,
      });
      setPitches((prev) => [created, ...prev]);
      selectPitchIntoEditor(created);
      setNotice(
        `Generated ${created.pitch_format.replace(/_/g, ' ')} draft (${created.generation_mode}).`,
      );
      await onPitchUpdated();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Pitch generation failed');
    } finally {
      setGenerating(false);
    }
  };

  const handleSaveOrApprove = async (approve: boolean) => {
    if (!activeProject || !activePitch) return;
    setSaving(true);
    setError(null);
    setNotice(null);
    try {
      const updated = await api.updatePitch(activeProject.id, activePitch.id, {
        subject_line: subjectDraft,
        body: bodyDraft,
        call_to_action: ctaDraft,
        approve,
      });
      setPitches((prev) => prev.map((p) => (p.id === updated.id ? updated : p)));
      selectPitchIntoEditor(updated);
      setNotice(approve ? 'Pitch verified & approved!' : 'Pitch draft edits saved.');
      await onPitchUpdated();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Failed to save pitch');
    } finally {
      setSaving(false);
    }
  };

  const handleDeletePitch = async (pitchId: string) => {
    if (!activeProject) return;
    try {
      await api.deletePitch(activeProject.id, pitchId);
      setPitches((prev) => prev.filter((p) => p.id !== pitchId));
      if (activePitch?.id === pitchId) {
        setActivePitch(null);
        setSubjectDraft('');
        setBodyDraft('');
        setCtaDraft('');
      }
      await onPitchUpdated();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Failed to delete pitch');
    }
  };

  const handleCopy = async () => {
    const text = subjectDraft ? `Subject: ${subjectDraft}\n\n${bodyDraft}` : bodyDraft;
    await navigator.clipboard.writeText(text);
    setCopied(true);
    setTimeout(() => setCopied(false), 1800);
  };

  const handleExport = async (fmt: ExportFormat) => {
    if (!activeProject) return;
    setExporting(fmt);
    setError(null);
    try {
      await api.downloadExport(activeProject.id, { format: fmt });
      setNotice(`Exported workspace leads, opportunities & pitches as .${fmt.toUpperCase()}.`);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Export failed');
    } finally {
      setExporting(null);
    }
  };

  if (!activeProject) {
    return (
      <div className="bg-white rounded-2xl border border-[#E6E4DD] p-8 text-center">
        <Sparkles className="w-8 h-8 text-[#5C605C] mx-auto mb-3" />
        <h2 className="text-base font-semibold text-[#1C1B18]">No Active Project Selected</h2>
        <p className="text-xs text-[#5C605C] mt-1 mb-4">
          Select a project workspace to craft evidence-grounded pitches.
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

  const filteredPitches = pitches.filter(
    (p) => statusFilter === 'all' || p.status === statusFilter,
  );
  const showSubject = !['linkedin_connection', 'linkedin_message', 'whatsapp_message'].includes(
    activePitch?.pitch_format ?? pitchFormat,
  );

  return (
    <div className="space-y-6">
      {/* Header + Multi-format Export Toolbar */}
      <div className="flex flex-col xl:flex-row xl:items-center xl:justify-between gap-4">
        <div>
          <p className="text-[11px] font-mono uppercase tracking-wider text-[#5C605C]">
            Phase 4 &middot; Personalized Outreach Studio &amp; Exports
          </p>
          <h1 className="text-2xl font-bold tracking-tight text-[#1C1B18]">
            AI Pitch Studio (8 Tones &times; 7 Formats)
          </h1>
          <p className="text-xs text-[#5C605C] mt-1">
            Generate, fact-check, approve, copy, and export personalized sales messages grounded strictly in observed prospect evidence.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <span className="text-[11px] font-mono text-[#5C605C] inline-flex items-center gap-1 mr-1">
            <Download className="w-3.5 h-3.5" />
            Export All:
          </span>
          {(['csv', 'xlsx', 'pdf', 'json'] as ExportFormat[]).map((fmt) => (
            <button
              key={fmt}
              type="button"
              disabled={exporting !== null || leads.length === 0}
              onClick={() => void handleExport(fmt)}
              className="h-8 px-2.5 rounded-lg border border-[#E6E4DD] bg-white text-[11px] font-mono uppercase font-medium text-[#1C1B18] hover:bg-[#FAF9F6] disabled:opacity-40 inline-flex items-center gap-1"
            >
              {exporting === fmt && <Loader2 className="w-3 h-3 animate-spin" />}
              {fmt}
            </button>
          ))}
        </div>
      </div>

      {error && (
        <div className="rounded-xl border border-[#EF4444]/30 bg-[#FEF2F2] p-3 text-xs text-[#991B1B] flex items-center gap-2">
          <AlertTriangle className="w-4 h-4 shrink-0" />
          <span>{error}</span>
        </div>
      )}
      {notice && (
        <div className="rounded-xl border border-[#10B981]/30 bg-[#ECFDF5] p-3 text-xs text-[#065F46] flex items-center gap-2">
          <CheckCircle2 className="w-4 h-4 shrink-0" />
          <span>{notice}</span>
        </div>
      )}

      {leads.length === 0 ? (
        <div className="bg-white rounded-2xl border border-[#E6E4DD] p-8 text-center">
          <p className="text-sm font-semibold text-[#1C1B18]">No Discovered Leads Available</p>
          <p className="text-xs text-[#5C605C] mt-1 mb-4">
            Discover leads first so Pitch Studio can personalize outreach against real company records and opportunities.
          </p>
          <button
            onClick={() => onNavigate('lead-discovery')}
            className="px-4 py-2 rounded-lg bg-[#1C1B18] text-white text-xs font-medium"
          >
            Go to Lead Discovery
          </button>
        </div>
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
          {/* Left Composer Controls */}
          <div className="lg:col-span-5 bg-white rounded-2xl border border-[#E6E4DD] p-5 space-y-4">
            <h2 className="text-sm font-semibold text-[#1C1B18]">1. Target &amp; Format Controls</h2>

            <div>
              <label className="block text-[11px] font-mono uppercase tracking-wider text-[#5C605C] mb-1">
                Target Lead
              </label>
              <select
                value={leadId}
                onChange={(e) => setLeadId(e.target.value)}
                className="w-full h-9 px-3 rounded-lg bg-[#FAF9F6] border border-[#E6E4DD] text-xs text-[#1C1B18]"
              >
                {leads.map((l) => (
                  <option key={l.id} value={l.id}>
                    {l.company_name} ({l.domain || l.industry || 'No domain'})
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="block text-[11px] font-mono uppercase tracking-wider text-[#5C605C] mb-1">
                Cited Opportunity Hook
              </label>
              <select
                value={opportunityId}
                onChange={(e) => setOpportunityId(e.target.value)}
                className="w-full h-9 px-3 rounded-lg bg-[#FAF9F6] border border-[#E6E4DD] text-xs text-[#1C1B18]"
              >
                {leadOpportunities.length === 0 ? (
                  <option value="">Company &amp; Evidence Profile (Run Opportunity Intel for deeper hooks)</option>
                ) : (
                  <>
                    {leadOpportunities.map((o) => (
                      <option key={o.id} value={o.id}>
                        [{o.fact_classification}] {o.title}
                      </option>
                    ))}
                    <option value="">General Company Profile Only</option>
                  </>
                )}
              </select>
            </div>

            <div>
              <label className="block text-[11px] font-mono uppercase tracking-wider text-[#5C605C] mb-1.5">
                Voice &amp; Tone (8 Options)
              </label>
              <div className="flex flex-wrap gap-1.5">
                {(catalog?.tones ?? []).map((t) => (
                  <button
                    key={t.id}
                    type="button"
                    title={t.desc}
                    onClick={() => setTone(t.id)}
                    className={`px-2.5 py-1 rounded-full text-[11px] border transition-colors ${
                      tone === t.id
                        ? 'border-[#1C1B18] bg-[#1C1B18] text-white font-medium'
                        : 'border-[#E6E4DD] bg-[#FAF9F6] text-[#5C605C] hover:text-[#1C1B18]'
                    }`}
                  >
                    {t.label}
                  </button>
                ))}
              </div>
              {tone === 'custom' && (
                <input
                  type="text"
                  value={customToneInstruction}
                  onChange={(e) => setCustomToneInstruction(e.target.value)}
                  placeholder="Describe exact style (e.g., Founder-to-founder candid peer tone)..."
                  className="mt-2 w-full h-9 px-3 rounded-lg bg-[#FAF9F6] border border-[#E6E4DD] text-xs text-[#1C1B18]"
                />
              )}
            </div>

            <div>
              <label className="block text-[11px] font-mono uppercase tracking-wider text-[#5C605C] mb-1.5">
                Channel Format (7 Formats)
              </label>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-1.5">
                {(catalog?.formats ?? []).map((f) => (
                  <button
                    key={f.id}
                    type="button"
                    onClick={() => setPitchFormat(f.id)}
                    className={`text-left p-2.5 rounded-xl border text-xs transition-all ${
                      pitchFormat === f.id
                        ? 'border-[#1C1B18] bg-[#FAF9F6] font-semibold text-[#1C1B18]'
                        : 'border-[#E6E4DD] bg-white text-[#5C605C] hover:border-[#C9C6BC]'
                    }`}
                  >
                    <div>{f.label}</div>
                    <div className="text-[10px] font-normal text-[#5C605C] truncate">{f.desc}</div>
                  </button>
                ))}
              </div>
            </div>

            <div>
              <label className="block text-[11px] font-mono uppercase tracking-wider text-[#5C605C] mb-1">
                Optional Custom Angle / Constraint
              </label>
              <textarea
                rows={2}
                value={additionalContext}
                onChange={(e) => setAdditionalContext(e.target.value)}
                placeholder="e.g., Focus on after-hours enquiry capture without mentioning pricing..."
                className="w-full p-2.5 rounded-xl bg-[#FAF9F6] border border-[#E6E4DD] text-xs text-[#1C1B18]"
              />
            </div>

            <button
              type="button"
              disabled={generating || !leadId}
              onClick={() => void handleGenerate()}
              className="w-full h-10 rounded-xl bg-[#1C1B18] text-white text-xs font-semibold hover:bg-[#33322D] disabled:opacity-40 inline-flex items-center justify-center gap-2"
            >
              {generating ? (
                <>
                  <Loader2 className="w-4 h-4 animate-spin" />
                  Drafting Grounded Pitch...
                </>
              ) : (
                <>
                  <Sparkles className="w-4 h-4" />
                  Generate Grounded Pitch
                </>
              )}
            </button>
          </div>

          {/* Right Live Editor + Saved Library */}
          <div className="lg:col-span-7 space-y-5">
            <div className="bg-white rounded-2xl border border-[#E6E4DD] p-5 space-y-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <h2 className="text-sm font-semibold text-[#1C1B18]">2. Pitch Review &amp; Approval</h2>
                  {activePitch && (
                    <p className="text-[11px] text-[#5C605C] mt-0.5">
                      For <strong className="text-[#1C1B18]">{leadMap.get(activePitch.lead_id)?.company_name ?? 'Prospect'}</strong>{' '}
                      &middot; {activePitch.pitch_format.replace(/_/g, ' ')} &middot; {activePitch.tone} &middot;{' '}
                      <span className="font-mono">{activePitch.generation_mode}</span>
                    </p>
                  )}
                </div>

                {activePitch && (
                  <span
                    className={`px-2.5 py-1 rounded-full text-[10px] font-mono uppercase ${
                      activePitch.status === 'approved'
                        ? 'bg-[#ECFDF5] text-[#065F46]'
                        : 'bg-[#FFFBEB] text-[#92400E]'
                    }`}
                  >
                    {activePitch.status}
                  </span>
                )}
              </div>

              {!activePitch ? (
                <div className="py-10 text-center text-xs text-[#5C605C]">
                  Select a lead, tone, and format on the left and click &ldquo;Generate Grounded Pitch&rdquo; — or choose a saved draft below.
                </div>
              ) : (
                <>
                  {/* No-Fabrication Check Banner */}
                  <div
                    className={`p-3 rounded-xl border text-xs flex items-start gap-2 ${
                      activePitch.fact_check_passed
                        ? 'bg-[#ECFDF5] border-[#10B981]/30 text-[#065F46]'
                        : 'bg-[#FFFBEB] border-[#F59E0B]/40 text-[#92400E]'
                    }`}
                  >
                    <ShieldCheck className="w-4 h-4 shrink-0 mt-0.5" />
                    <div className="space-y-1">
                      <p className="font-semibold">
                        {activePitch.fact_check_passed
                          ? 'No-Fabrication Verification Passed'
                          : 'Manual Verification Check Recommended'}
                      </p>
                      {activePitch.fact_check_warnings.length > 0 && (
                        <ul className="list-disc pl-4 space-y-0.5 text-[11px]">
                          {activePitch.fact_check_warnings.map((w, i) => (
                            <li key={i}>{w}</li>
                          ))}
                        </ul>
                      )}
                    </div>
                  </div>

                  {showSubject && (
                    <div>
                      <label className="block text-[11px] font-mono uppercase tracking-wider text-[#5C605C] mb-1">
                        Subject Line
                      </label>
                      <input
                        type="text"
                        value={subjectDraft}
                        onChange={(e) => setSubjectDraft(e.target.value)}
                        className="w-full h-9 px-3 rounded-lg bg-[#FAF9F6] border border-[#E6E4DD] text-xs font-medium text-[#1C1B18]"
                      />
                    </div>
                  )}

                  <div>
                    <div className="flex items-center justify-between mb-1">
                      <label className="text-[11px] font-mono uppercase tracking-wider text-[#5C605C]">
                        Message Body
                      </label>
                      <span
                        className={`text-[10px] font-mono ${
                          activePitch.pitch_format === 'linkedin_connection' && bodyDraft.length > 300
                            ? 'text-[#991B1B] font-semibold'
                            : 'text-[#5C605C]'
                        }`}
                      >
                        {bodyDraft.length} chars
                        {activePitch.pitch_format === 'linkedin_connection' ? ' / 300 max' : ''}
                      </span>
                    </div>
                    <textarea
                      rows={9}
                      value={bodyDraft}
                      onChange={(e) => setBodyDraft(e.target.value)}
                      className="w-full p-3 rounded-xl bg-[#FAF9F6] border border-[#E6E4DD] text-xs text-[#1C1B18] leading-relaxed focus:outline-none focus:border-[#1C1B18]"
                    />
                  </div>

                  <div>
                    <label className="block text-[11px] font-mono uppercase tracking-wider text-[#5C605C] mb-1">
                      Call to Action
                    </label>
                    <input
                      type="text"
                      value={ctaDraft}
                      onChange={(e) => setCtaDraft(e.target.value)}
                      className="w-full h-9 px-3 rounded-lg bg-[#FAF9F6] border border-[#E6E4DD] text-xs text-[#1C1B18]"
                    />
                  </div>

                  {activePitch.cited_source_urls.length > 0 && (
                    <div className="flex flex-wrap items-center gap-2 text-[11px]">
                      <span className="font-mono text-[#5C605C]">Cited Sources:</span>
                      {activePitch.cited_source_urls.map((url) => (
                        <a
                          key={url}
                          href={url}
                          target="_blank"
                          rel="noreferrer"
                          className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full bg-[#FAF9F6] border border-[#E6E4DD] text-[#1C1B18] underline"
                        >
                          {url}
                          <ExternalLink className="w-2.5 h-2.5" />
                        </a>
                      ))}
                    </div>
                  )}

                  <div className="pt-2 border-t border-[#E6E4DD] flex flex-wrap items-center justify-between gap-2">
                    <div className="flex flex-wrap items-center gap-2">
                      <button
                        type="button"
                        onClick={() => void handleCopy()}
                        className="h-9 px-3 rounded-lg border border-[#E6E4DD] bg-white text-xs font-medium text-[#1C1B18] hover:bg-[#FAF9F6] inline-flex items-center gap-1.5"
                      >
                        {copied ? <Check className="w-3.5 h-3.5 text-[#059669]" /> : <Copy className="w-3.5 h-3.5" />}
                        {copied ? 'Copied!' : 'Copy'}
                      </button>
                      {(() => {
                        const targetLead = leadMap.get(activePitch.lead_id);
                        const emailVal = targetLead?.contacts.find((c) => c.contact_type === 'email')?.value;
                        const phoneVal = targetLead?.contacts.find((c) => c.contact_type === 'phone')?.value?.replace(/[^\d]/g, '');
                        return (
                          <>
                            {emailVal && (
                              <a
                                href={`mailto:${encodeURIComponent(emailVal)}?subject=${encodeURIComponent(subjectDraft || '')}&body=${encodeURIComponent(bodyDraft)}`}
                                className="h-9 px-3 rounded-lg border border-[#E6E4DD] bg-[#FAF9F6] text-xs font-medium text-[#1C1B18] hover:bg-[#EDEEEA] inline-flex items-center gap-1"
                              >
                                Email App
                                <ExternalLink className="w-3 h-3" />
                              </a>
                            )}
                            {phoneVal && (
                              <a
                                href={`https://wa.me/${phoneVal}?text=${encodeURIComponent(bodyDraft)}`}
                                target="_blank"
                                rel="noreferrer"
                                className="h-9 px-3 rounded-lg border border-[#E6E4DD] bg-[#FAF9F6] text-xs font-medium text-[#1C1B18] hover:bg-[#EDEEEA] inline-flex items-center gap-1"
                              >
                                WhatsApp
                                <ExternalLink className="w-3 h-3" />
                              </a>
                            )}
                            {targetLead && (
                              <a
                                href={`https://www.linkedin.com/search/results/companies/?keywords=${encodeURIComponent(targetLead.company_name)}`}
                                target="_blank"
                                rel="noreferrer"
                                className="h-9 px-3 rounded-lg border border-[#E6E4DD] bg-[#FAF9F6] text-xs font-medium text-[#1C1B18] hover:bg-[#EDEEEA] inline-flex items-center gap-1"
                              >
                                LinkedIn
                                <ExternalLink className="w-3 h-3" />
                              </a>
                            )}
                          </>
                        );
                      })()}
                      <button
                        type="button"
                        disabled={generating}
                        onClick={() => void handleGenerate()}
                        className="h-9 px-3 rounded-lg border border-[#E6E4DD] bg-white text-xs font-medium text-[#1C1B18] hover:bg-[#FAF9F6] inline-flex items-center gap-1.5"
                      >
                        <RefreshCw className={`w-3.5 h-3.5 ${generating ? 'animate-spin' : ''}`} />
                        Regenerate
                      </button>
                    </div>

                    <div className="flex items-center gap-2">
                      <button
                        type="button"
                        disabled={saving}
                        onClick={() => void handleSaveOrApprove(false)}
                        className="h-9 px-3.5 rounded-lg border border-[#E6E4DD] bg-white text-xs font-medium text-[#1C1B18] hover:bg-[#FAF9F6] inline-flex items-center gap-1.5"
                      >
                        <Save className="w-3.5 h-3.5" />
                        Save Edits
                      </button>
                      <button
                        type="button"
                        disabled={saving}
                        onClick={() => void handleSaveOrApprove(true)}
                        className="h-9 px-4 rounded-lg bg-[#1C1B18] text-white text-xs font-semibold hover:bg-[#33322D] inline-flex items-center gap-1.5"
                      >
                        {saving ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <CheckCircle2 className="w-3.5 h-3.5" />}
                        Approve Pitch
                      </button>
                    </div>
                  </div>
                </>
              )}
            </div>

            {/* Saved Pitches History */}
            <div className="bg-white rounded-2xl border border-[#E6E4DD] overflow-hidden">
              <div className="px-5 py-3.5 border-b border-[#E6E4DD] flex flex-wrap items-center justify-between gap-2">
                <h3 className="text-xs font-semibold text-[#1C1B18]">
                  Saved Pitches ({filteredPitches.length})
                </h3>
                <div className="flex items-center gap-1">
                  {(['all', 'draft', 'approved'] as const).map((st) => (
                    <button
                      key={st}
                      type="button"
                      onClick={() => setStatusFilter(st)}
                      className={`px-2.5 py-1 rounded-full text-[10px] font-mono uppercase ${
                        statusFilter === st
                          ? 'bg-[#1C1B18] text-white'
                          : 'bg-[#FAF9F6] text-[#5C605C]'
                      }`}
                    >
                      {st}
                    </button>
                  ))}
                </div>
              </div>

              {filteredPitches.length === 0 ? (
                <p className="p-6 text-center text-xs text-[#5C605C]">
                  {loading ? 'Loading pitches...' : 'No pitches generated in this status yet.'}
                </p>
              ) : (
                <div className="divide-y divide-[#E6E4DD] max-h-72 overflow-y-auto">
                  {filteredPitches.map((p) => (
                    <div
                      key={p.id}
                      onClick={() => selectPitchIntoEditor(p)}
                      className={`px-5 py-3 flex items-center justify-between gap-3 cursor-pointer hover:bg-[#FAF9F6] ${
                        activePitch?.id === p.id ? 'bg-[#FAF9F6]' : ''
                      }`}
                    >
                      <div className="min-w-0">
                        <div className="flex flex-wrap items-center gap-2 text-xs">
                          <span className="font-semibold text-[#1C1B18]">
                            {leadMap.get(p.lead_id)?.company_name ?? 'Prospect'}
                          </span>
                          <span className="px-1.5 py-0.5 rounded bg-[#EDEEEA] text-[10px] font-mono">
                            {p.pitch_format.replace(/_/g, ' ')}
                          </span>
                          <span className="text-[11px] text-[#5C605C]">{p.tone}</span>
                          <span
                            className={`px-1.5 py-0.5 rounded-full text-[10px] font-mono uppercase ${
                              p.status === 'approved'
                                ? 'bg-[#ECFDF5] text-[#065F46]'
                                : 'bg-[#FFFBEB] text-[#92400E]'
                            }`}
                          >
                            {p.status}
                          </span>
                        </div>
                        <p className="text-[11px] text-[#5C605C] truncate mt-0.5">
                          {p.subject_line || p.body}
                        </p>
                      </div>
                      <button
                        type="button"
                        onClick={(e) => {
                          e.stopPropagation();
                          void handleDeletePitch(p.id);
                        }}
                        className="p-1.5 rounded-lg text-[#5C605C] hover:text-[#991B1B] hover:bg-[#FEF2F2] shrink-0"
                        title="Delete pitch"
                      >
                        <Trash2 className="w-3.5 h-3.5" />
                      </button>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
