import { useEffect, useRef } from "react";

interface Props {
  lines: string[];
  running: boolean;
  failed: boolean;
}

/** What Terraform prints. It opens by itself when there is something to follow or to repair. */
export function Log({ lines, running, failed }: Props) {
  const end = useRef<HTMLDivElement>(null);
  useEffect(() => end.current?.scrollIntoView?.({ block: "nearest" }), [lines.length]);

  if (lines.length === 0) return running ? <p role="status">Starting Terraform…</p> : null;
  return (
    <details key={String(running || failed)} open={running || failed}>
      <summary>{running ? "Terraform is working…" : "What Terraform printed"}</summary>
      <pre className="log">
        {lines.join("\n")}
        <div ref={end} />
      </pre>
    </details>
  );
}
