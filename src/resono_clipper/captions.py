"""Verbatim ASS captions from the local word-level transcript."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import re

import pysubs2

from .models import CaptionMode, CaptionPlacement, TranscriptWord


MAX_PHRASE_WORDS = 7
PHRASE_PAUSE_SECONDS = 0.4
SCRIPT_WIDTH = 1080
SCRIPT_HEIGHT = 1920


@dataclass(frozen=True)
class CaptionPhrase:
    """A short, readable display phrase with the original word timings intact."""

    words: tuple[TranscriptWord, ...]

    @property
    def start(self) -> float:
        return self.words[0].start

    @property
    def end(self) -> float:
        return self.words[-1].end


@dataclass(frozen=True)
class TimedNarrationCaption:
    """One locally rendered caption exactly tied to a spoken narration beat.

    ``spoken_words`` are optional because a generated TTS track can be locally
    word-aligned after it is created.  When available, the renderer uses those
    real audio boundaries rather than holding a headline on screen for an
    entire ten-second narration beat.
    """

    start: float
    end: float
    text: str
    emphasized_text: str
    placement: CaptionPlacement
    mode: CaptionMode = CaptionMode.PHRASE
    spoken_text: str | None = None
    spoken_words: tuple[TranscriptWord, ...] = ()


def selected_words(words: list[TranscriptWord], start: float, end: float) -> list[TranscriptWord]:
    """Return only spoken words that overlap an already word-aligned candidate."""

    return [word for word in words if word.end > start and word.start < end]


def group_caption_phrases(words: list[TranscriptWord]) -> list[CaptionPhrase]:
    """Break captions at punctuation, a real pause, or the seven-word maximum."""

    phrases: list[CaptionPhrase] = []
    current: list[TranscriptWord] = []
    for index, word in enumerate(words):
        current.append(word)
        next_word = words[index + 1] if index + 1 < len(words) else None
        ends_phrase = (
            len(current) >= MAX_PHRASE_WORDS
            or _ends_sentence(word.text)
            or next_word is None
            or (next_word.start - word.end) >= PHRASE_PAUSE_SECONDS
        )
        if ends_phrase:
            phrases.append(CaptionPhrase(words=tuple(current)))
            current = []
    return phrases


def write_ass_captions(
    words: list[TranscriptWord],
    start: float,
    end: float,
    output_path: Path,
    *,
    overlay_text: str | None = None,
    overlay_start: float | None = None,
    overlay_end: float | None = None,
) -> list[CaptionPhrase]:
    """Persist fixed spoken captions and, when approved, one fixed editorial label."""

    phrases = group_caption_phrases(selected_words(words, start, end))
    subtitles = pysubs2.SSAFile()
    subtitles.info["PlayResX"] = str(SCRIPT_WIDTH)
    subtitles.info["PlayResY"] = str(SCRIPT_HEIGHT)
    subtitles.info["WrapStyle"] = "2"
    subtitles.styles["Caption"] = pysubs2.SSAStyle(
        fontname="DejaVu Sans",
        fontsize=64,
        primarycolor=pysubs2.Color(255, 255, 255),
        secondarycolor=pysubs2.Color(255, 212, 0),
        outlinecolor=pysubs2.Color(0, 0, 0),
        backcolor=pysubs2.Color(0, 0, 0),
        bold=True,
        outline=6,
        shadow=2,
        alignment=pysubs2.Alignment.BOTTOM_CENTER,
        marginl=100,
        marginr=100,
        marginv=260,
    )
    subtitles.styles["EditorialOverlay"] = pysubs2.SSAStyle(
        fontname="DejaVu Sans",
        fontsize=62,
        primarycolor=pysubs2.Color(255, 255, 255),
        outlinecolor=pysubs2.Color(0, 0, 0),
        backcolor=pysubs2.Color(0, 0, 0),
        bold=True,
        outline=5,
        shadow=2,
        alignment=pysubs2.Alignment.TOP_CENTER,
        marginl=110,
        marginr=110,
        marginv=155,
    )
    for phrase in phrases:
        for index, active_word in enumerate(phrase.words):
            subtitles.events.append(
                pysubs2.SSAEvent(
                    start=round((active_word.start - start) * 1000),
                    end=round((active_word.end - start) * 1000),
                    style="Caption",
                    text=_active_word_text(phrase.words, index),
                )
            )
    if overlay_text is not None:
        if overlay_start is None or overlay_end is None or overlay_start < 0 or overlay_start >= overlay_end:
            raise ValueError("editorial overlay timings are invalid")
        subtitles.events.append(
            pysubs2.SSAEvent(
                start=round(overlay_start * 1000),
                end=round(overlay_end * 1000),
                style="EditorialOverlay",
                text=_escape_ass_text(overlay_text),
            )
        )
    output_path.parent.mkdir(parents=True, exist_ok=True)
    subtitles.save(output_path, format_="ass")
    return phrases


def write_timed_narration_captions(captions: list[TimedNarrationCaption], output_path: Path) -> None:
    """Write a clean, word-aligned social caption treatment for narration beats."""

    subtitles = pysubs2.SSAFile()
    subtitles.info["PlayResX"] = str(SCRIPT_WIDTH)
    subtitles.info["PlayResY"] = str(SCRIPT_HEIGHT)
    # Smart wrapping is deliberate.  The prior no-wrap setting could push a
    # perfectly valid caption beyond the 9:16 frame.
    subtitles.info["WrapStyle"] = "0"
    subtitles.styles["TimedCaptionTop"] = _timed_caption_style(pysubs2.Alignment.TOP_CENTER, 190)
    subtitles.styles["TimedCaptionBottom"] = _timed_caption_style(pysubs2.Alignment.BOTTOM_CENTER, 420)
    for caption in captions:
        if caption.start < 0 or caption.start >= caption.end:
            raise ValueError("timed narration caption timings are invalid")
        style = "TimedCaptionTop" if caption.placement is CaptionPlacement.TOP else "TimedCaptionBottom"
        phrases = _timed_caption_phrases(caption)
        for phrase_start, phrase_end, phrase_text in phrases:
            subtitles.events.append(
                pysubs2.SSAEvent(
                    start=round(phrase_start * 1000),
                    end=round(phrase_end * 1000),
                    style=style,
                    text="{\\fad(80,120)\\fscx88\\fscy88\\t(0,110,\\fscx100\\fscy100)}"
                    + _timed_caption_text(phrase_text, caption.emphasized_text),
                )
            )
    output_path.parent.mkdir(parents=True, exist_ok=True)
    subtitles.save(output_path, format_="ass")


def _timed_caption_style(alignment: int, marginv: int) -> pysubs2.SSAStyle:
    return pysubs2.SSAStyle(
        fontname="Cantarell",
        fontsize=66,
        primarycolor=pysubs2.Color(255, 255, 255),
        outlinecolor=pysubs2.Color(0, 0, 0),
        backcolor=pysubs2.Color(0, 0, 0),
        bold=True,
        outline=7,
        shadow=2,
        alignment=alignment,
        marginl=110,
        marginr=110,
        marginv=marginv,
    )


def _timed_caption_text(text: str, emphasized_text: str) -> str:
    normalized = _escape_ass_text(text)
    escaped_emphasis = re.escape(emphasized_text.strip())
    match = re.search(escaped_emphasis, normalized, flags=re.IGNORECASE)
    if match is None:
        return normalized
    return (
        normalized[: match.start()]
        + "{\\c&H0059C89A&}"
        + normalized[match.start() : match.end()]
        + "{\\c&H00FFFFFF&}"
        + normalized[match.end() :]
    )


def _timed_caption_phrases(caption: TimedNarrationCaption) -> list[tuple[float, float, str]]:
    """Place only Gemini's requested phrase while that phrase is spoken.

    There is intentionally no whole-beat fallback.  A caption is a chosen
    social emphasis, not a subtitle permanently pinned to the demo.  Local
    word alignment determines its start/end whenever available; deterministic
    script-position timing is the safe fallback when alignment is unavailable.
    """

    requested = " ".join(caption.text.split())
    if caption.mode is CaptionMode.NONE or not requested:
        return []
    expected_tokens = _caption_tokens(requested)
    words = _display_words(caption)
    matched = _find_contiguous_words(words, expected_tokens)
    if matched:
        return _caption_events(caption, requested, matched[0].start, matched[-1].end, matched)
    fallback = _script_position_timing(caption, expected_tokens)
    return _caption_events(caption, requested, fallback[0], fallback[1], ()) if fallback is not None else []


def _caption_events(
    caption: TimedNarrationCaption,
    text: str,
    phrase_start: float,
    phrase_end: float,
    matched_words: list[TranscriptWord] | tuple[TranscriptWord, ...],
) -> list[tuple[float, float, str]]:
    """Apply Gemini's selected visual treatment to exact phrase timing."""

    if caption.mode is CaptionMode.HOLD_TO_BEAT_END:
        return [(phrase_start, caption.end, text)]
    if caption.mode is CaptionMode.WORD_SEQUENCE:
        if matched_words:
            return [(word.start, word.end, word.text.strip()) for word in matched_words]
        tokens = text.split()
        duration = phrase_end - phrase_start
        return [
            (phrase_start + duration * index / len(tokens), phrase_start + duration * (index + 1) / len(tokens), token)
            for index, token in enumerate(tokens)
        ]
    return [(phrase_start, phrase_end, text)]


