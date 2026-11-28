import { cleanup, render, screen } from '@testing-library/react';
import { afterEach, expect, test } from 'vitest';
import StatusPill, { type PillStatus } from './StatusPill';

afterEach(cleanup);

// Hindi is the default language. Spelled out here so a changed word is noticed.
const expected: Record<PillStatus, string> = {
  ok: 'ठीक है',
  check: 'देखो',
  notFound: 'नहीं मिला',
  required: 'ज़रूरी है',
  edited: 'आपने बदला',
  accepted: 'आपने माना',
  skipped: 'नहीं लिया',
  empty: 'नहीं बोला',
  due: 'आज',
  overdue: 'देर हो गई',
  later: 'बाद में',
  done: 'हो गई',
  pending: 'विज़िट बाकी',
  allDone: 'सब पूरी',
  over42: '42 दिन पूरे',
  pregnant: 'गर्भवती',
  mother: 'प्रसव के बाद',
};

test.each(Object.entries(expected))('StatusPill %s shows "%s"', (status, text) => {
  render(<StatusPill status={status as PillStatus} />);
  expect(screen.getByText(text)).toBeTruthy();
});
