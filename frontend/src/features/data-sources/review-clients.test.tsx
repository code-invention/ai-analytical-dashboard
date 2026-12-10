import { configure, act, cleanup, render, screen, waitFor, within } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { RouterProvider, createMemoryHistory } from "@tanstack/react-router";
import userEvent from "@testing-library/user-event";
import { axe } from "jest-axe";
import { afterEach, beforeAll, expect, it, vi } from "vitest";
import { makeRouter } from "@/router";
import { SUCCESS_TOAST_MS } from "@/components/ui/toast";
import { SourceCard } from "./SourceCard";
import type { Connector } from "./api";
import { BUSY_HOST_WAIT_MS, warmUpApp } from "@/test-warmup";

configure({ asyncUtilTimeout: BUSY_HOST_WAIT_MS });
warmUpApp('/admin/data-sources');

afterEach(() => {
  vi.unstubAllGlobals();
  vi.useRealTimers();
});

const base = {
  paused: false,
  lastSuccessAt: null,
  lastRun: null,
  counts: {},
  firstImport: { state: "none", runAfter: null },
};
const connector = (over: Partial<Connector>): Connector =>
  ({ source: "teamos", status: "connected", ...base, ...over }) as Connector;

// Anonymised from the AIAD-327 case.
const records = [
  {
    sourceId: "a1",
    name: "Example Client GmbH",
    group: "g1",
    selected: true,
    hint: null,
  },
  {
    sourceId: "a2",
    name: "Example-Client GmbH",
    group: "g1",
    selected: false,
    hint: { kind: "lookalike", name: "Example Client GmbH" },
  },
  {
    sourceId: "b1",
    name: "Sample AG",
    group: "g2",
    selected: true,
    hint: null,
  },
  {
    sourceId: "c1",
    name: "Demo KG",
    group: "g3",
    selected: false,
    hint: { kind: "existing_client", clientName: "Demo KG" },
  },
];

function fakeApi(
  opts: {
    review?: () => Response;
    connectors?: Connector[];
    post?: () => Response;
  } = {},
) {
  const fetchMock = vi.fn(async (path: string, init?: RequestInit) => {
    if (path === "/api/me")
      return Response.json({
        userId: "u1",
        activeTenant: { id: "t", name: "T" },
        roles: ["admin"],
        tenants: [{ id: "t", name: "T", roles: ["admin"] }],
      });
    if (path === "/api/freshness") return Response.json([]);
    if (path === "/api/auth/csrf") return Response.json({ token: "x" });
    if (path === "/api/admin/connectors")
      return Response.json(opts.connectors ?? [connector({})]);
    if (path.startsWith("/api/admin/registry/clients/review"))
      return opts.review?.() ?? Response.json({ records });
    if (path === "/api/admin/registry/clients/from-source")
      return opts.post?.() ?? Response.json({ created: 2, unchanged: 1 });
    if (path === "/api/admin/connectors/teamos/sync" && init?.method === "POST")
      return new Response(null, { status: 202 });
    return new Response(null, { status: 404 });
  });
  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
}

function renderAt(path: string) {
  const router = makeRouter(createMemoryHistory({ initialEntries: [path] }));
  return render(
    <QueryClientProvider client={new QueryClient()}>
      <RouterProvider router={router} />
    </QueryClientProvider>,
  );
}

const PAGE = "/admin/data-sources/teamos/review-clients";

// The review route renders for the first time in the first test that opens it. One warm-up render gives that cost
// its own hook budget, so the tests wait only for their own data.
beforeAll(async () => {
  fakeApi();
  renderAt(PAGE);
  await screen.findByRole(
    "heading",
    { level: 1, name: "Review clients" },
    { timeout: 50_000 },
  );
  cleanup();
  vi.unstubAllGlobals();
}, 60_000);

