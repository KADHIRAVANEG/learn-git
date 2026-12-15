import Classrooms from "./Classrooms";
import { useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  GitFork,
  Check,
  Terminal,
  Lightbulb,
  Lock,
  ChevronRight,
  Maximize,
  Minimize,
  ListChecks,
  LogOut,
  Settings2,
  Trophy,
  X,
} from "lucide-react";
import History from "./History";
import "./workspace.css";

type Task = {
  id: string;
  order: number;
  tier: string;
  title: string;
  description: string;
  hint: string;
  completed: boolean;
  unlocked: boolean;
  example: string;
  clue: string;
};
type User = { reg_no: string; terminal_path: string };
const rich = (text = "") =>
  text.split("`").map((s, i) => (i % 2 ? <code key={i}>{s}</code> : s));
const actions = {
  "checkpoint/save": "Replace the saved checkpoint with the current workspace?",
  "checkpoint/restore":
    "Replace files and the practice remote with your saved checkpoint? Your progress stays unchanged.",
  "reset-workspace":
    "Clear current files, the practice remote and all task progress? Your saved checkpoint stays available.",
};
async function request(path: string, post = false) {
  const res = await fetch("/api/" + path, { method: post ? "POST" : "GET" });
  if (res.status === 401) {
    location.assign("/login");
    throw Error("Sign in again.");
  }
  const data = await res.json();
  if (!res.ok) throw Error(data.error || "Request failed. Try again.");
  return data;
}

