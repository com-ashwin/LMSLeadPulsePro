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
  is_default?: boolean;
  last_tested_at: string | null;
  last_test_status: string | null;
  last_test_message: string | null;
  updated_at: string;
}

export interface SMTPTestResult {
  ok: boolean;
  latency_ms: number;
  message: string;
}

export interface IntelligenceOverview {
  analysis: WebsiteAnalysis | null;
  icp: IdealCustomerProfile | null;
}

export interface DiscoveryOverview {
  providers: DiscoveryProviderCatalogItem[];
  icp: IdealCustomerProfile | null;
  runs: DiscoveryRun[];
  discovery_integrations: IntegrationConfig[];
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
  database: {
    connected: boolean;
    provider?: string;
    provider_label?: string;
    dialect: string;
    host?: string;
    database_name?: string;
    is_optional_sqlite?: boolean;
    persistent?: boolean;
  };
  worker: { embedded: boolean; mode: string };
  docker_required: boolean;
  redis_required: boolean;
}

export interface DatabaseProviderSpec {
  id: string;
  name: string;
  backend_kind: 'relational_sql' | 'document_nosql' | string;
  driver: string;
  supports_orm_migrations: boolean;
  is_cloud: boolean;
  is_optional_fallback: boolean;
  is_active_capable: boolean;
  dsn_template: string;
  notes: string;
}

export interface DatabaseOverview {
  is_admin: boolean;
  serverless_readonly: boolean;
  db_provider_setting: string;
  active: {
    provider: string;
    provider_label: string;
    dialect: string;
    host: string;
    database: string;
    is_cloud: boolean;
    is_optional_sqlite: boolean;
    persistent: boolean;
  };
  configured_profiles: Record<
    string,
    { configured: boolean; host: string | null; database: string | null }
  >;
  providers: DatabaseProviderSpec[];
}

export interface DatabaseTestResponse {
  ok: boolean;
  provider: string;
  dialect: string;
  host: string;
  database: string;
  latency_ms: number;
  message: string;
}