def _display_words(caption: TimedNarrationCaption) -> list[TranscriptWord]:
    """Use intended spelling while retaining real generated-audio timings."""

    observed = list(caption.spoken_words)
    if not observed:
        return []
    if not caption.spoken_text:
        return observed
    intended = re.findall(r"\S+", caption.spoken_text)
    # A generated narration should have the same word count as its script.
    # If transcription differs materially, retain the observed text so we do
    # not put confident-looking but mistimed invented text on screen.
    if len(intended) != len(observed):
        return observed
    return [
        TranscriptWord(text=expected, start=actual.start, end=actual.end)
        for expected, actual in zip(intended, observed, strict=True)
    ]


def _caption_tokens(text: str) -> list[str]:
    return ["".join(character for character in token.casefold() if character.isalnum() or character == "'") for token in text.split()]


def _find_contiguous_words(words: list[TranscriptWord], expected_tokens: list[str]) -> list[TranscriptWord]:
    """Find the exact planned phrase in real local word timings."""

    if not expected_tokens or len(expected_tokens) > len(words):
        return []
    observed = [_caption_tokens(word.text)[0] if _caption_tokens(word.text) else "" for word in words]
    for index in range(len(words) - len(expected_tokens) + 1):
        if observed[index : index + len(expected_tokens)] == expected_tokens:
            return words[index : index + len(expected_tokens)]
    return []


