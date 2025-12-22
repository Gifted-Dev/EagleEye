"""
Image Metadata Scanner and Visual Duplicate Analyzer.

This script scans a directory for image files, extracts metadata from their
folder structure, calculates a PERCEPTUAL (Visual) hash to detect duplicates
even if metadata or compression differs, and generates a business insight report.

Key Features:
- Visual Hashing (dHash): Detects duplicates even if EXIF data is missing or file format changes.
- Metadata extraction based on folder hierarchy (Period/Category/Company/Brand/etc.)
- Smart root detection for date-based folders (e.g., '2025-11').
- Auditor performance tracking (unique uploads).
- Cross-Brand misuse detection.

Usage:
    python scanner.py "/path/to/root" --output report.json
"""

import argparse
import json
import os
import re
import time
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Tuple

# Pillow is required for visual analysis
try:
    from PIL import Image
except ImportError:
    raise ImportError(
        "The 'Pillow' library is required but not found. Please install it."
    )


# ==========================================
# 1. DATA MODELS
# ==========================================


@dataclass
class ImageRecord:
    """
    Data model representing a single image file and its derived metadata.

    Attributes:
        full_path (str): The absolute path to the file.
        filename (str): The name of the file (e.g., 'image.jpg').
        period (Optional[str]): The time period (e.g., '2025-11').
        category (Optional[str]): The product category.
        company (Optional[str]): The parent company name.
        brand (Optional[str]): The specific brand name.
        region (Optional[str]): The geographical region.
        field_auditor (Optional[str]): The name/ID of the auditor.
        file_hash (Optional[str]): The visual hash of the file content.
    """

    full_path: str
    filename: str
    period: Optional[str] = None
    category: Optional[str] = None
    company: Optional[str] = None
    brand: Optional[str] = None
    region: Optional[str] = None
    field_auditor: Optional[str] = None
    file_hash: Optional[str] = None


# ==========================================
# 2. CORE LOGIC / UTILITIES
# ==========================================


def get_visual_hash(filepath: Path) -> Optional[str]:
    """
    Generates a 'Difference Hash' (dHash) for an image.

    This hash works by analyzing the gradient (change in brightness) between
    adjacent pixels. It is robust to:
    - Metadata changes (EXIF stripping)
    - Format conversion (PNG -> JPG)
    - Slight compression artifacts / re-saving

    Args:
        filepath (Path): The path to the image file.

    Returns:
        Optional[str]: A hexadecimal string representing the visual structure,
                       or None if the file could not be processed.
    """
    try:
        with Image.open(filepath) as img:
            # 1. Convert to Grayscale (removes color differences)
            img = img.convert("L")

            # 2. Resize to 9x8.
            # We need 8 rows, and 9 columns to create 8 horizontal differences per row.
            # LANCZOS filter used for high-quality downsampling.
            img = img.resize((9, 8), Image.Resampling.LANCZOS)

            # 3. Get pixel data
            pixels = list(img.getdata())

            # 4. Calculate the difference (The "Gradient")
            diff_bits = ""
            for row in range(8):
                for col in range(8):
                    # Calculate index in the 1D list of pixels
                    left_idx = row * 9 + col
                    # Compare pixel to its neighbor on the right
                    # If left is brighter, record 1, else 0
                    if pixels[left_idx] > pixels[left_idx + 1]:
                        diff_bits += "1"
                    else:
                        diff_bits += "0"

            # 5. Convert binary string to Hexadecimal for compact storage
            decimal_value = int(diff_bits, 2)
            return hex(decimal_value)[2:]  # Strip the '0x' prefix

    except Exception:
        # Returns None if file is corrupted, not an image, or unreadable
        return None


