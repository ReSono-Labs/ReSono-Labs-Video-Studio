"""Local, durable source-frame maps for image-only editorial reasoning."""

from __future__ import annotations

import math
from dataclasses import dataclass
from pathlib import Path
import subprocess
from typing import Callable

from pydantic import ValidationError

from .models import FrameSectionReason, NarrationPlan, RevisionVersion, SourceFrameManifest, SourceFrameSection
from .projects import write_json_atomic
from .reframe import ReframeError, detect_candidate_scenes


MAX_COVERAGE_SECONDS = 8.0
MIN_SECTION_SECONDS = 3.0
MAX_WINDOW_SECTIONS = 8
WINDOW_OVERLAP_SECTIONS = 1
FRAME_WIDTH = 540
FRAME_TIMEOUT_SECONDS = 90

Runner = Callable[..., subprocess.CompletedProcess[str]]


class FrameManifestError(RuntimeError):
    """A safe local source-frame extraction failure."""


@dataclass(frozen=True)
class ManifestWindow:
    """One deterministic provider-sized view of a complete local manifest."""

    id: str
    index: int
    count: int
    version_id: str
    source_sha256: str
    source_start: float
    source_end: float
    sections: tuple[SourceFrameSection, ...]

    @property
    def section_ids(self) -> tuple[str, ...]:
        return tuple(section.id for section in self.sections)


def manifest_path(project_dir: Path, version_id: str) -> Path:
    return project_dir / "editorial" / "frame-manifests" / f"{version_id}.json"


def ensure_source_frame_manifest(
    project_dir: Path,
    source_path: Path,
    version: RevisionVersion,
    *,
    runner: Runner = subprocess.run,
) -> SourceFrameManifest:
    """Return a reusable manifest or create it directly from the local source."""

    path = manifest_path(project_dir, version.id)
    if path.is_file():
        try:
            manifest = SourceFrameManifest.model_validate_json(path.read_text(encoding="utf-8"))
        except (OSError, ValueError, ValidationError):
            manifest = None
        if manifest is not None and _matches_version(manifest, version, project_dir):
            return manifest
    return create_source_frame_manifest(project_dir, source_path, version, runner=runner)


def create_source_frame_manifest(
    project_dir: Path,
    source_path: Path,
    version: RevisionVersion,
    *,
    runner: Runner = subprocess.run,
) -> SourceFrameManifest:
    """Partition the complete chosen interval and extract source screenshots locally."""

    path = manifest_path(project_dir, version.id)
    boundaries, reasons = _section_boundaries(source_path, version.source_start, version.source_end)
    sections: list[SourceFrameSection] = []
    for index, (left, right) in enumerate(zip(boundaries, boundaries[1:]), start=1):
        section_id = f"section-{index:02d}"
        reason = (
            FrameSectionReason.OPENING
            if index == 1
            else FrameSectionReason.CLOSING
            if index == len(boundaries) - 1
            else reasons.get(left, FrameSectionReason.COVERAGE_SAMPLE)
        )
        sample_time = _sample_time(left, right, is_opening=index == 1, is_closing=index == len(boundaries) - 1)
        relative_path = f"editorial/frames/{version.id}/source-{section_id}.jpg"
        _extract_jpeg(source_path, sample_time, project_dir / relative_path, runner=runner)
        sections.append(
            SourceFrameSection(
                id=section_id,
                source_start=left,
                source_end=right,
                candidate_start=left - version.source_start,
                candidate_end=right - version.source_start,
                sample_source_time=sample_time,
                source_frame_path=relative_path,
                selection_reason=reason,
            )
        )
    try:
        manifest = SourceFrameManifest(
            schema_version=2,
            version_id=version.id,
            source_sha256=version.source_sha256,
            source_start=version.source_start,
            source_end=version.source_end,
            sections=sections,
        )
    except ValidationError as error:
        raise FrameManifestError("The local source-frame map could not be validated.") from error
    write_json_atomic(path, manifest.model_dump(mode="json"))
    return manifest


