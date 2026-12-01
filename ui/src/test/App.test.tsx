import { render, screen } from "@testing-library/react";
import { App } from "../App";
import data from "../../public/snapshot.json";

const snap = JSON.stringify(data);
afterEach(() => vi.restoreAllMocks());

test("renders the console from the snapshot", async () => {
  vi.spyOn(globalThis, "fetch").mockResolvedValue(new Response(snap));
  render(<App />);
  expect(screen.getByRole("status")).toBeTruthy();
  expect(await screen.findByText("Every design on the same nights")).toBeTruthy();
  expect(screen.getAllByText("Fusion platform").length).toBeGreaterThan(0);
  expect(screen.getAllByRole("img", { name: /Planted location/ }).length).toBeGreaterThan(0);
});

test("tells the operator how to fix a missing snapshot", async () => {
  vi.spyOn(globalThis, "fetch").mockResolvedValue(new Response("no", { status: 404 }));
  render(<App />);
  expect((await screen.findByRole("alert")).textContent).toContain("fusion snapshot");
});
