export type Lang = 'en' | 'hi';

// `en` holds short, simple words (Hinglish where an ASHA would say it that way).
const en = {
  'app.name': 'ASHA Voice',
  loading: 'Ruko...',
  retry: 'Phir try karo',
  copy: 'Copy',
  copied: 'Copied',

  'pill.ok': 'Theek hai',
  'pill.check': 'Check karo',
  'pill.notFound': 'Nahi mila',
  'pill.required': 'Zaroori hai, nahi bola',
  'pill.edited': 'Aapne badla',
  'pill.due': 'Due today',
  'pill.overdue': 'Overdue',
  'pill.later': 'Later',

  'home.visitDay': 'Visit day {day}',
  'home.mother': 'Maa: {name}',
  'home.dueDate': 'Tareekh: {date}',
  'home.start': 'Visit shuru karo',
  'home.error': 'List nahi mil payi.',
  'home.empty': 'Abhi koi visit nahi hai.',

  back: 'Peeche',
  'demo.notice': 'Demo mode: ye nakli jawab hai, aapke recap se nahi bana.',

  'recap.title': 'Recap',
  'recap.label': 'Visit recap',
  'recap.placeholder': 'Boliye ya likhiye',
  'recap.check': 'Check recap',
  'recap.sampleButton': 'Try a sample recap',
  'recap.sample':
    'Aaj ghar gayi thi. Bachcha doodh achhe se pee raha hai. Naal sookhi hai. Bachche ka vajan 2.8 nahi 3.2 kilo hai. Temperature 98.6 hai.',
  'recap.waiting': 'Check ho raha hai, thoda ruko...',
  'recap.cancel': 'Cancel',
  'recap.errorRateLimit': 'Thodi der ruko, {seconds} second baad phir try karo',
  'recap.errorFailed': 'Check nahi ho paya. Phir try karo.',
  'recap.notFound': 'Ye baby list me nahi hai.',

  'output.title': 'Copy',
  'output.placeholder': 'Ye screen agle step me.',
  'week.title': 'Is hafte',
  'week.placeholder': 'Ye screen agle step me.',
};

export type TranslationKey = keyof typeof en;

// TODO(verify): Hindi text. These keys show the English text until a Hindi speaker writes them.
const hi: Record<TranslationKey, string> = { ...en };

export const dictionaries: Record<Lang, Record<TranslationKey, string>> = { en, hi };

// Language is fixed to English for now. Hindi switching is a later task.
let currentLang: Lang = 'en';

export function setLang(lang: Lang): void {
  currentLang = lang;
}

/** Look up a string. `{name}` placeholders are filled from `params`. */
export function t(
  key: TranslationKey,
  params: Record<string, string | number> = {},
  lang: Lang = currentLang,
): string {
  return dictionaries[lang][key].replace(/\{(\w+)\}/g, (match, name: string) =>
    name in params ? String(params[name]) : match,
  );
}
