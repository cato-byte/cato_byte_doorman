import { useState, type FormEvent } from "react";
import { api, type Explanation, type Project } from "./api";
import { Log } from "./Log";
import { useJob } from "./useJob";

interface Props {
  project: Project;
  onChange: () => Promise<void>;
  remove?: boolean;
}

/** Plan, explain, confirm, apply. Removing works the same way, with a plan that deletes. */
export function ChangeStep({ project, onChange, remove = false }: Props) {
  const { name } = project.settings;
  const [plan, setPlan] = useState<Explanation | null>(null);
  const [done, setDone] = useState(false);
  const { lines, error, running, start } = useJob();

  async function makePlan() {
    setPlan(null);
    setDone(false);
    const finished = await start<Explanation>(() => api.plan(name, remove));
    if (finished) setPlan(finished.result);
  }

  async function apply() {
    const finished = await start(() => api.apply(name));
    setPlan(null); // a plan only works once
    setDone(finished !== null);
    await onChange();
  }

  const isEmpty = plan !== null && plan.create + plan.update + plan.delete === 0;
  return (
    <section>
      <h2>{remove ? `Remove ${name} from your cloud` : "What will change in your cloud?"}</h2>
      <p>
        {remove
          ? "Doorman lists everything that it will delete. You confirm after."
          : "Terraform compares the files with your cloud. A plan changes nothing."}
      </p>
      <button className={plan ? "" : "primary"} onClick={makePlan} disabled={running}>
        {plan ? "Make the plan again" : "Make the plan"}
      </button>

      {plan && !running && <PlanCard plan={plan} />}
      {isEmpty && <p>Your cloud is already as described.</p>}
      {plan && !isEmpty && !running && <Confirmation name={name} remove={remove} onConfirm={apply} />}
      {done && (
        <p className="note good">{remove ? "Everything is deleted." : "Done. Now check the doors."}</p>
      )}
      {error && <p role="alert">{error}</p>}
      <Log lines={lines} running={running} failed={error !== null} />
    </section>
  );
}

function PlanCard({ plan }: { plan: Explanation }) {
  return (
    <>
      <dl className="counts">
        <div>
          <dt>Create</dt>
          <dd>{plan.create}</dd>
        </div>
        <div>
          <dt>Change</dt>
          <dd>{plan.update}</dd>
        </div>
        <div className={plan.delete > 0 ? "danger" : ""}>
          <dt>Delete</dt>
          <dd>{plan.delete}</dd>
        </div>
      </dl>
      {plan.warnings.map((warning) => (
        <p key={warning} role="alert">
          {warning}
        </p>
      ))}
      {plan.topics.map(({ title, meaning, changes }) => (
        <details key={title}>
          <summary>
            <strong>{title}</strong> <small>{meaning}</small> <span>{changes.length}</span>
          </summary>
          <ul>
            {changes.map(({ action, address }) => (
              <li key={address}>
                <span className={`action ${action}`}>{action}</span> <code>{address}</code>
              </li>
            ))}
          </ul>
        </details>
      ))}
    </>
  );
}

interface ConfirmationProps {
  name: string;
  remove: boolean;
  onConfirm: () => void;
}

function Confirmation({ name, remove, onConfirm }: ConfirmationProps) {
  const [typed, setTyped] = useState("");

  function submit(event: FormEvent) {
    event.preventDefault();
    onConfirm();
  }

  return (
    <form className="confirmation" onSubmit={submit}>
      <label>
        <span>
          Type <strong>{name}</strong> to {remove ? "delete everything" : "make these changes"}
        </span>
        <input value={typed} onChange={(event) => setTyped(event.target.value)} />
      </label>
      <button className={remove ? "danger" : "primary"} disabled={typed !== name}>
        {remove ? "Delete" : "Apply"}
      </button>
      {!remove && <small>Your cloud provider charges you for these resources.</small>}
    </form>
  );
}
