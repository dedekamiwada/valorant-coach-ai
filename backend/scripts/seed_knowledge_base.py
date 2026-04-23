"""
Popula o ChromaDB com as análises de jogadores profissionais.
Uso: python scripts/seed_knowledge_base.py [--clear]
"""
import sys
import os
import argparse

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from config import get_settings
from services.knowledge_base import KnowledgeBase
from data.pro_analyses import PRO_ANALYSES


def seed(clear: bool = False):
    settings = get_settings()
    kb = KnowledgeBase(
        persist_path=settings.chroma_persist_path,
        ollama_host=settings.ollama_host,
    )

    if clear:
        print("Limpando knowledge base existente...")
        # Recria a collection do zero
        kb.chroma.delete_collection("pro_analyses")
        kb.collection = kb.chroma.get_or_create_collection(
            name="pro_analyses",
            metadata={"hnsw:space": "cosine"},
        )
        print("Collection resetada.")

    existing_count = kb.count()
    print(f"Entradas existentes: {existing_count}")

    added = 0
    skipped = 0
    errors = []

    for i, analysis in enumerate(PRO_ANALYSES, 1):
        try:
            # Verifica se já existe (evita duplicatas)
            existing = kb.chroma.get(ids=[analysis["id"]])
            if existing["ids"]:
                print(f"  [{i:02d}/{len(PRO_ANALYSES)}] SKIP — {analysis['id']} já existe")
                skipped += 1
                continue

            kb.add_pro_analysis(analysis)
            print(f"  [{i:02d}/{len(PRO_ANALYSES)}] OK   — {analysis['pro']} ({analysis['agent']}) @ {analysis['map']} [{analysis['verdict']}]")
            added += 1
        except Exception as e:
            print(f"  [{i:02d}/{len(PRO_ANALYSES)}] ERRO — {analysis['id']}: {e}")
            errors.append(analysis["id"])

    print(f"\n{'='*50}")
    print(f"Adicionadas : {added}")
    print(f"Ignoradas   : {skipped}")
    print(f"Erros       : {len(errors)}")
    print(f"Total no DB : {kb.count()}")

    if errors:
        print(f"\nIDs com erro: {errors}")
        return False
    return True


def test_search(kb: KnowledgeBase):
    print("\nTestando busca semântica...")
    queries = [
        {"agent": "Jett", "side": "attack", "situation": "post_plant", "action": "dash reposição"},
        {"agent": "Sova", "side": "attack", "situation": "early", "action": "recon bolt informação"},
        {"agent": "Killjoy", "side": "defense", "situation": "post_plant", "action": "nanoswarm defuse"},
    ]
    for q in queries:
        results = kb.find_similar(**q, n_results=2)
        print(f"\n  Query: {q['agent']} {q['side']} — '{q['action']}'")
        for r in results:
            print(f"    [{r['metadata']['verdict']}] {r['metadata']['pro']} @ {r['metadata']['map']} "
                  f"(sim: {r['similarity']:.2f}) — {r['metadata']['lesson'] or 'N/A'}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Seed ChromaDB knowledge base com análises de pros.")
    parser.add_argument("--clear", action="store_true", help="Limpa o DB antes de inserir.")
    parser.add_argument("--test", action="store_true", help="Testa busca semântica após seed.")
    args = parser.parse_args()

    print("Valorant VOD Analyzer — Seed Knowledge Base")
    print("=" * 50)
    print(f"ChromaDB path : {get_settings().chroma_persist_path}")
    print(f"Ollama host   : {get_settings().ollama_host}")
    print(f"Total de análises a inserir: {len(PRO_ANALYSES)}")
    print("=" * 50)

    success = seed(clear=args.clear)

    if success and args.test:
        settings = get_settings()
        kb = KnowledgeBase(
            persist_path=settings.chroma_persist_path,
            ollama_host=settings.ollama_host,
        )
        test_search(kb)

    sys.exit(0 if success else 1)
