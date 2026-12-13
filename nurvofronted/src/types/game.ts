/** 'user' is the existing B2C client — the default every account starts on. */
export type UserRole = 'user' | 'student' | 'teacher' | 'admin'

export interface User {
  id: string
  email: string
  name: string | null
  picture_url: string | null
  role: UserRole
}

/** A row in the admin user table — User plus the signup date, which only admins see. */
export interface AdminUser extends User {
  created_at: string
}

/** A class as its owning teacher sees it. */
export interface TeacherClass {
  id: string
  name: string
  description: string | null
  invite_code: string
  created_at: string
  member_count: number
}

/** A class as a student who joined it sees it. */
export interface StudentClass {
  id: string
  name: string
  teacher_name: string | null
  joined_at: string
}

/** A student in a teacher's roster. completed_count is bounded by joined_at. */
export interface ClassRosterEntry {
  id: string
  name: string | null
  email: string
  joined_at: string
  completed_count: number
}

/** What a teacher can download for a class. */
export type ExportKind = 'gradebook' | 'transcripts' | 'handbook'

/** A completed session in a history or roster-drilldown list. */
export interface SessionSummary {
  id: string
  difficulty: ScenarioDifficulty
  completed_at: string | null
  overall_score: number
  level_label: string
}

/** An assignment as its teacher sees it, with how many students have completed it. */
export interface Assignment {
  id: string
  title: string
  topic: string
  difficulty: ScenarioDifficulty
  due_at: string | null
  created_at: string
  completed_by: number
}

/** One student's progress on an assignment, in the teacher's completion view. */
export interface AssignmentCompletion {
  id: string
  name: string | null
  email: string
  attempts: number
  best_score: number | null
}

/** An assignment as an assigned student sees it, with their own progress. */
export interface StudentAssignment {
  id: string
  title: string
  topic: string
  difficulty: ScenarioDifficulty
  due_at: string | null
  class_id: string
  class_name: string
  my_attempts: number
  my_best_score: number | null
}

/** A student's own standing in a class — anonymized, only their own row. */
export interface Leaderboard {
  my_rank: number
  total_students: number
  my_best_score: number | null
}

export interface PatientProfile {
  name: string
  age: number
  gender: string
  diagnosis: string
  medications: string[]
  medical_history: string[]
  allergies: string[]
}

export interface PainDetails {
  location: string
  severity: number
  type: string
  duration: string
  onset: string
  aggravating_factors: string[]
  relieving_factors: string[]
  associated_symptoms: string[]
}

export interface FamilyMember {
  name: string
  gender: string
  relationship: string
  personality: string
  emotional_state: string
  interjection_triggers: string[]
}

export interface VitalSigns {
  temperature_c: number
  heart_rate: number
  respiratory_rate: number
  systolic_bp: number
  diastolic_bp: number
  spo2: number
}

/** Ward/bed, the triggering event and latest vitals — what the ISBAR rubric checks the record against. */
export interface ClinicalContext {
  scenario_title: string
  ward: string
  bed: string
  hospital_day: string
  event: string
  event_time: string
  vital_signs: VitalSigns
  key_findings: string[]
}

export interface CorrectAnswers {
  expected_info_gathered: string[]
  ideal_empathy_phrases: string[]
  ideal_questioning_sequence: string[]
  family_calming_strategies: string[]
}

export interface Scenario {
  id: string
  patient_profile: PatientProfile
  pain_details: PainDetails
  clinical_context?: ClinicalContext
  family_members: FamilyMember[]
  communication_challenges: string[]
  correct_answers: CorrectAnswers
  time_limit_seconds: number
  created_at: string
  background_image_url?: string | null
}

export type FamilySender = 'family_0' | 'family_1' | 'family_2'

// A conversation target the nurse can select. 'all' is a UI-only broadcast
// sentinel that expands to patient + every family member when a message is sent.
export type TargetId = 'patient' | FamilySender | 'all'

export function isFamilySender(s: string): s is FamilySender {
  return s === 'family_0' || s === 'family_1' || s === 'family_2'
}

