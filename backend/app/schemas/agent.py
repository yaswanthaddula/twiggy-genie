from datetime import datetime
from pydantic import BaseModel, ConfigDict, Field


class AgentChatRequest(BaseModel):
    """Payload for POST /api/agent/chat/stream."""

    message: str = Field(..., min_length=1, max_length=2000)
    session_id: str | None = Field(default=None, max_length=64)
    user_lat: float | None = None
    user_lng: float | None = None


class AgentMessageOut(BaseModel):
    """Serialized message in a Genie conversation."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    session_id: str
    role: str
    content: str
    tool_traces: list[dict]
    created_at: datetime


class AgentSessionOut(BaseModel):
    """Serialized Genie conversation session."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    title: str
    current_restaurant_id: str | None
    pending_confirmation_id: str | None
    pending_confirmation_total: int | None
    high_value_acknowledged: bool
    created_at: datetime
    updated_at: datetime
    messages: list[AgentMessageOut] = Field(default_factory=list)
