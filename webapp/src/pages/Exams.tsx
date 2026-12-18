import QuestionBuilder from "./QuestionBuilder";
import { useState, useEffect, useRef } from "react";
import { Link } from "react-router-dom";
import {
  ArrowLeft,
  Clock3,
  ClipboardCheck,
  Download,
  Terminal,
} from "lucide-react";
import "./exams.css";

type Room = { name: string; code: string };
type Exam = {
  id: number;
  title: string;
  code: string;
  opens: number;
  closes: number;
  minutes: number;
  marks: number;
  amount: number;
  total: number;
  now: number;
  deadline?: number;
  submitted?: number;
  terminal?: string;
  score?: number | null;
  questions?: { text: string; hint?: string; earned: number | null }[];
};
async function api(path: string, body?: object) {
  const r = await fetch(
    "/api/" + path,
    body
      ? {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(body),
        }
      : {},
  );
  if (r.status === 401) location.assign("/login");
  const data = await r.json();
  if (!r.ok) throw Error(data.error || "Check your exam settings and retry.");
  return data;
}
const display = (seconds: number) =>
  new Date(seconds * 1000).toLocaleString(undefined, {
    dateStyle: "medium",
    timeStyle: "short",
  });
const local = (d: Date) =>
  new Date(d.getTime() - d.getTimezoneOffset() * 60000)
    .toISOString()
    .slice(0, 16);
