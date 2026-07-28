from __future__ import annotations

from dataclasses import replace

import pytest

from resono_clipper.frame_manifest import (
    FrameManifestError,
    _limit_and_cover_boundaries,
    manifest_windows,
    validate_manifest_windows,
)
from resono_clipper.models import FrameSectionReason, SourceFrameManifest, SourceFrameSection


def _manifest(section_count: int = 17) -> SourceFrameManifest:
    sections = []
    for index in range(1, section_count + 1):
        start = float((index - 1) * 8)
        end = float(index * 8)
        sections.append(
            SourceFrameSection(
                id=f"section-{index:02d}",
                source_start=start,
                source_end=end,
                candidate_start=start,
                candidate_end=end,
                sample_source_time=start + 0.5,
                source_frame_path=f"editorial/frames/clip-01-v1/source-section-{index:02d}.jpg",
                selection_reason=(
                    FrameSectionReason.OPENING
                    if index == 1
                    else FrameSectionReason.CLOSING
                    if index == section_count
                    else FrameSectionReason.COVERAGE_SAMPLE
                ),
            )
        )
    return SourceFrameManifest(
        schema_version=2,
        version_id="clip-01-v1",
        source_sha256="a" * 64,
        source_start=0,
        source_end=float(section_count * 8),
        sections=sections,
    )


def test_complete_manifest_is_not_globally_limited_to_eight_sections() -> None:
    boundaries = _limit_and_cover_boundaries(0, 136, [])

    assert len(boundaries) - 1 == 17
    assert boundaries[0] == 0
    assert boundaries[-1] == 136
    assert all(right - left <= 8.01 for left, right in zip(boundaries, boundaries[1:]))


def test_manifest_windows_are_bounded_ordered_overlapping_and_restart_stable() -> None:
    manifest = _manifest()
    first = manifest_windows(manifest)
    reconstructed = manifest_windows(SourceFrameManifest.model_validate_json(manifest.model_dump_json()))

    assert first == reconstructed
    assert [window.section_ids for window in first] == [
        tuple(f"section-{index:02d}" for index in range(1, 9)),
        tuple(f"section-{index:02d}" for index in range(8, 16)),
        ("section-15", "section-16", "section-17"),
    ]
    assert all(len(window.sections) <= 8 for window in first)
    assert first[0].source_start == manifest.source_start
    assert first[-1].source_end == manifest.source_end


def test_maximum_source_manifest_scales_through_bounded_restart_safe_windows() -> None:
    manifest = _manifest(section_count=225)
    windows = manifest_windows(manifest)
    reconstructed = manifest_windows(
        SourceFrameManifest.model_validate_json(manifest.model_dump_json())
    )

    assert manifest.source_end == 1_800
    assert windows == reconstructed
    assert len(windows) > 1
    assert all(len(window.sections) <= 8 for window in windows)
    assert windows[0].source_start == 0
    assert windows[-1].source_end == 1_800
    validate_manifest_windows(manifest, windows)


@pytest.mark.parametrize("mutation", ["missing", "duplicate", "reordered", "hash"])
def test_manifest_window_validation_rejects_incomplete_or_foreign_aggregation(mutation: str) -> None:
    manifest = _manifest()
    windows = list(manifest_windows(manifest))
    if mutation == "missing":
        windows.pop()
    elif mutation == "duplicate":
        windows[1] = windows[0]
    elif mutation == "reordered":
        windows[0], windows[1] = windows[1], windows[0]
    else:
        windows[1] = replace(windows[1], source_sha256="b" * 64)

    with pytest.raises(FrameManifestError, match="windows"):
        validate_manifest_windows(manifest, windows)


def test_single_section_manifest_remains_valid_for_a_short_positive_interval() -> None:
    section = SourceFrameSection(
        id="section-01",
        source_start=2,
        source_end=4,
        candidate_start=0,
        candidate_end=2,
        sample_source_time=3,
        source_frame_path="editorial/frames/clip-01-v1/source-section-01.jpg",
        selection_reason=FrameSectionReason.OPENING,
    )
    manifest = SourceFrameManifest(
        schema_version=2,
        version_id="clip-01-v1",
        source_sha256="a" * 64,
        source_start=2,
        source_end=4,
        sections=[section],
    )

    assert manifest_windows(manifest)[0].section_ids == ("section-01",)
