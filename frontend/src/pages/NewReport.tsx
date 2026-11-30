// Page for submitting a new bug report with optional logs (US-04, US-05)
// and optional screenshots or PDF files.

import { useState } from 'react';
import { useForm } from 'react-hook-form';
import { zodResolver } from '@hookform/resolvers/zod';
import { Link } from 'react-router-dom';
import { useCreateReport } from '@/hooks/useReports';
import { uploadAttachment } from '@/hooks/useAttachments';
import { ApiRequestError } from '@/lib/api';
import { ErrorState } from '@/components/states';
import { ReportInput } from '@/components/ReportInput';
import { AttachmentPicker } from '@/components/AttachmentPicker';
import {
  emptyReportInputValues,
  reportInputSchema,
  type ReportInputValues,
} from '@/lib/reportInputSchema';

interface Submitted {
  id: string;
  attached: number;
}

function confirmation({ attached }: Submitted): string {
  if (attached === 0) return 'Report submitted.';
  return `Report submitted with ${attached} attachment${attached === 1 ? '' : 's'}.`;
}

export default function NewReport() {
  const createReport = useCreateReport();
  const [files, setFiles] = useState<File[]>([]);
  const [pickProblems, setPickProblems] = useState<string[]>([]);
  const [uploadProblems, setUploadProblems] = useState<string[]>([]);
  const [submitted, setSubmitted] = useState<Submitted | null>(null);
  const {
    register,
    handleSubmit,
    watch,
    reset,
    formState: { errors, isSubmitting },
  } = useForm<ReportInputValues>({
    resolver: zodResolver(reportInputSchema),
    defaultValues: emptyReportInputValues,
  });

  const textValue = watch('original_text');
  const logsValue = watch('logs');

  // The report is created first; each file is then sent to it. A file that
  // fails does not undo the report: the reporter is told which file did not
  // make it, and can add it again from the report's page.
  const onSubmit = handleSubmit(async (values) => {
    setSubmitted(null);
    setUploadProblems([]);
    let reportId: string;
    try {
      const report = await createReport.mutateAsync({
        original_text: values.original_text,
        logs: values.logs || undefined,
      });
      reportId = report.id;
    } catch {
      return; // Shown from createReport.error below.
    }

    const failed: string[] = [];
    for (const file of files) {
      try {
        await uploadAttachment(reportId, file);
      } catch (error) {
        const reason =
          error instanceof ApiRequestError ? error.message : 'the upload failed. Try again.';
        failed.push(`${file.name}: ${reason}`);
      }
    }

    setSubmitted({ id: reportId, attached: files.length - failed.length });
    setUploadProblems(failed);
    setFiles([]);
    setPickProblems([]);
    reset(emptyReportInputValues);
  });

  // US-04 criterion 4: a Clear button empties the box, after confirmation.
  const handleClear = () => {
    if (window.confirm('Clear this report? Anything typed will be lost.')) {
      reset(emptyReportInputValues);
      setFiles([]);
      setPickProblems([]);
      setUploadProblems([]);
      setSubmitted(null);
      createReport.reset();
    }
  };

  const serverError =
    createReport.error instanceof ApiRequestError
      ? createReport.error.message
      : createReport.error
        ? 'Something went wrong. Try again.'
        : null;

  return (
    <div className="mx-auto flex max-w-2xl flex-col gap-6 p-6">
      <div>
        <h1 className="text-xl font-semibold">New report</h1>
        <p className="text-sm text-muted-foreground">
          Paste the bug description as you have it. Add logs separately below if you have them.
        </p>
      </div>

      {submitted && (
        <div role="status" className="flex items-center justify-between rounded-md bg-muted p-3">
          <p className="text-sm">{confirmation(submitted)}</p>
          <Link to={`/reports/${submitted.id}`} className="text-sm font-medium text-primary">
            View report
          </Link>
        </div>
      )}

      {uploadProblems.length > 0 && (
        <div role="alert" className="rounded-lg border border-destructive/50 p-4 text-sm">
          <p className="font-medium text-destructive">Some files were not attached:</p>
          <ul className="mt-1 list-disc pl-5 text-destructive">
            {uploadProblems.map((problem) => (
              <li key={problem}>{problem}</li>
            ))}
          </ul>
        </div>
      )}

      {serverError && <ErrorState message={serverError} />}

      <form onSubmit={onSubmit} noValidate className="flex flex-col gap-4">
        <ReportInput
          register={register}
          errors={errors}
          textValue={textValue}
          logsValue={logsValue}
        />

        <AttachmentPicker
          files={files}
          problems={pickProblems}
          disabled={isSubmitting}
          onChange={(next, problems) => {
            setFiles(next);
            setPickProblems(problems);
          }}
        />

        <div className="flex gap-3">
          <button type="submit" disabled={isSubmitting} className="btn-primary px-3 py-2 text-sm">
            {isSubmitting ? 'Submitting…' : 'Submit'}
          </button>
          <button type="button" onClick={handleClear} className="btn-secondary px-3 py-2 text-sm">
            Clear
          </button>
        </div>
      </form>
    </div>
  );
}
