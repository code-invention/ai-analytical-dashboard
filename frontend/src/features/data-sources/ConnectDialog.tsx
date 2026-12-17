import { Fragment, useEffect, useId, useRef, useState, type FormEvent, type RefObject } from 'react';
import { useQueryClient } from '@tanstack/react-query';
import { ArrowUpRight, CircleAlert, CircleCheck } from 'lucide-react';
import { Alert } from '@/components/ui/alert';
import { Button } from '@/components/ui/button';
import { Dialog } from '@/components/ui/dialog';
import { Stepper } from '@/components/ui/stepper';
import { cn } from '@/lib/utils';
import { connectorsKey, type SourceId } from './api';
import {
  connectSource,
  MAX_LENGTH,
  MOCO_SUFFIX,
  mocoAccountName,
  mocoAddress,
  SIGN_IN_PROVIDER,
  signInShown,
  SOURCE_FIELDS,
  validate,
  type AccessTestResult,
  type ConnectOutcome,
  type FieldErrors,
  type FieldName,
  type FormValues,
} from './connect';
import { connectStrings as t } from './connect-strings';
import { dataSourcesStrings as s } from './strings';
import { JiraSiteStep } from './JiraSiteStep';
import { FirstImportStep } from './FirstImportStep';
import type { Guard, StepProps } from './StepParts';
import { SourceLogo } from './SourceLogo';
import type { StartStep } from './sync';
import { SyncStep } from './SyncStep';
import { testAccess } from './manage';

// How the browser came back from the provider; the page reads it from the URL and clears it (REQ-096, REQ-097).
export type Returned = 'connected' | 'stopped' | 'failed' | undefined;

type Phase = 'access' | 'site' | 'testing' | 'passed' | 'failed' | StartStep;

const EMPTY: FormValues = { baseUrl: '', account: '', secret: '' };

interface ConnectDialogProps {
  source: SourceId;
  tenantId: string;
  // `passed` is true when the test passed and the access is stored.
  onClose: (passed: boolean) => void;
  // "Continue setup" opens the dialog at the first open step, with the saved selection.
  startAt?: StartStep;
  returned?: Returned;
  // The sign-in replaced an access, and the provider did not confirm the end of the old one (REQ-095).
  oldGrantLeft?: boolean;
  // True when the server has the sign-in settings of the provider of this source.
  oauthAvailable?: boolean;
  // A Jira sign-in is stored and its site is not: the Admin left the dialog before the choice (REQ-097).
  siteMissing?: boolean;
}

