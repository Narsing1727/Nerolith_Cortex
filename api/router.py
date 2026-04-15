"""
Main FastAPI app and router registration.
Mounts: /session, /agents, /alerts, /report, /ws
"""
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware

from api.endpoints import session, agents, alerts, report
from api.websocket import manager
from config import settings


def create_app() -> FastAPI:
    app = FastAPI(
        title="FLOOD-AI",
        description="Intelligent agent layer for flood simulation",
        version="1.0.0"
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_methods=["*"],
        allow_headers=["*"]
    )

    app.include_router(session.router)
    app.include_router(agents.router)
    app.include_router(alerts.router)
    app.include_router(report.router)

    @app.websocket("/ws")
    async def websocket_endpoint(ws: WebSocket):
        await manager.connect(ws)
        try:
            while True:
                await ws.receive_text()
        except WebSocketDisconnect:
            manager.disconnect(ws)

    @app.get("/health")
    def health():
        return {"status": "ok"}

    return app