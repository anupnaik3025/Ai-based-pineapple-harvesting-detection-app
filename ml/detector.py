"""Offline Vision AI engine for Pineapple Detection & 4-Stage Harvest Readiness Grading.

Pipeline:
1. EXIF-safe RGB normalization & optional resize for bounding-box inference.
2. Stage 1 (Detection & Non-Pineapple Guard):
   - YOLOv8-Worldv2 proposes candidate pineapple/fruit bounding boxes.
   - Each proposal is verified by the calibrated Pineapple Gate (MobileCLIP-S1 +
     MobileNetV3 ImageNet-1K class 953) to eliminate false positives (bananas,
     lemons, oranges, jackfruits, leaves, hands, backgrounds).
   - If YOLO-World proposes no boxes (e.g. tight macro shot), a center/full-frame
     gate check rescues verified close-up pineapples while preserving non-pineapple rejection.
3. Stage 2 (4-Stage Harvest Grading):
   - Inside each verified pineapple crop, extracts MobileCLIP visual semantics +
     botanical fruit-body vs crown features (`ml.features`).
   - Combines zero-shot maturity prototypes, calibrated ripeness head, and shell
     color-wave features to classify into UNRIPE, ALMOST_READY, READY_TO_HARVEST,
     or OVERRIPE with confidence probabilities and agricultural guidance.
"""
from __future__ import annotations

import io
import os
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import open_clip
import torch
import torchvision
from PIL import Image, ImageOps
from ultralytics import YOLO

from backend.config import MODELS_DIR, STAGE_METADATA, STAGE_ORDER
from ml.features import extract_botanical_features
from ml.prepare_and_train import (
    YOLO_CLASSES,
    _score_ripeness_ensemble,
    build_ripeness_prototypes,
    compute_image_signature,
)


