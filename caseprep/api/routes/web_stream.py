"""Website-only CasePrep v1.1 packet SSE route.

Additive: legacy /case-prep (iOS) and /case-prep/v2 never dispatch here.
"""

from __future__ import annotations

from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse

from caseprep.config import CasePrepConfig
from caseprep.engines.v1_1_web_stream import stream_caseprep_packet
from caseprep.engines.v1_2_web_stream import stream_caseprep_packet_v1_2
from caseprep.engines.v1_3_web_stream import stream_caseprep_packet_v1_3
from caseprep.schemas import CasePrepRequest

router = APIRouter()


def _stream_response(stream) -> StreamingResponse:
    return StreamingResponse(
        stream,
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.post("/case-prep/web/v1.1/stream")
async def case_prep_web_v1_1_stream(request: CasePrepRequest) -> StreamingResponse:
    cfg = CasePrepConfig.from_env()
    if not cfg.enable_web_v1_1_stream:
        raise HTTPException(status_code=404, detail="CasePrep web v1.1 stream is not enabled.")

    from main import OPENAI_CLIENT  # module-level singleton set at startup

    return _stream_response(
        stream_caseprep_packet(
            (request.prompt or "").strip(),
            openai_client=OPENAI_CLIENT,
            config=cfg,
        )
    )


@router.post("/case-prep/web/v1.2/stream")
async def case_prep_web_v1_2_stream(request: CasePrepRequest) -> StreamingResponse:
    cfg = CasePrepConfig.from_env()
    if not cfg.enable_web_v1_2_stream:
        raise HTTPException(status_code=404, detail="CasePrep web v1.2 is not enabled.")
    from main import OPENAI_CLIENT
    return _stream_response(
        stream_caseprep_packet_v1_2(
            (request.prompt or "").strip(), openai_client=OPENAI_CLIENT, config=cfg
        )
    )


@router.post("/case-prep/web/v1.3/stream")
async def case_prep_web_v1_3_stream(request: CasePrepRequest) -> StreamingResponse:
    cfg = CasePrepConfig.from_env()
    if not cfg.enable_web_v1_3_stream:
        raise HTTPException(status_code=404, detail="CasePrep web v1.3 is not enabled.")
    from main import OPENAI_CLIENT
    return _stream_response(
        stream_caseprep_packet_v1_3(
            (request.prompt or "").strip(), openai_client=OPENAI_CLIENT, config=cfg
        )
    )


@router.get("/case-prep/ondemand/builds")
async def ondemand_builds() -> dict:
    """On-demand briefs built so far (served or held back by review), for the reviewer queue."""
    from caseprep.services import ondemand_briefs

    return {"enabled": ondemand_briefs.enabled(), "spent_today_usd": round(ondemand_briefs.spent_today(), 4),
            "daily_cap_usd": ondemand_briefs.daily_cap(), "builds": ondemand_briefs.list_builds()}


@router.get("/case-prep/ondemand/builds/{slug}")
async def ondemand_build(slug: str) -> dict:
    """The full built brief (served or not), to promote into data/caseprep/briefs after review."""
    from caseprep.services import ondemand_briefs

    data = ondemand_briefs.load_build(slug)
    if not data:
        raise HTTPException(status_code=404, detail="No on-demand build with that slug.")
    return data
