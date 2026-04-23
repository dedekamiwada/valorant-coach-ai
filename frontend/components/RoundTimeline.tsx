"use client";

import { useState } from "react";
import VerdictBadge from "./VerdictBadge";
import clsx from "clsx";

interface VerdictData {
  verdict: string;
  confidence: number;
  reasoning: string;
  source: string;
  lesson?: string;
  alternative_action?: string;
}

interface RoundData {
  round_num: number;
  side: string;
  economy_type: string;
  round_won: boolean;
  verdicts: VerdictData[];
}

export default function RoundTimeline({ rounds }: { rounds: RoundData[] }) {
  const [selected, setSelected] = useState<RoundData | null>(null);

  return (
    <div className="space-y-4">
      {/* Mini-mapa de rounds */}
      <div className="flex flex-wrap gap-2">
        {rounds.map((r) => (
          <button
            key={r.round_num}
            onClick={() => setSelected(selected?.round_num === r.round_num ? null : r)}
            className={clsx(
              "flex h-9 w-9 items-center justify-center rounded text-xs font-bold border transition-all",
              r.round_won ? "border-green-600 bg-green-900/40 text-green-400" : "border-red-800 bg-red-900/20 text-red-400",
              selected?.round_num === r.round_num && "ring-2 ring-valorant-red scale-110"
            )}
          >
            {r.round_num}
          </button>
        ))}
      </div>

      {/* Detalhe do round selecionado */}
      {selected && (
        <div className="rounded-xl border border-valorant-border bg-valorant-card p-5 space-y-4">
          <div className="flex items-center justify-between">
            <h3 className="font-bold">
              Round {selected.round_num} —{" "}
              <span className={selected.round_won ? "text-green-400" : "text-red-400"}>
                {selected.round_won ? "Vitória" : "Derrota"}
              </span>
            </h3>
            <div className="flex gap-2 text-xs text-valorant-muted">
              <span className="rounded bg-valorant-dark px-2 py-1">{selected.side.toUpperCase()}</span>
              <span className="rounded bg-valorant-dark px-2 py-1">{selected.economy_type.replace("_", " ").toUpperCase()}</span>
            </div>
          </div>

          <div className="space-y-3">
            {selected.verdicts.length === 0 && (
              <p className="text-sm text-valorant-muted">Nenhuma ação analisada neste round.</p>
            )}
            {selected.verdicts.map((v, i) => (
              <div key={i} className="rounded-lg border border-valorant-border bg-valorant-dark p-3 space-y-2">
                <div className="flex items-center gap-3">
                  <VerdictBadge verdict={v.verdict as any} />
                  <span className="text-xs text-valorant-muted">{Math.round(v.confidence * 100)}% confiança</span>
                  <span className="ml-auto text-xs text-valorant-muted italic">{v.source === "RULE_BASED" ? "regra" : "IA"}</span>
                </div>
                <p className="text-sm">{v.reasoning}</p>
                {v.lesson && (
                  <p className="text-xs text-yellow-400 bg-yellow-950/30 rounded px-2 py-1">
                    Lição: {v.lesson}
                  </p>
                )}
                {v.alternative_action && (
                  <p className="text-xs text-blue-400 bg-blue-950/30 rounded px-2 py-1">
                    Alternativa: {v.alternative_action}
                  </p>
                )}
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