export function familyDisplayIndex(s: FamilySender): number {
  const raw = s.split('_')[1]
  const parsed = Number.parseInt(raw ?? '0', 10)
  return Number.isNaN(parsed) ? 0 : parsed
}

export function genderAvatar(gender: string | null | undefined): string {
  const normalized = (gender ?? '').trim().toLowerCase()
  if (['男', '男性', 'male', 'm'].includes(normalized)) return String.fromCodePoint(0x1f468)
  if (['女', '女性', 'female', 'f'].includes(normalized)) return String.fromCodePoint(0x1f469)
  return String.fromCodePoint(0x1f9d1)
}

export interface ChatMessage {
  id: string
  sender: 'patient' | FamilySender | 'nurse'
  content: string
  timestamp: string
  elapsed_seconds: number
  is_interjection: boolean
  is_proactive?: boolean
  audio_base64?: string
}

export interface PatientRecord {
  session_id: string
  content: string
  submitted_at: string
  time_remaining_seconds: number
}

export interface DimensionScores {
  empathy: number
  guided_questioning: number
  family_calming: number
  info_gathering: number
  response_fluency: number
}

export interface KeyMoment {
  elapsed_seconds: number
  message_id: string
  quality: 'good' | 'needs_improvement'
  description: string
}

export type SbarRating = 'complete' | 'partial' | 'missing'

export interface SbarItem {
  rating: SbarRating
  feedback: string
}

export interface SbarAnalysis {
  situation: SbarItem
  background: SbarItem
  assessment: SbarItem
  recommendation: SbarItem
}

export interface IsbarItem {
  score: number // 0-20
  evidence_quotes: string[]
  missing_elements: string[]
  feedback: string
}

export type IsbarKey = 'I' | 'S' | 'B' | 'A' | 'R'

/** ISBAR review of the nurse's record; total_score is computed by the server. */
export type IsbarEvaluation = Record<IsbarKey, IsbarItem> & {
  hallucination_flags: string[]
  total_score: number // 0-100
}

export interface JseItem {
  score: number // 1-5
  positive_quotes: string[]
  negative_quotes: string[]
  feedback: string
}

export type JseKey = 'perspective_taking' | 'compassionate_care' | 'standing_in_shoes'

/** Jefferson empathy (three core factors) judged from the dialogue. */
export type JseEvaluation = Record<JseKey, JseItem> & { total_score: number } // 3-15

export interface CoachingSummary {
  strengths: string
  actionable_improvements: string
}

/**
 * New sessions carry isbar/jse/coaching (overall_score = ISBAR total); sessions scored
 * before the ISBAR change carry dimension_scores instead. Views pick the layout by
 * which is present.
 */
export interface ScoreResult {
  session_id: string
  overall_score: number
  level_label: string
  dimension_scores: DimensionScores | null
  strengths: string[]
  improvements: string[]
  key_moments: KeyMoment[]
  sbar_analysis?: SbarAnalysis | null
  isbar_evaluation?: IsbarEvaluation | null
  jse_evaluation?: JseEvaluation | null
  coaching_summary?: CoachingSummary | null
}

export const ISBAR_SECTIONS: { key: IsbarKey; label: string }[] = [
  { key: 'I', label: '身分確認' },
  { key: 'S', label: '現況' },
  { key: 'B', label: '背景' },
  { key: 'A', label: '評估' },
  { key: 'R', label: '建議' },
]

export const JSE_FACETS: { key: JseKey; label: string }[] = [
  { key: 'perspective_taking', label: '觀點取替' },
  { key: 'compassionate_care', label: '慈悲關懷' },
  { key: 'standing_in_shoes', label: '設身處地' },
]

export const DIMENSION_LABELS: Record<keyof DimensionScores, string> = {
  empathy: '同理心',
  guided_questioning: '引導式提問',
  family_calming: '家屬安撫',
  info_gathering: '資訊採集',
  response_fluency: '回應流暢度',
}

