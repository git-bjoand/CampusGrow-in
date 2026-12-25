/**
 * Kontrak TypeScript CampusGrow-in berdasarkan docs/api.md & db/migrations/001_init_v1.sql.
 *
 * Catatan integrasi backend (apps/api):
 * - Bagian "Core API v1 Contracts" 100% mengikuti kontrak endpoint di docs/api.md.
 * - Bagian "UI-Extension Contracts" menandai 3 layar tambahan dari Figma yang belum
 *   tercantum pada docs/api.md v1 (/register, /profile untuk Dosen, & Admin Pengaturan Sistem).
 */

// =============================================================================
// Core API v1 Contracts (docs/api.md)
// =============================================================================

export type UserRole =
  | "student"
  | "lecturer"
  | "stakeholder"
  | "admin_cdc"
  | "guest";

export interface AuthUser {
  id: string;
  email: string;
  role: UserRole;
  display_name: string;
  initials: string;
  subtitle?: string;
  is_active: boolean;
}

export interface LoginRequest {
  email: string;
  password: string;
}

export interface ApiErrorResponse {
  error: {
    code: string;
    message: string;
  };
}

export interface PortfolioLink {
  title: string;
  url: string;
}

export interface CertificateItem {
  id?: string;
  title: string;
  issuer: string;
  year: number;
  url?: string;
  attachment_type?: "pdf" | "photo" | "link";
  meta_label?: string;
  photo_preview_url?: string;
  file_name?: string;
}

export interface StudentProfile {
  user_id: string;
  nim: string;
  full_name: string;
  study_program_code: string;
  study_program_name: string;
  faculty: string;
  education_level: "D3" | "D4" | "S1" | "S2" | "S3" | "Profesi";
  semester: number;
  academic_status: "active" | "leave" | "graduated" | "inactive";
  email: string;
  interests: string[];
  skills: string[];
  experiences: string;
  portfolio_links: PortfolioLink[];
  certificates: CertificateItem[];
  public_contact: string;
  open_to_discovery: boolean;
  updated_at: string;
}

export type StudentProfilePatch = Partial<
  Pick<
    StudentProfile,
    | "interests"
    | "skills"
    | "experiences"
    | "portfolio_links"
    | "certificates"
    | "public_contact"
    | "open_to_discovery"
  >
>;

export type ChatHistoryRole = "user" | "assistant";

export interface ChatHistoryItem {
  role: ChatHistoryRole;
  content: string;
}

export interface ChatRequest {
  message: string;
  history?: ChatHistoryItem[]; // maks. 6 pesan, stateless
}

export type AgentToolName =
  | "search_competitions"
  | "search_jobs"
  | "analyze_skill_gap"
  | "search_lecturers"
  | "search_students"
  | "propose_profile_update";

export interface AgentStep {
  step: number;
  tool: AgentToolName;
  summary: string;
}

export interface ChatCompetitionItem {
  type: "competition";
  id: string;
  title: string;
  organizer: string;
  summary: string;
  deadline_at: string;
  deadline_label: string;
  team_mode_label: string;
  fee_text: string;
  registration_url: string;
}

export interface ChatJobItem {
  type: "job";
  id: string;
  title: string;
  company: string;
  kind: "job" | "internship";
  work_mode: "onsite" | "remote" | "hybrid";
  platform_origin: string;
  duration_or_location: string;
  application_url: string;
}

export interface ChatStudentItem {
  type: "student";
  id: string;
  name: string;
  study_program: string;
  semester: number;
  skills: string[];
  experiences?: string;
  portfolio_links?: PortfolioLink[];
  public_contact?: string;
}

export interface ChatLecturerItem {
  type: "lecturer";
  id: string;
  name: string;
  faculty: string;
  expertise: string[];
  experiences?: string;
  public_contact?: string;
  open_to_supervision: true;
}

export type ChatItem =
  | ChatCompetitionItem
  | ChatJobItem
  | ChatStudentItem
  | ChatLecturerItem;

export interface LearningRecommendation {
  skill: string;
  reason: string;
  suggestion: string;
}

export interface PendingAction {
  id: string;
  action_type: "update_profile";
  title: string;
  summary: string;
  proposed_payload: StudentProfilePatch;
  status: "pending" | "approved" | "rejected" | "expired";
}

export interface ChatResponse {
  answer: string;
  steps: AgentStep[];
  items: ChatItem[];
  learning_recommendations: LearningRecommendation[];
  pending_action?: PendingAction;
}

export type CompetitionStatus = "draft" | "published" | "rejected" | "archived";
export type CompetitionCategory =
  | "teknologi"
  | "bisnis"
  | "riset_kti"
  | "desain_media"
  | "sains_teknik"
  | "sosial_humaniora"
  | "umum";

export interface CompetitionRecord {
  id: string;
  title: string;
  organizer: string;
  category: CompetitionCategory;
  team_mode: "individual" | "team" | "both";
  team_label: string;
  level_label: string;
  tags: string[];
  fee_text: string;
  prize_text?: string;
  content: string;
  eligibility: string;
  eligibility_quote: string;
  campus_eligible: boolean;
  ai_confidence: number;
  review_hint?: string;
  source_url: string;
  registration_url?: string;
  guidebook_url?: string;
  deadline_at: string;
  deadline_label: string;
  status: CompetitionStatus;
  match_reason?: string;
}

export type JobStatus = "draft" | "published" | "archived";

