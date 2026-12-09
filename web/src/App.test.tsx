import { fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { App } from "./App";
import type { Design, Results } from "./shared/types";

const iv = (m: number) => ({ mean: m, lo: m - 0.03, hi: m + 0.03 });
const design = (name: string, label: string, right: number, harm: number): Design => ({
  name, label, right: iv(right), harmful_ships: harm, harmful_per_100: iv(harm / 7), missed_wins: 10, other_wrong: 2, shipped: 100,
  cost_eur: 400, human_ratings: name === "platform" ? 1400 : 0, by_kind: {},
  ...(name === "platform" ? { coverage: 0.89, blind_flag_rate: { counting: 0.9, aesthetics: 0.01 }, blind_precision: 0.86, blind_recall: 0.9 } : {}),
});

const results: Results = {
  split: "heldout", comparisons_n: 720, skills: ["counting", "aesthetics"], truly_blind: ["counting"],
  judge_sensitivity: { counting: 0.2, aesthetics: 0.9 },
  designs: [design("platform", "Platform", 0.88, 4), design("arena", "Human arena win rate (status quo)", 0.5, 218), design("oracle", "Oracle", 1, 0)],
  comparisons: {},
  example: {
    kind: "hidden_regression", hurt: "counting", true_gain: 0.002, true: { counting: -0.09, aesthetics: 0.04 },
    baseline: { reason: "candidate preferred in 53.1% of 1600 votes" },
    proposed: {
      reason: "regression on counting", blind: ["counting"],
      skills: [
        { skill: "counting", est: -0.08, lo: -0.11, hi: -0.05, n_human: 90, n_prompts: 240, corr: 0.1, judge_blind: true, scale: "human" },
        { skill: "aesthetics", est: 0.04, lo: 0.02, hi: 0.06, n_human: 40, n_prompts: 450, corr: 0.7, judge_blind: false, scale: "human" },
      ],
    },
  },
  monitor: { runs: 180, evals_per_run: 40, designs: [
    { name: "platform", label: "Platform: humans where the judge is blind", regressions: 82, detected: 67, blind_regressions: 27, blind_detected: 16, median_delay: 3, false_down_per_100: 0.7, emergences: 65, emergence_detected: 47, cost_per_eval: 81 },
  ] },
  trace: {
    regression: { skill: "counting", onset: 12, delay: 3 }, lag: 4,
    designs: {
      platform: { alarms: [{ eval: 15, skill: "counting", direction: "down", source: "human" }], trace: [{ eval: 4, counting: 0.2 }, { eval: 15, counting: -3 }], blind: ["counting"] },
      skill_cusum_judge: { alarms: [], trace: [{ eval: 4, counting: 0.1 }, { eval: 15, counting: -0.4 }], blind: [] },
    },
  },
};

function serve(files: Record<string, unknown>) {
  vi.stubGlobal("fetch", vi.fn(async (url: string) => {
    const name = url.split("/").pop() as string;
    if (!(name in files)) return new Response("", { status: 404 });
    return new Response(JSON.stringify(files[name]), { status: 200 });
  }));
}

afterEach(() => vi.unstubAllGlobals());

describe("dashboard", () => {
  it("shows the verdict, the designs, the shipped regression and the run monitor", async () => {
    serve({ "heldout.json": results, "claims-heldout.json": [] });
    render(<App />);
    expect(await screen.findByText(/right ship-or-hold call 88%/)).toBeInTheDocument();
    expect(screen.getByText("Shipped")).toBeInTheDocument();
    expect(screen.getByText("Held")).toBeInTheDocument();
    expect(screen.getAllByText("judge blind").length).toBeGreaterThan(0);
    expect(screen.getByText("67/82")).toBeInTheDocument();
    expect(screen.getByRole("img", { name: /Standardised change in counting/ })).toBeInTheDocument();
  });

  it("explains a missing held-out run and an unreadable file", async () => {
    serve({});
    render(<App />);
    expect(await screen.findByText(/held-out split has not been run yet/)).toBeInTheDocument();
    vi.stubGlobal("fetch", vi.fn(async () => new Response("", { status: 500 })));
    fireEvent.click(screen.getByRole("tab", { name: "Dev split" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("500");
  });

  it("says so when no example was found", async () => {
    serve({ "heldout.json": { ...results, example: null } });
    render(<App />);
    expect(await screen.findByText(/No example in these results/)).toBeInTheDocument();
  });
});