export interface DatabaseSelectResponse {
  switched: boolean;
  persisted_to_env: boolean;
  active: DatabaseOverview['active'];
  message: string;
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

export interface DiscoveryProviderCatalogItem {
  id: string;
  name: string;
  mode: string;
  requires_api_key: boolean;
  note: string;
}

export interface DiscoveryRun {
  id: string;
  project_id: string;
  icp_id: string | null;
  provider: string;
  query_params: Record<string, unknown>;
  target_count: number;
  found_count: number;
  deduped_count: number;
  status: string;
  warnings: string[];
  error_message: string | null;
  started_at: string;
  finished_at: string | null;
  created_at: string;
}

export interface Contact {
  id: string;
  lead_id: string;
  contact_type: 'email' | 'phone' | 'social' | string;
  value: string;
  label: string;
  verification_status:
    | 'discovered'
    | 'syntax_checked'
    | 'domain_checked'
    | 'provider_verified'
    | 'delivery_confirmed'
    | 'unknown'
    | string;
  mx_valid: boolean | null;
  source_url: string | null;
  provider_name: string;
  verified_at: string | null;
  metadata_json: Record<string, unknown>;
  created_at: string;
}

export interface DecisionMaker {
  id: string;
  lead_id: string;
  full_name: string;
  role_title: string;
  profile_url: string | null;
  source_url: string | null;
  confidence: string;
  verified_fact: boolean;
  created_at: string;
}

export interface EvidenceRecord {
  id: string;
  lead_id: string;
  entity_type: string;
  fact_type: string;
  fact_classification: string;
  source_url: string | null;
  snippet: string;
  observed_at: string;
}

export interface ScoreCriterionBreakdown {
  criterion: string;
  label: string;
  weight: number;
  earned_points: number;
  status: string;
  reason: string;
}

export interface LeadScore {
  id: string;
  lead_id: string;
  overall_score: number;
  priority: 'high' | 'medium' | 'low' | string;
  criteria_breakdown: ScoreCriterionBreakdown[];
  weights_snapshot: Record<string, number>;
  explanation: string;
  potential_opportunity: string;
  scored_at: string;
}

export interface Lead {
  id: string;
  project_id: string;
  discovery_run_id: string | null;
  company_name: string;
  website_url: string | null;
  domain: string | null;
  industry: string;
  category: string;
  location_full: string;
  city: string;
  state: string;
  country: string;
  description: string;
  company_size: string | null;
  source_provider: string;
  source_url: string | null;
  pipeline_stage: string;
  tags: string[];
  assigned_to_user_id: string | null;
  enrichment_status: string;
  enrichment_warnings: string[];
  enriched_at: string | null;
  created_at: string;
  contacts: Contact[];
  decision_makers: DecisionMaker[];
  evidence_records: EvidenceRecord[];
  score: LeadScore | null;
}

export interface LeadListResponse {
  items: Lead[];
  total: number;
}

export interface BatchEnrichResponse {
  processed: number;
  contacts_verified: number;
  warnings_count: number;
}

export interface ScoringWeights {
  icp_match: number;
  industry_relevance: number;
  business_compatibility: number;
  opportunity_strength: number;
  company_size_compatibility: number;
  geographic_compatibility: number;
  contact_availability: number;
  data_confidence: number;
}

export interface Opportunity {
  id: string;
  project_id: string;
  lead_id: string;
  opportunity_type: string;
  title: string;
  observed_evidence: string;
  source_url: string | null;
  explanation: string;
  confidence_level: 'high' | 'medium' | 'low' | string;
  fact_classification: 'observed_fact' | 'hypothesis' | 'unknown' | string;
  how_product_helps: string;
  suggested_approach: string;
  recommended_pitch_angle: string;
  generation_mode: string;
  is_dismissed: boolean;
  created_at: string;
  updated_at: string;
}

export interface BatchAnalyzeOpportunitiesResponse {
  processed: number;
  opportunities_created: number;
  warnings_count: number;
}

export interface PitchCatalogOption {
  id: string;
  label: string;
  desc: string;
}

export interface PitchCatalog {
  tones: PitchCatalogOption[];
  formats: PitchCatalogOption[];
}

export interface Pitch {
  id: string;
  project_id: string;
  lead_id: string;
  opportunity_id: string | null;
  tone: string;
  custom_tone_instruction: string | null;
  pitch_format: string;
  subject_line: string;
  body: string;
  call_to_action: string;
  key_points: string[];
  cited_evidence_ids: string[];
  cited_source_urls: string[];
  fact_check_passed: boolean;
  fact_check_warnings: string[];
  generation_mode: string;
  status: 'draft' | 'approved' | 'archived' | string;
  approved_at: string | null;
  created_at: string;
  updated_at: string;
}

export type ExportFormat = 'csv' | 'xlsx' | 'pdf' | 'json';

export type CRMStage =
  | 'discovered'
  | 'qualified'
  | 'contact_identified'
  | 'pitch_generated'
  | 'contacted'
  | 'follow_up_required'
  | 'interested'
  | 'meeting_scheduled'
  | 'converted'
  | 'lost';

export interface ProjectMemberOption {
  user_id: string;
  full_name: string;
  email: string;
  role: string;
}

export interface LeadNote {
  id: string;
  project_id: string;
  lead_id: string;
  author_user_id: string | null;
  note_type: 'note' | 'call' | 'email' | 'meeting' | 'status_change' | string;
  content: string;
  created_at: string;
}

export interface FollowUpReminder {
  id: string;
  project_id: string;
  lead_id: string;
  assigned_to_user_id: string | null;
  title: string;
  due_at: string;
  is_completed: boolean;
  completed_at: string | null;
  created_at: string;
}

export interface SuppressionEntry {
  id: string;
  project_id: string | null;
  email: string;
  reason: string;
  source: string;
  created_at: string;
}

export interface CampaignMessage {
  id: string;
  campaign_id: string;
  lead_id: string;
  pitch_id: string | null;
  step_number: number;
  recipient_email: string;
  subject_line: string;
  body_rendered: string;
  status: string;
  provider_message_id: string | null;
  scheduled_for: string | null;
  sent_at: string | null;
  replied_at: string | null;
  bounced_at: string | null;
  error_message: string | null;
  created_at: string;
}

export interface Campaign {
  id: string;
  project_id: string;
  name: string;
  channel: string;
  delivery_provider: 'gmail_oauth' | 'outlook_oauth' | 'smtp' | 'manual' | string;
  status: string;
  from_name: string;
  from_email: string;
  reply_to_email: string;
  physical_postal_address: string;
  daily_send_limit: number;
  hourly_send_limit: number;
  approval_content_hash: string | null;
  approved_at: string | null;
  scheduled_at: string | null;
  started_at: string | null;
  completed_at: string | null;
  sequence_steps_json: Record<string, unknown>[];
  notes: string;
  created_at: string;
  updated_at: string;
  messages: CampaignMessage[];
}

export interface CampaignExecuteResponse {
  campaign_id: string;
  status: string;
  sent_count: number;
  skipped_suppressed: number;
  failed_count: number;
  warnings: string[];
}

export interface RetentionPolicy {
  id: string;
  project_id: string;
  lead_retention_days: number;
  audit_retention_days: number;
  auto_purge_enabled: boolean;
  dpdp_grievance_email: string;
  last_purge_at: string | null;
  updated_at: string;
}

export interface AnalyticsDashboard {
  project_id: string;
  total_projects: number;
  leads_discovered: number;
  qualified_leads: number;
  high_priority_prospects: number;
  verified_contacts: number;
  opportunities_detected: number;
  pitches_generated: number;
  active_campaigns: number;
  emails_sent: number;
  emails_delivered: number;
  emails_bounced: number;
  delivery_rate_pct: number;
  bounce_rate_pct: number;
  replies_received: number;
  reply_rate_pct: number;
  interested_prospects: number;
  meetings_scheduled: number;
  conversions: number;
  lost_opportunities: number;
  pipeline_funnel: { stage: string; label: string; count: number }[];
  score_distribution: { bucket: string; count: number }[];
  industry_breakdown: { name: string; count: number }[];
  location_breakdown: { name: string; count: number }[];
  campaign_performance: {
    id: string;
    name: string;
    status: string;
    provider: string;
    queued: number;
    sent: number;
    replied: number;
    bounced: number;
  }[];
}