export interface JobRecord {
  id: string;
  platform_origin: string;
  kind: "job" | "internship";
  source_url: string;
  application_url: string;
  title: string;
  company: string;
  location: string;
  work_mode: "onsite" | "remote" | "hybrid";
  duration_label?: string;
  compensation_label?: string;
  tags: string[];
  content: string;
  status: JobStatus;
  valid_until: string;
  valid_until_label: string;
  flagged_reason?: string;
  match_reason?: string;
}

export type BroadcastStatus = "queued" | "sending" | "sent" | "failed" | "skipped";
export type BroadcastDeliveryMode = "manual" | "bot";

export interface WhatsappBroadcastRecord {
  id: string;
  competition_id: string;
  competition_title: string;
  target_group_id: string;
  target_group_label: string;
  delivery_mode: BroadcastDeliveryMode;
  status: BroadcastStatus;
  status_meta: string;
  rendered_message: string;
  attempt_count: number;
  last_error?: string;
  scheduled_at: string;
  sent_at?: string;
}

export interface CrawlSourceRecord {
  id: number;
  slug: string;
  name: string;
  target_type: "job" | "competition";
  adapter_type: "search_api" | "json_api" | "rss" | "html_scraper" | "manual";
  base_url?: string;
  is_enabled: boolean;
  last_run_at?: string;
  last_status?: "ok" | "partial_error" | "failed";
  last_error?: string;
}

export type CrawlSeenDecision =
  | "pending"
  | "accepted"
  | "needs_review"
  | "rejected_expired"
  | "rejected_ineligible"
  | "rejected_not_opportunity"
  | "fetch_failed";

export interface CrawlSeenUrlRecord {
  url_hash: string;
  canonical_url: string;
  target_type: "job" | "competition";
  decision: CrawlSeenDecision;
  checked_at: string;
}

export interface StakeholderAccountRecord {
  id: string;
  organization_name: string;
  email: string;
  is_active: boolean;
  status_label: string;
  meta_label: string;
}

// =============================================================================
// UI-Extension Contracts (Desain Figma di luar kontrak docs/api.md v1)
// =============================================================================

/** UI-EXTENSION: Publikasi ilmiah dosen pada layar profile-lecturer-desktop */
export interface LecturerPublication {
  id: string;
  title: string;
  venue: string;
  year: number;
  reference: string;
  kind: "Paper" | "Artikel";
  url: string;
}

/** UI-EXTENSION: Profil pembimbingan dosen pada layar profile-lecturer-desktop */
export interface LecturerProfile {
  user_id: string;
  campus_staff_id: string;
  full_name: string;
  study_program_name: string;
  faculty: string;
  email: string;
  expertise: string[];
  experiences: string;
  public_contact: string;
  open_to_supervision: boolean;
  publications: LecturerPublication[];
  updated_at: string;
}

/** UI-EXTENSION: Profil Stakeholder (mode Perusahaan/Scouting vs Individu/Pemilik Proyek) */
export type StakeholderAccountType = "company" | "individual";

export interface StakeholderProfile {
  user_id: string;
  account_type: StakeholderAccountType;
  full_name: string;
  role_title: string;
  email: string;
  contact: string;
  location: string;
  // Diisi hanya ketika account_type === "company"
  company_name: string;
  company_industry: string;
  company_website: string;
  company_description: string;
  // Konteks kebutuhan SDM / proyek (opsional)
  project_summary: string;
  looking_for_skills: string[];
  is_verified: boolean;
  updated_at: string;
}

/** UI-EXTENSION: Layar register-desktop (Aktivasi Akun Kampus / Daftar Mitra Eksternal) */
export interface RegisterCampusPayload {
  email: string;
  campus_id: string;
  password: string;
}

export interface RegisterPartnerPayload {
  organization_name: string;
  email: string;
  pic_name: string;
  notes: string;
  password: string;
}

/** UI-EXTENSION: Daftar Crawl Job aktif pada admin-crawler-desktop */
export interface CrawlJobRunRecord {
  id: string;
  name: string;
  target: "competition" | "job";
  source_label: string;
  schedule: string;
  keywords: string[];
  url_limit: number;
  status: "running" | "completed" | "failed";
  meta_text: string;
}

/** UI-EXTENSION: Panel Pengaturan Sistem pada admin-settings-desktop */
export interface SystemSettingsConfig {
  llm_base_url: string;
  llm_model: string;
  llm_api_key_masked: string;
  llm_timeout_seconds: number;
  auto_publish_threshold: number;
  wa_require_approval: boolean;
  wa_delivery_mode: BroadcastDeliveryMode;
  wa_group_id: string;
  crawler_max_urls_per_source: number;
  crawler_default_schedule: string;
  crawler_daily_enabled: boolean;
}

// =============================================================================
// Browser-only In-Memory Chat Thread Model (Stateless terhadap Server)
// =============================================================================

export interface ChatTurnMessage {
  id: string;
  role: ChatHistoryRole;
  content: string;
  created_at: string;
  steps?: AgentStep[];
  items?: ChatItem[];
  learning_recommendations?: LearningRecommendation[];
  pending_action?: PendingAction;
}

export interface ChatThread {
  id: string;
  title: string;
  bucket: "Hari Ini" | "7 Hari Terakhir";
  owner_role: Exclude<UserRole, "admin_cdc">;
  messages: ChatTurnMessage[];
}
