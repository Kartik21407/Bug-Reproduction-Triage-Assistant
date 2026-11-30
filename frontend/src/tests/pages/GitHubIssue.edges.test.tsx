// White-box tests for the paths of GitHubIssue the main suite does not
// reach: load failures, warnings, an empty label list, a likely duplicate
// that is one of the person's own reports, and a filing that fails before
// it reaches the server.

import { screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import GitHubIssue from '@/pages/GitHubIssue';
import type { IssuePreview } from '@/types/api';
import { fakeApi, json, renderAt } from '@/tests/helpers';

const PREVIEW: IssuePreview = {
  repository: 'octocat/app',
  title: 'Login crash',
  body: '## Summary',
  labels: [],
  likely_duplicates: [],
  warnings: [],
  issue_url: null,
};

function renderPage(entry = '/reports/r1/github', pattern = '/reports/:id/github') {
  renderAt(pattern, entry, <GitHubIssue />);
  return userEvent.setup();
}

describe('GitHubIssue, edge paths', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it('says the report was not found for a 404', async () => {
    fakeApi(() => undefined);

    renderPage();

    expect(await screen.findByText('Report not found.')).toBeInTheDocument();
  });

  it('says the issue could not be prepared for any other failure', async () => {
    fakeApi(() => json({ detail: 'boom' }, 500));

    renderPage();

    expect(await screen.findByText('Could not prepare the issue. Try again.')).toBeInTheDocument();
  });

  it('cannot prepare an issue without a report id in the address', async () => {
    fakeApi(() => PREVIEW);

    renderPage('/github', '/github');

    expect(await screen.findByText('Could not prepare the issue. Try again.')).toBeInTheDocument();
  });

  it('lists what is incomplete, says None for no labels, and links an own report in-app', async () => {
    fakeApi(() => ({
      ...PREVIEW,
      warnings: ['1 follow-up question was not answered'],
      likely_duplicates: [{ title: 'My earlier report', url: '/reports/r0', score: 0.91 }],
    }));

    renderPage();

    expect(await screen.findByText('This report is incomplete')).toBeInTheDocument();
    expect(screen.getByText('1 follow-up question was not answered')).toBeInTheDocument();
    expect(screen.getByText('None')).toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'My earlier report' })).toHaveAttribute(
      'href',
      '/reports/r0',
    );
  });

  it('says filing failed when the request never reaches the server', async () => {
    vi.spyOn(globalThis, 'fetch').mockImplementation(async (_url, init) => {
      if (init?.method === 'POST') throw new TypeError('Failed to fetch');
      return json(PREVIEW);
    });
    const user = renderPage();

    await user.click(await screen.findByRole('button', { name: /Confirm/ }));

    expect(
      await screen.findByText('Filing failed. Your report is unchanged; try again.'),
    ).toBeInTheDocument();
  });
});
