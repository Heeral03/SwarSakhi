/* No screen test may reach a real server. A call that a test forgot to fake fails here,
   quietly and the same way every time, instead of reaching a backend that happens to run. */
import { beforeEach, vi } from 'vitest';

beforeEach(() => {
  vi.stubGlobal('fetch', vi.fn(async (url: unknown) => {
    throw new Error(`a test tried to reach the network: ${String(url)}`);
  }));
});
