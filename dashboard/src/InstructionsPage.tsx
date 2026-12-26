import { useApiOnce } from "./api";
import { Notice } from "./parts";

export function InstructionsPage() {
  const { data, error } = useApiOnce<{ text: string }>("/api/instructions");
  return (
    <main>
      <title>UnderCover - Agent Instructions</title>
      <h1>Agent instructions</h1>
      <p className="muted">What the UnderCover Agent follows on every claim.</p>
      <Notice error={error} />
      {data && <pre className="panel instructions">{data.text}</pre>}
    </main>
  );
}
