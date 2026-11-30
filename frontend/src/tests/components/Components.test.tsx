// White-box tests for the shared components, rendered on their own with
// plain props, so every branch of each one is reached directly rather than
// only through the pages that use them.

import { fireEvent, render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router-dom';
import type { FieldErrors, UseFormRegister } from 'react-hook-form';
import { describe, expect, it, vi } from 'vitest';
import { DuplicateCandidateList } from '@/components/DuplicateCandidateList';
import { EnvironmentReviewPanel } from '@/components/EnvironmentReviewPanel';
import { ExtractedFieldCard } from '@/components/ExtractedFieldCard';
import { FollowUpQuestionList } from '@/components/FollowUpQuestionList';
import { MaskedItemList } from '@/components/MaskedItemList';
import { MissingFieldsList } from '@/components/MissingFieldsList';
import { PasswordInput } from '@/components/PasswordInput';
import { ReportInput } from '@/components/ReportInput';
import { ReportSectionEditor } from '@/components/ReportSectionEditor';
import { SourceTextPanel } from '@/components/SourceTextPanel';
import type { ReportInputValues } from '@/lib/reportInputSchema';
import type {
  DuplicateCandidate,
  EditableValues,
  ReportSection,
  TriageRead,
  TriageValue,
} from '@/types/api';

// --- ReportSectionEditor ------------------------------------------------------

const EMPTY_VALUES: EditableValues = {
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

function section(key: string, heading: string, fields: string[]): ReportSection {
  return { key, heading, fields, provided: false, edited: false, lines: [] };
}

function triageValue(value: string, options: string[]): TriageValue {
  return { value, suggested_value: value, reason: 'rule', overridden: false, options };
}

const TRIAGE: TriageRead = {
  severity: triageValue('High', ['Critical', 'High', 'Medium', 'Low']),
  priority: triageValue('P2', ['P1', 'P2']),
  category: triageValue('UI', ['UI', 'Authentication']),
  reproducibility: triageValue('Always', ['Always', 'Sometimes']),
};

function renderEditor(
  target: ReportSection,
  options: { values?: EditableValues; triage?: TriageRead | undefined; isSaving?: boolean } = {},
) {
  const { values = EMPTY_VALUES, isSaving = false } = options;
  // `in`, not a default: a test passes `triage: undefined` on purpose.
  const triage = 'triage' in options ? options.triage : TRIAGE;
  const onSave = vi.fn();
  const onTriageSave = vi.fn();
  const onCancel = vi.fn();
  render(
    <ReportSectionEditor
      section={target}
      values={values}
      triage={triage}
      isSaving={isSaving}
      onSave={onSave}
      onTriageSave={onTriageSave}
      onCancel={onCancel}
    />,
  );
  return { onSave, onTriageSave, onCancel, user: userEvent.setup() };
}

describe('ReportSectionEditor', () => {
  it('saves a triage value chosen from its options', async () => {
    const { onTriageSave, onSave, user } = renderEditor(
      section('severity', 'Severity', ['severity']),
    );

    expect(screen.getByLabelText('Severity')).toHaveValue('High');
    await user.selectOptions(screen.getByLabelText('Severity'), 'Low');
    await user.click(screen.getByRole('button', { name: 'Save' }));

    expect(onTriageSave).toHaveBeenCalledWith('severity', 'Low');
    expect(onSave).not.toHaveBeenCalled();
  });

  it('shows an empty dropdown while triage has not loaded', () => {
    renderEditor(section('priority', 'Priority', ['priority']), { triage: undefined });

    expect(screen.queryAllByRole('option')).toHaveLength(0);
  });

  it('saves frequency and the note together under Additional Information', async () => {
    const { onSave, user } = renderEditor(
      section('additional', 'Additional Information', ['frequency', 'additional_information']),
    );

    await user.type(screen.getByLabelText('Frequency'), 'Every time');
    await user.type(
      screen.getByLabelText('Anything else a developer should know'),
      'Only on Mondays',
    );
    await user.click(screen.getByRole('button', { name: 'Save' }));

    expect(onSave).toHaveBeenCalledWith([
      { field: 'frequency', text: 'Every time' },
      { field: 'additional_information', text: 'Only on Mondays' },
    ]);
  });

  it('starts from the stored frequency and note', () => {
    renderEditor(
      section('additional', 'Additional Information', ['frequency', 'additional_information']),
      { values: { ...EMPTY_VALUES, frequency: 'Daily', additional_information: 'A note' } },
    );

    expect(screen.getByLabelText('Frequency')).toHaveValue('Daily');
    expect(screen.getByLabelText('Anything else a developer should know')).toHaveValue('A note');
  });

  it('starts a list from its items and saves each line trimmed', async () => {
    const { onSave, user } = renderEditor(
      section('error_details', 'Error Details', ['error_messages']),
      { values: { ...EMPTY_VALUES, error_messages: ['E1'] } },
    );
    const box = screen.getByLabelText('Error Details, one per line');

    expect(box).toHaveValue('E1');
    await user.type(box, '{Enter}  E2  ');
    await user.click(screen.getByRole('button', { name: 'Save' }));

    expect(onSave).toHaveBeenCalledWith([{ field: 'error_messages', items: ['E1', 'E2'] }]);
  });

  it('starts the environment from its details and saves name: value lines', async () => {
    const { onSave, user } = renderEditor(section('environment', 'Environment', ['environment']), {
      values: { ...EMPTY_VALUES, environment: [{ name: 'browser', value: 'Chrome' }] },
    });
    const box = screen.getByLabelText('Environment, one detail per line as name: value');

    expect(box).toHaveValue('browser: Chrome');
    await user.type(box, '{Enter}{Enter}os : Windows 11');
    await user.click(screen.getByRole('button', { name: 'Save' }));

    expect(onSave).toHaveBeenCalledWith([
      {
        field: 'environment',
        environment: [
          { name: 'browser', value: 'Chrome' },
          { name: 'os', value: 'Windows 11' },
        ],
      },
    ]);
  });

  it.each([['Chrome'], [': Chrome'], ['browser:']])(
    'rejects the environment line %j and saves nothing',
    async (lineText) => {
      const { onSave, user } = renderEditor(section('environment', 'Environment', ['environment']));

      await user.type(
        screen.getByLabelText('Environment, one detail per line as name: value'),
        lineText,
      );
      await user.click(screen.getByRole('button', { name: 'Save' }));

      expect(screen.getByText(/Write each detail on its own line/)).toBeInTheDocument();
      expect(onSave).not.toHaveBeenCalled();
    },
  );

  it('saves a single text field, starting from its value', async () => {
    const { onSave, user } = renderEditor(section('title', 'Title', ['title']), {
      values: { ...EMPTY_VALUES, title: 'Login' },
    });
    const box = screen.getByLabelText('Title');

    expect(box).toHaveAttribute('rows', '1');
    await user.type(box, ' crash');
    await user.click(screen.getByRole('button', { name: 'Save' }));

    expect(onSave).toHaveBeenCalledWith([{ field: 'title', text: 'Login crash' }]);
  });

  it('gives a longer box to other text fields', () => {
    renderEditor(section('expected', 'Expected', ['expected_behaviour']));

    expect(screen.getByLabelText('Expected')).toHaveAttribute('rows', '3');
  });

  it('shows Saving… and blocks a second save while one is in progress', () => {
    renderEditor(section('summary', 'Summary', ['summary']), { isSaving: true });

    expect(screen.getByRole('button', { name: 'Saving…' })).toBeDisabled();
  });

  it('cancels without saving', async () => {
    const { onCancel, onSave, user } = renderEditor(section('summary', 'Summary', ['summary']));

    await user.click(screen.getByRole('button', { name: 'Cancel' }));

    expect(onCancel).toHaveBeenCalled();
    expect(onSave).not.toHaveBeenCalled();
  });
});

// --- EnvironmentReviewPanel ---------------------------------------------------

describe('EnvironmentReviewPanel', () => {
  function renderPanel(details = [] as Parameters<typeof EnvironmentReviewPanel>[0]['details']) {
    const handlers = {
      onCorrect: vi.fn(),
      onRemove: vi.fn(),
      onSubmitAdditionalDetails: vi.fn(),
    };
    const view = render(
      <EnvironmentReviewPanel details={details} isSubmitting={false} {...handlers} />,
    );
    return { ...handlers, view, user: userEvent.setup() };
  }

  const BROWSER = {
    name: 'browser',
    value: 'Chrome',
    source_quote: 'chrome',
    label: 'Explicit' as const,
  };

  it('corrects a detail in place', async () => {
    const { onCorrect, user } = renderPanel([BROWSER]);

    await user.click(screen.getByRole('button', { name: 'Correct' }));
    const input = screen.getByLabelText('Value for browser');
    await user.clear(input);
    await user.type(input, 'Firefox');
    await user.click(screen.getByRole('button', { name: 'Save' }));

    expect(onCorrect).toHaveBeenCalledWith('browser', 'Firefox');
    expect(screen.getByRole('button', { name: 'Correct' })).toBeInTheDocument();
  });

  it('removes a detail', async () => {
    const { onRemove, user } = renderPanel([BROWSER]);

    await user.click(screen.getByRole('button', { name: 'Remove' }));

    expect(onRemove).toHaveBeenCalledWith('browser');
  });

  it('sends anything else about the setup, trimmed, and clears the box', async () => {
    const { onSubmitAdditionalDetails, user } = renderPanel([BROWSER]);
    const box = screen.getByLabelText(/anything else about the setup/);

    await user.type(box, '  Only with a VPN  ');
    await user.click(screen.getByRole('button', { name: 'Add' }));

    expect(onSubmitAdditionalDetails).toHaveBeenCalledWith('Only with a VPN');
    expect(box).toHaveValue('');
  });

  it('ignores a blank answer even if the form is submitted', () => {
    const { onSubmitAdditionalDetails, view } = renderPanel();

    fireEvent.submit(view.container.querySelector('form')!);

    expect(onSubmitAdditionalDetails).not.toHaveBeenCalled();
    expect(screen.getByLabelText(/What device, browser/)).toBeInTheDocument();
  });
});

// --- DuplicateCandidateList ------------------------------------------------------

function candidate(overrides: Partial<DuplicateCandidate> = {}): DuplicateCandidate {
  return {
    id: 'c1',
    candidate_id: 'row-1',
    source: 'corpus',
    title: 'Login crashes',
    url: 'https://github.com/acme/app/issues/1',
    score: 0.9,
    label: 'Likely duplicate',
    rank: 1,
    decision: null,
    explanation: null,
    ...overrides,
  };
}

describe('DuplicateCandidateList', () => {
  function renderList(candidates: DuplicateCandidate[], comparedCount = 3) {
    render(
      <MemoryRouter>
        <DuplicateCandidateList
          candidates={candidates}
          comparedCount={comparedCount}
          isDeciding={false}
          onDecide={vi.fn()}
        />
      </MemoryRouter>,
    );
  }

  it('says there is nothing to compare against yet', () => {
    renderList([], 0);

    expect(
      screen.getByText('There are no existing issues to compare against yet.'),
    ).toBeInTheDocument();
  });

  it('shows no explanation when the server sent none', () => {
    renderList([candidate({ explanation: undefined as unknown as null })]);

    expect(screen.queryByText('Why it looks similar')).not.toBeInTheDocument();
    expect(screen.getByText(/Existing issue/)).toBeInTheDocument();
  });

  it('lists only matching fields when no key terms are shared', () => {
    renderList([
      candidate({
        explanation: { shared_terms: [], matching_fields: [{ field: 'Browser', value: 'Chrome' }] },
      }),
    ]);

    expect(screen.getByRole('list', { name: 'Matching fields' })).toHaveTextContent(
      'Same browser: Chrome',
    );
    expect(screen.queryByRole('list', { name: 'Shared key terms' })).not.toBeInTheDocument();
  });
});

// --- FollowUpQuestionList, MaskedItemList, MissingFieldsList ----------------------

describe('FollowUpQuestionList', () => {
  it('names a field it has no label for by its own name, and ignores a blank answer', () => {
    const onAnswer = vi.fn();
    const { container } = render(
      <FollowUpQuestionList
        questions={[
          {
            id: 'q1',
            field: 'workaround',
            question: 'Is there a workaround?',
            reason: 'Helps users',
            model_proposed: true,
            answer: null,
            answered_at: null,
          },
        ]}
        onAnswer={onAnswer}
        isSubmitting={false}
      />,
    );

    fireEvent.submit(container.querySelector('form')!);

    expect(screen.getByText('About: workaround')).toBeInTheDocument();
    expect(onAnswer).not.toHaveBeenCalled();
  });
});

describe('MaskedItemList', () => {
  function renderList(restoredValues: string[], manualValues: string[]) {
    const handlers = {
      onRestore: vi.fn(),
      onUnrestore: vi.fn(),
      onAddManual: vi.fn(),
      onRemoveManual: vi.fn(),
    };
    const view = render(
      <MaskedItemList
        items={[{ type: 'email', original_text: 'a@b.co', start: 0, end: 6 }]}
        restoredValues={restoredValues}
        manualValues={manualValues}
        {...handlers}
      />,
    );
    return { ...handlers, view, user: userEvent.setup() };
  }

  it('masks a restored item again', async () => {
    const { onUnrestore, onRestore, user } = renderList(['a@b.co'], []);

    await user.click(screen.getByRole('button', { name: 'Mask again' }));

    expect(onUnrestore).toHaveBeenCalledWith('a@b.co');
    expect(onRestore).not.toHaveBeenCalled();
  });

  it('removes a value the person marked by hand', async () => {
    const { onRemoveManual, user } = renderList([], ['secret-word']);

    await user.click(screen.getByRole('button', { name: 'Remove' }));

    expect(onRemoveManual).toHaveBeenCalledWith('secret-word');
  });

  it('ignores a blank manual value even if the form is submitted', () => {
    const { onAddManual, view } = renderList([], []);

    fireEvent.submit(view.container.querySelector('form')!);

    expect(onAddManual).not.toHaveBeenCalled();
  });
});

describe('MissingFieldsList', () => {
  it('says nothing is missing when every count is zero', () => {
    render(
      <MissingFieldsList
        data={{ analysed_reports: 2, fields: [{ field: 'steps', name: 'Steps', count: 0 }] }}
      />,
    );

    expect(screen.getByText(/Nothing is missing from your analysed reports/)).toBeInTheDocument();
  });
});

// --- Small inputs and panels ---------------------------------------------------------

describe('PasswordInput', () => {
  it('shows and hides the password', async () => {
    const user = userEvent.setup();
    render(<PasswordInput aria-label="Password" className="extra" />);
    const input = screen.getByLabelText('Password');

    expect(input).toHaveAttribute('type', 'password');
    expect(input).toHaveClass('extra');
    await user.click(screen.getByRole('button', { name: 'Show password' }));
    expect(input).toHaveAttribute('type', 'text');
    await user.click(screen.getByRole('button', { name: 'Hide password' }));
    expect(input).toHaveAttribute('type', 'password');
  });
});

describe('ExtractedFieldCard', () => {
  it('explains an Inferred value and tolerates no source handler', async () => {
    const user = userEvent.setup();
    render(
      <ExtractedFieldCard
        title="Summary"
        field={{
          value: 'The login page closes',
          source_quote: 'login crashes',
          label: 'Inferred',
          confidence: 0.6,
          reason: 'Implied by the crash',
        }}
      />,
    );

    await user.click(screen.getByRole('button', { name: 'View source text' }));

    expect(screen.getByText('Why: Implied by the crash')).toBeInTheDocument();
  });

  it('offers no source link without a quote, and no reason for an Inferred value without one', () => {
    render(
      <ExtractedFieldCard
        title="Summary"
        field={{
          value: 'Something',
          source_quote: null,
          label: 'Inferred',
          confidence: null,
          reason: null,
        }}
      />,
    );

    expect(screen.queryByRole('button', { name: 'View source text' })).not.toBeInTheDocument();
    expect(screen.queryByText(/^Why:/)).not.toBeInTheDocument();
  });
});

describe('SourceTextPanel', () => {
  it('shows the text unhighlighted when the quote is not in it', () => {
    const { container } = render(
      <SourceTextPanel text="Login crashes" highlight="not in the text" />,
    );

    expect(container.querySelector('mark')).toBeNull();
    expect(screen.getByText('Login crashes')).toBeInTheDocument();
  });
});

describe('ReportInput', () => {
  const register = ((name: string) => ({
    name,
    onChange: vi.fn(),
    onBlur: vi.fn(),
    ref: vi.fn(),
  })) as unknown as UseFormRegister<ReportInputValues>;

  it('shows the logs error and counts from zero when values are not set yet', () => {
    const errors = {
      logs: { type: 'max', message: 'Logs must be 50,000 characters or fewer' },
    } as FieldErrors<ReportInputValues>;

    render(
      <ReportInput
        register={register}
        errors={errors}
        textValue={undefined as unknown as string}
        logsValue={undefined as unknown as string}
      />,
    );

    expect(screen.getByText('Logs must be 50,000 characters or fewer')).toBeInTheDocument();
    expect(screen.getByLabelText(/^Logs/)).toHaveAttribute('aria-describedby', 'logs-error');
    expect(screen.getByText('0 / 10,000')).toBeInTheDocument();
    expect(screen.getByText('0 / 50,000')).toBeInTheDocument();
  });
});
