// White-box tests for the application's core wiring: the browser entry
// point (main.tsx), the App shell, the shared query client's retry rule,
// the fetch wrapper's error handling (lib/api.ts), the current-user query
// (hooks/useAuth.ts) and the administrator route guard.

import { render, renderHook, screen, waitFor } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import type { ReactNode } from 'react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import App from '@/App';
import { AdminRoute } from '@/components/layout/ProtectedRoute';
import { authKeys, useCurrentUser } from '@/hooks/useAuth';
import { api, ApiRequestError } from '@/lib/api';
import { queryClient } from '@/lib/queryClient';
import type { UserRead } from '@/types/api';

function respond(body: unknown, status = 200, statusText = '') {
  const text = typeof body === 'string' ? body : JSON.stringify(body);
  return new Response(status === 204 ? null : text, { status, statusText });
}

beforeEach(() => {
  vi.restoreAllMocks();
});

describe('main.tsx', () => {
  afterEach(() => {
    vi.doUnmock('react-dom/client');
    vi.resetModules();
    document.body.innerHTML = '';
  });

  it('mounts the app into #root in strict mode', async () => {
    const renderRoot = vi.fn();
    const createRoot = vi.fn(() => ({ render: renderRoot }));
    vi.doMock('react-dom/client', () => ({ createRoot }));
    document.body.innerHTML = '<div id="root"></div>';

    await import('@/main');

    expect(createRoot).toHaveBeenCalledWith(document.getElementById('root'));
    expect(renderRoot).toHaveBeenCalledTimes(1);
    const [element] = renderRoot.mock.calls[0] as [{ props: { children: { type: unknown } } }];
    expect(element.props.children.type).toBe(App);
  });
});

describe('App', () => {
  it('sends a visitor with no session to the welcome page', async () => {
    vi.spyOn(globalThis, 'fetch').mockResolvedValue(respond({ detail: 'Not authenticated' }, 401));
    window.history.pushState({}, '', '/');

    render(<App />);

    expect(
      await screen.findByRole('heading', { level: 1, name: /File better bugs/ }),
    ).toBeInTheDocument();
    expect(window.location.pathname).toBe('/welcome');
    queryClient.clear();
  });
});

describe('queryClient', () => {
  const retry = queryClient.getDefaultOptions().queries!.retry as (
    count: number,
    error: Error,
  ) => boolean;

  it('never retries an ended session', () => {
    expect(retry(0, new ApiRequestError(401, 'Not authenticated'))).toBe(false);
  });

  it('retries any other failure once', () => {
    expect(retry(0, new ApiRequestError(500, 'boom'))).toBe(true);
    expect(retry(0, new Error('offline'))).toBe(true);
    expect(retry(1, new Error('offline'))).toBe(false);
  });

  it('never retries a mutation', () => {
    expect(queryClient.getDefaultOptions().mutations!.retry).toBe(false);
  });
});

describe('api', () => {
  async function failure(response: Response): Promise<ApiRequestError> {
    vi.spyOn(globalThis, 'fetch').mockResolvedValue(response);
    try {
      await api.get('/anything');
    } catch (error) {
      return error as ApiRequestError;
    }
    throw new Error('expected the request to fail');
  }

  it('uses the first validation message from a 422', async () => {
    const error = await failure(
      respond({ detail: [{ msg: 'Too short', loc: ['body', 'x'] }] }, 422, 'Unprocessable'),
    );

    expect(error.status).toBe(422);
    expect(error.message).toBe('Too short');
  });

  it.each([
    ['an empty validation list', respond({ detail: [] }, 422, 'Unprocessable')],
    ['a body without detail', respond({ other: 1 }, 500, 'Server Error')],
    ['a body that is not JSON', respond('<html>oops</html>', 502, 'Bad Gateway')],
  ])('falls back to the status text for %s', async (_case, response) => {
    const error = await failure(response);

    expect(error.message).toBe(response.statusText);
  });

  it('returns nothing for a 204', async () => {
    vi.spyOn(globalThis, 'fetch').mockResolvedValue(respond(null, 204));

    await expect(api.delete('/thing')).resolves.toBeUndefined();
  });

  it('sends no body for a PATCH or PUT without one, and JSON when given one', async () => {
    const fetchMock = vi.spyOn(globalThis, 'fetch').mockImplementation(async () => respond({}));

    await api.patch('/a');
    await api.put('/b');
    await api.patch('/c', { x: 1 });
    await api.put('/d', { y: 2 });

    const bodies = fetchMock.mock.calls.map(([, init]) => init?.body);
    expect(bodies).toEqual([undefined, undefined, '{"x":1}', '{"y":2}']);
  });
});

describe('useCurrentUser', () => {
  it('treats a failure other than 401 as a real error', async () => {
    vi.spyOn(globalThis, 'fetch').mockResolvedValue(
      respond({ detail: 'Database down' }, 500, 'Server Error'),
    );
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    const wrapper = ({ children }: { children: ReactNode }) => (
      <QueryClientProvider client={client}>{children}</QueryClientProvider>
    );

    const { result } = renderHook(() => useCurrentUser(), { wrapper });

    await waitFor(() => expect(result.current.isError).toBe(true));
    expect(result.current.error).toBeInstanceOf(ApiRequestError);
    expect((result.current.error as ApiRequestError).status).toBe(500);
  });
});

describe('AdminRoute', () => {
  it('shows the admin page to an administrator', () => {
    const client = new QueryClient();
    const admin: UserRead = {
      id: 'u1',
      email: 'boss@example.com',
      is_admin: true,
      created_at: '2026-01-01T00:00:00Z',
    };
    client.setQueryData(authKeys.me, admin);

    render(
      <QueryClientProvider client={client}>
        <MemoryRouter initialEntries={['/admin']}>
          <Routes>
            <Route element={<AdminRoute />}>
              <Route path="/admin" element={<p>Admin only</p>} />
            </Route>
          </Routes>
        </MemoryRouter>
      </QueryClientProvider>,
    );

    expect(screen.getByText('Admin only')).toBeInTheDocument();
  });
});
