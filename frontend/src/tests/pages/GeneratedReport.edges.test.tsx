// White-box tests for the paths of GeneratedReport that the main suite does
// not reach: load failures, every kind of report line, triage edits and
// resets made from the report, a failed save, and cancelling an edit.

import { screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import GeneratedReport from '@/pages/GeneratedReport';
import type {
  EditableValues,
  GeneratedReport as GeneratedReportData,
  ReportLine,
  ReportRead,
  ReportSection,
  TriageRead,
} from '@/types/api';
import { fakeApi, json, renderAt } from '@/tests/helpers';

const VALUES: EditableValues = {
  title: null,
  summary: null,
  expected_behaviour: null,
  actual_behaviour: null,
  frequency: null,
  additional_information: null,
  steps: [],
  error_messages: [],
  environment: [],
};

const REPORT: ReportRead = {
  id: 'r1',
  title: 'Login crash',
  original_text: 'Login crashes when I enter a wrong password.',
  logs: null,
  state: 'Analysed',
  severity: 'High',
  created_at: '2026-01-01T00:00:00Z',
  updated_at: '2026-01-01T00:00:00Z',
};

function line(text: string, overrides: Partial<ReportLine> = {}): ReportLine {
  return { text, label: null, note: null, url: null, preformatted: false, ...overrides };
}

function section(
  key: string,
  heading: string,
  fields: string[],
  lines: ReportLine[],
  edited = false,
): ReportSection {
  return { key, heading, fields, lines, provided: lines.length > 0, edited };
}

const TRIAGE: TriageRead = {
  severity: {
    value: 'Low',
    suggested_value: 'High',
    reason: 'crash',
    overridden: true,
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

function generated(sections: ReportSection[]): GeneratedReportData {
  return { sections, values: VALUES };
}

const SEVERITY_EDITED = section('severity', 'Severity', ['severity'], [line('Low')], true);

function renderPage(entry = '/reports/r1/report', pattern = '/reports/:id/report') {
  renderAt(pattern, entry, <GeneratedReport />);
  return userEvent.setup();
}

describe('GeneratedReport, edge paths', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it('says the report was not found for a 404', async () => {
    fakeApi(() => undefined);

    renderPage();

    expect(await screen.findByText('Report not found.')).toBeInTheDocument();
  });

  it('says the report could not be loaded for any other failure', async () => {
    fakeApi(() => json({ detail: 'boom' }, 500));

    renderPage();

    expect(await screen.findByText('Could not load this report. Try again.')).toBeInTheDocument();
  });

  it('cannot load a report without an id in the address', async () => {
    fakeApi(() => REPORT);

    renderPage('/report', '/report');

    expect(await screen.findByText('Could not load this report. Try again.')).toBeInTheDocument();
  });

  it('says the report could not be built when the template fails', async () => {
    fakeApi((_method, path) => {
      if (path.endsWith('/report')) return json({ detail: 'boom' }, 500);
      if (path.endsWith('/r1')) return REPORT;
      return undefined;
    });

    renderPage();

    expect(await screen.findByText('Could not build the report. Try again.')).toBeInTheDocument();
  });

  it('lays out logs, links, numbered steps and notes', async () => {
    const sections = [
      section('steps', 'Steps to Reproduce', ['steps'], [line('Open login'), line('Submit')]),
      section(
        'duplicates',
        'Possible Duplicates',
        [],
        [
          line('An earlier report of mine', { url: '/reports/r0', note: 'Possible duplicate' }),
          line('Upstream issue', { url: 'https://github.com/acme/app/issues/1' }),
        ],
      ),
      section(
        'additional',
        'Additional Information',
        ['frequency', 'additional_information'],
        [line('Traceback: boom', { preformatted: true })],
      ),
    ];
    fakeApi((_method, path) => {
      if (path.endsWith('/report')) return generated(sections);
      if (path.endsWith('/markdown')) return { markdown: '#', warnings: [] };
      if (path.endsWith('/r1')) return REPORT;
      return undefined;
    });

    renderPage();

    const steps = await screen.findByRole('list');
    expect(steps.tagName).toBe('OL');
    expect(steps).toHaveTextContent('Open login');
    expect(screen.getByRole('link', { name: 'An earlier report of mine' })).toHaveAttribute(
      'href',
      '/reports/r0',
    );
    expect(screen.getByRole('link', { name: 'Upstream issue' })).toHaveAttribute(
      'target',
      '_blank',
    );
    expect(screen.getByText('Possible duplicate')).toBeInTheDocument();
    expect(screen.getByText('Traceback: boom').tagName).toBe('PRE');
  });

  it('saves a triage value chosen from the report and closes the editor', async () => {
    const calls = fakeApi((_method, path) => {
      if (path.endsWith('/triage')) return TRIAGE;
      if (path.endsWith('/report')) return generated([SEVERITY_EDITED]);
      if (path.endsWith('/markdown')) return { markdown: '#', warnings: [] };
      if (path.endsWith('/r1')) return REPORT;
      return undefined;
    });
    const user = renderPage();

    await user.click(await screen.findByRole('button', { name: 'Edit Severity' }));
    await waitFor(() => expect(screen.getByLabelText('Severity')).toHaveValue('Low'));
    await user.selectOptions(screen.getByLabelText('Severity'), 'Medium');
    await user.click(screen.getByRole('button', { name: 'Save' }));

    await waitFor(() =>
      expect(calls).toContainEqual({
        method: 'PATCH',
        path: '/api/reports/r1/triage',
        body: { field: 'severity', value: 'Medium' },
      }),
    );
    expect(await screen.findByRole('button', { name: 'Edit Severity' })).toBeInTheDocument();
  });

  it('resets a changed triage value to its suggestion', async () => {
    const calls = fakeApi((_method, path) => {
      if (path.endsWith('/triage')) return TRIAGE;
      if (path.endsWith('/report')) return generated([SEVERITY_EDITED]);
      if (path.endsWith('/markdown')) return { markdown: '#', warnings: [] };
      if (path.endsWith('/r1')) return REPORT;
      return undefined;
    });
    const user = renderPage();
    await screen.findByText('Low');
    await waitFor(() => expect(calls.some((c) => c.path.endsWith('/triage'))).toBe(true));

    await user.click(screen.getByRole('button', { name: 'Reset Severity to suggested' }));

    await waitFor(() =>
      expect(calls).toContainEqual({
        method: 'PATCH',
        path: '/api/reports/r1/triage',
        body: { field: 'severity', value: 'High' },
      }),
    );
  });

  it('resets a triage section through the report when triage has not loaded', async () => {
    const calls = fakeApi((method, path) => {
      if (method === 'DELETE') return generated([]);
      if (path.endsWith('/report')) return generated([SEVERITY_EDITED]);
      if (path.endsWith('/r1')) return REPORT;
      return undefined;
    });
    const user = renderPage();

    await user.click(await screen.findByRole('button', { name: 'Reset Severity to suggested' }));

    await waitFor(() =>
      expect(calls).toContainEqual({
        method: 'DELETE',
        path: '/api/reports/r1/report/fields/severity',
        body: undefined,
      }),
    );
  });

  it('says a change could not be saved', async () => {
    fakeApi((method, path) => {
      if (method === 'PATCH') return json({ detail: 'boom' }, 500);
      if (path.endsWith('/report')) {
        return generated([section('summary', 'Summary', ['summary'], [])]);
      }
      if (path.endsWith('/r1')) return REPORT;
      return undefined;
    });
    const user = renderPage();

    await user.click(await screen.findByRole('button', { name: 'Edit Summary' }));
    await user.type(screen.getByLabelText('Summary'), 'New words');
    await user.click(screen.getByRole('button', { name: 'Save' }));

    expect(await screen.findByText('Could not save that change. Try again.')).toBeInTheDocument();
    // The editor stays open with what was typed, so nothing is lost.
    expect(screen.getByLabelText('Summary')).toHaveValue('New words');
  });

  it('says a reset could not be saved and keeps the person’s version', async () => {
    fakeApi((method, path) => {
      if (method === 'DELETE') return json({ detail: 'boom' }, 500);
      if (path.endsWith('/report')) {
        return generated([section('summary', 'Summary', ['summary'], [line('Mine')], true)]);
      }
      if (path.endsWith('/r1')) return REPORT;
      return undefined;
    });
    const user = renderPage();

    await user.click(await screen.findByRole('button', { name: 'Reset Summary to suggested' }));

    expect(await screen.findByText('Could not save that change. Try again.')).toBeInTheDocument();
    expect(screen.getByText('Mine')).toBeInTheDocument();
  });

  it('closes the editor on Cancel without saving', async () => {
    const calls = fakeApi((_method, path) => {
      if (path.endsWith('/report')) {
        return generated([section('summary', 'Summary', ['summary'], [])]);
      }
      if (path.endsWith('/r1')) return REPORT;
      return undefined;
    });
    const user = renderPage();

    await user.click(await screen.findByRole('button', { name: 'Edit Summary' }));
    await user.click(screen.getByRole('button', { name: 'Cancel' }));

    expect(screen.queryByLabelText('Summary')).not.toBeInTheDocument();
    expect(calls.filter((c) => c.method !== 'GET')).toEqual([]);
  });
});
