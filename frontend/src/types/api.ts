export type NavSection =
  | 'dashboard'
  | 'projects'
  | 'website-intelligence'
  | 'lead-discovery'
  | 'opportunity-intelligence'
  | 'lead-database'
  | 'pitch-studio'
  | 'campaigns'
  | 'analytics'
  | 'integrations'
  | 'settings';

export interface User {
  id: string;
  email: string;
  full_name: string;
  role: string;
  is_active: boolean;
  created_at: string;
}

export interface TokenPairResponse {
  access_token: string;
  refresh_token: string;
  token_type: string;
  user: User;
}

export interface Project {
  id: string;
  owner_id: string;
  name: string;
  status: 'active' | 'archived';
  website_url: string | null;
  business_description: string;
  product_details: string;
  industry: string;
  niche: string;
  geo_targets: string[];
  target_company_sizes: string[];
  target_industries: string[];
  discovery_settings: Record<string, unknown>;
  scoring_weights: Record<string, number>;
  opportunity_settings: Record<string, unknown>;
  pitch_templates: unknown[];
  icp_profile: Record<string, unknown>;
  created_at: string;
  updated_at: string;
}

export interface ProjectPayload {
  name: string;
  website_url?: string | null;
  business_description?: string;
  product_details?: string;
  industry?: string;
  niche?: string;
  geo_targets?: string[];
  target_company_sizes?: string[];
  target_industries?: string[];
}

export interface AIProviderCatalogItem {
  id: string;
  name: string;
  mode: 'cloud' | 'local_optional';
  requires_api_key: boolean;
  default_model: string;
  suggested_models: string[];
  default_base_url: string | null;
  free_tier_note: string;
  docs_url: string;
}

export interface IntegrationConfig {
  id: string;
  project_id: string;
  provider: string;
  category: 'ai' | 'discovery' | 'verification' | 'email';
  display_name: string;
  has_api_key: boolean;
  masked_api_key: string;
  config_json: Record<string, unknown>;
  is_active: boolean;
  last_tested_at: string | null;
  last_test_status: string | null;
  last_test_message: string | null;
  updated_at: string;
}

export interface AITestResult {
  ok: boolean;
  provider: string;
  model: string;
  latency_ms: number;
  message: string;
  sample_output: string | null;
}

export interface ProjectSummaryAnalytics {
  project_id: string;
  total_projects: number;
  active_projects: number;
  archived_projects: number;
  configured_integrations: number;
  leads_discovered: number;
  qualified_leads: number;
  verified_contacts: number;
  opportunities_detected: number;
  pitches_generated: number;
  active_campaigns: number;
  emails_sent: number;
  replies_received: number;
  meetings_scheduled: number;
  conversions: number;
  pipeline_stage_status: Record<string, string>;
}

export interface BackgroundJob {
  id: string;
  project_id: string | null;
  job_type: string;
  status: string;
  progress_pct: number;
  progress_message: string;
  result_json: Record<string, unknown> | null;
  error_message: string | null;
  attempts: number;
  created_at: string;
  started_at: string | null;
  finished_at: string | null;
}

export interface AuditLog {
  id: string;
  project_id: string | null;
  user_id: string | null;
  action: string;
  resource_type: string;
  resource_id: string | null;
  metadata_json: Record<string, unknown>;
  created_at: string;
}

export interface HealthStatus {
  status: string;
  app: string;
  environment: string;
  database: { connected: boolean; dialect: string; persistent?: boolean };
  worker: { embedded: boolean; mode: string };
  docker_required: boolean;
  redis_required: boolean;
}

export interface CrawledPageMeta {
  url: string;
  page_type: string;
  status_code: number;
  title: string;
  word_count: number;
}

export interface WebsiteAnalysis {
  id: string;
  project_id: string;
  source_mode: string;
  target_url: string | null;
  pages_crawled: CrawledPageMeta[];
  crawl_warnings: string[];
  extracted_text_preview: string;
  summary: string;
  business_model: string;
  target_audience: string;
  core_functionalities: string[];
  products_services: string[];
  value_propositions: string[];
  problems_solved: string[];
  industries_served: string[];
  keywords: string[];
  customer_segments: string[];
  generation_mode: string;
  is_approved: boolean;
  approved_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface IdealCustomerProfile {
  id: string;
  project_id: string;
  analysis_id: string | null;
  version: number;
  target_industries: string[];
  target_company_types: string[];
  company_sizes: string[];
  geographic_locations: string[];
  business_categories: string[];
  decision_maker_roles: string[];
  business_characteristics: string[];
  pain_points: string[];
  buying_signals: string[];
  exclusion_criteria: string[];
  notes: string;
  generation_mode: string;
  is_approved: boolean;
  approved_at: string | null;
  created_at: string;
  updated_at: string;
}
