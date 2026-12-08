import { renderToStaticMarkup } from "react-dom/server";
import { expect, it } from "vitest";
import PlanningWorkspace from "./PlanningWorkspace";

it("shows accessible planning, approval, and audit sections with core controls", () => {
  const html = renderToStaticMarkup(<PlanningWorkspace />);

  for (const heading of [
    "Planning &amp; approvals",
    "Pending proposals",
    "Tasks",
    "Goals",
    "Projects",
    "Recent audit trail",
  ]) {
    expect(html).toContain(heading);
  }
  expect(html).toContain('aria-label="Workspace sections"');
  expect(html).toContain('role="status"');
  for (const control of ["Add manual task", "Add goal", "Add project", "Task title"]) {
    expect(html).toContain(control);
  }
});
