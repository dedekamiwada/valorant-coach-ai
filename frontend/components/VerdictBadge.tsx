import clsx from "clsx";

type Verdict = "SKILL" | "LUCKY" | "MISTAKE" | "NEUTRAL";

const CONFIG: Record<Verdict, { label: string; className: string }> = {
  SKILL:   { label: "SKILL",   className: "bg-green-900/60 text-green-400 border-green-700" },
  LUCKY:   { label: "LUCKY",   className: "bg-yellow-900/60 text-yellow-400 border-yellow-700" },
  MISTAKE: { label: "MISTAKE", className: "bg-red-900/60 text-red-400 border-red-700" },
  NEUTRAL: { label: "NEUTRAL", className: "bg-slate-800 text-slate-400 border-slate-600" },
};

export default function VerdictBadge({ verdict }: { verdict: Verdict }) {
  const cfg = CONFIG[verdict] ?? CONFIG.NEUTRAL;
  return (
    <span className={clsx("inline-flex rounded border px-2 py-0.5 text-xs font-bold tracking-wider", cfg.className)}>
      {cfg.label}
    </span>
  );
}
