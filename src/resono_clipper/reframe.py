"""Scene-aware, local vertical framing for generated short-video previews."""

from __future__ import annotations

from dataclasses import dataclass
import math
from pathlib import Path
from typing import Callable, Protocol

from .models import ClipCandidate, FramingMode, SourceInfo


SCENE_THRESHOLD = 27.0
SAMPLE_FPS = 4.0
MIN_FACE_CONFIDENCE = 0.60
DOMINANT_FACE_RATIO = 0.70
MAX_SECOND_FACE_RATIO = 0.20
MAX_ASSOCIATION_JUMP_RATIO = 0.35
SAFE_ZONE_RATIO = 0.40
SMOOTHING_ALPHA = 0.12
MAX_TARGET_MOVEMENT_RATIO = 0.03
FRAMING_WINDOW_SECONDS = 30.0


class ReframeError(RuntimeError):
    """A local framing failure which must result in the safe fallback."""


class ReframeCancelled(RuntimeError):
    """Cooperative stop requested between bounded framing work units."""


@dataclass(frozen=True)
class Scene:
    """A source-time interval without a detected hard cut."""

    start: float
    end: float


@dataclass(frozen=True)
class FaceBox:
    """One detected face in source-pixel coordinates."""

    x: float
    y: float
    width: float
    height: float
    confidence: float

    @property
    def center_x(self) -> float:
        return self.x + self.width / 2

    @property
    def center_y(self) -> float:
        return self.y + self.height / 2


@dataclass(frozen=True)
class FaceSample:
    """All face detections for one sampled source frame."""

    time: float
    faces: tuple[FaceBox, ...]


@dataclass(frozen=True)
class CropKeyframe:
    """The left edge of a 9:16 crop at a source-relative time."""

    time: float
    x: float


@dataclass(frozen=True)
class SceneCrop:
    """Smoothed crop coordinates for one detected scene."""

    scene: Scene
    keyframes: tuple[CropKeyframe, ...]


@dataclass(frozen=True)
class FramingPlan:
    """The only two version-1 framing outcomes and their rendering data."""

    mode: FramingMode
    source_width: int
    source_height: int
    crop_width: int | None = None
    scene_crops: tuple[SceneCrop, ...] = ()


class FaceDetector(Protocol):
    """Small local seam so framing logic can be tested without model inference."""

    def detect_rgb(self, frame: object) -> list[FaceBox]:
        """Return face boxes in the same pixel coordinate system as ``frame``."""


SceneDetector = Callable[[Path, float, float], list[Scene]]
FrameSampler = Callable[[Path, Scene, FaceDetector], list[FaceSample]]
FramingProgress = Callable[[int, int, Scene], None]
CancellationCheck = Callable[[], bool]


def detect_candidate_scenes(source_path: Path, start: float, end: float) -> list[Scene]:
    """Use PySceneDetect only within a candidate and keep its exact boundaries."""

    if start >= end:
        raise ReframeError("Candidate scene boundaries are invalid.")
    try:
        from scenedetect import SceneManager, open_video
        from scenedetect.detectors import ContentDetector

        video = open_video(str(source_path))
        video.seek(start)
        manager = SceneManager()
        manager.add_detector(ContentDetector(threshold=SCENE_THRESHOLD))
        manager.detect_scenes(video, end_time=end, show_progress=False)
        detected = manager.get_scene_list(start_in_scene=True)
    except Exception as error:
        raise ReframeError("Scene detection could not be completed.") from error

    cut_points = [start]
    for scene_start, _scene_end in detected:
        scene_time = float(scene_start.get_seconds())
        if start + 0.01 < scene_time < end - 0.01:
            cut_points.append(scene_time)
    cut_points.append(end)
    cut_points = sorted(set(round(value, 6) for value in cut_points))
    scenes = [Scene(left, right) for left, right in zip(cut_points, cut_points[1:]) if right - left > 0.01]
    return scenes or [Scene(start, end)]


