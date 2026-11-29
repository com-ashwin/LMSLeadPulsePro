import type {
  AIProviderCatalogItem,
  AITestResult,
  AnalyticsDashboard,
  AuditLog,
  BackgroundJob,
  BatchEnrichResponse,
  Campaign,
  CampaignExecuteResponse,
  Contact,
  DatabaseOverview,
  DatabaseSelectResponse,
  DatabaseTestResponse,
  DiscoveryOverview,
  DiscoveryProviderCatalogItem,
  DiscoveryRun,
  ExportFormat,
  FollowUpReminder,
  HealthStatus,
  IdealCustomerProfile,
  IntegrationConfig,
  IntelligenceOverview,
  Lead,
  LeadListResponse,
  LeadNote,
  Opportunity,
  Pitch,
  PitchCatalog,
  Project,
  ProjectPayload,
  ProjectSummaryAnalytics,
  RetentionPolicy,
  ProjectMemberOption,
  ScoringWeights,
  SMTPTestResult,
  SuppressionEntry,
  TokenPairResponse,
  User,
  WebsiteAnalysis,
} from '../types/api';

const API_BASE = '/api/v1';

const ACCESS_TOKEN_KEY = 'leadpulse_access_token';
const REFRESH_TOKEN_KEY = 'leadpulse_refresh_token';

export function getStoredTokens(): { access: string | null; refresh: string | null } {
  return {
    access: localStorage.getItem(ACCESS_TOKEN_KEY),
    refresh: localStorage.getItem(REFRESH_TOKEN_KEY),
  };
}

export function saveTokens(access: string, refresh: string): void {
  localStorage.setItem(ACCESS_TOKEN_KEY, access);
  localStorage.setItem(REFRESH_TOKEN_KEY, refresh);
}

export function clearTokens(): void {
  localStorage.removeItem(ACCESS_TOKEN_KEY);
  localStorage.removeItem(REFRESH_TOKEN_KEY);
  viewMemoryCache.clear();
}

const viewMemoryCache = new Map<string, unknown>();

export function getViewCache<T>(key: string): T | undefined {
  return viewMemoryCache.get(key) as T | undefined;
}

export function setViewCache<T>(key: string, value: T): void {
  viewMemoryCache.set(key, value);
}

export function invalidateProjectCache(projectId: string): void {
  for (const k of Array.from(viewMemoryCache.keys())) {
    if (k.includes(projectId)) {
      viewMemoryCache.delete(k);
    }
  }
}

export class ApiError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

let unauthorizedHandler: ((reason: string) => void) | null = null;

export function setUnauthorizedHandler(fn: ((reason: string) => void) | null): void {
  unauthorizedHandler = fn;
}

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const { access } = getStoredTokens();
  const headers = new Headers(init.headers);
  if (!headers.has('Content-Type') && init.body) {
    headers.set('Content-Type', 'application/json');
  }
  if (access) {
    headers.set('Authorization', `Bearer ${access}`);
  }

  const res = await fetch(`${API_BASE}${path}`, { ...init, headers });
  if (res.status === 204) {
    return undefined as T;
  }

  const text = await res.text();
  let data: Record<string, unknown> = {};
  if (text) {
    try {
      data = JSON.parse(text) as Record<string, unknown>;
    } catch {
      data = { detail: text };
    }
  }

  if (!res.ok) {
    let detail = `Request failed with status ${res.status}`;
    if (typeof data.detail === 'string') {
      detail = data.detail;
    } else if (Array.isArray(data.detail) && data.detail.length > 0) {
      const first = data.detail[0] as { msg?: string; loc?: unknown[] };
      if (typeof first?.msg === 'string') {
        detail = first.msg.replace(/^Value error,\s*/i, '');
      }
    }
    if (res.status === 401 && !path.startsWith('/auth/login') && !path.startsWith('/auth/register')) {
      clearTokens();
      if (unauthorizedHandler) {
        unauthorizedHandler(detail);
      }
    }
    throw new ApiError(res.status, detail);
  }
  return data as T;
}

