"use client";

import { useRef, useState } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import {
  ArrowLeft,
  Brain,
  ChevronDown,
  ChevronUp,
  Loader2,
  Upload,
} from "lucide-react";
import clsx from "clsx";

const AGENTS = [
  "Astra", "Breach", "Brimstone", "Chamber", "Clove", "Cypher",
  "Deadlock", "Fade", "Gekko", "Harbor", "Iso", "Jett", "KAY/O",
  "Killjoy", "Neon", "Omen", "Phoenix", "Raze", "Reyna", "Sage",
  "Skye", "Sova", "Tejo", "Viper", "Vyse", "Waylay", "Yoru",
];

const MAPS = [
  "Ascent", "Bind", "Breeze", "Fracture", "Haven", "Icebox",
  "Lotus", "Pearl", "Split", "Sunset", "Abyss", "Corrode",
];

const REGIONS = ["br", "na", "eu", "ap", "kr", "latam"];

export default function AnalyzeProVodPage() {
  const router = useRouter();
  const fileRef = useRef<HTMLInputElement>(null);

  const [vodId, setVodId] = useState("");
  const [fileName, setFileName] = useState("");
  const [uploading, setUploading] = useState(false);

  const [pro, setPro] = useState("");
  const [agent, setAgent] = useState("Jett");
  const [map, setMap] = useState("Ascent");

  const [showAdvanced, setShowAdvanced] = useState(false);
  const [playerName, setPlayerName] = useState("");
  const [playerTag, setPlayerTag] = useState("");
  const [region, setRegion] = useState("na");
  const [matchId, setMatchId] = useState("");
  const [gameplayRanges, setGameplayRanges] = useState("");

  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function handleFileChange(e: React.ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    if (!file) return;
    setFileName(file.name);
    setUploading(true);
    setError(null);

    const formData = new FormData();
    formData.append("file", file);

    try {
      const res = await fetch("/api/upload/vod", {
        method: "POST",
        body: formData,
      });
      const json = await res.json();
      if (!res.ok) throw new Error(json.detail || "Erro no upload");
      setVodId(json.vod_id);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Erro no upload");
      setFileName("");
    } finally {
      setUploading(false);
    }
  }

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!vodId) {
      setError("Envie o VOD do pro primeiro.");
      return;
    }
    if (!pro.trim()) {
      setError("Informe o nome do pro.");
      return;
    }

    setSubmitting(true);
    setError(null);

    try {
      const res = await fetch("/api/pro/analyze-vod", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          vod_id: vodId,
          pro: pro.trim(),
          agent,
          map,
          player_name: playerName || undefined,
          player_tag: playerTag || undefined,
          region,
          match_id: matchId || undefined,
          gameplay_ranges: gameplayRanges || undefined,
        }),
      });
      const json = await res.json();
      if (!res.ok) {
        throw new Error(json.detail || "Erro ao iniciar análise");
      }
      router.push(`/analysis/${json.analysis_id}?source=pro`);
    } catch (err: unknown) {
      setError(
        err instanceof Error ? err.message : "Erro ao iniciar análise"
      );
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="space-y-6">
      <Link
        href="/pro"
        className="inline-flex items-center gap-2 text-sm text-valorant-muted hover:text-valorant-text transition-colors"
      >
        <ArrowLeft className="h-4 w-4" />
        Voltar para base de pros
      </Link>

      <div className="flex items-start gap-3">
        <div className="rounded-lg bg-valorant-red/10 p-3 text-valorant-red">
          <Brain className="h-6 w-6" />
        </div>
        <div>
          <h1 className="text-2xl font-bold">Analisar VOD de pro</h1>
          <p className="text-valorant-muted mt-1 text-sm">
            Envie o vídeo do pro, informe os metadados e a IA vai analisar e
            armazenar <span className="font-medium">em texto</span> o que ele
            fez de correto — cada jogada de alto nível vira uma entrada na
            base de conhecimento, automaticamente.
          </p>
        </div>
      </div>

      {error && (
        <div className="rounded-md border border-red-800 bg-red-950/40 px-4 py-3 text-sm text-red-400">
          {error}
        </div>
      )}

      <form
        onSubmit={handleSubmit}
        className="rounded-xl border border-valorant-border bg-valorant-card p-6 space-y-5"
      >
        <div
          onClick={() => fileRef.current?.click()}
          className={clsx(
            "flex flex-col items-center justify-center gap-3 rounded-lg border-2 border-dashed p-10 cursor-pointer transition-colors",
            vodId
              ? "border-green-500 bg-green-950/20"
              : "border-valorant-border hover:border-valorant-red"
          )}
        >
          <input
            ref={fileRef}
            type="file"
            accept=".mp4,.mkv,.mov,.avi,.webm"
            className="hidden"
            onChange={handleFileChange}
          />
          {uploading ? (
            <Loader2 className="h-10 w-10 animate-spin text-valorant-red" />
          ) : (
            <Upload
              className={clsx(
                "h-10 w-10",
                vodId ? "text-green-400" : "text-valorant-muted"
              )}
            />
          )}
          <div className="text-center">
            <p className="font-medium">
              {vodId
                ? `Pronto: ${fileName}`
                : uploading
                ? "Enviando..."
                : "Clique para enviar o VOD do pro"}
            </p>
            <p className="text-sm text-valorant-muted">
              MP4, MKV, MOV — máx. 10GB — mín. 1080p
            </p>
          </div>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
          <div className="md:col-span-1">
            <label className="block text-sm text-valorant-muted mb-1">
              Nome do pro
            </label>
            <input
              value={pro}
              onChange={(e) => setPro(e.target.value)}
              placeholder="Ex: TenZ"
              className="w-full rounded-md border border-valorant-border bg-valorant-dark px-3 py-2 text-sm outline-none focus:border-valorant-red"
            />
          </div>
          <div>
            <label className="block text-sm text-valorant-muted mb-1">
              Agente
            </label>
            <select
              value={agent}
              onChange={(e) => setAgent(e.target.value)}
              className="w-full rounded-md border border-valorant-border bg-valorant-dark px-3 py-2 text-sm outline-none focus:border-valorant-red"
            >
              {AGENTS.map((a) => (
                <option key={a}>{a}</option>
              ))}
            </select>
          </div>
          <div>
            <label className="block text-sm text-valorant-muted mb-1">
              Mapa
            </label>
            <select
              value={map}
              onChange={(e) => setMap(e.target.value)}
              className="w-full rounded-md border border-valorant-border bg-valorant-dark px-3 py-2 text-sm outline-none focus:border-valorant-red"
            >
              {MAPS.map((m) => (
                <option key={m}>{m}</option>
              ))}
            </select>
          </div>
        </div>

        <div>
          <label className="block text-sm text-valorant-muted mb-1">
            Trechos de gameplay{" "}
            <span className="text-xs">(opcional — recomendado para VOD do YouTube)</span>
          </label>
          <input
            value={gameplayRanges}
            onChange={(e) => setGameplayRanges(e.target.value)}
            placeholder="Ex: 2:15-28:40, 31:00-55:20"
            className="w-full rounded-md border border-valorant-border bg-valorant-dark px-3 py-2 text-sm outline-none focus:border-valorant-red"
          />
          <p className="text-xs text-valorant-muted mt-1">
            Informe os trechos em que o pro está realmente jogando — a IA vai
            pular intro, comerciais de mentoria, highlights de outros pros e
            talking head do dono do canal. Se deixar em branco, a detecção
            visual automática tenta identificar os trechos (mais lento, ~10min
            extras para VOD de 1h).
          </p>
        </div>

        <div>
          <button
            type="button"
            onClick={() => setShowAdvanced(!showAdvanced)}
            className="flex items-center gap-2 text-sm text-valorant-muted hover:text-valorant-text transition-colors"
          >
            {showAdvanced ? (
              <ChevronUp className="h-4 w-4" />
            ) : (
              <ChevronDown className="h-4 w-4" />
            )}
            Opções avançadas (nick, Match ID, região)
            <span className="text-xs text-valorant-muted ml-1">
              — necessário para enriquecer com dados da API Valorant
            </span>
          </button>

          {showAdvanced && (
            <div className="mt-4 grid grid-cols-1 md:grid-cols-2 gap-4">
              <div>
                <label className="block text-sm text-valorant-muted mb-1">
                  Nome no jogo{" "}
                  <span className="text-xs">(opcional)</span>
                </label>
                <input
                  value={playerName}
                  onChange={(e) => setPlayerName(e.target.value)}
                  placeholder="TenZ"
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
                  placeholder="SEN"
                  className="w-full rounded-md border border-valorant-border bg-valorant-dark px-3 py-2 text-sm outline-none focus:border-valorant-red"
                />
              </div>
              <div>
                <label className="block text-sm text-valorant-muted mb-1">
                  Região
                </label>
                <select
                  value={region}
                  onChange={(e) => setRegion(e.target.value)}
                  className="w-full rounded-md border border-valorant-border bg-valorant-dark px-3 py-2 text-sm outline-none focus:border-valorant-red"
                >
                  {REGIONS.map((r) => (
                    <option key={r}>{r}</option>
                  ))}
                </select>
              </div>
              <div>
                <label className="block text-sm text-valorant-muted mb-1">
                  Match ID{" "}
                  <span className="text-xs">(opcional)</span>
                </label>
                <input
                  value={matchId}
                  onChange={(e) => setMatchId(e.target.value)}
                  placeholder="UUID da partida"
                  className="w-full rounded-md border border-valorant-border bg-valorant-dark px-3 py-2 text-sm outline-none focus:border-valorant-red"
                />
              </div>
            </div>
          )}
        </div>

        <div className="flex items-center justify-end gap-3 pt-2">
          <button
            type="submit"
            disabled={submitting || uploading || !vodId}
            className="inline-flex items-center gap-2 rounded-md bg-valorant-red px-5 py-2 text-sm font-bold text-white hover:opacity-90 disabled:opacity-40"
          >
            {submitting ? (
              <Loader2 className="h-4 w-4 animate-spin" />
            ) : (
              <Brain className="h-4 w-4" />
            )}
            Analisar e adicionar à base de pros
          </button>
        </div>
      </form>
    </div>
  );
}
