import React, { useCallback, useEffect, useMemo, useState } from 'react';
import {
  AlertTriangle,
  Ban,
  CheckCircle2,
  KeyRound,
  Loader2,
  Lock,
  Mail,
  Pause,
  Play,
  Plus,
  RefreshCw,
  Send,
  ShieldCheck,
  Trash2,
} from 'lucide-react';
import { api, ApiError } from '../api/client';
import type {
  Campaign,
  IntegrationConfig,
  Lead,
  NavSection,
  Project,
  SuppressionEntry,
} from '../types/api';

interface CampaignsViewProps {
  activeProject: Project | null;
  onNavigate: (section: NavSection) => void;
  onCampaignsUpdated: () => Promise<void>;
}

const CAMPAIGN_STATUS_BADGE: Record<string, string> = {
  draft: 'bg-[#F4F4F0] text-[#5C605C]',
  pending_approval: 'bg-[#FFFBEB] text-[#92400E]',
  scheduled: 'bg-[#EEF2FF] text-[#3730A3]',
  running: 'bg-[#ECFDF5] text-[#065F46]',
  paused: 'bg-[#FEF3C7] text-[#92400E]',
  completed: 'bg-[#D1FAE5] text-[#065F46]',
  failed: 'bg-[#FEF2F2] text-[#991B1B]',
};

