import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { describe, expect, it, vi, beforeEach } from 'vitest';
import Register from '@/pages/Register';
import { COMMON_MESSAGE, EMAIL_MESSAGE, PATTERN_MESSAGE, passwordProblem } from '@/lib/password';

function renderRegister() {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false }, mutations: { retry: false } },
  });
  return render(
    <QueryClientProvider client={queryClient}>
      <MemoryRouter initialEntries={['/register']}>
        <Routes>
          <Route path="/register" element={<Register />} />
          <Route path="/login" element={<div>Login page</div>} />
        </Routes>
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

describe('Register', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it('rejects a password under 8 characters before submitting', async () => {
    // Arrange
    renderRegister();
    const user = userEvent.setup();

    // Act
    await user.type(screen.getByLabelText('Email'), 'new@example.com');
    await user.type(screen.getByLabelText('Password'), 'short1');
    await user.click(screen.getByRole('button', { name: 'Create account' }));

    // Assert
    expect(await screen.findByText('Password must be at least 8 characters')).toBeInTheDocument();
  });

  it('refuses a common password before sending anything', async () => {
    const fetchSpy = vi.spyOn(globalThis, 'fetch');
    renderRegister();
    const user = userEvent.setup();

    await user.type(screen.getByLabelText('Email'), 'new@example.com');
    await user.type(screen.getByLabelText('Password'), '12345678');
    await user.type(screen.getByLabelText('Confirm Password'), '12345678');
    await user.click(screen.getByRole('button', { name: 'Create account' }));

    expect(await screen.findByText(COMMON_MESSAGE)).toBeInTheDocument();
    expect(fetchSpy).not.toHaveBeenCalled();
  });

  it("shows the server's reason when it refuses the password", async () => {
    vi.spyOn(globalThis, 'fetch').mockResolvedValue(
      new Response(JSON.stringify({ detail: [{ msg: COMMON_MESSAGE }] }), { status: 422 }),
    );
    renderRegister();
    const user = userEvent.setup();

    await user.type(screen.getByLabelText('Email'), 'new@example.com');
    await user.type(screen.getByLabelText('Password'), 'blue-river-42-lamp');
    await user.type(screen.getByLabelText('Confirm Password'), 'blue-river-42-lamp');
    await user.click(screen.getByRole('button', { name: 'Create account' }));

    expect(await screen.findByText(COMMON_MESSAGE)).toBeInTheDocument();
  });

  it('shows "Account already exists" when the server returns 409', async () => {
    // Arrange
    vi.spyOn(globalThis, 'fetch').mockResolvedValue(
      new Response(JSON.stringify({ detail: 'Account already exists' }), { status: 409 }),
    );
    renderRegister();
    const user = userEvent.setup();

    // Act
    await user.type(screen.getByLabelText('Email'), 'taken@example.com');
    await user.type(screen.getByLabelText('Password'), 'correct-horse-battery-staple');
    await user.type(screen.getByLabelText('Confirm Password'), 'correct-horse-battery-staple');
    await user.click(screen.getByRole('button', { name: 'Create account' }));

    // Assert
    expect(await screen.findByText('Account already exists')).toBeInTheDocument();
  });

  it('navigates to /login after a successful registration', async () => {
    // Arrange
    vi.spyOn(globalThis, 'fetch').mockResolvedValue(
      new Response(
        JSON.stringify({ id: '1', email: 'new@example.com', created_at: '2026-01-01T00:00:00Z' }),
        { status: 201 },
      ),
    );
    renderRegister();
    const user = userEvent.setup();

    // Act
    await user.type(screen.getByLabelText('Email'), 'new@example.com');
    await user.type(screen.getByLabelText('Password'), 'correct-horse-battery-staple');
    await user.type(screen.getByLabelText('Confirm Password'), 'correct-horse-battery-staple');
    await user.click(screen.getByRole('button', { name: 'Create account' }));

    // Assert
    await waitFor(() => expect(screen.getByText('Login page')).toBeInTheDocument());
  });
});

describe('passwordProblem', () => {
  it.each([
    ['12345678', 'weak@example.com', COMMON_MESSAGE],
    ['PassWord123', 'weak@example.com', COMMON_MESSAGE],
    ['aaaaaaaa', 'weak@example.com', PATTERN_MESSAGE],
    ['lmnopqrs', 'weak@example.com', PATTERN_MESSAGE],
    ['98765432', 'weak@example.com', PATTERN_MESSAGE],
    ['Kartik.Shah2026', 'kartik.shah@example.com', EMAIL_MESSAGE],
    ['blue-river-42-lamp', 'weak@example.com', null],
    ['13572468', 'weak@example.com', null],
    ['lab-coat-mornings', 'ab@example.com', null],
  ])('%s for %s gives %s', (password, email, expected) => {
    expect(passwordProblem(password, email)).toBe(expected);
  });
});
