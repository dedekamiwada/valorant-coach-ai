import logging
import traceback

from fastapi import FastAPI, Request, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from api.routes.upload import router as upload_router
from api.routes.analysis import router as analysis_router
from api.routes.report import router as report_router
from api.routes.pro import router as pro_router
from api.websocket import manager

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("valorant-coach")

app = FastAPI(
    title="Valorant VOD Analyzer",
    description="Coach de Valorant com IA — análise de VODs, vereditos e relatórios personalizados.",
    version="2.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://localhost:3001"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception):
    """Converte qualquer exceção não tratada em JSON ``{detail: ...}`` com status
    500, em vez de deixar o uvicorn devolver plaintext ``Internal Server Error``.

    Isso faz o frontend conseguir ler a mensagem com ``res.json()`` em vez de
    crashar com ``Unexpected token 'I', "Internal S"...`` no parse. O stack
    trace completo vai pro log do backend para diagnóstico.
    """
    logger.error(
        "Unhandled exception on %s %s:\n%s",
        request.method,
        request.url.path,
        traceback.format_exc(),
    )
    return JSONResponse(
        status_code=500,
        content={
            "detail": f"{type(exc).__name__}: {exc}",
            "path": request.url.path,
        },
    )


app.include_router(upload_router)
app.include_router(analysis_router)
app.include_router(report_router)
app.include_router(pro_router)


@app.websocket("/ws/{analysis_id}")
async def websocket_endpoint(websocket: WebSocket, analysis_id: str):
    await manager.connect(analysis_id, websocket)
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        manager.disconnect(analysis_id)


@app.get("/health")
async def health():
    return {"status": "ok", "version": "2.0.0"}
