"use client";

import { useState, useEffect } from "react";
import Link from "next/link";
import { Loader2, Plus, Trash2, Database, ChevronDown, ChevronUp, Brain } from "lucide-react";
import clsx from "clsx";

const AGENTS = [
  "Astra", "Breach", "Brimstone", "Chamber", "Clove", "Cypher",
  "Deadlock", "Fade", "Gekko", "Harbor", "Iso", "Jett", "KAY/O",
  "Killjoy", "Neon", "Omen", "Phoenix", "Raze", "Reyna", "Sage",
  "Skye", "Sova", "Tejo", "Viper", "Vyse", "Waylay", "Yoru",
];
const VERDICTS = ["SKILL", "LUCKY", "MISTAKE", "NEUTRAL"];
const SIDES = ["attack", "defense"];
const ECONOMIES = ["eco", "force_buy", "half_buy", "full_buy"];

interface ProAnalysis {
  id: string;
  pro: string;
  agent: string;
  map: string;
  side: string;
  economy?: string;
  situation: string;
  action?: string;
  outcome?: string;
  verdict: string;
  reasoning?: string;
  lesson?: string;
}

const emptyForm = (): Omit<ProAnalysis, "id"> => ({
  pro: "",
  agent: "Jett",
  map: "",
  side: "attack",
  economy: "full_buy",
  situation: "",
  action: "",
  outcome: "",
  verdict: "SKILL",
  reasoning: "",
  lesson: "",
});

const VERDICT_COLORS: Record<string, string> = {
  SKILL: "text-green-400 bg-green-950/30 border-green-800",
  LUCKY: "text-yellow-400 bg-yellow-950/30 border-yellow-800",
  MISTAKE: "text-red-400 bg-red-950/30 border-red-800",
  NEUTRAL: "text-blue-400 bg-blue-950/30 border-blue-800",
};

