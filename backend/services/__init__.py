# Lazy imports — evita carregar dependências opcionais (ollama, chromadb, ffmpeg)
# desnecessariamente em contextos onde apenas alguns services são usados.
def __getattr__(name):
    import importlib
    _map = {
        "LLMClient":        ".llm_client",
        "VisionAnalyzer":   ".vision_analyzer",
        "FrameExtractor":   ".frame_extractor",
        "ValorantAPI":      ".valorant_api",
        "KnowledgeBase":    ".knowledge_base",
        "VerdictEngine":    ".verdict_engine",
        "ReportGenerator":  ".report_generator",
        "VodIngestion":     ".vod_ingestion",
    }
    if name in _map:
        module = importlib.import_module(_map[name], package=__name__)
        return getattr(module, name)
    raise AttributeError(f"module 'services' has no attribute {name!r}")
