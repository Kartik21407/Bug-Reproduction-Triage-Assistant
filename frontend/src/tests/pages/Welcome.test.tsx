import { render, screen } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { MemoryRouter } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import Welcome from '@/pages/Welcome';

function jsonResponse(body: unknown, status = 200) {
  return new Response(JSON.stringify(body), { status });
}

function renderWelcome() {
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={queryClient}>
      <MemoryRouter>
        <Welcome />
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

describe('Welcome', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it('introduces the product and offers sign up and sign in to a visitor', async () => {
    // Arrange
    vi.spyOn(globalThis, 'fetch').mockImplementation(async () =>
      jsonResponse({ detail: 'Not authenticated' }, 401),
    );

    // Act
    renderWelcome();

    // Assert
    expect(
      screen.getByRole('heading', { level: 1, name: /File better bugs, triaged before they land/ }),
    ).toBeInTheDocument();
    for (const feature of ['Smart Triage', 'Duplicate Detection', 'Generated Reports']) {
      expect(screen.getByRole('heading', { name: feature })).toBeInTheDocument();
    }
    expect(await screen.findByRole('link', { name: /Sign up/ })).toHaveAttribute(
      'href',
      '/register',
    );
    expect(screen.getByRole('link', { name: 'Sign in' })).toHaveAttribute('href', '/login');
    expect(screen.getByRole('link', { name: /Get Started/ })).toHaveAttribute('href', '/register');
  });

  it('shows the four steps of the flow in order', () => {
    // Arrange
    vi.spyOn(globalThis, 'fetch').mockImplementation(async () => jsonResponse({}, 401));

    // Act
    renderWelcome();

    // Assert
    const steps = screen.getAllByRole('listitem').map((item) => item.textContent);
    expect(steps.filter((text) => /^0\d/.test(text ?? ''))).toEqual([
      '01Submit',
      '02Review',
      '03Triage',
      '04Export',
    ]);
  });

  it('offers the dashboard to someone already signed in', async () => {
    // Arrange
    vi.spyOn(globalThis, 'fetch').mockImplementation(async () =>
      jsonResponse({
        id: 'u1',
        email: 'me@example.com',
        is_admin: false,
        created_at: '2026-01-01T00:00:00Z',
      }),
    );

    // Act
    renderWelcome();

    // Assert
    expect(await screen.findByRole('link', { name: /Open dashboard/ })).toHaveAttribute(
      'href',
      '/',
    );
    expect(screen.queryByRole('link', { name: 'Sign in' })).not.toBeInTheDocument();
  });
});