// The values, and so the secret, live in this component state only (REQ-089).
export function ConnectDialog({ source, tenantId, onClose, startAt, returned, oldGrantLeft, oauthAvailable, siteMissing }: ConnectDialogProps) {
  const queryClient = useQueryClient();
  const [values, setValues] = useState<FormValues>(EMPTY);
  const [errors, setErrors] = useState<FieldErrors>({});
  // After a Jira sign-in the site of the access comes first, also when the Admin continues later (REQ-097).
  const siteFirst = source === 'jira' && (returned === 'connected' || siteMissing === true);
  const [phase, setPhase] = useState<Phase>(siteMissing ? 'site' : (startAt ?? (returned === 'connected' ? (siteFirst ? 'site' : 'testing') : 'access')));
  const [siteUrl, setSiteUrl] = useState<string>();
  const [result, setResult] = useState<AccessTestResult | null>(null);
  const [unavailable, setUnavailable] = useState(false);
  const [confirming, setConfirming] = useState(false);
  const headingRef = useRef<HTMLHeadingElement>(null);
  // The message of a stopped or failed return from the provider.
  const returnRef = useRef<HTMLDivElement>(null);
  const formRef = useRef<HTMLFormElement>(null);
  const keepRef = useRef<HTMLButtonElement>(null);
  const run = useRef(0);
  const guardRef = useRef<Guard>({ busy: false });
  const finished = useRef(false);
  const [footerEl, setFooterEl] = useState<HTMLElement | null>(null);
  const mounted = useRef(true);
  // With the sign-in on, the key fields wait behind "Use an API key instead".
  const provider = signInShown(source, oauthAvailable) ? SIGN_IN_PROVIDER[source] : undefined;
  const [keyShown, setKeyShown] = useState(!(provider && oauthAvailable));
  // The new access is stored in both cases. The server gives the text after a key; the page builds it after a sign-in.
  const oldGrant = result?.warning ?? (oldGrantLeft && provider ? t.oldGrantLeft(provider) : undefined);
  const name = s.sourceName(source);
  const fields = SOURCE_FIELDS[source];

  useEffect(() => {
    mounted.current = true;
    return () => {
      mounted.current = false;
    };
  }, []);

  const focusFirstError = (found: FieldErrors) => {
    const field = fields.find((f) => found[f]);
    if (field) formRef.current?.querySelector<HTMLElement>(`[name="${field}"]`)?.focus();
  };

  // The focus goes to the heading of each new step (REQ-076). The first focus is the first field.
  const first = useRef(true);
  const serverErrors = useRef<FieldErrors | null>(null);
  useEffect(() => {
    if (first.current) {
      first.current = false;
      // The browser focuses the close button first; the Admin starts at the first field.
      // After a stopped or failed return the message gets the focus (REQ-076). After a passed return the
      // heading gets it; the result is next in the reading order.
      const target = returned === 'stopped' || returned === 'failed' ? (returnRef.current ?? headingRef.current) : returned ? headingRef.current : null;
      (target ?? formRef.current?.querySelector<HTMLElement>('input') ?? headingRef.current)?.focus();
      return;
    }
    // A server 422 returns to step 1: the first field with an error gets the focus, not the heading.
    if (phase === 'access' && serverErrors.current) {
      focusFirstError(serverErrors.current);
      serverErrors.current = null;
      return;
    }
    headingRef.current?.focus();
    // eslint-disable-next-line react-hooks/exhaustive-deps -- runs on a step change only
  }, [phase]);

  // "Keep editing" removes the button that had the focus: the focus goes to the first field, or to the step heading when the form is not shown.
  const wasConfirming = useRef(false);
  useEffect(() => {
    if (confirming) keepRef.current?.focus();
    else if (wasConfirming.current) (formRef.current?.querySelector<HTMLElement>('input') ?? headingRef.current)?.focus();
    wasConfirming.current = confirming;
  }, [confirming]);

  const dirty = Object.values(values).some((v) => v !== '');
  const inSteps = phase === 'sync' || phase === 'import';
  const saved = phase === 'passed' || inSteps;

  // Escape dismisses a confirmation of a step; the close button always closes the dialog.
  const requestClose = (reason: 'escape' | 'button' = 'button') => {
    // No close while the test runs: it may store the access, and AIAD keeps nothing until the test passes.
    if (phase === 'testing' || (inSteps && guardRef.current.busy)) return;
    if (inSteps && reason === 'escape' && guardRef.current.escape) return guardRef.current.escape();
    // A dialog that opened at a later step reports a change only after the import is queued.
    if (saved || !dirty) onClose(startAt ? finished.current : saved);
    else setConfirming(true);
  };

  // After a return from the provider the access is stored already: the test reads it, and no value is sent.
  // The same holds for a stored sign-in that waits for its site.
  const stored = useRef(returned === 'connected' || siteMissing === true);
  const test = async () => {
    const id = ++run.current;
    setPhase('testing');
    setUnavailable(false);
    const outcome: ConnectOutcome = stored.current
      ? await testAccess(source).then((o): ConnectOutcome => (o.ok ? { kind: 'result', result: o.data } : { kind: 'failed' }))
      : await connectSource(source, values);
    if (outcome.kind === 'result' && outcome.result.ok) {
      void queryClient.invalidateQueries({ queryKey: connectorsKey(tenantId) });
    }
    if (!mounted.current || id !== run.current) return;
    if (outcome.kind === 'invalid') {
      setErrors(outcome.errors);
      setPhase('access');
      serverErrors.current = outcome.errors;
      return;
    }
    if (outcome.kind === 'failed') {
      setUnavailable(true);
      setResult(null);
      setPhase('failed');
      return;
    }
    setResult(outcome.result);
    if (outcome.result.ok) {
      setConfirming(false);
      setPhase('passed');
    } else setPhase('failed');
  };

  useEffect(() => {
    if (returned === 'connected' && !siteFirst) void Promise.resolve().then(test);
    // eslint-disable-next-line react-hooks/exhaustive-deps -- runs once, for the return from the provider
  }, []);

  const submit = (event: FormEvent) => {
    event.preventDefault();
    const keys = validate(source, values);
    const found: FieldErrors = {};
    for (const field of fields) {
      const key = keys[field];
      if (!key) continue;
      const label = t.field(source, field).label;
      found[field] = key === 'required' ? t.required(label) : field === 'baseUrl' ? t.badAddress(source) : t.badEmail;
    }
    setErrors(found);
    if (Object.keys(found).length) focusFirstError(found);
    else void test();
  };

  const done = () => {
    finished.current = true;
    onClose(true);
  };

  const back = () => {
    run.current++;
    stored.current = false;
    setSiteUrl(undefined);
    setPhase('access');
  };

  const stepIndex = phase === 'access' ? 1 : phase === 'sync' ? 3 : phase === 'import' ? 4 : 2;
  // The name of the dialog has the step; the line above the progress bar shows the step to the eye.
  // Two whole texts, not one text in two parts: a browser adds a space between the parts of a name.
  const title = (
    <>
      <span aria-hidden="true">{t.title(name)}</span>
      <span className="sr-only">{t.titleWithStep(name, t.steps[stepIndex - 1])}</span>
    </>
  );

  // Each button has a key: React must not reuse one node for another (a "Keep editing" click turned into "Next").
  let footer;
  if (confirming) {
    footer = (
      <>
        <Button key="discard" variant="secondary" onClick={() => onClose(false)}>
          {t.discard}
        </Button>
        <Button key="keep" ref={keepRef} onClick={() => setConfirming(false)}>
          {t.keepEditing}
        </Button>
      </>
    );
  } else if (phase === 'access') {
    footer = (
      <>
        <Button key="cancel" variant="secondary" onClick={() => requestClose()}>
          {t.cancel}
        </Button>
        {keyShown && (
          <Button key="next" type="submit" form="connect-form">
            {t.next}
          </Button>
        )}
      </>
    );
  } else if (phase === 'site') {
    footer = (
      <Button key="back" variant="secondary" onClick={back}>
        {t.back}
      </Button>
    );
  } else if (phase === 'failed') {
    footer = (
      <>
        <Button key="back" variant="secondary" onClick={back}>
          {t.back}
        </Button>
        <Button key="again" onClick={() => void test()}>
          {t.testAgain}
        </Button>
      </>
    );
  } else if (phase === 'passed') {
    footer = (
      <>
        <Button key="close" variant="secondary" onClick={() => onClose(true)}>
          {t.close}
        </Button>
        <Button key="next" onClick={() => setPhase('sync')}>
          {t.next}
        </Button>
      </>
    );
  } else if (inSteps) {
    // The step puts its own buttons here.
    footer = <div ref={setFooterEl} className="contents" />;
  }

  return (
    <Dialog open icon={<SourceLogo source={source} />} title={title} onRequestClose={requestClose} headingRef={headingRef} footer={footer}>
      <div className="space-y-5">
        <Stepper variant="bar" steps={t.steps} current={stepIndex} />
        {confirming ? (
          <Alert status="warning" title={t.discardTitle} icon={<CircleAlert className="size-4" />}>
            {t.discardBody}
          </Alert>
        ) : (
          <>
            {phase === 'access' && provider && (
              <SignInChoice
                source={source}
                provider={provider}
                available={oauthAvailable === true}
                returned={returned}
                messageRef={returnRef}
                keyShown={keyShown}
                onUseKey={() => {
                  setKeyShown(true);
                  setTimeout(() => formRef.current?.querySelector<HTMLElement>('input')?.focus(), 0);
                }}
              />
            )}
            {phase === 'access' && keyShown && (
              <form id="connect-form" ref={formRef} noValidate onSubmit={submit} className="space-y-4">
                {fields.map((field) => (
                  <Fragment key={field}>
                    <Field
                      source={source}
                      name={field}
                      value={values[field]}
                      error={errors[field]}
                      onChange={(v) => setValues((all) => ({ ...all, [field]: v }))}
                    />
                    {source === 'moco' && field === 'baseUrl' && <MocoGuide address={mocoAddress(values.baseUrl)} />}
                  </Fragment>
                ))}
              </form>
            )}
            {phase === 'site' && (
              <JiraSiteStep
                tenantId={tenantId}
                headingRef={headingRef}
                onResolved={(url) => {
                  setSiteUrl(url);
                  void test();
                }}
              />
            )}
            {siteUrl && (phase === 'testing' || phase === 'passed' || phase === 'failed') && <p className="text-body text-text-primary">{t.siteShown(siteUrl)}</p>}
            {phase === 'testing' && (
              <p role="status" aria-busy="true" className="text-body text-text-secondary">
                {t.testing}
              </p>
            )}
            {phase === 'passed' && result && (
              <Alert status="success" title={t.passed} icon={<CircleCheck className="size-4" />}>
                {result.readable.length > 0 && t.canRead(result.readable)}
              </Alert>
            )}
            {oldGrant && (phase === 'testing' || phase === 'passed' || phase === 'failed') && (
              <Alert status="warning" title={t.oldGrantTitle} icon={<CircleAlert className="size-4" />}>
                {oldGrant}
              </Alert>
            )}
            {inSteps && (
              <StepBody
                phase={phase}
                step={{ source, tenantId, guardRef, footerEl, headingRef, onClose: () => requestClose(), onNext: () => (phase === 'sync' ? setPhase('import') : done()) }}
              />
            )}
            {phase === 'failed' && (
              <Alert status="error" title={t.failedTitle} icon={<CircleAlert className="size-4" />}>
                {unavailable ? t.testUnavailable : result?.message}
              </Alert>
            )}
          </>
        )}
      </div>
    </Dialog>
  );
}

