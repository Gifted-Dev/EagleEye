import os

from validator import ImageValidator

# 1. Setup
val = ImageValidator(blur_threshold=100)  # Strictness 100
test_options = {"check_blur": True, "check_exposure": True, "check_resolution": True}

# 2. Point to a real image on your drive to test
# REPLACE THIS PATH
image_path = r"C:\Users\DELL\Documents\EMMANUEL POPOOLA\2025-11\AUTOMOBILE\CNG\CNG\North West\Garko Ibrahim Yusuf\image_1018.jpg"

if not os.path.exists(image_path):
    print(f"⚠️ Please put a file named '{image_path}' in this folder to test.")
else:
    # 3. Run
    print(f"Testing {image_path}...")
    output = val.validate(image_path, test_options)

    # 4. Inspect Output
    import pprint

    pprint.pprint(output)
