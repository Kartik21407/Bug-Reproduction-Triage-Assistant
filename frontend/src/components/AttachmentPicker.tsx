// Picks screenshots and PDFs to send with a new report. Nothing is uploaded
// here: the files are held until the report itself is created, then sent
// by the page (NewReport).

import type { ChangeEvent } from 'react';
import { ACCEPT_ATTRIBUTE, MAX_ATTACHMENTS, formatSize, sortPickedFiles } from '@/lib/attachments';

interface AttachmentPickerProps {
  files: File[];
  problems: string[];
  disabled?: boolean;
  onChange: (files: File[], problems: string[]) => void;
}

export function AttachmentPicker({ files, problems, disabled, onChange }: AttachmentPickerProps) {
  const full = files.length >= MAX_ATTACHMENTS;

  const handlePick = (event: ChangeEvent<HTMLInputElement>) => {
    // A file input's change event always carries a file list.
    const picked = Array.from(event.target.files!);
    // Cleared so that picking the same file again, after removing it, still
    // fires a change.
    event.target.value = '';
    const { accepted, problems: found } = sortPickedFiles(picked, files.length);
    onChange([...files, ...accepted], found);
  };

  return (
    <div className="flex flex-col gap-2">
      <div className="flex items-center justify-between">
        <label htmlFor="attachments" className="text-sm font-medium">
          Attachments <span className="font-normal text-muted-foreground">(optional)</span>
        </label>
        <span className="text-xs text-muted-foreground">
          {files.length} / {MAX_ATTACHMENTS}
        </span>
      </div>
      <p className="text-xs text-muted-foreground">
        Screenshots (PNG, JPEG, GIF, WebP) or PDF files, up to 4 MB each.
      </p>
      <input
        id="attachments"
        type="file"
        multiple
        accept={ACCEPT_ATTRIBUTE}
        disabled={disabled || full}
        onChange={handlePick}
        className="text-sm file:mr-3 file:cursor-pointer file:rounded-md file:border file:bg-white file:px-3 file:py-1.5 file:text-sm disabled:opacity-50"
      />

      {problems.length > 0 && (
        <ul role="alert" className="flex flex-col gap-1 text-sm text-destructive">
          {problems.map((problem) => (
            <li key={problem}>{problem}</li>
          ))}
        </ul>
      )}

      {files.length > 0 && (
        <ul aria-label="Files to attach" className="flex flex-col gap-2">
          {files.map((file, index) => (
            <li
              key={`${file.name}-${index}`}
              className="flex items-center justify-between rounded-md border bg-white px-3 py-2 text-sm"
            >
              <span className="truncate">
                {file.type === 'application/pdf' ? 'PDF' : 'Image'} · {file.name}{' '}
                <span className="text-muted-foreground">({formatSize(file.size)})</span>
              </span>
              <button
                type="button"
                disabled={disabled}
                onClick={() =>
                  onChange(
                    files.filter((_, i) => i !== index),
                    [],
                  )
                }
                className="btn-secondary px-2 py-1 text-xs"
                aria-label={`Remove ${file.name}`}
              >
                Remove
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