class MediaPipeFaceDetector:
    """A bundled, local MediaPipe BlazeFace detector used while rendering previews."""

    def __init__(self, model_path: Path | None = None) -> None:
        self._model_path = model_path or _default_model_path()
        self._detector: object | None = None

    def __enter__(self) -> "MediaPipeFaceDetector":
        self._ensure_detector()
        return self

    def __exit__(self, _exc_type: object, _exc_value: object, _traceback: object) -> None:
        self.close()

    def close(self) -> None:
        close = getattr(self._detector, "close", None)
        if callable(close):
            close()
        self._detector = None

    def detect_rgb(self, frame: object) -> list[FaceBox]:
        detector = self._ensure_detector()
        try:
            import mediapipe as mp

            image = mp.Image(image_format=mp.ImageFormat.SRGB, data=frame)
            result = detector.detect(image)
            faces: list[FaceBox] = []
            for detection in result.detections:
                box = detection.bounding_box
                categories = getattr(detection, "categories", ())
                confidence = float(getattr(categories[0], "score", 0.0)) if categories else 0.0
                faces.append(
                    FaceBox(
                        x=float(box.origin_x),
                        y=float(box.origin_y),
                        width=float(box.width),
                        height=float(box.height),
                        confidence=confidence,
                    )
                )
            return faces
        except Exception as error:
            raise ReframeError("Face detection could not be completed.") from error

    def _ensure_detector(self) -> object:
        if self._detector is not None:
            return self._detector
        if not self._model_path.is_file():
            raise ReframeError("The bundled local face detector is unavailable.")
        try:
            import mediapipe as mp
            from mediapipe.tasks.python import vision

            options = vision.FaceDetectorOptions(
                base_options=mp.tasks.BaseOptions(model_asset_path=str(self._model_path)),
                min_detection_confidence=MIN_FACE_CONFIDENCE,
            )
            self._detector = vision.FaceDetector.create_from_options(options)
            return self._detector
        except Exception as error:
            raise ReframeError("The local face detector could not be prepared.") from error


def sample_scene_frames(source_path: Path, scene: Scene, detector: FaceDetector) -> list[FaceSample]:
    """Read four source frames per second for one scene and run local face detection."""

    try:
        import cv2
    except ImportError as error:
        raise ReframeError("The local video frame reader is unavailable.") from error

    capture = cv2.VideoCapture(str(source_path))
    if not capture.isOpened():
        capture.release()
        raise ReframeError("The local source video could not be read for framing.")

    samples: list[FaceSample] = []
    step = 1.0 / SAMPLE_FPS
    try:
        sample_time = scene.start
        while sample_time < scene.end - 0.0001:
            capture.set(cv2.CAP_PROP_POS_MSEC, sample_time * 1000)
            ok, frame = capture.read()
            if not ok:
                raise ReframeError("A source frame could not be read for framing.")
            rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            samples.append(FaceSample(time=sample_time, faces=tuple(detector.detect_rgb(rgb_frame))))
            sample_time += step
    finally:
        capture.release()
    return samples


def analyze_framing(
    source_path: Path,
    candidate: ClipCandidate,
    source: SourceInfo,
    *,
    scene_detector: SceneDetector = detect_candidate_scenes,
    frame_sampler: FrameSampler = sample_scene_frames,
    face_detector: FaceDetector | None = None,
    progress: FramingProgress | None = None,
    cancellation_requested: CancellationCheck | None = None,
) -> FramingPlan:
    """Analyze bounded windows and retain the existing safe framing decision."""

    fallback = _fit_blur_plan(source)
    crop_width = int(round(source.height * 9 / 16))
    if source.width < crop_width:
        return fallback

    owns_detector = face_detector is None
    detector = face_detector or MediaPipeFaceDetector()
    try:
        if owns_detector and isinstance(detector, MediaPipeFaceDetector):
            detector.__enter__()
        windows = framing_windows(candidate.start, candidate.end)
        scene_crops: list[SceneCrop] = []
        for window_index, window in enumerate(windows, start=1):
            if cancellation_requested is not None and cancellation_requested():
                raise ReframeCancelled("The local framing operation was cancelled.")
            scenes = scene_detector(source_path, window.start, window.end)
            for scene in scenes:
                if scene.start < window.start - 0.01 or scene.end > window.end + 0.01:
                    raise ReframeError("Scene detection returned data outside its bounded work unit.")
                samples = frame_sampler(source_path, scene, detector)
                crop = _dominant_scene_crop(samples, scene, source.width, source.height, crop_width)
                if crop is None:
                    if progress is not None:
                        progress(window_index, len(windows), window)
                    return fallback
                scene_crops.append(crop)
            if progress is not None:
                progress(window_index, len(windows), window)
        if not scene_crops:
            return fallback
        return FramingPlan(
            mode=FramingMode.TRACKED_CROP,
            source_width=source.width,
            source_height=source.height,
            crop_width=crop_width,
            scene_crops=tuple(scene_crops),
        )
    except ReframeCancelled:
        raise
    except ReframeError:
        return fallback
    finally:
        if owns_detector and isinstance(detector, MediaPipeFaceDetector):
            detector.close()