it("[REQ-093] a finished import shows one result line with the Berlin end time and the counts", () => {
  render(
    <SourceCard
      connector={connector({
        source: "moco",
        firstImport: {
          state: "succeeded",
          runAfter: null,
          endedAt: "2026-12-08T18:42:00Z",
          counts: { time_entry: 1234, user: 56, absence: 78 },
        },
      })}
    />,
  );
  expect(
    screen.getByText(
      "Import finished on 8 Dec at 19:42: 1,234 time entries, 56 people, 78 absences.",
    ),
  ).toBeInTheDocument();
});

it('[REQ-093] a failed import shows "Sync failed", the cause and "Try again", which starts a backfill', async () => {
  const onRetry = vi.fn();
  render(
    <SourceCard
      connector={connector({
        status: "connected",
        firstImport: { state: "failed", runAfter: null },
        lastRun: { status: "failed", message: "The source did not answer." },
      })}
      onRetry={onRetry}
    />,
  );
  expect(screen.getByText("Sync failed")).toBeInTheDocument();
  expect(screen.getByText("The source did not answer.")).toBeInTheDocument();
  await userEvent.click(screen.getByRole("button", { name: "Try again" }));
  expect(onRetry).toHaveBeenCalled();
});

it('[REQ-093] "Try again" on the page posts a backfill sync', async () => {
  const fetchMock = fakeApi({
    connectors: [
      connector({
        firstImport: { state: "failed", runAfter: null },
        lastRun: { status: "failed", message: "Stopped." },
      }),
    ],
  });
  renderAt("/admin/data-sources");
  await userEvent.click(
    await screen.findByRole("button", { name: "Try again" }),
  );
  await waitFor(() =>
    expect(fetchMock).toHaveBeenCalledWith(
      "/api/admin/connectors/teamos/sync",
      expect.objectContaining({
        method: "POST",
        body: JSON.stringify({ kind: "backfill" }),
      }),
    ),
  );
});

const finished = { state: "succeeded", runAfter: null } as const;

it('[REQ-093] the card offers "Review clients (n)" and it opens the review route', async () => {
  fakeApi({ connectors: [connector({ firstImport: finished })] });
  renderAt("/admin/data-sources");
  const link = await screen.findByRole("link", {
    name: "Review clients (4) from TeamOS",
  });
  expect(link).toHaveAttribute("href", PAGE);
  await userEvent.click(link);
  expect(
    await screen.findByRole("heading", { level: 1, name: "Review clients" }),
  ).toBeInTheDocument();
});

it("[REQ-093] the card shows no review link when no record is unlinked", async () => {
  fakeApi({ review: () => Response.json({ records: [] }) });
  renderAt("/admin/data-sources");
  await screen.findByRole("heading", { name: "TeamOS" });
  await waitFor(() =>
    expect(screen.queryByText(/Review clients/)).not.toBeInTheDocument(),
  );
});

it("[REQ-093] [REQ-076] two look-alike records form one group with the hint and only the first is selected", async () => {
  fakeApi();
  const { container } = renderAt(PAGE);
  const first = await screen.findByRole("checkbox", {
    name: "Select Example Client GmbH",
  });
  const second = screen.getByRole("checkbox", {
    name: "Select Example-Client GmbH",
  });
  expect(first).toBeChecked();
  expect(second).not.toBeChecked();
  expect(first).toHaveAccessibleDescription(
    "These names look alike. AIAD creates one client and suggests the others as links.",
  );
  expect(second).toHaveAccessibleDescription(
    "This name looks like Example Client GmbH. AIAD creates one client and suggests this record as a link.",
  );
  expect(
    screen.getByRole("checkbox", { name: "Select Demo KG" }),
  ).toHaveAccessibleDescription("Looks like the client Demo KG");
  expect((await axe(container)).violations).toEqual([]);
});

