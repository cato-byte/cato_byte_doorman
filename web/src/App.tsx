import { useCallback, useEffect, useState } from "react";
import { api, type Cloud, type Project } from "./api";
import { ChangeStep } from "./ChangeStep";
import { CheckStep } from "./CheckStep";
import { DescribeStep } from "./DescribeStep";
import { FilesStep } from "./FilesStep";

const STEPS = [
  { name: "Describe", hint: "Your cloud and application" },
  { name: "Read", hint: "The Terraform files" },
  { name: "Plan and apply", hint: "What will change" },
  { name: "Check", hint: "Are the doors closed?" },
  { name: "Remove", hint: "Delete everything" },
];

export function App() {
  const [clouds, setClouds] = useState<Cloud[]>([]);
  const [names, setNames] = useState<string[]>([]);
  const [project, setProject] = useState<Project | null>(null);
  const [step, setStep] = useState(0);
  const [problem, setProblem] = useState<string | null>(null);

  useEffect(() => {
    Promise.all([api.clouds(), api.projects()])
      .then(([foundClouds, foundNames]) => {
        setClouds(foundClouds);
        setNames(foundNames);
      })
      .catch((error: Error) => setProblem(error.message));
  }, []);

  const name = project?.settings.name;
  const refresh = useCallback(async () => {
    if (name) setProject(await api.project(name));
  }, [name]);

  async function open(chosen: string) {
    const found = chosen ? await api.project(chosen) : null;
    setProject(found);
    setStep(found?.deployed ? 3 : 0);
  }

  function saved(found: Project) {
    setProject(found);
    setNames((known) => [...new Set([...known, found.settings.name])].sort());
    setStep(1);
  }

  if (problem) return <p role="alert">{problem}</p>;

  return (
    <div className="layout">
      <aside>
        <h1>
          <img src="/icon.svg" alt="" width="36" height="36" /> Doorman
        </h1>
        <label>
          Application
          <select value={name ?? ""} onChange={(event) => void open(event.target.value)}>
            <option value="">New application</option>
            {names.map((known) => (
              <option key={known}>{known}</option>
            ))}
          </select>
        </label>
        <ol>
          {STEPS.map(({ name: title, hint }, position) => (
            <li key={title}>
              <button
                className="step"
                aria-current={position === step ? "step" : undefined}
                disabled={position > 0 && (!project || (position > 2 && !project.deployed))}
                onClick={() => setStep(position)}
              >
                <strong>{title}</strong>
                <small>{hint}</small>
              </button>
            </li>
          ))}
        </ol>
        {project?.url && (
          <a href={project.url} target="_blank" rel="noreferrer">
            Open {name}
          </a>
        )}
      </aside>
      <main key={`${name} ${step}`}>
        {step === 0 && clouds.length > 0 && (
          <DescribeStep clouds={clouds} settings={project?.settings ?? null} onSave={saved} />
        )}
        {project && step === 1 && <FilesStep files={project.files} onNext={() => setStep(2)} />}
        {project && step === 2 && <ChangeStep project={project} onChange={refresh} />}
        {project && step === 3 && <CheckStep name={project.settings.name} />}
        {project && step === 4 && <ChangeStep project={project} onChange={refresh} remove />}
      </main>
    </div>
  );
}
