from fastapi import APIRouter, Query, WebSocket, WebSocketDisconnect

from ..auth import decode_session_token
from ..websocket_manager import ws_manager

router = APIRouter()


@router.websocket("/ws/jobs/{job_id}")
async def job_feed(websocket: WebSocket, job_id: str, token: str = Query(default="")):
    # WS can't send custom headers from a browser, so the token is passed
    # as a query param here; it's the same short-lived session JWT used
    # for the REST API, not a separate secret.
    try:
        decode_session_token(token)
    except Exception:
        await websocket.close(code=4401)
        return

    await ws_manager.connect(job_id, websocket)
    try:
        while True:
            await websocket.receive_text()  # ping/keepalive from client, ignored
    except WebSocketDisconnect:
        await ws_manager.disconnect(job_id, websocket)