it("[REQ-093] the main action sends the selection and shows the API counts as toast and summary", async () => {
  const fetchMock = fakeApi();
  renderAt(PAGE);
  await userEvent.click(
    await screen.findByRole("checkbox", { name: "Select Demo KG" }),
  );
  await userEvent.click(
    screen.getByRole("button", { name: "Create clients from TeamOS" }),
  );
  const call = fetchMock.mock.calls.find(
    ([path]) => path === "/api/admin/registry/clients/from-source",
  )!;
  expect(JSON.parse((call[1] as RequestInit).body as string)).toEqual({
    source: "teamos",
    sourceIds: ["a1", "b1", "c1"],
  });
  const summary = "AIAD created 2 clients. 1 record did not change.";
  const status = await screen.findAllByText(summary);
  expect(status).toHaveLength(2);
});

it("[REQ-076] the toast of the shell stays after the Admin goes back to Data sources, then times out", async () => {
  vi.useFakeTimers({ shouldAdvanceTime: true });
  fakeApi();
  renderAt(PAGE);
  await userEvent.click(
    await screen.findByRole("button", { name: "Create clients from TeamOS" }),
  );
  const summary = "AIAD created 2 clients. 1 record did not change.";
  expect(await screen.findAllByText(summary)).toHaveLength(2);
  await userEvent.click(
    screen.getByRole("link", { name: "Back to Data sources" }),
  );
  expect(
    await screen.findByRole("heading", { name: "Data sources", level: 1 }),
  ).toBeInTheDocument();
  const toast = within(screen.getByRole("group", { name: "Notifications" }));
  expect(toast.getByText(summary)).toBeInTheDocument();
  expect(screen.getAllByRole("group", { name: "Notifications" })).toHaveLength(
    1,
  );
  expect(screen.getAllByRole("group", { name: "Alerts" })).toHaveLength(1);
  act(() => vi.advanceTimersByTime(SUCCESS_TOAST_MS + 100));
  expect(toast.queryByText(summary)).not.toBeInTheDocument();
});

it("[REQ-093] the main action is off with no selection, and a failed call shows an error toast", async () => {
  fakeApi({ post: () => new Response(null, { status: 500 }) });
  renderAt(PAGE);
  const action = await screen.findByRole("button", {
    name: "Create clients from TeamOS",
  });
  await userEvent.click(
    screen.getByRole("checkbox", { name: "Select Example Client GmbH" }),
  );
  await userEvent.click(
    screen.getByRole("checkbox", { name: "Select Sample AG" }),
  );
  expect(action).toBeDisabled();
  await userEvent.click(
    screen.getByRole("checkbox", { name: "Select Sample AG" }),
  );
  await userEvent.click(action);
  expect(
    await screen.findByText(
      "Could not create the clients. Try again in a moment.",
    ),
  ).toBeInTheDocument();
});

it("[REQ-093] the page shows the empty, error and unknown-source states", async () => {
  fakeApi({ review: () => Response.json({ records: [] }) });
  const first = renderAt(PAGE);
  expect(
    await screen.findByRole("heading", { name: "No records to review" }),
  ).toBeInTheDocument();
  first.unmount();
  let fail = true;
  fakeApi({
    review: () =>
      fail ? new Response(null, { status: 500 }) : Response.json({ records }),
  });
  const second = renderAt(PAGE);
  const alert = (
    await screen.findByText("Could not load the records.")
  ).closest('[role="alert"]') as HTMLElement;
  fail = false;
  await userEvent.click(
    within(alert).getByRole("button", { name: "Try again" }),
  );
  expect(
    await screen.findByRole("checkbox", { name: "Select Sample AG" }),
  ).toBeInTheDocument();
  second.unmount();
  renderAt("/admin/data-sources/jira/review-clients");
  expect(
    await screen.findByText("This source has no client records to review."),
  ).toBeInTheDocument();
});

const many = (n: number) =>
  Array.from({ length: n }, (_, i) => ({
    sourceId: `m${i}`,
    name: `Client ${i}`,
    group: `g${i}`,
    selected: true,
    hint: null,
  }));
const bodyOf = (call: unknown[]) =>
  JSON.parse((call[1] as RequestInit).body as string) as {
    sourceIds: string[];
  };
