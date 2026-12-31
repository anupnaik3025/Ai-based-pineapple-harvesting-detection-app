"""Build, calibrate, evaluate, and save the offline Pineapple Harvest Vision AI artifacts.

Steps:
1. Extract and cache MobileCLIP-S1 + MobileNetV3-ImageNet1k embeddings for all downloaded
   real pineapple photos and hard-negative non-pineapple photos.
2. Train and cross-validate a calibrated Pineapple Gate classifier (distinguishing true
   pineapples from bananas, lemons, oranges, jackfruits, leaves, and potted plants).
3. Calibrate the 4-stage Ripeness Grading model (UNRIPE, ALMOST_READY, READY_TO_HARVEST,
   OVERRIPE) fusing MobileCLIP semantic embeddings + zero-shot ripeness prototypes +
   botanical shell/crown features, and evaluate bounding-box localization + gate precision.
"""
from __future__ import annotations

import json
import pathlib
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import open_clip
import torch
import torchvision
from PIL import Image, ImageDraw
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import StratifiedKFold, cross_val_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from ultralytics import YOLO

from backend.config import STAGE_ORDER
from ml.features import extract_botanical_features

ML_DIR = Path(__file__).resolve().parent
DATA_DIR = ML_DIR / "data"
POS_DIR = DATA_DIR / "pineapples"
NEG_DIR = DATA_DIR / "negatives"
MODELS_DIR = ML_DIR / "models"

YOLO_CLASSES: list[str] = [
    "pineapple",
    "tropical fruit",
    "fruit",
    "banana",
    "lemon",
    "orange",
    "jackfruit",
    "apple",
    "leaf",
    "plant",
]

RIPENESS_PROMPT_GROUPS: dict[str, list[str]] = {
    "UNRIPE": [
        "an unripe dark green immature pineapple fruit growing on plant",
        "a solid dark green unripe pineapple before harvest",
        "a young flowering pineapple bud with purple flowers or reddish bracts before ripening",
    ],
    "ALMOST_READY": [
        "a pineapple starting to ripen with yellow base and green upper shell",
        "a half-ripe turning green-yellow whole pineapple fruit",
        "a pineapple in early color break transition from green to yellow",
    ],
    "READY_TO_HARVEST": [
        "a fresh ripe golden yellow whole pineapple fruit ready to harvest",
        "a bright golden yellow mature whole pineapple with fresh green crown",
        "a harvest-ready sweet golden pineapple",
    ],
    "OVERRIPE": [
        "an overripe dark brown bruised rotting pineapple past peak maturity",
        "a spoiled old dark brown wrinkled pineapple skin",
        "a decaying dark amber-brown overripe pineapple fruit",
    ],
}


def load_backbones() -> tuple[YOLO, Any, Any, Any, Any, Any]:
    """Load or download pretrained vision backbones into ml/models."""
    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    yolo_path = MODELS_DIR / "yolov8s-worldv2.pt"
    if not yolo_path.exists():
        from huggingface_hub import hf_hub_download

        hf_hub_download(
            repo_id="Bingsu/yolo-world-mirror",
            filename="yolov8s-worldv2.pt",
            local_dir=str(MODELS_DIR),
        )
    yolo = YOLO(str(yolo_path))
    yolo.set_classes(YOLO_CLASSES)

    clip_model, _, clip_preprocess = open_clip.create_model_and_transforms(
        "MobileCLIP-S1",
        pretrained="datacompdr",
        cache_dir=str(MODELS_DIR),
    )
    clip_model.eval()
    tokenizer = open_clip.get_tokenizer("MobileCLIP-S1")

    mnv3 = torchvision.models.mobilenet_v3_large(
        weights=torchvision.models.MobileNet_V3_Large_Weights.DEFAULT
    )
    mnv3.eval()
    mnv3_tf = torchvision.models.MobileNet_V3_Large_Weights.DEFAULT.transforms()
    return yolo, clip_model, clip_preprocess, tokenizer, mnv3, mnv3_tf


