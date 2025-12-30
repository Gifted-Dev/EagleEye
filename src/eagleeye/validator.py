import cv2
import numpy as np


class ImageValidator:
    def __init__(self, blur_threshold=100.0, min_res=(480, 480)):
        """
        Domain service for assessing image quality.
        Optimized to handle Windows Unicode paths (e.g., 'Moët').
        """
        self.blur_threshold = blur_threshold
        self.min_width = min_res[0]
        self.min_height = min_res[1]

    def _safe_imread(self, path):
        """
        Helper to read images with special characters in the path (e.g., accents).
        OpenCV's cv2.imread fails on Windows with non-ASCII paths.
        """
        try:
            # 1. Read file as binary stream (Python handles Unicode paths correctly)
            with open(path, "rb") as f:
                file_bytes = np.asarray(bytearray(f.read()), dtype=np.uint8)

            # 2. Decode the bytes into an image (Grayscale mode)
            img = cv2.imdecode(file_bytes, cv2.IMREAD_GRAYSCALE)
            return img
        except Exception:
            return None

    def validate(self, image_path, options=None):
        """
        The single public entry point.
        """
        if not options:
            return {}

        results = {
            "quality_issues": [],  # List of string tags (e.g. "Too Dark")
            "metrics": {},  # Raw numbers (kept for debugging if needed)
        }

        # 1. Smart Loading Strategy
        needs_pixels = options.get("check_blur") or options.get("check_exposure")
        needs_res = options.get("check_resolution")

        image_data = None

        try:
            # Use the new safe loader instead of cv2.imread
            if needs_pixels or needs_res:
                image_data = self._safe_imread(image_path)

                if image_data is None:
                    # If it still fails, it's likely corrupt or permission denied
                    results["quality_issues"].append("Corrupt/Unreadable")
                    return results

        except Exception as e:
            results["quality_issues"].append(f"Error: {str(e)}")
            return results

        # 2. Run Checks

        # --- Resolution Check ---
        if needs_res and image_data is not None:
            h, w = image_data.shape
            results["metrics"]["resolution"] = f"{w}x{h}"

            if w < self.min_width or h < self.min_height:
                results["quality_issues"].append(f"Low Res ({w}x{h})")

        # --- Blur Check ---
        if options.get("check_blur") and image_data is not None:
            self._check_blur(image_data, results)

        # --- Exposure Check ---
        if options.get("check_exposure") and image_data is not None:
            self._check_exposure(image_data, results)

        return results

    def _check_blur(self, img_data, results):
        """Categorizes blur into human-readable levels."""
        score = cv2.Laplacian(img_data, cv2.CV_64F).var()
        results["metrics"]["blur_score"] = round(score, 1)

        if score < 10:
            results["quality_issues"].append("Very Blurry")
        elif score < 30:
            results["quality_issues"].append("Blurry")

    def _check_exposure(self, img_data, results):
        """Categorizes lighting into simple terms."""
        mean_brightness = np.mean(img_data)
        results["metrics"]["brightness"] = round(mean_brightness, 1)

        if mean_brightness < 40:
            results["quality_issues"].append("Too Dark")
        elif mean_brightness > 230:
            results["quality_issues"].append("Too Bright")
