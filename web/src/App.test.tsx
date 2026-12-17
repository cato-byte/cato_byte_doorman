import { cleanup, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import { App } from "./App";

const CLOUD = {
  id: "azure",
  label: "Azure",
  example_region: "westeurope",
  sign_in: "az login",
  install: "https://example.com",
  example: { image: "example.com/search:1", port: 8080, environment: { A: "{issuer}" } },
};
const PROJECT = {
  settings: { cloud: "azure", name: "search", image: "example.com/search:1", environment: {} },
  files: { "network.tf": "# The private network. Hidden.\n" },
  deployed: false,
  url: null,
};
const PLAN = {
  create: 2,
  update: 0,
  delete: 1,
  topics: [{ title: "Database", meaning: "", changes: [{ action: "delete", address: "db.app" }] }],
  warnings: ["The database and all its data will be deleted."],
};

let replies: Record<string, unknown>;
let requests: { route: string; body: unknown }[];

beforeEach(() => {
  requests = [];
  replies = {
    "GET /clouds": [CLOUD],
    "GET /clouds/azure/status": { state: "signed out", account: null },
    "GET /projects": ["search"],
    "GET /projects/search": PROJECT,
    "PUT /projects": PROJECT,
    "POST /projects/search/plan": null,
    "POST /projects/search/apply": null,
    "GET /job": { running: false, lines: ["Planning"], error: null, result: PLAN },
  };
  vi.stubGlobal("fetch", async (url: string, options: RequestInit) => {
    const route = `${options.method} ${url.replace("/api", "")}`;
    requests.push({ route, body: options.body && JSON.parse(String(options.body)) });
    const reply = replies[route];
    return reply instanceof Response ? reply.clone() : Response.json(reply);
  });
});

afterEach(cleanup);

async function openProject() {
  render(<App />);
  await userEvent.selectOptions(await screen.findByLabelText("Application"), "search");
}

test("explains how to sign in, without asking for a secret", async () => {
  render(<App />);
  await screen.findByText("az login");
  expect(document.querySelector("input[type=password]")).toBeNull();
});

test("saves the form as settings", async () => {
  render(<App />);
  await userEvent.click(await screen.findByText(/cato_rag/));
  await userEvent.type(screen.getByLabelText("Subscription"), "my-subscription");
  await userEvent.type(screen.getByLabelText(/Administrators/), "ada@example.com\nbob@example.com");
  await userEvent.click(screen.getByText("Write the Terraform files"));

  await screen.findByText("The private network"); // the next step
  const saved = requests.find(({ route }) => route === "PUT /projects")!.body;
  expect(saved).toEqual({
    cloud: "azure",
    name: "search",
    region: "westeurope",
    image: "example.com/search:1",
    port: 8080,
    memory: 2,
    environment: { A: "{issuer}" },
    subscription_id: "my-subscription",
    administrators: ["ada@example.com", "bob@example.com"],
    readers: [],
  });
});

test("names the field that is wrong", async () => {
  await openProject();
  const detail = [{ loc: ["body", "azure", "port"], msg: "Too large" }];
  replies["PUT /projects"] = Response.json({ detail }, { status: 422 });
  await userEvent.type(screen.getByLabelText(/Administrators/), "ada@example.com");
  await userEvent.type(screen.getByLabelText("Subscription"), "x");
  await userEvent.click(screen.getByText("Write the Terraform files"));
  expect((await screen.findByRole("alert")).textContent).toBe("port: Too large");
});

test("applies only after a plan and the name of the application", async () => {
  await openProject();
  await userEvent.click(screen.getByText("Plan and apply"));
  expect(screen.queryByText("Apply")).toBeNull();

  await userEvent.click(screen.getByText("Make the plan"));
  await screen.findByText("The database and all its data will be deleted.");
  const button = screen.getByText<HTMLButtonElement>("Apply");
  expect(button.disabled).toBe(true);

  await userEvent.type(screen.getByLabelText(/Type search/), "search");
  await userEvent.click(button);
  await screen.findByText("Done. Now check the doors.");
  expect(requests.map(({ route }) => route)).toContain("POST /projects/search/apply");
});

test("removal and checks wait for a deployment", async () => {
  await openProject();
  for (const title of ["Check", "Remove"]) {
    expect(screen.getByText(title).closest("button")!.disabled).toBe(true);
  }
});
