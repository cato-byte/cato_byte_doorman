import { useEffect, useState, type FormEvent } from "react";
import { api, type Cloud, type CloudId, type CloudStatus, type Project, type Settings } from "./api";

interface Props {
  clouds: Cloud[];
  settings: Settings | null;
  onSave: (project: Project) => void;
}

export function DescribeStep({ clouds, settings, onSave }: Props) {
  const [cloudId, setCloudId] = useState<CloudId>(settings?.cloud ?? "azure");
  const [start, setStart] = useState<Partial<Settings>>(settings ?? {});
  const [status, setStatus] = useState<CloudStatus | null>(null);
  const [error, setError] = useState<string | null>(null);
  const cloud = clouds.find(({ id }) => id === cloudId)!;

  useEffect(() => {
    setStatus(null);
    api.cloudStatus(cloudId).then(setStatus, (problem: Error) => setError(problem.message));
  }, [cloudId]);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null);
    try {
      onSave(await api.save(readForm(cloudId, new FormData(event.currentTarget))));
    } catch (problem) {
      setError((problem as Error).message);
    }
  }

  return (
    <form onSubmit={submit}>
      <h2>What do you want to protect?</h2>
      <fieldset className="clouds">
        <legend>Cloud</legend>
        {clouds.map(({ id, label }) => (
          <label key={id} className="cloud">
            <input
              type="radio"
              name="cloud"
              checked={id === cloudId}
              onChange={() => setCloudId(id)}
            />
            {label}
          </label>
        ))}
      </fieldset>
      <CloudSession cloud={cloud} status={status} />

      {cloud.example && !settings && (
        <p>
          No application yet? Try{" "}
          <button type="button" onClick={() => setStart({ name: "search", ...cloud.example })}>
            cato_rag, a document search
          </button>
        </p>
      )}

      {/* A new key gives the fields their new first values. */}
      <div className="fields" key={`${cloudId} ${start.image} ${status?.account}`}>
        <Field name="name" label="Name" hint="3 to 20 characters: a-z, 0-9 and -" value={start.name} />
        <Field name="region" label="Region" value={start.region ?? cloud.example_region} />
        <Field
          name="image"
          label="Container image"
          hint="The cloud must be able to download it without signing in"
          value={start.image}
        />
        <Field name="port" label="Port of the application" value={start.port ?? 8080} />
        <label>
          Memory
          <select name="memory" defaultValue={start.memory ?? 2}>
            {[1, 2, 4].map((size) => (
              <option key={size} value={size}>
                {size} GB
              </option>
            ))}
          </select>
        </label>
        {cloudId === "azure" && (
          <Field
            name="subscription_id"
            label="Subscription"
            value={start.subscription_id ?? status?.account ?? ""}
          />
        )}
        {cloudId === "gcp" && <Field name="project" label="Project" value={start.project} />}
        {cloudId !== "azure" && (
          <Field
            name="password_variable"
            label="Variable for the database password"
            hint="The password is created and kept in your cloud. Nobody sees it."
            value={start.password_variable ?? "DATABASE_PASSWORD"}
          />
        )}
        {cloudId === "gcp" ? (
          <Lines name="people" label="People who can enter" value={start.people} />
        ) : (
          <>
            <Lines name="administrators" label="Administrators" value={start.administrators} />
            <Lines name="readers" label="Readers" value={start.readers} optional />
          </>
        )}
        <label className="wide">
          Environment variables
          <textarea
            name="environment"
            rows={5}
            spellCheck={false}
            placeholder="DATABASE_HOST={database_host}"
            defaultValue={Object.entries(start.environment ?? {})
              .map(([name, value]) => `${name}=${value}`)
              .join("\n")}
          />
          <small>
            One per line. These words are filled in: {"{database_host} {database_name} "}
            {"{database_user} {issuer} {audience}"}. Never write a secret here.
          </small>
        </label>
      </div>
      {error && <p role="alert">{error}</p>}
      <button className="primary">Write the Terraform files</button>
      <small>Nothing happens in your cloud yet.</small>
    </form>
  );
}

function CloudSession({ cloud, status }: { cloud: Cloud; status: CloudStatus | null }) {
  if (status === null) return <p className="note">Looking for your {cloud.label} session…</p>;
  if (status.state === "ready") {
    return <p className="note good">You are signed in to {cloud.label}.</p>;
  }
  return (
    <p className="note">
      {status.state === "missing" && (
        <>
          Install the{" "}
          <a href={cloud.install} target="_blank" rel="noreferrer">
            {cloud.label} command
          </a>
          , then sign in.{" "}
        </>
      )}
      In a terminal, run <code>{cloud.sign_in}</code>. Doorman never asks for your password or keys.
    </p>
  );
}

interface FieldProps {
  name: string;
  label: string;
  hint?: string;
  value?: string | number;
}

function Field({ name, label, hint, value }: FieldProps) {
  return (
    <label>
      {label}
      <input name={name} defaultValue={value} required spellCheck={false} />
      {hint && <small>{hint}</small>}
    </label>
  );
}

interface LinesProps {
  name: string;
  label: string;
  value?: string[];
  optional?: boolean;
}

function Lines({ name, label, value = [], optional = false }: LinesProps) {
  return (
    <label>
      {label}
      <textarea
        name={name}
        rows={2}
        placeholder="ada@example.com"
        defaultValue={value.join("\n")}
        required={!optional}
      />
      <small>One account per line</small>
    </label>
  );
}

function readForm(cloud: CloudId, form: FormData): Settings {
  const text = (name: string) => String(form.get(name) ?? "").trim();
  const lines = (name: string) =>
    text(name)
      .split("\n")
      .map((line) => line.trim())
      .filter(Boolean);

  const settings: Settings = {
    cloud,
    name: text("name"),
    region: text("region"),
    image: text("image"),
    port: Number(text("port")),
    memory: Number(text("memory")),
    environment: Object.fromEntries(
      lines("environment").map((line) => {
        const [name, ...value] = line.split("=");
        return [name.trim(), value.join("=")];
      }),
    ),
  };
  if (cloud === "azure") settings.subscription_id = text("subscription_id");
  else settings.password_variable = text("password_variable");
  if (cloud === "gcp") return { ...settings, project: text("project"), people: lines("people") };
  return { ...settings, administrators: lines("administrators"), readers: lines("readers") };
}
