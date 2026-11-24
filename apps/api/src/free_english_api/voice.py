"""Voice and AI: the interfaces only. No provider is wired yet and nothing here calls a paid service.

The plan (ARCHITECTURE.md): speech-to-text (Whisper, self-hosted or an API) scores pronunciation, and Claude plays
the conversation partner. Each lands as one class implementing these protocols, chosen by settings.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol, runtime_checkable


class NotConfigured(RuntimeError):
    """The feature has no provider configured."""


@dataclass(frozen=True, slots=True)
class Transcript:
    text: str
    language: str
    confidence: float


@dataclass(frozen=True, slots=True)
class Turn:
    role: str  # "learner" or "tutor"
    text: str


@runtime_checkable
class SpeechRecognizer(Protocol):
    def transcribe(self, audio: bytes, *, language: str = "en") -> Transcript: ...


@runtime_checkable
class ConversationPartner(Protocol):
    def reply(self, history: list[Turn], *, level: str) -> Turn: ...


class UnconfiguredRecognizer:
    def transcribe(self, audio: bytes, *, language: str = "en") -> Transcript:
        raise NotConfigured("speech recognition is not configured")


class UnconfiguredPartner:
    def reply(self, history: list[Turn], *, level: str) -> Turn:
        raise NotConfigured("the conversation partner is not configured")
