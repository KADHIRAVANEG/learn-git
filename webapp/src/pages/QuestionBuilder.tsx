import { useEffect, useState } from "react";
type Spec = {
  id?: number;
  title: string;
  text: string;
  hint: string;
  difficulty: string;
  files: Record<string, string>;
  criteria: {
    kind: string;
    ref: string;
    path: string;
    value: string;
    count: number;
  }[];
};
const empty = (): Spec => ({
  title: "",
  text: "",
  hint: "",
  difficulty: "beginner",
  files: {},
  criteria: [0, 1].map(() => ({
    kind: "file",
    ref: "main",
    path: "answer.txt",
    value: "",
    count: 1,
  })),
});
export default function QuestionBuilder({
  selected,
  onSelect,
}: {
  selected: number[];
  onSelect: (ids: number[]) => void;
}) {
  const [rows, setRows] = useState<Spec[]>([]),
    [draft, setDraft] = useState<Spec>(empty),
    [files, setFiles] = useState("{}"),
    [error, setError] = useState(""),
    [busy, setBusy] = useState(false);
  async function load() {
    const r = await fetch("/api/exams/bank/questions");
    if (r.ok) setRows(await r.json());
  }
  useEffect(() => {
    load();
  }, []);
  return (
    <details style={{ gridColumn: "1/-1" }}>
      <summary>Custom question bank ({selected.length} selected)</summary>
      <p>
        Select a pool for this exam. Leave it empty to use the six built-in
        questions. Starting files from the whole pool are combined into one
        repository.
      </p>
      {rows.map((q) => (
        <div key={q.id}>
          <label>
            <input
              type="checkbox"
              checked={selected.includes(q.id!)}
              onChange={(e) =>
                onSelect(
                  e.target.checked
                    ? [...selected, q.id!]
                    : selected.filter((id) => id !== q.id),
                )
              }
            />
            {q.title} · {q.difficulty}
          </label>{" "}
          <button
            type="button"
            onClick={() => {
              setDraft(q);
              setFiles(JSON.stringify(q.files, null, 2));
            }}
          >
            Edit
          </button>
        </div>
      ))}
      <label htmlFor="builder-question-title">
        Question title
        <input
          id="builder-question-title"
          value={draft.title}
          onChange={(e) => setDraft({ ...draft, title: e.target.value })}
        />
      </label>
      <label htmlFor="builder-instructions">
        Instructions
        <textarea
          id="builder-instructions"
          aria-label="Instructions"
          value={draft.text}
          onChange={(e) => setDraft({ ...draft, text: e.target.value })}
        />
      </label>
      <label htmlFor="builder-hint">
        Hint
        <input
          id="builder-hint"
          value={draft.hint}
          onChange={(e) => setDraft({ ...draft, hint: e.target.value })}
        />
      </label>
      <label htmlFor="builder-difficulty">
        Difficulty
        <select
          id="builder-difficulty"
          value={draft.difficulty}
          onChange={(e) => setDraft({ ...draft, difficulty: e.target.value })}
        >
          {["beginner", "intermediate", "advanced"].map((v) => (
            <option key={v}>{v}</option>
          ))}
        </select>
      </label>
      {draft.criteria.map((c, i) => (
        <fieldset key={i}>
          <legend>Criterion {i + 1} · half the question marks</legend>
          <select
            aria-label={"Criterion " + (i + 1)}
            value={c.kind}
            onChange={(e) =>
              setDraft({
                ...draft,
                criteria: draft.criteria.map((v, j) =>
                  j === i ? { ...v, kind: e.target.value } : v,
                ),
              })
            }
          >
            {["file", "content", "branch", "tag", "commits", "subject"].map(
              (v) => (
                <option key={v}>{v}</option>
              ),
            )}
          </select>
          {(["ref", "path", "value", "count"] as const).map((key) => (
            <label key={key}>
              {key}
              <input
                type={key === "count" ? "number" : "text"}
                value={c[key]}
                onChange={(e) =>
                  setDraft({
                    ...draft,
                    criteria: draft.criteria.map((v, j) =>
                      j === i
                        ? {
                            ...v,
                            [key]:
                              key === "count"
                                ? Number(e.target.value)
                                : e.target.value,
                          }
                        : v,
                    ),
                  })
                }
              />
            </label>
          ))}
        </fieldset>
      ))}
      <p>
        Content checks match a full line. Subject checks match an exact commit
        subject. Tags must be annotated. Ref names identify branches, except for
        tag criteria.
      </p>
      <label>
        Starting files as JSON (relative paths to text)
        <textarea value={files} onChange={(e) => setFiles(e.target.value)} />
      </label>
      <p role="status">{error}</p>
      <button
        type="button"
        disabled={busy}
        onClick={async () => {
          setBusy(true);
          try {
            const r = await fetch(
              "/api/exams/bank/questions" + (draft.id ? "/" + draft.id : ""),
              {
                method: draft.id ? "PUT" : "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ ...draft, files: JSON.parse(files) }),
              },
            );
            if (!r.ok)
              throw Error("Check required fields, paths and the two criteria.");
            await load();
            setDraft(empty());
            setFiles("{}");
            setError(
              "Question saved. Existing exams retain their original version.",
            );
          } catch (e) {
            setError(e instanceof Error ? e.message : "Save failed");
          } finally {
            setBusy(false);
          }
        }}
      >
        Save question
      </button>
      <button
        type="button"
        onClick={() => {
          setDraft(empty());
          setFiles("{}");
        }}
      >
        New question
      </button>
    </details>
  );
}
