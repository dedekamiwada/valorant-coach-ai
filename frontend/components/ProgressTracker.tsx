"use client";

import { useEffect, useState } from "react";
import { Loader2, CheckCircle2, XCircle } from "lucide-react";

interface ProgressEvent {
  step: string;
  progress: number;
  message: string;
  current_round?: number;
}

const STEP_LABELS: Record<string, string> = {
  ingestion: "Carregando VOD",
  api_fetch: "Buscando dados da partida",
  frame_analysis: "Analisando frames",
  completed: "Concluído",
  error: "Erro",
};

interface Props {
  analysisId: string;
  onComplete: () => void;
}

export default function ProgressTracker({ analysisId, onComplete }: Props) {
  const [events, setEvents] = useState<ProgressEvent[]>([]);
  const [current, setCurrent] = useState<ProgressEvent | null>(null);
  const [done, setDone] = useState(false);
  const [error, setError] = useState(false);

  useEffect(() => {
    const wsUrl = `ws://localhost:8000/ws/${analysisId}`;
    const ws = new WebSocket(wsUrl);

    ws.onmessage = (e) => {
      const data: ProgressEvent = JSON.parse(e.data);
      setCurrent(data);
      setEvents((prev) => [...prev.slice(-20), data]);

      if (data.step === "completed") {
        setDone(true);
        ws.close();
        setTimeout(onComplete, 1500);
      }
      if (data.step === "error") {
        setError(true);
        ws.close();
      }
    };

    ws.onerror = () => setError(true);

    return () => ws.close();
  }, [analysisId, onComplete]);

  const progressPct = Math.round((current?.progress ?? 0) * 100);

  return (
    <div className="space-y-5">
      {/* Barra de progresso */}
      <div className="rounded-xl border border-valorant-border bg-valorant-card p-6 space-y-4">
        <div className="flex items-center justify-between">
          <span className="font-semibold">
            {done ? "Análise concluída!" : error ? "Erro na análise" : "Analisando VOD..."}
          </span>
          <span className="text-valorant-red font-bold">{progressPct}%</span>
        </div>

        <div className="h-2 rounded-full bg-valorant-border overflow-hidden">
          <div
            className="h-full bg-valorant-red transition-all duration-500"
            style={{ width: `${progressPct}%` }}
          />
        </div>

        {current && (
          <div className="flex items-center gap-2 text-sm text-valorant-muted">
            {done ? (
              <CheckCircle2 className="h-4 w-4 text-green-400" />
            ) : error ? (
              <XCircle className="h-4 w-4 text-red-400" />
            ) : (
              <Loader2 className="h-4 w-4 animate-spin text-valorant-red" />
            )}
            <span>{current.message}</span>
            {current.current_round && (
              <span className="ml-auto text-xs">Round {current.current_round}</span>
            )}
          </div>
        )}
      </div>

      {/* Log de eventos */}
      <div className="rounded-xl border border-valorant-border bg-valorant-card p-4 space-y-1 max-h-48 overflow-y-auto font-mono text-xs">
        {events.map((ev, i) => (
          <div key={i} className="flex gap-3 text-valorant-muted">
            <span className="text-valorant-red shrink-0">[{STEP_LABELS[ev.step] ?? ev.step}]</span>
            <span>{ev.message}</span>
          </div>
        ))}
        {events.length === 0 && (
          <p className="text-valorant-muted">Aguardando conexão WebSocket...</p>
        )}
      </div>
    </div>
  );
}
