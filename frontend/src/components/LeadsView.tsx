import React, { useCallback, useEffect, useState } from 'react';
import {
  AlertTriangle,
  BellRing,
  Building2,
  CheckCircle2,
  Database,
  Download,
  ExternalLink,
  Filter,
  Kanban,
  List,
  Loader2,
  Mail,
  MapPin,
  MessageSquarePlus,
  Phone,
  Radar,
  RefreshCw,
  Search,
  ShieldCheck,
  SlidersHorizontal,
  Sparkles,
  Tag,
  Trash2,
  UserCheck,
  X,
} from 'lucide-react';
import { api, ApiError } from '../api/client';
import type {
  Contact,
  ExportFormat,
  FollowUpReminder,
  Lead,
  LeadNote,
  NavSection,
  Project,
  ProjectMemberOption,
  ScoringWeights,
} from '../types/api';

const CRM_STAGES: { id: string; label: string }[] = [
  { id: 'discovered', label: 'Discovered' },
  { id: 'qualified', label: 'Qualified' },
  { id: 'contact_identified', label: 'Contact ID' },
  { id: 'pitch_generated', label: 'Pitch Ready' },
  { id: 'contacted', label: 'Contacted' },
  { id: 'follow_up_required', label: 'Follow-Up' },
  { id: 'interested', label: 'Interested' },
  { id: 'meeting_scheduled', label: 'Meeting' },
  { id: 'converted', label: 'Converted' },
  { id: 'lost', label: 'Lost' },
];

interface LeadsViewProps {
  activeProject: Project | null;
  onNavigate: (section: NavSection) => void;
  onLeadsUpdated: () => Promise<void>;
}

const DEFAULT_WEIGHTS: ScoringWeights = {
  icp_match: 20,
  industry_relevance: 15,
  business_compatibility: 15,
  opportunity_strength: 15,
  company_size_compatibility: 10,
  geographic_compatibility: 10,
  contact_availability: 10,
  data_confidence: 5,
};

const WEIGHT_LABELS: { key: keyof ScoringWeights; label: string; hint: string }[] = [
  { key: 'icp_match', label: 'ICP Match', hint: 'Alignment with approved ICP industries, types & geos' },
  { key: 'industry_relevance', label: 'Industry Relevance', hint: 'Exact industry & category match' },
  { key: 'business_compatibility', label: 'Business Compatibility', hint: 'Website & business description signal depth' },
  { key: 'opportunity_strength', label: 'Opportunity Strength', hint: 'Buying signals & service gap fit' },
  { key: 'company_size_compatibility', label: 'Company Size Fit', hint: 'Explicit headcount range alignment (0 if missing)' },
  { key: 'geographic_compatibility', label: 'Geographic Fit', hint: 'City, state & country overlap with target regions' },
  { key: 'contact_availability', label: 'Contact Availability', hint: 'Observed verified emails, phones & decision-makers' },
  { key: 'data_confidence', label: 'Data Confidence', hint: 'Evidence count & domain/MX verification rigor' },
];

const VERIFICATION_STYLE: Record<string, { label: string; badge: string }> = {
  discovered: { label: 'Discovered', badge: 'bg-[#F4F4F0] text-[#5C605C]' },
  syntax_checked: { label: 'Syntax Checked', badge: 'bg-[#EFF6FF] text-[#1D4ED8]' },
  domain_checked: { label: 'Domain / MX Checked', badge: 'bg-[#ECFDF5] text-[#047857]' },
  provider_verified: { label: 'Provider Verified', badge: 'bg-[#D1FAE5] text-[#065F46]' },
  delivery_confirmed: { label: 'Delivery Confirmed', badge: 'bg-[#10B981] text-white' },
  unknown: { label: 'Unknown / Unverified', badge: 'bg-[#FEF2F2] text-[#991B1B]' },
};

const PRIORITY_STYLE: Record<string, string> = {
  high: 'bg-[#ECFDF5] text-[#065F46] border-[#10B981]/30',
  medium: 'bg-[#FFFBEB] text-[#92400E] border-[#F59E0B]/30',
  low: 'bg-[#F4F4F0] text-[#5C605C] border-[#E6E4DD]',
};

