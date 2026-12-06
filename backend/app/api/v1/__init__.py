from fastapi import APIRouter, Depends

from app.api.deps import api_rate_limit
from app.api.v1 import ai, jobs, tools

router = APIRouter(prefix="/api/v1", dependencies=[Depends(api_rate_limit)])
router.include_router(tools.router)
router.include_router(jobs.router)
router.include_router(ai.router)
