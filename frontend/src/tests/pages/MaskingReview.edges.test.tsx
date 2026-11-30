// White-box tests for the paths of MaskingReview the main suite does not
// reach: load failures, the notice listing kept corrections, an analysis
// that fails before reaching the server, and taking back a restore or a
// value masked by hand before running analysis.

import { screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import MaskingReview from '@/pages/MaskingReview';
import type { MaskingResult } from '@/types/api';
import { fakeApi, json, renderAt } from '@/tests/helpers';

const PREVIEW: MaskingResult = {
  masked_text: 'Contact [masked] about the crash.',
  items: [{ type: 'email', original_text: 'a@b.co', start: 8, end: 14 }],
};

function analysisWith(corrected: string[]) {
  return { corrected_fields: corrected };
}

function renderPage(entry = '/reports/r1/mask', pattern = '/reports/:id/mask') {
  renderAt(pattern, entry, <MaskingReview />);
  return userEvent.setup();
}

describe('MaskingReview, edge paths', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it('says the report was not found for a 404', async () => {
    fakeApi(() => undefined);

    renderPage();

    expect(await screen.findByText('Report not found.')).toBeInTheDocument();
  });

  it('says the report could not be checked for any other failure', async () => {
    fakeApi(() => json({ detail: 'boom' }, 500));

    renderPage();

    expect(
      await screen.findByText('Could not check this report for secrets. Try again.'),
    ).toBeInTheDocument();
  });

  it('cannot check a report without an id in the address', async () => {
    fakeApi(() => PREVIEW);

    renderPage('/mask', '/mask');

    expect(
      await screen.findByText('Could not check this report for secrets. Try again.'),
    ).toBeInTheDocument();
  });

  it.each([
    [['summary'], 'the summary'],
    [['steps', 'workaround'], 'the steps to reproduce and workaround'],
    [['title', 'environment', 'frequency'], 'the title, the environment and the frequency'],
  ])('lists the corrections %j that re-analysis keeps', async (fields, names) => {
    fakeApi((_method, path) => (path.endsWith('/analysis') ? analysisWith(fields) : PREVIEW));

    renderPage();

    expect(
      await screen.findByText(`Running analysis again keeps your corrections to ${names}.`, {
        exact: false,
      }),
    ).toBeInTheDocument();
  });

  it('says something went wrong when analysis never reaches the server', async () => {
    vi.spyOn(globalThis, 'fetch').mockImplementation(async (url) => {
      const path = String(url);
      if (path.endsWith('/analyze')) throw new TypeError('Failed to fetch');
      if (path.endsWith('/mask')) return json(PREVIEW);
      return json({ detail: 'Not Found' }, 404);
    });
    const user = renderPage();

    await user.click(await screen.findByRole('button', { name: 'Run analysis' }));

    expect(await screen.findByText('Something went wrong. Try again.')).toBeInTheDocument();
  });

  it('shows Analysing… while analysis runs, then the server’s reason when it fails', async () => {
    let finish: (response: Response) => void = () => {};
    fakeApi((_method, path) => {
      if (path.endsWith('/analyze')) {
        return new Promise<Response>((resolve) => {
          finish = resolve;
        });
      }
      if (path.endsWith('/mask')) return PREVIEW;
      return undefined;
    });
    const user = renderPage();

    await user.click(await screen.findByRole('button', { name: 'Run analysis' }));

    expect(await screen.findByRole('button', { name: 'Analysing…' })).toBeDisabled();
    finish(json({ detail: 'Report not found' }, 404));
    expect(await screen.findByText('Report not found')).toBeInTheDocument();
  });

  it('sends only what is still chosen after a restore and a manual mask are taken back', async () => {
    const calls = fakeApi((_method, path) => {
      if (path.endsWith('/analyze')) return {};
      if (path.endsWith('/mask')) return PREVIEW;
      return undefined;
    });
    const user = renderPage();

    await user.click(await screen.findByRole('button', { name: 'Not a secret' }));
    await user.click(screen.getByRole('button', { name: 'Mask again' }));
    await user.type(screen.getByLabelText('Mask something else'), 'crash');
    await user.click(screen.getByRole('button', { name: 'Mask' }));
    await user.click(screen.getByRole('button', { name: 'Remove' }));
    await user.click(screen.getByRole('button', { name: 'Run analysis' }));

    await waitFor(() =>
      expect(calls).toContainEqual({
        method: 'POST',
        path: '/api/reports/r1/analyze',
        body: { restore_values: [], manual_mask_values: [] },
      }),
    );
  });
});