export const LeadsView: React.FC<LeadsViewProps> = ({
  activeProject,
  onNavigate,
  onLeadsUpdated,
}) => {
  const [leads, setLeads] = useState<Lead[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const [search, setSearch] = useState('');
  const [priorityFilter, setPriorityFilter] = useState('all');
  const [stageFilter, setStageFilter] = useState('all');
  const [sortBy, setSortBy] = useState('score_desc');
  const [members, setMembers] = useState<ProjectMemberOption[]>([]);

  const [selectedLead, setSelectedLead] = useState<Lead | null>(null);
  const [enrichingId, setEnrichingId] = useState<string | null>(null);
  const [batchEnriching, setBatchEnriching] = useState(false);
  const [verifyingContactId, setVerifyingContactId] = useState<string | null>(null);

  const [weightsModalOpen, setWeightsModalOpen] = useState(false);
  const [weightsDraft, setWeightsDraft] = useState<ScoringWeights>(DEFAULT_WEIGHTS);
  const [savingWeights, setSavingWeights] = useState(false);
  const [exporting, setExporting] = useState<ExportFormat | null>(null);

  const [viewMode, setViewMode] = useState<'table' | 'kanban'>('table');
  const [crmNotes, setCrmNotes] = useState<LeadNote[]>([]);
  const [crmReminders, setCrmReminders] = useState<FollowUpReminder[]>([]);
  const [tagsDraft, setTagsDraft] = useState('');
  const [noteType, setNoteType] = useState('note');
  const [noteDraft, setNoteDraft] = useState('');
  const [remTitle, setRemTitle] = useState('');
  const [remDue, setRemDue] = useState('');

  const loadLeads = useCallback(async () => {
    if (!activeProject) return;
    setLoading(true);
    setError(null);
    try {
      const res = await api.listLeads(activeProject.id, {
        search: search.trim() || undefined,
        priority: priorityFilter,
        stage: stageFilter,
        sort_by: sortBy,
        limit: 100,
        offset: 0,
      });
      setLeads(res.items);
      setTotal(res.total);
      if (selectedLead) {
        const refreshed = res.items.find((l) => l.id === selectedLead.id);
        if (refreshed) setSelectedLead(refreshed);
      }
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Failed to load leads');
    } finally {
      setLoading(false);
    }
  }, [activeProject, search, priorityFilter, stageFilter, sortBy, selectedLead]);

  useEffect(() => {
    void loadLeads();
    if (activeProject) {
      void api.listProjectMembers(activeProject.id).then(setMembers).catch(() => setMembers([]));
    } else {
      setMembers([]);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [activeProject?.id, priorityFilter, stageFilter, sortBy]);

  useEffect(() => {
    if (!activeProject || !selectedLead) {
      setCrmNotes([]);
      setCrmReminders([]);
      setTagsDraft('');
      return;
    }
    setTagsDraft((selectedLead.tags ?? []).join(', '));
    void Promise.all([
      api.listLeadNotes(activeProject.id, selectedLead.id),
      api.listReminders(activeProject.id, selectedLead.id),
    ])
      .then(([notesRes, remRes]) => {
        setCrmNotes(notesRes);
        setCrmReminders(remRes);
      })
      .catch(() => {
        setCrmNotes([]);
        setCrmReminders([]);
      });
  }, [activeProject, selectedLead?.id]);

  useEffect(() => {
    if (activeProject?.scoring_weights) {
      setWeightsDraft({
        ...DEFAULT_WEIGHTS,
        ...(activeProject.scoring_weights as Partial<ScoringWeights>),
      });
    } else {
      setWeightsDraft(DEFAULT_WEIGHTS);
    }
  }, [activeProject]);

  const handleEnrichOne = async (leadId: string) => {
    if (!activeProject) return;
    setEnrichingId(leadId);
    setError(null);
    setNotice(null);
    try {
      const updated = await api.enrichLead(activeProject.id, leadId, true);
      setLeads((prev) => prev.map((l) => (l.id === leadId ? updated : l)));
      if (selectedLead?.id === leadId) setSelectedLead(updated);
      setNotice(`Enriched ${updated.company_name} (${updated.contacts.length} contacts inspected).`);
      await onLeadsUpdated();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Enrichment failed');
    } finally {
      setEnrichingId(null);
    }
  };

  const handleBatchEnrich = async () => {
    if (!activeProject) return;
    setBatchEnriching(true);
    setError(null);
    setNotice(null);
    try {
      const res = await api.batchEnrichLeads(activeProject.id, {
        limit: 20,
        verify_contacts: true,
      });
      setNotice(
        `Batch complete: enriched ${res.processed} lead(s), checked ${res.contacts_verified} email contact(s)${
          res.warnings_count > 0 ? `, ${res.warnings_count} site fetch warning(s)` : ''
        }.`,
      );
      await loadLeads();
      await onLeadsUpdated();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Batch enrichment failed');
    } finally {
      setBatchEnriching(false);
    }
  };

  const handleVerifyContact = async (contact: Contact) => {
    if (!activeProject) return;
    setVerifyingContactId(contact.id);
    setError(null);
    try {
      await api.verifyContact(activeProject.id, contact.id);
      if (selectedLead) {
        const refreshed = await api.getLeadDetail(activeProject.id, selectedLead.id);
        setSelectedLead(refreshed);
        setLeads((prev) => prev.map((l) => (l.id === refreshed.id ? refreshed : l)));
      }
      await onLeadsUpdated();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Contact verification failed');
    } finally {
      setVerifyingContactId(null);
    }
  };

  const handleSaveWeights = async (recalculate: boolean) => {
    if (!activeProject) return;
    setSavingWeights(true);
    setError(null);
    setNotice(null);
    try {
      await api.updateScoringWeights(activeProject.id, weightsDraft);
      if (recalculate) {
        const res = await api.recalculateScores(activeProject.id);
        setNotice(`Saved scoring weights and recalculated ${res.recalculated} lead score(s).`);
      } else {
        setNotice('Saved scoring weights for future scoring runs.');
      }
      setWeightsModalOpen(false);
      await loadLeads();
      await onLeadsUpdated();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Failed to update scoring weights');
    } finally {
      setSavingWeights(false);
    }
  };

  const handleExport = async (fmt: ExportFormat) => {
    if (!activeProject) return;
    setExporting(fmt);
    setError(null);
    setNotice(null);
    try {
      await api.downloadExport(activeProject.id, {
        format: fmt,
        search: search.trim() || undefined,
        priority: priorityFilter !== 'all' ? priorityFilter : undefined,
        stage: stageFilter !== 'all' ? stageFilter : undefined,
      });
      setNotice(`Exported ${total} matching lead(s) as .${fmt.toUpperCase()}.`);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Export failed');
    } finally {
      setExporting(null);
    }
  };

  const handleCrmUpdate = async (
    leadId: string,
    payload: { pipeline_stage?: string; tags?: string[]; assigned_to_user_id?: string | null },
  ) => {
    if (!activeProject) return;
    setError(null);
    try {
      const updated = await api.updateLeadCrm(activeProject.id, leadId, payload);
      setLeads((prev) => prev.map((l) => (l.id === leadId ? updated : l)));
      if (selectedLead?.id === leadId) {
        setSelectedLead(updated);
        const refreshedNotes = await api.listLeadNotes(activeProject.id, leadId);
        setCrmNotes(refreshedNotes);
      }
      await onLeadsUpdated();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Failed to update CRM lead');
    }
  };

  const handleAddNote = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!activeProject || !selectedLead || !noteDraft.trim()) return;
    const added = await api.addLeadNote(activeProject.id, selectedLead.id, {
      note_type: noteType,
      content: noteDraft.trim(),
    });
    setCrmNotes((prev) => [added, ...prev]);
    setNoteDraft('');
  };

  const handleAddReminder = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!activeProject || !selectedLead || !remTitle.trim() || !remDue) return;
    const created = await api.createReminder(activeProject.id, {
      lead_id: selectedLead.id,
      title: remTitle.trim(),
      due_at: new Date(remDue).toISOString(),
    });
    setCrmReminders((prev) => [created, ...prev]);
    setRemTitle('');
    setRemDue('');
  };

  const handleToggleReminder = async (rem: FollowUpReminder) => {
    if (!activeProject) return;
    const up = await api.updateReminder(activeProject.id, rem.id, {
      is_completed: !rem.is_completed,
    });
    setCrmReminders((prev) => prev.map((r) => (r.id === up.id ? up : r)));
  };

  const handleEraseLead = async (leadId: string) => {
    if (!activeProject) return;
    await api.eraseLeadDPDP(activeProject.id, leadId, true);
    setLeads((prev) => prev.filter((l) => l.id !== leadId));
    setSelectedLead(null);
    setNotice('Erased lead PII per India DPDP Act 2023 and added emails to suppression.');
    await onLeadsUpdated();
  };

  if (!activeProject) {
    return (
      <div className="bg-white rounded-2xl border border-[#E6E4DD] p-8 text-center">
        <Database className="w-8 h-8 text-[#5C605C] mx-auto mb-3" />
        <h2 className="text-base font-semibold text-[#1C1B18]">No Active Project Selected</h2>
        <p className="text-xs text-[#5C605C] mt-1 mb-4">
          Select a project workspace to inspect discovered leads, contacts, and qualification scores.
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

  const highCount = leads.filter((l) => l.score?.priority === 'high').length;
  const enrichedCount = leads.filter((l) => l.enrichment_status === 'enriched').length;
  const weightSum = Object.values(weightsDraft).reduce((acc, v) => acc + v, 0);

  return (
    <div className="space-y-5">
      {/* Header */}
      <div className="flex flex-col lg:flex-row lg:items-center lg:justify-between gap-4">
        <div>
          <p className="text-[11px] font-mono uppercase tracking-wider text-[#5C605C]">
            Phase 3 &middot; Contact Enrichment & Scoring
          </p>
          <h1 className="text-2xl font-bold tracking-tight text-[#1C1B18]">
            Lead Database ({total})
          </h1>
          <p className="text-xs text-[#5C605C] mt-1">
            Strictly verified contact states & transparent 0–100 qualification breakdown for{' '}
            <span className="font-medium text-[#1C1B18]">{activeProject.name}</span>.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={() => setWeightsModalOpen(true)}
            className="h-9 px-3 rounded-lg border border-[#E6E4DD] bg-white text-xs font-medium text-[#1C1B18] hover:bg-[#FAF9F6] inline-flex items-center gap-1.5"
          >
            <SlidersHorizontal className="w-3.5 h-3.5" />
            Scoring Weights
          </button>
          <button
            type="button"
            disabled={batchEnriching || total === 0}
            onClick={() => void handleBatchEnrich()}
            className="h-9 px-3.5 rounded-lg border border-[#E6E4DD] bg-white text-xs font-medium text-[#1C1B18] hover:bg-[#FAF9F6] disabled:opacity-40 inline-flex items-center gap-1.5"
          >
            {batchEnriching ? (
              <Loader2 className="w-3.5 h-3.5 animate-spin" />
            ) : (
              <Sparkles className="w-3.5 h-3.5" />
            )}
            Batch Enrich & Verify
          </button>
          <button
            type="button"
            onClick={() => onNavigate('lead-discovery')}
            className="h-9 px-3.5 rounded-lg bg-[#1C1B18] text-white text-xs font-medium hover:bg-[#33322D] inline-flex items-center gap-1.5"
          >
            <Radar className="w-3.5 h-3.5" />
            Discover Leads
          </button>
          <div className="inline-flex items-center rounded-lg border border-[#E6E4DD] bg-white p-0.5 gap-0.5">
            <span className="px-2 text-[10px] font-mono uppercase text-[#5C605C] inline-flex items-center gap-1">
              <Download className="w-3 h-3" />
              Export
            </span>
            {(['csv', 'xlsx', 'pdf', 'json'] as ExportFormat[]).map((fmt) => (
              <button
                key={fmt}
                type="button"
                disabled={exporting !== null || total === 0}
                onClick={() => void handleExport(fmt)}
                className="h-7 px-2 rounded-md text-[10px] font-mono uppercase font-medium text-[#1C1B18] hover:bg-[#FAF9F6] disabled:opacity-40"
              >
                {exporting === fmt ? '...' : fmt}
              </button>
            ))}
          </div>
        </div>
      </div>

      {/* KPI Strip */}
      <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
        <div className="bg-white rounded-xl border border-[#E6E4DD] px-4 py-3">
          <p className="text-[11px] font-mono uppercase text-[#5C605C]">Total Matching</p>
          <p className="text-xl font-bold text-[#1C1B18] mt-0.5">{total}</p>
        </div>
        <div className="bg-white rounded-xl border border-[#E6E4DD] px-4 py-3">
          <p className="text-[11px] font-mono uppercase text-[#5C605C]">High Priority (&ge;70)</p>
          <p className="text-xl font-bold text-[#059669] mt-0.5">{highCount}</p>
        </div>
        <div className="bg-white rounded-xl border border-[#E6E4DD] px-4 py-3">
          <p className="text-[11px] font-mono uppercase text-[#5C605C]">Enriched Sites</p>
          <p className="text-xl font-bold text-[#1C1B18] mt-0.5">{enrichedCount}</p>
        </div>
        <div className="bg-white rounded-xl border border-[#E6E4DD] px-4 py-3">
          <p className="text-[11px] font-mono uppercase text-[#5C605C]">MX / Domain Checked</p>
          <p className="text-xl font-bold text-[#1C1B18] mt-0.5">
            {leads.reduce(
              (acc, l) =>
                acc +
                l.contacts.filter((c) =>
                  ['domain_checked', 'provider_verified', 'delivery_confirmed'].includes(
                    c.verification_status,
                  ),
                ).length,
              0,
            )}
          </p>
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

      {/* Filters */}
      <div className="bg-white rounded-2xl border border-[#E6E4DD] p-3.5 flex flex-col sm:flex-row sm:items-center gap-3">
        <div className="relative flex-1">
          <Search className="w-3.5 h-3.5 text-[#5C605C] absolute left-3 top-1/2 -translate-y-1/2" />
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === 'Enter') void loadLeads();
            }}
            placeholder="Search company, domain, city, or description..."
            className="w-full h-9 pl-8 pr-3 rounded-lg bg-[#FAF9F6] border border-[#E6E4DD] text-xs text-[#1C1B18] focus:outline-none focus:border-[#1C1B18]"
          />
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <div className="inline-flex items-center gap-1.5 text-xs text-[#5C605C]">
            <Filter className="w-3.5 h-3.5" />
            Priority:
          </div>
          <select
            value={priorityFilter}
            onChange={(e) => setPriorityFilter(e.target.value)}
            className="h-9 px-2.5 rounded-lg bg-[#FAF9F6] border border-[#E6E4DD] text-xs text-[#1C1B18]"
          >
            <option value="all">All Priorities</option>
            <option value="high">High (70+)</option>
            <option value="medium">Medium (45–69)</option>
            <option value="low">Low (&lt;45)</option>
          </select>
          <select
            value={stageFilter}
            onChange={(e) => setStageFilter(e.target.value)}
            className="h-9 px-2.5 rounded-lg bg-[#FAF9F6] border border-[#E6E4DD] text-xs text-[#1C1B18]"
          >
            <option value="all">All 10 CRM Stages</option>
            {CRM_STAGES.map((st) => (
              <option key={st.id} value={st.id}>
                {st.label}
              </option>
            ))}
          </select>
          <select
            value={sortBy}
            onChange={(e) => setSortBy(e.target.value)}
            aria-label="Sort leads"
            className="h-9 px-2.5 rounded-lg bg-[#FAF9F6] border border-[#E6E4DD] text-xs text-[#1C1B18]"
          >
            <option value="score_desc">Sort: Highest Score</option>
            <option value="score_asc">Sort: Lowest Score</option>
            <option value="newest">Sort: Newest</option>
            <option value="company_asc">Sort: Company A–Z</option>
          </select>
          <div className="inline-flex items-center rounded-lg border border-[#E6E4DD] bg-[#FAF9F6] p-0.5">
            <button
              type="button"
              onClick={() => setViewMode('table')}
              className={`h-7 px-2.5 rounded-md text-xs font-medium inline-flex items-center gap-1 ${
                viewMode === 'table' ? 'bg-white text-[#1C1B18] shadow-xs' : 'text-[#5C605C]'
              }`}
            >
              <List className="w-3.5 h-3.5" />
              Table
            </button>
            <button
              type="button"
              onClick={() => setViewMode('kanban')}
              className={`h-7 px-2.5 rounded-md text-xs font-medium inline-flex items-center gap-1 ${
                viewMode === 'kanban' ? 'bg-white text-[#1C1B18] shadow-xs' : 'text-[#5C605C]'
              }`}
            >
              <Kanban className="w-3.5 h-3.5" />
              Kanban (10)
            </button>
          </div>
          <button
            type="button"
            onClick={() => void loadLeads()}
            className="h-9 px-3 rounded-lg border border-[#E6E4DD] bg-white text-xs font-medium text-[#1C1B18] hover:bg-[#FAF9F6] inline-flex items-center gap-1.5"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${loading ? 'animate-spin' : ''}`} />
            Apply
          </button>
        </div>
      </div>

      {/* Leads Table or 10-Stage Kanban Board */}
      {viewMode === 'kanban' ? (
        <div className="flex gap-3.5 overflow-x-auto pb-4">
          {CRM_STAGES.map((stage) => {
            const colLeads = leads.filter((l) => l.pipeline_stage === stage.id);
            return (
              <div
                key={stage.id}
                className="w-64 shrink-0 bg-[#F4F4F0] border border-[#E6E4DD] rounded-2xl p-3 flex flex-col gap-2.5 max-h-[70vh]"
              >
                <div className="flex items-center justify-between px-1">
                  <span className="text-[11px] font-mono uppercase font-semibold text-[#1C1B18]">
                    {stage.label}
                  </span>
                  <span className="px-1.5 py-0.5 rounded-full text-[10px] font-mono bg-white border border-[#E6E4DD] text-[#5C605C]">
                    {colLeads.length}
                  </span>
                </div>
                <div className="space-y-2 overflow-y-auto pr-0.5">
                  {colLeads.length === 0 ? (
                    <p className="text-[11px] text-[#5C605C] text-center py-6 border border-dashed border-[#D6D3CB] rounded-xl">
                      Empty
                    </p>
                  ) : (
                    colLeads.map((lead) => (
                      <div
                        key={lead.id}
                        onClick={() => setSelectedLead(lead)}
                        className="bg-white rounded-xl border border-[#E6E4DD] p-3 space-y-2 cursor-pointer hover:border-[#1C1B18] transition-colors"
                      >
                        <div className="flex items-start justify-between gap-2">
                          <span className="text-xs font-semibold text-[#1C1B18] leading-snug">
                            {lead.company_name}
                          </span>
                          {lead.score && (
                            <span className="px-1.5 py-0.5 rounded font-mono text-[10px] bg-[#FAF9F6] border border-[#E6E4DD]">
                              {lead.score.overall_score.toFixed(0)}
                            </span>
                          )}
                        </div>
                        <p className="text-[11px] text-[#5C605C] truncate">
                          {lead.domain || lead.location_full || lead.industry || 'No website'}
                        </p>
                        {(lead.tags ?? []).length > 0 && (
                          <div className="flex flex-wrap gap-1">
                            {lead.tags.slice(0, 3).map((t) => (
                              <span
                                key={t}
                                className="px-1.5 py-0.5 rounded bg-[#EDEEEA] text-[9px] font-mono text-[#1C1B18]"
                              >
                                {t}
                              </span>
                            ))}
                          </div>
                        )}
                        <div onClick={(e) => e.stopPropagation()}>
                          <select
                            value={lead.pipeline_stage}
                            onChange={(e) =>
                              void handleCrmUpdate(lead.id, { pipeline_stage: e.target.value })
                            }
                            className="w-full h-7 px-2 rounded-md bg-[#FAF9F6] border border-[#E6E4DD] text-[10px] font-mono text-[#1C1B18]"
                          >
                            {CRM_STAGES.map((st) => (
                              <option key={st.id} value={st.id}>
                                Move to: {st.label}
                              </option>
                            ))}
                          </select>
                        </div>
                      </div>
                    ))
                  )}
                </div>
              </div>
            );
          })}
        </div>
      ) : (
      <div className="bg-white rounded-2xl border border-[#E6E4DD] overflow-hidden">
        {leads.length === 0 ? (
          <div className="p-10 text-center">
            <Building2 className="w-8 h-8 text-[#5C605C] mx-auto mb-2.5" />
            <p className="text-sm font-semibold text-[#1C1B18]">No Leads in This Workspace Yet</p>
            <p className="text-xs text-[#5C605C] mt-1 mb-4">
              Run Lead Discovery (OpenStreetMap, CSV Import, Google Places, or Apollo) to populate verified business records.
            </p>
            <button
              onClick={() => onNavigate('lead-discovery')}
              className="px-4 py-2 rounded-lg bg-[#1C1B18] text-white text-xs font-medium hover:bg-[#33322D]"
            >
              Launch Lead Discovery
            </button>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse">
              <thead>
                <tr className="border-b border-[#E6E4DD] bg-[#FAF9F6] text-[10px] font-mono uppercase tracking-wider text-[#5C605C]">
                  <th className="py-3 px-4">Company & Source</th>
                  <th className="py-3 px-4">Industry & Geo</th>
                  <th className="py-3 px-4">Score & Priority</th>
                  <th className="py-3 px-4">Contacts & Verification</th>
                  <th className="py-3 px-4">Stage</th>
                  <th className="py-3 px-4 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#E6E4DD] text-xs">
                {leads.map((lead) => {
                  const primaryEmail = lead.contacts.find((c) => c.contact_type === 'email');
                  const primaryPhone = lead.contacts.find((c) => c.contact_type === 'phone');
                  const verMeta = primaryEmail
                    ? VERIFICATION_STYLE[primaryEmail.verification_status] ?? VERIFICATION_STYLE.unknown
                    : null;
                  const scoreVal = lead.score?.overall_score ?? 0;
                  const priority = lead.score?.priority ?? 'low';

                  return (
                    <tr
                      key={lead.id}
                      className="hover:bg-[#FAF9F6]/70 transition-colors cursor-pointer"
                      onClick={() => setSelectedLead(lead)}
                    >
                      <td className="py-3.5 px-4 align-top">
                        <div className="font-semibold text-[#1C1B18]">{lead.company_name}</div>
                        <div className="text-[11px] text-[#5C605C] flex items-center gap-2 mt-0.5">
                          <span>{lead.domain ?? 'No domain'}</span>
                          <span className="px-1.5 py-0.2 rounded bg-[#EDEEEA] text-[10px] font-mono">
                            {lead.source_provider}
                          </span>
                        </div>
                      </td>

                      <td className="py-3.5 px-4 align-top">
                        <div className="text-[#1C1B18]">{lead.industry || lead.category || '—'}</div>
                        <div className="text-[11px] text-[#5C605C] flex items-center gap-1 mt-0.5">
                          <MapPin className="w-3 h-3 shrink-0" />
                          <span>{lead.location_full || 'Location unknown'}</span>
                        </div>
                      </td>

                      <td className="py-3.5 px-4 align-top">
                        <div className="flex items-center gap-2">
                          <span className="font-mono font-semibold text-[#1C1B18]">
                            {lead.score ? scoreVal.toFixed(1) : '—'}
                          </span>
                          {lead.score && (
                            <span
                              className={`px-2 py-0.5 rounded-full text-[10px] font-mono uppercase border ${
                                PRIORITY_STYLE[priority] ?? PRIORITY_STYLE.low
                              }`}
                            >
                              {priority}
                            </span>
                          )}
                        </div>
                        <div className="w-24 h-1.5 rounded-full bg-[#EDEEEA] mt-1.5 overflow-hidden">
                          <div
                            className="h-full bg-[#1C1B18] rounded-full"
                            style={{ width: `${Math.min(100, Math.max(0, scoreVal))}%` }}
                          />
                        </div>
                      </td>

                      <td className="py-3.5 px-4 align-top">
                        {primaryEmail ? (
                          <div className="space-y-1">
                            <div className="flex items-center gap-1.5 text-[#1C1B18] font-mono text-[11px]">
                              <Mail className="w-3 h-3 text-[#5C605C] shrink-0" />
                              <span className="truncate max-w-[180px]">{primaryEmail.value}</span>
                            </div>
                            {verMeta && (
                              <span
                                className={`inline-block px-2 py-0.5 rounded-full text-[10px] font-mono ${verMeta.badge}`}
                              >
                                {verMeta.label}
                              </span>
                            )}
                          </div>
                        ) : primaryPhone ? (
                          <div className="flex items-center gap-1.5 text-[#5C605C] font-mono text-[11px]">
                            <Phone className="w-3 h-3 shrink-0" />
                            <span>{primaryPhone.value}</span>
                          </div>
                        ) : (
                          <span className="text-[11px] text-[#5C605C]">No contacts yet</span>
                        )}
                      </td>

                      <td className="py-3.5 px-4 align-top">
                        <span className="px-2 py-0.5 rounded-md text-[10px] font-mono uppercase bg-[#F4F4F0] text-[#1C1B18]">
                          {lead.pipeline_stage}
                        </span>
                        {lead.enrichment_status === 'enriched_with_warnings' && (
                          <p className="text-[10px] text-[#D97706] mt-1">Partial crawl</p>
                        )}
                      </td>

                      <td
                        className="py-3.5 px-4 align-top text-right"
                        onClick={(e) => e.stopPropagation()}
                      >
                        <div className="inline-flex items-center gap-1.5">
                          <button
                            type="button"
                            disabled={enrichingId === lead.id}
                            onClick={() => void handleEnrichOne(lead.id)}
                            className="px-2.5 py-1 rounded-lg border border-[#E6E4DD] bg-white text-[11px] font-medium text-[#1C1B18] hover:bg-[#FAF9F6] disabled:opacity-40 inline-flex items-center gap-1"
                          >
                            {enrichingId === lead.id ? (
                              <Loader2 className="w-3 h-3 animate-spin" />
                            ) : (
                              <ShieldCheck className="w-3 h-3" />
                            )}
                            Enrich
                          </button>
                          <button
                            type="button"
                            onClick={() => setSelectedLead(lead)}
                            className="px-2.5 py-1 rounded-lg bg-[#1C1B18] text-white text-[11px] font-medium hover:bg-[#33322D]"
                          >
                            Inspect
                          </button>
                        </div>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </div>
      )}

      {/* Lead Detail Slide-over Drawer */}
      {selectedLead && (
        <div className="fixed inset-0 z-50 bg-black/30 flex justify-end">
          <div className="w-full max-w-2xl bg-[#FAF9F6] h-full overflow-y-auto border-l border-[#E6E4DD] p-4 sm:p-6 space-y-5 shadow-2xl">
            <div className="flex items-start justify-between gap-4 border-b border-[#E6E4DD] pb-4">
              <div>
                <div className="flex items-center gap-2">
                  <span className="px-2 py-0.5 rounded font-mono text-[10px] uppercase bg-[#EDEEEA] text-[#1C1B18]">
                    {selectedLead.source_provider}
                  </span>
                  <span className="px-2 py-0.5 rounded font-mono text-[10px] uppercase bg-[#ECFDF5] text-[#065F46]">
                    {selectedLead.pipeline_stage}
                  </span>
                </div>
                <h2 className="text-xl font-bold text-[#1C1B18] mt-1.5">
                  {selectedLead.company_name}
                </h2>
                <div className="flex flex-wrap items-center gap-3 text-xs text-[#5C605C] mt-1">
                  {selectedLead.website_url && (
                    <a
                      href={selectedLead.website_url}
                      target="_blank"
                      rel="noreferrer"
                      className="inline-flex items-center gap-1 text-[#1C1B18] underline"
                    >
                      {selectedLead.domain || selectedLead.website_url}
                      <ExternalLink className="w-3 h-3" />
                    </a>
                  )}
                  <span>{selectedLead.location_full || 'Location unknown'}</span>
                  {selectedLead.company_size && <span>Size: {selectedLead.company_size}</span>}
                </div>
              </div>
              <button
                type="button"
                onClick={() => setSelectedLead(null)}
                className="p-2 rounded-lg border border-[#E6E4DD] bg-white text-[#5C605C] hover:text-[#1C1B18]"
              >
                <X className="w-4 h-4" />
              </button>
            </div>

            {selectedLead.description && (
              <div className="bg-white rounded-xl border border-[#E6E4DD] p-4">
                <p className="text-[11px] font-mono uppercase text-[#5C605C] mb-1">Description</p>
                <p className="text-xs text-[#1C1B18] leading-relaxed">{selectedLead.description}</p>
              </div>
            )}

            {/* Contacts & Verification */}
            <div className="bg-white rounded-xl border border-[#E6E4DD] p-4 space-y-3">
              <div className="flex items-center justify-between">
                <h3 className="text-xs font-semibold uppercase tracking-wider text-[#1C1B18]">
                  Contacts & Verification Ledger ({selectedLead.contacts.length})
                </h3>
                <button
                  type="button"
                  disabled={enrichingId === selectedLead.id}
                  onClick={() => void handleEnrichOne(selectedLead.id)}
                  className="px-3 py-1.5 rounded-lg bg-[#1C1B18] text-white text-[11px] font-medium hover:bg-[#33322D] disabled:opacity-40 inline-flex items-center gap-1.5"
                >
                  {enrichingId === selectedLead.id ? (
                    <Loader2 className="w-3 h-3 animate-spin" />
                  ) : (
                    <Sparkles className="w-3 h-3" />
                  )}
                  Enrich & Verify Site
                </button>
              </div>

              {selectedLead.contacts.length === 0 ? (
                <p className="text-xs text-[#5C605C]">
                  No public contacts extracted yet. Run site enrichment to inspect /contact, /about, and Schema.org JSON-LD.
                </p>
              ) : (
                <div className="space-y-2">
                  {selectedLead.contacts.map((contact) => {
                    const meta =
                      VERIFICATION_STYLE[contact.verification_status] ?? VERIFICATION_STYLE.unknown;
                    return (
                      <div
                        key={contact.id}
                        className="p-3 rounded-xl bg-[#FAF9F6] border border-[#E6E4DD] flex flex-col sm:flex-row sm:items-center justify-between gap-2"
                      >
                        <div>
                          <div className="flex flex-wrap items-center gap-2">
                            <span className="font-mono text-xs font-semibold text-[#1C1B18]">
                              {contact.value}
                            </span>
                            <span className="px-1.5 py-0.5 rounded text-[10px] bg-[#EDEEEA] text-[#5C605C]">
                              {contact.label}
                            </span>
                            <span className={`px-2 py-0.5 rounded-full text-[10px] font-mono ${meta.badge}`}>
                              {meta.label}
                            </span>
                          </div>
                          <div className="text-[11px] text-[#5C605C] mt-1 flex flex-wrap items-center gap-2.5">
                            <span>Provider: {contact.provider_name}</span>
                            {contact.contact_type === 'email' && (
                              <span>
                                MX: {contact.mx_valid === true ? 'Valid' : contact.mx_valid === false ? 'Invalid' : 'Unchecked'}
                              </span>
                            )}
                            {contact.verified_at && (
                              <span>Verified: {new Date(contact.verified_at).toLocaleString()}</span>
                            )}
                            {contact.source_url && (
                              <a
                                href={contact.source_url}
                                target="_blank"
                                rel="noreferrer"
                                className="underline text-[#1C1B18]"
                              >
                                Source
                              </a>
                            )}
                          </div>
                        </div>
                        {contact.contact_type === 'email' && (
                          <button
                            type="button"
                            disabled={verifyingContactId === contact.id}
                            onClick={() => void handleVerifyContact(contact)}
                            className="px-2.5 py-1 rounded-lg border border-[#E6E4DD] bg-white text-[11px] font-medium text-[#1C1B18] hover:bg-[#FAF9F6] shrink-0"
                          >
                            {verifyingContactId === contact.id ? 'Checking...' : 'Re-Verify'}
                          </button>
                        )}
                      </div>
                    );
                  })}
                </div>
              )}

              <p className="text-[11px] text-[#5C605C] bg-[#FAF9F6] rounded-lg p-2.5 border border-[#E6E4DD]">
                Verification policy: <strong>Syntax Checked</strong> and <strong>Domain / MX Checked</strong> verify format and mail server DNS only — never falsely claiming mailbox deliverability without provider confirmation or confirmed delivery.
              </p>
            </div>

            {/* Decision Makers */}
            {selectedLead.decision_makers.length > 0 && (
              <div className="bg-white rounded-xl border border-[#E6E4DD] p-4 space-y-2.5">
                <h3 className="text-xs font-semibold uppercase tracking-wider text-[#1C1B18]">
                  Decision Makers ({selectedLead.decision_makers.length})
                </h3>
                {selectedLead.decision_makers.map((dm) => (
                  <div
                    key={dm.id}
                    className="p-2.5 rounded-lg bg-[#FAF9F6] border border-[#E6E4DD] flex items-center justify-between text-xs"
                  >
                    <div className="flex items-center gap-2">
                      <UserCheck className="w-4 h-4 text-[#5C605C]" />
                      <div>
                        <span className="font-semibold text-[#1C1B18]">{dm.full_name}</span>
                        {dm.role_title && <span className="text-[#5C605C]"> · {dm.role_title}</span>}
                      </div>
                    </div>
                    <span className="px-2 py-0.5 rounded-full text-[10px] font-mono bg-[#EDEEEA] text-[#5C605C]">
                      {dm.verified_fact ? 'Observed Fact' : dm.confidence}
                    </span>
                  </div>
                ))}
              </div>
            )}

            {/* Score Breakdown */}
            {selectedLead.score && (
              <div className="bg-white rounded-xl border border-[#E6E4DD] p-4 space-y-3">
                <div className="flex items-center justify-between">
                  <div>
                    <h3 className="text-xs font-semibold uppercase tracking-wider text-[#1C1B18]">
                      Qualification Breakdown
                    </h3>
                    <p className="text-[11px] text-[#5C605C] mt-0.5">
                      {selectedLead.score.explanation}
                    </p>
                  </div>
                  <div className="text-right">
                    <div className="text-2xl font-bold font-mono text-[#1C1B18]">
                      {(selectedLead.score.overall_score ?? 0).toFixed(1)}
                    </div>
                    <div className="text-[10px] font-mono uppercase text-[#5C605C]">
                      {selectedLead.score.priority} priority
                    </div>
                  </div>
                </div>

                {selectedLead.score.potential_opportunity && (
                  <div className="p-2.5 rounded-lg bg-[#FAF9F6] border border-[#E6E4DD] text-xs text-[#1C1B18]">
                    <strong>Potential Opportunity:</strong> {selectedLead.score.potential_opportunity}
                  </div>
                )}

                <div className="space-y-2">
                  {(selectedLead.score.criteria_breakdown ?? []).map((item) => {
                    const earned = Number(item.earned_points ?? 0);
                    const weight = Number(item.weight ?? 0);
                    return (
                      <div key={item.criterion} className="text-xs border-b border-[#E6E4DD] pb-2 last:border-b-0">
                        <div className="flex items-center justify-between gap-2">
                          <span className="font-medium text-[#1C1B18]">
                            {item.label}{' '}
                            <span className="px-1.5 py-0.5 rounded bg-[#EDEEEA] text-[#5C605C] font-mono text-[10px]">
                              {item.status}
                            </span>
                          </span>
                          <span className="font-mono font-semibold text-[#1C1B18] shrink-0">
                            +{earned.toFixed(1)} / {weight.toFixed(1)}
                          </span>
                        </div>
                        <p className="text-[11px] text-[#5C605C] mt-0.5">{item.reason}</p>
                      </div>
                    );
                  })}
                </div>
              </div>
            )}

            {/* CRM Stage, Tags, Notes, Reminders & DPDP Erasure */}
            <div className="bg-white rounded-xl border border-[#E6E4DD] p-4 space-y-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h3 className="text-xs font-semibold uppercase tracking-wider text-[#1C1B18]">
                  CRM Pipeline, Notes &amp; Follow-Ups
                </h3>
                <button
                  type="button"
                  onClick={() => void handleEraseLead(selectedLead.id)}
                  className="px-2.5 py-1.5 rounded-lg border border-[#EF4444]/40 bg-[#FEF2F2] text-[10px] font-mono text-[#991B1B] inline-flex items-center gap-1 whitespace-nowrap shrink-0"
                  title="India DPDP Act Right to Erasure"
                >
                  <Trash2 className="w-3 h-3 shrink-0" />
                  Erase PII (DPDP)
                </button>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-xs">
                <div>
                  <label className="block text-[10px] font-mono uppercase text-[#5C605C] mb-1">
                    Pipeline Stage (10 Stages)
                  </label>
                  <select
                    value={selectedLead.pipeline_stage}
                    onChange={(e) =>
                      void handleCrmUpdate(selectedLead.id, { pipeline_stage: e.target.value })
                    }
                    className="w-full h-8 px-2.5 rounded-lg bg-[#FAF9F6] border border-[#E6E4DD] text-xs font-medium"
                  >
                    {CRM_STAGES.map((st) => (
                      <option key={st.id} value={st.id}>
                        {st.label}
                      </option>
                    ))}
                  </select>
                </div>

                <div>
                  <label className="block text-[10px] font-mono uppercase text-[#5C605C] mb-1">
                    Assigned Owner
                  </label>
                  <select
                    value={selectedLead.assigned_to_user_id ?? ''}
                    onChange={(e) =>
                      void handleCrmUpdate(selectedLead.id, {
                        assigned_to_user_id: e.target.value || null,
                      })
                    }
                    className="w-full h-8 px-2.5 rounded-lg bg-[#FAF9F6] border border-[#E6E4DD] text-xs font-medium"
                  >
                    <option value="">Unassigned</option>
                    {members.map((m) => (
                      <option key={m.user_id} value={m.user_id}>
                        {m.full_name} ({m.role})
                      </option>
                    ))}
                  </select>
                </div>

                <div className="sm:col-span-2">
                  <label className="block text-[10px] font-mono uppercase text-[#5C605C] mb-1">
                    Tags (comma-separated)
                  </label>
                  <div className="flex gap-1.5">
                    <input
                      type="text"
                      value={tagsDraft}
                      onChange={(e) => setTagsDraft(e.target.value)}
                      placeholder="vip, enterprise..."
                      className="flex-1 min-w-0 h-8 px-2.5 rounded-lg bg-[#FAF9F6] border border-[#E6E4DD] text-xs"
                    />
                    <button
                      type="button"
                      onClick={() =>
                        void handleCrmUpdate(selectedLead.id, {
                          tags: tagsDraft
                            .split(',')
                            .map((s) => s.trim())
                            .filter(Boolean),
                        })
                      }
                      className="h-8 px-2.5 rounded-lg bg-[#1C1B18] text-white text-[11px] inline-flex items-center gap-1"
                    >
                      <Tag className="w-3 h-3" />
                      Save
                    </button>
                  </div>
                </div>
              </div>

              {/* Activity Timeline & Notes */}
              <div className="space-y-2 pt-2 border-t border-[#E6E4DD]">
                <form onSubmit={handleAddNote} className="flex flex-wrap gap-1.5">
                  <select
                    value={noteType}
                    onChange={(e) => setNoteType(e.target.value)}
                    className="h-8 px-2 rounded-lg bg-[#FAF9F6] border border-[#E6E4DD] text-[11px]"
                  >
                    <option value="note">Note</option>
                    <option value="call">Call</option>
                    <option value="email">Manual Email</option>
                    <option value="meeting">Meeting</option>
                  </select>
                  <input
                    type="text"
                    value={noteDraft}
                    onChange={(e) => setNoteDraft(e.target.value)}
                    placeholder="Log communication or internal note..."
                    className="flex-1 min-w-[160px] h-8 px-2.5 rounded-lg bg-[#FAF9F6] border border-[#E6E4DD] text-xs"
                  />
                  <button
                    type="submit"
                    disabled={!noteDraft.trim()}
                    className="h-8 px-3 rounded-lg bg-[#1C1B18] text-white text-[11px] inline-flex items-center gap-1 disabled:opacity-40"
                  >
                    <MessageSquarePlus className="w-3 h-3" />
                    Add
                  </button>
                </form>

                {crmNotes.length > 0 && (
                  <div className="space-y-1.5 max-h-36 overflow-y-auto">
                    {crmNotes.map((n) => (
                      <div key={n.id} className="p-2 rounded-lg bg-[#FAF9F6] border border-[#E6E4DD] text-[11px]">
                        <div className="flex items-center justify-between text-[#5C605C] font-mono text-[10px]">
                          <span>{n.note_type}</span>
                          <span>{new Date(n.created_at).toLocaleString()}</span>
                        </div>
                        <p className="text-[#1C1B18] mt-0.5">{n.content}</p>
                      </div>
                    ))}
                  </div>
                )}
              </div>

              {/* Follow-up Reminders */}
              <div className="space-y-2 pt-2 border-t border-[#E6E4DD]">
                <form onSubmit={handleAddReminder} className="flex flex-wrap gap-1.5">
                  <input
                    type="text"
                    value={remTitle}
                    onChange={(e) => setRemTitle(e.target.value)}
                    placeholder="Reminder (e.g., Follow up on proposal)..."
                    className="flex-1 min-w-[160px] h-8 px-2.5 rounded-lg bg-[#FAF9F6] border border-[#E6E4DD] text-xs"
                  />
                  <input
                    type="datetime-local"
                    value={remDue}
                    onChange={(e) => setRemDue(e.target.value)}
                    className="h-8 px-2 rounded-lg bg-[#FAF9F6] border border-[#E6E4DD] text-[11px] font-mono"
                  />
                  <button
                    type="submit"
                    disabled={!remTitle.trim() || !remDue}
                    className="h-8 px-3 rounded-lg border border-[#E6E4DD] bg-[#FAF9F6] text-[11px] font-medium text-[#1C1B18] inline-flex items-center gap-1 disabled:opacity-40"
                  >
                    <BellRing className="w-3 h-3" />
                    Remind
                  </button>
                </form>

                {crmReminders.length > 0 && (
                  <div className="space-y-1">
                    {crmReminders.map((r) => (
                      <label
                        key={r.id}
                        className="flex items-center justify-between p-2 rounded-lg bg-[#FAF9F6] border border-[#E6E4DD] text-[11px] cursor-pointer"
                      >
                        <span className={`flex items-center gap-2 ${r.is_completed ? 'line-through text-[#5C605C]' : 'text-[#1C1B18]'}`}>
                          <input
                            type="checkbox"
                            checked={r.is_completed}
                            onChange={() => void handleToggleReminder(r)}
                          />
                          {r.title}
                        </span>
                        <span className="font-mono text-[10px] text-[#5C605C]">
                          {new Date(r.due_at).toLocaleDateString()}
                        </span>
                      </label>
                    ))}
                  </div>
                )}
              </div>
            </div>

            {/* Evidence Records */}
            {selectedLead.evidence_records.length > 0 && (
              <div className="bg-white rounded-xl border border-[#E6E4DD] p-4 space-y-2">
                <h3 className="text-xs font-semibold uppercase tracking-wider text-[#1C1B18]">
                  Evidence & Source Trail ({selectedLead.evidence_records.length})
                </h3>
                <div className="space-y-2">
                  {selectedLead.evidence_records.map((ev) => (
                    <div key={ev.id} className="p-2.5 rounded-lg bg-[#FAF9F6] border border-[#E6E4DD] text-[11px]">
                      <div className="flex items-center justify-between text-[#5C605C] font-mono mb-1">
                        <span>{ev.fact_type} · {ev.fact_classification}</span>
                        <span>{new Date(ev.observed_at).toLocaleDateString()}</span>
                      </div>
                      <p className="text-[#1C1B18]">{ev.snippet}</p>
                      {ev.source_url && (
                        <a
                          href={ev.source_url}
                          target="_blank"
                          rel="noreferrer"
                          className="text-[#5C605C] underline mt-1 inline-block"
                        >
                          {ev.source_url}
                        </a>
                      )}
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>
        </div>
      )}

      {/* Configurable 8-Weight Scoring Modal */}
      {weightsModalOpen && (
        <div className="fixed inset-0 z-50 bg-black/40 flex items-center justify-center p-4">
          <div className="w-full max-w-xl bg-white rounded-2xl border border-[#E6E4DD] shadow-xl overflow-hidden">
            <div className="px-6 py-4 border-b border-[#E6E4DD] flex items-center justify-between">
              <div>
                <h3 className="text-base font-semibold text-[#1C1B18]">
                  Configure 0–100 Lead Scoring Weights
                </h3>
                <p className="text-xs text-[#5C605C]">
                  Weights normalize automatically (current total: <span className="font-mono font-semibold text-[#1C1B18]">{weightSum}</span>). Missing attributes strictly score 0.
                </p>
              </div>
              <button
                type="button"
                onClick={() => setWeightsModalOpen(false)}
                className="p-1.5 rounded-lg text-[#5C605C] hover:text-[#1C1B18]"
              >
                <X className="w-4 h-4" />
              </button>
            </div>

            <div className="p-6 space-y-3.5 max-h-[65vh] overflow-y-auto">
              {WEIGHT_LABELS.map((item) => (
                <div key={item.key} className="space-y-1">
                  <div className="flex items-center justify-between text-xs">
                    <div>
                      <span className="font-medium text-[#1C1B18]">{item.label}</span>
                      <p className="text-[11px] text-[#5C605C]">{item.hint}</p>
                    </div>
                    <span className="font-mono font-semibold text-[#1C1B18] w-10 text-right">
                      {weightsDraft[item.key]}
                    </span>
                  </div>
                  <input
                    type="range"
                    min={0}
                    max={50}
                    value={weightsDraft[item.key]}
                    onChange={(e) =>
                      setWeightsDraft((prev) => ({
                        ...prev,
                        [item.key]: Number(e.target.value),
                      }))
                    }
                    className="w-full accent-[#1C1B18]"
                  />
                </div>
              ))}
            </div>

            <div className="px-6 py-4 border-t border-[#E6E4DD] bg-[#FAF9F6] flex flex-wrap items-center justify-between gap-2">
              <button
                type="button"
                onClick={() => setWeightsDraft(DEFAULT_WEIGHTS)}
                className="text-xs font-medium text-[#5C605C] hover:text-[#1C1B18] underline"
              >
                Reset to Defaults
              </button>
              <div className="flex items-center gap-2">
                <button
                  type="button"
                  disabled={savingWeights || weightSum <= 0}
                  onClick={() => void handleSaveWeights(false)}
                  className="h-9 px-3.5 rounded-lg border border-[#E6E4DD] bg-white text-xs font-medium text-[#1C1B18] hover:bg-[#FAF9F6] disabled:opacity-40"
                >
                  Save Only
                </button>
                <button
                  type="button"
                  disabled={savingWeights || weightSum <= 0}
                  onClick={() => void handleSaveWeights(true)}
                  className="h-9 px-4 rounded-lg bg-[#1C1B18] text-white text-xs font-medium hover:bg-[#33322D] disabled:opacity-40 inline-flex items-center gap-1.5"
                >
                  {savingWeights && <Loader2 className="w-3.5 h-3.5 animate-spin" />}
                  Save & Recalculate All Scores
                </button>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