def save_visible_actions(project_dir: Path, manifest: SourceFrameManifest, plan: NarrationPlan) -> SourceFrameManifest:
    """Persist the first director's human-readable label on every referenced section."""

    actions: dict[str, list[str]] = {section.id: [] for section in manifest.sections}
    for beat in plan.beats:
        if not beat.visible_action:
            continue
        for section_id in beat.section_ids:
            if section_id in actions and beat.visible_action not in actions[section_id]:
                actions[section_id].append(beat.visible_action)
    sections = [
        section.model_copy(
            update={"visible_action": section.visible_action or " / ".join(actions[section.id]) or None}
        )
        for section in manifest.sections
    ]
    updated = manifest.model_copy(update={"sections": sections})
    write_json_atomic(manifest_path(project_dir, updated.version_id), updated.model_dump(mode="json"))
    return updated


def _matches_version(manifest: SourceFrameManifest, version: RevisionVersion, project_dir: Path) -> bool:
    if (
        manifest.version_id != version.id
        or manifest.source_sha256 != version.source_sha256
        or abs(manifest.source_start - version.source_start) > 0.01
        or abs(manifest.source_end - version.source_end) > 0.01
    ):
        return False
    return all(
        (project_dir / section.source_frame_path).is_file()
        and section.source_end - section.source_start <= MAX_COVERAGE_SECONDS + 0.01
        for section in manifest.sections
    )


def _section_boundaries(source_path: Path, start: float, end: float) -> tuple[list[float], dict[float, FrameSectionReason]]:
    if start >= end:
        raise FrameManifestError("The selected clip has invalid frame boundaries.")
    changes: list[float] = []
    try:
        scenes = detect_candidate_scenes(source_path, start, end)
        changes = [scene.start for scene in scenes[1:] if start + 0.1 < scene.start < end - 0.1]
    except ReframeError:
        # Screen-recording UI transitions often do not form hard scene cuts;
        # coverage samples make that case deterministic and useful.
        changes = []
    reasons = {round(value, 6): FrameSectionReason.LOCAL_VISUAL_CHANGE for value in changes}
    boundaries = _limit_and_cover_boundaries(start, end, changes)
    return boundaries, reasons


def _limit_and_cover_boundaries(start: float, end: float, changes: list[float]) -> list[float]:
    """Retain meaningful local changes and fill every long uncovered interval."""

    raw_candidates = sorted({round(value, 6) for value in changes if start < value < end})
    candidates: list[float] = []
    previous = start
    for value in raw_candidates:
        if value - previous < MIN_SECTION_SECONDS or end - value < MIN_SECTION_SECONDS:
            continue
        candidates.append(value)
        previous = value
    boundaries = [start, *candidates, end]
    complete: list[float] = [boundaries[0]]
    for left, right in zip(boundaries, boundaries[1:]):
        duration = right - left
        section_count = max(1, math.ceil(duration / MAX_COVERAGE_SECONDS))
        if section_count > 1 and duration / section_count < MIN_SECTION_SECONDS:
            section_count = max(1, math.floor(duration / MIN_SECTION_SECONDS))
        for part in range(1, section_count):
            complete.append(round(left + duration * part / section_count, 6))
        complete.append(right)
    return [round(value, 6) for value in complete]


def manifest_windows(
    manifest: SourceFrameManifest,
    *,
    max_sections: int = MAX_WINDOW_SECTIONS,
    overlap_sections: int = WINDOW_OVERLAP_SECTIONS,
) -> tuple[ManifestWindow, ...]:
    """Reconstruct stable bounded windows whose ordered union is the manifest."""

    if max_sections < 1 or overlap_sections < 0 or overlap_sections >= max_sections:
        raise FrameManifestError("The source-frame window settings are invalid.")
    section_count = len(manifest.sections)
    ranges: list[tuple[int, int]] = []
    start = 0
    while start < section_count:
        end = min(section_count, start + max_sections)
        ranges.append((start, end))
        if end == section_count:
            break
        start = end - overlap_sections
    count = len(ranges)
    windows = tuple(
        ManifestWindow(
            id=f"{manifest.version_id}-window-{index:04d}-of-{count:04d}",
            index=index,
            count=count,
            version_id=manifest.version_id,
            source_sha256=manifest.source_sha256,
            source_start=manifest.sections[start].source_start,
            source_end=manifest.sections[end - 1].source_end,
            sections=tuple(manifest.sections[start:end]),
        )
        for index, (start, end) in enumerate(ranges, start=1)
    )
    validate_manifest_windows(
        manifest,
        windows,
        max_sections=max_sections,
        overlap_sections=overlap_sections,
    )
    return windows


