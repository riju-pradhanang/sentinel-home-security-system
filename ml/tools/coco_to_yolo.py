import argparse
import json
from pathlib import Path
from typing import Dict, List, Tuple


def load_coco(coco_json_path: Path) -> Tuple[Dict, Dict, Dict, List[str]]:
    with coco_json_path.open("r", encoding="utf-8") as f:
        data = json.load(f)

    images_by_id: Dict[int, Dict] = {img["id"]: img for img in data.get("images", [])}

    categories = data.get("categories", [])
    sorted_categories = sorted(categories, key=lambda c: c["id"]) if categories else []
    cat_id_to_index: Dict[int, int] = {c["id"]: i for i, c in enumerate(sorted_categories)}
    names: List[str] = [c.get("name", str(c.get("id"))) for c in sorted_categories]

    anns_by_image: Dict[int, List[Dict]] = {}
    for ann in data.get("annotations", []):
        img_id = ann["image_id"]
        anns_by_image.setdefault(img_id, []).append(ann)

    return images_by_id, anns_by_image, cat_id_to_index, names


def coco_bbox_to_yolo(bbox_xywh: List[float], image_width: int, image_height: int) -> Tuple[float, float, float, float]:
    x, y, w, h = bbox_xywh
    x_c = x + w / 2.0
    y_c = y + h / 2.0
    x_c_n = x_c / image_width if image_width else 0.0
    y_c_n = y_c / image_height if image_height else 0.0
    w_n = w / image_width if image_width else 0.0
    h_n = h / image_height if image_height else 0.0
    return x_c_n, y_c_n, w_n, h_n


def write_yolo_labels(images_by_id: Dict[int, Dict], anns_by_image: Dict[int, List[Dict]], cat_id_to_index: Dict[int, int], out_labels_dir: Path) -> int:
    out_labels_dir.mkdir(parents=True, exist_ok=True)
    num_files = 0

    for image_id, image_info in images_by_id.items():
        width = int(image_info.get("width", 0))
        height = int(image_info.get("height", 0))
        stem = Path(image_info.get("file_name", "")).stem
        label_path = out_labels_dir / f"{stem}.txt"

        anns = anns_by_image.get(image_id, [])
        lines: List[str] = []
        for ann in anns:
            if ann.get("iscrowd", 0) == 1:
                continue
            cat_id = ann.get("category_id")
            if cat_id not in cat_id_to_index:
                continue
            cls_idx = cat_id_to_index[cat_id]
            bbox = ann.get("bbox")
            if not bbox or width == 0 or height == 0:
                continue
            x_c, y_c, w_n, h_n = coco_bbox_to_yolo(bbox, width, height)
            x_c = min(max(x_c, 0.0), 1.0)
            y_c = min(max(y_c, 0.0), 1.0)
            w_n = min(max(w_n, 0.0), 1.0)
            h_n = min(max(h_n, 0.0), 1.0)
            lines.append(f"{cls_idx} {x_c:.6f} {y_c:.6f} {w_n:.6f} {h_n:.6f}")

        with label_path.open("w", encoding="utf-8") as f:
            if lines:
                f.write("\n".join(lines) + "\n")
        num_files += 1

    return num_files


def write_yolo_yaml(yaml_path: Path, root: Path, names: List[str]) -> None:
    yaml_path.parent.mkdir(parents=True, exist_ok=True)
    content = (
        f"path: {root.as_posix()}\n"
        f"train: images/train2017\n"
        f"val: images/val2017\n"
        f"names:\n"
    )
    for i, name in enumerate(names):
        content += f"  {i}: {name}\n"
    with yaml_path.open("w", encoding="utf-8") as f:
        f.write(content)


def find_annotation(ann_root: Path, filename: str) -> Path:
    """Return the first existing path for a COCO annotations JSON, trying common layouts."""
    candidates = [
        ann_root / filename,
        ann_root / "annotations" / filename,  # sometimes zip creates nested folder
        ann_root / "annotation" / filename,   # singular folder name
        ann_root / "annotations_trainval2017" / filename,
        ann_root / "annotation_trainval2017" / filename,
    ]
    for p in candidates:
        if p.exists():
            return p
    return candidates[0]


def main() -> None:
    parser = argparse.ArgumentParser(description="Convert COCO annotations to YOLO format labels.")
    parser.add_argument("--coco-root", type=str, default=str(Path("datasets") / "coco"), help="Path to COCO root containing images/ and annotations/")
    parser.add_argument("--train-json", type=str, default="annotations/instances_train2017.json", help="Relative path (from coco-root) to train instances JSON")
    parser.add_argument("--val-json", type=str, default="annotations/instances_val2017.json", help="Relative path (from coco-root) to val instances JSON")
    parser.add_argument("--labels-out", type=str, default=str(Path("datasets") / "coco" / "labels"), help="Path to output labels directory root")
    parser.add_argument("--yaml-out", type=str, default=str(Path("datasets") / "coco.yaml"), help="Output path for YOLO dataset YAML file")
    args = parser.parse_args()

    coco_root = Path(args.coco_root)
    labels_root = Path(args.labels_out)

    # Resolve annotations JSON paths robustly
    ann_root = coco_root
    train_json_path = find_annotation(ann_root, Path(args.train_json).name)
    val_json_path = find_annotation(ann_root, Path(args.val_json).name)

    if not train_json_path.exists():
        raise FileNotFoundError(f"Missing train JSON: {train_json_path}. Set --coco-root or --train-json correctly.")
    if not val_json_path.exists():
        raise FileNotFoundError(f"Missing val JSON: {val_json_path}. Set --coco-root or --val-json correctly.")

    print(f"Using TRAIN JSON: {train_json_path}")
    print(f"Using VAL   JSON: {val_json_path}")

    images_by_id_t, anns_by_image_t, cat_map, names = load_coco(train_json_path)
    out_train = labels_root / "train2017"
    num_train = write_yolo_labels(images_by_id_t, anns_by_image_t, cat_map, out_train)

    images_by_id_v, anns_by_image_v, _, _ = load_coco(val_json_path)
    out_val = labels_root / "val2017"
    num_val = write_yolo_labels(images_by_id_v, anns_by_image_v, cat_map, out_val)

    write_yolo_yaml(Path(args.yaml_out), coco_root, names)

    print(f"Done. Wrote labels: train={num_train}, val={num_val}. YAML: {args.yaml_out}")


if __name__ == "__main__":
    main()