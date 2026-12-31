"""Train and export an accurate offline ONNX Vision AI model for Android phones.

Uses MobileNetV3-Large (pretrained ImageNet-1K) with dual heads:
1. Binary Pineapple Gate (pineapple vs non-pineapple)
2. 4-Stage Ripeness Classifier (UNRIPE, ALMOST_READY, READY_TO_HARVEST, OVERRIPE)

Crucially, teacher ripeness targets for every positive pineapple photo are computed
using the full two-stage `PineappleHarvestDetector` (YOLO-World crop + MobileCLIP +
Botanical shell analysis), and training pairs BOTH full field photos and tight
YOLO-cropped fruits with that true fruit-level label so the mobile model learns to
ignore surrounding green field leaves!
"""
from __future__ import annotations

import json
import random
from pathlib import Path

import numpy as np
import onnx
import onnxruntime as ort
import torch
import torch.nn as nn
import torch.nn.functional as F
import torchvision
from PIL import Image
from sklearn.model_selection import StratifiedShuffleSplit
from torch.utils.data import DataLoader, Dataset
from torchvision import transforms

from backend.config import STAGE_ORDER
from ml.detector import get_detector

ML_DIR = Path(__file__).resolve().parent
DATA_DIR = ML_DIR / "data"
MODELS_DIR = ML_DIR / "models"


class MobilePineappleNet(nn.Module):
    """Dual-head MobileNetV3-Large with baked-in [0..1] ImageNet normalization."""

    def __init__(self) -> None:
        super().__init__()
        weights = torchvision.models.MobileNet_V3_Large_Weights.DEFAULT
        backbone = torchvision.models.mobilenet_v3_large(weights=weights)
        self.features = backbone.features
        self.avgpool = backbone.avgpool
        self.shared_proj = nn.Sequential(
            nn.Linear(960, 256),
            nn.Hardswish(inplace=True),
            nn.Dropout(p=0.25),
        )
        self.gate_head = nn.Linear(256, 1)
        self.ripeness_head = nn.Linear(256, 4)
        self.register_buffer("mean", torch.tensor([0.485, 0.456, 0.406]).view(1, 3, 1, 1))
        self.register_buffer("std", torch.tensor([0.229, 0.224, 0.225]).view(1, 3, 1, 1))

    def forward(self, x_0_1: torch.Tensor) -> tuple[torch.Tensor, torch.Tensor]:
        """Forward pass expecting RGB tensor in [0, 1] of shape (B, 3, 224, 224)."""
        x = (x_0_1 - self.mean) / self.std
        feat = self.avgpool(self.features(x)).flatten(1)
        hidden = self.shared_proj(feat)
        gate_prob = torch.sigmoid(self.gate_head(hidden))
        ripe_probs = F.softmax(self.ripeness_head(hidden), dim=-1)
        return gate_prob, ripe_probs


class CropAwarePineappleDataset(Dataset):
    """Dataset supporting optional bounding-box cropping around the fruit."""

    def __init__(
        self,
        items: list[tuple[Path, tuple[float, float, float, float] | None, int, np.ndarray]],
        augment: bool = False,
    ) -> None:
        self.items = items
        if augment:
            self.tf = transforms.Compose(
                [
                    transforms.RandomResizedCrop(224, scale=(0.74, 1.0), ratio=(0.85, 1.18)),
                    transforms.RandomHorizontalFlip(p=0.5),
                    transforms.ColorJitter(brightness=0.14, contrast=0.14, saturation=0.05, hue=0.0),
                    transforms.ToTensor(),
                ]
            )
        else:
            self.tf = transforms.Compose(
                [
                    transforms.Resize((224, 224)),
                    transforms.ToTensor(),
                ]
            )

    def __len__(self) -> int:
        return len(self.items)

    def __getitem__(self, idx: int) -> tuple[torch.Tensor, torch.Tensor, torch.Tensor]:
        path, bbox, gate_lbl, ripe_tgt = self.items[idx]
        img = Image.open(path).convert("RGB")
        if bbox is not None:
            w, h = img.size
            x1, y1, x2, y2 = bbox
            img = img.crop((int(x1 * w), int(y1 * h), int(x2 * w), int(y2 * h)))
        return (
            self.tf(img),
            torch.tensor(float(gate_lbl), dtype=torch.float32),
            torch.tensor(ripe_tgt, dtype=torch.float32),
        )


