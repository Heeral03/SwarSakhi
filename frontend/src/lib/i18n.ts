export type Lang = 'en' | 'hi';

// `en` holds short, simple words (Hinglish where an ASHA would say it that way).
const en = {
  'app.name': 'ASHA Voice',
  loading: 'Ruko...',
  retry: 'Phir try karo',
  copy: 'Copy',

  'pill.ok': 'Theek hai',
  'pill.check': 'Check karo',
  'pill.notFound': 'Nahi mila',
  'pill.required': 'Zaroori hai, nahi bola',
  'pill.edited': 'Aapne badla',
  'pill.accepted': 'Aapne maana',
  'pill.skipped': 'Nahi liya',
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
    'Aaj ghar gayi thi. Bachcha doodh achhe se pee raha hai. Naal sookhi hai. Bachche ka vajan 2.8 nahi 3.2 kilo hai. Temperature 98.6 hai. Maa ko zyada bleeding nahi hai.',
  'recap.waiting': 'Check ho raha hai, thoda ruko...',
  'recap.cancel': 'Cancel',
  'recap.errorRateLimit': 'Thodi der ruko, {seconds} second baad phir try karo',
  'recap.errorFailed': 'Check nahi ho paya. Phir try karo.',
  'recap.notFound': 'Ye baby list me nahi hai.',

  'review.summary': '{count} cheezein check karni hain',
  'review.remaining': '{count} cheezein baaki hain',
  'review.confirm': 'Confirm karo',
  'review.saving': 'Save ho raha hai...',
  'review.saveError': 'Save nahi hua. Check karke phir try karo.',
  'review.alreadySaved': 'Ye visit pehle se save hai.',
  'saved.title': 'Save ho gaya',
  'saved.nextVisit': 'Agli visit',
  'saved.noLaterVisit': 'Is ke baad koi visit tay nahi hai.',
  'saved.copyBlocks': 'Copy blocks',
  'saved.home': 'Home',
  'saved.loadError': 'Save ho gaya hai, par details nahi mil payi.',
  'review.formError': 'Form nahi mil paya.',

  'field.youSaid': 'Aapne kaha:',
  'field.fullSentence': 'Poora sentence:',
  'field.accept': 'Sahi hai',
  'field.speak': 'Boliye',
  'field.notTaken': 'Nahi liya',
  'field.pickYesNo': "Ab 'Hai' ya 'Nahi hai' chuniye.",
  'field.numberNotFound': 'Number nahi mila',
  'field.numberCheckFailed': 'Number check nahi ho paya. Phir try karo.',
  'yesno.present': 'Hai',
  'yesno.absent': 'Nahi hai',
  'yesno.unknown': 'Pata nahi',
  'field.noValue': '—',
  'field.change': 'Badlo',
  'field.inputLabel': '{label}: boliye ya likhiye',
  'field.save': 'Save',
  'field.cancel': 'Cancel',
  'field.chooseNumber': 'Sahi number chuniye:',
  'field.notSaid': 'Recap me ye nahi mila.',
  'field.requiredHelp': 'Ye zaroori hai. Boliye ya likhiye.',
  'field.reasonCode': 'Code: {code}',

  // TODO(verify): an ASHA or Hindi speaker should check these sentences.
  'warning.number_not_in_quote': 'Number aapke shabdon me nahi mila.',
  'warning.multiple_numbers': 'Ek se zyada number mile. Sahi number chuniye.',
  'warning.number_not_found': 'Number nahi mila. Number boliye ya likhiye.',
  'warning.negation_next_to_quote': "Paas me 'nahi' jaisa shabd hai. Matlab check karo.",
  'warning.negation_in_next_sentence': "Agla vakya 'nahi' jaise shabd se shuru hota hai.",
  'warning.negation_in_other_clause': "Isi vakya ke doosre hisse me 'nahi' jaisa shabd hai.",
  'warning.polarity_missing': 'Haan ya nahi saaf nahi hai. Check karo.',
  'warning.polarity_absent_without_negation': "App ne 'nahi' samjha, par shabdon me 'nahi' nahi mila.",
  'warning.polarity_present_with_negation': "App ne 'haan' samjha, par shabdon me 'nahi' hai.",
  'warning.quote_in_multiple_sentences': 'Ye baat ek se zyada vakya me hai. Check karo.',
  'warning.not_snapped': 'Poora vakya alag nahi ho paya. Recap se milaiye.',
  'warning.unit_mismatch': 'Unit alag lag raha hai, dekho',
  'warning.number_out_of_range': 'Ye number bahut alag hai, dekho',
  'warning.unknown': 'Ise ek baar check karo.',

  'cleared.no_quote': 'App aapke shabd nahi dikha paya, isliye khali rakha.',
  'cleared.quote_too_short': 'Shabd bahut kam the, isliye khali rakha.',
  'cleared.quote_not_found': 'App ke shabd recap me nahi mile, isliye khali rakha.',

  'output.title': 'Copy',
  'output.copied': 'Copy ho gaya',
  'output.copyFailed': 'Copy nahi hua. Text ko daba kar copy karo.',
  'output.copyAll': 'Sab copy karo',
  'output.todo': 'Aage ka kaam',
  'output.notTaken': '{label}: nahi liya',
  'output.accepted': "{label}: flag ke saath 'Sahi hai' kiya ({value})",
  'output.acceptedEmpty': '{label}: AI ko nahi mila, aapne khali maana',
  'output.loadError': 'Copy blocks nahi mil paye.',
  'week.title': 'Is hafte',
  'week.placeholder': 'Ye screen agle step me.',
};

export type TranslationKey = keyof typeof en;

// TODO(verify): Hindi text. These keys show the English text until a Hindi speaker writes them.
const hi: Record<TranslationKey, string> = { ...en };

export const dictionaries: Record<Lang, Record<TranslationKey, string>> = { en, hi };

// Language is fixed to English for now. Hindi switching is a later task.
let currentLang: Lang = 'en';

export function getLang(): Lang {
  return currentLang;
}

export function setLang(lang: Lang): void {
  currentLang = lang;
}

// Field names come from the rules file through GET /api/form, so they are not listed again
// here. Add an entry only to replace a rules label in one language (for example Hindi).
const fieldLabels: Record<Lang, Record<string, string | undefined>> = { en: {}, hi: {} };

export function fieldLabel(id: string, rulesLabel: string, lang: Lang = currentLang): string {
  return fieldLabels[lang][id] ?? rulesLabel;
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
