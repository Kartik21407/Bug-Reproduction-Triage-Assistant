// Tests for attaching screenshots and PDFs: choosing files on the New report
// page, sending them once the report exists, and the list on a report's
// page where files are shown, added and removed.

import { screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import NewReport from '@/pages/NewReport';
import { AttachmentList } from '@/components/AttachmentList';
import { api } from '@/lib/api';
import { formatSize, MAX_ATTACHMENT_BYTES } from '@/lib/attachments';
import type { AttachmentRead } from '@/types/api';
import { fakeApi, json, renderAt } from '@/tests/helpers';

const TEXT = 'The settings page goes blank after I press the save button.';

function file(name: string, type: string, size = 2048): File {
  const made = new File(['x'], name, { type });
  Object.defineProperty(made, 'size', { value: size });
  return made;
}

const PNG = () => file('blank-screen.png', 'image/png');
const PDF = () => file('crash-log.pdf', 'application/pdf', 3 * 1024 * 1024);

function attachment(id: string, filename: string, type: AttachmentRead['content_type']) {
  return {
    id,
    filename,
    content_type: type,
    size_bytes: 2048,
    created_at: '2026-12-01T00:00:00Z',
  } satisfies AttachmentRead;
}

function sentFile(body: unknown): File {
  return (body as FormData).get('file') as File;
}

describe('Choosing files on the New report page', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  function renderNewReport(applyAccept = true) {
    renderAt('/reports/new', '/reports/new', <NewReport />);
    return userEvent.setup({ applyAccept });
  }

  it('creates the report, then sends each chosen file to it', async () => {
    const calls = fakeApi((_method, path, body) => {
      if (path === '/api/reports') return json({ id: 'r1' }, 201);
      if (path === '/api/reports/r1/attachments') {
        const sent = sentFile(body);
        return json(attachment(sent.name, sent.name, 'image/png'), 201);
      }
      return undefined;
    });
    const user = renderNewReport();

    await user.type(screen.getByLabelText('Bug description'), TEXT);
    await user.upload(screen.getByLabelText(/Attachments/), [PNG(), PDF()]);
    const chosen = screen.getByRole('list', { name: 'Files to attach' });
    expect(within(chosen).getByText(/blank-screen\.png/)).toHaveTextContent('Image');
    expect(within(chosen).getByText(/crash-log\.pdf/)).toHaveTextContent('PDF');
    expect(screen.getByText('2 / 5')).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: 'Submit' }));

    expect(await screen.findByText('Report submitted with 2 attachments.')).toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'View report' })).toHaveAttribute(
      'href',
      '/reports/r1',
    );
    expect(calls.map((c) => `${c.method} ${c.path}`)).toEqual([
      'POST /api/reports',
      'POST /api/reports/r1/attachments',
      'POST /api/reports/r1/attachments',
    ]);
    expect(calls.slice(1).map((c) => sentFile(c.body).name)).toEqual([
      'blank-screen.png',
      'crash-log.pdf',
    ]);
    // The form is ready for the next report.
    expect(screen.queryByRole('list', { name: 'Files to attach' })).not.toBeInTheDocument();
    expect(screen.getByLabelText('Bug description')).toHaveValue('');
  });

  it('keeps the report when a file fails, and says which file and why', async () => {
    fakeApi((_method, path, body) => {
      if (path === '/api/reports') return json({ id: 'r1' }, 201);
      const sent = sentFile(body);
      if (sent.name === 'rejected.png') {
        return json({ detail: 'Each file can be at most 4 MB.' }, 413);
      }
      if (sent.name === 'offline.png') throw new TypeError('Failed to fetch');
      return json(attachment('a1', sent.name, 'image/png'), 201);
    });
    const user = renderNewReport();

    await user.type(screen.getByLabelText('Bug description'), TEXT);
    await user.upload(screen.getByLabelText(/Attachments/), [
      file('fine.png', 'image/png'),
      file('rejected.png', 'image/png'),
      file('offline.png', 'image/png'),
    ]);
    await user.click(screen.getByRole('button', { name: 'Submit' }));

    expect(await screen.findByText('Report submitted with 1 attachment.')).toBeInTheDocument();
    const problems = screen.getByText('Some files were not attached:').parentElement!;
    expect(problems).toHaveTextContent('rejected.png: Each file can be at most 4 MB.');
    expect(problems).toHaveTextContent('offline.png: the upload failed. Try again.');
  });

  it('sends no file when the report itself is refused', async () => {
    const calls = fakeApi(() => json({ detail: 'Not authenticated' }, 401));
    const user = renderNewReport();

    await user.type(screen.getByLabelText('Bug description'), TEXT);
    await user.upload(screen.getByLabelText(/Attachments/), PNG());
    await user.click(screen.getByRole('button', { name: 'Submit' }));

    expect(await screen.findByText('Not authenticated')).toBeInTheDocument();
    expect(calls.map((c) => c.path)).toEqual(['/api/reports']);
    expect(screen.queryByRole('status')).not.toBeInTheDocument();
    // The chosen file is kept, so trying again needs no re-picking.
    expect(screen.getByRole('list', { name: 'Files to attach' })).toBeInTheDocument();
  });

  it('turns away the wrong type, an empty file and one over 4 MB, before anything is sent', async () => {
    const calls = fakeApi(() => undefined);
    const user = renderNewReport(false);

    await user.upload(screen.getByLabelText(/Attachments/), [
      file('notes.txt', 'text/plain'),
      file('empty.png', 'image/png', 0),
      file('huge.png', 'image/png', MAX_ATTACHMENT_BYTES + 1),
      PNG(),
    ]);

    const alert = screen.getByRole('alert');
    expect(alert).toHaveTextContent('notes.txt: only images (PNG, JPEG, GIF, WebP) and PDF');
    expect(alert).toHaveTextContent('empty.png: the file is empty.');
    expect(alert).toHaveTextContent('huge.png: each file can be at most 4 MB.');
    expect(screen.getByText('1 / 5')).toBeInTheDocument();
    expect(calls).toEqual([]);
  });

  it('holds at most five files, then stops offering more', async () => {
    fakeApi(() => undefined);
    const user = renderNewReport();
    const input = screen.getByLabelText(/Attachments/);

    await user.upload(
      input,
      Array.from({ length: 6 }, (_, n) => file(`shot-${n}.png`, 'image/png')),
    );

    expect(screen.getByRole('alert')).toHaveTextContent(
      'shot-5.png: a report can have at most 5 attachments.',
    );
    expect(screen.getByText('5 / 5')).toBeInTheDocument();
    expect(input).toBeDisabled();
  });

  it('removes a chosen file, and Clear removes them all', async () => {
    vi.spyOn(window, 'confirm').mockReturnValue(true);
    fakeApi(() => undefined);
    const user = renderNewReport();
    await user.upload(screen.getByLabelText(/Attachments/), [PNG(), PDF()]);

    await user.click(screen.getByRole('button', { name: 'Remove blank-screen.png' }));

    expect(screen.queryByText(/blank-screen\.png/)).not.toBeInTheDocument();
    expect(screen.getByText(/crash-log\.pdf/)).toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: 'Clear' }));

    expect(screen.queryByRole('list', { name: 'Files to attach' })).not.toBeInTheDocument();
    expect(screen.getByText('0 / 5')).toBeInTheDocument();
  });

  it('locks the picker while the report is being sent', async () => {
    let finish: (response: Response) => void = () => {};
    fakeApi(
      () =>
        new Promise<Response>((resolve) => {
          finish = resolve;
        }),
    );
    const user = renderNewReport();
    await user.type(screen.getByLabelText('Bug description'), TEXT);
    await user.upload(screen.getByLabelText(/Attachments/), PNG());

    await user.click(screen.getByRole('button', { name: 'Submit' }));

    expect(await screen.findByRole('button', { name: 'Submitting…' })).toBeDisabled();
    expect(screen.getByLabelText(/Attachments/)).toBeDisabled();
    expect(screen.getByRole('button', { name: 'Remove blank-screen.png' })).toBeDisabled();
    finish(json({ detail: 'Try later' }, 503));
    expect(await screen.findByText('Try later')).toBeInTheDocument();
  });
});