interface SignInChoiceProps {
  source: SourceId;
  provider: string;
  available: boolean;
  returned: Returned;
  // The return message takes the focus from a script only: it is no tab stop.
  messageRef: RefObject<HTMLDivElement | null>;
  keyShown: boolean;
  onUseKey: () => void;
}

// Step 1 for a source with a sign-in: "Connect with <provider>" first, a full-page navigation so that
// the provider sees the browser. The link holds no code, state or token; the API makes them (REQ-096, REQ-097).
function SignInChoice({ source, provider, available, returned, messageRef, keyShown, onUseKey }: SignInChoiceProps) {
  const reasonId = useId();
  const stopped = returned === 'stopped';
  return (
    <div className="space-y-3">
      {(stopped || returned === 'failed') && (
        <Alert
          ref={messageRef}
          tabIndex={-1}
          status={stopped ? 'warning' : 'error'}
          title={stopped ? t.signInStoppedTitle(provider) : t.signInFailedTitle(provider)}
          icon={<CircleAlert className="size-4" />}
        >
          {t.signInNothingSaved(provider)}
        </Alert>
      )}
      <div className="space-y-1">
        {available ? (
          <Button asChild>
            <a href={`/api/admin/connectors/${source}/oauth/start`}>{t.signInConnect(provider)}</a>
          </Button>
        ) : (
          <Button disabled aria-describedby={reasonId}>
            {t.signInConnect(provider)}
          </Button>
        )}
        <p id={available ? undefined : reasonId} className="text-caption text-text-secondary">
          {available ? t.signInHelp(source) : t.signInOff(provider)}
        </p>
        {available && t.signInNote(source) && <p className="text-caption text-text-secondary">{t.signInNote(source)}</p>}
      </div>
      {available && !keyShown && (
        <Button variant="secondary" onClick={onUseKey}>
          {t.useKey}
        </Button>
      )}
    </div>
  );
}

