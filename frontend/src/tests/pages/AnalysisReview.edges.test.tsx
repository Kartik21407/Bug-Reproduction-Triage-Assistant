// White-box tests for the paths of AnalysisReview the main suite does not
// reach: load failures, clearing a highlighted quote, error messages,
// missing fields, and removing or adding environment details.

import { screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import AnalysisReview from '@/pages/AnalysisReview';
import type { AnalysisRead, ExtractedField, ReportRead } from '@/types/api';
import { fakeApi, json, renderAt } from '@/tests/helpers';

const MISSING: ExtractedField = {
  value: null,
  source_quote: null,
  label: 'Missing',
  confidence: null,
  reason: null,
};

function explicit(value: string, quote: string): ExtractedField {
  return { value, source_quote: quote, label: 'Explicit', confidence: 0.9, reason: 'Stated' };
}

const REPORT: ReportRead = {
  id: 'r1',
  title: 'Login crash',
  original_text: 'Login crashes with TypeError: x is undefined on Chrome.',
  logs: null,
  state: 'Analysed',
  severity: 'High',
  created_at: '2026-01-01T00:00:00Z',
  updated_at: '2026-01-01T00:00:00Z',
};

const ANALYSIS: AnalysisRead = {
  extraction: {
    title: explicit('Login crash', 'Login crashes'),
    summary: MISSING,
    expected_behaviour: MISSING,
    actual_behaviour: MISSING,
    frequency: MISSING,
    steps: [],
    environment: [{ name: 'browser', value: 'Chrome', source_quote: 'Chrome', label: 'Explicit' }],
    error_messages: [explicit('TypeError: x is undefined', 'TypeError: x is undefined')],
  },
  questions: [],
  completeness: {
    verified_count: 1,
    total: 5,
    missing_fields: ['Expected behaviour', 'Frequency'],
    needs_confirmation_fields: [],
  },
  steps_flagged_for_review: false,
  corrected_fields: [],
};

function renderPage(entry = '/reports/r1/analysis', pattern = '/reports/:id/analysis') {
  renderAt(pattern, entry, <AnalysisReview />);
  return userEvent.setup();
}

function serve() {
  return fakeApi((_method, path) => {
    if (path.endsWith('/environment')) return ANALYSIS;
    if (path.endsWith('/analysis')) return ANALYSIS;
    if (path.endsWith('/r1')) return REPORT;
    return undefined;
  });
}

describe('AnalysisReview, edge paths', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it('says the analysis could not be loaded when it fails', async () => {
    fakeApi((_method, path) =>
      path.endsWith('/analysis') ? json({ detail: 'boom' }, 500) : REPORT,
    );

    renderPage();

    expect(
      await screen.findByText("Could not load this report's analysis. Try again."),
    ).toBeInTheDocument();
  });

  it('cannot load an analysis without a report id in the address', async () => {
    fakeApi(() => ANALYSIS);

    renderPage('/analysis', '/analysis');

    expect(
      await screen.findByText("Could not load this report's analysis. Try again."),
    ).toBeInTheDocument();
  });

  it('shows error messages and what is still missing', async () => {
    serve();

    renderPage();

    expect(await screen.findByText('Error messages')).toBeInTheDocument();
    expect(screen.getByText('TypeError: x is undefined', { selector: 'p' })).toBeInTheDocument();
    expect(screen.getByText('Expected behaviour, Frequency')).toBeInTheDocument();
  });

  it('highlights an error message in the original text, then clears it', async () => {
    serve();
    const user = renderPage();
    await screen.findByText('Error messages');
    const sourceButtons = screen.getAllByRole('button', { name: 'View source text' });

    await user.click(sourceButtons.at(-1)!);
    expect(document.querySelector('mark')).toHaveTextContent('TypeError: x is undefined');
    await user.click(screen.getByRole('button', { name: /Clear highlight/ }));

    expect(document.querySelector('mark')).toBeNull();
  });

  it('removes a detail and adds anything else about the setup', async () => {
    const calls = serve();
    const user = renderPage();

    await user.click(await screen.findByRole('button', { name: 'Remove' }));
    await user.type(screen.getByLabelText(/anything else about the setup/), 'Behind a VPN');
    await user.click(screen.getByRole('button', { name: 'Add' }));

    await waitFor(() =>
      expect(calls.filter((c) => c.path.endsWith('/environment')).map((c) => c.body)).toEqual([
        { removals: ['browser'] },
        { additional_details: 'Behind a VPN' },
      ]),
    );
  });
});