def _build_teacher_labels() -> tuple[
    list[Path],
    np.ndarray,
    np.ndarray,
    list[tuple[float, float, float, float] | None],
]:
    teacher_cache = DATA_DIR / "mobile_teacher_cache.npz"
    pos_files = sorted((DATA_DIR / "pineapples").glob("*.jpg"))
    neg_files = sorted((DATA_DIR / "negatives").glob("*.jpg"))
    all_paths = pos_files + neg_files

    if teacher_cache.exists():
        c = np.load(teacher_cache, allow_pickle=True)
        if len(c["paths"]) == len(all_paths):
            print("Loaded cached YOLO-crop teacher labels.", flush=True)
            return (
                [Path(p) for p in c["paths"]],
                c["gate_labels"],
                c["ripe_targets"],
                list(c["bboxes"]),
            )

    print("Generating fruit-cropped teacher labels with PineappleHarvestDetector...", flush=True)
    det = get_detector()
    gate_labels = np.array([1] * len(pos_files) + [0] * len(neg_files), dtype=np.int64)
    ripe_targets = np.zeros((len(all_paths), 4), dtype=np.float32)
    bboxes: list[tuple[float, float, float, float] | None] = [None] * len(all_paths)

    for i, p in enumerate(pos_files):
        res = det.analyze(p, source_type="sample")
        if res["pineapple_detected"] and res["detections"]:
            d0 = res["detections"][0]
            probs = np.array([d0["stage_probabilities"][st] for st in STAGE_ORDER], dtype=np.float32)
            sharp = np.power(probs / probs.sum(), 1.5)
            ripe_targets[i] = (sharp / sharp.sum()).astype(np.float32)
            b = d0["bbox"]
            bboxes[i] = (float(b["x1"]), float(b["y1"]), float(b["x2"]), float(b["y2"]))
        else:
            ripe_targets[i] = np.array([0.25, 0.25, 0.25, 0.25], dtype=np.float32)
        if (i + 1) % 60 == 0:
            print(f"  labeled {i + 1}/{len(pos_files)} positives", flush=True)

    for j in range(len(pos_files), len(all_paths)):
        ripe_targets[j] = np.array([0.25, 0.25, 0.25, 0.25], dtype=np.float32)

    np.savez(
        teacher_cache,
        paths=np.array([str(p) for p in all_paths]),
        gate_labels=gate_labels,
        ripe_targets=ripe_targets,
        bboxes=np.array(bboxes, dtype=object),
    )
    return all_paths, gate_labels, ripe_targets, bboxes


