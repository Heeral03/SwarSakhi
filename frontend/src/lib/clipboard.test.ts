import { afterEach, expect, test, vi } from 'vitest';
import { copyText } from './clipboard';

function setClipboard(value: unknown) {
  Object.defineProperty(navigator, 'clipboard', { value, configurable: true });
}
const setExec = (result: boolean) => {
  const exec = vi.fn(() => {
    seen = (document.querySelector('textarea') as HTMLTextAreaElement | null)?.value;
    return result;
  });
  document.execCommand = exec;
  return exec;
};
let seen: string | undefined;

afterEach(() => setClipboard(undefined));

test('uses the clipboard API when it is there', async () => {
  const writeText = vi.fn().mockResolvedValue(undefined);
  setClipboard({ writeText });
  const exec = setExec(true);
  expect(await copyText('abc')).toBe(true);
  expect(writeText).toHaveBeenCalledWith('abc');
  expect(exec).not.toHaveBeenCalled();
});

test.each([
  ['missing', undefined],
  ['blocked', { writeText: vi.fn().mockRejectedValue(new Error('denied')) }],
])('falls back to a hidden textarea when the API is %s', async (_name, clipboard) => {
  setClipboard(clipboard);
  const exec = setExec(true);
  expect(await copyText('line 1\nline 2')).toBe(true);
  expect(exec).toHaveBeenCalledWith('copy');
  expect(seen).toBe('line 1\nline 2');
  expect(document.querySelector('textarea')).toBeNull(); // cleaned up
});

test('says false when neither way works', async () => {
  setExec(false);
  expect(await copyText('abc')).toBe(false);
});