export const CampaignsView: React.FC<CampaignsViewProps> = ({
  activeProject,
  onNavigate,
  onCampaignsUpdated,
}) => {
  const [campaigns, setCampaigns] = useState<Campaign[]>([]);
  const [leads, setLeads] = useState<Lead[]>([]);
  const [integrations, setIntegrations] = useState<IntegrationConfig[]>([]);
  const [suppression, setSuppression] = useState<SuppressionEntry[]>([]);

  const [loading, setLoading] = useState(false);
  const [busyId, setBusyId] = useState<string | null>(null);
  const [creating, setCreating] = useState(false);
  const [expandedId, setExpandedId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  // Builder state
  const [name, setName] = useState('');
  const [channel, setChannel] = useState<'email' | 'manual'>('email');
  const [provider, setProvider] = useState<'manual' | 'gmail_oauth' | 'outlook_oauth' | 'smtp'>('manual');
  const [fromName, setFromName] = useState('');
  const [fromEmail, setFromEmail] = useState('');
  const [postalAddress, setPostalAddress] = useState('');
  const [dailyLimit, setDailyLimit] = useState(50);
  const [hourlyLimit, setHourlyLimit] = useState(15);
  const [includeFollowUp, setIncludeFollowUp] = useState(false);
  const [followUpDelayDays, setFollowUpDelayDays] = useState(3);
  const [followUpSubject, setFollowUpSubject] = useState('');
  const [followUpBody, setFollowUpBody] = useState('');

  // Suppression quick add
  const [supEmail, setSupEmail] = useState('');
  const [supReason, setSupReason] = useState<'manual' | 'unsubscribe' | 'bounce' | 'complaint'>('manual');

  const loadData = useCallback(async () => {
    if (!activeProject) return;
    setLoading(true);
    setError(null);
    try {
      const [camps, leadRes, ints, supList] = await Promise.all([
        api.listCampaigns(activeProject.id),
        api.listLeads(activeProject.id, { limit: 100, offset: 0 }),
        api.listIntegrations(activeProject.id),
        api.listSuppression(activeProject.id),
      ]);
      setCampaigns(camps);
      setLeads(leadRes.items);
      setIntegrations(ints);
      setSuppression(supList);
      if (camps.length > 0 && !expandedId) {
        setExpandedId(camps[0].id);
      }
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Failed to load outreach campaigns');
    } finally {
      setLoading(false);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [activeProject]);

  useEffect(() => {
    setFromName(activeProject?.name ?? '');
    void loadData();
  }, [activeProject?.id, loadData]);

  const emailReadyProviders = useMemo(() => {
    const s = new Set<string>(['manual']);
    integrations.forEach((i) => {
      if (i.category === 'email' && i.is_active && i.has_api_key) {
        s.add(i.provider);
      }
    });
    return s;
  }, [integrations]);

  const handleCreateCampaign = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!activeProject || !name.trim()) return;
    setCreating(true);
    setError(null);
    setNotice(null);
    try {
      const created = await api.createCampaign(activeProject.id, {
        name: name.trim(),
        channel,
        delivery_provider: provider,
        from_name: fromName.trim() || activeProject.name,
        from_email: fromEmail.trim() || undefined,
        physical_postal_address: postalAddress.trim(),
        daily_send_limit: dailyLimit,
        hourly_send_limit: hourlyLimit,
        use_approved_pitches: true,
        follow_up_delay_days: includeFollowUp ? followUpDelayDays : undefined,
        follow_up_subject: includeFollowUp && followUpSubject.trim() ? followUpSubject.trim() : undefined,
        follow_up_body: includeFollowUp && followUpBody.trim() ? followUpBody.trim() : undefined,
      });
      setCampaigns((prev) => [created, ...prev]);
      setExpandedId(created.id);
      setName('');
      setNotice(
        `Created campaign '${created.name}' with ${created.messages.length} recipient preview(s). Approve before execution.`,
      );
      await onCampaignsUpdated();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Campaign creation failed');
    } finally {
      setCreating(false);
    }
  };

  const handleCampaignAction = async (
    camp: Campaign,
    action: 'request-approval' | 'approve' | 'execute' | 'pause',
  ) => {
    if (!activeProject) return;
    setBusyId(camp.id);
    setError(null);
    setNotice(null);
    try {
      if (action === 'request-approval') {
        const up = await api.requestCampaignApproval(activeProject.id, camp.id);
        setCampaigns((prev) => prev.map((c) => (c.id === up.id ? up : c)));
        setNotice('Submitted campaign for approval review.');
      } else if (action === 'approve') {
        const up = await api.approveCampaign(activeProject.id, camp.id);
        setCampaigns((prev) => prev.map((c) => (c.id === up.id ? up : c)));
        setNotice(`Approved & locked campaign hash (${up.approval_content_hash?.slice(0, 10)}...).`);
      } else if (action === 'pause') {
        const up = await api.pauseCampaign(activeProject.id, camp.id);
        setCampaigns((prev) => prev.map((c) => (c.id === up.id ? up : c)));
        setNotice('Campaign paused.');
      } else {
        const res = await api.executeCampaign(activeProject.id, camp.id);
        await loadData();
        setNotice(
          `Executed campaign: ${res.sent_count} sent, ${res.skipped_suppressed} suppressed, ${res.failed_count} failed.${
            res.warnings.length > 0 ? ` ${res.warnings[0]}` : ''
          }`,
        );
      }
      await onCampaignsUpdated();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Campaign action failed');
    } finally {
      setBusyId(null);
    }
  };

  const handleMarkMessage = async (msgId: string, nextStatus: string) => {
    if (!activeProject) return;
    setError(null);
    try {
      const updated = await api.markCampaignMessageStatus(activeProject.id, msgId, nextStatus);
      setCampaigns((prev) => prev.map((c) => (c.id === updated.id ? updated : c)));
      setNotice(`Logged message status as '${nextStatus}'.`);
      await onCampaignsUpdated();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Status update failed');
    }
  };

  const handleAddSuppression = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!activeProject || !supEmail.trim()) return;
    setError(null);
    try {
      const added = await api.addSuppression(activeProject.id, {
        email: supEmail.trim(),
        reason: supReason,
        scope: 'project',
      });
      setSuppression((prev) => [added, ...prev.filter((s) => s.id !== added.id)]);
      setSupEmail('');
      setNotice(`Suppressed ${added.email} from future campaign outreach.`);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Failed to add suppression entry');
    }
  };

  const handleDeleteSuppression = async (id: string) => {
    if (!activeProject) return;
    await api.deleteSuppression(activeProject.id, id);
    setSuppression((prev) => prev.filter((s) => s.id !== id));
  };

  if (!activeProject) {
    return (
      <div className="bg-white rounded-2xl border border-[#E6E4DD] p-8 text-center">
        <Send className="w-8 h-8 text-[#5C605C] mx-auto mb-3" />
        <h2 className="text-base font-semibold text-[#1C1B18]">No Active Project Selected</h2>
        <button
          onClick={() => onNavigate('projects')}
          className="mt-4 px-4 py-2 rounded-lg bg-[#1C1B18] text-white text-xs font-medium"
        >
          Go to Projects
        </button>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <p className="text-[11px] font-mono uppercase tracking-wider text-[#5C605C]">
            Phase 5 &middot; Approval-Gated Multi-Channel Outreach
          </p>
          <h1 className="text-2xl font-bold tracking-tight text-[#1C1B18]">
            Outreach Campaigns &amp; Compliance
          </h1>
          <p className="text-xs text-[#5C605C] mt-1">
            Official Gmail OAuth2, Microsoft Outlook Graph, Encrypted SMTP, or Manual outreach with SHA-256 content-hash approval locks and one-click unsubscribe suppression.
          </p>
        </div>

        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => onNavigate('integrations')}
            className="h-9 px-3 rounded-lg border border-[#E6E4DD] bg-white text-xs font-medium text-[#1C1B18] hover:bg-[#FAF9F6] inline-flex items-center gap-1.5"
          >
            <KeyRound className="w-3.5 h-3.5" />
            Configure Gmail / Outlook / SMTP
          </button>
          <button
            type="button"
            onClick={() => void loadData()}
            className="h-9 px-3 rounded-lg border border-[#E6E4DD] bg-white text-xs font-medium text-[#1C1B18] hover:bg-[#FAF9F6] inline-flex items-center gap-1.5"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${loading ? 'animate-spin' : ''}`} />
            Refresh
          </button>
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

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
        {/* Campaign Builder */}
        <form
          onSubmit={handleCreateCampaign}
          className="lg:col-span-5 bg-white rounded-2xl border border-[#E6E4DD] p-5 space-y-3.5"
        >
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-semibold text-[#1C1B18]">New Outreach Campaign</h2>
            <span className="text-[11px] font-mono text-[#5C605C]">
              {leads.length} lead(s) in workspace
            </span>
          </div>

          <div>
            <label className="block text-[11px] font-mono uppercase text-[#5C605C] mb-1">
              Campaign Name *
            </label>
            <input
              type="text"
              required
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder="e.g., Q4 Austin SaaS Founders"
              className="w-full h-9 px-3 rounded-lg bg-[#FAF9F6] border border-[#E6E4DD] text-xs text-[#1C1B18]"
            />
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div>
              <label className="block text-[11px] font-mono uppercase text-[#5C605C] mb-1">
                Channel
              </label>
              <select
                value={channel}
                onChange={(e) => setChannel(e.target.value as 'email' | 'manual')}
                className="w-full h-9 px-2.5 rounded-lg bg-[#FAF9F6] border border-[#E6E4DD] text-xs text-[#1C1B18]"
              >
                <option value="email">Email Sequence</option>
                <option value="manual">Manual Copy / LinkedIn</option>
              </select>
            </div>
            <div>
              <label className="block text-[11px] font-mono uppercase text-[#5C605C] mb-1">
                Delivery Adapter
              </label>
              <select
                value={provider}
                onChange={(e) => setProvider(e.target.value as typeof provider)}
                className="w-full h-9 px-2.5 rounded-lg bg-[#FAF9F6] border border-[#E6E4DD] text-xs text-[#1C1B18]"
              >
                <option value="manual">Manual / Log Send (Ready)</option>
                <option value="gmail_oauth">
                  Gmail OAuth2 {emailReadyProviders.has('gmail_oauth') ? '(Ready)' : '(Needs Key)'}
                </option>
                <option value="outlook_oauth">
                  Outlook Graph {emailReadyProviders.has('outlook_oauth') ? '(Ready)' : '(Needs Key)'}
                </option>
                <option value="smtp">
                  SMTP {emailReadyProviders.has('smtp') ? '(Ready)' : '(Needs Key)'}
                </option>
              </select>
            </div>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div>
              <label className="block text-[11px] font-mono uppercase text-[#5C605C] mb-1">
                From Name
              </label>
              <input
                type="text"
                value={fromName}
                onChange={(e) => setFromName(e.target.value)}
                className="w-full h-9 px-3 rounded-lg bg-[#FAF9F6] border border-[#E6E4DD] text-xs text-[#1C1B18]"
              />
            </div>
            <div>
              <label className="block text-[11px] font-mono uppercase text-[#5C605C] mb-1">
                From Email
              </label>
              <input
                type="email"
                value={fromEmail}
                onChange={(e) => setFromEmail(e.target.value)}
                placeholder="you@yourdomain.com"
                className="w-full h-9 px-3 rounded-lg bg-[#FAF9F6] border border-[#E6E4DD] text-xs text-[#1C1B18]"
              />
            </div>
          </div>

          <div>
            <label className="block text-[11px] font-mono uppercase text-[#5C605C] mb-1">
              Physical Postal Address (Required to Approve Email)
            </label>
            <input
              type="text"
              value={postalAddress}
              onChange={(e) => setPostalAddress(e.target.value)}
              placeholder="e.g., 100 Congress Ave, Suite 400, Austin, TX 78701"
              className="w-full h-9 px-3 rounded-lg bg-[#FAF9F6] border border-[#E6E4DD] text-xs text-[#1C1B18]"
            />
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div>
              <label className="block text-[11px] font-mono uppercase text-[#5C605C] mb-1">
                Daily Send Limit
              </label>
              <input
                type="number"
                min={1}
                max={500}
                value={dailyLimit}
                onChange={(e) => setDailyLimit(Number(e.target.value) || 50)}
                className="w-full h-9 px-3 rounded-lg bg-[#FAF9F6] border border-[#E6E4DD] text-xs font-mono"
              />
            </div>
            <div>
              <label className="block text-[11px] font-mono uppercase text-[#5C605C] mb-1">
                Hourly Send Limit
              </label>
              <input
                type="number"
                min={1}
                max={100}
                value={hourlyLimit}
                onChange={(e) => setHourlyLimit(Number(e.target.value) || 15)}
                className="w-full h-9 px-3 rounded-lg bg-[#FAF9F6] border border-[#E6E4DD] text-xs font-mono"
              />
            </div>
          </div>

          <div className="pt-1 border-t border-[#E6E4DD] space-y-2.5">
            <label className="flex items-center gap-2 text-xs text-[#1C1B18] cursor-pointer">
              <input
                type="checkbox"
                checked={includeFollowUp}
                onChange={(e) => setIncludeFollowUp(e.target.checked)}
              />
              <span className="font-medium">Add Step 2 Automated Follow-Up Sequence</span>
            </label>

            {includeFollowUp && (
              <div className="p-3 rounded-xl bg-[#FAF9F6] border border-[#E6E4DD] space-y-2.5">
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
                  <div>
                    <label className="block text-[10px] font-mono uppercase text-[#5C605C] mb-1">
                      Delay After Step 1 (Days)
                    </label>
                    <input
                      type="number"
                      min={1}
                      max={30}
                      value={followUpDelayDays}
                      onChange={(e) => setFollowUpDelayDays(Math.max(1, Number(e.target.value) || 3))}
                      className="w-full h-8 px-2.5 rounded-lg bg-white border border-[#E6E4DD] text-xs font-mono"
                    />
                  </div>
                  <div>
                    <label className="block text-[10px] font-mono uppercase text-[#5C605C] mb-1">
                      Follow-Up Subject (Optional)
                    </label>
                    <input
                      type="text"
                      value={followUpSubject}
                      onChange={(e) => setFollowUpSubject(e.target.value)}
                      placeholder="Re: {{company_name}}"
                      className="w-full h-8 px-2.5 rounded-lg bg-white border border-[#E6E4DD] text-xs"
                    />
                  </div>
                </div>
                <div>
                  <label className="block text-[10px] font-mono uppercase text-[#5C605C] mb-1">
                    Follow-Up Message Body (Auto-skipped on reply)
                  </label>
                  <textarea
                    rows={2}
                    value={followUpBody}
                    onChange={(e) => setFollowUpBody(e.target.value)}
                    placeholder="Following up briefly on my earlier note regarding {{company_name}}..."
                    className="w-full p-2.5 rounded-lg bg-white border border-[#E6E4DD] text-xs"
                  />
                </div>
              </div>
            )}
          </div>

          <button
            type="submit"
            disabled={creating || !name.trim() || leads.length === 0}
            className="w-full h-10 rounded-xl bg-[#1C1B18] text-white text-xs font-semibold hover:bg-[#33322D] disabled:opacity-40 inline-flex items-center justify-center gap-2"
          >
            {creating ? <Loader2 className="w-4 h-4 animate-spin" /> : <Plus className="w-4 h-4" />}
            Build Campaign Previews
          </button>
        </form>

        {/* Suppression List Panel */}
        <div className="lg:col-span-7 bg-white rounded-2xl border border-[#E6E4DD] p-5 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <Ban className="w-4 h-4 text-[#991B1B] shrink-0" />
              <h2 className="text-sm font-semibold text-[#1C1B18]">
                Suppression &amp; Unsubscribe Guard ({suppression.length})
              </h2>
            </div>
            <span className="text-[11px] font-mono text-[#5C605C]">
              Auto-enforced on every send
            </span>
          </div>

          <form onSubmit={handleAddSuppression} className="flex flex-wrap items-center gap-2">
            <input
              type="email"
              value={supEmail}
              onChange={(e) => setSupEmail(e.target.value)}
              placeholder="do-not-email@domain.com"
              className="flex-1 min-w-[160px] h-9 px-3 rounded-lg bg-[#FAF9F6] border border-[#E6E4DD] text-xs"
            />
            <select
              value={supReason}
              onChange={(e) => setSupReason(e.target.value as typeof supReason)}
              className="h-9 px-2.5 rounded-lg bg-[#FAF9F6] border border-[#E6E4DD] text-xs"
            >
              <option value="manual">Manual Opt-Out</option>
              <option value="unsubscribe">Unsubscribed</option>
              <option value="bounce">Hard Bounce</option>
              <option value="complaint">Complaint</option>
            </select>
            <button
              type="submit"
              disabled={!supEmail.trim()}
              className="min-h-9 py-2 px-3.5 rounded-lg bg-[#1C1B18] text-white text-xs font-medium disabled:opacity-40 whitespace-nowrap shrink-0"
            >
              Suppress
            </button>
          </form>

          {suppression.length === 0 ? (
            <p className="text-xs text-[#5C605C] py-6 text-center">
              No suppressed addresses yet. Signed unsubscribe clicks and bounced deliveries automatically populate here.
            </p>
          ) : (
            <div className="divide-y divide-[#E6E4DD] max-h-56 overflow-y-auto border border-[#E6E4DD] rounded-xl">
              {suppression.map((entry) => (
                <div key={entry.id} className="px-3.5 py-2 flex items-center justify-between text-xs">
                  <div className="flex items-center gap-2">
                    <span className="font-mono text-[#1C1B18]">{entry.email}</span>
                    <span className="px-2 py-0.5 rounded-full text-[10px] font-mono bg-[#FEF2F2] text-[#991B1B]">
                      {entry.reason}
                    </span>
                    <span className="text-[11px] text-[#5C605C]">{entry.source}</span>
                  </div>
                  {entry.project_id && (
                    <button
                      type="button"
                      onClick={() => void handleDeleteSuppression(entry.id)}
                      className="p-1 text-[#5C605C] hover:text-[#991B1B]"
                      title="Remove from suppression list"
                    >
                      <Trash2 className="w-3.5 h-3.5" />
                    </button>
                  )}
                </div>
              ))}
            </div>
          )}
        </div>
      </div>

      {/* Campaigns List & Rendered Per-Lead Preview / Execution */}
      <div className="space-y-4">
        {campaigns.length === 0 ? (
          <div className="bg-white rounded-2xl border border-[#E6E4DD] p-8 text-center text-xs text-[#5C605C]">
            No campaigns created for this workspace yet.
          </div>
        ) : (
          campaigns.map((camp) => {
            const expanded = expandedId === camp.id;
            const sentCount = camp.messages.filter((m) =>
              ['sent', 'delivered', 'replied', 'bounced'].includes(m.status),
            ).length;
            const repliedCount = camp.messages.filter((m) => m.status === 'replied').length;

            return (
              <div
                key={camp.id}
                className="bg-white rounded-2xl border border-[#E6E4DD] overflow-hidden"
              >
                <div className="p-5 flex flex-col lg:flex-row lg:items-center justify-between gap-4">
                  <div className="space-y-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <h3 className="text-sm font-bold text-[#1C1B18]">{camp.name}</h3>
                      <span
                        className={`px-2 py-0.5 rounded-full text-[10px] font-mono uppercase ${
                          CAMPAIGN_STATUS_BADGE[camp.status] ?? CAMPAIGN_STATUS_BADGE.draft
                        }`}
                      >
                        {camp.status.replace(/_/g, ' ')}
                      </span>
                      <span className="px-2 py-0.5 rounded bg-[#EDEEEA] text-[10px] font-mono">
                        {camp.delivery_provider}
                      </span>
                      {camp.approval_content_hash && (
                        <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[10px] font-mono bg-[#ECFDF5] text-[#065F46]">
                          <Lock className="w-2.5 h-2.5" />
                          Hash Locked
                        </span>
                      )}
                    </div>
                    <p className="text-[11px] text-[#5C605C]">
                      {camp.messages.length} recipient(s) · {sentCount} sent · {repliedCount} replied · Cap{' '}
                      {camp.hourly_send_limit}/hr, {camp.daily_send_limit}/day
                    </p>
                  </div>

                  <div className="flex flex-wrap items-center gap-2">
                    {camp.status === 'draft' && (
                      <button
                        type="button"
                        disabled={busyId === camp.id}
                        onClick={() => void handleCampaignAction(camp, 'request-approval')}
                        className="h-8 px-3 rounded-lg border border-[#E6E4DD] bg-white text-xs font-medium text-[#1C1B18]"
                      >
                        Submit Review
                      </button>
                    )}
                    {['draft', 'pending_approval'].includes(camp.status) && (
                      <button
                        type="button"
                        disabled={busyId === camp.id}
                        onClick={() => void handleCampaignAction(camp, 'approve')}
                        className="h-8 px-3 rounded-lg border border-[#10B981] bg-[#ECFDF5] text-xs font-semibold text-[#065F46] inline-flex items-center gap-1"
                      >
                        <ShieldCheck className="w-3.5 h-3.5" />
                        Approve &amp; Lock
                      </button>
                    )}
                    {['scheduled', 'running'].includes(camp.status) && (
                      <button
                        type="button"
                        disabled={busyId === camp.id}
                        onClick={() => void handleCampaignAction(camp, 'execute')}
                        className="h-8 px-3.5 rounded-lg bg-[#1C1B18] text-white text-xs font-semibold inline-flex items-center gap-1.5"
                      >
                        {busyId === camp.id ? (
                          <Loader2 className="w-3.5 h-3.5 animate-spin" />
                        ) : (
                          <Play className="w-3.5 h-3.5" />
                        )}
                        Execute Send
                      </button>
                    )}
                    {camp.status === 'running' && (
                      <button
                        type="button"
                        onClick={() => void handleCampaignAction(camp, 'pause')}
                        className="h-8 px-3 rounded-lg border border-[#E6E4DD] text-xs inline-flex items-center gap-1"
                      >
                        <Pause className="w-3.5 h-3.5" />
                        Pause
                      </button>
                    )}
                    <button
                      type="button"
                      onClick={() => setExpandedId(expanded ? null : camp.id)}
                      className="h-8 px-3 rounded-lg border border-[#E6E4DD] bg-[#FAF9F6] text-xs font-medium text-[#1C1B18]"
                    >
                      {expanded ? 'Hide Previews' : `Messages (${camp.messages.length})`}
                    </button>
                  </div>
                </div>

                {expanded && (
                  <div className="border-t border-[#E6E4DD] bg-[#FAF9F6] p-4 space-y-2.5">
                    {camp.messages.length === 0 ? (
                      <p className="text-xs text-[#5C605C]">
                        No eligible recipient emails matched when this campaign was created.
                      </p>
                    ) : (
                      camp.messages.map((m) => (
                        <div
                          key={m.id}
                          className="bg-white rounded-xl border border-[#E6E4DD] p-3.5 space-y-2 text-xs"
                        >
                          <div className="flex flex-wrap items-center justify-between gap-2">
                            <div className="flex flex-wrap items-center gap-2">
                              <Mail className="w-3.5 h-3.5 text-[#5C605C]" />
                              <span className="px-1.5 py-0.5 rounded bg-[#FAF9F6] border border-[#E6E4DD] text-[10px] font-mono text-[#5C605C]">
                                Step {m.step_number}
                              </span>
                              <span className="font-mono font-semibold text-[#1C1B18]">
                                {m.recipient_email || 'Manual Contact'}
                              </span>
                              <span className="px-2 py-0.5 rounded-full text-[10px] font-mono bg-[#EDEEEA] text-[#1C1B18]">
                                {m.status}
                              </span>
                              {m.scheduled_for && (
                                <span className="text-[10px] font-mono text-[#5C605C]">
                                  Due {new Date(m.scheduled_for).toLocaleDateString()}
                                </span>
                              )}
                            </div>

                            <div className="flex flex-wrap items-center gap-1.5">
                              {['replied', 'bounced', 'meeting_scheduled', 'converted'].map((st) => (
                                <button
                                  key={st}
                                  type="button"
                                  onClick={() => void handleMarkMessage(m.id, st)}
                                  className="px-2 py-0.5 rounded border border-[#E6E4DD] bg-[#FAF9F6] text-[10px] font-mono hover:border-[#1C1B18]"
                                >
                                  Mark {st.replace(/_/g, ' ')}
                                </button>
                              ))}
                            </div>
                          </div>
                          <p className="font-semibold text-[#1C1B18]">Subject: {m.subject_line}</p>
                          <pre className="whitespace-pre-wrap font-sans text-[11px] text-[#5C605C] bg-[#FAF9F6] p-2.5 rounded-lg border border-[#E6E4DD]">
                            {m.body_rendered}
                          </pre>
                        </div>
                      ))
                    )}
                  </div>
                )}
              </div>
            );
          })
        )}
      </div>
    </div>
  );
};
