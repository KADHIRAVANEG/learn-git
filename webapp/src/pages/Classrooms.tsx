import { useEffect, useState } from "react";
import "./classes.css";

type Room = {
  name: string;
  code: string;
  announcement: string;
  target: number;
  deadline: string;
  board: { name: string; xp: number }[];
};
type RecordBook = {
  history: { date: string; title: string }[];
  streak: number;
};

export default function Classrooms({
  admin = false,
  total = 70,
}: {
  admin?: boolean;
  total?: number;
}) {
  const [rooms, setRooms] = useState<Room[]>([]);
  const [report, setReport] = useState<RecordBook>();
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);
  async function load() {
    const r = await fetch("/api/classes/");
    if (!r.ok) throw Error("Unable to fetch classrooms.");
    setRooms(await r.json());
    if (!admin) {
      const result = await fetch("/api/classes/profile");
      if (result.ok) setReport(await result.json());
    }
  }
  useEffect(() => {
    load().catch((e) => setMessage(e.message));
  }, []);
  async function save(path: string, body: object) {
    setBusy(true);
    try {
      const r = await fetch("/api/classes/" + path, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
      });
      if (!r.ok)
        throw Error((await r.json()).error || "Check the form and try again.");
      await load();
      setMessage("Saved");
    } catch (e) {
      setMessage(e instanceof Error ? e.message : "Request failed");
    } finally {
      setBusy(false);
    }
  }
  return (
    <section className="rooms">
      {report && (
        <>
          <p>{report.streak} day streak · UTC</p>
          <details>
            <summary>Progress history</summary>
            {report.history.map((row) => (
              <p key={row.title}>
                {row.date} · {row.title}
              </p>
            ))}
          </details>
        </>
      )}
      <h2>Classrooms</h2>
      <form
        onSubmit={(e) => {
          e.preventDefault();
          const name = String(new FormData(e.currentTarget).get("room")).trim();
          if (name)
            save(admin ? "" : encodeURIComponent(name) + "/join", { name });
        }}
      >
        <input
          required
          name="room"
          aria-label={admin ? "Classroom name" : "Join code"}
          placeholder={admin ? "Classroom name" : "Join code"}
          maxLength={100}
        />
        <button disabled={busy}>{admin ? "Create classroom" : "Join"}</button>
      </form>
      <span role="status">{message}</span>
      {rooms.map((r) => (
        <details key={r.code}>
          <summary>
            {r.name} · {r.board.length} students {admin && "· " + r.code}
          </summary>
          {admin ? (
            <form
              onSubmit={(e) => {
                e.preventDefault();
                const data = new FormData(e.currentTarget);
                save(r.code + "/assignment", {
                  announcement: data.get("announcement"),
                  target: Number(data.get("target")),
                  deadline: data.get("deadline") || null,
                });
              }}
            >
              <input
                name="announcement"
                aria-label="Announcement"
                placeholder="Announcement"
                defaultValue={r.announcement}
                maxLength={500}
              />
              <label>
                Through lesson{" "}
                <input
                  name="target"
                  type="number"
                  min="0"
                  max={total}
                  defaultValue={r.target}
                />
              </label>
              <label>
                Due{" "}
                <input name="deadline" type="date" defaultValue={r.deadline} />
              </label>
              <button disabled={busy}>Publish</button>
            </form>
          ) : (
            <>
              <p>{r.announcement}</p>
              {r.target > 0 && (
                <p>
                  Complete through lesson {r.target}{" "}
                  {r.deadline && "by " + r.deadline}
                </p>
              )}
            </>
          )}
          {admin && (
            <label>
              Enroll existing students from a registration number CSV
              <input
                type="file"
                accept=".csv"
                onChange={async (e) => {
                  const file = e.target.files?.[0];
                  if (!file) return;
                  const students = (await file.text())
                    .split(/\r?\n/)
                    .map((l) => l.split(",")[0].trim())
                    .filter((s) => s && !/^(reg_no|registration)$/i.test(s));
                  await save(r.code + "/enroll", { students });
                }}
              />
            </label>
          )}
          <ol>
            {r.board.map((row, i) => (
              <li key={i}>
                {i + 1}. {row.name} · {row.xp} XP
              </li>
            ))}
          </ol>
        </details>
      ))}
    </section>
  );
}
