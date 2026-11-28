"""
DNA Long-Term & Short-Term Memory Engine for Project Aethel.
Upgraded from legacy single-file JSON tracking into structured session queues,
automatic rolling-window context pruning, and timestamped semantic memory maps.
Pure Python Standard Library (Zero 3rd-party dependencies).
"""

import json
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import List, Dict, Any, Optional
from dataclasses import dataclass, field

from config import MEMORY_DIR, DEFAULT_MAX_CONTEXT_TURNS


def _utcnow_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


@dataclass
class TurnRecord:
    user: str
    ai: str
    timestamp: str = field(default_factory=_utcnow_iso)
    persona: Optional[str] = None
    has_image: bool = False

    def model_dump(self) -> Dict[str, Any]:
        return {
            "user": self.user,
            "ai": self.ai,
            "timestamp": self.timestamp,
            "persona": self.persona,
            "has_image": self.has_image,
        }

    def dict(self) -> Dict[str, Any]:
        return self.model_dump()

    @classmethod
    def model_validate(cls, data: Dict[str, Any]) -> "TurnRecord":
        return cls(
            user=str(data.get("user", "")),
            ai=str(data.get("ai", "")),
            timestamp=str(data.get("timestamp") or _utcnow_iso()),
            persona=data.get("persona"),
            has_image=bool(data.get("has_image", False)),
        )


@dataclass
class LongTermSummary:
    summary_id: str
    topic: str
    timestamp: str = field(default_factory=_utcnow_iso)
    key_points: List[str] = field(default_factory=list)
    entities: List[str] = field(default_factory=list)
    preferences: Dict[str, str] = field(default_factory=dict)
    persona: Optional[str] = None

    def model_dump(self) -> Dict[str, Any]:
        return {
            "summary_id": self.summary_id,
            "timestamp": self.timestamp,
            "topic": self.topic,
            "key_points": list(self.key_points),
            "entities": list(self.entities),
            "preferences": dict(self.preferences),
            "persona": self.persona,
        }

    def dict(self) -> Dict[str, Any]:
        return self.model_dump()

    @classmethod
    def model_validate(cls, data: Dict[str, Any]) -> "LongTermSummary":
        return cls(
            summary_id=str(data.get("summary_id", "")),
            topic=str(data.get("topic", "")),
            timestamp=str(data.get("timestamp") or _utcnow_iso()),
            key_points=list(data.get("key_points", [])),
            entities=list(data.get("entities", [])),
            preferences=dict(data.get("preferences", {})),
            persona=data.get("persona"),
        )


@dataclass
class SessionMemory:
    session_id: str
    created_at: str = field(default_factory=_utcnow_iso)
    updated_at: str = field(default_factory=_utcnow_iso)
    turns: List[TurnRecord] = field(default_factory=list)
    summaries: List[LongTermSummary] = field(default_factory=list)

    def model_dump(self) -> Dict[str, Any]:
        return {
            "session_id": self.session_id,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
            "turns": [t.model_dump() for t in self.turns],
            "summaries": [s.model_dump() for s in self.summaries],
        }

    def dict(self) -> Dict[str, Any]:
        return self.model_dump()

    @classmethod
    def model_validate(cls, data: Dict[str, Any]) -> "SessionMemory":
        raw_turns = data.get("turns", [])
        raw_summaries = data.get("summaries", [])
        return cls(
            session_id=str(data.get("session_id", "default")),
            created_at=str(data.get("created_at") or _utcnow_iso()),
            updated_at=str(data.get("updated_at") or _utcnow_iso()),
            turns=[TurnRecord.model_validate(t) if isinstance(t, dict) else t for t in raw_turns],
            summaries=[LongTermSummary.model_validate(s) if isinstance(s, dict) else s for s in raw_summaries],
        )


