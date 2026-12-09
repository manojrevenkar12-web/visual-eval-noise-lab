export type Interval = { mean: number; lo: number; hi: number };

export type Design = {
  name: string;
  label: string;
  right: Interval;
  harmful_ships: number;
  harmful_per_100: Interval;
  missed_wins: number;
  other_wrong: number;
  shipped: number;
  cost_eur: number;
  human_ratings: number;
  by_kind: Record<string, number>;
  coverage?: number;
  blind_flag_rate?: Record<string, number>;
  blind_precision?: number;
  blind_recall?: number;
};

export type SkillRow = {
  skill: string;
  est: number;
  lo: number;
  hi: number;
  n_human: number;
  n_prompts: number;
  corr: number | null;
  judge_blind: boolean;
  scale: string;
};

export type Example = {
  kind: string;
  hurt: string;
  true_gain: number;
  true: Record<string, number>;
  baseline: { reason: string };
  proposed: { reason: string; skills: SkillRow[]; blind: string[] };
};

export type MonitorDesign = {
  name: string;
  label: string;
  regressions: number;
  detected: number;
  blind_regressions: number;
  blind_detected: number;
  median_delay: number | null;
  false_down_per_100: number;
  emergences: number;
  emergence_detected: number;
  cost_per_eval: number;
};

export type Alarm = { eval: number; skill: string; direction: "down" | "up"; source: string };

export type Trace = {
  regression: { skill: string; onset: number; delay: number | null };
  lag: number;
  designs: Record<string, { alarms: Alarm[]; trace: Record<string, number>[]; blind: string[] }>;
};

export type Results = {
  split: "dev" | "heldout";
  comparisons_n: number;
  skills: string[];
  truly_blind: string[];
  judge_sensitivity: Record<string, number>;
  designs: Design[];
  comparisons: Record<string, { right: Interval }>;
  example: Example | null;
  monitor: { designs: MonitorDesign[]; runs: number; evals_per_run: number };
  trace: Trace | null;
};

export type Claim = { id: string; text: string; check: string; holds: boolean; lhs: number; rhs: number };
