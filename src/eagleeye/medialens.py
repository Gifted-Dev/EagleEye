import argparse
import hashlib
import os
import time


def get_file_hash(filepath, block_size=65536):
    """
    Generates a SHA-256 hash for a given file.
    Reads the file in chunks to handle large files efficiently.
    """
    hasher = hashlib.sha256()  # Updated to SHA-256
    try:
        with open(filepath, "rb") as f:
            buf = f.read(block_size)
            while len(buf) > 0:
                hasher.update(buf)
                buf = f.read(block_size)
        return hasher.hexdigest()
    except (OSError, IOError):
        # Return None if we can't read the file (e.g., permissions issues)
        return None


def find_duplicates(root_path, image_extensions=(".jpg", ".jpeg", ".png")):
    """
    Pure function: Analyzes the directory and returns data.
    Performs no printing or side effects.

    Returns:
        tuple: (dict_of_duplicates, total_files_scanned)
        The dictionary has hashes as keys and lists of file paths as values.
    """
    hashes = {}
    files_scanned = 0

    for dirpath, _, filenames in os.walk(root_path):
        for filename in filenames:
            # Filter for image files
            if not filename.lower().endswith(image_extensions):
                continue

            files_scanned += 1
            full_path = os.path.join(dirpath, filename)

            file_hash = get_file_hash(full_path)

            if file_hash:
                # Group files by hash
                if file_hash in hashes:
                    hashes[file_hash].append(full_path)
                else:
                    hashes[file_hash] = [full_path]

    # Filter out hashes that only have one file (i.e., are not duplicates)
    duplicates = {
        hash_val: paths for hash_val, paths in hashes.items() if len(paths) > 1
    }

    return duplicates, files_scanned


def main():
    """
    Orchestrates the process: parses arguments, calls analysis, and prints results.
    """
    # 1. Setup Argument Parser
    parser = argparse.ArgumentParser(
        description="Scan a directory for duplicate files using SHA-256."
    )
    parser.add_argument(
        "path",
        nargs="?",
        default=".",
        help="The root directory to scan (default: current directory)",
    )
    args = parser.parse_args()
    target_path = args.path

    if not os.path.isdir(target_path):
        print(f"Error: The path '{target_path}' is not a valid directory.")
        return

    print(f"--- Starting scan in: {os.path.abspath(target_path)} ---")

    # 2. Execute Analysis (Timing the pure function)
    start_time = time.time()

    duplicate_files, total_scanned = find_duplicates(target_path)

    end_time = time.time()
    duration = end_time - start_time

    # 3. Print Results
    print("\nScan Complete.")
    print(f"Time taken:  {duration:.2f} seconds")
    print(f"Files scanned: {total_scanned}")

    total_duplicate_files = sum(len(paths) for paths in duplicate_files.values())

    if duplicate_files:
        print(
            f"\nFound {total_duplicate_files} files in {len(duplicate_files)} duplicate groups:"
        )
        for i, (hash_val, paths) in enumerate(duplicate_files.items(), 1):
            print(f"\n--- Group {i} (Hash: {hash_val[:10]}...) ---")
            for path in paths:
                print(f" - {path}")
    else:
        print(f"\nNo duplicates found among the {total_scanned} files scanned.")


if __name__ == "__main__":
    main()
