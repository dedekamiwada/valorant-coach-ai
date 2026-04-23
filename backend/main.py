from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware

from api.routes.upload import router as upload_router
from api.routes.analysis import router as analysis_router
from api.routes.report import router as report_router
from api.routes.pro import router as pro_router
from api.websocket import manager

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
