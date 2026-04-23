"use client";

import { useState, useRef } from "react";
import { Upload, Loader2, ChevronDown, ChevronUp } from "lucide-react";
import clsx from "clsx";

// Todos os agentes em ordem alfabética — atualizado para Valorant 2025
const AGENTS = [
  "Astra", "Breach", "Brimstone", "Chamber", "Clove", "Cypher",
  "Deadlock", "Fade", "Gekko", "Harbor", "Iso", "Jett", "KAY/O",
  "Killjoy", "Neon", "Omen", "Phoenix", "Raze", "Reyna", "Sage",
  "Skye", "Sova", "Tejo", "Viper", "Vyse", "Waylay", "Yoru",
];

const REGIONS = ["br", "na", "eu", "ap", "kr", "latam"];

interface Props {
  onAnalysisStart: (data: {
    vodId: string;
    agent: string;
    playerName?: string;
    playerTag?: string;
    region: string;
    matchId?: string;
  }) => void;
  isLoading: boolean;
}

export default function VodUploader({ onAnalysisStart, isLoading }: Props) {
  const [vodId, setVodId] = useState("");
  const [uploading, setUploading] = useState(false);
  const [fileName, setFileName] = useState("");
  const [agent, setAgent] = useState("Jett");
  const [region, setRegion] = useState("br");
  const [showAdvanced, setShowAdvanced] = useState(false);
  const [playerName, setPlayerName] = useState("");
  const [playerTag, setPlayerTag] = useState("");
  const [matchId, setMatchId] = useState("");
  const fileRef = useRef<HTMLInputElement>(null);

  async function handleFileChange(e: React.ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    if (!file) return;
    setFileName(file.name);
    setUploading(true);

    const formData = new FormData();
    formData.append("file", file);

    try {
      const res = await fetch("/api/upload/vod", { method: "POST", body: formData });
      const json = await res.json();
      if (!res.ok) throw new Error(json.detail || "Erro no upload");
      setVodId(json.vod_id);
    } catch (err: any) {
      alert(err.message);
      setFileName("");
    } finally {
      setUploading(false);
    }
  }

  function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!vodId) return alert("Envie um VOD primeiro.");
    onAnalysisStart({
      vodId,
      agent,
      region,
      playerName: playerName || undefined,
      playerTag: playerTag || undefined,
      matchId: matchId || undefined,
    });
  }

  return (
    <form onSubmit={handleSubmit} className="rounded-xl border border-valorant-border bg-valorant-card p-6 space-y-5">
      {/* Upload */}
      <div
        onClick={() => fileRef.current?.click()}
        className={clsx(
          "flex flex-col items-center justify-center gap-3 rounded-lg border-2 border-dashed p-10 cursor-pointer transition-colors",
          vodId ? "border-green-500 bg-green-950/20" : "border-valorant-border hover:border-valorant-red"
        )}
      >
        <input ref={fileRef} type="file" accept=".mp4,.mkv,.mov,.avi,.webm" className="hidden" onChange={handleFileChange} />
        {uploading ? (
          <Loader2 className="h-10 w-10 animate-spin text-valorant-red" />
        ) : (
          <Upload className={clsx("h-10 w-10", vodId ? "text-green-400" : "text-valorant-muted")} />
        )}
        <div className="text-center">
          <p className="font-medium">
            {vodId ? `Pronto: ${fileName}` : uploading ? "Enviando..." : "Clique para enviar o VOD"}
          </p>
          <p className="text-sm text-valorant-muted">MP4, MKV, MOV — máx. 10GB — mín. 1080p</p>
        </div>
      </div>

      {/* Agente (obrigatório) */}
      <div>
        <label className="block text-sm text-valorant-muted mb-1">Agente jogado</label>
        <select
          value={agent}
          onChange={(e) => setAgent(e.target.value)}
          className="w-full rounded-md border border-valorant-border bg-valorant-dark px-3 py-2 text-sm outline-none focus:border-valorant-red"
        >
          {AGENTS.map((a) => <option key={a}>{a}</option>)}
        </select>
      </div>

      {/* Opções avançadas (opcionais) */}
      <div>
        <button
          type="button"
          onClick={() => setShowAdvanced(!showAdvanced)}
          className="flex items-center gap-2 text-sm text-valorant-muted hover:text-valorant-text transition-colors"
        >
          {showAdvanced ? <ChevronUp className="h-4 w-4" /> : <ChevronDown className="h-4 w-4" />}
          Opções avançadas (nick, Match ID, região)
          <span className="text-xs text-valorant-muted ml-1">— necessário para usar o Valorant Tracker</span>
        </button>

        {showAdvanced && (
          <div className="mt-4 grid grid-cols-1 md:grid-cols-2 gap-4">
            <div>
              <label className="block text-sm text-valorant-muted mb-1">
                Nome do jogador <span className="text-xs">(opcional)</span>
              </label>
              <input
                value={playerName}
                onChange={(e) => setPlayerName(e.target.value)}
                placeholder="SeuNome"
                className="w-full rounded-md border border-valorant-border bg-valorant-dark px-3 py-2 text-sm outline-none focus:border-valorant-red"
              />
            </div>
            <div>
              <label className="block text-sm text-valorant-muted mb-1">
                Tag <span className="text-xs">(opcional)</span>
              </label>
              <input
                value={playerTag}
                onChange={(e) => setPlayerTag(e.target.value)}
                placeholder="BR1"
                className="w-full rounded-md border border-valorant-border bg-valorant-dark px-3 py-2 text-sm outline-none focus:border-valorant-red"
              />
            </div>
            <div>
              <label className="block text-sm text-valorant-muted mb-1">Região</label>
              <select
                value={region}
                onChange={(e) => setRegion(e.target.value)}
                className="w-full rounded-md border border-valorant-border bg-valorant-dark px-3 py-2 text-sm outline-none focus:border-valorant-red"
              >
                {REGIONS.map((r) => <option key={r} value={r}>{r.toUpperCase()}</option>)}
              </select>
            </div>
            <div>
              <label className="block text-sm text-valorant-muted mb-1">
                Match ID <span className="text-xs">(opcional — melhora a análise de economia)</span>
              </label>
              <input
                value={matchId}
                onChange={(e) => setMatchId(e.target.value)}
                placeholder="Ex: 1a2b3c4d-..."
                className="w-full rounded-md border border-valorant-border bg-valorant-dark px-3 py-2 text-sm outline-none focus:border-valorant-red"
              />
            </div>
          </div>
        )}
      </div>

      <button
        type="submit"
        disabled={!vodId || isLoading || uploading}
        className="w-full rounded-md bg-valorant-red py-3 font-bold text-white transition-opacity hover:opacity-90 disabled:opacity-40 disabled:cursor-not-allowed"
      >
        {isLoading ? "Iniciando análise..." : "Analisar VOD"}
      </button>
    </form>
  );
}