// Step 1 for MOCO: three numbered steps show where the key is, and a link opens the account (REQ-100).
// The link goes to the start page of the account: no direct address of the API page is confirmed.
function MocoGuide({ address }: { address: string | null }) {
  const id = useId();
  return (
    <div className="space-y-2">
      <p id={`${id}-title`} className="text-label text-text-primary">
        {t.mocoStepsTitle}
      </p>
      <ol aria-labelledby={`${id}-title`} className="list-decimal space-y-1 pl-6 text-body text-text-primary">
        {t.mocoSteps.map((step) => (
          <li key={step}>{step}</li>
        ))}
      </ol>
      <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
        {address ? (
          <Button asChild variant="secondary" size="sm">
            <a href={`https://${address}`} target="_blank" rel="noopener noreferrer" aria-label={t.openMocoLabel}>
              {t.openMoco}
              <ArrowUpRight aria-hidden="true" className="size-4" />
            </a>
          </Button>
        ) : (
          // type="button": a disabled submit button in the form stops Enter in a field.
          <Button type="button" variant="secondary" size="sm" disabled aria-describedby={`${id}-reason`}>
            {t.openMoco}
          </Button>
        )}
        <p id={address ? undefined : `${id}-reason`} className="text-caption text-text-secondary">
          {address ? t.openMocoHelp : t.openMocoOff}
        </p>
      </div>
    </div>
  );
}

