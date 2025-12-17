# EagleEye 🦅

**A conservative image duplicate detection tool for large ad repositories.**

EagleEye helps teams identify exact duplicate images across folders without making risky automatic decisions. It is designed for high-stakes environments where accuracy is critical and false positives are unacceptable.

[![Build Status](https://img.shields.io/badge/build-passing-brightgreen)](https://github.com/your-username/eagleeye/actions)
[![Coverage Status](https://img.shields.io/badge/coverage-100%25-brightgreen)](https://coveralls.io/github/your-username/eagleeye)
[![PyPI version](https://img.shields.io/pypi/v/eagleeye.svg)](https://pypi.org/project/eagleeye/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

---

## What EagleEye Does

-   **Recursive Scanning:** Scans image folders and their subdirectories.
-   **Exact Duplicate Detection:** Uses pixel-level hashing (SHA-256) to find guaranteed duplicates.
-   **Structured Reporting:** Outputs a JSON report grouping duplicate files for manual review.

## What EagleEye Does Not Do

-   ❌ **No Automatic Deletion:** EagleEye never deletes or modifies your files.
-   ❌ **No Fuzzy Matching:** It avoids "similar" or "near-duplicate" matches to prevent errors.
-   ❌ **No Business-Rule Assumptions:** It makes no assumptions about your data or business logic.

## How It Works

1.  **Normalize:** Images are stripped of metadata and converted to a standard RGB format.
2.  **Hash:** The raw pixel data is hashed using SHA-256.
3.  **Group:** Files with identical hashes are grouped as exact duplicates.

If two images share the same hash, they are guaranteed to be identical.

## The EagleEye Philosophy: Conservative and Safe

Most duplicate detection tools use fuzzy hashing or similarity algorithms, which can lead to false positives. EagleEye takes a different approach: **if it says it's a duplicate, it truly is.** All borderline cases are left for human review.

This makes EagleEye the perfect tool for:

-   Archivists and librarians
-   Ad operations teams
-   Anyone who needs 100% confidence in their duplicate detection.

## Roadmap

-   [x] **Phase 1: Exact Duplicates (Current)**
-   [ ] **Phase 2: High-Confidence Similarity (for manual review only)**
-   [ ] **Phase 3: Context & Quality Signals**

## Installation

```bash
pip install eagleeye
```

## Usage

```bash
eagleeye --path /path/to/your/image/repository
```

This will generate a `duplicates.json` file in the current directory.

## Contributing

Contributions are welcome! Please see our [Contributing Guide](CONTRIBUTING.md) for more information.

## License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

---

**EagleEye Promise:** If EagleEye says it’s a duplicate, it truly is. If it’s unsure, a human decides.
