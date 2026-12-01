// Where a settings page sends the person back to once they are done, carried
// in the address as ?return=. Only a path to one of the person's own reports
// in this app is accepted; anything else (another site, `//evil.example`, a
// `javascript:` link) is ignored, so the parameter can never be used to send
// someone off the app.

const REPORT_PATH = /^\/reports\/[A-Za-z0-9-]+(\/[a-z]+)?$/;

export function safeReturnPath(value: string | null): string | null {
  return value && REPORT_PATH.test(value) ? value : null;
}

/** The GitHub settings page, coming back to `path` afterwards. */
export function githubSettingsFrom(path: string): string {
  return `/settings/github?return=${encodeURIComponent(path)}`;
}
