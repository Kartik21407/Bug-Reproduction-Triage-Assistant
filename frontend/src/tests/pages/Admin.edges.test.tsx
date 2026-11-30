// White-box tests for the paths of the Admin page the main suite does not
// reach: each section failing to load, a failed account change, a
// deactivated account, resetting thresholds, and every shape the import
// status can take.

import { screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import Admin from '@/pages/Admin';
import type { AdminUser, CorpusSyncRead, DuplicateThresholds, UserRead } from '@/types/api';
import { fakeApi, json, renderAt, type Handler } from '@/tests/helpers';

const ME: UserRead = {
  id: 'admin',
  email: 'boss@example.com',
  is_admin: true,
  created_at: '2026-01-01T00:00:00Z',
};

const MEMBER: AdminUser = {
  id: 'm1',
  email: 'member@example.com',
  is_admin: false,
  is_active: false,
  report_count: 2,
  created_at: '2026-01-02T00:00:00Z',
};

const THRESHOLDS: DuplicateThresholds = {
  likely: 0.9,
  possible: 0.7,
  default_likely: 0.8,
  default_possible: 0.6,
  customised: true,
};

const SYNC: CorpusSyncRead = {
  repository: 'acme/app',
  interval_minutes: 0,
  running: false,
  state: null,
};

/** Serves every Admin request; `override` answers first when it returns
 * something. */
function serve(override: Handler = () => undefined) {
  return fakeApi((method, path, body) => {
    const answer = override(method, path, body);
    if (answer !== undefined) return answer;
    if (path.endsWith('/auth/me')) return ME;
    if (path.endsWith('/admin/users')) return [MEMBER];
    if (path.endsWith('/duplicate-thresholds')) return THRESHOLDS;
    if (path.endsWith('/corpus-sync')) return SYNC;
    return undefined;
  });
}

function renderPage() {
  renderAt('/admin', '/admin', <Admin />);
  return userEvent.setup();
}

describe('Admin, edge paths', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it('shows the server’s reason when accounts cannot be loaded', async () => {
    serve((_method, path) =>
      path.endsWith('/admin/users') ? json({ detail: 'Administrators only' }, 403) : undefined,
    );

    renderPage();

    expect(await screen.findByText('Administrators only')).toBeInTheDocument();
  });

  it('falls back to its own words when a section fails before reaching the server', async () => {
    vi.spyOn(globalThis, 'fetch').mockRejectedValue(new TypeError('Failed to fetch'));
    const user = renderPage();

    expect(await screen.findByText('Could not load accounts.')).toBeInTheDocument();
    expect(screen.getByText('Could not load thresholds.')).toBeInTheDocument();
    await user.type(screen.getByLabelText('Repository (owner/name)'), 'acme/app');
    await user.click(screen.getByRole('button', { name: 'Save' }));
    expect(await screen.findByText('Something went wrong. Try again.')).toBeInTheDocument();
  });

  it('reactivates a deactivated account, and says when that fails', async () => {
    const calls = serve((method) =>
      method === 'PATCH' ? json({ detail: 'User not found' }, 404) : undefined,
    );
    const user = renderPage();

    expect(await screen.findByText('Deactivated')).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: 'Reactivate member@example.com' }));

    expect(await screen.findByText('User not found')).toBeInTheDocument();
    expect(calls).toContainEqual({
      method: 'PATCH',
      path: '/api/admin/users/m1',
      body: { is_active: true },
    });
  });

  it('resets customised thresholds to the defaults', async () => {
    serve((method, path) =>
      method === 'DELETE' && path.endsWith('/duplicate-thresholds')
        ? { ...THRESHOLDS, likely: 0.8, possible: 0.6, customised: false }
        : undefined,
    );
    const user = renderPage();

    await user.click(await screen.findByRole('button', { name: /Reset to defaults/ }));

    await waitFor(() =>
      expect(screen.getByLabelText('Likely duplicate at or above')).toHaveValue(0.8),
    );
    expect(screen.getByLabelText('Possible duplicate at or above')).toHaveValue(0.6);
  });

  it('says the automatic import is off when no repository is set', async () => {
    serve((_method, path) =>
      path.endsWith('/corpus-sync') ? { ...SYNC, repository: null } : undefined,
    );

    renderPage();

    expect(
      await screen.findByText('No repository is set, so the automatic import is off.'),
    ).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /Import now/ })).toBeDisabled();
  });

  it('shows an import with no recorded run, with the schedule off', async () => {
    serve();

    renderPage();

    expect(await screen.findByText('Not run yet')).toBeInTheDocument();
    expect(screen.getByText('Off')).toBeInTheDocument();
    expect(screen.getByText('0 / 0')).toBeInTheDocument();
  });

  it('shows an import that is running, and the message of its last run', async () => {
    serve((_method, path) =>
      path.endsWith('/corpus-sync')
        ? {
            ...SYNC,
            interval_minutes: 60,
            running: true,
            state: {
              repository: 'acme/app',
              status: 'paused',
              pages_done: 3,
              imported: 250,
              updated: 4,
              skipped: 1,
              message: 'GitHub rate limit; resumes at 10:00',
              resume_after: null,
              started_at: null,
              finished_at: null,
            },
          }
        : undefined,
    );

    renderPage();

    expect(await screen.findByText('Importing…')).toBeInTheDocument();
    expect(screen.getByText('Every 60 min')).toBeInTheDocument();
    expect(screen.getByText('GitHub rate limit; resumes at 10:00')).toBeInTheDocument();
  });

  it('keeps polling while the stored state says an import is running', async () => {
    const calls = serve((_method, path) =>
      path.endsWith('/corpus-sync')
        ? {
            ...SYNC,
            state: {
              repository: 'acme/app',
              status: 'running',
              pages_done: 1,
              imported: 100,
              updated: 0,
              skipped: 0,
              message: null,
              resume_after: null,
              started_at: null,
              finished_at: null,
            },
          }
        : undefined,
    );

    renderPage();

    expect(await screen.findByText('Importing…')).toBeInTheDocument();
    await waitFor(
      () => expect(calls.filter((c) => c.path.endsWith('/corpus-sync')).length).toBeGreaterThan(1),
      { timeout: 4000 },
    );
  });
});
