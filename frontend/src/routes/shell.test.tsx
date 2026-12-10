import { render, screen, within } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import userEvent from "@testing-library/user-event";
import { RouterProvider, createMemoryHistory } from "@tanstack/react-router";
import { axe } from "jest-axe";
import { makeRouter } from "@/router";
import { Menu, MenuItem } from "@/components/ui/menu";
import { Button } from "@/components/ui/button";
import { warmUpApp } from "@/test-warmup";

warmUpApp('/');

async function renderApp() {
  const router = makeRouter(createMemoryHistory({ initialEntries: ["/"] }));
  const view = render(
    <QueryClientProvider client={new QueryClient()}>
      <RouterProvider router={router} />
    </QueryClientProvider>,
  );
  await screen.findByRole("heading", { level: 1 });
  return view;
}

const me = {
  userId: "u1",
  name: "Ada Lovelace",
  activeTenant: { id: "t1", name: "Tenant One" },
  roles: ["management"],
  tenants: [{ id: "t1", name: "Tenant One", roles: ["management"] }],
};

function stubFetch(responses: Record<string, number>) {
  vi.stubGlobal(
    "fetch",
    vi.fn(async (path: string) => ({
      ok: (responses[path] ?? 404) < 400,
      status: responses[path] ?? 404,
      json: async () => me,
    })),
  );
}

beforeEach(() => stubFetch({ "/health": 200, "/api/me": 200 }));
afterEach(() => vi.unstubAllGlobals());

describe("walking skeleton", () => {
  it('[REQ-062] shows "db ok" after /health answers 200', async () => {
    await renderApp();
    expect(await screen.findByText("db ok")).toBeInTheDocument();
    expect(fetch).toHaveBeenCalledWith("/health");
  });

  it('[REQ-062] shows "db down" when /health fails', async () => {
    stubFetch({ "/health": 503, "/api/me": 200 });
    await renderApp();
    expect(await screen.findByText("db down")).toBeInTheDocument();
    expect(screen.queryByText("db ok")).not.toBeInTheDocument();
  });
});

describe("app shell", () => {
  it("[REQ-083] shows English text in sidebar, top bar, navigation and main landmark", async () => {
    await renderApp();
    expect(screen.getByRole("complementary")).toHaveTextContent("AIAD");
    expect(screen.getByRole("banner")).toBeInTheDocument();
    expect(
      screen.getByRole("navigation", { name: "Main" }),
    ).toBeInTheDocument();
    expect(screen.getByRole("main")).toHaveTextContent("Welcome, Ada");
  });

  it("[REQ-075] hides the freshness indicator and never requests it for an employee", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async (path: string) => ({
        ok: path !== "/api/freshness",
        status: path === "/api/freshness" ? 403 : 200,
        json: async () => ({
          ...me,
          roles: ["employee"],
          tenants: [{ ...me.tenants[0], roles: ["employee"] }],
        }),
      })),
    );
    await renderApp();
    expect(
      screen.queryByRole("region", { name: "Data freshness" }),
    ).not.toBeInTheDocument();
    expect(fetch).not.toHaveBeenCalledWith("/api/freshness", expect.anything());
    expect(fetch).not.toHaveBeenCalledWith("/api/freshness");
  });

  it("[REQ-076] has no axe violations", async () => {
    const { container } = await renderApp();
    const results = await axe(container, {
      rules: { region: { enabled: false } },
    });
    expect(results.violations).toEqual([]);
  });

  it("[REQ-076] reaches the skip link first and then the navigation by keyboard", async () => {
    await renderApp();
    const user = userEvent.setup();
    await user.tab();
    expect(
      screen.getByRole("link", { name: "Skip to main content" }),
    ).toHaveFocus();
    await user.tab();
    expect(screen.getByRole("link", { name: "Home" })).toHaveFocus();
  });

  it("[REQ-076] renders the shadcn button as a keyboard-reachable control or as a child element", async () => {
    render(
      <>
        <Button variant="outline">Save</Button>
        <Button asChild>
          <a href="/x">Open</a>
        </Button>
      </>,
    );
    expect(screen.getByRole("button", { name: "Save" })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Open" })).toBeInTheDocument();
  });
});

async function renderAt(path: string, roles = ["management"]) {
  vi.stubGlobal(
    "fetch",
    vi.fn(async (p: string) => ({
      ok: true,
      status: 200,
      json: async () =>
        p === "/api/freshness"
          ? [{ source: "moco", lastSuccessAt: "2026-02-01T10:00:00Z", status: "ok", message: "" }]
          : { ...me, roles, tenants: [{ ...me.tenants[0], roles }] },
    })),
  );
  const router = makeRouter(createMemoryHistory({ initialEntries: [path] }));
  render(
    <QueryClientProvider client={new QueryClient()}>
      <RouterProvider router={router} />
    </QueryClientProvider>,
  );
  await screen.findByRole("button", { name: "Account menu" });
}

