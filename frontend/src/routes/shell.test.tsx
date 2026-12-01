import { render, screen } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import userEvent from "@testing-library/user-event";
import { RouterProvider, createMemoryHistory } from "@tanstack/react-router";
import { axe } from "jest-axe";
import { makeRouter } from "@/router";
import { Button } from "@/components/ui/button";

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
  it("[REQ-083] shows English text in header, navigation and main landmark", async () => {
    await renderApp();
    expect(screen.getByRole("banner")).toHaveTextContent("AIAD");
    expect(
      screen.getByRole("navigation", { name: "Main" }),
    ).toBeInTheDocument();
    expect(screen.getByRole("main")).toHaveTextContent("Welcome to AIAD");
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
