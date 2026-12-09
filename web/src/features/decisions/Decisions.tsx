import { eur, pct } from "../../shared/format";
import type { Design, Results } from "../../shared/types";
import { Tip } from "../../shared/ui/Tip";
import "./decisions.css";

const tone = (n: string) => (n === "platform" ? "platform" : n === "arena" ? "status-quo" : "other");

export function Decisions({ results }: { results: Results }) {
  const ds = results.designs.filter((d) => d.name !== "oracle").sort((a, b) => b.right.mean - a.right.mean);
  const x = (v: number) => `${100 * v}%`;
  return (
    <section className="block" aria-labelledby="decisions-title">
      <h2 id="decisions-title">Ship or hold: how often each eval design is right</h2>
      <p className="lede">Dots are the share of calls that match the truth, with 95% intervals. Harmful ships are candidates shipped that lose a skill by more than 3 quality points or lose overall.</p>
      <div className="decisions" role="table" aria-label="Eval designs compared">
        <div className="dec-head" role="row">
          <span role="columnheader">Design</span>
          <span role="columnheader" className="dec-scale"><span>0%</span><span>50%</span><span>100%</span></span>
          <span role="columnheader" className="num">Harmful ships</span>
          <span role="columnheader" className="num">Cost per decision</span>
        </div>
        {ds.map((d) => (
          <Tip key={d.name} className={`dec-row ${tone(d.name)}`} tip={<DesignTip d={d} />}>
            <span role="cell" className="dec-label">{d.label}</span>
            <span role="cell" className="dec-track" aria-label={`${pct(d.right.mean)} right`}>
              <span className="dec-mid" />
              <span className="whisker" style={{ left: x(d.right.lo), width: `${100 * (d.right.hi - d.right.lo)}%` }} />
              <span className="dot" style={{ left: x(d.right.mean) }} />
              <span className="value" style={{ left: `calc(${x(d.right.hi)} + 10px)` }}>{pct(d.right.mean)}</span>
            </span>
            <span role="cell" className={`num ${d.harmful_ships > 10 ? "bad" : ""}`}>{d.harmful_ships}</span>
            <span role="cell" className="num">{eur(d.cost_eur)}</span>
          </Tip>
        ))}
      </div>
    </section>
  );
}

function DesignTip({ d }: { d: Design }) {
  const rows: [string, string][] = [
    ["Right calls", `${pct(d.right.mean)} (${pct(d.right.lo)} to ${pct(d.right.hi)})`],
    ["Harmful ships", String(d.harmful_ships)],
    ["Real wins held", String(d.missed_wins)],
    ["Human ratings per decision", d.human_ratings.toFixed(0)],
  ];
  if (d.coverage !== undefined) rows.push(["Interval covers the true gain", pct(d.coverage)]);
  return (
    <>
      <strong>{d.label}</strong>
      {rows.map(([k, v]) => (
        <div className="tip-row" key={k}><span>{k}</span><span>{v}</span></div>
      ))}
    </>
  );
}
