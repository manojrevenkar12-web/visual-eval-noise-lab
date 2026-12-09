import { motion, useReducedMotion } from "motion/react";
import { signed, skillName } from "../../shared/format";
import type { Results, SkillRow } from "../../shared/types";
import { EmptyState } from "../../shared/ui/states";
import { Tip } from "../../shared/ui/Tip";
import "./ledger.css";

const DOMAIN: [number, number] = [-14, 14];
const x = (v: number) => (100 * (Math.min(Math.max(100 * v, DOMAIN[0]), DOMAIN[1]) - DOMAIN[0])) / (DOMAIN[1] - DOMAIN[0]);
const ZERO = x(0);

export function SkillLedger({ results }: { results: Results }) {
  const ex = results.example;
  const reduce = useReducedMotion();
  return (
    <section className="block" aria-labelledby="ledger-title">
      <h2 id="ledger-title">The comparison the arena shipped</h2>
      {!ex ? (
        <EmptyState title="No example in these results">Every hidden regression was held by both the arena and the platform.</EmptyState>
      ) : (
        <>
          <p className="lede">
            A candidate that improved some skills and lost {skillName(ex.hurt)}. Bars are the platform's 90% intervals in quality points;
            the dark tick is the true change, which no eval sees.
          </p>
          <div className="verdicts">
            <div className="verdict-card status-quo">
              <span className="who">Human arena</span>
              <span className="call">Shipped</span>
              <span className="why">{ex.baseline.reason}</span>
            </div>
            <div className="verdict-card platform">
              <span className="who">Platform</span>
              <span className="call">Held</span>
              <span className="why">{ex.proposed.reason}</span>
            </div>
          </div>
          <div className="ledger">
            <div className="ledger-head" aria-hidden="true">
              <span>Skill</span>
              <span className="axis">
                <span style={{ left: `${x(-0.1)}%` }}>−10</span>
                <span style={{ left: `${ZERO}%` }}>0</span>
                <span style={{ left: `${x(0.1)}%` }}>+10</span>
              </span>
              <span className="num">Human ratings</span>
            </div>
            <ul>
              {ex.proposed.skills.map((s, i) => (
                <LedgerRow key={s.skill} s={s} truth={ex.true[s.skill] ?? 0} hurt={s.skill === ex.hurt} index={i} reduce={!!reduce} />
              ))}
            </ul>
          </div>
        </>
      )}
    </section>
  );
}

function LedgerRow({ s, truth, hurt, index, reduce }: { s: SkillRow; truth: number; hurt: boolean; index: number; reduce: boolean }) {
  const left = x(s.lo);
  const right = x(s.hi);
  const origin = right > left ? `${(100 * (ZERO - left)) / (right - left)}% 50%` : "50% 50%";
  return (
    <li>
      <Tip
        className={`ledger-row ${hurt ? "hurt" : ""} ${s.judge_blind ? "judge-blind" : ""}`}
        tip={
          <>
            <strong>{skillName(s.skill)}</strong>
            <div className="tip-row"><span>Platform estimate</span><span>{signed(100 * s.est)} ({signed(100 * s.lo)} to {signed(100 * s.hi)})</span></div>
            <div className="tip-row"><span>True change</span><span>{signed(100 * truth)}</span></div>
            <div className="tip-row"><span>Judge-human agreement</span><span>{s.corr === null ? "—" : s.corr.toFixed(2)}</span></div>
            <div className="tip-row"><span>Prompts judged</span><span>{s.n_prompts}</span></div>
          </>
        }
      >
        <span className="skill">
          {skillName(s.skill)}
          {s.judge_blind && <span className="tag">judge blind</span>}
        </span>
        <span className="track" aria-label={`estimate ${signed(100 * s.est)} points, true ${signed(100 * truth)}`}>
          <span className="zero" style={{ left: `${ZERO}%` }} />
          <motion.span
            className="interval"
            style={{ left: `${left}%`, width: `${Math.max(right - left, 0.5)}%`, transformOrigin: origin }}
            initial={reduce ? false : { scaleX: 0 }}
            animate={{ scaleX: 1 }}
            transition={{ duration: 0.5, delay: Math.min(index * 0.04, 0.4), ease: [0.2, 0, 0, 1] }}
          />
          <span className="est" style={{ left: `${x(s.est)}%` }} />
          <span className="truth" style={{ left: `${x(truth)}%` }} />
        </span>
        <span className="num">{s.n_human}</span>
      </Tip>
    </li>
  );
}