def validate_manifest_windows(
    manifest: SourceFrameManifest,
    windows: tuple[ManifestWindow, ...] | list[ManifestWindow],
    *,
    max_sections: int = MAX_WINDOW_SECTIONS,
    overlap_sections: int = WINDOW_OVERLAP_SECTIONS,
) -> None:
    """Reject a missing, duplicated, reordered, or foreign manifest window."""

    if not windows:
        raise FrameManifestError("The source-frame windows are incomplete.")
    expected_ranges: list[tuple[int, int]] = []
    start = 0
    while start < len(manifest.sections):
        end = min(len(manifest.sections), start + max_sections)
        expected_ranges.append((start, end))
        if end == len(manifest.sections):
            break
        start = end - overlap_sections
    if len(windows) != len(expected_ranges):
        raise FrameManifestError("The source-frame windows are incomplete.")
    for expected_index, (window, (left, right)) in enumerate(
        zip(windows, expected_ranges, strict=True),
        start=1,
    ):
        expected_sections = tuple(manifest.sections[left:right])
        expected_id = f"{manifest.version_id}-window-{expected_index:04d}-of-{len(expected_ranges):04d}"
        if (
            window.id != expected_id
            or window.index != expected_index
            or window.count != len(expected_ranges)
            or window.version_id != manifest.version_id
            or window.source_sha256 != manifest.source_sha256
            or window.sections != expected_sections
            or abs(window.source_start - expected_sections[0].source_start) > 0.01
            or abs(window.source_end - expected_sections[-1].source_end) > 0.01
        ):
            raise FrameManifestError("The source-frame windows do not match the complete local manifest.")


def _sample_time(left: float, right: float, *, is_opening: bool, is_closing: bool) -> float:
    duration = right - left
    edge_offset = min(0.5, max(duration / 2 - 0.01, 0.01))
    if is_opening:
        return round(left + edge_offset, 6)
    if is_closing:
        return round(right - edge_offset, 6)
    return round((left + right) / 2, 6)


def _extract_jpeg(source_path: Path, source_time: float, output_path: Path, *, runner: Runner) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    temporary = output_path.with_name(f".{output_path.stem}.tmp{output_path.suffix}")
    command = [
        "ffmpeg",
        "-y",
        "-nostdin",
        "-v",
        "error",
        "-ss",
        _number(source_time),
        "-i",
        str(source_path),
        "-map",
        "0:v:0",
        "-frames:v",
        "1",
        "-vf",
        f"scale={FRAME_WIDTH}:-2",
        "-q:v",
        "3",
        "-update",
        "1",
        str(temporary),
    ]
    try:
        runner(command, check=True, capture_output=True, text=True, timeout=FRAME_TIMEOUT_SECONDS)
        if not temporary.is_file() or temporary.stat().st_size == 0:
            raise FrameManifestError("A local source screenshot could not be created.")
        temporary.replace(output_path)
    except FileNotFoundError as error:
        raise FrameManifestError("FFmpeg is unavailable. Restart the application after installing FFmpeg.") from error
    except subprocess.TimeoutExpired as error:
        raise FrameManifestError("Extracting source screenshots timed out. Try again.") from error
    except subprocess.CalledProcessError as error:
        raise FrameManifestError("A local source screenshot could not be created. Try again.") from error
    finally:
        temporary.unlink(missing_ok=True)


def _number(value: float) -> str:
    return f"{value:.6f}".rstrip("0").rstrip(".")


def extract_video_frame(
    video_path: Path,
    video_time: float,
    output_path: Path,
    *,
    runner: Runner = subprocess.run,
) -> None:
    """Public, path-safe helper for a local screenshot from a rendered preview."""

    if video_time < 0:
        raise FrameManifestError("A rendered-frame time cannot be negative.")
    _extract_jpeg(video_path, video_time, output_path, runner=runner)
