// The screenshots and PDFs stored on a report: each one opens in a new tab,
// images show a preview, and files can be added or removed here too.

import { useState, type ChangeEvent } from 'react';
import { useAttachments, useDeleteAttachment, useUploadAttachment } from '@/hooks/useAttachments';
import { ApiRequestError } from '@/lib/api';
import {
  ACCEPT_ATTRIBUTE,
  MAX_ATTACHMENTS,
  attachmentUrl,
  formatSize,
  sortPickedFiles,
} from '@/lib/attachments';

function messageFor(error: unknown, fileName: string): string {
  return `${fileName}: ${error instanceof ApiRequestError ? error.message : 'the upload failed. Try again.'}`;
}

export function AttachmentList({ reportId }: { reportId: string }) {
  const { data: attachments, error } = useAttachments(reportId);
  const upload = useUploadAttachment(reportId);
  const remove = useDeleteAttachment(reportId);
  const [problems, setProblems] = useState<string[]>([]);

  if (error) {
    return (
      <p role="alert" className="text-sm text-destructive">
        Could not load the attachments.
      </p>
    );
  }
  if (!attachments) {
    return <p className="text-sm text-muted-foreground">Loading attachments…</p>;
  }

  const full = attachments.length >= MAX_ATTACHMENTS;

  const handlePick = async (event: ChangeEvent<HTMLInputElement>) => {
    // A file input's change event always carries a file list.
    const picked = Array.from(event.target.files!);
    event.target.value = '';
    const { accepted, problems: found } = sortPickedFiles(picked, attachments.length);
    const failed: string[] = [];
    for (const file of accepted) {
      try {
        await upload.mutateAsync(file);
      } catch (uploadError) {
        failed.push(messageFor(uploadError, file.name));
      }
    }
    setProblems([...found, ...failed]);
  };

  const handleRemove = (id: string, filename: string) => {
    if (window.confirm(`Remove ${filename} from this report?`)) {
      remove.mutate(id);
    }
  };

  return (
    <section aria-labelledby="attachments-heading" className="flex flex-col gap-2">
      <div className="flex items-center justify-between">
        <h2 id="attachments-heading" className="text-sm font-medium">
          Attachments
        </h2>
        <span className="text-xs text-muted-foreground">
          {attachments.length} / {MAX_ATTACHMENTS}
        </span>
      </div>

      {attachments.length === 0 ? (
        <p className="text-sm text-muted-foreground">No files attached.</p>
      ) : (
        <ul className="grid grid-cols-2 gap-3 sm:grid-cols-3">
          {attachments.map((attachment) => {
            const url = attachmentUrl(reportId, attachment.id);
            const isPdf = attachment.content_type === 'application/pdf';
            return (
              <li
                key={attachment.id}
                className="flex flex-col gap-1 rounded-lg border bg-white p-2"
              >
                <a
                  href={url}
                  target="_blank"
                  rel="noreferrer"
                  className="flex h-28 items-center justify-center overflow-hidden rounded-md bg-muted"
                >
                  {isPdf ? (
                    <span className="text-sm font-semibold text-muted-foreground">PDF</span>
                  ) : (
                    <img
                      src={url}
                      alt={attachment.filename}
                      className="h-full w-full object-contain"
                    />
                  )}
                </a>
                <a
                  href={url}
                  target="_blank"
                  rel="noreferrer"
                  className="truncate text-xs hover:underline"
                >
                  {attachment.filename}
                </a>
                <div className="flex items-center justify-between text-xs text-muted-foreground">
                  <span>{formatSize(attachment.size_bytes)}</span>
                  <button
                    type="button"
                    disabled={remove.isPending}
                    onClick={() => handleRemove(attachment.id, attachment.filename)}
                    className="text-destructive hover:underline"
                    aria-label={`Remove ${attachment.filename}`}
                  >
                    Remove
                  </button>
                </div>
              </li>
            );
          })}
        </ul>
      )}

      {remove.isError && (
        <p role="alert" className="text-sm text-destructive">
          Could not remove the file. Try again.
        </p>
      )}
      {problems.length > 0 && (
        <ul role="alert" className="flex flex-col gap-1 text-sm text-destructive">
          {problems.map((problem) => (
            <li key={problem}>{problem}</li>
          ))}
        </ul>
      )}

      <label className="flex flex-col gap-1 text-sm">
        <span className="text-xs text-muted-foreground">
          {upload.isPending ? 'Uploading…' : 'Add images or PDFs (up to 4 MB each)'}
        </span>
        <input
          type="file"
          multiple
          accept={ACCEPT_ATTRIBUTE}
          disabled={full || upload.isPending}
          onChange={handlePick}
          aria-label="Add attachments"
          className="text-sm file:mr-3 file:cursor-pointer file:rounded-md file:border file:bg-white file:px-3 file:py-1.5 file:text-sm disabled:opacity-50"
        />
      </label>
    </section>
  );
}
