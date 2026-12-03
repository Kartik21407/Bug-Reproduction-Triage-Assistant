// White-box tests for the remaining unreached paths of the smaller pages:
// load failures, a section still loading, singular wording, a server that
// cannot be reached on submit, and the "account created" notice.

import { screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import Analytics from '@/pages/Analytics';
import Dashboard from '@/pages/Dashboard';
import History from '@/pages/History';
import Login from '@/pages/Login';
import NewReport from '@/pages/NewReport';
import Register from '@/pages/Register';
import type { AnalyticsRead, UserRead } from '@/types/api';
import { fakeApi, json, renderAt } from '@/tests/helpers';

const NETWORK_DOWN = new TypeError('Failed to fetch');

const ME: UserRead = {
  id: 'u1',
  email: 'me@example.com',
  is_admin: false,
  created_at: '2026-01-01T00:00:00Z',
};

const ONE_REPORT: AnalyticsRead = {
  total_reports: 1,
  by_severity: [{ name: 'High', count: 1 }],
  by_category: [{ name: 'UI', count: 1 }],
  by_week: [{ week_start: '2026-11-23', count: 1 }],
};

describe('Dashboard, edge paths', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it('says the dashboard could not be loaded', async () => {
    fakeApi(() => json({ detail: 'boom' }, 500));

    renderAt('/', '/', <Dashboard />);

    expect(
      await screen.findByText('Could not load your dashboard. Try again.'),
    ).toBeInTheDocument();
  });

  it('greets without a name while the user is unknown, and waits for missing details', async () => {
    fakeApi((_method, path) => {
      if (path.endsWith('/auth/me')) return json({ detail: 'Not authenticated' }, 401);
      if (path.includes('/missing-fields')) return new Promise(() => {});
      return { items: [], total: 0 };
    });

    renderAt('/', '/', <Dashboard />);

    expect(await screen.findByRole('heading', { name: 'Welcome back' })).toBeInTheDocument();
    expect(screen.getByText('Counting missing details…')).toBeInTheDocument();
  });

  it('says missing details could not be loaded', async () => {
    fakeApi((_method, path) => {
      if (path.endsWith('/auth/me')) return ME;
      if (path.includes('/missing-fields')) return json({ detail: 'boom' }, 500);
      return { items: [], total: 0 };
    });

    renderAt('/', '/', <Dashboard />);

    expect(await screen.findByText('Could not load missing details.')).toBeInTheDocument();
  });
});

describe('Analytics, edge paths', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it('says the analytics could not be loaded', async () => {
    fakeApi(() => json({ detail: 'boom' }, 500));

    renderAt('/analytics', '/analytics', <Analytics />);

    expect(
      await screen.findByText('Could not load your analytics. Try again.'),
    ).toBeInTheDocument();
  });

  it('says "report" for one report, and when missing fields could not be loaded', async () => {
    fakeApi((_method, path) =>
      path.includes('/missing-fields') ? json({ detail: 'boom' }, 500) : ONE_REPORT,
    );

    renderAt('/analytics', '/analytics', <Analytics />);

    expect(await screen.findByText('Based on your 1 report.')).toBeInTheDocument();
    expect(
      await screen.findByText('Could not load missing fields. Try again.'),
    ).toBeInTheDocument();
  });
});

describe('History, edge paths', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it('says the reports could not be loaded', async () => {
    fakeApi(() => json({ detail: 'boom' }, 500));

    renderAt('/reports', '/reports', <History />);

    expect(await screen.findByText('Could not load your reports. Try again.')).toBeInTheDocument();
  });
});

describe('Login, edge paths', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it('confirms a new account after registration', async () => {
    fakeApi(() => undefined);

    renderAt('/login', { pathname: '/login', state: { justRegistered: true } }, <Login />);

    expect(screen.getByRole('status')).toHaveTextContent('Account created. Sign in to continue.');
  });

  it('says something went wrong when the server cannot be reached', async () => {
    vi.spyOn(globalThis, 'fetch').mockRejectedValue(NETWORK_DOWN);
    renderAt('/login', '/login', <Login />);
    const user = userEvent.setup();

    await user.type(screen.getByLabelText('Email'), 'me@example.com');
    await user.type(screen.getByLabelText('Password'), 'password123');
    await user.click(screen.getByRole('button', { name: 'Sign in' }));

    expect(await screen.findByText('Something went wrong. Try again.')).toBeInTheDocument();
  });
});

describe('Register, edge paths', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it('rejects an email that is not an email address', async () => {
    const calls = fakeApi(() => undefined);
    renderAt('/register', '/register', <Register />);
    const user = userEvent.setup();

    await user.type(screen.getByLabelText('Email'), 'not-an-email');
    await user.type(screen.getByLabelText('Password'), 'blue-river-42-lamp');
    await user.type(screen.getByLabelText('Confirm Password'), 'blue-river-42-lamp');
    await user.click(screen.getByRole('button', { name: 'Create account' }));

    expect(await screen.findByText('Enter a valid email address')).toBeInTheDocument();
    expect(screen.getByLabelText('Email')).toHaveAttribute('aria-describedby', 'email-error');
    expect(calls).toEqual([]);
  });

  it('says something went wrong when the server cannot be reached', async () => {
    vi.spyOn(globalThis, 'fetch').mockRejectedValue(NETWORK_DOWN);
    renderAt('/register', '/register', <Register />);
    const user = userEvent.setup();

    await user.type(screen.getByLabelText('Email'), 'me@example.com');
    await user.type(screen.getByLabelText('Password'), 'blue-river-42-lamp');
    await user.type(screen.getByLabelText('Confirm Password'), 'blue-river-42-lamp');
    await user.click(screen.getByRole('button', { name: 'Create account' }));

    expect(await screen.findByText('Something went wrong. Try again.')).toBeInTheDocument();
  });
});

describe('NewReport, edge paths', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it('shows the server’s reason when it refuses the report', async () => {
    fakeApi(() => json({ detail: 'Not authenticated' }, 401));
    renderAt('/reports/new', '/reports/new', <NewReport />);
    const user = userEvent.setup();

    await user.type(
      screen.getByLabelText('Bug description'),
      'Login crashes when I enter a wrong password and click submit.',
    );
    await user.click(screen.getByRole('button', { name: /Submit/ }));

    expect(await screen.findByText('Not authenticated')).toBeInTheDocument();
  });

  it('says something went wrong when the server cannot be reached', async () => {
    vi.spyOn(globalThis, 'fetch').mockRejectedValue(NETWORK_DOWN);
    renderAt('/reports/new', '/reports/new', <NewReport />);
    const user = userEvent.setup();

    await user.type(
      screen.getByLabelText('Bug description'),
      'Login crashes when I enter a wrong password and click submit.',
    );
    await user.click(screen.getByRole('button', { name: /Submit/ }));

    expect(await screen.findByText('Something went wrong. Try again.')).toBeInTheDocument();
  });
});