const posts = (fetchMock: ReturnType<typeof fakeApi>) =>
  fetchMock.mock.calls.filter(
    ([path]) => path === "/api/admin/registry/clients/from-source",
  );

it("[REQ-093] a selection of more than 500 records goes in batches of 500 or fewer and the summary adds them up", async () => {
  const fetchMock = fakeApi({
    review: () => Response.json({ records: many(1201) }),
    post: () => Response.json({ created: 400, unchanged: 1 }),
  });
  renderAt(PAGE);
  await userEvent.click(
    await screen.findByRole("button", { name: "Create clients from TeamOS" }),
  );
  await screen.findAllByText(
    "AIAD created 1200 clients. 3 records did not change.",
  );
  const calls = posts(fetchMock);
  expect(calls).toHaveLength(3);
  expect(calls.map((c) => bodyOf(c).sourceIds.length)).toEqual([500, 500, 201]);
  // The page renders 1201 rows, so this test is slow by design: 0.7 s alone, 5 to 8 s on a busy machine.
}, 30_000);

it("[REQ-093] a failed later batch stops, tells how many clients AIAD created and refreshes the list", async () => {
  let n = 0;
  const fetchMock = fakeApi({
    review: () => Response.json({ records: many(600) }),
    post: () =>
      ++n === 1
        ? Response.json({ created: 500, unchanged: 0 })
        : new Response(null, { status: 500 }),
  });
  renderAt(PAGE);
  await userEvent.click(
    await screen.findByRole("button", { name: "Create clients from TeamOS" }),
  );
  expect(
    (
      await screen.findAllByText(
        /Try again in a moment\. AIAD created 500 clients before the error\./,
      )
    ).length,
  ).toBeGreaterThan(0);
  expect(posts(fetchMock)).toHaveLength(2);
  const reviews = () =>
    fetchMock.mock.calls.filter(([p]) =>
      String(p).startsWith("/api/admin/registry/clients/review"),
    );
  await waitFor(() => expect(reviews().length).toBeGreaterThan(1));
});

it('[REQ-093] a 4xx answer shows its own message, not "try again in a moment"', async () => {
  fakeApi({ post: () => new Response(null, { status: 422 }) });
  renderAt(PAGE);
  await userEvent.click(
    await screen.findByRole("button", { name: "Create clients from TeamOS" }),
  );
  expect(
    await screen.findByText(
      "AIAD could not accept this selection. Change the selection or reload the page.",
    ),
  ).toBeInTheDocument();
  expect(screen.queryByText(/Try again in a moment/)).not.toBeInTheDocument();
});

it("[REQ-093] a management user sees the Admin-only message and the review API is never called", async () => {
  const fetchMock = fakeApi();
  const base = fetchMock.getMockImplementation()!;
  fetchMock.mockImplementation(async (path: string, init?: RequestInit) =>
    path === "/api/me"
      ? Response.json({
          userId: "u2",
          activeTenant: { id: "t", name: "T" },
          roles: ["management"],
          tenants: [{ id: "t", name: "T", roles: ["management"] }],
        })
      : base(path, init),
  );
  renderAt(PAGE);
  expect(
    await screen.findByText("Only Admins can open this page."),
  ).toBeInTheDocument();
  expect(
    screen.queryByRole("link", { name: /sign in/i }),
  ).not.toBeInTheDocument();
  expect(
    fetchMock.mock.calls.some(([p]) => String(p).includes("/clients/review")),
  ).toBe(false);
});

it("[REQ-093] a connected source with no finished import shows no review link and the page makes no review call", async () => {
  const fetchMock = fakeApi();
  renderAt("/admin/data-sources");
  await screen.findByRole("heading", { name: "TeamOS" });
  expect(screen.queryByText(/Review clients/)).not.toBeInTheDocument();
  expect(
    fetchMock.mock.calls.some(([path]) =>
      String(path).startsWith("/api/admin/registry/clients/review"),
    ),
  ).toBe(false);
});

