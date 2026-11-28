import { cleanup, fireEvent, render, screen } from '@testing-library/react';
import { useState } from 'react';
import { afterEach, expect, test } from 'vitest';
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

/** Holds the edit the way the Review page does. */
function Card({ field }: { field: ExtractedField }) {
  const [edit, setEdit] = useState<string>();
  return <FieldCard label="Weight" field={field} required={false} edit={edit} onEdit={setEdit} />;
}

test('FieldCard shows the words the ASHA said, labelled', () => {
  const cord = { ...weight, value: 'Naal sookhi hai.', quote: 'Naal sookhi', display_text: 'Naal sookhi hai.', warnings: [] };
  render(<Card field={cord} />);
  expect(screen.getByText(/Aapne kaha:.*Naal sookhi/)).toBeTruthy();
  expect(screen.getByText('Theek hai')).toBeTruthy();
});

test('tapping a number button sets that value and marks the field as changed', () => {
  render(<Card field={weight} />);
  expect(screen.getByText('Check karo')).toBeTruthy();
  expect(screen.getByText('3.2', { selector: 'span' })).toBeTruthy();

  fireEvent.click(screen.getByRole('button', { name: '2.8' }));

  expect(screen.getByText('2.8', { selector: 'span' })).toBeTruthy();
  expect(screen.getByText('Aapne badla')).toBeTruthy();
  expect(screen.queryByText('Check karo')).toBeNull();
  expect(screen.getByRole('button', { name: '2.8' }).getAttribute('aria-pressed')).toBe('true');
});
