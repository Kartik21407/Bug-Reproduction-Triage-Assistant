// The rules for attaching screenshots and PDFs to a report, checked in the
// browser before anything is sent. The server checks the same rules again
// (backend/app/api/attachments.py), and is the one that decides.

export const MAX_ATTACHMENT_BYTES = 4 * 1024 * 1024;
export const MAX_ATTACHMENTS = 5;
export const ACCEPTED_TYPES = [
  'image/png',
  'image/jpeg',
  'image/gif',
  'image/webp',
  'application/pdf',
];
/** For the file input's `accept`, so the picker offers only these. */
export const ACCEPT_ATTRIBUTE = ACCEPTED_TYPES.join(',');

export function attachmentUrl(reportId: string, attachmentId: string): string {
  return `/api/reports/${reportId}/attachments/${attachmentId}`;
}

export function formatSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${Math.round(bytes / 1024)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

/** Why this file cannot be attached, or null when it can. */
export function fileProblem(file: File): string | null {
  if (!ACCEPTED_TYPES.includes(file.type)) {
    return `${file.name}: only images (PNG, JPEG, GIF, WebP) and PDF files can be attached.`;
  }
  if (file.size === 0) return `${file.name}: the file is empty.`;
  if (file.size > MAX_ATTACHMENT_BYTES) return `${file.name}: each file can be at most 4 MB.`;
  return null;
}

/** Splits newly picked files into those that can be added beside the
 * `alreadyChosen` count and a message for each one that cannot. */
export function sortPickedFiles(
  picked: File[],
  alreadyChosen: number,
): { accepted: File[]; problems: string[] } {
  const accepted: File[] = [];
  const problems: string[] = [];
  for (const file of picked) {
    const problem = fileProblem(file);
    if (problem) {
      problems.push(problem);
    } else if (alreadyChosen + accepted.length >= MAX_ATTACHMENTS) {
      problems.push(`${file.name}: a report can have at most ${MAX_ATTACHMENTS} attachments.`);
    } else {
      accepted.push(file);
    }
  }
  return { accepted, problems };
}
