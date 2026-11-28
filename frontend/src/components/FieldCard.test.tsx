import { cleanup, fireEvent, render, screen } from '@testing-library/react';
import { useState } from 'react';
import { afterEach, expect, test, vi } from 'vitest';
import { api } from '../lib/api';
import type { Fix } from '../lib/review';
import type { ExtractedField } from '../lib/types';
import FieldCard from './FieldCard';

afterEach(cleanup);

const weight: ExtractedField = {
  id: 'baby_weight',
  value: '3.2',
  quote: 'vajan 2.8 nahi 3.2 kilo',
  display_text: 'Bachche ka vajan 2.8 nahi 3.2 kilo hai.',
  sentence_text: 'Bachche ka vajan 2.8 nahi 3.2 kilo hai.',
  polarity: null,
  status: 'verified_exact',
  reason: null,
  warnings: ['multiple_numbers'],
};

/** Holds the fix the way the Review page does. */
function Card({ field, kind = 'number' }: { field: ExtractedField; kind?: 'text' | 'number' }) {
  const [fix, setFix] = useState<Fix>();
  return (
    <FieldCard label="Field" unit={kind === 'number' ? 'kg' : ''} field={field} kind={kind}
      yesNo={false} required={false} fix={fix} onFix={setFix} />
  );
}

test('FieldCard shows the words the ASHA said, labelled', () => {
  const cord = { ...weight, value: 'Naal sookhi hai.', quote: 'sookhi hai',
    display_text: 'Naal sookhi hai.', sentence_text: 'Naal sookhi hai.', warnings: [] };
  render(<Card field={cord} kind="text" />);
  expect(screen.getByText(/Aapne kaha:.*sookhi hai/)).toBeTruthy();
  expect(screen.getByText('Theek hai')).toBeTruthy();
});

test('words cut from the value show in the full sentence, with the kept part in bold', () => {
  const cut = { ...weight, value: 'doodh pee raha hai', quote: 'doodh pee raha hai',
    display_text: 'doodh pee raha hai', sentence_text: 'doodh pee raha hai, par achhe se nahi.', warnings: [] };
  const { container } = render(<Card field={cut} kind="text" />);
  expect(container.textContent).toContain('Poora sentence: doodh pee raha hai, par achhe se nahi.');
  expect(container.querySelector('strong')?.textContent).toBe('doodh pee raha hai');
  expect(screen.queryByText(/Aapne kaha:/)).toBeNull(); // same as the value: not shown again
});

test('the same words are never shown three times', () => {
  const same = { ...weight, value: 'Naal sookhi hai.', quote: 'Naal sookhi hai',
    display_text: 'Naal sookhi hai.', sentence_text: 'Naal sookhi hai.', warnings: [] };
  const { container } = render(<Card field={same} kind="text" />);
  expect(container.textContent?.match(/Naal sookhi hai/g)).toHaveLength(1);
});

test('tapping a number button sets that value and marks the field as changed', async () => {
  vi.spyOn(api, 'parseNumber').mockResolvedValue({ numbers: ['2.8'], checks: { '2.8': [] } });
  render(<Card field={weight} />);
  expect(screen.getByTestId('value').textContent).toBe('3.2 kg');

  fireEvent.click(screen.getByRole('button', { name: '2.8' }));
  await screen.findByText('Aapne badla');

  expect(screen.getByTestId('value').textContent).toBe('2.8 kg');
  expect(screen.getByText('Aapne badla')).toBeTruthy();
  expect(screen.queryByText('Check karo')).toBeNull();
  expect(screen.getByRole('button', { name: '2.8' }).getAttribute('aria-pressed')).toBe('true');
});

test('"Sahi hai" accepts the value as it is', () => {
  render(<Card field={weight} />);
  fireEvent.click(screen.getByRole('button', { name: 'Sahi hai' }));
  expect(screen.getByText('Aapne maana')).toBeTruthy();
  expect(screen.getByTestId('value').textContent).toBe('3.2 kg');
});
