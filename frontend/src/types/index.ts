export type NavKey =
  | 'overview'
  | 'leads'
  | 'calling'
  | 'calls'
  | 'campaigns'
  | 'appointments'
  | 'knowledge-base'
  | 'agent-settings'
  | 'analytics'
  | 'integrations'
  | 'compliance'
  | 'settings';

export interface User {
  id: number;
  email: string;
  full_name: string;
  role: 'admin' | 'manager' | 'operator' | 'viewer';
  is_active: boolean;
  created_at?: string;
  last_login_at?: string;
}

export interface Lead {
  id: number;
  full_name: string;
  phone_number: string;
  email?: string | null;
  customer_type: string;
  preferred_language: string;
  interested_course?: string | null;
  business_requirements?: string | null;
  lead_source: string;
  consent_status: string;
  consent_timestamp?: string | null;
  consent_evidence?: string | null;
  dnd_status: string;
  preferred_callback_time?: string | null;
  status: string;
  is_admission_confirmed: boolean;
  admission_verified_by?: string | null;
  admission_verified_at?: string | null;
  notes?: string | null;
  call_attempts: number;
  last_called_at?: string | null;
  is_on_dnc: boolean;
  talk_token?: string;
  created_at: string;
  eligibility?: { eligible: boolean; reasons: string[] };
  calls?: CallRecord[];
  appointments?: Appointment[];
}

export interface TranscriptTurn {
  role: 'assistant' | 'customer' | 'system';
  text: string;
  language?: string;
  intent?: string;
  phase?: string;
  interrupted?: boolean;
  timestamp: string;
}

export interface CallRecord {
  id: number;
  lead_id: number;
  lead_name: string;
  campaign_id?: number | null;
  campaign_name?: string | null;
  phone_number: string;
  provider_name: string;
  provider_call_sid?: string | null;
  is_test_call: boolean;
  started_at: string;
  answered_at?: string | null;
  ended_at?: string | null;
  duration_seconds: number;
  call_status: string;
  outcome?: string | null;
  detected_language: string;
  summary?: string | null;
  detected_intents: string[];
  sentiment: string;
  interest_level: string;
  follow_up_required: boolean;
  callback_required?: boolean;
  consultation_required?: boolean;
  next_callback_time?: string | null;
  whatsapp_permission_granted: boolean;
  recording_consent_granted: boolean;
  recording_url?: string | null;
  turn_count?: number;
  transcript?: TranscriptTurn[];
}

export interface Campaign {
  id: number;
  name: string;
  objective: string;
  segment_type: string;
  target_course?: string | null;
  language: string;
  custom_script_notes?: string | null;
  status: string;
  execution_mode: 'test_mock' | 'production';
  start_date?: string | null;
  end_date?: string | null;
  calling_start_hour: number;
  calling_end_hour: number;
  max_concurrent_calls: number;
  max_attempts_per_lead: number;
  retry_interval_minutes: number;
  daily_call_limit: number;
  total_leads: number;
  queue_breakdown: Record<string, number>;
  calls_placed: number;
  interested_outcomes: number;
  created_by?: string | null;
  created_at: string;
  queue?: Array<{
    id: number;
    lead_id: number;
    lead_name: string;
    phone_number: string;
    lead_status: string;
    consent_status: string;
    queue_status: string;
    attempts: number;
    last_error?: string | null;
  }>;
}

export interface Appointment {
  id: number;
  lead_id?: number | null;
  call_record_id?: number | null;
  customer_name: string;
  phone_number: string;
  appointment_type: string;
  scheduled_date: string;
  scheduled_time: string;
  duration_minutes: number;
  status: string;
  assigned_staff: string;
  notes?: string | null;
  created_at?: string;
}

export interface KBItem {
  id: number;
  category: string;
  title: string;
  content: string;
  language: string;
  tags: string[];
  is_active: boolean;
  verified_by_owner: boolean;
  updated_at?: string;
}

export interface AgentConfig {
  id: number;
  name: string;
  organization: string;
  role_description: string;
  primary_system_prompt: string;
  default_language: string;
  voice_provider: string;
  voice_id: string;
  speaking_speed: number;
  temperature: number;
  max_tokens: number;
  interruption_sensitivity: 'low' | 'medium' | 'high';
  silence_timeout_seconds: number;
  max_call_duration_seconds: number;
  enable_auto_language_detection: boolean;
  enable_whatsapp_offer: boolean;
  enable_recording_consent_prompt: boolean;
}

export interface IntegrationItem {
  id: number;
  category: string;
  provider_name: string;
  display_name: string;
  is_active_provider: boolean;
  is_configured: boolean;
  status_label: string;
  missing_env_vars: string[];
  required_env_vars: string[];
  is_verified: boolean;
  last_tested_at?: string | null;
  last_test_status: string;
  last_test_message?: string | null;
  config_public: Record<string, unknown>;
  usage_count: number;
  estimated_cost_usd: number;
}

export interface ComplianceSettings {
  id: number;
  campaign_mode: 'TEST_DISABLED' | 'TEST_MOCK_ONLY' | 'PRODUCTION_ENABLED';
  trai_dlt_entity_id?: string | null;
  trai_telemarketer_id?: string | null;
  registered_number_series: 'unregistered' | '140_series' | '1600_series';
  registered_caller_id?: string | null;
  auto_dialer_declared: boolean;
  dnd_scrubbing_enabled: boolean;
  require_verifiable_consent: boolean;
  require_recording_consent: boolean;
  recording_retention_days: number;
  lead_data_retention_days: number;
  permitted_start_hour_ist: number;
  permitted_end_hour_ist: number;
  max_calls_per_lead_per_week: number;
  ai_disclosure_required: boolean;
  provider_approval_verified: boolean;
  readiness: {
    campaign_mode: string;
    production_ready: boolean;
    all_prerequisites_passed: boolean;
    checks: Array<{ key: string; label: string; passed: boolean; detail: string }>;
  };
}
