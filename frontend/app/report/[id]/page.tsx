"use client";

import { useParams } from "next/navigation";
import { useEffect, useState } from "react";
import ComparisonCard from "@/components/ComparisonCard";
import VerdictBadge from "@/components/VerdictBadge";
import { Loader2 } from "lucide-react";

const SCORE_LABELS: Record<string, string> = {
  mechanics: "Mecânica",
  decisions: "Decisões",
  economy: "Economia",
  utility: "Utility",
  positioning: "Posicionamento",
};

export default function ReportPage() {
  const { id } = useParams<{ id: string }>();
  const [report, setReport] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    fetch(`/api/report/${id}`)
      .then((r) => {
        if (!r.ok) return r.json().then((e) => Promise.reject(e.detail));
        return r.json();
      })
      .then(setReport)
      .catch(setError)
      .finally(() => setLoading(false));
  }, [id]);

  if (loading) {
    return (
      <div className="flex items-center gap-3 text-valorant-muted">
        <Loader2 className="h-5 w-5 animate-spin" />
        Gerando relatório com IA...
      </div>
    );
  }

  if (error) {
    return <p className="text-red-400">Erro: {error}</p>;
  }

  if (!report) return null;

  const overallPct = Math.round((report.overall_score ?? 0) * 100);

  return (
    <div className="space-y-8">
      {/* Header */}
      <div className="rounded-xl border border-valorant-border bg-valorant-card p-6">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div>
            <h1 className="text-2xl font-bold">Relatório de Coaching</h1>
            <p className="text-valorant-muted mt-1">
              {report.player_name} · {report.agent} · {report.map} · {report.rounds_analyzed} rounds
            </p>
          </div>
          <div className="text-center">
            <div className="text-4xl font-bold text-valorant-red">{overallPct}</div>
            <div className="text-xs text-valorant-muted">Score Geral</div>
          </div>
        </div>
      </div>

      {/* Scores por categoria */}
      {report.scores_by_category && (
        <div className="rounded-xl border border-valorant-border bg-valorant-card p-6">
          <h2 className="font-bold mb-4">Performance por Categoria</h2>
          <div className="space-y-3">
            {Object.entries(report.scores_by_category).map(([key, val]) => {
              const pct = Math.round((val as number) * 100);
              return (
                <div key={key} className="space-y-1">
                  <div className="flex justify-between text-sm">
                    <span>{SCORE_LABELS[key] ?? key}</span>
                    <span className="text-valorant-red font-bold">{pct}</span>
                  </div>
                  <div className="h-1.5 rounded-full bg-valorant-border">
                    <div
                      className="h-full rounded-full bg-valorant-red transition-all"
                      style={{ width: `${pct}%` }}
                    />
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      )}

      {/* Comparação e melhorias */}
      <ComparisonCard
        proName={report.pro_name ?? "Pro"}
        improvements={report.top_improvements ?? []}
        strengths={report.top_strengths ?? []}
        coachingSummary={report.coaching_summary ?? ""}
      />
    </div>
  );
}
