from fastapi import APIRouter, Depends

from ..auth import require_user
from ..orchestrator.free_pool import get_combined_usage

router = APIRouter(prefix="/api/usage", tags=["usage"])


@router.get("")
async def usage(user: str = Depends(require_user)):
    return await get_combined_usage()
