import { render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { MemoryRouter } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { AppRouter } from '@/router';

function jsonResponse(body: unknown, status = 200) {
  return new Response(JSON.stringify(body), { status });
}

function signedInAs(isAdmin: boolean | null) {
  return vi.spyOn(globalThis, 'fetch').mockImplementation(async (url, init) => {
    const path = String(url);
    if (path.endsWith('/auth/logout') && init?.method === 'POST') {
      return new Response(null, { status: 204 });
    }
    if (path.endsWith('/auth/me')) {
      return isAdmin === null
        ? jsonResponse({ detail: 'Not authenticated' }, 401)
        : jsonResponse({
            id: 'u1',
            email: 'kartik@example.com',
            is_admin: isAdmin,
            created_at: '2026-01-01T00:00:00Z',
          });
    }
    if (path.endsWith('/analytics/missing-fields')) {
      return jsonResponse({ analysed_reports: 0, fields: [] });
    }
    if (path.includes('/admin/')) return jsonResponse([]);
    return jsonResponse({ items: [], total: 0 });
  });
}

function renderAt(path: string) {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false }, mutations: { retry: false } },
  });
  return render(
    <QueryClientProvider client={queryClient}>
      <MemoryRouter initialEntries={[path]}>
        <AppRouter />
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

describe('Signed-in shell', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it('shows the navigation and the signed-in user', async () => {
    // Arrange
    signedInAs(false);

    // Act
    renderAt('/');

    // Assert
    const [nav] = await screen.findAllByRole('navigation', { name: 'Main' });
    if (!nav) throw new Error('No main navigation');
    for (const label of ['Dashboard', 'New report', 'History', 'Analytics', 'GitHub']) {
      expect(within(nav).getByRole('link', { name: label })).toBeInTheDocument();
    }
    expect(screen.getByText('kartik@example.com')).toBeInTheDocument();
  });

  it('hides the Admin link from an ordinary user', async () => {
    // Arrange
    signedInAs(false);

    // Act
    renderAt('/');

    // Assert: US-03 criterion 3
    await screen.findAllByRole('navigation', { name: 'Main' });
    expect(screen.queryByRole('link', { name: 'Admin' })).not.toBeInTheDocument();
  });

  it('shows the Admin link to an administrator', async () => {
    // Arrange
    signedInAs(true);

    // Act
    renderAt('/');

    // Assert: US-03 criterion 3
    expect((await screen.findAllByRole('link', { name: 'Admin' }))[0]).toHaveAttribute(
      'href',
      '/admin',
    );
    expect(screen.getByText('Administrator')).toBeInTheDocument();
  });

  it('sends an ordinary user away from the admin page', async () => {
    // Arrange
    signedInAs(false);

    // Act
    renderAt('/admin');

    // Assert
    expect(await screen.findByRole('heading', { name: /Welcome back/ })).toBeInTheDocument();
    expect(screen.queryByRole('heading', { name: 'Admin' })).not.toBeInTheDocument();
  });

  it('sends a visitor from / to the landing page', async () => {
    // Arrange
    signedInAs(null);

    // Act
    renderAt('/');

    // Assert
    expect(
      await screen.findByRole('heading', { level: 1, name: /File better bugs/ }),
    ).toBeInTheDocument();
  });

  it('sends a visitor from a private page to sign in', async () => {
    // Arrange
    signedInAs(null);

    // Act
    renderAt('/reports');

    // Assert
    expect(await screen.findByRole('heading', { name: 'Welcome back' })).toBeInTheDocument();
  });

  it('signs out and returns to the landing page', async () => {
    // Arrange
    const fetchSpy = signedInAs(false);
    renderAt('/');
    const user = userEvent.setup();

    // Act
    await user.click(await screen.findByRole('button', { name: 'Sign out' }));

    // Assert
    await waitFor(() =>
      expect(fetchSpy.mock.calls.some(([url]) => String(url).endsWith('/auth/logout'))).toBe(true),
    );
    expect(
      await screen.findByRole('heading', { level: 1, name: /File better bugs/ }),
    ).toBeInTheDocument();
  });
});
