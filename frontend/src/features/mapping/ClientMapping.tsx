import { useEffect, useRef, useState } from "react";
import { CircleAlert, CircleCheck, Link2, Users } from "lucide-react";
import { PageHeader } from "@/components/shell/PageHeader";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { EmptyState } from "@/components/ui/empty-state";
import { ErrorState } from "@/components/ui/error-state";
import { SkeletonText } from "@/components/ui/skeleton";
import { ToastProvider, useToast } from "@/components/ui/toast";
import {
  ApiError,
  ConflictError,
  useCreateClient,
  useDecideSuggestion,
  useRegistryClients,
  useSuggestions,
  useUnlinkedRecords,
  type RegistryClient,
  type UnlinkedRecord,
} from "./api";
import { DeleteDialog, LinkDialog, RenameDialog } from "./ClientDialogs";
import { mappingStrings as s } from "./strings";

const TH =
  "px-4 py-2 font-mono text-caption font-medium uppercase text-text-secondary";
const SECTION_H2 = "mb-3 text-heading-2 text-text-primary";
const CARD =
  "overflow-hidden rounded-lg border border-border-default bg-bg-surface shadow-sm";
const LIVE =
  "mb-4 flex items-center gap-2 rounded-md border px-4 py-2 text-body";

// The toast region lives here, not in the app shell: only this screen shows toasts so far.
export function ClientMapping() {
  return (
    <ToastProvider>
      <ClientMappingScreen />
    </ToastProvider>
  );
}

