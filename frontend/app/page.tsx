"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import VodUploader from "@/components/VodUploader";

export default function HomePage() {
  const router = useRouter();
  const [isLoading, setIsLoading] = useState(false);

  async function handleAnalysisStart(data: {
    vodId: string;
    playerName?: string;
    playerTag?: string;
    agent: string;
    region: string;
    matchId?: string;
  }) {
    setIsLoading(true);
    try {
      const res = await fetch("/api/analysis/start", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          vod_id: data.vodId,
          player_name: data.playerName,
          player_tag: data.playerTag,
          agent: data.agent,
          region: data.region,
          match_id: data.matchId || null,
        }),
      });
      const json = await res.json();
      if (!res.ok) throw new Error(json.detail || "Erro ao iniciar análise");
      router.push(`/analysis/${json.analysis_id}`);
    } catch (err: any) {
      alert(err.message);
    } finally {
      setIsLoading(false);
    }
  }

  return (
    <div className="space-y-8">
      <div className="text-center space-y-3">
        <h1 className="text-4xl font-bold">
          <span className="text-valorant-red">Valorant</span> VOD Analyzer
        </h1>
        <p className="text-valorant-muted text-lg">
          Envie seu VOD e receba análise tática com IA — Skill, Lucky ou Mistake em cada decisão.
        </p>
      </div>

      <VodUploader onAnalysisStart={handleAnalysisStart} isLoading={isLoading} />

      <div className="grid grid-cols-1 md:grid-cols-3 gap-4 mt-8">
        {[
          { title: "Análise por Frame", desc: "Visão computacional analisa cada ação com Ollama llava rodando na sua GPU." },
          { title: "Veredito Híbrido", desc: "Regras determinísticas + Groq llama-3.1-70b para casos complexos." },
          { title: "Comparação com Pros", desc: "Semantic search compara suas decisões com análises de jogadores profissionais." },
        ].map((card) => (
          <div key={card.title} className="rounded-lg border border-valorant-border bg-valorant-card p-5">
            <h3 className="font-semibold text-valorant-red mb-2">{card.title}</h3>
            <p className="text-sm text-valorant-muted">{card.desc}</p>
          </div>
        ))}
      </div>
    </div>
  );
}