export const api = {
  health: () => request<HealthStatus>('/health'),

  register: (payload: { email: string; password: string; full_name: string }) =>
    request<TokenPairResponse>('/auth/register', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  login: (payload: { email: string; password: string }) =>
    request<TokenPairResponse>('/auth/login', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  me: () => request<User>('/auth/me'),

  listProjects: (status = 'all', search = '') => {
    const params = new URLSearchParams();
    if (status && status !== 'all') params.set('status', status);
    if (search.trim()) params.set('search', search.trim());
    const qs = params.toString();
    return request<{ items: Project[]; total: number }>(`/projects${qs ? `?${qs}` : ''}`);
  },

  createProject: (payload: ProjectPayload) =>
    request<Project>('/projects', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  updateProject: (id: string, payload: Partial<ProjectPayload>) =>
    request<Project>(`/projects/${id}`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    }),

  duplicateProject: (id: string) =>
    request<Project>(`/projects/${id}/duplicate`, { method: 'POST' }),

  archiveProject: (id: string) =>
    request<Project>(`/projects/${id}/archive`, { method: 'POST' }),

  restoreProject: (id: string) =>
    request<Project>(`/projects/${id}/restore`, { method: 'POST' }),

  deleteProject: (id: string) =>
    request<void>(`/projects/${id}`, { method: 'DELETE' }),

  getProjectAnalytics: (id: string) =>
    request<ProjectSummaryAnalytics>(`/projects/${id}/analytics/summary`),

  getAICatalog: async () => {
    const hit = getViewCache<AIProviderCatalogItem[]>('ai:catalog');
    if (hit) return hit;
    const rows = await request<AIProviderCatalogItem[]>('/integrations/ai-catalog');
    setViewCache('ai:catalog', rows);
    return rows;
  },

  listIntegrations: (projectId: string) =>
    request<IntegrationConfig[]>(`/projects/${projectId}/integrations`),

  upsertIntegration: async (
    projectId: string,
    provider: string,
    payload: {
      category: 'ai' | 'discovery' | 'verification' | 'email';
      display_name: string;
      api_key?: string;
      config_json: Record<string, unknown>;
      is_active: boolean;
      is_default?: boolean;
      config_id?: string;
    },
  ) => {
    const res = await request<IntegrationConfig>(`/projects/${projectId}/integrations/${provider}`, {
      method: 'PUT',
      body: JSON.stringify(payload),
    });
    invalidateProjectCache(projectId);
    return res;
  },

  createIntegration: async (
    projectId: string,
    provider: string,
    payload: {
      category: 'ai' | 'discovery' | 'verification' | 'email';
      display_name: string;
      api_key?: string;
      config_json: Record<string, unknown>;
      is_active: boolean;
      is_default?: boolean;
    },
  ) => {
    const res = await request<IntegrationConfig>(`/projects/${projectId}/integrations/${provider}`, {
      method: 'POST',
      body: JSON.stringify(payload),
    });
    invalidateProjectCache(projectId);
    return res;
  },

  updateIntegrationById: async (
    projectId: string,
    configId: string,
    payload: {
      category: 'ai' | 'discovery' | 'verification' | 'email';
      display_name: string;
      api_key?: string;
      config_json: Record<string, unknown>;
      is_active: boolean;
      is_default?: boolean;
    },
  ) => {
    const res = await request<IntegrationConfig>(
      `/projects/${projectId}/integrations/configs/${configId}`,
      {
        method: 'PATCH',
        body: JSON.stringify(payload),
      },
    );
    invalidateProjectCache(projectId);
    return res;
  },

  setDefaultIntegration: async (projectId: string, configId: string) => {
    const res = await request<IntegrationConfig>(
      `/projects/${projectId}/integrations/configs/${configId}/set-default`,
      { method: 'POST' },
    );
    invalidateProjectCache(projectId);
    return res;
  },

  deleteIntegrationById: async (projectId: string, configId: string) => {
    await request<void>(`/projects/${projectId}/integrations/configs/${configId}`, {
      method: 'DELETE',
    });
    invalidateProjectCache(projectId);
  },

  deleteIntegration: async (projectId: string, provider: string) => {
    await request<void>(`/projects/${projectId}/integrations/${provider}`, { method: 'DELETE' });
    invalidateProjectCache(projectId);
  },

  testAIConnection: (
    projectId: string,
    payload: {
      provider: string;
      config_id?: string;
      model?: string;
      api_key?: string;
      base_url?: string;
    },
  ) =>
    request<AITestResult>(`/projects/${projectId}/integrations/ai/test`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  testSMTPConnection: (
    projectId: string,
    payload: {
      config_id?: string;
      host: string;
      port: number;
      username?: string;
      password?: string;
      security?: 'starttls' | 'ssl' | 'none';
    },
  ) =>
    request<SMTPTestResult>(`/projects/${projectId}/integrations/email/test-smtp`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  listJobs: (projectId: string) =>
    request<BackgroundJob[]>(`/projects/${projectId}/jobs`),

  enqueuePingJob: (projectId: string) =>
    request<BackgroundJob>(`/projects/${projectId}/jobs/ping`, { method: 'POST' }),

  listAuditLogs: (projectId: string) =>
    request<AuditLog[]>(`/projects/${projectId}/audit-logs`),

  analyzeBusiness: (
    projectId: string,
    payload: {
      website_url?: string | null;
      business_description?: string;
      product_details?: string;
      max_pages?: number;
      use_ai?: boolean;
    },
  ) =>
    request<WebsiteAnalysis>(`/projects/${projectId}/analyze-business`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  getIntelligenceOverview: async (projectId: string) => {
    const res = await request<IntelligenceOverview>(`/projects/${projectId}/intelligence/overview`);
    setViewCache(`intel:${projectId}`, res);
    return res;
  },

  getLatestAnalysis: (projectId: string) =>
    request<WebsiteAnalysis | null>(`/projects/${projectId}/analyses/latest`),

  updateAnalysis: async (
    projectId: string,
    analysisId: string,
    payload: Partial<WebsiteAnalysis> & { approve?: boolean },
  ) => {
    const res = await request<WebsiteAnalysis>(`/projects/${projectId}/analyses/${analysisId}`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    });
    invalidateProjectCache(projectId);
    return res;
  },

  generateICP: async (
    projectId: string,
    payload: { analysis_id?: string; custom_guidance?: string; use_ai?: boolean },
  ) => {
    const res = await request<IdealCustomerProfile>(`/projects/${projectId}/icp/generate`, {
      method: 'POST',
      body: JSON.stringify(payload),
    });
    invalidateProjectCache(projectId);
    return res;
  },

  getLatestICP: (projectId: string) =>
    request<IdealCustomerProfile | null>(`/projects/${projectId}/icp/latest`),

  updateICP: async (
    projectId: string,
    icpId: string,
    payload: Partial<IdealCustomerProfile> & { approve?: boolean },
  ) => {
    const res = await request<IdealCustomerProfile>(`/projects/${projectId}/icps/${icpId}`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    });
    invalidateProjectCache(projectId);
    return res;
  },

  getDiscoveryProviders: () =>
    request<DiscoveryProviderCatalogItem[]>('/discovery/providers'),

  getDiscoveryOverview: async (projectId: string) => {
    const res = await request<DiscoveryOverview>(`/projects/${projectId}/discovery/overview`);
    setViewCache(`discovery:${projectId}`, res);
    return res;
  },

  createDiscoveryRun: async (
    projectId: string,
    payload: {
      provider: string;
      industry?: string | null;
      location?: string | null;
      business_category?: string | null;
      company_size?: string | null;
      keywords?: string[];
      target_count?: number;
      csv_rows?: Record<string, unknown>[];
    },
  ) => {
    const res = await request<DiscoveryRun>(`/projects/${projectId}/discovery/runs`, {
      method: 'POST',
      body: JSON.stringify(payload),
    });
    invalidateProjectCache(projectId);
    return res;
  },

  listDiscoveryRuns: (projectId: string) =>
    request<DiscoveryRun[]>(`/projects/${projectId}/discovery/runs`),

  listLeads: (
    projectId: string,
    params?: {
      search?: string;
      priority?: string;
      stage?: string;
      sort_by?: string;
      limit?: number;
      offset?: number;
    },
  ) => {
    const qs = new URLSearchParams();
    if (params?.search) qs.set('search', params.search);
    if (params?.priority && params.priority !== 'all') qs.set('priority', params.priority);
    if (params?.stage && params.stage !== 'all') qs.set('stage', params.stage);
    if (params?.sort_by) qs.set('sort_by', params.sort_by);
    if (params?.limit !== undefined) qs.set('limit', String(params.limit));
    if (params?.offset !== undefined) qs.set('offset', String(params.offset));
    const suffix = qs.toString() ? `?${qs.toString()}` : '';
    return request<LeadListResponse>(`/projects/${projectId}/leads${suffix}`);
  },

  getLeadDetail: (projectId: string, leadId: string) =>
    request<Lead>(`/projects/${projectId}/leads/${leadId}`),

  enrichLead: (projectId: string, leadId: string, verifyContacts = true) =>
    request<Lead>(`/projects/${projectId}/leads/${leadId}/enrich?verify_contacts=${verifyContacts}`, {
      method: 'POST',
    }),

  batchEnrichLeads: (
    projectId: string,
    payload: { lead_ids?: string[]; limit?: number; verify_contacts?: boolean },
  ) =>
    request<BatchEnrichResponse>(`/projects/${projectId}/leads/batch-enrich`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  verifyContact: (projectId: string, contactId: string) =>
    request<Contact>(`/projects/${projectId}/contacts/${contactId}/verify`, {
      method: 'POST',
    }),

  updateScoringWeights: (projectId: string, weights: ScoringWeights) =>
    request<ScoringWeights>(`/projects/${projectId}/scoring-weights`, {
      method: 'PUT',
      body: JSON.stringify(weights),
    }),

  recalculateScores: (projectId: string) =>
    request<{ recalculated: number }>(`/projects/${projectId}/leads/recalculate-scores`, {
      method: 'POST',
    }),

  getDatabaseOverview: () => request<DatabaseOverview>('/system/database'),

  testDatabaseConnection: (payload: { provider: string; connection_url?: string }) =>
    request<DatabaseTestResponse>('/system/database/test', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  selectDatabaseProvider: (payload: {
    provider: string;
    connection_url?: string;
    persist_to_env?: boolean;
    create_schema?: boolean;
  }) =>
    request<DatabaseSelectResponse>('/system/database/select', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  analyzeLeadOpportunities: (
    projectId: string,
    leadId: string,
    payload: { use_ai?: boolean; max_pages?: number } = {},
  ) =>
    request<Opportunity[]>(`/projects/${projectId}/leads/${leadId}/analyze-opportunities`, {
      method: 'POST',
      body: JSON.stringify({ use_ai: payload.use_ai ?? true, max_pages: payload.max_pages ?? 3 }),
    }),

  batchAnalyzeOpportunities: (
    projectId: string,
    payload: { lead_ids?: string[]; limit?: number; use_ai?: boolean },
  ) =>
    request<{ processed: number; opportunities_created: number; warnings_count: number }>(
      `/projects/${projectId}/opportunities/batch-analyze`,
      {
        method: 'POST',
        body: JSON.stringify(payload),
      },
    ),

  listOpportunities: (
    projectId: string,
    params?: { leadId?: string; includeDismissed?: boolean },
  ) => {
    const qs = new URLSearchParams();
    if (params?.leadId) qs.set('lead_id', params.leadId);
    if (params?.includeDismissed) qs.set('include_dismissed', 'true');
    const suffix = qs.toString() ? `?${qs.toString()}` : '';
    return request<Opportunity[]>(`/projects/${projectId}/opportunities${suffix}`);
  },

  updateOpportunity: (
    projectId: string,
    opportunityId: string,
    payload: Partial<Opportunity>,
  ) =>
    request<Opportunity>(`/projects/${projectId}/opportunities/${opportunityId}`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    }),

  getPitchCatalog: () => request<PitchCatalog>('/pitches/catalog'),

  generatePitch: (
    projectId: string,
    leadId: string,
    payload: {
      tone: string;
      pitch_format: string;
      opportunity_id?: string | null;
      custom_tone_instruction?: string | null;
      additional_context?: string | null;
      use_ai?: boolean;
    },
  ) =>
    request<Pitch>(`/projects/${projectId}/leads/${leadId}/pitches/generate`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  listPitches: (
    projectId: string,
    params?: { leadId?: string; status?: string },
  ) => {
    const qs = new URLSearchParams();
    if (params?.leadId) qs.set('lead_id', params.leadId);
    if (params?.status) qs.set('status', params.status);
    const suffix = qs.toString() ? `?${qs.toString()}` : '';
    return request<Pitch[]>(`/projects/${projectId}/pitches${suffix}`);
  },

  updatePitch: (
    projectId: string,
    pitchId: string,
    payload: {
      subject_line?: string;
      body?: string;
      call_to_action?: string;
      approve?: boolean;
      status?: 'draft' | 'approved' | 'archived';
    },
  ) =>
    request<Pitch>(`/projects/${projectId}/pitches/${pitchId}`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    }),

  deletePitch: (projectId: string, pitchId: string) =>
    request<void>(`/projects/${projectId}/pitches/${pitchId}`, { method: 'DELETE' }),

  downloadExport: async (
    projectId: string,
    payload: {
      format: ExportFormat;
      lead_ids?: string[];
      priority?: string;
      stage?: string;
      search?: string;
    },
  ): Promise<void> => {
    const { access } = getStoredTokens();
    const headers = new Headers({ 'Content-Type': 'application/json' });
    if (access) headers.set('Authorization', `Bearer ${access}`);
    const res = await fetch(`${API_BASE}/projects/${projectId}/exports`, {
      method: 'POST',
      headers,
      body: JSON.stringify(payload),
    });
    if (!res.ok) {
      if (res.status === 401 && unauthorizedHandler) {
        clearTokens();
        unauthorizedHandler('Session expired.');
      }
      throw new ApiError(res.status, `Export failed with status ${res.status}`);
    }
    const blob = await res.blob();
    const disp = res.headers.get('content-disposition') ?? '';
    const match = disp.match(/filename="?([^"]+)"?/i);
    const filename = match?.[1] ?? `leadpulse-export.${payload.format}`;
    const url = URL.createObjectURL(blob);
    const anchor = document.createElement('a');
    anchor.href = url;
    anchor.download = filename;
    document.body.appendChild(anchor);
    anchor.click();
    anchor.remove();
    URL.revokeObjectURL(url);
  },

  listProjectMembers: (projectId: string) =>
    request<ProjectMemberOption[]>(`/projects/${projectId}/members`),

  updateLeadCrm: (
    projectId: string,
    leadId: string,
    payload: { pipeline_stage?: string; tags?: string[]; assigned_to_user_id?: string | null },
  ) =>
    request<Lead>(`/projects/${projectId}/leads/${leadId}/crm`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    }),

  listLeadNotes: (projectId: string, leadId: string) =>
    request<LeadNote[]>(`/projects/${projectId}/leads/${leadId}/notes`),

  addLeadNote: (
    projectId: string,
    leadId: string,
    payload: { note_type: string; content: string },
  ) =>
    request<LeadNote>(`/projects/${projectId}/leads/${leadId}/notes`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  listReminders: (projectId: string, leadId?: string) =>
    request<FollowUpReminder[]>(
      `/projects/${projectId}/reminders${leadId ? `?lead_id=${leadId}` : ''}`,
    ),

  createReminder: (
    projectId: string,
    payload: { lead_id: string; title: string; due_at: string },
  ) =>
    request<FollowUpReminder>(`/projects/${projectId}/reminders`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  updateReminder: (
    projectId: string,
    reminderId: string,
    payload: { is_completed?: boolean; title?: string },
  ) =>
    request<FollowUpReminder>(`/projects/${projectId}/reminders/${reminderId}`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    }),

  deleteReminder: (projectId: string, reminderId: string) =>
    request<void>(`/projects/${projectId}/reminders/${reminderId}`, { method: 'DELETE' }),

  listSuppression: (projectId: string) =>
    request<SuppressionEntry[]>(`/projects/${projectId}/suppression`),

  addSuppression: (
    projectId: string,
    payload: { email: string; reason: string; scope: 'project' | 'global' },
  ) =>
    request<SuppressionEntry>(`/projects/${projectId}/suppression`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  deleteSuppression: (projectId: string, entryId: string) =>
    request<void>(`/projects/${projectId}/suppression/${entryId}`, { method: 'DELETE' }),

  listCampaigns: (projectId: string) =>
    request<Campaign[]>(`/projects/${projectId}/campaigns`),

  createCampaign: (
    projectId: string,
    payload: {
      name: string;
      channel: 'email' | 'manual';
      delivery_provider: 'gmail_oauth' | 'outlook_oauth' | 'smtp' | 'manual';
      from_name?: string;
      from_email?: string;
      reply_to_email?: string;
      physical_postal_address?: string;
      daily_send_limit?: number;
      hourly_send_limit?: number;
      lead_ids?: string[];
      use_approved_pitches?: boolean;
      fallback_subject?: string;
      fallback_body?: string;
      follow_up_delay_days?: number;
      follow_up_subject?: string;
      follow_up_body?: string;
      notes?: string;
    },
  ) =>
    request<Campaign>(`/projects/${projectId}/campaigns`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  updateCampaign: (projectId: string, campaignId: string, payload: Partial<Campaign>) =>
    request<Campaign>(`/projects/${projectId}/campaigns/${campaignId}`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    }),

  requestCampaignApproval: (projectId: string, campaignId: string) =>
    request<Campaign>(`/projects/${projectId}/campaigns/${campaignId}/request-approval`, {
      method: 'POST',
    }),

  approveCampaign: (projectId: string, campaignId: string) =>
    request<Campaign>(`/projects/${projectId}/campaigns/${campaignId}/approve`, {
      method: 'POST',
    }),

  pauseCampaign: (projectId: string, campaignId: string) =>
    request<Campaign>(`/projects/${projectId}/campaigns/${campaignId}/pause`, {
      method: 'POST',
    }),

  executeCampaign: (projectId: string, campaignId: string) =>
    request<CampaignExecuteResponse>(`/projects/${projectId}/campaigns/${campaignId}/execute`, {
      method: 'POST',
    }),

  markCampaignMessageStatus: (projectId: string, messageId: string, status: string) =>
    request<Campaign>(`/projects/${projectId}/campaigns/messages/${messageId}/status`, {
      method: 'POST',
      body: JSON.stringify({ status }),
    }),

  getAnalyticsDashboard: (
    projectId: string,
    params?: {
      industry?: string;
      location?: string;
      campaign_id?: string;
      date_from?: string;
      date_to?: string;
    },
  ) => {
    const qs = new URLSearchParams();
    if (params?.industry && params.industry !== 'all') qs.set('industry', params.industry);
    if (params?.location && params.location !== 'all') qs.set('location', params.location);
    if (params?.campaign_id && params.campaign_id !== 'all') qs.set('campaign_id', params.campaign_id);
    if (params?.date_from) qs.set('date_from', new Date(`${params.date_from}T00:00:00Z`).toISOString());
    if (params?.date_to) qs.set('date_to', new Date(`${params.date_to}T23:59:59Z`).toISOString());
    const suffix = qs.toString() ? `?${qs.toString()}` : '';
    return request<AnalyticsDashboard>(`/projects/${projectId}/analytics/dashboard${suffix}`);
  },

  getRetentionPolicy: (projectId: string) =>
    request<RetentionPolicy>(`/projects/${projectId}/compliance/retention`),

  updateRetentionPolicy: (
    projectId: string,
    payload: {
      lead_retention_days: number;
      audit_retention_days: number;
      auto_purge_enabled: boolean;
      dpdp_grievance_email: string;
    },
  ) =>
    request<RetentionPolicy>(`/projects/${projectId}/compliance/retention`, {
      method: 'PUT',
      body: JSON.stringify(payload),
    }),

  runRetentionSweep: (projectId: string) =>
    request<{ purged_leads: number; purged_audit_logs: number }>(
      `/projects/${projectId}/compliance/retention-sweep`,
      { method: 'POST' },
    ),

  eraseLeadDPDP: (projectId: string, leadId: string, suppressFuture = true) =>
    request<{ erased: number; suppressed_emails: number }>(
      `/projects/${projectId}/compliance/erase-lead/${leadId}?suppress_future_emails=${suppressFuture}`,
      { method: 'POST' },
    ),

  exportMyDPDPData: () => request<Record<string, unknown>>('/auth/me/data-export'),
};
