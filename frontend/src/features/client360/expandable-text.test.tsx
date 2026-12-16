import { act, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { ExpandableText, toBlocks } from "./ExpandableText";
import { ProjectCard } from "./ProjectsSection";

let sizes = { scrollHeight: 200, clientHeight: 96 };
let observed: (() => void) | null = null;

beforeEach(() => {
  sizes = { scrollHeight: 200, clientHeight: 96 };
  observed = null;
  Object.defineProperty(HTMLElement.prototype, "scrollHeight", {
    configurable: true,
    get: () => sizes.scrollHeight,
  });
  Object.defineProperty(HTMLElement.prototype, "clientHeight", {
    configurable: true,
    get: () => sizes.clientHeight,
  });
  vi.stubGlobal(
    "ResizeObserver",
    class {
      constructor(cb: () => void) {
        observed = cb;
      }
      observe() {}
      disconnect() {}
    },
  );
});
afterEach(() => vi.unstubAllGlobals());

const text = (
  <ExpandableText
    text="Line"
    showMoreLabel="Show more of Overview of Portal"
    showLessLabel="Show less of Overview of Portal"
  />
);

it("[REQ-030] [REQ-076] shows Show more when the block overflows and toggles with the keyboard, focus stays", async () => {
  const user = userEvent.setup();
  render(text);
  const button = screen.getByRole("button", {
    name: "Show more of Overview of Portal",
  });
  expect(button).toHaveAttribute("aria-expanded", "false");
  const block = screen.getByText("Line").parentElement as HTMLElement;
  expect(button).toHaveAttribute("aria-controls", block.id);
  expect(block).toHaveAttribute("data-clamped");
  expect(block).toHaveClass("max-h-25", "overflow-hidden");
  await user.tab();
  expect(button).toHaveFocus();
  await user.keyboard("{Enter}");
  const less = screen.getByRole("button", {
    name: "Show less of Overview of Portal",
  });
  expect(less).toHaveTextContent("Show less");
  expect(less).toHaveAttribute("aria-expanded", "true");
  expect(less).toHaveFocus();
  expect(block).not.toHaveAttribute("data-clamped");
  expect(block).not.toHaveClass("max-h-25");
  await user.keyboard(" ");
  expect(screen.getByRole("button", { name: /Show more/ })).toHaveFocus();
});

it("[REQ-030] shows no button when the text fits in 5 lines", () => {
  sizes = { scrollHeight: 96, clientHeight: 96 };
  render(text);
  expect(screen.queryByRole("button")).toBeNull();
});

it("[REQ-030] [REQ-076] the button appears after a resize that makes the block overflow", () => {
  sizes = { scrollHeight: 96, clientHeight: 96 };
  render(text);
  expect(screen.queryByRole("button")).toBeNull();
  sizes = { scrollHeight: 300, clientHeight: 96 };
  act(() => observed?.());
  expect(screen.getByRole("button", { name: /Show more/ })).toBeInTheDocument();
});

it("[REQ-030] reads dash, star and dot lines as list items with a level, and keeps every other line as text", () => {
  expect(toBlocks("\nIntro\n\n\n- one\n  * two\n\t\u2022 three\n        - deep\nNot - a bullet\n")).toEqual([
    { kind: "text", text: "Intro" },
    { kind: "gap" },
    {
      kind: "list",
      items: [
        { level: 0, text: "one" },
        { level: 1, text: "two" },
        { level: 1, text: "three" },
        { level: 3, text: "deep" },
      ],
    },
    { kind: "text", text: "Not - a bullet" },
  ]);
  expect(toBlocks("-no space")).toEqual([{ kind: "text", text: "-no space" }]);
});

const project = {
  projectId: "p1",
  name: "Portal",
  status: null,
  url: null,
  lastEditedAt: null,
};

it("[REQ-030] a project without the new fields shows no text section", () => {
  render(<ProjectCard project={project} />);
  expect(screen.queryByRole("heading", { name: "Overview" })).toBeNull();
  expect(
    screen.queryByRole("heading", { name: "Success criteria" }),
  ).toBeNull();
});

it("[REQ-030] sections show as plain text, a missing one is not shown", () => {
  render(
    <ProjectCard
      project={{
        ...project,
        overview: "<script>alert(1)</script>",
        successCriteria: "- a\n- b",
        businessValue: null,
      }}
    />,
  );
  expect(screen.getByText("<script>alert(1)</script>")).toBeInTheDocument();
  expect(
    screen.getByRole("heading", { name: "Success criteria" }),
  ).toBeInTheDocument();
  expect(screen.queryByRole("heading", { name: "Business value" })).toBeNull();
  expect(document.querySelector("script")).toBeNull();
});

const base = {
  projectId: "p1",
  name: "Portal",
  status: null,
  url: null,
  lastEditedAt: null,
};

it("[REQ-030] [REQ-077] a project card shows the team table with a caption and three headers", () => {
  render(
    <ProjectCard
      project={{
        ...base,
        team: [
          { role: "Lead", name: "Alex Example", responsibilities: "Delivery" },
          { role: null, name: "Pat Example", responsibilities: null },
        ],
      }}
    />,
  );
  const table = screen.getByRole("table", { name: "Team of Portal" });
  expect(
    within(table)
      .getAllByRole("columnheader")
      .map((h) => h.textContent),
  ).toEqual(["Role", "Name", "Responsibilities"]);
  expect(within(table).getAllByRole("row")).toHaveLength(3);
  expect(screen.getByRole("region", { name: "Team of Portal" })).toHaveAttribute(
    "tabindex",
    "0",
  );
  expect(screen.queryByText(/@/)).toBeNull();
});

it.each([undefined, null, []])(
  "[REQ-030] a project with team %s shows no table",
  (team) => {
    render(<ProjectCard project={{ ...base, team }} />);
    expect(screen.queryByRole("table")).toBeNull();
  },
);
