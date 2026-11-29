// Mirrors backend/app/schemas.py. Keep in sync by hand.

/** The names to show, in the language asked for. The other fields stay as stored. */
export interface HomeNames {
  /** The baby's given name in that language. */
  display_name?: string;
  mother_display_name?: string;
  display_village?: string;
}

/** The same for a woman or an ASHA. */
export interface PlaceNames {
  display_name?: string;
  display_village?: string;
}

/** The logged-in ASHA. */
export interface Me extends PlaceNames {
  name_hi?: string | null;
  name_en?: string | null;
  village_hi?: string | null;
  village_en?: string | null;
  asha_id: number;
  name: string;
  village_or_ward: string;
}

/** A demo login with its mock PIN, shown on the login screen. */
export interface DemoAccount extends Me {
  pin: string;
}

export type DeliveryType = 'institutional' | 'home';
export type DueState = 'overdue' | 'due' | 'later';

export type RecordStatus = 'pending' | 'all_done' | 'over_42';

/** One row of GET /api/households/records: every one of her babies. */
export interface RecordRow extends HomeNames {
  id: number;
  mother_name: string;
  baby_name: string;
  twin_order: number | null;
  mother_id?: number | null;
  baby_sex?: BabySex | null;
  birth_date?: string;
  age_days: number;
  status: RecordStatus;
  next_visit_day: number | null;
  next_visit_due: string | null;
  last_visit_day?: number | null;
  last_visit_on?: string | null;
}

/** One row of GET /api/households/{id}/visits, newest first. */
export interface SavedVisitRow {
  visit_id: number;
  visit_day: number;
  /** YYYY-MM-DD, the server's date. */
  saved_on: string;
  /** Fields that needed a look and were dealt with. null for visits saved before this was kept. */
  reviews_resolved: number | null;
}

/** One row of GET /api/reports/visits: a saved visit of the month. */
export interface ReportVisit extends HomeNames {
  visit_id: number;
  household_id: number;
  visit_day: number;
  saved_on: string; // YYYY-MM-DD
  mother_name: string;
  baby_name: string;
  twin_order: number | null;
}

/** GET /api/reports/monthly. Plain counts. */
export interface MonthlySummary {
  month: string; // YYYY-MM
  as_of: string; // the day "overdue now" was counted
  visits_done: number;
  overdue_now: number;
  babies_visited: number;
  danger_sign_present: number;
  with_not_taken: number;
}

/** One row of GET /api/households. */
export interface HouseholdSummary extends HomeNames {
  id: number;
  mother_name: string;
  baby_name: string;
  twin_order?: number | null;
  mother_id?: number | null;
  baby_sex?: BabySex | null;
  village: string;
  delivery_type: DeliveryType;
  age_days: number;
  next_visit_day: number;
  next_visit_due: string; // YYYY-MM-DD
  due_state: DueState;
}

export type BabySex = 'girl' | 'boy' | 'not_told';
export type DeliveryPlace = 'home' | 'institution';

/** POST /api/households. Nothing else is collected. */
export interface RegisterBaby {
  mother_name: string;
  baby_name: string;
  /** The same names in the other script, if she typed them. */
  mother_name_other?: string;
  baby_name_other?: string;
  baby_sex: BabySex;
  birth_date: string; // YYYY-MM-DD
  delivery_place: DeliveryPlace;
  village: string;
  family_note: string;
  twin: boolean;
  /** 1 or 2 for a twin, else null. */
  twin_order: 1 | 2 | null;
  /** Links the baby to this woman's profile. */
  mother_id?: number;
  /** "Another woman with the same name." */
  new_mother?: boolean;
}

/** One baby with the whole visit schedule. */
export interface BabyDetail extends
  Omit<RegisterBaby, 'twin' | 'twin_order' | 'mother_id' | 'new_mother' | 'mother_name_other' | 'baby_name_other'>,
  HomeNames {
  id: number;
  mother_id?: number | null;
  twin_order: number | null;
  age_days: number;
  /** Registered too old for any HBNC visit. */
  hbnc_closed: boolean;
  can_correct: boolean;
  visits: {
    visit_day: number;
    due_date: string;
    state: VisitState;
    /** The day it was saved. */
    done_on?: string | null;
    days_late?: number | null;
  }[];
}

/** One card of the Today page. */
export interface TodayCard extends HomeNames {
  household_id: number;
  mother_name: string;
  baby_name: string;
  twin_order: number | null;
  baby_sex: BabySex | null;
  village: string;
  age_days: number;
  visit_day: number;
  due_date: string;
  days_late: number;
  /** The record saved today. */
  visit_id: number | null;
}

