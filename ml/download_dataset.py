"""Download real-world pineapple and hard-negative datasets for training and evaluation.

Sources (all permissive research / ImageNet-1k / CC-BY-4.0 datasets on Hugging Face):
- mlnomad/imnet1k_pineapple_ananas: real-world pineapple photos across maturity stages
- InriaXagriscienceFM/pineappleleaf_fruit_classification (CC-BY-4.0): field pineapple fruits & leaf negatives
- mlnomad/imnet1k_* hard negatives: banana, lemon, orange, jackfruit, Granny Smith apple, potted plant
"""
from __future__ import annotations

import json
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent
DATA_DIR = ROOT / "data"
POS_DIR = DATA_DIR / "pineapples"
NEG_DIR = DATA_DIR / "negatives"

DATASETS_SERVER = "https://datasets-server.huggingface.co/rows"
USER_AGENT = "PineappleHarvestAI/1.0"


def _fetch_json(url: str, timeout: int = 20) -> dict[str, Any]:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _download_image(url: str, dest: Path, timeout: int = 20) -> bool:
    if dest.exists() and dest.stat().st_size > 1024:
        return True
    try:
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = resp.read()
        if len(data) < 1024:
            return False
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(data)
        return True
    except Exception:
        return False


def _fetch_rows(dataset: str, split: str, offset: int, length: int) -> list[dict[str, Any]]:
    params = urllib.parse.urlencode(
        {
            "dataset": dataset,
            "config": "default",
            "split": split,
            "offset": offset,
            "length": length,
        }
    )
    payload = _fetch_json(f"{DATASETS_SERVER}?{params}")
    return payload.get("rows", [])


def download_dataset(
    pos_limit_imnet_train: int = 160,
    pos_limit_inria: int = 60,
    neg_leaf_limit: int = 30,
) -> dict[str, int]:
    """Download positive pineapple photos and hard-negative non-pineapple photos."""
    POS_DIR.mkdir(parents=True, exist_ok=True)
    NEG_DIR.mkdir(parents=True, exist_ok=True)

    tasks: list[tuple[str, Path]] = []

    # 1. ImageNet-1k validation pineapples (50 images) + train pineapples
    val_rows = _fetch_rows("mlnomad/imnet1k_pineapple_ananas", "validation", 0, 50)
    for idx, item in enumerate(val_rows):
        src = item["row"]["image"]["src"]
        tasks.append((src, POS_DIR / f"imnet_val_{idx:03d}.jpg"))

    for offset in range(0, pos_limit_imnet_train, 80):
        batch = min(80, pos_limit_imnet_train - offset)
        train_rows = _fetch_rows("mlnomad/imnet1k_pineapple_ananas", "train", offset, batch)
        for idx, item in enumerate(train_rows):
            src = item["row"]["image"]["src"]
            tasks.append((src, POS_DIR / f"imnet_train_{offset + idx:04d}.jpg"))

    # 2. Inria agricultural field pineapple dataset (label 0 = Fruits, 1 = Healthy_leaf, 2 = Leaf Spot)
    inria_fruit_count = 0
    inria_leaf_count = 0
    for offset in range(0, 2500, 100):
        if inria_fruit_count >= pos_limit_inria and inria_leaf_count >= neg_leaf_limit:
            break
        rows = _fetch_rows(
            "InriaXagriscienceFM/pineappleleaf_fruit_classification",
            "train",
            offset,
            100,
        )
        if not rows:
            break
        for item in rows:
            row = item["row"]
            label = int(row["label"])
            src = row["image"]["src"]
            row_idx = item["row_idx"]
            if label == 0 and inria_fruit_count < pos_limit_inria:
                tasks.append((src, POS_DIR / f"inria_field_{row_idx:04d}.jpg"))
                inria_fruit_count += 1
            elif label in (1, 2) and inria_leaf_count < neg_leaf_limit:
                tasks.append((src, NEG_DIR / f"inria_leaf_{row_idx:04d}.jpg"))
                inria_leaf_count += 1

    # 3. Hard-negative fruits and leafy plants from ImageNet-1k validation
    hard_negatives = [
        ("mlnomad/imnet1k_banana", "banana", 25),
        ("mlnomad/imnet1k_lemon", "lemon", 25),
        ("mlnomad/imnet1k_orange", "orange", 25),
        ("mlnomad/imnet1k_jackfruit_jak_jack", "jackfruit", 25),
        ("mlnomad/imnet1k_Granny_Smith", "green_apple", 20),
        ("mlnomad/imnet1k_pot_flowerpot", "potted_plant", 20),
    ]
    for ds_name, prefix, limit in hard_negatives:
        try:
            rows = _fetch_rows(ds_name, "validation", 0, limit)
            for idx, item in enumerate(rows):
                src = item["row"]["image"]["src"]
                tasks.append((src, NEG_DIR / f"{prefix}_{idx:03d}.jpg"))
        except Exception as exc:
            print(f"Warning: could not fetch {ds_name}: {exc}")

    print(f"Downloading {len(tasks)} images (positives + hard negatives)...")
    ok_pos = 0
    ok_neg = 0
    with ThreadPoolExecutor(max_workers=12) as pool:
        future_map = {pool.submit(_download_image, url, dest): dest for url, dest in tasks}
        for fut in as_completed(future_map):
            dest = future_map[fut]
            if fut.result():
                if dest.parent == POS_DIR:
                    ok_pos += 1
                else:
                    ok_neg += 1

    manifest = {
        "positives_downloaded": ok_pos,
        "negatives_downloaded": ok_neg,
        "total_downloaded": ok_pos + ok_neg,
    }
    (DATA_DIR / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print("Dataset download complete:", manifest)
    return manifest


if __name__ == "__main__":
    download_dataset()