def train_and_export_onnx(epochs: int = 12, batch_size: int = 24) -> dict[str, float]:
    """Train MobilePineappleNet on cropped + full-frame fruit-labeled images and export ONNX."""
    random.seed(42)
    np.random.seed(42)
    torch.manual_seed(42)

    paths, gate_labels, ripe_targets, bboxes = _build_teacher_labels()
    strat_key = [
        int(gate_labels[i] * 10 + (np.argmax(ripe_targets[i]) if gate_labels[i] else 0))
        for i in range(len(paths))
    ]
    splitter = StratifiedShuffleSplit(n_splits=1, test_size=0.18, random_state=42)
    train_idx, val_idx = next(splitter.split(paths, strat_key))

    # Train on BOTH full image and tight YOLO crop (for positives) so mobile model learns leaf-invariance
    train_items: list[tuple[Path, tuple[float, float, float, float] | None, int, np.ndarray]] = []
    for i in train_idx:
        train_items.append((paths[i], None, int(gate_labels[i]), ripe_targets[i]))
        if gate_labels[i] == 1 and bboxes[i] is not None:
            train_items.append((paths[i], bboxes[i], 1, ripe_targets[i]))

    val_items = [
        (paths[i], bboxes[i] if gate_labels[i] == 1 else None, int(gate_labels[i]), ripe_targets[i])
        for i in val_idx
    ]
    val_full_items = [
        (paths[i], None, int(gate_labels[i]), ripe_targets[i])
        for i in val_idx
    ]

    train_loader = DataLoader(CropAwarePineappleDataset(train_items, augment=True), batch_size=batch_size, shuffle=True)
    val_loader = DataLoader(CropAwarePineappleDataset(val_items, augment=False), batch_size=batch_size, shuffle=False)
    val_full_loader = DataLoader(CropAwarePineappleDataset(val_full_items, augment=False), batch_size=batch_size, shuffle=False)

    model = MobilePineappleNet()
    optimizer = torch.optim.AdamW(
        [
            {"params": model.features.parameters(), "lr": 1.2e-4},
            {"params": model.shared_proj.parameters(), "lr": 8.0e-4},
            {"params": model.gate_head.parameters(), "lr": 8.0e-4},
            {"params": model.ripeness_head.parameters(), "lr": 8.0e-4},
        ],
        weight_decay=1e-4,
    )
    scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(optimizer, T_max=epochs)

    best_score = -1.0
    best_state = None
    for epoch in range(epochs):
        model.train()
        for xb, yb_gate, yb_ripe in train_loader:
            optimizer.zero_grad()
            pred_gate, pred_ripe = model(xb)
            pred_gate = pred_gate.squeeze(1).clamp(1e-5, 1.0 - 1e-5)
            loss_gate = F.binary_cross_entropy(pred_gate, yb_gate)

            pos_mask = yb_gate > 0.5
            if pos_mask.any():
                log_p = torch.log(pred_ripe[pos_mask].clamp(1e-5, 1.0))
                loss_ripe = -(yb_ripe[pos_mask] * log_p).sum(dim=-1).mean()
            else:
                loss_ripe = torch.tensor(0.0)

            loss = loss_gate + 1.4 * loss_ripe
            loss.backward()
            optimizer.step()
        scheduler.step()

        model.eval()
        g_ok = g_tot = r_ok = r_tot = 0
        with torch.inference_mode():
            for xb, yb_gate, yb_ripe in val_full_loader:
                pg, _ = model(xb)
                g_ok += int(((pg.squeeze(1) >= 0.5).float() == yb_gate).sum())
                g_tot += len(yb_gate)
            for xb, yb_gate, yb_ripe in val_loader:
                _, pr = model(xb)
                pos_mask = yb_gate > 0.5
                if pos_mask.any():
                    r_ok += int((pr[pos_mask].argmax(dim=-1) == yb_ripe[pos_mask].argmax(dim=-1)).sum())
                    r_tot += int(pos_mask.sum())

        val_gate_acc = g_ok / max(1, g_tot)
        val_ripe_acc = r_ok / max(1, r_tot)
        score = 0.50 * val_gate_acc + 0.50 * val_ripe_acc
        if score >= best_score:
            best_score = score
            best_state = {k: v.clone() for k, v in model.state_dict().items()}
        print(
            f"Epoch {epoch + 1:02d}/{epochs} | val_gate_acc={val_gate_acc:.3f} | "
            f"val_ripe_agreement={val_ripe_acc:.3f}",
            flush=True,
        )

    if best_state is not None:
        model.load_state_dict(best_state)
    model.eval()

    onnx_path = MODELS_DIR / "pineapple_mobile.onnx"
    dummy = torch.rand(1, 3, 224, 224, dtype=torch.float32)
    torch.onnx.export(
        model,
        dummy,
        str(onnx_path),
        input_names=["image_rgb"],
        output_names=["pineapple_prob", "ripeness_probs"],
        opset_version=17,
        dynamo=False,
    )
    loaded = onnx.load(str(onnx_path))
    onnx.save_model(loaded, str(onnx_path), save_as_external_data=False)

    sess = ort.InferenceSession(str(onnx_path), providers=["CPUExecutionProvider"])
    ort_g_ok = ort_r_ok = ort_r_tot = 0
    for idx in val_idx:
        img = Image.open(paths[idx]).convert("RGB").resize((224, 224))
        arr = (np.asarray(img, dtype=np.float32) / 255.0).transpose(2, 0, 1)[None, ...]
        g_out, r_out = sess.run(None, {"image_rgb": arr})
        if (1 if float(g_out[0, 0]) >= 0.5 else 0) == int(gate_labels[idx]):
            ort_g_ok += 1
        if gate_labels[idx] == 1:
            ort_r_tot += 1
            if int(np.argmax(r_out[0])) == int(np.argmax(ripe_targets[idx])):
                ort_r_ok += 1

    metrics = {
        "onnx_size_mb": round(onnx_path.stat().st_size / (1024 * 1024), 2),
        "val_samples": len(val_idx),
        "ort_gate_accuracy": round(ort_g_ok / max(1, len(val_idx)), 4),
        "ort_ripeness_agreement": round(ort_r_ok / max(1, ort_r_tot), 4),
        "stage_order": list(STAGE_ORDER),
    }
    (MODELS_DIR / "mobile_onnx_metrics.json").write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    print("Exported mobile ONNX model:", metrics, flush=True)
    return metrics


if __name__ == "__main__":
    train_and_export_onnx()
