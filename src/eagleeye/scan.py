"""
Image Metadata Scanner, Visual Duplicate Analyzer, and Quality Validator.

Usage:
    python scan.py "/path/to/root" --check-quality --check-duplicates --output report.json
"""

import argparse
import json
import os
import re
from collections import defaultdict
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Dict, List, Optional, Tuple

# --- Import Validator ---
try:
    from src.eagleeye.validator import ImageValidator
except ImportError:
    try:
        from validator import ImageValidator
    except ImportError:
        ImageValidator = None

# Pillow is required for visual analysis
try:
    from PIL import Image
except ImportError:
    raise ImportError("The 'Pillow' library is required. Please install it.")


# ==========================================
# 1. DATA MODELS
# ==========================================


@dataclass
class ImageRecord:
    full_path: str
    filename: str
    period: Optional[str] = None
    category: Optional[str] = None
    company: Optional[str] = None
    brand: Optional[str] = None
    region: Optional[str] = None
    field_auditor: Optional[str] = None
    file_hash: Optional[str] = None
    quality_metrics: Optional[Dict] = None

    def to_dict(self):
        return asdict(self)


# ==========================================
# 2. CORE LOGIC
# ==========================================


def get_visual_hash(filepath: Path) -> Optional[str]:
    """Generates a dHash for duplicate detection."""
    try:
        with Image.open(filepath) as img:
            img = img.convert("L")
            img = img.resize((9, 8), Image.Resampling.LANCZOS)
            pixels = list(img.getdata())
            diff_bits = ""
            for row in range(8):
                for col in range(8):
                    left_idx = row * 9 + col
                    if pixels[left_idx] > pixels[left_idx + 1]:
                        diff_bits += "1"
                    else:
                        diff_bits += "0"
            return hex(int(diff_bits, 2))[2:]
    except Exception:
        return None


def parse_image_path(full_path: Path, root_path: Path) -> Optional[ImageRecord]:
    """Extracts metadata from folder structure."""
    try:
        relative_path = full_path.relative_to(root_path)
        segments = relative_path.parts[:-1]

        def get_seg(i):
            return segments[i] if i < len(segments) else None

        return ImageRecord(
            full_path=str(full_path),
            filename=relative_path.name,
            period=get_seg(0),
            category=get_seg(1),
            company=get_seg(2),
            brand=get_seg(3),
            region=get_seg(4),
            field_auditor=get_seg(5),
        )
    except ValueError:
        return None


def scan_directory(
    root_path_str: str, scan_options: Optional[Dict] = None
) -> Tuple[List[ImageRecord], List[Dict[str, str]]]:
    """
    Main scanning engine.
    """
    root_path = Path(root_path_str).resolve()
    records: List[ImageRecord] = []
    skipped_files: List[Dict[str, str]] = []

    # --- CONFIGURATION SETUP ---
    if scan_options is None:
        scan_options = {"check_duplicates": True, "check_quality": False}

    # 1. Expand "check_quality" into specific sub-flags for the validator
    if scan_options.get("check_quality"):
        scan_options["check_blur"] = True
        scan_options["check_exposure"] = True
        scan_options["check_resolution"] = True
    else:
        scan_options["check_blur"] = False
        scan_options["check_exposure"] = False
        scan_options["check_resolution"] = False

    # 2. Init Validator
    validator = None
    if ImageValidator and scan_options.get("check_quality"):
        validator = ImageValidator()

    image_extensions = {".png", ".jpg", ".jpeg", ".bmp", ".gif", ".tiff", ".webp"}

    # --- Smart Root Adjustment ---
    if re.match(r"^\d{4}-\d{2}$", root_path.name):
        parsing_base = root_path.parent
    else:
        parsing_base = root_path

    # --- SCAN LOOP ---
    for full_path in root_path.rglob("*"):
        if full_path.is_file() and full_path.suffix.lower() in image_extensions:
            record = parse_image_path(full_path, parsing_base)

            if record:
                # --- A. DUPLICATE CHECK (Optional) ---
                if scan_options.get("check_duplicates", True):
                    record.file_hash = get_visual_hash(full_path)

                    # If duplicate check is ON, but hash failed, we treat file as broken
                    if record.file_hash is None:
                        skipped_files.append(
                            {
                                "path": str(full_path),
                                "reason": "Visual hashing failed (corrupt file)",
                            }
                        )
                        continue  # Skip to next file

                # --- B. QUALITY CHECK (Optional) ---
                if validator:
                    record.quality_metrics = validator.validate(
                        str(full_path), scan_options
                    )

                # --- SAVE RECORD ---
                records.append(record)
            else:
                skipped_files.append(
                    {"path": str(full_path), "reason": "Path parsing failed"}
                )

    return records, skipped_files


def generate_business_insights(records: List[ImageRecord]) -> Dict:
    """Generates stats. gracefully handles missing hashes if duplicate scan was skipped."""
    insights = {"auditor_stats": {}, "cross_brand_duplicates": []}
    auditor_stats = defaultdict(lambda: {"total_uploads": 0, "unique_hashes": set()})
    hash_map = defaultdict(lambda: {"brands": set(), "records": []})

    for r in records:
        # Track uploads regardless of hash
        if r.field_auditor:
            auditor_stats[r.field_auditor]["total_uploads"] += 1
            # Only track uniqueness if we actually scanned for duplicates
            if r.file_hash:
                auditor_stats[r.field_auditor]["unique_hashes"].add(r.file_hash)

        # Track duplicates only if hash exists
        if r.file_hash and r.brand:
            hash_map[r.file_hash]["brands"].add(r.brand)
            hash_map[r.file_hash]["records"].append(r)

    # Compile Auditor Stats
    for auditor, data in auditor_stats.items():
        insights["auditor_stats"][auditor] = {
            "total_uploads": data["total_uploads"],
            "unique_images": (
                len(data["unique_hashes"]) if data["unique_hashes"] else "N/A"
            ),
        }

    # Compile Cross-Brand Duplicates
    for file_hash, data in hash_map.items():
        if len(data["brands"]) > 1:
            insights["cross_brand_duplicates"].append(
                {
                    "hash": file_hash,
                    "brands_involved": list(data["brands"]),
                    "files": [
                        {
                            "path": r.full_path,
                            "category": r.category,
                            "company": r.company,
                            "brand": r.brand,
                            "region": r.region,
                            "auditor": r.field_auditor,
                            "quality_flags": (
                                r.quality_metrics.get("quality_issues", [])
                                if r.quality_metrics
                                else []
                            ),
                        }
                        for r in data["records"]
                    ],
                }
            )

    return insights


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("path", nargs="?", default=".", help="Root directory")
    parser.add_argument("--output", nargs="?", const="report.json", help="Output JSON")

    # Updated Flags
    parser.add_argument(
        "--check-quality", action="store_true", help="Enable all quality checks"
    )
    parser.add_argument(
        "--check-duplicates",
        action="store_true",
        default=True,
        help="Enable duplicate scanning",
    )

    args = parser.parse_args()

    scan_options = {
        "check_quality": args.check_quality,
        "check_duplicates": args.check_duplicates,
    }

    if not os.path.isdir(args.path):
        print("Invalid path")
        return

    print(f"Scanning: {args.path}")
    all_records, skipped = scan_directory(args.path, scan_options)

    print(f"Processed {len(all_records)} images.")
    insights = generate_business_insights(all_records)

    # Save simple JSON (CLI mode)
    with open(args.output or "report.json", "w") as f:
        json.dump({"insights": insights}, f, indent=4)


if __name__ == "__main__":
    main()
