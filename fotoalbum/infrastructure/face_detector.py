"""Thread-safe local OpenCV YuNet face detector (no identity embeddings)."""

from __future__ import annotations

import contextlib
import threading
from pathlib import Path
from typing import Any

from PIL import Image

from fotoalbum.domain.cloud_files import is_cloud_only_file
from fotoalbum.domain.face_models import DetectedFace

from .heif_support import IMAGE_DECODE_ERRORS

_MAX_DETECTION_SIDE: int = 480
_DEFAULT_SCORE_THRESHOLD: float = 0.55
_DEFAULT_NMS_THRESHOLD: float = 0.30
_EXIF_ORIENTATION_TAG: int = 0x0112
_TRANSPOSE_MAP: dict[int, tuple[Image.Transpose, ...]] = {
    2: (Image.Transpose.FLIP_LEFT_RIGHT,),
    3: (Image.Transpose.ROTATE_180,),
    4: (Image.Transpose.FLIP_TOP_BOTTOM,),
    5: (Image.Transpose.FLIP_LEFT_RIGHT, Image.Transpose.ROTATE_90),
    6: (Image.Transpose.ROTATE_270,),
    7: (Image.Transpose.FLIP_LEFT_RIGHT, Image.Transpose.ROTATE_270),
    8: (Image.Transpose.ROTATE_90,),
}
_CV2_CONFIG_LOCK = threading.Lock()
_CV2_CONFIGURED = False


def _configure_opencv_once(cv2_mod: Any) -> None:
    """Set OpenCV to 1 internal thread per worker and silence DNN warnings."""
    global _CV2_CONFIGURED
    with _CV2_CONFIG_LOCK:
        if _CV2_CONFIGURED:
            return
        cv2_mod.setNumThreads(1)
        with contextlib.suppress(Exception):
            cv2_mod.utils.logging.setLogLevel(cv2_mod.utils.logging.LOG_LEVEL_ERROR)
        _CV2_CONFIGURED = True


def _apply_orientation(image: Image.Image, orientation: int) -> Image.Image:
    result = image
    for operation in _TRANSPOSE_MAP.get(orientation, ()):
        result = result.transpose(operation)
    return result


def _resize_to_max_side(image: Any, cv2_mod: Any) -> Any:
    height, width = int(image.shape[0]), int(image.shape[1])
    largest = max(width, height)
    if largest <= _MAX_DETECTION_SIDE or largest <= 0:
        return image
    scale = _MAX_DETECTION_SIDE / float(largest)
    new_w = max(1, round(width * scale))
    new_h = max(1, round(height * scale))
    return cv2_mod.resize(image, (new_w, new_h), interpolation=cv2_mod.INTER_AREA)


class YuNetFaceDetector:
    """Detect faces locally using OpenCV's bundled MIT-licensed YuNet ONNX model."""

    def __init__(
        self,
        model_path: Path,
        *,
        score_threshold: float = _DEFAULT_SCORE_THRESHOLD,
        nms_threshold: float = _DEFAULT_NMS_THRESHOLD,
    ) -> None:
        """Store model configuration; per-thread detectors initialize lazily."""
        self._model_path = model_path
        self._score_threshold = score_threshold
        self._nms_threshold = nms_threshold
        self._local = threading.local()

    def _get_detector(self, cv2_mod: Any) -> Any:
        _configure_opencv_once(cv2_mod)
        detector = getattr(self._local, "detector", None)
        if detector is None:
            if not self._model_path.is_file():
                raise FileNotFoundError(
                    f"Missing face detection model: {self._model_path}"
                )
            detector = cv2_mod.FaceDetectorYN.create(
                str(self._model_path),
                "",
                (320, 320),
                self._score_threshold,
                self._nms_threshold,
                5000,
            )
            self._local.detector = detector
        return detector

    def _detect_bgr_image(self, image: Any, cv2_mod: Any) -> tuple[DetectedFace, ...]:
        if image is None or getattr(image, "size", 0) == 0:
            return ()
        resized = _resize_to_max_side(image, cv2_mod)
        height, width = int(resized.shape[0]), int(resized.shape[1])
        if width <= 0 or height <= 0:
            return ()
        detector = self._get_detector(cv2_mod)
        detector.setInputSize((width, height))
        _ok, faces = detector.detect(resized)
        if faces is None or len(faces) == 0:
            return ()

        results: list[DetectedFace] = []
        img_area = float(width * height)
        for row in faces:
            box_w = max(0.0, float(row[2]))
            box_h = max(0.0, float(row[3]))
            confidence = max(0.0, min(1.0, float(row[14])))
            if box_w <= 0.0 or box_h <= 0.0:
                continue
            rel_w = min(1.0, box_w / float(width))
            rel_h = min(1.0, box_h / float(height))
            rel_area = min(1.0, (box_w * box_h) / img_area)
            results.append(
                DetectedFace(
                    confidence=confidence,
                    rel_width=rel_w,
                    rel_height=rel_h,
                    rel_area=rel_area,
                )
            )
        return tuple(results)

    def detect_faces_from_bytes(self, image_bytes: bytes) -> tuple[DetectedFace, ...]:
        """Decode ``image_bytes`` and return normalized face boxes."""
        if not image_bytes:
            return ()
        import cv2
        import numpy as np

        buffer = np.frombuffer(image_bytes, dtype=np.uint8)
        image = cv2.imdecode(buffer, cv2.IMREAD_COLOR)
        return self._detect_bgr_image(image, cv2)

    def detect_faces_from_path(self, path: Path) -> tuple[DetectedFace, ...]:
        """Open a local image with EXIF orientation and return face boxes."""
        if is_cloud_only_file(path) or not path.is_file():
            return ()
        import cv2
        import numpy as np

        try:
            with Image.open(path) as opened:
                orientation = int(opened.getexif().get(_EXIF_ORIENTATION_TAG, 1))
                if hasattr(opened, "draft"):
                    opened.draft("RGB", (_MAX_DETECTION_SIDE, _MAX_DETECTION_SIDE))
                # Shrink before rotating to avoid transposing full 12+ MP bitmaps.
                opened.thumbnail(
                    (_MAX_DETECTION_SIDE, _MAX_DETECTION_SIDE),
                    Image.Resampling.BILINEAR,
                )
                oriented = _apply_orientation(opened, orientation)
                if oriented.mode != "RGB":
                    oriented = oriented.convert("RGB")
                rgb = np.asarray(oriented)
        except IMAGE_DECODE_ERRORS:
            return ()
        bgr = cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)
        return self._detect_bgr_image(bgr, cv2)