interface FieldProps {
  source: SourceId;
  name: FieldName;
  value: string;
  error?: string;
  onChange: (value: string) => void;
}

function Field({ source, name, value, error, onChange }: FieldProps) {
  const id = useId();
  const [shown, setShown] = useState(false);
  const { label, help, example } = t.field(source, name);
  const secret = name === 'secret';
  // MOCO: the field holds the account name, and the rest of the address shows after it (REQ-100).
  const suffix = source === 'moco' && name === 'baseUrl' ? MOCO_SUFFIX : undefined;
  const describedBy = `${suffix ? `${id}-suffix ` : ''}${id}-help${error ? ` ${id}-error` : ''}`;
  return (
    <div>
      <label htmlFor={id} className="text-label text-text-primary">
        {label}
      </label>
      <div className="mt-1 flex items-center gap-2">
        <input
          id={id}
          name={name}
          type={secret && !shown ? 'password' : name === 'account' ? 'email' : 'text'}
          autoComplete={secret ? 'new-password' : 'off'}
          data-1p-ignore={secret ? true : undefined}
          data-lpignore={secret ? 'true' : undefined}
          spellCheck={false}
          maxLength={MAX_LENGTH[name]}
          value={value}
          aria-invalid={error ? true : undefined}
          aria-describedby={describedBy}
          onChange={(e) => onChange(e.target.value)}
          onBlur={suffix ? () => onChange(mocoAccountName(value)) : undefined}
          className={cn(
            'block h-9 w-full rounded-md border bg-bg-surface px-3 text-body',
            error ? 'border-error' : 'border-border-control hover:border-border-strong',
            secret && 'font-mono',
          )}
        />
        {suffix && (
          <span id={`${id}-suffix`} className="shrink-0 text-body text-text-secondary">
            {suffix}
          </span>
        )}
        {secret && (
          <Button
            type="button"
            variant="secondary"
            size="sm"
            aria-pressed={shown}
            aria-label={t.showField(label)}
            className="min-w-6 shrink-0"
            onClick={() => setShown((v) => !v)}
          >
            {t.show}
          </Button>
        )}
      </div>
      <p id={`${id}-help`} className="mt-1 text-caption text-text-secondary">
        {help} {example}
      </p>
      {error && (
        <p id={`${id}-error`} className="mt-1 text-caption text-error-fg">
          {error}
        </p>
      )}
    </div>
  );
}

function StepBody({ phase, step }: { phase: Phase; step: StepProps }) {
  return phase === 'sync' ? <SyncStep {...step} /> : <FirstImportStep {...step} />;
}
