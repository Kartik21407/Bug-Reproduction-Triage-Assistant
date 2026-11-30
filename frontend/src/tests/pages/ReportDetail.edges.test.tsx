// White-box tests for the paths of ReportDetail the main suites do not
// reach: a failure other than 404, an analysed report's links, logs, a
// save that fails before reaching the server, and cancelling an edit.

import { screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import ReportDetail from '@/pages/ReportDetail';
import type { ReportRead } from '@/types/api';
import { fakeApi, json, renderAt } from '@/tests/helpers';

const REPORT: ReportRead = {
  id: 'r1',
  title: null,
  original_text: 'Login crashes when I enter a wrong password and click submit.',
  logs: 'Traceback: KeyError user_id',
  state: 'Analysed',
  severity: null,
  created_at: '2026-01-01T00:00:00Z',
  updated_at: '2026-01-01T00:00:00Z',
};

const NO_ATTACHMENTS: never[] = [];

function renderPage(entry = '/reports/r1', pattern = '/reports/:id') {
  renderAt(pattern, entry, <ReportDetail />);
  return userEvent.setup();
}

describe('ReportDetail, edge paths', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it('says the report could not be loaded for a failure other than 404', async () => {
    fakeApi(() => json({ detail: 'boom' }, 500));

    renderPage();

    expect(await screen.findByText('Could not load this report. Try again.')).toBeInTheDocument();
  });

  it('cannot load a report without an id in the address', async () => {
    fakeApi(() => REPORT);

    renderPage('/report', '/report');

    expect(await screen.findByText('Could not load this report. Try again.')).toBeInTheDocument();
  });

  it('links an analysed report to its analysis and its report, and shows its logs', async () => {
    fakeApi((_method, path) => (path.endsWith('/attachments') ? NO_ATTACHMENTS : REPORT));

    renderPage();

    expect(await screen.findByRole('heading', { name: 'Untitled report' })).toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'View analysis' })).toHaveAttribute(
      'href',
      '/reports/r1/analysis',
    );
    expect(screen.getByRole('link', { name: 'View report' })).toHaveAttribute(
      'href',
      '/reports/r1/report',
    );
    expect(screen.getByText('Traceback: KeyError user_id').tagName).toBe('PRE');
    expect(screen.getByText(/Not yet triaged · Analysed/)).toBeInTheDocument();
  });

  it('says something went wrong when a save never reaches the server', async () => {
    vi.spyOn(globalThis, 'fetch').mockImplementation(async (url, init) => {
      if (init?.method === 'PATCH') throw new TypeError('Failed to fetch');
      return json(String(url).endsWith('/attachments') ? NO_ATTACHMENTS : REPORT);
    });
    const user = renderPage();

    await user.click(await screen.findByRole('button', { name: 'Edit' }));
    await user.click(screen.getByRole('button', { name: 'Save' }));

    expect(await screen.findByText('Something went wrong. Try again.')).toBeInTheDocument();
  });

  it('shows Saving… while a save runs, then the server’s reason when it fails', async () => {
    let finish: (response: Response) => void = () => {};
    fakeApi((method, path) => {
      if (path.endsWith('/attachments')) return NO_ATTACHMENTS;
      if (method === 'PATCH') {
        return new Promise<Response>((resolve) => {
          finish = resolve;
        });
      }
      return REPORT;
    });
    const user = renderPage();

    await user.click(await screen.findByRole('button', { name: 'Edit' }));
    await user.click(screen.getByRole('button', { name: 'Save' }));

    expect(await screen.findByRole('button', { name: 'Saving…' })).toBeDisabled();
    finish(
      json({ detail: [{ msg: 'original_text must be between 20 and 10,000 characters' }] }, 422),
    );
    expect(
      await screen.findByText('original_text must be between 20 and 10,000 characters'),
    ).toBeInTheDocument();
  });

  it('puts the text back and leaves edit mode on Cancel, for a report without logs', async () => {
    const calls = fakeApi((_method, path) =>
      path.endsWith('/attachments') ? NO_ATTACHMENTS : { ...REPORT, logs: null },
    );
    const user = renderPage();

    await user.click(await screen.findByRole('button', { name: 'Edit' }));
    await user.type(screen.getByLabelText('Bug description'), ' extra words');
    await user.click(screen.getByRole('button', { name: 'Cancel' }));

    expect(screen.getByText(REPORT.original_text)).toBeInTheDocument();
    expect(screen.queryByLabelText('Bug description')).not.toBeInTheDocument();
    expect(calls.filter((c) => c.method !== 'GET')).toEqual([]);
  });
});
