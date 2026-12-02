from google import genai
from google.genai import types
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.user import User
from app.schemas.chat import ChatRequest, ChatResponse, ChatSource
from app.services import document_chunk as document_chunk_service

SYSTEM_INSTRUCTION = """You are a document Q&A assistant.

Answer ONLY using the provided document context excerpts.
If the context is missing, empty, or insufficient to answer, say you do not know based on the documents.
Do not use outside knowledge. Do not invent facts. Do not speculate beyond the context.
Keep answers concise and grounded in the excerpts."""


class ChatNotConfiguredError(Exception):
    pass


def _build_context(matches: list[document_chunk_service.ChunkMatch]) -> str:
    if not matches:
        return "(no matching document excerpts)"
    parts: list[str] = []
    for index, match in enumerate(matches, start=1):
        parts.append(
            f"[excerpt {index} | document_id={match.chunk.document_id} | "
            f"chunk_index={match.chunk.chunk_index}]\n{match.chunk.content}"
        )
    return "\n\n".join(parts)


async def chat(db: AsyncSession, user: User, data: ChatRequest) -> ChatResponse:
    if settings.gemini_api_key is None:
        raise ChatNotConfiguredError("GEMINI_API_KEY is not configured")

    matches = await document_chunk_service.search_chunks(
        db,
        user,
        data.message,
        limit=data.limit,
        document_id=data.document_id,
    )
    sources = [
        ChatSource(
            document_id=match.chunk.document_id,
            chunk_index=match.chunk.chunk_index,
            content=match.chunk.content,
            distance=match.distance,
        )
        for match in matches
    ]

    if not matches:
        return ChatResponse(
            answer="I don't know based on the documents — no relevant excerpts were found.",
            sources=sources,
        )

    prompt = (
        f"Document context:\n{_build_context(matches)}\n\n"
        f"User question:\n{data.message}"
    )
    client = genai.Client(api_key=settings.gemini_api_key.get_secret_value())
    response = await client.aio.models.generate_content(
        model=settings.gemini_model,
        contents=prompt,
        config=types.GenerateContentConfig(
            system_instruction=SYSTEM_INSTRUCTION,
            temperature=0.2,
        ),
    )
    answer = (response.text or "").strip() or (
        "I don't know based on the documents — the model returned an empty answer."
    )
    return ChatResponse(answer=answer, sources=sources)
