// Shared test helpers: a fake backend behind `fetch` that records every
// call, and a way to render a page at a route with a fresh query client.
// Never hot-reloaded, so Fast Refresh's one-kind-of-export rule does not apply.
/* eslint-disable react-refresh/only-export-components */

import { render } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import type { ReactElement } from 'react';
import { MemoryRouter, Route, Routes, useLocation } from 'react-router-dom';
import { vi } from 'vitest';

export interface Call {
  method: string;
  path: string;
  body: unknown;
}

/** Returns the response for one request: a plain value is sent as 200 JSON,
 * a Response is sent as is, and undefined is a 404. A promise is awaited
 * first, so a test can hold a request pending or make it fail. */
export type Handler = (method: string, path: string, body: unknown) => unknown;

export function json(body: unknown, status = 200): Response {
  return new Response(status === 204 ? null : JSON.stringify(body), { status });
}

export function fakeApi(handler: Handler): Call[] {
  const calls: Call[] = [];
  vi.spyOn(globalThis, 'fetch').mockImplementation(async (url, init) => {
    const path = String(url);
    const method = init?.method ?? 'GET';
    // An upload's FormData is kept as it is, so a test can read the file.
    const body =
      init?.body instanceof FormData
        ? init.body
        : init?.body
          ? JSON.parse(init.body as string)
          : undefined;
    calls.push({ method, path, body });
    const result = await handler(method, path, body);
    if (result instanceof Response) return result;
    if (result === undefined) return json({ detail: 'Not Found' }, 404);
    return json(result);
  });
  return calls;
}

/** The current path, rendered so a test can see where a page navigated. */
function WhereAmI() {
  return <p data-testid="location">{useLocation().pathname}</p>;
}

export function renderAt(
  pattern: string,
  entry: string | { pathname: string; state?: unknown },
  element: ReactElement,
) {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false }, mutations: { retry: false } },
  });
  return render(
    <QueryClientProvider client={queryClient}>
      <MemoryRouter initialEntries={[entry]}>
        <Routes>
          <Route path={pattern} element={element} />
          <Route path="*" element={<WhereAmI />} />
        </Routes>
      </MemoryRouter>
    </QueryClientProvider>,
  );
}
