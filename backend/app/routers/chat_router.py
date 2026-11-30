"""Component C: interactive consultation panel, scoped to a running job."""
from fastapi import APIRouter, Depends, HTTPException

from ..auth import require_user
from ..db import job_store
from ..models import ChatMessageIn
from ..orchestrator.validator import chat_turn
from ..websocket_manager import ws_manager

router = APIRouter(prefix="/api/chat", tags=["chat"])


@router.post("")
async def chat(body: ChatMessageIn, user: str = Depends(require_user)):
    job = await job_store.get(body.job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Job not found")

    context_label = f"{job.kind.value} job {job.id}"
    history = job.chat_history
    reply = await chat_turn(context_label, history, body.message)

    job.chat_history.append({"role": "user", "content": body.message})
    job.chat_history.append({"role": "assistant", "content": reply})
    await job_store.update(job)

    await ws_manager.emit(job.id, "system", f"[chat] you: {body.message}")
    await ws_manager.emit(job.id, "system", f"[chat] ana: {reply}")

    return {"reply": reply}
