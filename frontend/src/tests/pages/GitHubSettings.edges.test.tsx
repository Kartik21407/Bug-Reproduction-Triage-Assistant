// White-box tests for the paths of GitHubSettings the main suite does not
// reach: a load failure, a blank token, the pending state of Connect,
// disconnecting, and failures listing or choosing a repository.

import { fireEvent, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import GitHubSettings from '@/pages/GitHubSettings';
import type { GitHubConnection } from '@/types/api';
import { fakeApi, json, renderAt } from '@/tests/helpers';

const CONNECTED: GitHubConnection = { connected: true, login: 'octocat', repository: null };

function renderPage() {
  const view = renderAt('/settings/github', '/settings/github', <GitHubSettings />);
  return { view, user: userEvent.setup() };
}

describe('GitHubSettings, edge paths', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it('says the settings could not be loaded', async () => {
    fakeApi(() => json({ detail: 'boom' }, 500));

    renderPage();

    expect(
      await screen.findByText('Could not load your GitHub settings. Try again.'),
    ).toBeInTheDocument();
  });

  it('ignores a blank token even if the form is submitted', async () => {
    const calls = fakeApi(() => ({ connected: false, login: null, repository: null }));
    const { view } = renderPage();
    await screen.findByText('Not connected.');

    fireEvent.submit(view.container.querySelector('form')!);

    expect(calls.filter((c) => c.method !== 'GET')).toEqual([]);
  });

  it('shows Checking… while GitHub checks the token', async () => {
    let release: (response: Response) => void = () => {};
    vi.spyOn(globalThis, 'fetch').mockImplementation(async (_url, init) => {
      if (init?.method === 'PUT') {
        return new Promise<Response>((resolve) => {
          release = resolve;
        });
      }
      return json({ connected: false, login: null, repository: null });
    });
    const { user } = renderPage();

    await user.type(await screen.findByLabelText('Fine-grained personal access token'), 'tok');
    await user.click(screen.getByRole('button', { name: 'Connect' }));

    expect(await screen.findByRole('button', { name: 'Checking…' })).toBeDisabled();
    release(json(CONNECTED));
    expect(await screen.findByText('octocat')).toBeInTheDocument();
  });

  it('disconnects', async () => {
    const calls = fakeApi((method, path) => {
      if (method === 'DELETE') return json(null, 204);
      if (path.endsWith('/repositories')) return [];
      return CONNECTED;
    });
    const { user } = renderPage();

    await user.click(await screen.findByRole('button', { name: 'Disconnect' }));

    expect(await screen.findByText('Not connected.')).toBeInTheDocument();
    expect(calls).toContainEqual({
      method: 'DELETE',
      path: '/api/github/connection',
      body: undefined,
    });
  });

  it('shows why repositories could not be listed', async () => {
    fakeApi((_method, path) =>
      path.endsWith('/repositories')
        ? json({ detail: "GitHub's rate limit was reached." }, 503)
        : CONNECTED,
    );

    renderPage();

    expect(await screen.findByText("GitHub's rate limit was reached.")).toBeInTheDocument();
  });

  it('falls back to its own words when choosing a repository fails before reaching GitHub', async () => {
    vi.spyOn(globalThis, 'fetch').mockImplementation(async (url, init) => {
      const path = String(url);
      if (init?.method === 'PUT') throw new TypeError('Failed to fetch');
      if (path.endsWith('/repositories')) {
        return json([{ full_name: 'octocat/app', private: false }]);
      }
      return json(CONNECTED);
    });
    const { user } = renderPage();

    await user.selectOptions(
      await screen.findByLabelText('Repository to file issues in'),
      'octocat/app',
    );
    await user.click(screen.getByRole('button', { name: 'Save' }));

    await waitFor(() => expect(screen.getByText('Could not save. Try again.')).toBeInTheDocument());
  });
});
