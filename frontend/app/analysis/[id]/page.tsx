"use client";

import { useParams, useRouter } from "next/navigation";
import { useCallback, useEffect, useState } from "react";
import ProgressTracker from "@/components/ProgressTracker";
import RoundTimeline from "@/components/RoundTimeline";

export default function AnalysisPage() {
  const { id } = useParams<{ id: string }>();
  const router = useRouter();
  const [analysis, setAnalysis] = useState<any>(null);
  const [showTimeline, setShowTimeline] = useState(false);

  const fetchAnalysis = useCallback(async () => {
    const res = await fetch(`/api/analysis/${id}`);
    if (res.ok) {
      const data = await res.json();
      setAnalysis(data);
      setShowTimeline(data.analysis_status === "completed");
    }
  }, [id]);

  useEffect(() => {
    fetchAnalysis();
  }, [fetchAnalysis]);

  function handleComplete() {
    fetchAnalysis();
    setShowTimeline(true);
  }

  if (!analysis) {
    return <p className="text-valorant-muted">Carregando...</p>;
  }

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold">Análise em Progresso</h1>
          <p className="text-valorant-muted text-sm mt-1">
            {analysis.player_name} · {analysis.agent} · {analysis.map_name}
          </p>
        </div>
        {showTimeline && (
          <button
            onClick={() => router.push(`/report/${id}`)}
            className="rounded-md bg-valorant-red px-4 py-2 font-bold text-sm hover:opacity-90"
          >
            Ver Relatório
          </button>
        )}
      </div>

      {!showTimeline && (
        <ProgressTracker analysisId={id} onComplete={handleComplete} />
      )}

      {showTimeline && analysis.rounds?.length > 0 && (
        <div className="space-y-4">
          <h2 className="text-xl font-bold">Timeline de Rounds</h2>
          <RoundTimeline rounds={analysis.rounds} />
        </div>
      )}
    </div>
  );
}
