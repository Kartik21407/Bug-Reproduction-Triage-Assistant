// White-box tests for the paths of TriageReview the main suite does not
// reach: a load failure, a report with no title, each section failing on
// its own, the pending search, and failed saves and decisions.

import { screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import TriageReview from '@/pages/TriageReview';
import type { DuplicatesRead, ReportRead, TriageRead } from '@/types/api';
import { fakeApi, json, renderAt, type Handler } from '@/tests/helpers';

const REPORT: ReportRead = {
  id: 'r1',
  title: null,
  original_text: 'Login crashes when I enter a wrong password and click submit.',
  logs: null,
  state: 'Analysed',
  severity: 'High',
  created_at: '2026-01-01T00:00:00Z',
  updated_at: '2026-01-01T00:00:00Z',
};

const TRIAGE: TriageRead = {
  severity: {
    value: 'High',
    suggested_value: 'High',
    reason: 'crash',
    overridden: false,
    options: ['Critical', 'High', 'Medium', 'Low'],
  },
  priority: { value: 'P2', suggested_value: 'P2', reason: 'r', overridden: false, options: ['P2'] },
  category: { value: 'UI', suggested_value: 'UI', reason: 'r', overridden: false, options: ['UI'] },
  reproducibility: {
    value: 'Always',
    suggested_value: 'Always',
    reason: 'r',
    overridden: false,
    options: ['Always'],
  },
};

const SEARCHED: DuplicatesRead = {
  searched: true,
  compared_count: 4,
  candidates: [
    {
      id: 'c1',
      candidate_id: 'row-1',
      source: 'corpus',
      title: 'Login crashes on a wrong password',
      url: 'https://github.com/acme/app/issues/1',
      score: 0.91,
      label: 'Likely duplicate',
      rank: 1,
      decision: null,
      explanation: null,
    },
  ],
};

function serve(override: Handler = () => undefined) {
  return fakeApi((method, path, body) => {
    const answer = override(method, path, body);
    if (answer !== undefined) return answer;
    if (path.endsWith('/triage/history')) return [];
    if (path.endsWith('/triage')) return TRIAGE;
    if (path.endsWith('/duplicates')) return { searched: false, compared_count: 0, candidates: [] };
    if (path.endsWith('/r1')) return REPORT;
    return undefined;
  });
}

function renderPage(entry = '/reports/r1/triage', pattern = '/reports/:id/triage') {
  renderAt(pattern, entry, <TriageReview />);
  return userEvent.setup();
}

const BOOM = json({ detail: 'boom' }, 500);

describe('TriageReview, edge paths', () => {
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

    renderPage('/triage', '/triage');

    expect(await screen.findByText('Could not load this report. Try again.')).toBeInTheDocument();
  });

  it('names an untitled report and reports each section that fails to load', async () => {
    serve((_method, path) => {
      if (path.endsWith('/triage/history')) return json({ detail: 'boom' }, 500);
      if (path.endsWith('/triage')) return json({ detail: 'boom' }, 500);
      if (path.endsWith('/duplicates')) return json({ detail: 'boom' }, 500);
      return undefined;
    });

    renderPage();

    expect(await screen.findByRole('heading', { name: 'Untitled report' })).toBeInTheDocument();
    expect(
      await screen.findByText('Could not load the triage suggestions. Try again.'),
    ).toBeInTheDocument();
    expect(screen.getByText('Could not load the change log. Try again.')).toBeInTheDocument();
    expect(screen.getByText('Could not load similar issues. Try again.')).toBeInTheDocument();
  });

  it('says a changed triage value could not be saved', async () => {
    serve((method) => (method === 'PATCH' ? BOOM.clone() : undefined));
    const user = renderPage();

    await user.selectOptions(await screen.findByLabelText('Severity'), 'Low');

    expect(await screen.findByText('Could not save that change. Try again.')).toBeInTheDocument();
  });

  it('shows Searching… while a search runs, then the failure in its own words', async () => {
    let fail: (error: Error) => void = () => {};
    serve((method, path) => {
      if (method === 'POST' && path.endsWith('/duplicates')) {
        return new Promise<Response>((_resolve, reject) => {
          fail = reject;
        });
      }
      return undefined;
    });
    const user = renderPage();

    await user.click(await screen.findByRole('button', { name: 'Find similar issues' }));

    expect(await screen.findByRole('button', { name: 'Searching…' })).toBeDisabled();
    fail(new TypeError('Failed to fetch'));
    expect(await screen.findByText('The search failed. Try again.')).toBeInTheDocument();
  });

  it('says a duplicate decision could not be saved', async () => {
    serve((method, path) => {
      if (method === 'PUT') return BOOM.clone();
      if (path.endsWith('/duplicates')) return SEARCHED;
      return undefined;
    });
    const user = renderPage();

    await user.click(
      await screen.findByRole('button', { name: 'Duplicate: Login crashes on a wrong password' }),
    );

    expect(await screen.findByText('Could not save that decision. Try again.')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Search again' })).toBeInTheDocument();
  });
});
