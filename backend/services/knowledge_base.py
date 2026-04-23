import ollama
import chromadb
from typing import List


class KnowledgeBase:
    def __init__(self, persist_path: str, ollama_host: str = "http://localhost:11434"):
        self.ollama = ollama.Client(host=ollama_host)
        self.chroma = chromadb.PersistentClient(path=persist_path)
        self.collection = self.chroma.get_or_create_collection(
            name="pro_analyses",
            metadata={"hnsw:space": "cosine"},
        )

    def _embed(self, text: str) -> List[float]:
        response = self.ollama.embed(
            model="nomic-embed-text",
            input=text,
        )
        return response.embeddings[0]

    def add_pro_analysis(self, analysis: dict):
        doc_text = (
            f"{analysis['pro']} ({analysis['agent']}, {analysis['economy']}, "
            f"{analysis['side']}) em situação {analysis['situation']} no {analysis['map']}. "
            f"Ação: {analysis['action']}. Resultado: {analysis['outcome']}. "
            f"Veredito: {analysis['verdict']}. Raciocínio: {analysis['reasoning']}"
        )
        self.collection.add(
            ids=[analysis["id"]],
            embeddings=[self._embed(doc_text)],
            documents=[doc_text],
            metadatas=[{
                "pro": analysis["pro"],
                "agent": analysis["agent"],
                "map": analysis["map"],
                "side": analysis["side"],
                "economy": analysis.get("economy", ""),
                "situation": analysis["situation"],
                "action": analysis.get("action", ""),
                "outcome": analysis.get("outcome", ""),
                "verdict": analysis["verdict"],
                "reasoning": analysis.get("reasoning", ""),
                "lesson": analysis.get("lesson") or "",
            }],
        )

    def find_similar(
        self,
        agent: str,
        side: str,
        situation: str,
        action: str,
        n_results: int = 3,
    ) -> List[dict]:
        query = f"{agent} {side} {situation} {action}"
        try:
            results = self.collection.query(
                query_embeddings=[self._embed(query)],
                n_results=min(n_results, self.collection.count()),
                where={"agent": agent},
            )
        except Exception:
            results = self.collection.query(
                query_embeddings=[self._embed(query)],
                n_results=min(n_results, self.collection.count()),
            )

        return [
            {
                "document": results["documents"][0][i],
                "metadata": results["metadatas"][0][i],
                "similarity": 1 - results["distances"][0][i],
            }
            for i in range(len(results["ids"][0]))
        ]

    def count(self) -> int:
        return self.collection.count()
