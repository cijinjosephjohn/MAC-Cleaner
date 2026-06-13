# macOS Storage Cleaner & Web Dashboard 

A standalone, zero-dependency Python tool to scan, analyze, and clean up temporary files, logs, large files, duplicates, and unused applications on your Mac. It includes both a command-line interface and a premium, responsive dark-mode Web Dashboard.

## Features

- **Junk & Cache Auditing**: Measures standard macOS temporary file locations, application caches, logs, Homebrew packages, Xcode DerivedData, and package manager caches (`npm`, `pip`).
- **Interactive Web Dashboard**: A single-page, dark-mode Web UI that serves locally on port `8000` to visualize disk usage and let you inspect subdirectories.
- **Large Files Finder**: Scans user directories recursively to find files over a custom size threshold.
- **Duplicate Files Finder**: Computes MD5 hashes for files > 5MB to identify identical duplicates.
- **Unused Apps Detector**: Scans your applications and lists those larger than a chosen limit that haven't been accessed in a specified timeframe.
- **Resilient & Safe**: Handles file permission errors without crashing, and **never** deletes anything without explicit user confirmation.

---

## How to Use

1. Clone or download this repository to your computer.
2. Open your terminal and navigate to the directory:
   ```bash
   cd Test-Folder-AG
   ```
3. Run the Python script:
   ```bash
   python3 system_cleaner.py
   ```
4. To launch the Web Dashboard, choose **Option 7** in the terminal menu. The script will automatically open `http://localhost:8000` in your web browser.

---

## Technical Details

- **Backend**: Built with Python 3 using only built-in modules (`http.server`, `hashlib`, `os`, `urllib`).
- **Frontend**: HTML5, Vanilla JavaScript, and a modern CSS glassmorphic stylesheet.
