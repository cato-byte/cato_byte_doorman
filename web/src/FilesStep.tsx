interface Props {
  files: Record<string, string>;
  onNext: () => void;
}

export function FilesStep({ files, onNext }: Props) {
  return (
    <section>
      <h2>Read what Doorman wrote</h2>
      <p>
        These files describe everything that will exist in your cloud. You can keep them and use
        Terraform without Doorman.
      </p>
      {Object.entries(files).map(([name, content]) => (
        <details key={name}>
          <summary>
            <code>{name}</code> <small>{firstSentence(content)}</small>
          </summary>
          <pre>{content}</pre>
        </details>
      ))}
      <button className="primary" onClick={onNext}>
        Next: the plan
      </button>
    </section>
  );
}

/** Most files start with a comment that says what they do. */
function firstSentence(content: string) {
  const comment = content.match(/^(# .*\n)+/)?.[0] ?? "";
  return comment.replace(/^# /gm, "").replace(/\n/g, " ").split(/[.:] /)[0];
}
