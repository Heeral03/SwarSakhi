export type Lang = 'en' | 'hi';

export const dictionaries = {
  en: {
    today_visits: "Today's visits",
    speak_recap: 'Speak your recap',
    review: 'Review',
    copy: 'Copy',
    save: 'Save',
    next_visit: 'Next visit',
    missing_info: 'Missing information',
  },
  hi: {
    today_visits: 'आज की विज़िट',
    speak_recap: 'बोलकर लिखें',
    review: 'जाँचें',
    copy: 'कॉपी करें',
    save: 'सहेजें',
    next_visit: 'अगली विज़िट',
    missing_info: 'छूटी हुई जानकारी',
  },
} as const;

export type TranslationKey = keyof (typeof dictionaries)['en'];

// Language is fixed to English for now. Hindi switching is a build-phase task.
let currentLang: Lang = 'en';

export function setLang(lang: Lang): void {
  currentLang = lang;
}

export function t(key: TranslationKey, lang: Lang = currentLang): string {
  return dictionaries[lang][key];
}
