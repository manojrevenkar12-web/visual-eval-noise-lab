import { pct, skillName } from "../../shared/format";
import type { Results } from "../../shared/types";
import "./blind.css";

export function BlindSpots({ results }: { results: Results }) {
  const p = results.designs.find((d) => d.name === "platform");
  if (!p?.blind_flag_rate) return null;
  return (
    <section className="block" aria-labelledby="blind-title">
      <h2 id="blind-title">What the judge cannot see</h2>
      <p className="lede">
        How much of a real quality change the VLM judge sees on each skill (known only in the simulation), and how often the platform
        flagged the skill as a blind spot from its human anchor alone. It found {pct(p.blind_recall ?? 0, 0)} of the blind skills;{" "}
        {pct(p.blind_precision ?? 0, 0)} of its flags were right.
      </p>
      <div className="blind">
        <div className="blind-head" aria-hidden="true">
          <span>Skill</span><span>Judge sees (true)</span><span>Flagged blind</span>
        </div>
        {results.skills.map((s) => {
          const sees = results.judge_sensitivity[s] ?? 0;
          const flag = p.blind_flag_rate?.[s] ?? 0;
          const truly = results.truly_blind.includes(s);
          return (
            <div className={`blind-row ${truly ? "truly" : ""}`} key={s}>
              <span className="skill">{skillName(s)}{truly && <span className="tag">blind</span>}</span>
              <span className="bar"><span className="fill sees" style={{ width: `${100 * sees}%` }} /><span className="val">{sees.toFixed(2)}</span></span>
              <span className="bar"><span className="fill flag" style={{ width: `${100 * flag}%` }} /><span className="val">{pct(flag, 0)}</span></span>
            </div>
          );
        })}
      </div>
    </section>
  );
}
