/* The new-baby form. The server checks all of this again and has the final say. */
import type { TranslationKey } from './i18n';
import { getLang, t } from './i18n';
import type { BabySex, DeliveryPlace, HomeNames, Me, PlaceNames } from './types';

export interface RegisterForm {
  motherName: string;
  babyName: string;
  /** The same names in the other script. Optional. */
  motherNameOther: string;
  babyNameOther: string;
  /** null = not tapped; saved as "not told". */
  sex: BabySex | null;
  birthDate: string; // YYYY-MM-DD, or empty
  place: DeliveryPlace | null;
  /** null = not touched, so the ASHA's village is shown. */
  village: string | null;
  note: string;
  twin: boolean;
  twinOrder: 1 | 2 | null;
  /** Set when the baby is added from a mother's profile, or she picks the woman. */
  motherId: number | null;
}

export const EMPTY_REGISTRATION: RegisterForm = {
  motherName: '', babyName: '', motherNameOther: '', babyNameOther: '', sex: null, birthDate: '', place: null, village: null, note: '',
  twin: false, twinOrder: null, motherId: null,
};

// The same limits as the backend (services/registration.py).
export const MAX_AGE_DAYS = 60;
export const HBNC_LAST_DAY = 42;
export const MAX_NAME = 80;
export const MAX_NOTE = 200;
const LONG_NUMBER = /\p{Nd}(?:[\s\-.()+/]*\p{Nd}){8,}/u;

/** The phone's date as YYYY-MM-DD. */
export function todayIso(now = new Date()): string {
  const two = (n: number) => String(n).padStart(2, '0');
  return `${now.getFullYear()}-${two(now.getMonth() + 1)}-${two(now.getDate())}`;
}

export function addDays(iso: string, days: number): string {
  const [year, month, day] = iso.split('-').map(Number);
  return todayIso(new Date(year, month - 1, day + days));
}

/** Whole days from birth to today; negative for a date still to come. */
export function ageInDays(birth: string, today = todayIso()): number | null {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(birth)) return null;
  // UTC on both sides, so a clock change cannot make a day 23 hours long.
  return Math.round((Date.parse(`${today}T00:00:00Z`) - Date.parse(`${birth}T00:00:00Z`)) / 86_400_000);
}

export type FormField = 'motherName' | 'babyName' | 'motherNameOther' | 'babyNameOther' | 'birthDate' | 'twinOrder' | 'place' | 'village' | 'note';
export interface Problem {
  key: TranslationKey;
  max?: number;
}

export function textProblem(value: string, max: number): Problem | undefined {
  if (LONG_NUMBER.test(value)) return { key: 'register.longNumber' };
  if ([...value.trim()].length > max) return { key: 'register.tooLong', max };
  return undefined;
}

/** What stops Save, by field. Empty when it can be saved. */
export function formProblems(form: RegisterForm, today = todayIso()): Partial<Record<FormField, Problem>> {
  const age = ageInDays(form.birthDate, today);
  const all: Partial<Record<FormField, Problem | undefined>> = {
    motherName: form.motherName.trim() ? textProblem(form.motherName, MAX_NAME) : { key: 'register.needMother' },
    babyName: textProblem(form.babyName, MAX_NAME),
    motherNameOther: textProblem(form.motherNameOther, MAX_NAME),
    babyNameOther: textProblem(form.babyNameOther, MAX_NAME),
    birthDate:
      age === null ? { key: 'register.needDate' }
        : age < 0 ? { key: 'register.future' }
          : age > MAX_AGE_DAYS ? { key: 'register.tooOld' } : undefined,
    twinOrder: form.twin && !form.twinOrder ? { key: 'register.needTwinOrder' } : undefined,
    place: form.place ? undefined : { key: 'register.needPlace' },
    village: textProblem(form.village ?? '', MAX_NAME),
    note: textProblem(form.note, MAX_NOTE),
  };
  return Object.fromEntries(Object.entries(all).filter(([, problem]) => problem));
}

/**
 * The baby's name, or "<mother>'s baby" when none was given (the stored name stays empty).
 * A twin always carries its number, so a visit is not recorded for the wrong one.
 */
export function babyName(baby: Named): string {
  const name = babyGiven(baby) || t('baby.of', { mother: motherName(baby) });
  return baby.twin_order ? t('baby.twin', { name, order: baby.twin_order }) : name;
}

type Named = HomeNames & {
  baby_name: string; mother_name: string; twin_order?: number | null; baby_sex?: string | null;
};

/* Names as shown: the spelling for the chosen language where there is one (the server sends
   it), else the one stored name. Nothing is transliterated. */
export const motherName = (baby: HomeNames & { mother_name: string }): string =>
  baby.mother_display_name || baby.mother_name;

export const babyGiven = (baby: HomeNames & { baby_name: string }): string =>
  baby.baby_name ? baby.display_name || baby.baby_name : '';

export const villageName = (baby: HomeNames & { village: string }): string => baby.display_village || baby.village;

export const womanName = (woman: PlaceNames & { name: string }): string => woman.display_name || woman.name;

export const womanVillage = (woman: PlaceNames & { village: string }): string =>
  woman.display_village || woman.village;

/** The ASHA's own details are held across a language switch, so both spellings are used here. */
export const ashaName = (asha: Me): string =>
  (getLang() === 'hi' ? asha.name_hi : asha.name_en) || asha.name;

export const ashaVillage = (asha: Me): string =>
  (getLang() === 'hi' ? asha.village_hi : asha.village_en) || asha.village_or_ward;

/** Lists lead with the mother's name: it is how the ASHA knows the house. A twin keeps its number. */
export function motherTitle(baby: Named): string {
  const name = motherName(baby);
  return baby.twin_order ? t('baby.twin', { name, order: baby.twin_order }) : name;
}

/** "Baby: Munni", or daughter / son / baby when no name was given. */
export function babyWord(baby: Pick<Named, 'baby_name' | 'baby_sex' | 'display_name'>): string {
  if (baby.baby_name) return t('baby.named', { name: babyGiven(baby) });
  return t(baby.baby_sex === 'girl' ? 'baby.girl' : baby.baby_sex === 'boy' ? 'baby.boy' : 'baby.newborn');
}