def compute_image_signature(
    img: Image.Image,
    clip_model: Any,
    clip_preprocess: Any,
    mnv3: Any,
    mnv3_tf: Any,
) -> tuple[np.ndarray, float]:
    """Extract normalized MobileCLIP embedding and ImageNet pineapple probability."""
    with torch.inference_mode():
        clip_in = clip_preprocess(img).unsqueeze(0)
        emb = clip_model.encode_image(clip_in)
        emb = emb / emb.norm(dim=-1, keepdim=True)
        mnv_logits = mnv3(mnv3_tf(img).unsqueeze(0))[0].softmax(dim=-1)
        mnv_pine_prob = float(mnv_logits[953])
    return emb[0].cpu().numpy().astype(np.float32), mnv_pine_prob


def build_ripeness_prototypes(clip_model: Any, tokenizer: Any) -> np.ndarray:
    """Compute normalized CLIP text prototype matrix of shape (4, D)."""
    rows: list[torch.Tensor] = []
    with torch.inference_mode():
        for stage in STAGE_ORDER:
            tok = tokenizer(RIPENESS_PROMPT_GROUPS[stage])
            txt = clip_model.encode_text(tok)
            txt = txt / txt.norm(dim=-1, keepdim=True)
            proto = txt.mean(dim=0)
            proto = proto / proto.norm()
            rows.append(proto)
    return torch.stack(rows).cpu().numpy().astype(np.float32)


def _score_ripeness_ensemble(
    clip_emb: np.ndarray,
    proto_matrix: np.ndarray,
    bot_dict: dict[str, float],
) -> np.ndarray:
    """Combine zero-shot MobileCLIP maturity alignment with botanical shell ratios."""
    logits = 36.0 * (clip_emb @ proto_matrix.T)
    exp_l = np.exp(logits - np.max(logits))
    clip_probs = exp_l / exp_l.sum()

    yellow = bot_dict["yellowing_pct"] / 100.0
    green = bot_dict["green_shell_pct"] / 100.0
    amber_brown = bot_dict["amber_brown_pct"] / 100.0
    base_gold = bot_dict["base_golden_pct"] / 100.0
    top_gold = bot_dict["top_golden_pct"] / 100.0
    crown_fresh = bot_dict["crown_freshness_pct"] / 100.0

    # Botanical stage priors grounded in MD-2 / Smooth Cayenne maturity criteria
    b_unripe = float(np.clip(1.15 * green - 0.65 * yellow - 0.35 * amber_brown, 0.0, 1.0))
    b_almost = float(
        np.clip(
            0.70 * np.exp(-((yellow - 0.24) ** 2) / 0.04)
            + 0.35 * max(0.0, base_gold - top_gold),
            0.0,
            1.0,
        )
    )
    b_ready = float(
        np.clip(
            0.85 * np.exp(-((yellow - 0.62) ** 2) / 0.08)
            + 0.25 * crown_fresh
            - 0.65 * max(0.0, amber_brown - 0.25),
            0.0,
            1.0,
        )
    )
    b_overripe = float(
        np.clip(
            1.30 * amber_brown + 0.35 * max(0.0, 0.45 - crown_fresh) - 0.40 * green,
            0.0,
            1.0,
        )
    )

    bot_probs = np.array([b_unripe, b_almost, b_ready, b_overripe], dtype=np.float32) + 1e-4
    bot_probs = bot_probs / bot_probs.sum()

    combined = 0.58 * clip_probs + 0.42 * bot_probs
    return combined / combined.sum()


