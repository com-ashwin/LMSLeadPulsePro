import type {
  AIProviderCatalogItem,
  AITestResult,
  AuditLog,
  BackgroundJob,
  BatchEnrichResponse,
  Contact,
  DatabaseOverview,
  DatabaseSelectResponse,
  DatabaseTestResponse,
  DiscoveryProviderCatalogItem,
  DiscoveryRun,
  HealthStatus,
  IdealCustomerProfile,
  IntegrationConfig,
  Lead,
  LeadListResponse,
  Project,
  ProjectPayload,
  ProjectSummaryAnalytics,
  ScoringWeights,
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

  getAICatalog: () => request<AIProviderCatalogItem[]>('/integrations/ai-catalog'),

  listIntegrations: (projectId: string) =>
    request<IntegrationConfig[]>(`/projects/${projectId}/integrations`),

  upsertIntegration: (
    projectId: string,
    provider: string,
    payload: {
      category: 'ai' | 'discovery' | 'verification' | 'email';
      display_name: string;
      api_key?: string;
      config_json: Record<string, unknown>;
      is_active: boolean;
    },
  ) =>
    request<IntegrationConfig>(`/projects/${projectId}/integrations/${provider}`, {
      method: 'PUT',
      body: JSON.stringify(payload),
    }),

  deleteIntegration: (projectId: string, provider: string) =>
    request<void>(`/projects/${projectId}/integrations/${provider}`, { method: 'DELETE' }),

  testAIConnection: (
    projectId: string,
    payload: { provider: string; model?: string; api_key?: string; base_url?: string },
  ) =>
    request<AITestResult>(`/projects/${projectId}/integrations/ai/test`, {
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

  getLatestAnalysis: (projectId: string) =>
    request<WebsiteAnalysis | null>(`/projects/${projectId}/analyses/latest`),

  updateAnalysis: (
    projectId: string,
    analysisId: string,
    payload: Partial<WebsiteAnalysis> & { approve?: boolean },
  ) =>
    request<WebsiteAnalysis>(`/projects/${projectId}/analyses/${analysisId}`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    }),

  generateICP: (
    projectId: string,
    payload: { analysis_id?: string; custom_guidance?: string; use_ai?: boolean },
  ) =>
    request<IdealCustomerProfile>(`/projects/${projectId}/icp/generate`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  getLatestICP: (projectId: string) =>
    request<IdealCustomerProfile | null>(`/projects/${projectId}/icp/latest`),

  updateICP: (
    projectId: string,
    icpId: string,
    payload: Partial<IdealCustomerProfile> & { approve?: boolean },
  ) =>
    request<IdealCustomerProfile>(`/projects/${projectId}/icps/${icpId}`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    }),

  getDiscoveryProviders: () =>
    request<DiscoveryProviderCatalogItem[]>('/discovery/providers'),

  createDiscoveryRun: (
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
  ) =>
    request<DiscoveryRun>(`/projects/${projectId}/discovery/runs`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  listDiscoveryRuns: (projectId: string) =>
    request<DiscoveryRun[]>(`/projects/${projectId}/discovery/runs`),

  listLeads: (
    projectId: string,
    params?: {
      search?: string;
      priority?: string;
      stage?: string;
      limit?: number;
      offset?: number;
    },
  ) => {
    const qs = new URLSearchParams();
    if (params?.search) qs.set('search', params.search);
    if (params?.priority && params.priority !== 'all') qs.set('priority', params.priority);
    if (params?.stage && params.stage !== 'all') qs.set('stage', params.stage);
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
};