class PineappleHarvestDetector:
    """Self-contained offline Vision AI detector and ripeness grader."""

    def __init__(self, models_dir: Path = MODELS_DIR) -> None:
        self.models_dir = Path(models_dir)
        torch.set_num_threads(max(2, min(8, os.cpu_count() or 4)))

        artifact_path = self.models_dir / "pineapple_vision_artifacts.joblib"
        if not artifact_path.exists():
            raise FileNotFoundError(
                f"Calibrated artifacts missing at {artifact_path}. Run `python -m ml.prepare_and_train` first."
            )
        artifacts = joblib.load(artifact_path)
        self.gate_pipeline = artifacts["gate_pipeline"]
        self.ripeness_pipeline = artifacts["ripeness_pipeline"]
        self.ripeness_prototypes: np.ndarray = artifacts["ripeness_prototypes"]
        self.training_metrics: dict[str, Any] = artifacts.get("metrics", {})

        yolo_path = self.models_dir / "yolov8s-worldv2.pt"
        if not yolo_path.exists():
            from huggingface_hub import hf_hub_download

            hf_hub_download(
                repo_id="Bingsu/yolo-world-mirror",
                filename="yolov8s-worldv2.pt",
                local_dir=str(self.models_dir),
            )
        self.yolo = YOLO(str(yolo_path))
        self.yolo.set_classes(YOLO_CLASSES)

        self.clip_model, _, self.clip_preprocess = open_clip.create_model_and_transforms(
            "MobileCLIP-S1",
            pretrained="datacompdr",
            cache_dir=str(self.models_dir),
        )
        self.clip_model.eval()
        if self.ripeness_prototypes is None:
            tokenizer = open_clip.get_tokenizer("MobileCLIP-S1")
            self.ripeness_prototypes = build_ripeness_prototypes(self.clip_model, tokenizer)

        weights = torchvision.models.MobileNet_V3_Large_Weights.DEFAULT
        self.mnv3 = torchvision.models.mobilenet_v3_large(weights=weights)
        self.mnv3.eval()
        self.mnv3_tf = weights.transforms()

    @staticmethod
    def load_image(source: bytes | Image.Image | Path | str) -> Image.Image:
        """Decode bytes/path/PIL image and apply EXIF orientation."""
        if isinstance(source, Image.Image):
            img = source
        elif isinstance(source, (bytes, bytearray)):
            img = Image.open(io.BytesIO(source))
        else:
            img = Image.open(source)
        return ImageOps.exif_transpose(img).convert("RGB")

    def _gate_score(self, img: Image.Image) -> tuple[float, np.ndarray, float]:
        """Return (pineapple_probability, clip_embedding, mobilenet_pineapple_prob)."""
        emb, mnv_p = compute_image_signature(
            img,
            self.clip_model,
            self.clip_preprocess,
            self.mnv3,
            self.mnv3_tf,
        )
        gate_prob = float(self.gate_pipeline.predict_proba([np.concatenate([emb, [mnv_p]])])[0][1])
        return gate_prob, emb, mnv_p

    @staticmethod
    def _nms_boxes(
        candidates: list[tuple[tuple[int, int, int, int], float, np.ndarray]],
        iou_thresh: float = 0.48,
    ) -> list[tuple[tuple[int, int, int, int], float, np.ndarray]]:
        """Suppress overlapping verified pineapple detections."""
        if len(candidates) <= 1:
            return candidates
        ordered = sorted(candidates, key=lambda c: c[1], reverse=True)
        kept: list[tuple[tuple[int, int, int, int], float, np.ndarray]] = []
        for cand in ordered:
            bx1, by1, bx2, by2 = cand[0]
            area_b = max(1, (bx2 - bx1) * (by2 - by1))
            overlap = False
            for k in kept:
                kx1, ky1, kx2, ky2 = k[0]
                ix1, iy1 = max(bx1, kx1), max(by1, ky1)
                ix2, iy2 = min(bx2, kx2), min(by2, ky2)
                if ix2 > ix1 and iy2 > iy1:
                    inter = (ix2 - ix1) * (iy2 - iy1)
                    area_k = max(1, (kx2 - kx1) * (ky2 - ky1))
                    if inter / min(area_b, area_k) > iou_thresh:
                        overlap = True
                        break
            if not overlap:
                kept.append(cand)
        return kept

    def _grade_crop(
        self,
        crop: Image.Image,
        clip_emb: np.ndarray,
    ) -> tuple[str, dict[str, float], Any, str]:
        """Grade a verified pineapple crop into one of the 4 maturity stages."""
        bot = extract_botanical_features(crop)
        bot_dict = bot.to_dict()

        ens_probs = _score_ripeness_ensemble(clip_emb, self.ripeness_prototypes, bot_dict)
        head_probs = self.ripeness_pipeline.predict_proba(
            [np.concatenate([clip_emb, bot.feature_vector])]
        )[0]
        fused = 0.56 * ens_probs + 0.44 * head_probs
        fused = fused / fused.sum()

        stage_probs = {
            stage: round(float(fused[idx]), 4) for idx, stage in enumerate(STAGE_ORDER)
        }
        best_idx = int(np.argmax(fused))
        stage_code = STAGE_ORDER[best_idx]

        # Build agronomic visual reasoning grounded in extracted measurements
        yellow = bot_dict["yellowing_pct"]
        green = bot_dict["green_shell_pct"]
        amber = bot_dict["amber_brown_pct"]
        base_g = bot_dict["base_golden_pct"]
        top_g = bot_dict["top_golden_pct"]
        crown = bot_dict["crown_freshness_pct"]

        if stage_code == "READY_TO_HARVEST":
            explanation = (
                f"The pineapple looks golden yellow ({yellow:.0f}% shell color) with a fresh top ({crown:.0f}%), "
                "meaning it has reached peak sweetness and is ready to pick today."
            )
        elif stage_code == "ALMOST_READY":
            explanation = (
                f"It is starting to turn yellow near the bottom ({base_g:.0f}%) while staying greener at the top ({top_g:.0f}%). "
                "Wait about 3 to 7 days before picking for best sweetness."
            )
        elif stage_code == "UNRIPE":
            explanation = (
                f"The shell is still mostly green ({green:.0f}% green, {yellow:.0f}% yellow). "
                "It needs about 10 to 21 more days on the plant before harvesting."
            )
        else:
            explanation = (
                f"The shell looks dark amber-brown ({amber:.0f}%) with a drier top ({crown:.0f}%), "
                "showing it is past peak ripeness. Pick now for juice or immediate use."
            )

        return stage_code, stage_probs, bot, explanation

    def analyze(
        self,
        source: bytes | Image.Image | Path | str,
        *,
        source_type: str = "upload",
    ) -> dict[str, Any]:
        """Run full pineapple detection and 4-stage harvest readiness grading."""
        t0 = time.perf_counter()
        img = self.load_image(source)
        w, h = img.size

        # 1. Propose bounding boxes with YOLOv8-Worldv2 (classes 0,1,2 = pineapple / fruit)
        y_res = self.yolo.predict(img, imgsz=416, conf=0.07, iou=0.45, max_det=6, verbose=False)[0]
        verified: list[tuple[tuple[int, int, int, int], float, np.ndarray]] = []

        for box in y_res.boxes:
            cls_id = int(box.cls[0])
            if cls_id not in (0, 1, 2):
                continue
            x1, y1, x2, y2 = [int(round(v)) for v in box.xyxy[0].tolist()]
            x1, y1 = max(0, x1), max(0, y1)
            x2, y2 = min(w, x2), min(h, y2)
            if (x2 - x1) < 32 or (y2 - y1) < 32:
                continue
            crop = img.crop((x1, y1, x2, y2))
            gate_prob, emb, _ = self._gate_score(crop)
            # Tight gate threshold eliminates false positives (bananas, jackfruit, leaves)
            if gate_prob >= 0.56:
                verified.append(((x1, y1, x2, y2), gate_prob, emb))

        verified = self._nms_boxes(verified)

        # 2. Macro / close-up fallback if YOLO-World missed tight single-fruit framing
        if not verified:
            full_prob, full_emb, mnv_p = self._gate_score(img)
            if full_prob >= 0.64 or (full_prob >= 0.45 and mnv_p >= 0.25):
                margin_x, margin_y = int(w * 0.05), int(h * 0.04)
                verified.append(
                    (
                        (margin_x, margin_y, w - margin_x, h - margin_y),
                        max(full_prob, min(0.99, mnv_p + 0.35)),
                        full_emb,
                    )
                )
            else:
                # Center crop rescue for cluttered backgrounds
                cx0, cy0, cx1, cy1 = int(w * 0.16), int(h * 0.12), int(w * 0.84), int(h * 0.88)
                center_crop = img.crop((cx0, cy0, cx1, cy1))
                c_prob, c_emb, c_mnv = self._gate_score(center_crop)
                if c_prob >= 0.68 or (c_prob >= 0.50 and c_mnv >= 0.30):
                    verified.append(((cx0, cy0, cx1, cy1), c_prob, c_emb))

        detections: list[dict[str, Any]] = []
        for idx, ((x1, y1, x2, y2), p_conf, emb) in enumerate(verified, start=1):
            crop = img.crop((x1, y1, x2, y2))
            stage_code, stage_probs, bot, explanation = self._grade_crop(crop, emb)
            meta = STAGE_METADATA[stage_code]
            detections.append(
                {
                    "detection_id": idx,
                    "bbox": {
                        "x1": round(x1 / max(1, w), 4),
                        "y1": round(y1 / max(1, h), 4),
                        "x2": round(x2 / max(1, w), 4),
                        "y2": round(y2 / max(1, h), 4),
                    },
                    "pineapple_confidence": round(float(p_conf), 4),
                    "stage_code": stage_code,
                    "stage_label": meta["label"],
                    "harvest_decision": meta["harvest_decision"],
                    "is_harvestable": bool(meta["is_harvestable"]),
                    "badge_tone": meta["badge_tone"],
                    "ripeness_confidence": round(float(stage_probs[stage_code]), 4),
                    "stage_probabilities": stage_probs,
                    "harvest_window": meta["harvest_window"],
                    "storage_guidance": meta["storage_guidance"],
                    "visual_indicators": meta["visual_indicators"],
                    "explanation": explanation,
                    "botanical": bot.to_dict(),
                }
            )

        elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 1)
        now_iso = datetime.now(timezone.utc).isoformat()

        if not detections:
            full_prob, _, _ = self._gate_score(img)
            none_meta = STAGE_METADATA["NOT_PINEAPPLE"]
            return {
                "scan_id": None,
                "timestamp": now_iso,
                "source_type": source_type,
                "image_width": w,
                "image_height": h,
                "inference_ms": elapsed_ms,
                "pineapple_detected": False,
                "pineapple_count": 0,
                "ready_count": 0,
                "overall_stage_code": "NOT_PINEAPPLE",
                "overall_stage_label": none_meta["label"],
                "overall_harvest_decision": none_meta["harvest_decision"],
                "overall_badge_tone": none_meta["badge_tone"],
                "overall_confidence": round(float(1.0 - full_prob), 4),
                "summary": "No pineapple fruit was confirmed in this frame. Point the camera clearly at a pineapple or upload another photo.",
                "detections": [],
                "model_info": {
                    "detector": "YOLOv8s-Worldv2 + MobileCLIP-S1 + MobileNetV3-ImageNet1k",
                    "gate_cv_accuracy": self.training_metrics.get("gate_cv_accuracy"),
                },
            }

        ready_list = [d for d in detections if d["stage_code"] == "READY_TO_HARVEST"]
        # Pick primary headline fruit (prioritize Ready to Harvest, else highest confidence)
        headline = max(
            detections,
            key=lambda d: (d["stage_code"] == "READY_TO_HARVEST", d["ripeness_confidence"]),
        )

        if len(detections) == 1:
            summary = f"1 pineapple detected: {headline['stage_label']} ({headline['ripeness_confidence']*100:.0f}% confidence). {headline['harvest_window']}."
        else:
            summary = (
                f"{len(detections)} pineapples detected ({len(ready_list)} ready to harvest). "
                f"Primary verdict: {headline['stage_label']}."
            )

        return {
            "scan_id": None,
            "timestamp": now_iso,
            "source_type": source_type,
            "image_width": w,
            "image_height": h,
            "inference_ms": elapsed_ms,
            "pineapple_detected": True,
            "pineapple_count": len(detections),
            "ready_count": len(ready_list),
            "overall_stage_code": headline["stage_code"],
            "overall_stage_label": headline["stage_label"],
            "overall_harvest_decision": headline["harvest_decision"],
            "overall_badge_tone": headline["badge_tone"],
            "overall_confidence": headline["ripeness_confidence"],
            "summary": summary,
            "detections": detections,
            "model_info": {
                "detector": "YOLOv8s-Worldv2 + MobileCLIP-S1 + MobileNetV3-ImageNet1k",
                "gate_cv_accuracy": self.training_metrics.get("gate_cv_accuracy"),
            },
        }


_DETECTOR_SINGLETON: PineappleHarvestDetector | None = None


def get_detector() -> PineappleHarvestDetector:
    """Return cached singleton detector instance."""
    global _DETECTOR_SINGLETON
    if _DETECTOR_SINGLETON is None:
        _DETECTOR_SINGLETON = PineappleHarvestDetector()
    return _DETECTOR_SINGLETON
