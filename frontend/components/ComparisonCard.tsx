interface Improvement {
  area: string;
  issue: string;
  pro_comparison: string;
  drill: string;
}

interface Props {
  proName: string;
  improvements: Improvement[];
  strengths: string[];
  coachingSummary: string;
}

export default function ComparisonCard({ proName, improvements, strengths, coachingSummary }: Props) {
  return (
    <div className="space-y-6">
      {/* Resumo de coaching */}
      <div className="rounded-xl border border-valorant-border bg-valorant-card p-5">
        <h3 className="font-bold text-lg mb-3">Resumo do Coaching</h3>
        <p className="text-valorant-muted leading-relaxed">{coachingSummary}</p>
      </div>

      {/* Pontos fortes */}
      {strengths.length > 0 && (
        <div className="rounded-xl border border-green-800 bg-green-950/20 p-5">
          <h3 className="font-bold text-green-400 mb-3">Pontos Fortes</h3>
          <ul className="space-y-1">
            {strengths.map((s, i) => (
              <li key={i} className="flex items-start gap-2 text-sm">
                <span className="text-green-400 mt-0.5">+</span>
                <span>{s}</span>
              </li>
            ))}
          </ul>
        </div>
      )}

      {/* Top melhorias */}
      <div className="space-y-4">
        <h3 className="font-bold text-lg">
          Top {improvements.length} Melhorias — Comparação com{" "}
          <span className="text-valorant-red">{proName}</span>
        </h3>
        {improvements.map((imp, i) => (
          <div key={i} className="rounded-xl border border-valorant-border bg-valorant-card p-5 space-y-3">
            <div className="flex items-center gap-2">
              <span className="flex h-6 w-6 items-center justify-center rounded-full bg-valorant-red text-xs font-bold">
                {i + 1}
              </span>
              <h4 className="font-semibold">{imp.area}</h4>
            </div>

            <div className="space-y-2 text-sm">
              <div className="rounded bg-valorant-dark p-3">
                <p className="text-xs text-valorant-muted mb-1">Problema</p>
                <p>{imp.issue}</p>
              </div>
              <div className="rounded bg-blue-950/30 border border-blue-900 p-3">
                <p className="text-xs text-blue-400 mb-1">O que {proName} faz</p>
                <p className="text-blue-100">{imp.pro_comparison}</p>
              </div>
              <div className="rounded bg-yellow-950/30 border border-yellow-900 p-3">
                <p className="text-xs text-yellow-400 mb-1">Drill prático</p>
                <p className="text-yellow-100">{imp.drill}</p>
              </div>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