/** GET /api/today. Each baby is in one list at most. */
export interface TodayView {
  /** The server's date in the app's time zone. */
  date: string;
  overdue: TodayCard[];
  due_today: TodayCard[];
  done_today: TodayCard[];
  coming: TodayCard[];
}

export type VerifyStatus = 'empty' | 'verified_exact' | 'cleared';
export type ClearReason = 'no_quote' | 'quote_too_short' | 'quote_not_found';
export type Polarity = 'present' | 'absent';

/** Warning codes the backend can send (verifier.py, snapping.py, extraction.py). */
export const WARNING_CODES = [
  'number_not_in_quote',
  'multiple_numbers',
  'number_not_found',
  'negation_next_to_quote',
  'negation_in_next_sentence',
  'negation_in_other_clause',
  'polarity_missing',
  'polarity_absent_without_negation',
  'polarity_present_with_negation',
  'quote_in_multiple_sentences',
  'not_snapped',
  'unit_mismatch',
  'number_out_of_range',
] as const;
export type WarningCode = (typeof WARNING_CODES)[number];

export interface ExtractedField {
  id: string;
  value: string | null;
  quote: string | null;
  /** The recap sentence to show. The quote when the recap could not be split. */
  display_text: string | null;
  /** The full sentence(s) holding the quote, so words cut from the value can be seen. */
  sentence_text: string | null;
  polarity: Polarity | null;
  status: VerifyStatus;
  reason: ClearReason | null;
  /** Usually WarningCode. A string, so an unknown new code is still shown as a flag. */
  warnings: string[];
}

export type GapKind = 'missing' | 'needs_check';

export interface Gap {
  field_key: string;
  kind: GapKind;
  message_key: string;
}

/** One row of GET /api/form, in government-form order. */
export interface FormField {
  id: string;
  label: string;
  label_hi?: string;
  kind: 'text' | 'number';
  required: boolean;
  /** From the rules, for example "kg". Empty for most fields. */
  unit: string;
  /** A yes/no field, answered "present" or "absent". */
  yes_no: boolean;
}

export type VisitState = 'done' | 'due_today' | 'overdue' | 'upcoming';

/** One add or remove of a danger sign she typed or dictated. */
export interface SignEvent {
  action: 'added' | 'removed';
  text: string;
  /** Its place in the list when it was added or removed. */
  index: number;
  /** The phone's clock, ISO 8601. */
  time: string;
}

export interface ConfirmField {
  id: string;
  value: string | null;
  number: string | null;
  polarity: Polarity | null;
  source: 'ai_verified' | 'accepted_flagged' | 'typed_edit' | 'dictated_fix' | 'skipped';
  /** "Sahi hai" on warnings raised by her own fix. */
  acknowledged: boolean;
  ai: Pick<ExtractedField, 'value' | 'quote' | 'polarity' | 'status' | 'reason' | 'warnings'>;
  /** Danger-sign field only. */
  added_signs?: string[];
  sign_events?: SignEvent[];
}

/** POST /api/visits/confirm */
export interface ConfirmRequest {
  household_id: number;
  visit_day: number;
  recap_text: string;
  fields: ConfirmField[];
  skipped: string[];
  ai_source: 'llm' | 'mock';
}

export interface ConfirmResponse {
  visit_id: number;
  next_visit_day: number | null;
  next_visit_date: string | null;
  next_visit_state: VisitState | null;
}

export interface SavedField {
  id: string;
  label: string;
  label_hi?: string;
  kind: 'text' | 'number';
  unit: string;
  yes_no: boolean;
  value: string | null;
  number: string | null;
  polarity: Polarity | null;
  quote: string | null;
  source: ConfirmField['source'] | null;
  status: string;
  added_signs?: string[];
}

/** GET /api/visits/{id} */
export interface SavedVisit extends HomeNames {
  id: number;
  household_id: number;
  mother_name: string;
  baby_name: string;
  twin_order?: number | null;
  visit_day: number;
  recap_text: string;
  saved_at: string | null;
  next_visit_day: number | null;
  next_visit_date: string | null;
  next_visit_state: VisitState | null;
  fields: SavedField[];
}

export interface Block {
  title: string;
  lines: string[];
  /** The lines joined, ready to copy. */
  text: string;
}

export interface FollowUpItem {
  kind: 'next_visit' | 'not_taken' | 'accepted_flag';
  field_id: string | null;
  label: string | null;
  value: string | null;
  visit_day: number | null;
  due_date: string | null;
  state: 'done' | 'due_today' | 'overdue' | 'upcoming' | null;
}

