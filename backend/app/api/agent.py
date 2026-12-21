from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.responses import StreamingResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload
from app.agent.genie_agent import list_user_agent_sessions, stream_genie_chat
from app.auth.dependencies import get_current_user
from app.database import get_db
from app.models.agent import AgentSession
from app.models.user import User
from app.schemas.agent import AgentChatRequest, AgentSessionOut

router = APIRouter(prefix="/api/agent", tags=["Genie Agent"])
_bearer = HTTPBearer(auto_error=False)


@router.post("/chat/stream")
async def chat_stream(
    payload: AgentChatRequest,
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> StreamingResponse:
    """Stream Genie AI responses and live MCP tool traces over SSE."""
    token = credentials.credentials if credentials else ""

    async def event_generator():
        async for chunk in stream_genie_chat(
            db=db,
            asgi_app=request.app,
            user=current_user,
            token=token,
            message_text=payload.message,
            session_id=payload.session_id,
            user_lat=payload.user_lat,
            user_lng=payload.user_lng,
        ):
            if await request.is_disconnected():
                break
            yield chunk

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.get("/sessions", response_model=list[AgentSessionOut])
def get_agent_sessions(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[AgentSessionOut]:
    """List persistent Genie conversation sessions for the authenticated user."""
    sessions = list_user_agent_sessions(db, user_id=current_user.id)
    return [AgentSessionOut.model_validate(s) for s in sessions]


@router.get("/sessions/{session_id}", response_model=AgentSessionOut)
def get_agent_session(
    session_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> AgentSessionOut:
    """Retrieve a single Genie conversation session owned by the authenticated user."""
    session = db.scalar(
        select(AgentSession)
        .options(joinedload(AgentSession.messages))
        .where(
            AgentSession.id == session_id,
            AgentSession.user_id == current_user.id,
        )
    )
    if session is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Conversation session not found.",
        )
    return AgentSessionOut.model_validate(session)