describe('The attachments on a report', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  function renderList() {
    renderAt('/reports/:id', '/reports/r1', <AttachmentList reportId="r1" />);
    return userEvent.setup({ applyAccept: false });
  }

  it('shows an image as a preview and a PDF as a link, each opening in a new tab', async () => {
    fakeApi(() => [
      attachment('a1', 'blank-screen.png', 'image/png'),
      attachment('a2', 'crash-log.pdf', 'application/pdf'),
    ]);

    renderList();

    const preview = await screen.findByRole('img', { name: 'blank-screen.png' });
    expect(preview).toHaveAttribute('src', '/api/reports/r1/attachments/a1');
    const pdfLink = screen.getByRole('link', { name: 'crash-log.pdf' });
    expect(pdfLink).toHaveAttribute('href', '/api/reports/r1/attachments/a2');
    expect(pdfLink).toHaveAttribute('target', '_blank');
    expect(screen.getByText('PDF')).toBeInTheDocument();
    expect(screen.getByText('2 / 5')).toBeInTheDocument();
    expect(screen.getAllByText('2 KB')).toHaveLength(2);
  });

  it('says so while loading, when there are none, and when they cannot be loaded', async () => {
    fakeApi(() => []);
    renderList();
    expect(screen.getByText('Loading attachments…')).toBeInTheDocument();
    expect(await screen.findByText('No files attached.')).toBeInTheDocument();
  });

  it('says the list could not be loaded', async () => {
    fakeApi(() => json({ detail: 'boom' }, 500));

    renderList();

    expect(await screen.findByText('Could not load the attachments.')).toBeInTheDocument();
  });

  it('uploads a file added here and lists it, reporting any that fail', async () => {
    let stored: AttachmentRead[] = [];
    let finishSecond: (response: Response) => void = () => {};
    const calls = fakeApi((method, _path, body) => {
      if (method === 'GET') return stored;
      const sent = sentFile(body);
      if (sent.name === 'rejected.png') return json({ detail: 'Only PNG...' }, 415);
      if (sent.name === 'offline.png') throw new TypeError('Failed to fetch');
      if (sent.name === 'slow.png') {
        return new Promise<Response>((resolve) => {
          finishSecond = resolve;
        });
      }
      stored = [...stored, attachment(`a${stored.length}`, sent.name, 'image/png')];
      return json(stored.at(-1), 201);
    });
    const user = renderList();
    const input = await screen.findByLabelText('Add attachments');

    await user.upload(input, [
      file('fine.png', 'image/png'),
      file('rejected.png', 'image/png'),
      file('offline.png', 'image/png'),
      file('notes.txt', 'text/plain'),
    ]);

    expect(await screen.findByRole('img', { name: 'fine.png' })).toBeInTheDocument();
    const alert = screen.getByRole('alert');
    expect(alert).toHaveTextContent('notes.txt: only images');
    expect(alert).toHaveTextContent('rejected.png: Only PNG...');
    expect(alert).toHaveTextContent('offline.png: the upload failed. Try again.');
    expect(calls.filter((c) => c.method === 'POST')).toHaveLength(3);

    await user.upload(input, file('slow.png', 'image/png'));
    expect(await screen.findByText('Uploading…')).toBeInTheDocument();
    expect(input).toBeDisabled();
    stored = [...stored, attachment('a9', 'slow.png', 'image/png')];
    finishSecond(json(stored.at(-1), 201));
    expect(await screen.findByRole('img', { name: 'slow.png' })).toBeInTheDocument();
  });

  it('offers no more uploads once a report has five files', async () => {
    fakeApi(() =>
      Array.from({ length: 5 }, (_, n) => attachment(`a${n}`, `shot-${n}.png`, 'image/png')),
    );

    renderList();

    expect(await screen.findByLabelText('Add attachments')).toBeDisabled();
    expect(screen.getByText('5 / 5')).toBeInTheDocument();
  });

  it('removes a file only after confirmation', async () => {
    let stored = [attachment('a1', 'blank-screen.png', 'image/png')];
    const calls = fakeApi((method) => {
      if (method === 'DELETE') {
        stored = [];
        return json(null, 204);
      }
      return stored;
    });
    const confirm = vi.spyOn(window, 'confirm').mockReturnValue(false);
    const user = renderList();
    const remove = await screen.findByRole('button', { name: 'Remove blank-screen.png' });

    await user.click(remove);
    expect(calls.some((c) => c.method === 'DELETE')).toBe(false);

    confirm.mockReturnValue(true);
    await user.click(remove);

    expect(confirm).toHaveBeenLastCalledWith('Remove blank-screen.png from this report?');
    expect(await screen.findByText('No files attached.')).toBeInTheDocument();
    expect(calls.find((c) => c.method === 'DELETE')?.path).toBe('/api/reports/r1/attachments/a1');
  });

  it('says so when a file cannot be removed', async () => {
    vi.spyOn(window, 'confirm').mockReturnValue(true);
    fakeApi((method) =>
      method === 'DELETE'
        ? json({ detail: 'boom' }, 500)
        : [attachment('a1', 'blank-screen.png', 'image/png')],
    );
    const user = renderList();

    await user.click(await screen.findByRole('button', { name: 'Remove blank-screen.png' }));

    expect(await screen.findByText('Could not remove the file. Try again.')).toBeInTheDocument();
  });
});