def framing_windows(start: float, end: float) -> list[Scene]:
    """Partition one candidate into stable scene/face-analysis work units."""

    if not math.isfinite(start) or not math.isfinite(end) or start < 0 or start >= end:
        raise ReframeError("Candidate scene boundaries are invalid.")
    count = max(1, math.ceil((end - start) / FRAMING_WINDOW_SECONDS))
    return [
        Scene(
            start=round(start + index * FRAMING_WINDOW_SECONDS, 6),
            end=round(min(end, start + (index + 1) * FRAMING_WINDOW_SECONDS), 6),
        )
        for index in range(count)
    ]


def _dominant_scene_crop(
    samples: list[FaceSample],
    scene: Scene,
    source_width: int,
    source_height: int,
    crop_width: int,
) -> SceneCrop | None:
    if not samples:
        return None
    qualifying = [tuple(face for face in sample.faces if _qualifies(face)) for sample in samples]
    single_count = sum(len(faces) == 1 for faces in qualifying)
    second_face_count = sum(len(faces) >= 2 for faces in qualifying)
    if single_count / len(samples) < DOMINANT_FACE_RATIO:
        return None
    if second_face_count / len(samples) > MAX_SECOND_FACE_RATIO:
        return None

    crop_center: float | None = None
    previous_face_center: float | None = None
    keyframes: list[CropKeyframe] = []
    for sample, faces in zip(samples, qualifying):
        if not faces:
            continue
        face = _associated_face(faces, previous_face_center)
        if previous_face_center is not None and abs(face.center_x - previous_face_center) > source_width * MAX_ASSOCIATION_JUMP_RATIO:
            return None
        previous_face_center = face.center_x
        if not _safe_face_position(face, source_width, source_height, crop_width):
            return None
        target = _apply_deadband(face.center_x, crop_center, crop_width)
        if crop_center is None:
            crop_center = target
        else:
            smoothed = crop_center + SMOOTHING_ALPHA * (target - crop_center)
            maximum_step = source_width * MAX_TARGET_MOVEMENT_RATIO
            crop_center += max(-maximum_step, min(maximum_step, smoothed - crop_center))
        crop_x = _clamp(crop_center - crop_width / 2, 0.0, float(source_width - crop_width))
        keyframes.append(CropKeyframe(time=sample.time, x=crop_x))

    if not keyframes:
        return None
    if keyframes[0].time > scene.start:
        keyframes.insert(0, CropKeyframe(time=scene.start, x=keyframes[0].x))
    if keyframes[-1].time < scene.end:
        keyframes.append(CropKeyframe(time=scene.end, x=keyframes[-1].x))
    return SceneCrop(scene=scene, keyframes=tuple(keyframes))


def _associated_face(faces: tuple[FaceBox, ...], previous_center: float | None) -> FaceBox:
    if previous_center is None:
        return max(faces, key=lambda face: face.confidence)
    return min(faces, key=lambda face: abs(face.center_x - previous_center))


def _safe_face_position(face: FaceBox, source_width: int, source_height: int, crop_width: int) -> bool:
    return (
        face.width > 0
        and face.height > 0
        and face.x >= 0
        and face.x + face.width <= source_width
        and face.y >= 0
        and face.y + face.height <= source_height
        and face.width <= crop_width
    )


def _qualifies(face: FaceBox) -> bool:
    return face.confidence >= MIN_FACE_CONFIDENCE and face.width > 0 and face.height > 0


def _apply_deadband(face_center: float, prior_crop_center: float | None, crop_width: int) -> float:
    if prior_crop_center is None:
        return face_center
    half_deadband = crop_width * SAFE_ZONE_RATIO / 2
    if prior_crop_center - half_deadband <= face_center <= prior_crop_center + half_deadband:
        return prior_crop_center
    return face_center


def _fit_blur_plan(source: SourceInfo) -> FramingPlan:
    return FramingPlan(
        mode=FramingMode.FIT_BLUR,
        source_width=source.width,
        source_height=source.height,
    )


def _clamp(value: float, lower: float, upper: float) -> float:
    return max(lower, min(upper, value))


def _default_model_path() -> Path:
    return Path(__file__).resolve().parent / "assets" / "blaze_face_short_range.tflite"