it("[REQ-093] a source with a last success shows the review link", async () => {
  fakeApi({
    connectors: [connector({ lastSuccessAt: "2026-12-08T13:05:00Z" })],
  });
  renderAt("/admin/data-sources");
  expect(
    await screen.findByRole("link", { name: "Review clients (4) from TeamOS" }),
  ).toBeInTheDocument();
});

it.each([409, 500])(
  "[REQ-093] a failed sync POST that answers %s shows the retry error on the card",
  async (status) => {
    const fetchMock = fakeApi({
      connectors: [
        connector({
          firstImport: { state: "failed", runAfter: null },
          lastRun: { status: "failed", message: "Stopped." },
        }),
      ],
    });
    const original = fetchMock.getMockImplementation()!;
    fetchMock.mockImplementation(async (path: string, init?: RequestInit) =>
      path === "/api/admin/connectors/teamos/sync"
        ? new Response(null, { status })
        : original(path, init),
    );
    renderAt("/admin/data-sources");
    await userEvent.click(
      await screen.findByRole("button", { name: "Try again" }),
    );
    expect(
      await screen.findByText(
        "Could not start the import. Try again in a moment.",
      ),
    ).toBeInTheDocument();
  },
);

it("[REQ-093] a refetch that removes a selected record drops it from the count and the POST", async () => {
  let list = records;
  const fetchMock = fakeApi({ review: () => Response.json({ records: list }) });
  renderAt(PAGE);
  await userEvent.click(
    await screen.findByRole("checkbox", { name: "Select Demo KG" }),
  );
  expect(screen.getByText("3 selected")).toBeInTheDocument();
  list = records.filter((r) => r.sourceId !== "c1");
  Object.defineProperty(document, "visibilityState", {
    value: "visible",
    configurable: true,
  });
  window.dispatchEvent(new Event("visibilitychange"));
  await waitFor(() =>
    expect(
      screen.queryByRole("checkbox", { name: "Select Demo KG" }),
    ).not.toBeInTheDocument(),
  );
  expect(screen.getByText("2 selected")).toBeInTheDocument();
  await userEvent.click(
    screen.getByRole("button", { name: "Create clients from TeamOS" }),
  );
  await waitFor(() => expect(posts(fetchMock)).toHaveLength(1));
  expect(bodyOf(posts(fetchMock)[0]!).sourceIds).toEqual(["a1", "b1"]);
});

it("[REQ-093] look-alike records of one group stand together even when their names sort apart", async () => {
  const apart = [
    {
      sourceId: "x1",
      name: "Alpha GmbH",
      group: "g1",
      selected: false,
      hint: null,
    },
    {
      sourceId: "y1",
      name: "Beta AG",
      group: "g2",
      selected: false,
      hint: null,
    },
    {
      sourceId: "x2",
      name: "Zeta GmbH",
      group: "g1",
      selected: false,
      hint: null,
    },
  ];
  fakeApi({ review: () => Response.json({ records: apart }) });
  renderAt(PAGE);
  await screen.findByRole("checkbox", { name: "Select Alpha GmbH" });
  const names = screen
    .getAllByRole("checkbox")
    .map((c) => c.getAttribute("aria-label"));
  expect(names).toEqual([
    "Select Alpha GmbH",
    "Select Zeta GmbH",
    "Select Beta AG",
  ]);
});

it("[REQ-076] the result text is a live announcement once (the toast) and the summary is plain text", async () => {
  fakeApi();
  renderAt(PAGE);
  await userEvent.click(
    await screen.findByRole("button", { name: "Create clients from TeamOS" }),
  );
  const summary = "AIAD created 2 clients. 1 record did not change.";
  const matches = await screen.findAllByText(summary);
  expect(matches).toHaveLength(2);
  const plain = matches.find((m) => !m.closest("[aria-live]"))!;
  expect(plain.closest('[role="status"], [role="alert"]')).toBeNull();
  expect(matches.filter((m) => m.closest("[aria-live]"))).toHaveLength(1);
});
