from typing import Iterable

from sqlalchemy.orm import Session

from app.llm.caller import LLMCallError, call_llm_text
from app.rag.service import upsert_chat_memory


COMPACT_THRESHOLD = 10_000


def compact_text(db: Session, transcript: str) -> str:
    if len(transcript) <= 2_500:
        return transcript
    prompt = f"""Compacte esta conversa em uma memoria operacional para busca vetorial.
Preserve decisoes, preferencias, contexto da empresa, nomes, problemas, tarefas e proximos passos.
Responda em portugues com no maximo 2500 caracteres.

Conversa:
{transcript[-14000:]}"""
    try:
        content, _ = call_llm_text(db, prompt)
        return content[:3000]
    except LLMCallError:
        return transcript[-3000:]


def maybe_store_chat_memory(
    db: Session,
    *,
    namespace: str,
    messages: Iterable[tuple[str, str]],
    metadata: dict,
) -> None:
    transcript = "\n".join(f"{role}: {content}" for role, content in messages)
    if len(transcript) < COMPACT_THRESHOLD:
        return
    summary = compact_text(db, transcript)
    upsert_chat_memory(
        db,
        namespace=namespace,
        text=f"Memoria compactada ({namespace})\n\n{summary}",
        metadata={**metadata, "source_kind": "chat_compaction", "raw_chars": len(transcript)},
    )
