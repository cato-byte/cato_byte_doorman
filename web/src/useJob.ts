import { useCallback, useState } from "react";
import { api, type Job } from "./api";

const pause = () => new Promise((resolve) => setTimeout(resolve, 700));

/** Start some work on the server, and follow it until it ends. */
export function useJob() {
  const [job, setJob] = useState<Job | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [running, setRunning] = useState(false);

  /** Return the result of the work, or null if it failed. */
  const start = useCallback(async <Result>(work: () => Promise<unknown>) => {
    setRunning(true);
    setError(null);
    setJob(null);
    try {
      await work();
      for (;;) {
        const current = await api.job();
        setJob(current);
        if (!current.running) {
          setError(current.error);
          return current.error ? null : { result: current.result as Result };
        }
        await pause();
      }
    } catch (problem) {
      setError((problem as Error).message);
      return null;
    } finally {
      setRunning(false);
    }
  }, []);

  return { lines: job?.lines ?? [], error, running, start };
}
