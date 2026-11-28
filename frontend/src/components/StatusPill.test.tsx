import { cleanup, render, screen } from '@testing-library/react';
import { afterEach, expect, test } from 'vitest';
import StatusPill, { type PillStatus } from './StatusPill';

afterEach(cleanup);

const expected: Record<PillStatus, string> = {
  ok: 'Theek hai',
  check: 'Check karo',
  notFound: 'Nahi mila',
  required: 'Zaroori hai, nahi bola',
  edited: 'Aapne badla',
  accepted: 'Aapne maana',
  skipped: 'Nahi liya',
  due: 'Due today',
  overdue: 'Overdue',
  later: 'Later',
};

test.each(Object.entries(expected))('StatusPill %s shows "%s"', (status, text) => {
  render(<StatusPill status={status as PillStatus} />);
  expect(screen.getByText(text)).toBeTruthy();
});
