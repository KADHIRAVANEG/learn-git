import { useEffect, useState } from "react";
import { GitBranch, RefreshCw, GitCommitHorizontal } from "lucide-react";

type Commit = {
  sha: string;
  parents: string[];
  refs: string;
  subject: string;
  author: string;
  date: string;
};
const colors = ["#70dac5", "#c0a2ff", "#ffa87d", "#84bfff", "#f697be"];

function layout(commits: Commit[]) {
  const lanes: string[] = [];
  return commits.map((commit, index) => {
    let lane = lanes.indexOf(commit.sha);
    if (lane < 0) {
      lane = lanes.indexOf("");
      if (lane < 0) lane = lanes.length;
    }
    lanes[lane] = "";
    commit.parents.forEach((parent, i) => {
      if (lanes.includes(parent)) return;
      const free = i === 0 ? lane : lanes.indexOf("");
      lanes[free < 0 ? lanes.length : free] = parent;
    });
    return {
      ...commit,
      x: 18 + lane * 20,
      y: 20 + index * 40,
      color: colors[lane % colors.length],
    };
  });
}

export default function History({ initial }: { initial: string }) {
  const [repo, setRepo] = useState(initial);
  const [refresh, setRefresh] = useState(0);
  const [items, setItems] = useState<Commit[]>([]);
  const [selected, select] = useState("");
  const [error, setError] = useState(false);
  useEffect(() => setRepo(initial), [initial]);
  useEffect(() => {
    const controller = new AbortController();
    let timer: number;
    async function load() {
      try {
        const response = await fetch("/api/tasks/commits?repo=" + repo, {
          signal: controller.signal,
        });
        if (!response.ok) throw Error();
        setItems(await response.json());
        setError(false);
      } catch {
        if (!controller.signal.aborted) setError(true);
      }
      if (!controller.signal.aborted) timer = window.setTimeout(load, 5000);
    }
    load();
    return () => {
      controller.abort();
      clearTimeout(timer);
    };
  }, [repo, refresh]);
  const nodes = layout(items);
  const width = Math.max(48, ...nodes.map((n) => n.x + 20));
  const detail = items.find((c) => c.sha === selected);
  return (
    <section className="history">
      <div className="bar">
        <GitBranch />
        Commit graph
        <select
          aria-label="Repository"
          value={repo}
          onChange={(e) => {
            setItems([]);
            setRepo(e.target.value);
          }}
        >
          <option value="main">repo</option>
          <option value="practice">practice</option>
          <option value="lab">lab</option>
        </select>
        <button
          className="end"
          title="Refresh graph"
          onClick={() => setRefresh(refresh + 1)}
        >
          <RefreshCw />
        </button>
      </div>
      {detail && (
        <button className="detail" onClick={() => select("")}>
          {detail.author} · {detail.date.slice(0, 16)} ·{" "}
          {detail.sha.slice(0, 12)} · {detail.parents.length} parents ×
        </button>
      )}
      <div className="timeline">
        {error ? (
          <p>Couldn’t load history. Refresh to retry.</p>
        ) : !nodes.length ? (
          <p>
            <GitCommitHorizontal size={34} />
            Your first commit will appear here.
          </p>
        ) : (
          <div style={{ display: "flex" }}>
            <svg
              width={width}
              height={nodes.length * 40}
              style={{ flexShrink: 0 }}
              aria-hidden
            >
              {nodes.map((n) =>
                n.parents.map((hash) => {
                  const p = nodes.find((c) => c.sha === hash);
                  return (
                    p && (
                      <path
                        key={n.sha + hash}
                        d={[
                          "M",
                          n.x,
                          n.y,
                          "C",
                          n.x,
                          n.y + 23,
                          p.x,
                          p.y - 23,
                          p.x,
                          p.y,
                        ].join(" ")}
                        stroke={n.color}
                        strokeWidth="2"
                        fill="none"
                      />
                    )
                  );
                }),
              )}
              {nodes.map((n) => (
                <circle
                  key={n.sha}
                  cx={n.x}
                  cy={n.y}
                  r={selected === n.sha ? 7 : 5}
                  fill={n.color}
                  stroke="#151c28"
                  strokeWidth="2"
                />
              ))}
            </svg>
            <div className="commits">
              {nodes.map((n) => (
                <button
                  key={n.sha}
                  aria-pressed={n.sha === selected}
                  onClick={() => select(n.sha === selected ? "" : n.sha)}
                >
                  <code style={{ color: n.color }}>{n.sha.slice(0, 7)}</code>
                  {n.refs && <small>{n.refs}</small>}
                  <span title={n.subject}>{n.subject}</span>
                </button>
              ))}
            </div>
          </div>
        )}
      </div>
    </section>
  );
}
