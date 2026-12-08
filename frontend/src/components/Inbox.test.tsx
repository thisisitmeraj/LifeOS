import { renderToStaticMarkup } from "react-dom/server";
import { expect, it } from "vitest";
import Inbox from "./Inbox";

it("starts with a labelled, accessible extraction inbox", () => {
  const html = renderToStaticMarkup(<Inbox />);
  expect(html).toContain("Extraction inbox");
  expect(html).toContain("Pending candidates");
  expect(html).toContain("Open conflicts");
  expect(html).toContain("Loading candidates");
});