class DNAMemoryManager:
    """
    Manages persistent memory across short-term conversation context
    and long-term semantic knowledge stores.
    Enforces rolling-window pruning to prevent token choke.
    """

    def __init__(
        self,
        memory_dir: Path = MEMORY_DIR,
        max_turns: int = DEFAULT_MAX_CONTEXT_TURNS,
        max_context_chars: int = 16000
    ):
        self.memory_dir = Path(memory_dir)
        self.memory_dir.mkdir(parents=True, exist_ok=True)
        self.max_turns = max_turns
        self.max_context_chars = max_context_chars
        self._cache: Dict[str, SessionMemory] = {}

    def _get_session_path(self, session_id: str) -> Path:
        safe_id = "".join(c for c in session_id if c.isalnum() or c in ("-", "_")).strip()
        if not safe_id:
            safe_id = "default"
        return self.memory_dir / f"session_{safe_id}.json"

    def load_session(self, session_id: str = "default") -> SessionMemory:
        """Loads session memory from disk or in-memory cache."""
        if session_id in self._cache:
            return self._cache[session_id]

        file_path = self._get_session_path(session_id)
        if file_path.exists():
            try:
                with open(file_path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    mem = SessionMemory.model_validate(data)
                    self._cache[session_id] = mem
                    return mem
            except Exception:
                pass

        # Initialize fresh session memory
        mem = SessionMemory(session_id=session_id)
        self._cache[session_id] = mem
        return mem

    def save_session(self, session_id: str = "default") -> None:
        """Flushes session state to persistent JSON storage."""
        if session_id not in self._cache:
            return

        mem = self._cache[session_id]
        mem.updated_at = _utcnow_iso()
        file_path = self._get_session_path(session_id)

        try:
            temp_path = file_path.with_suffix(".tmp")
            with open(temp_path, "w", encoding="utf-8") as f:
                json.dump(mem.model_dump(), f, indent=2, ensure_ascii=False)
            temp_path.replace(file_path)
        except Exception as e:
            print(f"[DNAMemoryManager] Warning: failed to persist memory: {e}")

    def add_turn(
        self,
        user_text: str,
        ai_text: str,
        session_id: str = "default",
        persona: Optional[str] = None,
        has_image: bool = False
    ) -> None:
        """
        Appends an interaction turn to rolling short-term queue and triggers
        automatic rolling-window pruning & long-term consolidation to prevent token choke.
        """
        mem = self.load_session(session_id)
        turn = TurnRecord(
            user=user_text,
            ai=ai_text,
            persona=persona,
            has_image=has_image
        )
        mem.turns.append(turn)

        # Enforce rolling-window limit on short-term conversational turns
        if len(mem.turns) > self.max_turns * 2:
            archived = mem.turns[:-self.max_turns]
            mem.turns = mem.turns[-self.max_turns:]
            self._archive_to_long_term(mem, archived)

        self.save_session(session_id)

    def _archive_to_long_term(self, mem: SessionMemory, turns_to_archive: List[TurnRecord]) -> None:
        """Consolidates overflow turns into timestamped semantic summary records."""
        if not turns_to_archive:
            return

        key_points = []
        entities = set()
        for t in turns_to_archive:
            prompt_preview = (t.user[:80] + "...") if len(t.user) > 80 else t.user
            ai_preview = (t.ai[:80] + "...") if len(t.ai) > 80 else t.ai
            key_points.append(f"Q: {prompt_preview} -> A: {ai_preview}")
            # Basic entity extraction (capitalized words, codes)
            for word in t.user.split() + t.ai.split():
                if len(word) > 3 and word[0].isupper() and word.isalpha():
                    entities.add(word)

        summary = LongTermSummary(
            summary_id=f"sum_{int(time.time())}_{len(mem.summaries)+1}",
            timestamp=_utcnow_iso(),
            topic="Document Editing & Query Session",
            key_points=key_points[:5],
            entities=sorted(list(entities))[:8],
            persona=turns_to_archive[-1].persona if turns_to_archive else None
        )
        mem.summaries.append(summary)

    def add_semantic_summary(
        self,
        session_id: str,
        topic: str,
        key_points: List[str],
        entities: Optional[List[str]] = None,
        preferences: Optional[Dict[str, str]] = None,
        persona: Optional[str] = None
    ) -> LongTermSummary:
        """Manually records a timestamped semantic summary for long-term memory."""
        mem = self.load_session(session_id)
        summary = LongTermSummary(
            summary_id=f"sum_{int(time.time())}_{len(mem.summaries)+1}",
            timestamp=_utcnow_iso(),
            topic=topic,
            key_points=key_points,
            entities=entities or [],
            preferences=preferences or {},
            persona=persona
        )
        mem.summaries.append(summary)
        self.save_session(session_id)
        return summary

    def get_recent_messages(
        self,
        session_id: str = "default",
        max_turns: Optional[int] = None,
        max_chars: Optional[int] = None
    ) -> List[Dict[str, str]]:
        """
        Returns message list formatted for LLM consumption (user/assistant roles).
        Enforces rolling-window character/token budget to prevent context choke.
        """
        mem = self.load_session(session_id)
        limit = max_turns or self.max_turns
        char_budget = max_chars or self.max_context_chars

        recent = mem.turns[-limit:] if limit > 0 else mem.turns
        messages: List[Dict[str, str]] = []

        total_chars = 0
        # Iterate backwards to preserve the most recent turns first
        selected_turns: List[TurnRecord] = []
        for t in reversed(recent):
            turn_chars = len(t.user) + len(t.ai)
            if total_chars + turn_chars > char_budget and selected_turns:
                # Prune older turns to preserve context budget
                break
            selected_turns.append(t)
            total_chars += turn_chars

        # Restore chronological order
        selected_turns.reverse()
        for t in selected_turns:
            messages.append({"role": "user", "content": t.user})
            messages.append({"role": "assistant", "content": t.ai})

        return messages

    def get_memory_context_block(self, session_id: str = "default") -> str:
        """Generates a contextual long-term knowledge block from timestamped semantic summaries."""
        mem = self.load_session(session_id)
        if not mem.summaries:
            return ""

        lines = ["--- AETHEL DNA LONG-TERM MEMORY MAP ---"]
        for s in mem.summaries[-3:]:  # Last 3 historical checkpoints
            ts_label = s.timestamp[:19].replace("T", " ")
            lines.append(f"Checkpoint [{ts_label} UTC]: {s.topic}")
            for pt in s.key_points[:3]:
                lines.append(f"  * {pt}")
            if s.entities:
                lines.append(f"  * Entities: {', '.join(s.entities[:5])}")
            if s.preferences:
                prefs = [f"{k}={v}" for k, v in list(s.preferences.items())[:3]]
                lines.append(f"  * Preferences: {', '.join(prefs)}")
        lines.append("---------------------------------------")
        return "\n".join(lines)

    def clear_memory(self, session_id: Optional[str] = None) -> bool:
        """Clears memory for a specific session or wipes all stored sessions."""
        try:
            if session_id:
                file_path = self._get_session_path(session_id)
                if file_path.exists():
                    file_path.unlink()
                self._cache.pop(session_id, None)
            else:
                for p in self.memory_dir.glob("session_*.json"):
                    try:
                        p.unlink()
                    except Exception:
                        pass
                self._cache.clear()
            return True
        except Exception as e:
            print(f"[DNAMemoryManager] Error clearing memory: {e}")
            return False


# Global default manager instance
dna_memory = DNAMemoryManager()
