// Every call to the local server: see src/cato_byte_doorman/server.py.

export type CloudId = "azure" | "aws" | "gcp";

export interface Settings {
  cloud: CloudId;
  name: string;
  region: string;
  image: string;
  port: number;
  memory: number;
  environment: Record<string, string>;
  // Azure and AWS
  administrators?: string[];
  readers?: string[];
  // Azure
  subscription_id?: string;
  // Google Cloud
  project?: string;
  people?: string[];
  // AWS and Google Cloud
  password_variable?: string;
}

export interface Cloud {
  id: CloudId;
  label: string;
  example_region: string;
  sign_in: string;
  install: string;
  example: Partial<Settings> | null;
}

export interface CloudStatus {
  state: "missing" | "signed out" | "ready";
  account: string | null;
}

export interface Project {
  settings: Settings;
  files: Record<string, string>;
  deployed: boolean;
  url: string | null;
}

export interface Explanation {
  create: number;
  update: number;
  delete: number;
  topics: { title: string; meaning: string; changes: { action: string; address: string }[] }[];
  warnings: string[];
}

export interface CheckResult {
  check: string;
  passed: boolean;
  detail: string;
}

export interface Job {
  project: string | null;
  running: boolean;
  lines: string[];
  error: string | null;
  result: unknown;
}

// The command `doorman` puts this secret in the address that it opens.
const token = window.location.hash.slice(1);

async function call<Reply>(method: string, path: string, body?: object): Promise<Reply> {
  const response = await fetch(`/api${path}`, {
    method,
    headers: { "X-Doorman-Token": token, "Content-Type": "application/json" },
    body: body && JSON.stringify(body),
  });
  const reply = await response.json().catch(() => null);
  if (!response.ok) throw new Error(readProblem(reply) ?? `Error ${response.status}`);
  return reply;
}

/** The server describes a wrong field as {loc: ["body", "azure", "port"], msg: "..."}. */
function readProblem(reply: { detail?: string | { loc: string[]; msg: string }[] } | null) {
  if (!Array.isArray(reply?.detail)) return reply?.detail;
  return reply.detail.map(({ loc, msg }) => `${loc.slice(2).join(" ")}: ${msg}`).join("\n");
}

export const api = {
  clouds: () => call<Cloud[]>("GET", "/clouds"),
  cloudStatus: (cloud: CloudId) => call<CloudStatus>("GET", `/clouds/${cloud}/status`),
  projects: () => call<string[]>("GET", "/projects"),
  project: (name: string) => call<Project>("GET", `/projects/${name}`),
  save: (settings: Settings) => call<Project>("PUT", "/projects", settings),
  plan: (name: string, remove: boolean) => call("POST", `/projects/${name}/plan`, { remove }),
  apply: (name: string) => call("POST", `/projects/${name}/apply`, { name }),
  verify: (name: string) => call("POST", `/projects/${name}/verify`),
  job: () => call<Job>("GET", "/job"),
};