/** One "label | value" line of a card. */
export interface RecordLine {
  label: string;
  /** In the app's words. */
  value: string | null;
  /** Her words, quoted, as she said them. */
  words: string | null;
  words_caption: string | null;
  /** Nothing saved to show: grey. */
  blank: boolean;
  /** Monthly counts: without and with this visit. */
  compare: string[] | null;
}

export interface RecordSection {
  heading: string | null;
  columns: string[] | null;
  lines: RecordLine[];
}

/** One of the other records made from a saved visit. */
export interface RecordBlock {
  key: 'diary_line' | 'history_entry' | 'next_visit' | 'monthly_effect';
  /** The title, note, text and source labels come in the language asked for. */
  title: string;
  status: 'generated' | 'draft';
  /** What is copied, made by the server from `sections`. */
  text: string | null;
  sections: RecordSection[];
  /** The saved field ids whose values are in the text. */
  sources: string[];
  source_labels: string[];
  copyable: boolean;
  note: string | null;
  link: string | null;
}

/** What she said on the visit, as saved: at most 8 rows. */
export interface SummaryCard {
  title: string;
  lines: RecordLine[];
  /** What is copied: these rows. */
  text: string;
  more: number;
  more_note: string | null;
}

/** A form row the app does not hold and she has not answered. */
export interface StillToFill {
  key: string;
  label: string;
  type: 'number' | 'yes_no' | 'yes_no_na' | 'text';
}

/** One question she can answer, with her answer if she gave one. */
export interface FormQuestion extends StillToFill {
  /** The form's heading over the row. */
  group: string;
  unit: string | null;
  answer: string | null;
  answer_words: string | null;
}

export interface FormAnswerSaved {
  key: string;
  value: string | null;
  warnings: string[];
}

/** GET /api/visits/{id}/records */
export interface VisitRecords {
  visit_id: number;
  saved_on: string; // YYYY-MM-DD
  summary: SummaryCard;
  blocks: RecordBlock[];
  still_to_fill: StillToFill[];
  /** The keys of the short list not yet answered. */
  ask_now: string[];
  questions: FormQuestion[];
  extra_note: string | null;
  checks: string[];
}

/** GET /api/visits/{id}/output */
export interface VisitOutput extends HomeNames {
  visit_id: number;
  household_id: number;
  mother_name: string;
  baby_name: string;
  twin_order?: number | null;
  visit_day: number;
  blocks: Block[];
  follow_ups: FollowUpItem[];
}

/** POST /api/visits/extract */
export interface ExtractionResult {
  visit_day: number;
  fields: ExtractedField[];
  gaps: Gap[];
}

export type MotherStatus = 'pregnant' | 'mother';

/** One row of GET /api/mothers. */
export interface MotherRow extends PlaceNames {
  id: number;
  name: string;
  village: string;
  status: MotherStatus;
  /** Expected delivery date as entered, never worked out. */
  edd: string | null;
  baby_count: number;
}

export interface Pregnancy {
  id: number;
  registered_on: string;
  edd: string | null;
  delivery_date: string | null;
  delivery_place: DeliveryPlace | null;
}

export type MotherEntryKind = 'anc' | 'pnc';
export type BabyEntryKind = 'hbyc' | 'weight' | 'immunisation';
export type EntryKind = MotherEntryKind | BabyEntryKind;

/** One dated note. Nothing is worked out from it. */
export interface CareEntry {
  id: number;
  kind: EntryKind;
  entry_date: string;
  value: string | null;
  note: string;
  pregnancy_id?: number | null;
}

export interface MotherVisit extends HomeNames {
  visit_id: number;
  household_id: number;
  visit_day: number;
  saved_on: string;
  baby_name: string;
  twin_order: number | null;
}

export interface MotherDetail extends PlaceNames {
  id: number;
  name: string;
  village: string;
  note: string;
  status: MotherStatus;
  pregnancies: Pregnancy[]; // newest first
  babies: RecordRow[];
  entries: CareEntry[]; // newest first
  visits: MotherVisit[]; // newest first
}

/** Sent back when a name is already on the list, so she can say which woman it is. */
export interface MotherBrief extends PlaceNames {
  id: number;
  name: string;
  village: string;
  baby_count: number;
  pregnant: boolean;
}

export interface RegisterPregnancy {
  name: string;
  name_other?: string;
  village: string;
  note: string;
  edd: string | null;
  mother_id?: number;
  new_mother?: boolean;
}

export interface NewEntry {
  kind: EntryKind;
  entry_date: string;
  value: string;
  note: string;
}
