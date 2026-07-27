"""Configuration and local-runtime validation."""

from __future__ import annotations

import os
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Callable


class ConfigurationError(RuntimeError):
    """Raised when the local application cannot start safely."""


Runner = Callable[..., subprocess.CompletedProcess[str]]


@dataclass(frozen=True)
class Settings:
    """Settings loaded from the explicitly supported environment variables."""

    project_dir: Path
    work_dir: Path
    output_dir: Path
    host: str
    port: int
    whisper_model: str
    gemini_model: str
    gemini_director_model: str
    gemini_tts_model: str
    max_upload_bytes: int

    @classmethod
    def from_environment(cls, project_dir: Path | None = None) -> "Settings":
        root = (project_dir or Path(__file__).resolve().parents[2]).resolve()
        host = os.getenv("RESONO_HOST", "127.0.0.1")
        if host != "127.0.0.1":
            raise ConfigurationError("RESONO_HOST must be 127.0.0.1 for this local-only application.")

        port = _integer_environment("RESONO_PORT", 8765, minimum=1, maximum=65535)
        max_upload_bytes = _integer_environment(
            "RESONO_MAX_UPLOAD_BYTES",
            2 * 1024 * 1024 * 1024,
            minimum=1,
        )

        gemini_model = os.getenv("RESONO_GEMINI_MODEL", "gemini-3.6-flash")
        return cls(
            project_dir=root,
            work_dir=_path_environment("RESONO_WORK_DIR", root / "work", root),
            output_dir=_path_environment("RESONO_OUTPUT_DIR", root / "outputs", root),
            host=host,
            port=port,
            whisper_model=os.getenv("RESONO_WHISPER_MODEL", "small.en"),
            gemini_model=gemini_model,
            gemini_director_model=os.getenv("RESONO_GEMINI_DIRECTOR_MODEL", gemini_model),
            gemini_tts_model=os.getenv("RESONO_GEMINI_TTS_MODEL", "gemini-3.1-flash-tts-preview"),
            max_upload_bytes=max_upload_bytes,
        )


def validate_startup(settings: Settings, runner: Runner = subprocess.run) -> None:
    """Confirm the required local media tools are available before serving requests."""

    for binary in ("ffmpeg", "ffprobe"):
        try:
            runner(
                [binary, "-version"],
                check=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.PIPE,
                text=True,
                timeout=10,
            )
        except FileNotFoundError as error:
            raise ConfigurationError(f"Required program '{binary}' was not found on PATH.") from error
        except subprocess.TimeoutExpired as error:
            raise ConfigurationError(f"Required program '{binary}' did not respond within 10 seconds.") from error
        except subprocess.CalledProcessError as error:
            detail = (error.stderr or "").strip()
            raise ConfigurationError(f"Required program '{binary}' failed its startup check: {detail}") from error

    if settings.work_dir == settings.output_dir:
        raise ConfigurationError("RESONO_WORK_DIR and RESONO_OUTPUT_DIR must be different directories.")


def _path_environment(name: str, default: Path, project_dir: Path) -> Path:
    value = os.getenv(name)
    candidate = Path(value).expanduser() if value else default
    if not candidate.is_absolute():
        candidate = project_dir / candidate
    return candidate.resolve()


def _integer_environment(name: str, default: int, *, minimum: int, maximum: int | None = None) -> int:
    raw_value = os.getenv(name)
    if raw_value is None:
        return default

    try:
        value = int(raw_value)
    except ValueError as error:
        raise ConfigurationError(f"{name} must be an integer.") from error

    if value < minimum or (maximum is not None and value > maximum):
        range_text = f"at least {minimum}" if maximum is None else f"between {minimum} and {maximum}"
        raise ConfigurationError(f"{name} must be {range_text}.")
    return value