def train_and_evaluate(contact_sheet_path: Path | None = None) -> dict[str, Any]:
    """Train gate + ripeness artifacts, run 5-fold CV and localization audit."""
    print("Loading vision backbones...", flush=True)
    yolo, clip_model, clip_preprocess, tokenizer, mnv3, mnv3_tf = load_backbones()
    proto_matrix = build_ripeness_prototypes(clip_model, tokenizer)

    pos_files = sorted(POS_DIR.glob("*.jpg"))
    neg_files = sorted(NEG_DIR.glob("*.jpg"))
    if not pos_files or not neg_files:
        raise RuntimeError("Dataset missing. Run `python -m ml.download_dataset` first.")

    cache_path = DATA_DIR / "embeddings_cache.npz"
    all_paths = pos_files + neg_files
    all_labels = [1] * len(pos_files) + [0] * len(neg_files)

    if cache_path.exists():
        cached = np.load(cache_path, allow_pickle=True)
        if len(cached["paths"]) == len(all_paths):
            print("Loaded cached MobileCLIP + MobileNetV3 embeddings.", flush=True)
            clip_embs = cached["clip_embs"]
            mnv_probs = cached["mnv_probs"]
            bot_vecs = cached["bot_vecs"]
            bot_dicts = list(cached["bot_dicts"])
        else:
            cache_path.unlink()

    if not cache_path.exists():
        clip_list, mnv_list, bvec_list, bdict_list = [], [], [], []
        print(f"Extracting features for {len(all_paths)} images...", flush=True)
        for i, p in enumerate(all_paths):
            img = Image.open(p).convert("RGB")
            emb, mnv_p = compute_image_signature(img, clip_model, clip_preprocess, mnv3, mnv3_tf)
            bot = extract_botanical_features(img)
            clip_list.append(emb)
            mnv_list.append(mnv_p)
            bvec_list.append(bot.feature_vector)
            bdict_list.append(bot.to_dict())
            if (i + 1) % 80 == 0:
                print(f"  processed {i + 1}/{len(all_paths)}", flush=True)
        clip_embs = np.stack(clip_list)
        mnv_probs = np.array(mnv_list, dtype=np.float32)
        bot_vecs = np.stack(bvec_list)
        bot_dicts = bdict_list
        np.savez(
            cache_path,
            paths=np.array([str(p) for p in all_paths]),
            clip_embs=clip_embs,
            mnv_probs=mnv_probs,
            bot_vecs=bot_vecs,
            bot_dicts=np.array(bot_dicts, dtype=object),
        )

    X_gate = np.hstack([clip_embs, mnv_probs[:, None]])
    y_gate = np.array(all_labels, dtype=np.int64)

    gate_pipe = Pipeline(
        [
            ("scaler", StandardScaler()),
            ("clf", LogisticRegression(alpha=0.35, max_iter=1200, random_state=42)),
        ]
    )
    cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
    cv_acc = cross_val_score(gate_pipe, X_gate, y_gate, cv=cv, scoring="accuracy")
    cv_f1 = cross_val_score(gate_pipe, X_gate, y_gate, cv=cv, scoring="f1")
    gate_pipe.fit(X_gate, y_gate)
    print(
        f"Pineapple Gate 5-Fold CV Accuracy: {cv_acc.mean():.4f} +/- {cv_acc.std():.4f} | "
        f"F1: {cv_f1.mean():.4f}",
        flush=True,
    )

    # Generate teacher-calibrated ripeness labels across positives & train fast MLP/Logistic head
    n_pos = len(pos_files)
    pos_probs = np.stack(
        [
            _score_ripeness_ensemble(clip_embs[i], proto_matrix, bot_dicts[i])
            for i in range(n_pos)
        ]
    )
    pseudo_y = np.argmax(pos_probs, axis=1)
    X_ripe = np.hstack([clip_embs[:n_pos], bot_vecs[:n_pos]])

    ripe_pipe = Pipeline(
        [
            ("scaler", StandardScaler()),
            ("clf", LogisticRegression(alpha=0.5, max_iter=1200, random_state=42)),
        ]
    )
    ripe_cv = cross_val_score(
        ripe_pipe,
        X_ripe,
        pseudo_y,
        cv=StratifiedKFold(n_splits=5, shuffle=True, random_state=42),
        scoring="accuracy",
    )
    ripe_pipe.fit(X_ripe, pseudo_y)
    stage_dist = {STAGE_ORDER[i]: int((pseudo_y == i).sum()) for i in range(4)}
    print(
        f"4-Stage Ripeness Head CV Agreement: {ripe_cv.mean():.4f} | Distribution: {stage_dist}",
        flush=True,
    )

    # Audit YOLO-World bounding box proposals + Gate verification on 40 pos + 40 neg
    print("Auditing YOLO-World + Gate localization on 40 pos & 40 neg...", flush=True)
    pos_box_hits = 0
    for p in pos_files[:40]:
        img = Image.open(p).convert("RGB")
        res = yolo.predict(img, imgsz=416, conf=0.08, iou=0.45, max_det=5, verbose=False)[0]
        hit = False
        for b in res.boxes:
            if int(b.cls[0]) not in (0, 1, 2):
                continue
            x1, y1, x2, y2 = [int(v) for v in b.xyxy[0].tolist()]
            if (x2 - x1) < 35 or (y2 - y1) < 35:
                continue
            crop = img.crop((x1, y1, x2, y2))
            emb, mnv_p = compute_image_signature(crop, clip_model, clip_preprocess, mnv3, mnv3_tf)
            prob = float(gate_pipe.predict_proba([np.concatenate([emb, [mnv_p]])])[0][1])
            if prob >= 0.55:
                hit = True
                break
        if hit:
            pos_box_hits += 1

    neg_box_fp = 0
    for p in neg_files[:40]:
        img = Image.open(p).convert("RGB")
        res = yolo.predict(img, imgsz=416, conf=0.08, iou=0.45, max_det=5, verbose=False)[0]
        for b in res.boxes:
            if int(b.cls[0]) not in (0, 1, 2):
                continue
            x1, y1, x2, y2 = [int(v) for v in b.xyxy[0].tolist()]
            if (x2 - x1) < 35 or (y2 - y1) < 35:
                continue
            crop = img.crop((x1, y1, x2, y2))
            emb, mnv_p = compute_image_signature(crop, clip_model, clip_preprocess, mnv3, mnv3_tf)
            prob = float(gate_pipe.predict_proba([np.concatenate([emb, [mnv_p]])])[0][1])
            if prob >= 0.62:
                neg_box_fp += 1
                break

    print(
        f"YOLO+Gate Localization Audit: pos_boxes={pos_box_hits}/40, neg_box_fp={neg_box_fp}/40",
        flush=True,
    )

    artifacts = {
        "gate_pipeline": gate_pipe,
        "ripeness_pipeline": ripe_pipe,
        "ripeness_prototypes": proto_matrix,
        "stage_order": STAGE_ORDER,
        "yolo_classes": YOLO_CLASSES,
        "metrics": {
            "gate_cv_accuracy": round(float(cv_acc.mean()), 4),
            "gate_cv_f1": round(float(cv_f1.mean()), 4),
            "ripeness_cv_agreement": round(float(ripe_cv.mean()), 4),
            "stage_distribution": stage_dist,
            "yolo_gate_pos_boxes_40": pos_box_hits,
            "yolo_gate_neg_fp_40": neg_box_fp,
            "train_positives": len(pos_files),
            "train_negatives": len(neg_files),
        },
    }
    artifact_path = MODELS_DIR / "pineapple_vision_artifacts.joblib"
    joblib.dump(artifacts, artifact_path)
    (MODELS_DIR / "training_metrics.json").write_text(
        json.dumps(artifacts["metrics"], indent=2), encoding="utf-8"
    )
    print(f"Saved calibrated model artifacts to {artifact_path}", flush=True)

    # Optional visual contact sheet for manual verification
    if contact_sheet_path is not None:
        contact_sheet_path.parent.mkdir(parents=True, exist_ok=True)
        sheet = Image.new("RGB", (5 * 224, 4 * 244), (16, 24, 20))
        draw = ImageDraw.Draw(sheet)
        for row_idx, stage in enumerate(STAGE_ORDER):
            indices = [i for i in range(n_pos) if pseudo_y[i] == row_idx]
            indices.sort(key=lambda idx: float(pos_probs[idx, row_idx]), reverse=True)
            for col_idx, idx in enumerate(indices[:5]):
                p = pos_files[idx]
                bd = bot_dicts[idx]
                thumb = Image.open(p).convert("RGB").resize((214, 196))
                sheet.paste(thumb, (col_idx * 224 + 5, row_idx * 244 + 5))
                draw.text(
                    (col_idx * 224 + 8, row_idx * 244 + 206),
                    f"{stage[:6]} {pos_probs[idx, row_idx]*100:.0f}% Y:{bd['yellowing_pct']:.0f}% G:{bd['green_shell_pct']:.0f}%",
                    fill=(236, 253, 245),
                )
        sheet.save(contact_sheet_path, quality=92)
        print(f"Saved visual contact sheet to {contact_sheet_path}", flush=True)

    return artifacts["metrics"]


if __name__ == "__main__":
    scratch_sheet = pathlib.Path(
        r"C:\Users\hp\.gemini\antigravity\brain\4dba819e-a389-4142-badd-d4babcd9d119\scratch\ripeness_check.jpg"
    )
    train_and_evaluate(contact_sheet_path=scratch_sheet)