export default function Exams() {
  const [selected, setSelected] = useState<number[]>([]);
  const [admin, setAdmin] = useState(false);
  const [rooms, setRooms] = useState<Room[]>([]);
  const [exams, setExams] = useState<Exam[]>([]);
  const [active, setActive] = useState<Exam>();
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [now, tick] = useState(Date.now() / 1000);
  const offset = useRef(0);
  const confirm = useRef<HTMLDialogElement>(null);
  const [ready, setReady] = useState(false);
  const sync = (server: number) => {
    offset.current = server - Date.now() / 1000;
    tick(server);
  };
  async function load() {
    const rows: Exam[] = await api("exams/");
    if (rows.length) sync(rows[0].now);
    setExams(rows);
    setReady(true);
  }
  async function run(action: () => Promise<void>) {
    setBusy(true);
    setError("");
    try {
      await action();
    } catch (e) {
      setError(
        e instanceof Error ? e.message : "Connection failed. Please retry.",
      );
    } finally {
      setBusy(false);
    }
  }
  useEffect(() => {
    run(async () => {
      const [user, classes] = await Promise.all([
        api("auth/me"),
        api("classes/"),
      ]);
      setAdmin(user.is_admin);
      setRooms(classes);
      await load();
    });
    const timer = setInterval(
      () => tick(Date.now() / 1000 + offset.current),
      1000,
    );
    return () => clearInterval(timer);
  }, []);
  const remaining = Math.max(0, Math.ceil((active?.deadline || 0) - now));
  async function submit(id: number) {
    await run(async () => {
      confirm.current?.close();
      const result = await api("exams/" + id + "/submit", {});
      setActive(undefined);
      setExams((list) => list.map((e) => (e.id === id ? result : e)));
    });
  }
  useEffect(() => {
    if (active && remaining === 0 && !busy && !error) submit(active.id);
  }, [active, remaining, busy, error]);
  useEffect(() => {
    if (
      active ||
      !exams.some(
        (e) =>
          (e.deadline && e.deadline <= now && e.score == null) ||
          (e.submitted && e.score == null),
      )
    )
      return;
    const poll = setInterval(
      () => load().catch(() => setError("Could not refresh scores.")),
      3000,
    );
    return () => clearInterval(poll);
  }, [exams, active, exams.some((e) => e.deadline && e.deadline <= now)]);
  if (active)
    return (
      <main className="exam live">
        <header>
          <ClipboardCheck />
          <h1>{active.title}</h1>
          <b className={remaining < 60 ? "urgent" : ""} role="timer">
            <Clock3 />
            {Math.floor(remaining / 60)}:
            {String(remaining % 60).padStart(2, "0")}
          </b>
          <button
            disabled={busy}
            onClick={() =>
              remaining ? confirm.current?.showModal() : submit(active.id)
            }
          >
            {busy
              ? "Submitting…"
              : remaining
                ? "Submit exam"
                : "Retry submission"}
          </button>
        </header>
        {error && <p role="alert">{error}</p>}
        <div className="paper">
          <aside>
            <p>
              Work in <code>/data/repo</code>. Start on main in the initialized
              repository. Finish all questions before submitting.
            </p>
            {active.questions?.map((q, i) => (
              <article key={i}>
                <small>
                  Question {i + 1} · {active.marks} marks
                </small>
                <p>{q.text}</p>
                {q.hint && (
                  <details>
                    <summary>Hint</summary>
                    {q.hint}
                  </details>
                )}
              </article>
            ))}
          </aside>
          <section>
            <h2>
              <Terminal /> Exam terminal
            </h2>
            {busy ? (
              <p>Submitting your work…</p>
            ) : remaining > 0 ? (
              <iframe title="Exam terminal" src={active.terminal} />
            ) : (
              <p>Time is up. Your work is being graded.</p>
            )}
          </section>
        </div>
        <dialog ref={confirm}>
          <h2>Submit your work?</h2>
          <p>
            This closes your terminal and grades the final repository. You
            cannot reopen the attempt.
          </p>
          <button onClick={() => confirm.current?.close()}>Keep working</button>{" "}
          <button disabled={busy} onClick={() => submit(active.id)}>
            Submit now
          </button>
        </dialog>
      </main>
    );
  return (
    <main className="exam">
      <div className="exams-page">
        <Link to={admin ? "/admin" : "/"}>
          <ArrowLeft />
          Back to {admin ? "admin" : "workspace"}
        </Link>
        <h1>Practical exams</h1>
        <p>
          Times are shown in your local time zone.{" "}
          {admin
            ? "Each student receives a random selection of Git objectives."
            : "One attempt per exam. Your timer continues if you leave. Resume from this page."}
        </p>
        {error && <p role="alert">{error}</p>}
        {admin &&
          (rooms.length ? (
            <form
              onSubmit={(e) => {
                e.preventDefault();
                const form = e.currentTarget;
                const d = new FormData(form);
                const stamp = (key: string) =>
                  Date.parse(String(d.get(key))) / 1000;
                run(async () => {
                  await api("exams/", {
                    title: d.get("title"),
                    code: d.get("code"),
                    opens: stamp("opens"),
                    closes: stamp("closes"),
                    minutes: Number(d.get("minutes")),
                    marks: Number(d.get("marks")),
                    amount: Number(d.get("amount")),
                    hints: d.has("hints"),
                    question_ids: selected,
                  });
                  await load();
                  form.reset();
                });
              }}
            >
              <h2>Schedule a practical</h2>
              <QuestionBuilder selected={selected} onSelect={setSelected}/>
              <label>
                Title
                <input name="title" required maxLength={100} />
              </label>
              <label>
                Classroom
                <select name="code">
                  {rooms.map((c) => (
                    <option key={c.code} value={c.code}>
                      {c.name}
                    </option>
                  ))}
                </select>
              </label>
              <label>
                Opens
                <input
                  type="datetime-local"
                  name="opens"
                  defaultValue={local(new Date())}
                  required
                />
              </label>
              <label>
                Closes
                <input
                  type="datetime-local"
                  name="closes"
                  defaultValue={local(new Date(Date.now() + 3600000))}
                  required
                />
              </label>
              <label>
                Minutes
                <input
                  type="number"
                  name="minutes"
                  min="1"
                  max="240"
                  defaultValue="30"
                  required
                />
              </label>
              <label>
                Questions
                <input
                  type="number"
                  name="amount"
                  min="1"
                  max="6"
                  defaultValue="4"
                  required
                />
              </label>
              <label>
                Marks per question
                <input
                  type="number"
                  name="marks"
                  min="1"
                  max="100"
                  defaultValue="10"
                  required
                />
              </label>
              <label>
                <input type="checkbox" name="hints" /> Allow hints
              </label>
              <button disabled={busy}>Schedule exam</button>
            </form>
          ) : (
            <p>Create a classroom in the admin dashboard first.</p>
          ))}
        {!ready && !error && <p>Loading exams…</p>}
        {ready && !exams.length && <p>No exams scheduled.</p>}
        {exams.map((e) => {
          const end = e.deadline || e.closes;
          const closed = now >= end;
          return (
            <article key={e.id}>
              <small>
                {rooms.find((c) => c.code === e.code)?.name} · {e.amount}{" "}
                questions · {e.total} marks
              </small>
              <h2>{e.title}</h2>
              <p>
                {display(e.opens)} – {display(e.closes)} · {e.minutes} minutes
                maximum
              </p>
              {admin ? (
                <a href={"/api/exams/" + e.id + "/results.csv"}>
                  <Download />
                  Download results
                </a>
              ) : e.score != null ? (
                <details open>
                  <summary>
                    Score {e.score} / {e.total}
                  </summary>
                  {e.questions?.map((q) => (
                    <p key={q.text}>
                      <strong>
                        {q.earned} / {e.marks}
                      </strong>{" "}
                      · {q.text}
                    </p>
                  ))}
                </details>
              ) : e.submitted || (closed && e.deadline) ? (
                <p>Submitted · Grading in progress</p>
              ) : closed ? (
                <p>Closed</p>
              ) : now < e.opens ? (
                <p>Upcoming</p>
              ) : (
                <>
                  <p>
                    {e.deadline
                      ? "Deadline " + display(end)
                      : "Starting opens a fresh exam terminal. The earlier of the timer or closing time ends the attempt."}
                  </p>
                  <button
                    disabled={busy}
                    onClick={() =>
                      run(async () => {
                        const result = await api(
                          "exams/" + e.id + "/start",
                          {},
                        );
                        sync(result.now);
                        setActive(result);
                      })
                    }
                  >
                    {e.deadline ? "Resume exam" : "Start exam"}
                  </button>
                </>
              )}
            </article>
          );
        })}
      </div>
    </main>
  );
}
