import { cleanup, render, screen } from '@testing-library/react';
import { afterEach, expect, test, vi } from 'vitest';
import { api } from '../lib/api';
import { t } from '../lib/i18n';
import SayList from './SayList';

afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
});

const field = (id: string, label_hi: string) => ({
  id, label: id, label_hi, kind: 'text' as const, required: false, unit: '', yes_no: false,
});

test('the memory list starts closed and follows the form list and order', async () => {
  vi.spyOn(api, 'form').mockResolvedValue([field('cord', 'x'), field('new_field', 'नया'), field('eyes', 'y')]);
  const { container } = render(<SayList visitDay={3} />);
  await screen.findByText(t('recap.whatToSay'));
  expect(container.querySelector('details')?.open).toBe(false);
  expect([...container.querySelectorAll('li')].map((li) => li.textContent)).toEqual([
    t('say.cord'), 'नया', t('say.eyes'), // an unknown field falls back to its rules label
  ]);
  expect(container.querySelectorAll('li svg[aria-hidden="true"]')).toHaveLength(3);
});