export default function Dashboard() {
  const [user, setUser] = useState<User>();
  const [tasks, setTasks] = useState<Task[]>([]);
  const [index, select] = useState(0);
  const [hint, setHint] = useState(0);
  const [busy, setBusy] = useState(false);
  const [message, notify] = useState("");
  const [menu, setMenu] = useState(false);
  const [full, setFull] = useState(false);
  const [width, setWidth] = useState(390);
  const [height, setHeight] = useState(32);
  const [action, setAction] = useState<keyof typeof actions>();
  const [expanded, expand] = useState("");
  const [profile, showProfile] = useState(false);
  const dialog = useRef<HTMLDialogElement>(null);
  const course = useRef<HTMLElement>(null);
  useEffect(() => {
    course.current?.scrollTo({ top: 0 });
  }, [index]);
  const navigate = useNavigate();
  const task = tasks[index];
  const done = tasks.filter((t) => t.completed).length;
  const tiers = [...new Set(tasks.map((t) => t.tier))];
  const repo =
    task?.tier === "release lab"
      ? "lab"
      : task?.tier === "expert"
        ? "practice"
        : "main";
  const choose = (i: number, list = tasks) => {
    select(i);
    expand(list[i]?.tier);
    setHint(0);
  };
  useEffect(() => {
    let live = true;
    async function start() {
      const account = await request("auth/me");
      const list: Task[] = await request("tasks/");
      if (!live) return;
      setUser(account);
      setTasks(list);
      const next = list.findIndex((t) => !t.completed);
      choose(next < 0 ? list.length - 1 : next, list);
    }
    start().catch(() => notify("Unable to open the course. Reload to retry."));
    return () => {
      live = false;
    };
  }, []);
  useEffect(() => {
    if (!message || !user) return;
    const id = setTimeout(() => notify(""), 4000);
    return () => clearTimeout(id);
  }, [message, user]);
  useEffect(() => {
    if (action || profile) dialog.current?.showModal();
    else dialog.current?.close();
  }, [action, profile]);
  async function run(fn: () => Promise<void>) {
    if (busy) return;
    setBusy(true);
    try {
      await fn();
    } catch (e) {
      notify(e instanceof Error ? e.message : "Please retry.");
    } finally {
      setBusy(false);
    }
  }
  function check() {
    if (!task || task.completed || !task.unlocked) return;
    run(async () => {
      const result = await request("tasks/" + task.id + "/check", true);
      if (!result.passed) {
        notify(
          result.feedback || "Check your repository and try the next hint.",
        );
        return;
      }
      const list: Task[] = await request("tasks/");
      setTasks(list);
      choose(Math.min(index + 1, list.length - 1), list);
      notify(
        index === list.length - 1
          ? "Course complete!"
          : task.title + " completed · +10 XP",
      );
    });
  }
  useEffect(() => {
    function key(e: KeyboardEvent) {
      if (dialog.current?.open) return;
      if (e.key === "Escape") {
        setFull(false);
        setMenu(false);
      }
      if (!e.altKey) return;
      if (e.key === "Enter") check();
      if (e.code === "KeyH") setHint((v) => (v + 1) % 4);
      if (e.code === "KeyF") setFull((v) => !v);
    }
    window.addEventListener("keydown", key);
    return () => window.removeEventListener("keydown", key);
  });
  if (!user || !task)
    return (
      <p role="status" className="p-8">
        {message || "Opening your workspace…"}
      </p>
    );
  const resize = (horizontal: boolean) => (
    <div
      className={"split " + (horizontal ? "row" : "col")}
      role="separator"
      aria-label={horizontal ? "Graph height" : "Course width"}
      onPointerDown={(e) => e.currentTarget.setPointerCapture(e.pointerId)}
      onPointerMove={(e) => {
        if (!e.currentTarget.hasPointerCapture(e.pointerId)) return;
        if (horizontal)
          setHeight(
            Math.min(60, Math.max(15, 100 - (e.clientY / innerHeight) * 100)),
          );
        else setWidth(Math.min(innerWidth * 0.55, Math.max(306, e.clientX)));
      }}
    />
  );
  return (
    <div className={"studio " + (full ? "zen" : "")}>
      <header>
        <GitFork className="mark" />
        <b>learn-git</b>
        <progress value={done} max={tasks.length} />
        <span>
          {done} / {tasks.length}
        </span>
        <button onClick={()=>navigate("/exams")}>Exams</button>
        <button className="end" onClick={() => showProfile(true)}>
          <Trophy />
          {done * 10} XP <span>{user.reg_no}</span>
        </button>
        <button
          aria-label="Sign out"
          onClick={() =>
            run(async () => {
              await request("auth/logout", true);
              navigate("/login");
            })
          }
        >
          <LogOut />
        </button>
      </header>
      <main>
        <aside ref={course} style={{ width }}>
          <article>
            <small>
              {task.tier} / Lesson {index + 1}
            </small>
            <h1>{task.title}</h1>
            <p>{rich(task.description)}</p>
            {hint > 0 && (
              <div className="clue">
                <strong>Hint {hint} of 3</strong>
                <br />
                {rich([task.clue, task.hint, task.example][hint - 1])}
              </div>
            )}
            <div className="buttons">
              {task.completed ? (
                <button
                  className="primary"
                  onClick={() => choose(Math.min(done, tasks.length - 1))}
                >
                  <Check />{" "}
                  {done === tasks.length ? "Completed" : "Resume course"}
                </button>
              ) : (
                <button
                  className="primary"
                  title="Alt + Enter"
                  disabled={busy}
                  onClick={check}
                >
                  <Check />
                  {busy ? "Checking…" : "Check progress"}
                </button>
              )}
              <button title="Alt + H" onClick={() => setHint((hint + 1) % 4)}>
                <Lightbulb />
                {hint === 3 ? "Hide" : hint ? "Next hint" : "Hint"}
              </button>
            </div>
          </article>
          <nav aria-label="Lessons">
            <div className="bar">
              <ListChecks />
              Course outline
            </div>
            {tiers.map((tier) => {
              const group = tasks.filter((t) => t.tier === tier);
              return (
                <div key={tier}>
                  <button
                    className="tier"
                    aria-expanded={expanded === tier}
                    onClick={() => expand(expanded === tier ? "" : tier)}
                  >
                    <ChevronRight />
                    {tier}
                    <span className="end">
                      {group.filter((t) => t.completed).length}/{group.length}
                    </span>
                  </button>
                  {expanded === tier &&
                    group.map((t) => (
                      <button
                        key={t.id}
                        className="lesson"
                        aria-current={t === task}
                        disabled={!t.unlocked || busy}
                        onClick={() => choose(t.order - 1)}
                      >
                        {t.completed ? (
                          <Check />
                        ) : t.unlocked ? (
                          <span>{t.order}</span>
                        ) : (
                          <Lock />
                        )}
                        {t.title}
                      </button>
                    ))}
                </div>
              );
            })}
          </nav>
        </aside>
        {resize(false)}
        <div className="bench">
          <div className="bar">
            <Terminal />
            Terminal
            <button
              className="end"
              aria-label="Workspace options"
              aria-expanded={menu}
              onClick={() => setMenu(!menu)}
            >
              <Settings2 />
            </button>
            <button title="Fullscreen · Alt + F" onClick={() => setFull(!full)}>
              {full ? <Minimize /> : <Maximize />}
            </button>
            {menu && (
              <div className="options">
                {(
                  [
                    "checkpoint/save",
                    "checkpoint/restore",
                    "reset-workspace",
                  ] as const
                ).map((a, i) => (
                  <button
                    key={a}
                    onClick={() => {
                      setAction(a);
                      setMenu(false);
                    }}
                  >
                    {
                      [
                        "Save checkpoint",
                        "Restore checkpoint",
                        "Reset workspace",
                      ][i]
                    }
                  </button>
                ))}
                <a href={user.terminal_path} target="_blank" rel="noreferrer">
                  Open terminal in new tab
                </a>
                <p>
                  Alt + Enter · Check
                  <br />
                  Alt + H · Hint
                  <br />
                  Alt + F · Fullscreen
                </p>
              </div>
            )}
          </div>
          <iframe title="terminal" src={user.terminal_path} />
          {!full && resize(true)}
          {!full && (
            <div className="graph" style={{ height: height + "vh" }}>
              <History initial={repo} />
            </div>
          )}
        </div>
      </main>
      {message && (
        <div className="toast" role="status">
          {message}
          <button onClick={() => notify("")}>
            <X />
          </button>
        </div>
      )}
      <dialog
        ref={dialog}
        onCancel={() => {
          setAction(undefined);
          showProfile(false);
        }}
      >
        {profile && (
          <>
            <h1>{user.reg_no}</h1>
            <p>
              {done === tasks.length ? "Git Master" : tasks[done]?.tier} ·{" "}
              {done * 10} XP · {done} completed lessons
            </p>
            {tiers.map((t) => (
              <p key={t} className="tier">
                {tasks.filter((v) => v.tier === t).every((v) => v.completed)
                  ? "🏆"
                  : "○"}{" "}
                {t}
              </p>
            ))}
            {done === tasks.length && (
              <button onClick={() => window.print()}>
                Print certificate / Save PDF
              </button>
            )}
            <Classrooms total={tasks.length} />
          </>
        )}
        {action && <p>{actions[action]}</p>}
        <div className="buttons">
          <button
            onClick={() => {
              setAction(undefined);
              showProfile(false);
            }}
          >
            {profile ? "Close" : "Cancel"}
          </button>
          {action && (
            <button
              className="primary"
              disabled={busy}
              onClick={() =>
                run(async () => {
                  setAction(undefined);
                  await request("auth/" + action, true);
                  if (action === "checkpoint/save") notify("Checkpoint saved");
                  else location.reload();
                })
              }
            >
              Confirm
            </button>
          )}
        </div>
        {profile && done === tasks.length && (
          <div className="certificate">
            <b>learn-git</b>
            <h1>Certificate of completion</h1>
            <p>
              {user.reg_no} completed all {done} Git exercises, including the
              release lab.
            </p>
            <p>Git Master · {done * 10} XP</p>
          </div>
        )}
      </dialog>
    </div>
  );
}
