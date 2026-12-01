// Getting from filing a report to GitHub settings and back: the "Change"
// link on the File on GitHub page, the way back from settings, and the guard
// against saving a repository with a token that was typed but not connected.

import { screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import GitHubIssue from '@/pages/GitHubIssue';
import GitHubSettings from '@/pages/GitHubSettings';
import { githubSettingsFrom, safeReturnPath } from '@/lib/returnTo';
import type { GitHubConnection, IssuePreview } from '@/types/api';
import { fakeApi, json, renderAt } from '@/tests/helpers';

const PREVIEW: IssuePreview = {
  repository: 'octo/app',
  title: 'Checkout button unresponsive on mobile',
  body: '## Summary\n\nNothing happens.',
  labels: ['bug'],
  likely_duplicates: [],
  warnings: [],
  issue_url: null,
};
const CONNECTED: GitHubConnection = { connected: true, login: 'octo', repository: 'octo/app' };
const REPOSITORIES = [
  { full_name: 'octo/app', private: false },
  { full_name: 'octo/other', private: true },
];

describe('The way to GitHub settings from filing a report', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  function renderIssue() {
    renderAt('/reports/:id/github', '/reports/r1/github', <GitHubIssue />);
    return userEvent.setup();
  }

  it('links the repository to GitHub and offers to change it, coming back here', async () => {
    fakeApi(() => PREVIEW);
    renderIssue();

    expect(await screen.findByRole('link', { name: 'octo/app' })).toHaveAttribute(
      'href',
      'https://github.com/octo/app',
    );
    expect(screen.getByRole('link', { name: 'Change repository or token' })).toHaveAttribute(
      'href',
      '/settings/github?return=%2Freports%2Fr1%2Fgithub',
    );
  });

  it('asks for a repository when none is chosen', async () => {
    fakeApi(() => ({ ...PREVIEW, repository: null }));
    renderIssue();

    expect(await screen.findByRole('link', { name: 'Choose a repository' })).toHaveAttribute(
      'href',
      '/settings/github?return=%2Freports%2Fr1%2Fgithub',
    );
    expect(screen.getByText('None chosen')).toBeInTheDocument();
  });

  it('offers no change once the report has been filed', async () => {
    fakeApi(() => ({ ...PREVIEW, issue_url: 'https://github.com/octo/app/issues/7' }));
    renderIssue();

    expect(await screen.findByText(/Filed as/)).toBeInTheDocument();
    expect(screen.queryByRole('link', { name: 'Change repository or token' })).toBeNull();
  });

  it('points to settings, and back, when GitHub refuses the filing', async () => {
    fakeApi((method) =>
      method === 'POST'
        ? json({ detail: 'GitHub refused this. The token may not be allowed.' }, 502)
        : PREVIEW,
    );
    const user = renderIssue();

    await user.click(await screen.findByRole('button', { name: 'Confirm and file' }));

    expect(await screen.findByText(/GitHub refused this/)).toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'GitHub settings' })).toHaveAttribute(
      'href',
      '/settings/github?return=%2Freports%2Fr1%2Fgithub',
    );
    expect(screen.getByText(/you will come back here afterwards/)).toBeInTheDocument();
  });
});

describe('Coming back from GitHub settings', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  function renderSettings(entry: string) {
    renderAt('/settings/github', entry, <GitHubSettings />);
    return userEvent.setup();
  }

  function settingsApi() {
    let current = { ...CONNECTED };
    return fakeApi((_method, path, body) => {
      if (path.endsWith('/github/repositories')) return REPOSITORIES;
      if (path.endsWith('/github/connection/repository')) {
        current = { ...current, repository: (body as { repository: string }).repository };
      }
      return current;
    });
  }

  it('offers the way back to the report it was opened from', async () => {
    settingsApi();
    renderSettings('/settings/github?return=%2Freports%2Fr1%2Fgithub');

    expect(await screen.findByRole('link', { name: 'Back to filing the report' })).toHaveAttribute(
      'href',
      '/reports/r1/github',
    );
    expect(screen.getByRole('link', { name: 'Home' })).toBeInTheDocument();
  });

  it('shows only Home when opened from the menu', async () => {
    settingsApi();
    renderSettings('/settings/github');

    expect(await screen.findByRole('link', { name: 'Home' })).toBeInTheDocument();
    expect(screen.queryByRole('link', { name: 'Back to filing the report' })).toBeNull();
  });

  it('never sends anyone off the app, whatever the address says', async () => {
    settingsApi();
    renderSettings('/settings/github?return=https%3A%2F%2Fevil.example');

    expect(await screen.findByRole('link', { name: 'Home' })).toBeInTheDocument();
    expect(screen.queryByRole('link', { name: 'Back to filing the report' })).toBeNull();
  });

  it('says it saved and offers to continue filing after a repository is chosen', async () => {
    settingsApi();
    const user = renderSettings('/settings/github?return=%2Freports%2Fr1%2Fgithub');

    await user.selectOptions(
      await screen.findByLabelText('Repository to file issues in'),
      'octo/other',
    );
    await user.click(screen.getByRole('button', { name: 'Save' }));

    expect(await screen.findByRole('status')).toHaveTextContent('Saved.');
    expect(screen.getByRole('link', { name: 'Continue filing the report' })).toHaveAttribute(
      'href',
      '/reports/r1/github',
    );
  });

  it('will not save a repository while a new token is typed but not connected', async () => {
    const calls = settingsApi();
    const user = renderSettings('/settings/github');

    await user.selectOptions(
      await screen.findByLabelText('Repository to file issues in'),
      'octo/other',
    );
    await user.type(screen.getByLabelText('Replace the token'), 'github_pat_new_one');

    expect(screen.getByRole('button', { name: 'Save' })).toBeDisabled();
    expect(screen.getByText(/typed a new token but not connected it yet/)).toBeInTheDocument();
    expect(calls.some((c) => c.path.endsWith('/github/connection/repository'))).toBe(false);
  });
});

describe('safeReturnPath', () => {
  it.each([
    ['/reports/r1/github', '/reports/r1/github'],
    ['/reports/0f3a-77', '/reports/0f3a-77'],
    [null, null],
    ['', null],
    ['https://evil.example', null],
    ['//evil.example', null],
    ['/reports/r1/github?x=1', null],
    ['/admin', null],
    ['javascript:alert(1)', null],
  ])('accepts %s as %s', (value, expected) => {
    expect(safeReturnPath(value)).toBe(expected);
  });

  it('builds the settings address that comes back to a path', () => {
    expect(githubSettingsFrom('/reports/r1/github')).toBe(
      '/settings/github?return=%2Freports%2Fr1%2Fgithub',
    );
  });
});
