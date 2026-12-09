import { pct } from "../../shared/format";
import type { Results } from "../../shared/types";
import "./verdict.css";

export function Verdict({ results }: { results: Results }) {
  const by = Object.fromEntries(results.designs.map((d) => [d.name, d]));
  const p = by.platform;
  const a = by.arena;
  if (!p || !a) return null;
  const where = results.split === "heldout" ? "held-out" : "dev";
  return (
    <section className="verdict" aria-labelledby="verdict-title">
      <h1 id="verdict-title">
        On {results.comparisons_n} {where} comparisons, the platform made the right ship-or-hold call {pct(p.right.mean, 0)} of the
        time and shipped {p.harmful_ships} harmful {p.harmful_ships === 1 ? "candidate" : "candidates"}. The human arena got{" "}
        {pct(a.right.mean, 0)} right and shipped {a.harmful_ships}.
      </h1>
      <p className="lede">
        Every candidate checkpoint is scored against its true quality on ten image and video skills. The world is simulated, so
        the truth is known; the instruments carry the biases labs report: judges that like beauty and cannot count, voters who
        prefer the prettier image.
      </p>
    </section>
  );
}
