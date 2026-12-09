import { eur, skillName } from "../../shared/format";
import type { Results, Trace } from "../../shared/types";
import "./monitor.css";

export function Monitor({ results }: { results: Results }) {
  const ms = results.monitor.designs;
  return (
    <section className="block" aria-labelledby="monitor-title">
      <h2 id="monitor-title">Watching {results.monitor.runs} training runs</h2>
      <p className="lede">Each eval compares the newest checkpoint with the one four evals earlier, on the same prompts and seeds. Some runs lose a skill partway through; some gain a new one.</p>
      {results.trace && <Timeline trace={results.trace} />}
      <div className="table-wrap">
        <table>
          <thead>
            <tr><th>Monitor</th><th className="num">Losses caught</th><th className="num">On judge-blind skills</th><th className="num">False alarms per 100 evals</th><th className="num">Cost per eval</th></tr>
          </thead>
          <tbody>
            {ms.map((m) => (
              <tr key={m.name} className={m.name === "platform" ? "strong" : ""}>
                <td>{m.label}</td>
                <td className="num">{m.detected}/{m.regressions}</td>
                <td className="num">{m.blind_detected}/{m.blind_regressions}</td>
                <td className="num">{m.false_down_per_100.toFixed(2)}</td>
                <td className="num">{eur(m.cost_per_eval)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}

const W = 900;
const H = 240;
const PAD = { l: 44, r: 16, t: 16, b: 30 };

export function Timeline({ trace }: { trace: Trace }) {
  const skill = trace.regression.skill;
  const judge = trace.designs.skill_cusum_judge?.trace ?? [];
  const human = trace.designs.platform?.trace ?? [];
  if (!judge.length || !human.length) return null;
  const evals = human.map((r) => r.eval as number);
  const x0 = Math.min(...evals);
  const x1 = Math.max(...evals);
  const clamp = (v: number) => Math.max(-6, Math.min(6, v));
  const sx = (e: number) => PAD.l + ((e - x0) / Math.max(x1 - x0, 1)) * (W - PAD.l - PAD.r);
  const sy = (z: number) => PAD.t + ((6 - clamp(z)) / 12) * (H - PAD.t - PAD.b);
  const line = (rows: Record<string, number>[]) =>
    rows.filter((r) => Number.isFinite(r[skill])).map((r, i) => `${i ? "L" : "M"}${sx(r.eval as number).toFixed(1)},${sy(r[skill] as number).toFixed(1)}`).join(" ");
  const alarms = (name: string) => (trace.designs[name]?.alarms ?? []).filter((a) => a.skill === skill && a.direction === "down");
  const onset = trace.regression.onset;
  return (
    <figure className="timeline">
      <figcaption>
        One run that lost <b>{skillName(skill)}</b> at eval {onset}. The judge barely sees this skill, so its line stays near zero; the
        platform's small human panel sees the drop{trace.regression.delay !== null ? ` and raises an alarm ${trace.regression.delay} ${trace.regression.delay === 1 ? "eval" : "evals"} after it starts` : ""}.
      </figcaption>
      <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label={`Standardised change in ${skillName(skill)} per eval`}>
        <rect x={sx(onset)} y={PAD.t} width={Math.max(W - PAD.r - sx(onset), 0)} height={H - PAD.t - PAD.b} className="lost" />
        {[-4, -2, 0, 2, 4].map((z) => (
          <g key={z}>
            <line x1={PAD.l} x2={W - PAD.r} y1={sy(z)} y2={sy(z)} className={z === 0 ? "zero" : "grid"} />
            <text x={PAD.l - 8} y={sy(z) + 4} className="tick" textAnchor="end">{z}</text>
          </g>
        ))}
        {evals.filter((e) => e % 5 === 0).map((e) => (
          <text key={e} x={sx(e)} y={H - 8} className="tick" textAnchor="middle">{e}</text>
        ))}
        <path d={line(judge)} className="judge" />
        <path d={line(human)} className="human" />
        {alarms("platform").map((a) => (
          <circle key={`p${a.eval}`} cx={sx(a.eval)} cy={sy((human.find((r) => r.eval === a.eval)?.[skill] as number) ?? 0)} r={6} className="alarm" />
        ))}
      </svg>
      <div className="legend">
        <span><i className="sw human" />Platform (human panel)</span>
        <span><i className="sw judge" />Per-skill judge</span>
        <span><i className="sw alarm" />Alarm</span>
        <span><i className="sw lost" />Skill lost</span>
      </div>
    </figure>
  );
}
