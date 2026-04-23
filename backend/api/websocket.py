import json
from typing import Dict
from fastapi import WebSocket


class ConnectionManager:
    def __init__(self):
        self.active_connections: Dict[str, WebSocket] = {}

    async def connect(self, analysis_id: str, websocket: WebSocket):
        await websocket.accept()
        self.active_connections[analysis_id] = websocket

    def disconnect(self, analysis_id: str):
        self.active_connections.pop(analysis_id, None)

    async def send_progress(self, analysis_id: str, data: dict):
        ws = self.active_connections.get(analysis_id)
        if ws:
            try:
                await ws.send_text(json.dumps(data))
            except Exception:
                self.disconnect(analysis_id)

    async def broadcast_progress(self, analysis_id: str, step: str, progress: float, message: str, extra: dict = None):
        payload = {
            "analysis_id": analysis_id,
            "step": step,
            "progress": round(progress, 2),
            "message": message,
        }
        if extra:
            payload.update(extra)
        await self.send_progress(analysis_id, payload)


manager = ConnectionManager()
