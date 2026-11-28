import React, { useCallback, useEffect, useState } from 'react';
import {
  AlertTriangle,
  BarChart3,
  CheckCircle2,
  Download,
  Loader2,
  RefreshCw,
  ShieldCheck,
  Trash2,
} from 'lucide-react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { api, ApiError } from '../api/client';
import type {
  AnalyticsDashboard,
  Campaign,
  NavSection,
  Project,
  RetentionPolicy,
} from '../types/api';

interface AnalyticsViewProps {
  activeProject: Project | null;
  onNavigate: (section: NavSection) => void;
}

export const AnalyticsView: React.FC<AnalyticsViewProps> = ({ activeProject, onNavigate }) => {
  const [dashboard, setDashboard] = useState<AnalyticsDashboard | null>(null);
  const [campaigns, setCampaigns] = useState<Campaign[]>([]);
  const [policy, setPolicy] = useState<RetentionPolicy | null>(null);

  const [industryFilter, setIndustryFilter] = useState('');
  const [locationFilter, setLocationFilter] = useState('');
  const [campaignFilter, setCampaignFilter] = useState('all');
  const [dateFromFilter, setDateFromFilter] = useState('');
  const [dateToFilter, setDateToFilter] = useState('');

  const [leadDays, setLeadDays] = useState(365);
  const [auditDays, setAuditDays] = useState(730);
  const [autoPurge, setAutoPurge] = useState(false);
  const [grievanceEmail, setGrievanceEmail] = useState('');

  const [loading, setLoading] = useState(false);
  const [savingPolicy, setSavingPolicy] = useState(false);
  const [sweeping, setSweeping] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const loadAnalytics = useCallback(async () => {
    if (!activeProject) return;
    setLoading(true);
    setError(null);
    try {
      const [dash, camps, ret] = await Promise.all([
        api.getAnalyticsDashboard(activeProject.id, {
          industry: industryFilter.trim() || undefined,
          location: locationFilter.trim() || undefined,
          campaign_id: campaignFilter,
          date_from: dateFromFilter || undefined,
          date_to: dateToFilter || undefined,
        }),
        api.listCampaigns(activeProject.id),
        api.getRetentionPolicy(activeProject.id),
      ]);
      setDashboard(dash);
      setCampaigns(camps);
      setPolicy(ret);
      setLeadDays(ret.lead_retention_days);
      setAuditDays(ret.audit_retention_days);
      setAutoPurge(ret.auto_purge_enabled);
      setGrievanceEmail(ret.dpdp_grievance_email);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Failed to load analytics');
    } finally {
      setLoading(false);
    }
  }, [activeProject, industryFilter, locationFilter, campaignFilter, dateFromFilter, dateToFilter]);

  useEffect(() => {
    void loadAnalytics();
  }, [activeProject?.id, campaignFilter, dateFromFilter, dateToFilter]);

  const handleSaveRetention = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!activeProject) return;
    setSavingPolicy(true);
    setError(null);
    setNotice(null);
    try {
      const updated = await api.updateRetentionPolicy(activeProject.id, {
        lead_retention_days: leadDays,
        audit_retention_days: auditDays,
        auto_purge_enabled: autoPurge,
        dpdp_grievance_email: grievanceEmail,
      });
      setPolicy(updated);
      setNotice('Saved India DPDP Act 2023 retention policy.');
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Failed to update retention policy');
    } finally {
      setSavingPolicy(false);
    }
  };

  const handlePurgeSweep = async () => {
    if (!activeProject) return;
    setSweeping(true);
    setError(null);
    setNotice(null);
    try {
      const res = await api.runRetentionSweep(activeProject.id);
      setNotice(
        `Retention purge completed: removed ${res.purged_leads} expired lead(s) and ${res.purged_audit_logs} expired audit log(s).`,
      );
      await loadAnalytics();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Retention sweep failed');
    } finally {
      setSweeping(false);
    }
  };

  const handleExportMyDPDP = async () => {
    try {
      const data = await api.exportMyDPDPData();
      const blob = new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' });
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = 'leadpulse-dpdp-principal-export.json';
      document.body.appendChild(a);
      a.click();
      a.remove();
      URL.revokeObjectURL(url);
      setNotice('Downloaded portable DPDP Data Principal JSON bundle.');
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Export failed');
    }
  };

  if (!activeProject) {
    return (
      <div className="bg-white rounded-2xl border border-[#E6E4DD] p-8 text-center">
        <BarChart3 className="w-8 h-8 text-[#5C605C] mx-auto mb-3" />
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
      <div className="flex flex-col lg:flex-row lg:items-center lg:justify-between gap-4">
        <div>
          <p className="text-[11px] font-mono uppercase tracking-wider text-[#5C605C]">
            Phase 6 &middot; Full Funnel Telemetry &amp; India DPDP Compliance
          </p>
          <h1 className="text-2xl font-bold tracking-tight text-[#1C1B18]">
            Analytics &amp; Governance
          </h1>
          <p className="text-xs text-[#5C605C] mt-1">
            Live database performance across discovery, verification, opportunities, pitches, campaigns, and DPDP data retention controls.
          </p>
        </div>

        <button
          type="button"
          onClick={() => void loadAnalytics()}
          className="h-9 px-3.5 rounded-lg border border-[#E6E4DD] bg-white text-xs font-medium text-[#1C1B18] hover:bg-[#FAF9F6] inline-flex items-center gap-1.5 self-start"
        >
          <RefreshCw className={`w-3.5 h-3.5 ${loading ? 'animate-spin' : ''}`} />
          Refresh Metrics
        </button>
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

      {/* Filter Bar */}
      <div className="bg-white rounded-2xl border border-[#E6E4DD] p-4 grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-6 gap-3">
        <input
          type="text"
          value={industryFilter}
          onChange={(e) => setIndustryFilter(e.target.value)}
          placeholder="Filter by industry..."
          className="h-9 px-3 rounded-lg bg-[#FAF9F6] border border-[#E6E4DD] text-xs"
        />
        <input
          type="text"
          value={locationFilter}
          onChange={(e) => setLocationFilter(e.target.value)}
          placeholder="Filter by city / location..."
          className="h-9 px-3 rounded-lg bg-[#FAF9F6] border border-[#E6E4DD] text-xs"
        />
        <select
          value={campaignFilter}
          onChange={(e) => setCampaignFilter(e.target.value)}
          className="h-9 px-2.5 rounded-lg bg-[#FAF9F6] border border-[#E6E4DD] text-xs"
        >
          <option value="all">All Campaigns</option>
          {campaigns.map((c) => (
            <option key={c.id} value={c.id}>
              {c.name}
            </option>
          ))}
        </select>
        <input
          type="date"
          aria-label="Date from"
          value={dateFromFilter}
          onChange={(e) => setDateFromFilter(e.target.value)}
          className="h-9 px-2.5 rounded-lg bg-[#FAF9F6] border border-[#E6E4DD] text-xs font-mono"
        />
        <input
          type="date"
          aria-label="Date to"
          value={dateToFilter}
          onChange={(e) => setDateToFilter(e.target.value)}
          className="h-9 px-2.5 rounded-lg bg-[#FAF9F6] border border-[#E6E4DD] text-xs font-mono"
        />
        <button
          type="button"
          onClick={() => void loadAnalytics()}
          className="min-h-9 py-2 px-3 rounded-lg bg-[#1C1B18] text-white text-xs font-medium hover:bg-[#33322D] whitespace-nowrap"
        >
          Apply Filters
        </button>
      </div>

      {dashboard && (
        <>
          {/* KPI Grid */}
          <div className="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-6 gap-3">
            {[
              { label: 'Leads', val: dashboard.leads_discovered },
              { label: 'Qualified', val: dashboard.qualified_leads },
              { label: 'High Priority', val: dashboard.high_priority_prospects },
              { label: 'Verified Emails', val: dashboard.verified_contacts },
              { label: 'Opportunities', val: dashboard.opportunities_detected },
              { label: 'Pitches', val: dashboard.pitches_generated },
              { label: 'Emails Sent', val: dashboard.emails_sent },
              { label: 'Delivery %', val: `${dashboard.delivery_rate_pct}%` },
              { label: 'Bounce %', val: `${dashboard.bounce_rate_pct}%` },
              { label: 'Replies (Rate)', val: `${dashboard.replies_received} (${dashboard.reply_rate_pct}%)` },
              { label: 'Meetings', val: dashboard.meetings_scheduled },
              { label: 'Converted', val: dashboard.conversions },
            ].map((kpi) => (
              <div key={kpi.label} className="bg-white rounded-xl border border-[#E6E4DD] p-3.5">
                <p className="text-[10px] font-mono uppercase text-[#5C605C]">{kpi.label}</p>
                <p className="text-lg font-bold text-[#1C1B18] mt-1 font-mono">{kpi.val}</p>
              </div>
            ))}
          </div>

          {/* Recharts Funnel & Score Charts */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
            <div className="bg-white rounded-2xl border border-[#E6E4DD] p-5 space-y-3">
              <h2 className="text-sm font-semibold text-[#1C1B18]">10-Stage Pipeline Funnel</h2>
              <div className="h-64 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={dashboard.pipeline_funnel}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#E6E4DD" />
                    <XAxis dataKey="label" tick={{ fontSize: 10 }} interval={0} angle={-22} textAnchor="end" height={58} />
                    <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
                    <Tooltip />
                    <Bar dataKey="count" fill="#1C1B18" radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>

            <div className="bg-white rounded-2xl border border-[#E6E4DD] p-5 space-y-3">
              <h2 className="text-sm font-semibold text-[#1C1B18]">Lead Score Distribution</h2>
              <div className="h-64 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={dashboard.score_distribution}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#E6E4DD" />
                    <XAxis dataKey="bucket" tick={{ fontSize: 11 }} />
                    <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
                    <Tooltip />
                    <Bar dataKey="count" fill="#059669" radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>
          </div>

          {/* Campaign Ledger */}
          {dashboard.campaign_performance.length > 0 && (
            <div className="bg-white rounded-2xl border border-[#E6E4DD] overflow-hidden">
              <div className="px-5 py-3.5 border-b border-[#E6E4DD]">
                <h2 className="text-sm font-semibold text-[#1C1B18]">Campaign Performance</h2>
              </div>
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead>
                    <tr className="border-b border-[#E6E4DD] bg-[#FAF9F6] text-[10px] font-mono uppercase text-[#5C605C]">
                      <th className="py-2.5 px-4">Campaign</th>
                      <th className="py-2.5 px-4">Provider</th>
                      <th className="py-2.5 px-4">Status</th>
                      <th className="py-2.5 px-4">Queued</th>
                      <th className="py-2.5 px-4">Sent</th>
                      <th className="py-2.5 px-4">Replied</th>
                      <th className="py-2.5 px-4">Bounced</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[#E6E4DD]">
                    {dashboard.campaign_performance.map((cp) => (
                      <tr key={cp.id}>
                        <td className="py-2.5 px-4 font-semibold text-[#1C1B18]">{cp.name}</td>
                        <td className="py-2.5 px-4 font-mono">{cp.provider}</td>
                        <td className="py-2.5 px-4 font-mono">{cp.status}</td>
                        <td className="py-2.5 px-4 font-mono">{cp.queued}</td>
                        <td className="py-2.5 px-4 font-mono">{cp.sent}</td>
                        <td className="py-2.5 px-4 font-mono text-[#059669]">{cp.replied}</td>
                        <td className="py-2.5 px-4 font-mono text-[#991B1B]">{cp.bounced}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}
        </>
      )}

      {/* India DPDP Act 2023 Compliance & Data Retention */}
      <div className="bg-white rounded-2xl border border-[#E6E4DD] p-6 space-y-4">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div className="flex items-start gap-2.5">
            <ShieldCheck className="w-4 h-4 text-[#059669] mt-0.5 shrink-0" />
            <div>
              <h2 className="text-base font-semibold text-[#1C1B18]">
                India DPDP Act 2023 Compliance, Retention &amp; Portability
              </h2>
              <p className="text-xs text-[#5C605C]">
                Configure lead/audit retention schedules, execute retention purge sweeps (preserving interested/converted deals), and export Data Principal records.
              </p>
            </div>
          </div>

          <button
            type="button"
            onClick={() => void handleExportMyDPDP()}
            className="min-h-9 py-2 px-3.5 rounded-lg border border-[#E6E4DD] bg-[#FAF9F6] text-xs font-medium text-[#1C1B18] hover:bg-[#EDEEEA] inline-flex items-center gap-1.5 shrink-0 self-start sm:self-auto whitespace-nowrap"
          >
            <Download className="w-3.5 h-3.5 shrink-0" />
            Export My Data (JSON)
          </button>
        </div>

        <form onSubmit={handleSaveRetention} className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3 items-end">
          <div>
            <label className="block text-[11px] font-mono uppercase text-[#5C605C] mb-1">
              Lead Retention (Days)
            </label>
            <input
              type="number"
              min={7}
              max={3650}
              value={leadDays}
              onChange={(e) => setLeadDays(Number(e.target.value) || 365)}
              className="w-full h-9 px-3 rounded-lg bg-[#FAF9F6] border border-[#E6E4DD] text-xs font-mono"
            />
          </div>
          <div>
            <label className="block text-[11px] font-mono uppercase text-[#5C605C] mb-1">
              Audit Log Retention (Days)
            </label>
            <input
              type="number"
              min={30}
              max={3650}
              value={auditDays}
              onChange={(e) => setAuditDays(Number(e.target.value) || 730)}
              className="w-full h-9 px-3 rounded-lg bg-[#FAF9F6] border border-[#E6E4DD] text-xs font-mono"
            />
          </div>
          <div className="sm:col-span-2 lg:col-span-1">
            <label className="block text-[11px] font-mono uppercase text-[#5C605C] mb-1">
              DPDP Grievance Officer Email
            </label>
            <input
              type="email"
              value={grievanceEmail}
              onChange={(e) => setGrievanceEmail(e.target.value)}
              placeholder="privacy@company.com"
              className="w-full h-9 px-3 rounded-lg bg-[#FAF9F6] border border-[#E6E4DD] text-xs"
            />
          </div>
          <div className="sm:col-span-2 lg:col-span-3 flex flex-wrap items-center gap-2.5 pt-1">
            <button
              type="submit"
              disabled={savingPolicy}
              className="min-h-9 py-2 px-4 rounded-lg bg-[#1C1B18] text-white text-xs font-medium inline-flex items-center justify-center gap-1.5 whitespace-nowrap shrink-0"
            >
              {savingPolicy && <Loader2 className="w-3.5 h-3.5 animate-spin shrink-0" />}
              Save Policy
            </button>
            <button
              type="button"
              disabled={sweeping}
              onClick={() => void handlePurgeSweep()}
              className="min-h-9 py-2 px-3.5 rounded-lg border border-[#EF4444]/40 bg-[#FEF2F2] text-[#991B1B] text-xs font-medium inline-flex items-center justify-center gap-1.5 whitespace-nowrap shrink-0"
            >
              {sweeping ? (
                <Loader2 className="w-3.5 h-3.5 animate-spin shrink-0" />
              ) : (
                <Trash2 className="w-3.5 h-3.5 shrink-0" />
              )}
              Run Purge Sweep
            </button>
          </div>
        </form>

        {policy?.last_purge_at && (
          <p className="text-[11px] font-mono text-[#5C605C]">
            Last purge sweep executed: {new Date(policy.last_purge_at).toLocaleString()}
          </p>
        )}
      </div>
    </div>
  );
};
