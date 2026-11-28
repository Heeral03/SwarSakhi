import { afterEach, expect, test, vi } from 'vitest';
import { dictionaries, fieldLabel, getLang, setLang, t } from './i18n';

afterEach(() => {
  setLang('hi');
  vi.restoreAllMocks();
});

test('Hindi is the default and both languages have every key with the same placeholders', () => {
  expect(getLang()).toBe('hi');
  const holes = (text: string) => (text.match(/\{\w+\}/g) ?? []).sort().join();
  for (const [key, english] of Object.entries(dictionaries.en)) {
    const hindi = dictionaries.hi[key as keyof typeof dictionaries.en];
    expect(hindi, key).toBeTruthy();
    expect(holes(hindi), key).toBe(holes(english));
  }
});

test('every Hindi string except names and symbols is in Devanagari', () => {
  const latinOnly = Object.entries(dictionaries.hi).filter(([, text]) => !/[\u0900-\u097F]/.test(text));
  // The brand's name and tagline stay exactly as its logo writes them.
  expect(latinOnly.map(([key]) => key).sort()).toEqual(['brand.logo', 'brand.tagline', 'lang.switch', 'login.title']);
});

test('the choice is saved, and blocked storage does not break the app', () => {
  setLang('en');
  expect(localStorage.getItem('asha.lang')).toBe('en');
  expect(t('back')).toBe('Back');
  vi.spyOn(Storage.prototype, 'setItem').mockImplementation(() => {
    throw new Error('blocked');
  });
  expect(() => setLang('hi')).not.toThrow();
  expect(t('back')).toBe('पीछे');
});

test('field labels use label_hi in Hindi and fall back to the label', () => {
  const field = { label: 'Cord', label_hi: 'नाल' };
  expect(fieldLabel(field, 'hi')).toBe('नाल');
  expect(fieldLabel(field, 'en')).toBe('Cord');
  expect(fieldLabel({ label: 'Cord' }, 'hi')).toBe('Cord');
});