function ClientMappingScreen() {
  const suggestions = useSuggestions();
  const decide = useDecideSuggestion();
  const clients = useRegistryClients();
  const unlinked = useUnlinkedRecords();
  const create = useCreateClient();
  const toast = useToast();
  const busy = decide.isPending || create.isPending;
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");
  const [createError, setCreateError] = useState("");
  const heading = useRef<HTMLHeadingElement>(null);
  const [dialog, setDialog] = useState<{
    kind: "rename" | "delete";
    client: RegistryClient;
  } | null>(null);
  const [linking, setLinking] = useState<UnlinkedRecord | null>(null);
  // undefined: nothing to do; null: the heading; a string: the id of the element to focus.
  const focusAfter = useRef<string | null | undefined>(undefined);

  // The decided row unmounts and takes the focus with it: move the focus to the next row, or to the heading.
  useEffect(() => {
    // A disabled button takes no focus: wait until the request is over.
    if (focusAfter.current === undefined || busy) return;
    const target = focusAfter.current
      ? (document.getElementById(focusAfter.current) ?? heading.current)
      : heading.current;
    focusAfter.current = undefined;
    target?.focus();
  });

  // After a 404 or 409 the reload drops the row, so the focus goes to the next row. Else the row stays.
  const failed = (err: unknown, own: string, next: string | null) => {
    const status = err instanceof ApiError ? err.status : 0;
    focusAfter.current = status === 404 || status === 409 ? next : own;
    setNotice("");
    setError(status === 409 ? s.decided : status === 404 ? s.gone : s.failed);
  };

  // A closed dialog gives the focus back to its row. A deleted or missing client has no row: go to the table heading.
  const closeDialog = (message?: string, gone = false) => {
    if (message || gone)
      focusAfter.current =
        message && dialog?.kind === "rename" ? undefined : "clients-heading";
    setDialog(null);
    setNotice("");
    setError(gone ? s.clientGone : "");
    if (message) toast.success(message);
  };

  const createFrom = (
    record: UnlinkedRecord,
    next: UnlinkedRecord | undefined,
  ) => {
    // Clear first: the same message twice is announced again.
    setCreateError("");
    create.mutate(record, {
      onSuccess: () => {
        focusAfter.current = next
          ? `create-${next.source}-${next.sourceId}`
          : "unlinked-heading";
        setError("");
        setCreateError("");
        setNotice("");
        toast.success(s.created(record.name));
      },
      onError: (err) => {
        // The row is gone after "already linked" or a 404: the focus goes to the next row. Else the row stays.
        const status = err instanceof ApiError ? err.status : 0;
        const linked = err instanceof ConflictError && err.reason === "linked";
        const rowGone = linked || status === 404;
        focusAfter.current = rowGone
          ? next
            ? `create-${next.source}-${next.sourceId}`
            : "unlinked-heading"
          : `create-${record.source}-${record.sourceId}`;
        setNotice("");
        setCreateError(
          err instanceof ConflictError
            ? err.reason === "name"
              ? s.nameTaken
              : s.alreadyLinked
            : status === 404
              ? s.recordGone
              : status === 422
                ? s.recordRejected
                : s.failed,
        );
      },
    });
  };

  // The linked or missing record has no row after the reload: the focus goes to the table heading.
  const linkDone = (message: string) => {
    focusAfter.current = "unlinked-heading";
    setLinking(null);
    setNotice("");
    setError("");
    toast.success(message);
  };

  // The trigger may be gone or disabled after the reload (last client deleted): the heading is stable.
  const linkStale = (message: string) => {
    focusAfter.current = "unlinked-heading";
    setLinking(null);
    setNotice("");
    setError(message);
  };

  const noClient = clients.isSuccess && clients.data.length === 0;

  return (
    <>
      <PageHeader title={s.title} meta={s.meta} />
      {/* Both live regions stay mounted, so a screen reader announces each change (WCAG 4.1.3). */}
      <div role="status">
        {notice && (
          <p
            className={`${LIVE} border-success-border bg-success-bg text-success-fg`}
          >
            <CircleCheck aria-hidden="true" className="size-4 shrink-0" />
            {notice}
          </p>
        )}
      </div>
      <div role="alert">
        {error && (
          <p
            className={`${LIVE} border-error-border bg-error-bg text-error-fg`}
          >
            <CircleAlert aria-hidden="true" className="size-4 shrink-0" />
            {error}
          </p>
        )}
      </div>
      <section aria-labelledby="suggestions-heading">
        <h2
          id="suggestions-heading"
          ref={heading}
          tabIndex={-1}
          className={SECTION_H2}
        >
          {s.suggestionsTitle}
        </h2>
        {suggestions.isPending && (
          <div role="status">
            <SkeletonText lines={3} />
          </div>
        )}
        {suggestions.isError && (
          <ErrorState
            title={s.loadFailedTitle}
            description={s.loadFailedBody}
            onRetry={() => void suggestions.refetch()}
          />
        )}
        {suggestions.isSuccess && suggestions.data.length === 0 && (
          <EmptyState
            compact
            icon={<Link2 className="size-5" />}
            title={s.suggestionsEmpty}
            description={s.suggestionsEmptyBody}
          />
        )}
        {suggestions.isSuccess && suggestions.data.length > 0 && (
          <div className={CARD}>
            <table className="w-full text-left text-body">
              <caption className="sr-only">{s.suggestionsCaption}</caption>
              <thead>
                <tr className="bg-bg-subtle">
                  {[
                    s.columnSource,
                    s.columnClient,
                    s.columnConfidence,
                    s.columnReason,
                    s.columnActions,
                  ].map((c) => (
                    <th key={c} scope="col" className={TH}>
                      {c}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {suggestions.data.map((sg, index) => {
                  const record = sg.sourceRecord.name;
                  const client = sg.aiadRecord.name;
                  const next =
                    suggestions.data[index + 1] ?? suggestions.data[index - 1];
                  const act = (action: "confirm" | "reject") =>
                    decide.mutate(
                      { id: sg.id, action },
                      {
                        onSuccess: () => {
                          focusAfter.current = next
                            ? `confirm-${next.id}`
                            : null;
                          setError("");
                          setNotice(
                            action === "confirm"
                              ? s.confirmed(record, client)
                              : s.rejected(record),
                          );
                        },
                        onError: (err) =>
                          failed(
                            err,
                            `confirm-${sg.id}`,
                            next ? `confirm-${next.id}` : null,
                          ),
                      },
                    );
                  return (
                    <tr key={sg.id} className="border-t border-border-default">
                      <td className="px-4 py-3">
                        <Badge kind="tag">
                          {s.source(sg.sourceRecord.source)}
                        </Badge>{" "}
                        <span className="text-label">{record}</span>
                      </td>
                      <td className="px-4 py-3 text-label">{client}</td>
                      <td className="px-4 py-3 font-mono tabular-nums">
                        {s.confidence(sg.confidence)}
                      </td>
                      <td className="px-4 py-3 text-text-secondary">
                        {sg.reason}
                      </td>
                      <td className="px-4 py-3">
                        <div className="flex gap-2">
                          <Button
                            id={`confirm-${sg.id}`}
                            size="sm"
                            disabled={busy}
                            aria-label={s.confirmLabel(record, client)}
                            onClick={() => act("confirm")}
                          >
                            {s.confirm}
                          </Button>
                          <Button
                            size="sm"
                            variant="secondary"
                            disabled={busy}
                            aria-label={s.rejectLabel(record, client)}
                            onClick={() => act("reject")}
                          >
                            {s.reject}
                          </Button>
                        </div>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </section>
      <section aria-labelledby="clients-heading" className="mt-8">
        <h2 id="clients-heading" tabIndex={-1} className={SECTION_H2}>
          {s.clientsTitle}
        </h2>
        {clients.isPending && (
          <div role="status">
            <SkeletonText lines={3} />
          </div>
        )}
        {clients.isError && (
          <ErrorState
            title={s.clientsLoadFailedTitle}
            description={s.loadFailedBody}
            onRetry={() => void clients.refetch()}
          />
        )}
        {clients.isSuccess && clients.data.length === 0 && (
          <EmptyState
            compact
            icon={<Users className="size-5" />}
            title={s.clientsEmpty}
            description={s.clientsEmptyBody}
          />
        )}
        {clients.isSuccess && clients.data.length > 0 && (
          <div className={CARD}>
            <table className="w-full text-left text-body">
              <caption className="sr-only">{s.clientsCaption}</caption>
              <thead>
                <tr className="bg-bg-subtle">
                  {[s.columnName, s.columnLinks, s.columnActions].map((c) => (
                    <th key={c} scope="col" className={TH}>
                      {c}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {clients.data.map((client) => (
                  <tr
                    key={client.id}
                    className="border-t border-border-default"
                  >
                    <td className="px-4 py-3 text-label">{client.name}</td>
                    <td className="px-4 py-3">
                      {client.links.length === 0 ? (
                        <span className="text-text-secondary">{s.noLinks}</span>
                      ) : (
                        <ul className="flex flex-col gap-1">
                          {client.links.map((link) => (
                            <li key={`${link.source}-${link.sourceId}`}>
                              <Badge kind="tag">{s.source(link.source)}</Badge>{" "}
                              <span className="text-label">{link.name}</span>
                            </li>
                          ))}
                        </ul>
                      )}
                    </td>
                    <td className="px-4 py-3">
                      <div className="flex gap-2">
                        <Button
                          size="sm"
                          variant="secondary"
                          aria-label={s.renameLabel(client.name)}
                          onClick={() => setDialog({ kind: "rename", client })}
                        >
                          {s.rename}
                        </Button>
                        <Button
                          size="sm"
                          variant="secondary"
                          aria-label={s.deleteLabel(client.name)}
                          onClick={() => setDialog({ kind: "delete", client })}
                        >
                          {s.delete}
                        </Button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
      <section aria-labelledby="unlinked-heading" className="mt-8">
        <h2 id="unlinked-heading" tabIndex={-1} className={SECTION_H2}>
          {s.unlinkedTitle}
        </h2>
        {/* Stays mounted, so a screen reader announces a failed create next to the table (WCAG 4.1.3). */}
        <div role="alert">
          {createError && (
            <p
              className={`${LIVE} border-error-border bg-error-bg text-error-fg`}
            >
              <CircleAlert aria-hidden="true" className="size-4 shrink-0" />
              {createError}
            </p>
          )}
        </div>
        {unlinked.isPending && (
          <div role="status">
            <SkeletonText lines={3} />
          </div>
        )}
        {unlinked.isError && (
          <ErrorState
            title={s.unlinkedLoadFailedTitle}
            description={s.loadFailedBody}
            onRetry={() => void unlinked.refetch()}
          />
        )}
        {unlinked.isSuccess && unlinked.data.length === 0 && (
          <EmptyState
            compact
            icon={<Link2 className="size-5" />}
            title={s.unlinkedEmpty}
            description={s.unlinkedEmptyBody}
          />
        )}
        {unlinked.isSuccess && unlinked.data.length > 0 && noClient && (
          <p id="link-hint" className="mb-3 text-body text-text-secondary">
            {s.linkNoClient}
          </p>
        )}
        {unlinked.isSuccess && unlinked.data.length > 0 && (
          <div className={CARD}>
            <table className="w-full text-left text-body">
              <caption className="sr-only">{s.unlinkedCaption}</caption>
              <thead>
                <tr className="bg-bg-subtle">
                  {[s.columnSource, s.columnRecord, s.columnActions].map(
                    (c) => (
                      <th key={c} scope="col" className={TH}>
                        {c}
                      </th>
                    ),
                  )}
                </tr>
              </thead>
              <tbody>
                {unlinked.data.map((record, index) => (
                  <tr
                    key={`${record.source}-${record.sourceId}`}
                    className="border-t border-border-default"
                  >
                    <td className="px-4 py-3">
                      <Badge kind="tag">{s.source(record.source)}</Badge>
                    </td>
                    <td className="px-4 py-3 text-label">{record.name}</td>
                    <td className="px-4 py-3">
                      <div className="flex gap-2">
                        <Button
                          id={`create-${record.source}-${record.sourceId}`}
                          size="sm"
                          disabled={busy}
                          aria-label={s.createLabel(record.name)}
                          onClick={() =>
                            createFrom(
                              record,
                              unlinked.data[index + 1] ??
                                unlinked.data[index - 1],
                            )
                          }
                        >
                          {s.createClient}
                        </Button>
                        <Button
                          size="sm"
                          variant="secondary"
                          disabled={busy || !clients.isSuccess || noClient}
                          aria-describedby={noClient ? "link-hint" : undefined}
                          aria-label={s.linkLabel(record.name)}
                          onClick={() => setLinking(record)}
                        >
                          {s.linkToClient}
                        </Button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
      {linking && clients.isSuccess && (
        <LinkDialog
          record={linking}
          clients={clients.data}
          onClose={() => setLinking(null)}
          onDone={linkDone}
          onStale={linkStale}
        />
      )}
      {dialog?.kind === "rename" && (
        <RenameDialog
          client={dialog.client}
          onClose={() => setDialog(null)}
          onDone={closeDialog}
          onGone={() => closeDialog(undefined, true)}
        />
      )}
      {dialog?.kind === "delete" && (
        <DeleteDialog
          client={dialog.client}
          onClose={() => setDialog(null)}
          onDone={closeDialog}
          onGone={() => closeDialog(undefined, true)}
        />
      )}
    </>
  );
}
