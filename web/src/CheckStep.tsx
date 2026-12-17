import { useState } from "react";
import { api, type CheckResult } from "./api";
import { useJob } from "./useJob";

export function CheckStep({ name }: { name: string }) {
  const [results, setResults] = useState<CheckResult[]>([]);
  const { error, running, start } = useJob();

  async function check() {
    setResults([]);
    const finished = await start<CheckResult[]>(() => api.verify(name));
    if (finished) setResults(finished.result);
  }

  return (
    <section>
      <h2>Are the doors closed?</h2>
      <p>Your computer tries to enter from the internet, as a stranger would.</p>
      <button className="primary" onClick={check} disabled={running}>
        {running ? "Knocking…" : "Try every door"}
      </button>
      {error && <p role="alert">{error}</p>}
      <ul className="checks">
        {results.map(({ check: title, passed, detail }) => (
          <li key={title} className={passed ? "good" : "bad"}>
            <strong>{title}</strong>
            <span>{passed ? "Yes" : "No"}</span>
            <small>{detail}</small>
          </li>
        ))}
      </ul>
    </section>
  );
}