export default function ProPage() {
  const [count, setCount] = useState<number | null>(null);
  const [analyses, setAnalyses] = useState<ProAnalysis[]>([]);
  const [loading, setLoading] = useState(false);
  const [seeding, setSeeding] = useState(false);
  const [clearing, setClearing] = useState(false);
  const [showForm, setShowForm] = useState(false);
  const [form, setForm] = useState(emptyForm());
  const [submitting, setSubmitting] = useState(false);
  const [filterAgent, setFilterAgent] = useState("");
  const [filterVerdict, setFilterVerdict] = useState("");
  const [message, setMessage] = useState<{ type: "ok" | "err"; text: string } | null>(null);

  useEffect(() => {
    fetchCount();
    fetchAnalyses();
  }, []);

  async function fetchCount() {
    try {
      const res = await fetch("/api/pro/count");
      const json = await res.json();
      setCount(json.count);
    } catch {
      setCount(0);
    }
  }

  async function fetchAnalyses() {
    setLoading(true);
    try {
      const params = new URLSearchParams({ limit: "100" });
      if (filterAgent) params.set("agent", filterAgent);
      if (filterVerdict) params.set("verdict", filterVerdict);
      const res = await fetch(`/api/pro/analyses?${params}`);
      const json = await res.json();
      setAnalyses(json.items ?? []);
    } catch {
      setAnalyses([]);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    fetchAnalyses();
  }, [filterAgent, filterVerdict]);

  async function handleSeed() {
    setSeeding(true);
    setMessage(null);
    try {
      const res = await fetch("/api/pro/seed", { method: "POST" });
      const json = await res.json();
      setMessage({ type: "ok", text: `Seed concluído: ${json.added} adicionadas, ${json.skipped} já existiam.` });
      fetchCount();
      fetchAnalyses();
    } catch (e: any) {
      setMessage({ type: "err", text: `Erro: ${e.message}` });
    } finally {
      setSeeding(false);
    }
  }

  async function handleClear() {
    if (!confirm("Tem certeza? Isso apagará TODAS as análises de pros.")) return;
    setClearing(true);
    setMessage(null);
    try {
      const res = await fetch("/api/pro/clear", { method: "DELETE" });
      const json = await res.json();
      setMessage({ type: "ok", text: `Base limpa: ${json.deleted} entradas removidas.` });
      setCount(0);
      setAnalyses([]);
    } catch (e: any) {
      setMessage({ type: "err", text: `Erro: ${e.message}` });
    } finally {
      setClearing(false);
    }
  }

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setSubmitting(true);
    setMessage(null);
    try {
      const res = await fetch("/api/pro/add", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(form),
      });
      if (!res.ok) {
        const json = await res.json();
        throw new Error(json.detail || "Erro ao adicionar.");
      }
      const json = await res.json();
      setMessage({ type: "ok", text: `Análise adicionada (ID: ${json.id}). Total: ${json.total}` });
      setForm(emptyForm());
      setShowForm(false);
      fetchCount();
      fetchAnalyses();
    } catch (e: any) {
      setMessage({ type: "err", text: e.message });
    } finally {
      setSubmitting(false);
    }
  }

  function field(label: string, key: keyof typeof form, placeholder?: string) {
    return (
      <div>
        <label className="block text-sm text-valorant-muted mb-1">{label}</label>
        <input
          value={form[key] as string}
          onChange={(e) => setForm({ ...form, [key]: e.target.value })}
          placeholder={placeholder}
          className="w-full rounded-md border border-valorant-border bg-valorant-dark px-3 py-2 text-sm outline-none focus:border-valorant-red"
        />
      </div>
    );
  }

  function textarea(label: string, key: keyof typeof form, placeholder?: string) {
    return (
      <div className="md:col-span-2">
        <label className="block text-sm text-valorant-muted mb-1">{label}</label>
        <textarea
          value={form[key] as string}
          onChange={(e) => setForm({ ...form, [key]: e.target.value })}
          placeholder={placeholder}
          rows={3}
          className="w-full rounded-md border border-valorant-border bg-valorant-dark px-3 py-2 text-sm outline-none focus:border-valorant-red resize-none"
        />
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex items-start justify-between">
        <div>
          <h1 className="text-2xl font-bold">Base de Análises de Pros</h1>
          <p className="text-valorant-muted mt-1 text-sm">
            Exemplos de jogadas de profissionais usados como referência pelo motor de coaching.
          </p>
        </div>
        <div className="flex items-center gap-2 text-sm">
          <Database className="h-4 w-4 text-valorant-muted" />
          <span className="text-valorant-muted">{count ?? "..."} entradas</span>
        </div>
      </div>

      {/* Message */}
      {message && (
        <div className={clsx("rounded-md px-4 py-3 text-sm", message.type === "ok" ? "bg-green-950/40 text-green-400 border border-green-800" : "bg-red-950/40 text-red-400 border border-red-800")}>
          {message.text}
        </div>
      )}

      {/* Actions */}
      <div className="flex flex-wrap gap-3">
        <Link
          href="/pro/analyze"
          className="flex items-center gap-2 rounded-md bg-valorant-red px-4 py-2 text-sm font-bold text-white hover:opacity-90"
        >
          <Brain className="h-4 w-4" />
          Analisar VOD de pro (IA)
        </Link>

        <button
          onClick={handleSeed}
          disabled={seeding}
          className="flex items-center gap-2 rounded-md border border-valorant-border px-4 py-2 text-sm hover:border-valorant-red transition-colors disabled:opacity-40"
        >
          {seeding ? <Loader2 className="h-4 w-4 animate-spin" /> : <Database className="h-4 w-4" />}
          Carregar 50 análises pré-construídas
        </button>

        <button
          onClick={() => setShowForm(!showForm)}
          className="flex items-center gap-2 rounded-md border border-valorant-border px-4 py-2 text-sm hover:border-valorant-red transition-colors"
        >
          {showForm ? <ChevronUp className="h-4 w-4" /> : <Plus className="h-4 w-4" />}
          Adicionar análise manualmente
        </button>

        <button
          onClick={handleClear}
          disabled={clearing || count === 0}
          className="flex items-center gap-2 rounded-md border border-red-800 px-4 py-2 text-sm text-red-400 hover:bg-red-950/30 disabled:opacity-40 transition-colors ml-auto"
        >
          {clearing ? <Loader2 className="h-4 w-4 animate-spin" /> : <Trash2 className="h-4 w-4" />}
          Limpar base
        </button>
      </div>

      {/* Add Form */}
      {showForm && (
        <form onSubmit={handleSubmit} className="rounded-xl border border-valorant-border bg-valorant-card p-6 space-y-4">
          <h2 className="font-semibold">Nova análise de pro</h2>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {field("Nome do pro", "pro", "Ex: TenZ")}
            {field("Mapa", "map", "Ex: Ascent")}

            <div>
              <label className="block text-sm text-valorant-muted mb-1">Agente</label>
              <select value={form.agent} onChange={(e) => setForm({ ...form, agent: e.target.value })}
                className="w-full rounded-md border border-valorant-border bg-valorant-dark px-3 py-2 text-sm outline-none focus:border-valorant-red">
                {AGENTS.map((a) => <option key={a}>{a}</option>)}
              </select>
            </div>

            <div>
              <label className="block text-sm text-valorant-muted mb-1">Lado</label>
              <select value={form.side} onChange={(e) => setForm({ ...form, side: e.target.value })}
                className="w-full rounded-md border border-valorant-border bg-valorant-dark px-3 py-2 text-sm outline-none focus:border-valorant-red">
                {SIDES.map((s) => <option key={s}>{s}</option>)}
              </select>
            </div>

            <div>
              <label className="block text-sm text-valorant-muted mb-1">Economia</label>
              <select value={form.economy} onChange={(e) => setForm({ ...form, economy: e.target.value })}
                className="w-full rounded-md border border-valorant-border bg-valorant-dark px-3 py-2 text-sm outline-none focus:border-valorant-red">
                {ECONOMIES.map((ec) => <option key={ec}>{ec}</option>)}
              </select>
            </div>

            <div>
              <label className="block text-sm text-valorant-muted mb-1">Veredito</label>
              <select value={form.verdict} onChange={(e) => setForm({ ...form, verdict: e.target.value })}
                className="w-full rounded-md border border-valorant-border bg-valorant-dark px-3 py-2 text-sm outline-none focus:border-valorant-red">
                {VERDICTS.map((v) => <option key={v}>{v}</option>)}
              </select>
            </div>

            {textarea("Situação", "situation", "Descreva o contexto do round...")}
            {textarea("Ação tomada", "action", "O que o jogador fez...")}
            {textarea("Resultado", "outcome", "O que aconteceu como consequência...")}
            {textarea("Raciocínio", "reasoning", "Por que essa jogada foi SKILL/MISTAKE/etc...")}
            {textarea("Lição (opcional)", "lesson", "O que um jogador pode aprender com isso...")}
          </div>

          <div className="flex gap-3 pt-2">
            <button type="submit" disabled={submitting}
              className="flex items-center gap-2 rounded-md bg-valorant-red px-4 py-2 text-sm font-bold text-white hover:opacity-90 disabled:opacity-40">
              {submitting ? <Loader2 className="h-4 w-4 animate-spin" /> : <Plus className="h-4 w-4" />}
              Adicionar
            </button>
            <button type="button" onClick={() => { setShowForm(false); setForm(emptyForm()); }}
              className="rounded-md border border-valorant-border px-4 py-2 text-sm hover:border-valorant-red transition-colors">
              Cancelar
            </button>
          </div>
        </form>
      )}

      {/* Filters */}
      <div className="flex flex-wrap gap-3 items-center">
        <span className="text-sm text-valorant-muted">Filtrar:</span>
        <select value={filterAgent} onChange={(e) => setFilterAgent(e.target.value)}
          className="rounded-md border border-valorant-border bg-valorant-dark px-3 py-1.5 text-sm outline-none focus:border-valorant-red">
          <option value="">Todos os agentes</option>
          {AGENTS.map((a) => <option key={a}>{a}</option>)}
        </select>
        <select value={filterVerdict} onChange={(e) => setFilterVerdict(e.target.value)}
          className="rounded-md border border-valorant-border bg-valorant-dark px-3 py-1.5 text-sm outline-none focus:border-valorant-red">
          <option value="">Todos os vereditos</option>
          {VERDICTS.map((v) => <option key={v}>{v}</option>)}
        </select>
        {(filterAgent || filterVerdict) && (
          <button onClick={() => { setFilterAgent(""); setFilterVerdict(""); }}
            className="text-sm text-valorant-muted hover:text-valorant-text transition-colors">
            Limpar filtros
          </button>
        )}
      </div>

      {/* Table */}
      {loading ? (
        <div className="flex justify-center py-12">
          <Loader2 className="h-8 w-8 animate-spin text-valorant-red" />
        </div>
      ) : analyses.length === 0 ? (
        <div className="rounded-xl border border-valorant-border bg-valorant-card p-12 text-center text-valorant-muted">
          <Database className="h-12 w-12 mx-auto mb-3 opacity-30" />
          <p className="font-medium">Nenhuma análise encontrada.</p>
          <p className="text-sm mt-1">Carregue as 50 análises pré-construídas ou adicione manualmente.</p>
        </div>
      ) : (
        <div className="space-y-3">
          <p className="text-sm text-valorant-muted">{analyses.length} análises exibidas</p>
          {analyses.map((a) => (
            <div key={a.id} className="rounded-lg border border-valorant-border bg-valorant-card p-4 space-y-2">
              <div className="flex flex-wrap items-center gap-2">
                <span className="font-semibold">{a.pro}</span>
                <span className="text-valorant-muted">·</span>
                <span className="text-sm text-valorant-muted">{a.agent}</span>
                <span className="text-valorant-muted">·</span>
                <span className="text-sm text-valorant-muted">{a.map}</span>
                <span className="text-valorant-muted">·</span>
                <span className="text-xs text-valorant-muted uppercase">{a.side}</span>
                <span className="text-valorant-muted">·</span>
                <span className="text-xs text-valorant-muted">{(a.economy ?? "").replace("_", " ")}</span>
                <span className={clsx("ml-auto text-xs font-bold px-2 py-0.5 rounded border", VERDICT_COLORS[a.verdict] ?? "text-valorant-muted border-valorant-border")}>
                  {a.verdict}
                </span>
              </div>
              <p className="text-sm"><span className="text-valorant-muted">Situação:</span> {a.situation}</p>
              {a.action && <p className="text-sm"><span className="text-valorant-muted">Ação:</span> {a.action}</p>}
              {a.outcome && <p className="text-sm"><span className="text-valorant-muted">Resultado:</span> {a.outcome}</p>}
              {a.reasoning && <p className="text-sm text-valorant-muted italic">{a.reasoning}</p>}
              {a.lesson && <p className="text-sm text-yellow-400/80">Licao: {a.lesson}</p>}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