/** Legacy five-dimension scores as radar axes (0-100). */
export function dimensionAxes(scores: DimensionScores): { label: string; value: number; max: number }[] {
  return (Object.keys(DIMENSION_LABELS) as (keyof DimensionScores)[]).map((key) => ({
    label: DIMENSION_LABELS[key],
    value: scores[key],
    max: 100,
  }))
}

export const SBAR_SECTIONS: { key: keyof SbarAnalysis; letter: string; label: string }[] = [
  { key: 'situation', letter: 'S', label: '情境' },
  { key: 'background', letter: 'B', label: '背景' },
  { key: 'assessment', letter: 'A', label: '評估' },
  { key: 'recommendation', letter: 'R', label: '建議' },
]

export const SBAR_RATING_LABEL: Record<SbarRating, string> = {
  complete: '完整',
  partial: '部分',
  missing: '缺漏',
}

/** The player's most recent completed session (GET /api/score/latest). */
export interface LatestRecord {
  session_id: string
  difficulty: ScenarioDifficulty
  completed_at: string
  overall_score: number
  level_label: string
  dimension_scores: DimensionScores | null
  improvements: string[]
  sbar_analysis: SbarAnalysis | null
  isbar_evaluation?: IsbarEvaluation | null
  jse_evaluation?: JseEvaluation | null
  coaching_summary?: CoachingSummary | null
}

/** One completed session in `GET /api/history` (newest first). */
export interface HistoryItem {
  session_id: string
  difficulty: string
  completed_at: string
  patient_name: string
  patient_diagnosis: string
  overall_score: number
  level_label: string
  jse_total?: number | null // null for sessions scored before the ISBAR change
}

/** `GET /api/history/{session_id}` — a past report with its full scorecard. */
export interface HistoryDetail {
  session_id: string
  difficulty: string
  completed_at: string
  patient_name: string
  patient_diagnosis: string
  score: ScoreResult
}

export interface GameSession {
  session_id: string
  scenario: Scenario
  conversation_history: ChatMessage[]
  current_target: 'patient' | FamilySender
  start_time: string
  status: 'briefing' | 'playing' | 'recording' | 'scoring' | 'completed'
}

export type ScenarioDifficulty = 'easy' | 'medium' | 'hard'

export type GameStatus =
  | 'idle'
  | 'generating'
  | 'briefing'
  | 'playing'
  | 'recording'
  | 'scoring'
  | 'completed'
  | 'error'

export interface ScenarioGenerateResponse {
  session_id: string
  scenario: Scenario
}

export interface WsNpcMessage {
  type: 'npc_message'
  sender: 'patient' | FamilySender
  content: string
  audio_base64?: string
  message_id: string
  elapsed_seconds: number
  is_interjection?: boolean
  is_proactive?: boolean
}

export type WsActivityKind =
  | 'typing_start'
  | 'typing_end'
  | 'audio_start'
  | 'audio_end'
  | 'connection_resumed'

export interface WsActivityMessage {
  type: 'activity'
  kind: WsActivityKind
}

export interface WsNpcAudioMessage {
  type: 'npc_audio'
  message_id: string
  audio_base64: string
}

export interface WsTypingMessage {
  type: 'typing'
  sender: 'patient' | FamilySender
}

export interface WsTimerMessage {
  type: 'timer_update'
  remaining_seconds: number
}

export interface WsTimerExpired {
  type: 'timer_expired'
  message: string
}

export interface WsErrorMessage {
  type: 'error'
  message: string
  /** 後端目前固定附帶；未附帶時視為不可重試 */
  retryable?: boolean
}

export type WsServerMessage =
  | WsNpcMessage
  | WsNpcAudioMessage
  | WsTypingMessage
  | WsTimerMessage
  | WsTimerExpired
  | WsErrorMessage

export interface WsNurseMessage {
  type: 'nurse_message'
  // Everyone the sentence is said to. Sent once, so it is recorded once; the server
  // has each target reply in turn.
  targets: ('patient' | FamilySender)[]
  content: string
}
