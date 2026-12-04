import { renderToStaticMarkup } from "react-dom/server";
import { expect, it } from "vitest";
import { AvailabilityWorkspace } from "./AvailabilityWorkspace";

it("displays the four workspace sections and loading feedback before local records arrive", () => {
  const html = renderToStaticMarkup(<AvailabilityWorkspace />);
  for (const label of ["Weekly availability", "Exceptions", "Areas", "Profile", "Loading workspace", "Checking backend"]) {
    expect(html).toContain(label);
  }
  expect(html).not.toContain("Add window");
  expect(html).toContain('href="/intake"');
});
