from fastapi import APIRouter, HTTPException, status

from app.api.dependencies.auth import CurrentUser
from app.api.dependencies.database import DbSession
from app.schemas.chat import ChatRequest, ChatResponse
from app.services import chat as chat_service

router = APIRouter(prefix="/chat", tags=["chat"])


@router.post("", response_model=ChatResponse)
async def chat(data: ChatRequest, db: DbSession, current_user: CurrentUser):
    try:
        return await chat_service.chat(db, current_user, data)
    except chat_service.ChatNotConfiguredError as e:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(e)
        )
