export type Lang = 'en' | 'hi';

const en = {
  'lang.switch': 'हिन्दी',
  'loading': 'Please wait…',
  'retry': 'Try again',
  'copy': 'Copy',

  'pill.ok': 'Fine',
  'pill.check': 'Check',
  'pill.notFound': 'Not found',
  'pill.required': 'Needed',
  'pill.edited': 'You changed',
  'pill.accepted': 'You accepted',
  'pill.skipped': 'Not taken',
  'pill.due': 'Today',
  'pill.overdue': 'Late',
  'pill.later': 'Later',
  'pill.empty': 'Not said',

  'login.title': 'ASHA Voice',
  'login.help': 'Pick your name and enter your PIN',
  'login.demo': 'This is a demo. It holds only made-up data.',
  'login.demoPins': 'Demo PINs',
  'login.erase': 'Erase',
  'login.entered': '{count} of 4 digits entered',
  'login.checking': 'Checking…',
  'login.wrong': 'Wrong name or PIN. Try again.',
  'login.locked': 'Too many wrong PINs. Try again after {minutes} minutes.',
  'login.failed': 'Could not log in. Try again.',
  'login.noAccounts': 'No demo names found.',
  'top.logout': 'Log out',
  'top.logoutFailed': 'Could not log out. Try again.',
  'auth.loadFailed': 'Could not reach the server. Try again.',
  'home.title': 'Whose home today?',
  'home.visitDay': 'Visit day {day}',
  'home.mother': 'Mother: {name}',
  'home.error': 'Could not get the list.',
  'home.empty': 'No visits now.',

  'back': 'Back',
  'demo.notice': 'Demo: this answer is made up. It did not come from your words.',

  'recap.title': 'Say today\'s visit',
  'recap.label': 'Visit recap',
  'recap.placeholder': 'Speak or type',
  'recap.check': 'Check',
  'recap.sampleButton': 'Fill a sample',
  'recap.waiting': 'Checking, please wait…',
  'recap.cancel': 'Stop',
  'recap.errorRateLimit': 'Please wait {seconds} seconds, then try again.',
  'recap.errorFailed': 'Could not check. Try again.',
  'recap.notFound': 'This baby is not in the list.',
  'recap.whatToSay': 'What to say',
  'say.baby_weight': 'Weight',
  'say.baby_temperature': 'Baby\'s fever',
  'say.feeding': 'Feeding',
  'say.cord': 'Cord',
  'say.eyes': 'Eyes',
  'say.activity': 'Movement and cry',
  'say.baby_danger_signs': 'Danger signs',
  'say.mother_bleeding': 'Mother\'s bleeding',
  'say.mother_temperature': 'Mother\'s fever',
  'say.mother_general': 'Mother\'s health',
  'say.advice_given': 'Advice you gave',
  'say.referral_noted': 'Referral',

  'review.summary': '{count} things to look at',
  'review.remaining': '{count} left',
  'review.confirm': 'Confirm',
  'review.saving': 'Saving…',
  'review.saveError': 'Not saved. Try again.',
  'review.alreadySaved': 'This visit is already saved.',
  'review.formError': 'Could not get the form.',
  'review.title': 'Check',
  'review.summaryOne': '1 thing to look at',
  'review.allGood': 'All fine',
  'review.groupLook': 'Look at these first',
  'review.groupFine': 'All fine ({count})',
  'review.groupUnsaid': 'Not said, optional ({count})',
  'review.dangerNote': 'Check that every danger sign you said is here.',
  'sign.label': 'Add another danger sign',
  'sign.add': 'Add',
  'sign.addedByYou': 'Added by you',
  'sign.remove': 'Remove',
  'sign.tooLong': 'Too long. Keep it to {max} letters.',
  'sign.pending': 'Press Add to keep what you wrote, or empty the box.',
  'sign.conflict': 'You added a danger sign, so the answer cannot be No. Tap Yes, or remove your sign.',
  'saved.title': 'Saved',
  'saved.nextVisit': 'Next visit',
  'saved.noLaterVisit': 'No visit is planned after this one.',
  'saved.copyBlocks': 'Copy',
  'saved.home': 'Home',
  'saved.loadError': 'Saved, but the details did not load.',

  'field.youSaid': 'You said:',
  'field.fullSentence': 'Full sentence:',
  'field.accept': 'Correct',
  'field.speak': 'Speak',
  'field.notTaken': 'Not taken',
  'field.pickYesNo': 'Now tap Yes or No.',
  'field.numberNotFound': 'No number found',
  'field.numberCheckFailed': 'Could not check the number. Try again.',
  'yesno.present': 'Yes',
  'yesno.absent': 'No',
  'yesno.unknown': 'Not known',
  'field.change': 'Change',
  'field.inputLabel': '{label}: speak or type',
  'field.save': 'Keep',
  'field.cancel': 'Leave it',
  'field.chooseNumber': 'Tap the right number:',
  'field.notSaid': 'This was not in your words.',
  'field.requiredHelp': 'This is needed.',

  'warning.number_not_in_quote': 'This number is not in your words.',
  'warning.multiple_numbers': 'More than one number. Tap the right one.',
  'warning.number_not_found': 'No number found.',
  'warning.negation_next_to_quote': 'A word like “no” is close by. Check.',
  'warning.negation_in_next_sentence': 'The next sentence starts with “no”. Check.',
  'warning.negation_in_other_clause': 'Another part of this sentence has “no”. Check.',
  'warning.polarity_missing': 'Yes or no is not clear.',
  'warning.polarity_absent_without_negation': 'The app understood “no”, but your words have no “no”.',
  'warning.polarity_present_with_negation': 'The app understood “yes”, but your words have “no”.',
  'warning.quote_in_multiple_sentences': 'This is in more than one sentence. Check.',
  'warning.not_snapped': 'Sentences could not be separated. Compare with your words.',
  'warning.unit_mismatch': 'The unit looks different. Check.',
  'warning.number_out_of_range': 'This number looks very different. Check.',
  'warning.unknown': 'Look at this once.',

  'cleared.no_quote': 'The app could not show your words, so it left this empty.',
  'cleared.quote_too_short': 'Too few words, so it was left empty.',
  'cleared.quote_not_found': 'The app\'s words were not in yours, so it left this empty.',

  'output.title': 'Copy',
  'output.copied': 'Copied',
  'output.copyFailed': 'Not copied. Press and hold the text to copy it.',
  'output.copyAll': 'Copy all',
  'output.todo': 'What is next',
  'output.notTaken': '{label}: not taken',
  'output.accepted': '{label}: you tapped Correct on a flag ({value})',
  'output.acceptedEmpty': '{label}: the AI did not find it, you accepted it as empty',
  'output.loadError': 'Could not get the copy text.',
  'week.title': 'This week',
  'week.placeholder': 'This page comes later.',
};