describe('Upload plumbing', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it('sends a file as multipart form data and lets the browser set the content type', async () => {
    const fetchSpy = vi
      .spyOn(globalThis, 'fetch')
      .mockResolvedValue(json(attachment('a1', 'blank-screen.png', 'image/png'), 201));
    const png = PNG();

    await api.upload('/reports/r1/attachments', png);

    const [url, init] = fetchSpy.mock.calls[0]!;
    expect(url).toBe('/api/reports/r1/attachments');
    expect(init?.method).toBe('POST');
    expect(init?.headers).toEqual({});
    expect((init?.body as FormData).get('file')).toBe(png);
  });

  it('writes sizes the way people read them', () => {
    expect(formatSize(512)).toBe('512 B');
    expect(formatSize(2048)).toBe('2 KB');
    expect(formatSize(3 * 1024 * 1024)).toBe('3.0 MB');
  });

  it('still answers an ordinary JSON request with a JSON content type', async () => {
    const fetchSpy = vi.spyOn(globalThis, 'fetch').mockResolvedValue(json([]));

    await api.get('/reports/r1/attachments');

    expect(fetchSpy.mock.calls[0]![1]?.headers).toEqual({ 'Content-Type': 'application/json' });
  });
});

describe('Attachments on the report page', () => {
  it('appear under the report itself', async () => {
    vi.restoreAllMocks();
    const { default: ReportDetail } = await import('@/pages/ReportDetail');
    fakeApi((_method, path) =>
      path.endsWith('/attachments')
        ? [attachment('a1', 'blank-screen.png', 'image/png')]
        : {
            id: 'r1',
            title: 'Blank settings page',
            original_text: TEXT,
            logs: null,
            state: 'Draft',
            severity: null,
            created_at: '2026-12-01T00:00:00Z',
            updated_at: '2026-12-01T00:00:00Z',
          },
    );

    renderAt('/reports/:id', '/reports/r1', <ReportDetail />);

    await waitFor(() =>
      expect(screen.getByRole('img', { name: 'blank-screen.png' })).toBeInTheDocument(),
    );
    expect(screen.getByRole('heading', { name: 'Attachments' })).toBeInTheDocument();
  });
});