def parse_image_path(full_path: Path, root_path: Path) -> Optional[ImageRecord]:
    """
    Extracts metadata segments from a file path relative to a root directory.

    Expected Directory Structure:
        Root / Period / Category / Company / Brand / Region / Field_Auditor / Filename

    Args:
        full_path (Path): The absolute path of the image file.
        root_path (Path): The base directory of the scan.

    Returns:
        Optional[ImageRecord]: A populated record object, or None if parsing fails.
    """
    try:
        # Calculate path relative to the scan root to isolate metadata segments
        relative_path = full_path.relative_to(root_path)

        # 'parts' includes the filename at the end; we exclude it to get just folders
        segments = relative_path.parts[:-1]
        filename = relative_path.name

        # Helper to safely retrieve segment by index, returning None if missing
        def get_seg(i):
            if i < len(segments):
                return segments[i]
            return None

        return ImageRecord(
            full_path=str(full_path),
            filename=filename,
            period=get_seg(0),
            category=get_seg(1),
            company=get_seg(2),
            brand=get_seg(3),
            region=get_seg(4),
            field_auditor=get_seg(5),
        )
    except ValueError:
        # Occurs if full_path is not a subpath of root_path
        return None


def scan_directory(
    root_path_str: str,
) -> Tuple[List[ImageRecord], List[Dict[str, str]]]:
    """
    Recursively scans a directory for images and builds a list of records.

    This function includes 'Smart Root Detection': If the target folder looks like
    a date (e.g., '2025-11'), it sets the parsing context to the parent folder
    so the date is correctly captured as the 'Period' metadata field.

    Args:
        root_path_str (str): The directory path to scan.

    Returns:
        Tuple[List[ImageRecord], List[Dict[str, str]]]: Valid records and skipped files info.
    """
    root_path = Path(root_path_str).resolve()
    records: List[ImageRecord] = []
    skipped_files: List[Dict[str, str]] = []

    # Supported image extensions (case-insensitive check used later)
    # Added .webp as modern cameras/phones often use it
    image_extensions = {".png", ".jpg", ".jpeg", ".bmp", ".gif", ".tiff", ".webp"}

    # --- Smart Root Adjustment ---
    # Regex checks for YYYY-MM format
    if re.match(r"^\d{4}-\d{2}$", root_path.name):
        print(
            f"Detected Period folder '{root_path.name}'. Adjusting scan context to parent."
        )
        parsing_base = root_path.parent
    else:
        parsing_base = root_path

    # Recursive global search for all files
    for full_path in root_path.rglob("*"):
        if full_path.is_file() and full_path.suffix.lower() in image_extensions:
            # Parse path metadata based on the adjusted base
            record = parse_image_path(full_path, parsing_base)

            if record:
                # Calculate VISUAL hash for duplicate detection
                record.file_hash = get_visual_hash(full_path)

                # Only keep records where we successfully extracted a visual hash
                if record.file_hash:
                    records.append(record)
                else:
                    skipped_files.append(
                        {
                            "path": str(full_path),
                            "reason": "Visual hashing failed (corrupt or unsupported image)",
                        }
                    )
            else:
                skipped_files.append(
                    {
                        "path": str(full_path),
                        "reason": "Path parsing failed (structure mismatch)",
                    }
                )

    return records, skipped_files


# ==========================================
# 3. ANALYSIS LOGIC
# ==========================================


