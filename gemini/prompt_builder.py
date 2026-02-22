"""
Builds the complete prompt sent to Gemini, combining:
  1. System prompt (persona / role)
  2. PDF persona context (if loaded)
  3. User transcript (the detected question)
"""
from __future__ import annotations

from typing import Optional

# Maximum characters for persona context (to stay within token limits)
MAX_PERSONA_CHARS = 12_000


class PromptBuilder:
    """
    Assembles the final Gemini prompt from system prompt + persona context + transcript.
    """

    def __init__(self, system_prompt: str = "", persona_context: str = ""):
        self._system_prompt = system_prompt
        self._persona_context = persona_context

    def update_system_prompt(self, prompt: str) -> None:
        self._system_prompt = prompt

    def update_persona_context(self, context: str) -> None:
        """Update the persona context from PDF text."""
        # Truncate to stay within sensible token budgets
        if len(context) > MAX_PERSONA_CHARS:
            context = context[:MAX_PERSONA_CHARS] + "\n\n[...context truncated...]"
        self._persona_context = context

    def build(self, transcript: str) -> str:
        """
        Build the complete prompt string.
        
        Args:
            transcript: The speech-to-text transcript of the detected question.
        
        Returns:
            A fully assembled prompt string ready to send to Gemini.
        """
        parts: list[str] = []

        # System prompt / persona role
        if self._system_prompt:
            parts.append(f"## ROLE & INSTRUCTIONS\n{self._system_prompt}")

        # PDF persona context
        if self._persona_context:
            parts.append(
                f"## YOUR BACKGROUND & CONTEXT\n"
                f"The following is your professional background and knowledge base. "
                f"Use it to inform your answers naturally:\n\n{self._persona_context}"
            )

        # The actual question
        parts.append(
            f"## QUESTION / STATEMENT\n"
            f"The following was just said to you in the meeting:\n\n"
            f"\"{transcript}\"\n\n"
            f"Respond naturally and concisely as if you are speaking in real time."
        )

        return "\n\n---\n\n".join(parts)

    def build_combined(self, wav_bytes: bytes) -> str:
        """
        Build a prompt that asks Gemini to BOTH transcribe AND respond to audio
        in a single call (more efficient, avoids separate transcription step).
        Returns the prompt string; the caller passes wav_bytes separately.
        """
        parts: list[str] = []

        if self._system_prompt:
            parts.append(f"## ROLE & INSTRUCTIONS\n{self._system_prompt}")

        if self._persona_context:
            parts.append(
                f"## YOUR BACKGROUND & CONTEXT\n{self._persona_context}"
            )

        parts.append(
            "## TASK\n"
            "Listen to the audio clip above. A person is speaking — likely asking a "
            "question or making a statement in a professional meeting.\n\n"
            "First, transcribe what was said in a line starting with 'TRANSCRIPT:'.\n"
            "Then, on a new section starting with 'RESPONSE:', provide your answer "
            "in character, naturally and concisely as if speaking in real time."
        )

        return "\n\n---\n\n".join(parts)

    @staticmethod
    def parse_combined_response(raw: str) -> tuple[str, str]:
        """
        Parse the combined transcript+response output from build_combined().
        Returns (transcript, response) tuple.
        """
        transcript = ""
        response = ""

        lines = raw.strip().split("\n")
        mode = None
        response_lines: list[str] = []
        transcript_lines: list[str] = []

        for line in lines:
            if line.upper().startswith("TRANSCRIPT:"):
                mode = "transcript"
                remainder = line[len("TRANSCRIPT:"):].strip()
                if remainder:
                    transcript_lines.append(remainder)
            elif line.upper().startswith("RESPONSE:"):
                mode = "response"
                remainder = line[len("RESPONSE:"):].strip()
                if remainder:
                    response_lines.append(remainder)
            else:
                if mode == "transcript":
                    transcript_lines.append(line)
                elif mode == "response":
                    response_lines.append(line)

        transcript = " ".join(transcript_lines).strip()
        response = "\n".join(response_lines).strip()

        # Fallback: if parsing failed, treat entire response as the answer
        if not response:
            response = raw.strip()

        return transcript, response