export type TranslationKey = keyof typeof en;

// Short, everyday Hindi. This is the default language.
// TODO(verify): a native Hindi speaker (ideally an ASHA worker) must review every string.
const hi: Record<TranslationKey, string> = {
  'lang.switch': 'English',
  'loading': 'रुकिए…',
  'retry': 'फिर करो',
  'copy': 'कॉपी करो',

  'pill.ok': 'ठीक है',
  'pill.check': 'देखो',
  'pill.notFound': 'नहीं मिला',
  'pill.required': 'ज़रूरी है',
  'pill.edited': 'आपने बदला',
  'pill.accepted': 'आपने माना',
  'pill.skipped': 'नहीं लिया',
  'pill.due': 'आज',
  'pill.overdue': 'देर हो गई',
  'pill.later': 'बाद में',
  'pill.empty': 'नहीं बोला',

  'login.title': 'आशा वॉइस',
  'login.help': 'अपना नाम चुनो और PIN डालो',
  'login.demo': 'यह डेमो है। यहाँ सिर्फ नकली डेटा है।',
  'login.demoPins': 'डेमो PIN',
  'login.erase': 'मिटाओ',
  'login.entered': '4 में से {count} अंक डले',
  'login.checking': 'जाँच हो रही है…',
  'login.wrong': 'नाम या PIN गलत है। फिर डालो।',
  'login.locked': 'बहुत बार गलत PIN डला। {minutes} मिनट बाद फिर करो।',
  'login.failed': 'लॉगिन नहीं हुआ। फिर करो।',
  'login.noAccounts': 'डेमो नाम नहीं मिले।',
  'top.logout': 'बाहर निकलो',
  'top.logoutFailed': 'बाहर नहीं निकल पाए। फिर करो।',
  'auth.loadFailed': 'सर्वर से जुड़ नहीं पाए। फिर करो।',
  'home.title': 'आज किसके घर जाना है?',
  'home.visitDay': 'विज़िट दिन {day}',
  'home.mother': 'माँ: {name}',
  'home.error': 'सूची नहीं मिली।',
  'home.empty': 'अभी कोई विज़िट नहीं है।',

  'back': 'पीछे',
  'demo.notice': 'डेमो: यह नकली जवाब है, आपकी बात से नहीं बना।',

  'recap.title': 'आज की विज़िट बोलो',
  'recap.label': 'विज़िट की बात',
  'recap.placeholder': 'बोलिए या लिखिए',
  'recap.check': 'जाँचो',
  'recap.sampleButton': 'नमूना भरो',
  'recap.waiting': 'जाँच हो रही है, थोड़ा रुकिए…',
  'recap.cancel': 'रोको',
  'recap.errorRateLimit': 'थोड़ा रुकिए। {seconds} सेकंड बाद फिर करो।',
  'recap.errorFailed': 'जाँच नहीं हो पाई। फिर करो।',
  'recap.notFound': 'यह बच्चा सूची में नहीं है।',
  'recap.whatToSay': 'क्या-क्या बोलना है',
  'say.baby_weight': 'वज़न',
  'say.baby_temperature': 'बच्चे का तापमान',
  'say.feeding': 'दूध पीना',
  'say.cord': 'नाल',
  'say.eyes': 'आँखें',
  'say.activity': 'हलचल और रोना',
  'say.baby_danger_signs': 'खतरे के निशान',
  'say.mother_bleeding': 'माँ का खून बहना',
  'say.mother_temperature': 'माँ का तापमान',
  'say.mother_general': 'माँ का हाल',
  'say.advice_given': 'आपने क्या सलाह दी',
  'say.referral_noted': 'रेफ़र की बात',

  'review.summary': '{count} चीज़ें देखनी हैं',
  'review.remaining': '{count} बाकी',
  'review.confirm': 'पक्का करो',
  'review.saving': 'सेव हो रहा है…',
  'review.saveError': 'सेव नहीं हुआ। फिर करो।',
  'review.alreadySaved': 'यह विज़िट पहले से सेव है।',
  'review.formError': 'फ़ॉर्म नहीं मिला।',
  'review.title': 'जाँचो',
  'review.summaryOne': '1 चीज़ देखनी है',
  'review.allGood': 'सब ठीक है',
  'review.groupLook': 'पहले ये देखो',
  'review.groupFine': 'सब ठीक है ({count})',
  'review.groupUnsaid': 'नहीं बोला, ज़रूरी नहीं ({count})',
  'review.dangerNote': 'जो भी खतरे के निशान आपने बोले, देखिए कि सब यहाँ हैं।',
  'sign.label': 'और खतरे का निशान जोड़ो',
  'sign.add': 'जोड़ो',
  'sign.addedByYou': 'आपने खुद जोड़ा',
  'sign.remove': 'हटाओ',
  'sign.tooLong': 'बहुत लंबा है। {max} अक्षर तक रखो।',
  'sign.pending': 'लिखी बात रखने के लिए ‘जोड़ो’ दबाओ, या डिब्बा खाली करो।',
  'sign.conflict': 'आपने खतरे का निशान जोड़ा है, इसलिए ‘नहीं है’ नहीं हो सकता। ‘है’ दबाओ, या जोड़ा हुआ निशान हटाओ।',
  'saved.title': 'हो गया',
  'saved.nextVisit': 'अगली विज़िट',
  'saved.noLaterVisit': 'इसके बाद कोई विज़िट तय नहीं है।',
  'saved.copyBlocks': 'कॉपी करो',
  'saved.home': 'होम',
  'saved.loadError': 'सेव हो गया है, पर जानकारी नहीं मिली।',

  'field.youSaid': 'आपने कहा:',
  'field.fullSentence': 'पूरा वाक्य:',
  'field.accept': 'सही है',
  'field.speak': 'बोलो',
  'field.notTaken': 'नहीं लिया',
  'field.pickYesNo': 'अब ‘है’ या ‘नहीं है’ दबाओ।',
  'field.numberNotFound': 'अंक नहीं मिला',
  'field.numberCheckFailed': 'अंक की जाँच नहीं हो पाई। फिर करो।',
  'yesno.present': 'है',
  'yesno.absent': 'नहीं है',
  'yesno.unknown': 'पता नहीं',
  'field.change': 'बदलो',
  'field.inputLabel': '{label}: बोलिए या लिखिए',
  'field.save': 'रखो',
  'field.cancel': 'रहने दो',
  'field.chooseNumber': 'सही अंक दबाओ:',
  'field.notSaid': 'आपकी बात में यह नहीं मिला।',
  'field.requiredHelp': 'यह ज़रूरी है।',

  'warning.number_not_in_quote': 'यह अंक आपके शब्दों में नहीं मिला।',
  'warning.multiple_numbers': 'एक से ज़्यादा अंक मिले। सही अंक दबाओ।',
  'warning.number_not_found': 'अंक नहीं मिला।',
  'warning.negation_next_to_quote': 'पास में ‘नहीं’ जैसा शब्द है। देखो।',
  'warning.negation_in_next_sentence': 'अगला वाक्य ‘नहीं’ जैसे शब्द से शुरू होता है। देखो।',
  'warning.negation_in_other_clause': 'इसी वाक्य के दूसरे हिस्से में ‘नहीं’ जैसा शब्द है। देखो।',
  'warning.polarity_missing': '‘है’ या ‘नहीं है’ साफ़ नहीं है।',
  'warning.polarity_absent_without_negation': 'ऐप ने ‘नहीं’ समझा, पर आपके शब्दों में ‘नहीं’ नहीं है।',
  'warning.polarity_present_with_negation': 'ऐप ने ‘है’ समझा, पर आपके शब्दों में ‘नहीं’ है।',
  'warning.quote_in_multiple_sentences': 'यह बात एक से ज़्यादा वाक्य में है। देखो।',
  'warning.not_snapped': 'वाक्य अलग नहीं हो पाए। अपनी बात से मिलाओ।',
  'warning.unit_mismatch': 'नाप अलग लग रहा है, देखो।',
  'warning.number_out_of_range': 'यह अंक बहुत अलग है, देखो।',
  'warning.unknown': 'इसे एक बार देखो।',

  'cleared.no_quote': 'ऐप आपके शब्द नहीं दिखा पाया, इसलिए खाली रखा।',
  'cleared.quote_too_short': 'शब्द बहुत कम थे, इसलिए खाली रखा।',
  'cleared.quote_not_found': 'ऐप के शब्द आपकी बात में नहीं मिले, इसलिए खाली रखा।',

  'output.title': 'कॉपी करो',
  'output.copied': 'कॉपी हो गया',
  'output.copyFailed': 'कॉपी नहीं हुआ। शब्दों को दबाकर रखो और कॉपी करो।',
  'output.copyAll': 'सब कॉपी करो',
  'output.todo': 'आगे का काम',
  'output.notTaken': '{label}: नहीं लिया',
  'output.accepted': '{label}: निशान वाली बात पर आपने ‘सही है’ दबाया ({value})',
  'output.acceptedEmpty': '{label}: AI को नहीं मिला, आपने खाली माना',
  'output.loadError': 'कॉपी के शब्द नहीं मिले।',
  'week.title': 'इस हफ़्ते',
  'week.placeholder': 'यह पन्ना बाद में बनेगा।',
};

export const dictionaries: Record<Lang, Record<TranslationKey, string>> = { en, hi };

const STORAGE_KEY = 'asha.lang';

/** The saved choice, or Hindi. Storage can be blocked, so every access is guarded. */
function savedLang(): Lang {
  try {
    return localStorage.getItem(STORAGE_KEY) === 'en' ? 'en' : 'hi';
  } catch {
    return 'hi';
  }
}

let currentLang: Lang = savedLang();

export function getLang(): Lang {
  return currentLang;
}

export function setLang(lang: Lang): void {
  currentLang = lang;
  try {
    localStorage.setItem(STORAGE_KEY, lang);
  } catch {
    // The choice then lasts only until the page is closed.
  }
}

/** Field names come from the rules (`label`, `label_hi`), so they are not listed again here. */
export function fieldLabel(
  field: { label: string; label_hi?: string },
  lang: Lang = currentLang,
): string {
  return (lang === 'hi' && field.label_hi) || field.label;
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