def _script_position_timing(caption: TimedNarrationCaption, expected_tokens: list[str]) -> tuple[float, float] | None:
    """Deterministically time a requested phrase when local ASR is unavailable."""

    if not caption.spoken_text or not expected_tokens:
        return None
    spoken_tokens = _caption_tokens(caption.spoken_text)
    if not spoken_tokens or len(expected_tokens) > len(spoken_tokens):
        return None
    for index in range(len(spoken_tokens) - len(expected_tokens) + 1):
        if spoken_tokens[index : index + len(expected_tokens)] == expected_tokens:
            duration = caption.end - caption.start
            start = caption.start + duration * index / len(spoken_tokens)
            end = caption.start + duration * (index + len(expected_tokens)) / len(spoken_tokens)
            return start, end
    return None


def _active_word_text(words: tuple[TranscriptWord, ...], active_index: int) -> str:
    display_words = [_escape_ass_text(word.text.strip()) for word in words]
    line_break_after = _two_line_break_index(len(display_words))
    chunks: list[str] = []
    for index, text in enumerate(display_words):
        color = "&H00D4FF&" if index == active_index else "&H00FFFFFF&"
        chunks.append(f"{{\\c{color}}}{text}")
        if index == line_break_after:
            chunks.append("\\N")
        elif index != len(display_words) - 1:
            chunks.append(" ")
    return "".join(chunks)


def _two_line_break_index(word_count: int) -> int | None:
    if word_count <= 4:
        return None
    return (word_count - 1) // 2


def _ends_sentence(text: str) -> bool:
    return text.strip().endswith((".", "!", "?"))


def _escape_ass_text(value: str) -> str:
    """Prevent transcript text from becoming an ASS override or line-break command."""

    normalized = " ".join(value.split())
    return normalized.replace("\\", "\\\\").replace("{", "\\{").replace("}", "\\}").replace("\n", " ")