describe("sidebar", () => {
  it("[REQ-083] lists the eight pages for Management and marks only the current one", async () => {
    await renderAt("/metrics");
    const nav = screen.getByRole("navigation", { name: "Main" });
    expect(within(nav).getAllByRole("link").map((l) => l.textContent)).toEqual([
      "Home",
      "Management Overview",
      "Capacity and Delivery",
      "Dashboards",
      "Metrics",
      "Chat",
      "Clients",
      "Upload data",
    ]);
    const current = within(nav).getAllByRole("link").filter((l) => l.getAttribute("aria-current") === "page");
    expect(current.map((l) => l.textContent)).toEqual(["Metrics"]);
    expect(current[0]).toHaveClass("bg-bg-brand-subtle");
    expect(screen.getByText("Tenant One")).toBeInTheDocument();
  });

  it("[REQ-083] keeps Dashboards, not the overview, current on a dashboard detail page", async () => {
    await renderAt("/dashboards/d1");
    const nav = screen.getByRole("navigation", { name: "Main" });
    expect(within(nav).getByRole("link", { name: "Dashboards" })).toHaveAttribute("aria-current", "page");
    expect(within(nav).getByRole("link", { name: "Management Overview" })).not.toHaveAttribute("aria-current");
  });

  it("[REQ-083] shows breadcrumbs with the last item as the current page", async () => {
    await renderAt("/dashboards/overview");
    const crumbs = screen.getByRole("navigation", { name: "Breadcrumb" });
    expect(within(crumbs).getByText("Management Overview")).toHaveAttribute("aria-current", "page");
    expect(within(crumbs).getByRole("link", { name: "Dashboards" })).toBeInTheDocument();
  });

  it("[REQ-083] gives only the last breadcrumb aria-current on a dashboard detail page", async () => {
    await renderAt("/dashboards/d1");
    const crumbs = screen.getByRole("navigation", { name: "Breadcrumb" });
    expect(within(crumbs).getByRole("link", { name: "Dashboards" })).not.toHaveAttribute("aria-current");
    expect(within(crumbs).getByText("Dashboard")).toHaveAttribute("aria-current", "page");
  });
});

describe("account menu", () => {
  it("[REQ-076] opens by keyboard, moves with arrows and returns focus to the trigger on Esc", async () => {
    await renderAt("/");
    const user = userEvent.setup();
    const trigger = screen.getByRole("button", { name: "Account menu" });
    trigger.focus();
    await user.keyboard("{Enter}");
    const item = await screen.findByRole("menuitem", { name: "Sign out" });
    expect(item).toHaveFocus();
    expect(within(trigger.parentElement as HTMLElement).getByText("Ada Lovelace")).toBeInTheDocument();
    expect(within(trigger.parentElement as HTMLElement).getByText("management")).toBeInTheDocument();
    await user.keyboard("{ArrowDown}");
    expect(item).toHaveFocus();
    await user.keyboard("{Escape}");
    expect(screen.queryByRole("menu")).not.toBeInTheDocument();
    expect(trigger).toHaveFocus();
  });

  it("[REQ-076] opens with ArrowDown on the trigger and closes on an outside click", async () => {
    await renderAt("/");
    const user = userEvent.setup();
    screen.getByRole("button", { name: "Account menu" }).focus();
    await user.keyboard("{ArrowDown}");
    expect(await screen.findByRole("menu")).toBeInTheDocument();
    await user.click(document.body);
    expect(screen.queryByRole("menu")).not.toBeInTheDocument();
  });
});

describe("freshness in the top bar", () => {
  it("[REQ-013] shows the indicator in the banner for management", async () => {
    await renderAt("/");
    expect(await within(screen.getByRole("banner")).findByRole("region", { name: "Data freshness" })).toBeInTheDocument();
  });

  it("[REQ-013] shows the indicator for admin", async () => {
    await renderAt("/", ["admin"]);
    expect(await within(screen.getByRole("banner")).findByRole("region", { name: "Data freshness" })).toBeInTheDocument();
  });

  it("[REQ-013] shows no indicator for an employee", async () => {
    await renderAt("/", ["employee"]);
    expect(within(screen.getByRole("banner")).queryByRole("region", { name: "Data freshness" })).not.toBeInTheDocument();
    expect(fetch).not.toHaveBeenCalledWith("/api/freshness", expect.anything());
  });
});

describe("menu keyboard", () => {
  it("[REQ-076] moves with Home, End, ArrowUp, wraps around and closes on Tab", async () => {
    render(
      <Menu label="Test menu" trigger="Open">
        <MenuItem onSelect={() => {}}>One</MenuItem>
        <MenuItem onSelect={() => {}}>Two</MenuItem>
        <MenuItem onSelect={() => {}}>Three</MenuItem>
      </Menu>,
    );
    const user = userEvent.setup();
    const trigger = screen.getByRole("button", { name: "Test menu" });
    trigger.focus();
    await user.keyboard("{Enter}");
    const [one, two, three] = screen.getAllByRole("menuitem");
    expect(one).toHaveFocus();
    expect(trigger).toHaveAttribute("aria-controls", screen.getByRole("menu").id);
    await user.keyboard("{End}");
    expect(three).toHaveFocus();
    await user.keyboard("{ArrowDown}");
    expect(one).toHaveFocus();
    await user.keyboard("{ArrowUp}");
    expect(three).toHaveFocus();
    await user.keyboard("{ArrowUp}");
    expect(two).toHaveFocus();
    await user.keyboard("{Home}");
    expect(one).toHaveFocus();
    await user.keyboard("{Tab}");
    expect(screen.queryByRole("menu")).not.toBeInTheDocument();
  });
});

describe("failed sign-out", () => {
  it("[REQ-076] shows the alert outside the menu and passes axe", async () => {
    await renderAt("/");
    const user = userEvent.setup();
    vi.stubGlobal("fetch", vi.fn(async () => ({ ok: false, status: 500, json: async () => ({}) })));
    await user.click(screen.getByRole("button", { name: "Account menu" }));
    await user.click(await screen.findByRole("menuitem", { name: "Sign out" }));
    const alert = await within(screen.getByRole("banner")).findByRole("alert");
    expect(alert).toHaveTextContent("Could not sign out");
    expect(within(screen.getByRole("menu")).queryByRole("alert")).not.toBeInTheDocument();
    const results = await axe(screen.getByRole("menu").parentElement as HTMLElement);
    expect(results.violations).toEqual([]);
  });
});
