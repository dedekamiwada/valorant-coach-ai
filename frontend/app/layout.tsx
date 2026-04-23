import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "Valorant VOD Analyzer",
  description: "Análise de VODs com IA — melhore seu jogo com coaching personalizado.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="pt-BR">
      <body className="min-h-screen bg-valorant-dark text-valorant-text antialiased">
        <nav className="border-b border-valorant-border bg-valorant-darker px-6 py-4">
          <div className="mx-auto flex max-w-6xl items-center justify-between">
            <a href="/" className="flex items-center gap-2">
              <span className="text-xl font-bold text-valorant-red">VAL</span>
              <span className="text-xl font-bold">Coach AI</span>
            </a>
            <div className="flex items-center gap-6">
              <a href="/pro" className="text-sm text-valorant-muted hover:text-valorant-text transition-colors">
                Base de Pros
              </a>
              <span className="text-sm text-valorant-muted">Powered by Groq + Ollama</span>
            </div>
          </div>
        </nav>
        <main className="mx-auto max-w-6xl px-6 py-8">{children}</main>
      </body>
    </html>
  );
}