def generate_business_insights(records: List[ImageRecord]) -> Dict:
    """
    Analyzes the list of image records to generate specific business reports.

    Analysis 1: Auditor Performance
        - Counts total uploads per auditor.
        - Counts UNIQUE uploads per auditor (ignoring same-brand duplicates).

    Analysis 2: Cross-Brand Duplicates
        - Identifies images (by hash) that appear in more than one Brand folder.

    Args:
        records (List[ImageRecord]): The raw data collected from the scan.

    Returns:
        Dict: A dictionary containing 'auditor_stats' and 'cross_brand_duplicates'.
    """
    insights = {"auditor_stats": {}, "cross_brand_duplicates": []}

    # Data Structures for aggregation
    # auditor_stats: { auditor_name: {'total_uploads': int, 'unique_hashes': set} }
    auditor_stats = defaultdict(lambda: {"total_uploads": 0, "unique_hashes": set()})

    # hash_map: { file_hash: {'brands': set, 'records': list} }
    hash_map = defaultdict(lambda: {"brands": set(), "records": []})

    for r in records:
        # Skip files where hash calculation failed
        if not r.file_hash:
            continue

        # --- A. Track Auditor Uploads ---
        if r.field_auditor:
            auditor_stats[r.field_auditor]["total_uploads"] += 1
            # Adding to a set automatically handles deduplication for the unique count
            auditor_stats[r.field_auditor]["unique_hashes"].add(r.file_hash)

        # --- B. Track Brand Usage for Duplicate Detection ---
        if r.brand:
            hash_map[r.file_hash]["brands"].add(r.brand)
            hash_map[r.file_hash]["records"].append(r)

    # --- Compile Final Results ---

    # 1. Auditor Stats
    for auditor, data in auditor_stats.items():
        insights["auditor_stats"][auditor] = {
            "total_uploads": data["total_uploads"],
            "unique_images": len(data["unique_hashes"]),
        }

    # 2. Cross-Brand Duplicates
    # Filter for hashes that are associated with more than 1 distinct brand
    for file_hash, data in hash_map.items():
        if len(data["brands"]) > 1:
            insights["cross_brand_duplicates"].append(
                {
                    "hash": file_hash,
                    "brands_involved": list(data["brands"]),
                    "files": [
                        {
                            "path": r.full_path,
                            "company": r.company,  # Included for fuller context
                            "brand": r.brand,
                            "region": r.region,
                            "auditor": r.field_auditor,
                        }
                        for r in data["records"]
                    ],
                }
            )

    return insights


# ==========================================
# 4. ORCHESTRATION (MAIN)
# ==========================================


def main():
    """
    Main entry point for the script.

    Orchestrates the workflow:
    1. Parse command line arguments.
    2. Validate target directory.
    3. Scan directory, parse metadata, and hash images.
    4. Generate business insights.
    5. Output results to JSON (console or file).
    """

    # --- Argument Parsing ---
    parser = argparse.ArgumentParser(
        description="Scan directory, parse metadata, and generate insights."
    )
    parser.add_argument(
        "path",
        nargs="?",
        default=".",
        help="The root directory to scan (default: current directory)",
    )
    parser.add_argument(
        "--output",
        nargs="?",
        const="report.json",
        help="Save JSON report to file. If no filename is given, defaults to 'report.json'.",
    )
    args = parser.parse_args()

    target_path = args.path

    # --- Validation ---
    if not os.path.isdir(target_path):
        error_msg = {"error": f"Invalid path: {target_path}"}
        print(json.dumps(error_msg, indent=4))
        return

    # --- Execution ---
    print(f"--- Starting scan in: {os.path.abspath(target_path)} ---")
    start_time = time.time()

    # 1. Scan & Parse
    all_records, skipped_files = scan_directory(target_path)

    # 2. Analyze
    print(f"Processed {len(all_records)} images. Generating insights...")
    business_insights = generate_business_insights(all_records)

    end_time = time.time()
    duration = end_time - start_time

    # --- Reporting ---
    report = {
        "metadata": {
            "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
            "target_path": os.path.abspath(target_path),
            "duration_seconds": round(duration, 2),
            "total_images_found": len(all_records),
            "skipped_files": skipped_files,
        },
        "business_insights": business_insights,
    }

    json_output = json.dumps(report, indent=4)

    # --- Output Handling ---
    if args.output:
        try:
            with open(args.output, "w") as f:
                f.write(json_output)
            print(f"Success: Report saved to '{args.output}'")
        except IOError as e:
            print(f"Error saving file: {e}")
    else:
        # Print to console if no output file specified
        print(json_output)


if __name__ == "__main__":
    main()
