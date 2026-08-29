#!/usr/bin/env python3
import os
import sys
import hashlib
import time
from datetime import datetime
from http.server import HTTPServer, BaseHTTPRequestHandler
import json
import urllib.parse
import webbrowser

# ANSI Color Codes
CYAN = "\033[1;36m"
GREEN = "\033[1;32m"
YELLOW = "\033[1;33m"
RED = "\033[1;31m"
BOLD = "\033[1m"
RESET = "\033[0m"

STANDARD_PATHS = {
    "User Caches": "~/Library/Caches",
    "System Caches": "/Library/Caches",
    "User Logs": "~/Library/Logs",
    "System Logs (/Library/Logs)": "/Library/Logs",
    "System Logs (/var/log)": "/var/log",
    "Xcode DerivedData": "~/Library/Developer/Xcode/DerivedData",
    "Xcode Archives": "~/Library/Developer/Xcode/Archives",
    "Xcode iOS DeviceSupport": "~/Library/Developer/Xcode/iOS DeviceSupport",
    "Homebrew Cache": "~/Library/Caches/Homebrew",
    "npm Cache": "~/.npm",
    "pip Cache": "~/Library/Caches/pip",
    "pip Cache (Alternative)": "~/.cache/pip",
    "Yarn Cache": "~/Library/Caches/Yarn",
    "Cargo Registry Cache": "~/.cargo/registry/cache",
    "macOS Trash bin": "~/.Trash",
    "Downloads Folder": "~/Downloads"
}

def format_size(size_bytes):
    if size_bytes == 0:
        return "0 B"
    size_name = ("B", "KB", "MB", "GB", "TB")
    i = 0
    while size_bytes >= 1024 and i < len(size_name) - 1:
        size_bytes /= 1024.0
        i += 1
    return f"{size_bytes:.2f} {size_name[i]}"

def get_dir_size(path):
    expanded_path = os.path.expanduser(path)
    total_size = 0
    num_files = 0
    if not os.path.exists(expanded_path):
        return 0, 0
    
    try:
        if os.path.isfile(expanded_path):
            return os.path.getsize(expanded_path), 1
        
        for dirpath, dirnames, filenames in os.walk(expanded_path):
            for f in filenames:
                fp = os.path.join(dirpath, f)
                if not os.path.islink(fp):
                    try:
                        total_size += os.path.getsize(fp)
                        num_files += 1
                    except (OSError, FileNotFoundError, PermissionError):
                        pass
    except (OSError, PermissionError):
        pass
    return total_size, num_files

def scan_large_files(root_dir, size_threshold_mb=100):
    expanded_root = os.path.expanduser(root_dir)
    threshold = size_threshold_mb * 1024 * 1024
    large_files = []
    
    # Exclude system and large personal libraries to keep scanning fast and safe
    exclude_dirs = {
        'Library', 'Applications', 'System', 'Developer', '.git', 'node_modules', 
        'venv', '.venv', 'env', '.env', 'Pictures', 'Music', 'Movies'
    }
    
    print(f"\n{YELLOW}Scanning {expanded_root} for files larger than {size_threshold_mb}MB...{RESET}")
    print(f"{YELLOW}Note: System folders like Library/Applications/Movies/Pictures/Music/node_modules are skipped.{RESET}")
    
    try:
        for dirpath, dirnames, filenames in os.walk(expanded_root):
            # Exclude directories in-place
            dirnames[:] = [d for d in dirnames if d not in exclude_dirs and not d.startswith('.')]
            
            for f in filenames:
                fp = os.path.join(dirpath, f)
                if not os.path.islink(fp):
                    try:
                        sz = os.path.getsize(fp)
                        if sz >= threshold:
                            large_files.append((fp, sz))
                    except (OSError, FileNotFoundError, PermissionError):
                        pass
    except (OSError, PermissionError) as e:
        print(f"{RED}Error accessing path: {e}{RESET}")
        
    large_files.sort(key=lambda x: x[1], reverse=True)
    return large_files

def get_file_hash(filepath, block_size=65536):
    hasher = hashlib.md5()
    try:
        with open(filepath, 'rb') as f:
            buf = f.read(block_size)
            while len(buf) > 0:
                hasher.update(buf)
                buf = f.read(block_size)
        return hasher.hexdigest()
    except (OSError, PermissionError):
        return None

def find_duplicates(target_dir):
    expanded_dir = os.path.expanduser(target_dir)
    if not os.path.exists(expanded_dir):
        print(f"{RED}Directory {target_dir} does not exist.{RESET}")
        return {}
        
    print(f"\n{YELLOW}Scanning {expanded_dir} for duplicate files (size > 5MB)...{RESET}")
    
    size_map = {}
    total_files_checked = 0
    try:
        for dirpath, dirnames, filenames in os.walk(expanded_dir):
            dirnames[:] = [d for d in dirnames if d not in {'.git', 'node_modules', 'venv', '.venv'}]
            for f in filenames:
                fp = os.path.join(dirpath, f)
                if not os.path.islink(fp):
                    try:
                        sz = os.path.getsize(fp)
                        if sz > 5 * 1024 * 1024:  # Only look at files > 5MB to be practical
                            size_map.setdefault(sz, []).append(fp)
                            total_files_checked += 1
                    except (OSError, FileNotFoundError):
                        pass
    except (OSError, PermissionError) as e:
        print(f"{RED}Error scanning: {e}{RESET}")
        
    print(f"Hashed {total_files_checked} files for comparison...")
    
    duplicates = {}
    for sz, paths in size_map.items():
        if len(paths) > 1:
            hash_map = {}
            for p in paths:
                h = get_file_hash(p)
                if h:
                    hash_map.setdefault(h, []).append(p)
            for h, file_list in hash_map.items():
                if len(file_list) > 1:
                    duplicates[h] = (sz, file_list)
                    
    return duplicates

def inspect_directory_contents(path):
    expanded = os.path.expanduser(path)
    if not os.path.exists(expanded):
        print(f"{RED}Directory does not exist.{RESET}")
        return
    
    print(f"\n{CYAN}--- Large subfolders/files in {path} ---{RESET}")
    items = []
    try:
        for item in os.listdir(expanded):
            full_path = os.path.join(expanded, item)
            size, _ = get_dir_size(full_path)
            items.append((item, size))
    except (OSError, PermissionError) as e:
        print(f"{RED}Could not read directory contents: {e}{RESET}")
        return
        
    items.sort(key=lambda x: x[1], reverse=True)
    for name, size in items[:25]:  # top 25
        print(f"  {format_size(size):<12} - {name}")

def clean_path_safely(path, label):
    expanded = os.path.expanduser(path)
    if not os.path.exists(expanded):
        print(f"{RED}Path {path} does not exist.{RESET}")
        return
        
    size, num_files = get_dir_size(path)
    if size == 0:
        print(f"{GREEN}{label} is already empty!{RESET}")
        return
        
    print(f"\n{RED}{BOLD}WARNING: You are about to clear {label} ({path}){RESET}")
    print(f"This will free up approximately {CYAN}{format_size(size)}{RESET} ({num_files} files).")
    confirm = input(f"Are you sure you want to clean this? (type '{YELLOW}yes{RESET}' to confirm): ").strip().lower()
    
    if confirm == 'yes':
        print(f"Cleaning {label}...")
        import shutil
        skipped = []
        if os.path.isdir(expanded):
            # Safe cleanup: delete contents, not the directory itself.
            try:
                entries = os.listdir(expanded)
            except PermissionError as e:
                print(f"{RED}Cannot list directory: {e}{RESET}")
                return
            for filename in entries:
                file_path = os.path.join(expanded, filename)
                try:
                    if os.path.isfile(file_path) or os.path.islink(file_path):
                        os.unlink(file_path)
                    elif os.path.isdir(file_path):
                        shutil.rmtree(file_path)
                except PermissionError:
                    skipped.append(filename)
                    print(f"  {YELLOW}Skipped (protected): {filename}{RESET}")
                except Exception as e:
                    skipped.append(filename)
                    print(f"  {RED}Failed to delete {filename}: {e}{RESET}")
        else:
            try:
                os.remove(expanded)
            except PermissionError as e:
                print(f"{RED}Cannot delete file (permission denied): {e}{RESET}")
                return

        # Re-check size
        new_size, _ = get_dir_size(path)
        freed = size - new_size
        if skipped:
            print(f"{YELLOW}Skipped {len(skipped)} protected item(s) that require higher privileges.{RESET}")
        print(f"{GREEN}Done! Freed {format_size(freed)}.{RESET}")
    else:
        print(f"{YELLOW}Cleanup cancelled.{RESET}")

def run_storage_audit():
    print(f"\n{CYAN}==============================================={RESET}")
    print(f"{CYAN}          macOS STORAGE AUDIT & CLEANER        {RESET}")
    print(f"{CYAN}==============================================={RESET}")
    print("Scanning standard junk and cache locations. Please wait...\n")
    
    audit_results = {}
    total_junk_size = 0
    
    for name, path in STANDARD_PATHS.items():
        expanded = os.path.expanduser(path)
        if os.path.exists(expanded):
            size, count = get_dir_size(path)
            audit_results[name] = (path, size, count)
            total_junk_size += size
        else:
            audit_results[name] = (path, 0, 0)
            
    # Print results table
    print(f"{BOLD}{'Category':<30} | {'Size':<12} | {'Files Count':<10}{RESET}")
    print("-" * 60)
    for name, (path, size, count) in audit_results.items():
        size_str = format_size(size)
        if size > 1024 * 1024 * 1024:  # > 1GB
            size_str = f"{RED}{size_str}{RESET}"
        elif size > 100 * 1024 * 1024: # > 100MB
            size_str = f"{YELLOW}{size_str}{RESET}"
        else:
            size_str = f"{GREEN}{size_str}{RESET}"
            
        print(f"{name:<30} | {size_str:<21} | {count:<10}")
        
    print("-" * 60)
    print(f"{BOLD}Total Audited Cache/Junk Space:{RESET} {CYAN}{format_size(total_junk_size)}{RESET}")
    return audit_results

def scan_unused_applications(min_size_mb=100, unused_days=30):
    apps = []
    app_dirs = ["/Applications", os.path.expanduser("~/Applications")]
    now = time.time()
    
    print(f"\n{YELLOW}Scanning applications for size > {min_size_mb}MB that haven't been accessed in {unused_days}+ days...{RESET}")
    
    for app_dir in app_dirs:
        if not os.path.exists(app_dir):
            continue
        try:
            for item in os.listdir(app_dir):
                if item.endswith(".app"):
                    app_path = os.path.join(app_dir, item)
                    
                    # Get last access time of the bundle folder or main executable
                    try:
                        last_access = os.path.getatime(app_path)
                        # Also check the main executable
                        macos_path = os.path.join(app_path, "Contents", "MacOS")
                        if os.path.exists(macos_path):
                            for sub_item in os.listdir(macos_path):
                                sub_path = os.path.join(macos_path, sub_item)
                                if os.path.isfile(sub_path):
                                    last_access = max(last_access, os.path.getatime(sub_path))
                    except Exception:
                        continue
                        
                    days_unused = int((now - last_access) / (24 * 3600))
                    if days_unused >= unused_days:
                        # Get size
                        size, _ = get_dir_size(app_path)
                        if size >= min_size_mb * 1024 * 1024:
                            apps.append({
                                "name": item,
                                "path": app_path,
                                "size": size,
                                "days_unused": days_unused,
                                "last_accessed": datetime.fromtimestamp(last_access).strftime('%Y-%m-%d')
                            })
        except Exception as e:
            print(f"{RED}Error scanning apps in {app_dir}: {e}{RESET}")
            
    apps.sort(key=lambda x: (x["days_unused"], x["size"]), reverse=True)
    return apps

class DashboardHTTPRequestHandler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        # Mute standard console logging of HTTP requests to avoid spamming the console
        pass
        
    def do_GET(self):
        parsed_url = urllib.parse.urlparse(self.path)
        path = parsed_url.path
        query = urllib.parse.parse_qs(parsed_url.query)
        
        # Serve frontend dashboard
        if path in ("/", "/index.html", "/dashboard.html"):
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            
            # Read dashboard.html from disk relative to script location
            script_dir = os.path.dirname(os.path.abspath(__file__))
            html_path = os.path.join(script_dir, "dashboard.html")
            
            try:
                with open(html_path, "r", encoding="utf-8") as f:
                    self.wfile.write(f.read().encode("utf-8"))
            except FileNotFoundError:
                self.wfile.write(b"<h1>dashboard.html not found!</h1> Please make sure dashboard.html is in the same folder as the script.")
            return

        # API Endpoints
        if path == "/api/scan":
            self.send_json_response(self.handle_api_scan())
        elif path == "/api/unused-apps":
            min_size = int(query.get("min_size", [100])[0])
            days = int(query.get("days", [30])[0])
            self.send_json_response(scan_unused_applications(min_size, days))
        elif path == "/api/large-files":
            threshold = int(query.get("threshold", [100])[0])
            root = query.get("root", ["~"])[0]
            self.send_json_response(scan_large_files(root, threshold))
        elif path == "/api/duplicates":
            root = query.get("root", ["~/Downloads"])[0]
            duplicates = find_duplicates(root)
            # format duplicates to list for easier JSON processing
            dup_list = []
            for h, (sz, paths) in duplicates.items():
                dup_list.append({
                    "hash": h,
                    "size": sz,
                    "size_str": format_size(sz),
                    "wasted": sz * (len(paths) - 1),
                    "wasted_str": format_size(sz * (len(paths) - 1)),
                    "paths": paths
                })
            # Sort by wasted size descending
            dup_list.sort(key=lambda x: x["wasted"], reverse=True)
            self.send_json_response(dup_list)
        elif path == "/api/inspect":
            target_path = query.get("path", [""])[0]
            if not target_path:
                self.send_error_response("Missing 'path' parameter")
                return
            self.send_json_response(self.handle_api_inspect(target_path))
        else:
            self.send_response(404)
            self.end_headers()
            self.wfile.write(b"Not Found")
            
    def do_POST(self):
        parsed_url = urllib.parse.urlparse(self.path)
        path = parsed_url.path
        
        if path == "/api/clean":
            content_length = int(self.headers['Content-Length'])
            post_data = self.rfile.read(content_length)
            try:
                data = json.loads(post_data.decode('utf-8'))
                target_path = data.get("path")
                label = data.get("label", "Selected Folder")
                if not target_path:
                    self.send_error_response("Missing 'path' parameter")
                    return
                res = self.handle_api_clean(target_path, label)
                self.send_json_response(res)
            except Exception as e:
                self.send_error_response(str(e))
        else:
            self.send_response(404)
            self.end_headers()
            
    def send_json_response(self, data):
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        self.wfile.write(json.dumps(data).encode("utf-8"))
        
    def send_error_response(self, msg):
        self.send_response(400)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(json.dumps({"error": msg}).encode("utf-8"))
        
    def handle_api_scan(self):
        audit_results = {}
        total_junk_size = 0
        for name, path in STANDARD_PATHS.items():
            expanded = os.path.expanduser(path)
            if os.path.exists(expanded):
                size, count = get_dir_size(path)
                audit_results[name] = {
                    "path": path,
                    "size": size,
                    "size_str": format_size(size),
                    "count": count
                }
                total_junk_size += size
            else:
                audit_results[name] = {
                    "path": path,
                    "size": 0,
                    "size_str": "0 B",
                    "count": 0
                }
        return {"categories": audit_results, "total_junk_size": total_junk_size, "total_junk_size_str": format_size(total_junk_size)}

    def handle_api_inspect(self, path):
        expanded = os.path.expanduser(path)
        if not os.path.exists(expanded):
            return {"error": "Path does not exist"}
        
        items = []
        try:
            for item in os.listdir(expanded):
                full_path = os.path.join(expanded, item)
                size, _ = get_dir_size(full_path)
                items.append({
                    "name": item,
                    "path": os.path.join(path, item),
                    "size": size,
                    "size_str": format_size(size)
                })
        except Exception as e:
            return {"error": str(e)}
            
        items.sort(key=lambda x: x["size"], reverse=True)
        return {"items": items[:50]} # Top 50

    def handle_api_clean(self, path, label):
        expanded = os.path.expanduser(path)
        if not os.path.exists(expanded):
            return {"success": False, "error": "Path does not exist"}
            
        import shutil
        size, _ = get_dir_size(path)
        skipped = []
        deleted = 0

        if os.path.isdir(expanded):
            try:
                entries = os.listdir(expanded)
            except PermissionError as e:
                return {"success": False, "error": str(e)}

            for filename in entries:
                file_path = os.path.join(expanded, filename)
                try:
                    if os.path.isfile(file_path) or os.path.islink(file_path):
                        os.unlink(file_path)
                        deleted += 1
                    elif os.path.isdir(file_path):
                        shutil.rmtree(file_path)
                        deleted += 1
                except PermissionError:
                    skipped.append(filename)
                except Exception as e:
                    skipped.append(f"{filename} ({e})")
        else:
            try:
                os.remove(expanded)
                deleted += 1
            except PermissionError as e:
                return {"success": False, "error": str(e)}

        new_size, _ = get_dir_size(path)
        freed = size - new_size
        result = {
            "success": True,
            "freed_str": format_size(freed),
            "deleted": deleted,
        }
        if skipped:
            result["warning"] = f"Skipped {len(skipped)} protected item(s): {', '.join(skipped[:5])}"
        return result

def start_web_server(port=8000):
    server_address = ('', port)
    httpd = HTTPServer(server_address, DashboardHTTPRequestHandler)
    print(f"\n{GREEN}{BOLD}================================================={RESET}")
    print(f"{GREEN}{BOLD}      WEB DASHBOARD STARTED ON PORT {port}       {RESET}")
    print(f"{GREEN}{BOLD}================================================={RESET}")
    url = f"http://localhost:{port}"
    print(f"To open the dashboard, open your browser and go to: {CYAN}{url}{RESET}")
    print(f"Press {RED}Ctrl+C{RESET} to stop the server and return to the main menu.\n")
    
    # Try to open browser automatically
    try:
        webbrowser.open(url)
    except Exception:
        pass
        
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print(f"\n{YELLOW}Stopping web server...{RESET}")
        httpd.server_close()

def generate_full_report(audit_results):
    report_file = os.path.expanduser("~/Desktop/macOS_Storage_Cleanup_Report.txt")
    # If Desktop doesn't work or isn't accessible, write in the current workspace
    try:
        f = open(report_file, "w")
    except (OSError, PermissionError):
        report_file = "./macOS_Storage_Cleanup_Report.txt"
        f = open(report_file, "w")
        
    with f:
        f.write("="*60 + "\n")
        f.write("         macOS STORAGE DETAILED REPORT\n")
        f.write(f"         Generated on: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
        f.write("="*60 + "\n\n")
        
        f.write("1. STANDARDIZED CACHE & JUNK LOCATIONS:\n")
        total_junk = 0
        for name, (path, size, count) in audit_results.items():
            f.write(f"- {name} ({path}):\n")
            f.write(f"  Size: {format_size(size)} | Files: {count}\n")
            total_junk += size
        f.write(f"\nTotal Audited Junk Space: {format_size(total_junk)}\n\n")
        
        f.write("="*60 + "\n")
        f.write("End of report. Run system_cleaner.py to clear specific caches.\n")
        
    print(f"\n{GREEN}Full text report saved successfully to: {report_file}{RESET}")

def main_menu():
    audit_results = run_storage_audit()
    
    while True:
        print(f"\n{BOLD}Choose an action:{RESET}")
        print(f" 1. {CYAN}Re-scan{RESET} standard locations")
        print(f" 2. {CYAN}Inspect subfolders{RESET} of a specific cache/junk directory")
        print(f" 3. {CYAN}Clean a standard cache/junk folder{RESET} (safely with prompt)")
        print(f" 4. {CYAN}Scan for large files{RESET} in Home directory (e.g., downloads/documents)")
        print(f" 5. {CYAN}Scan for duplicate files{RESET} in a directory")
        print(f" 6. {CYAN}Scan for unused applications{RESET}")
        print(f" 7. {CYAN}Launch Web Dashboard (Browser GUI){RESET}")
        print(f" 8. {CYAN}Generate full text report{RESET}")
        print(f" 9. {RED}Exit{RESET}")
        
        choice = input("\nEnter choice (1-9): ").strip()
        
        if choice == '1':
            audit_results = run_storage_audit()
        elif choice == '2':
            print("\nAvailable directories to inspect:")
            keys = list(STANDARD_PATHS.keys())
            for idx, key in enumerate(keys, 1):
                print(f"  {idx}. {key} ({STANDARD_PATHS[key]})")
            try:
                dir_choice = int(input(f"\nSelect folder to inspect (1-{len(keys)}): ")) - 1
                if 0 <= dir_choice < len(keys):
                    inspect_directory_contents(STANDARD_PATHS[keys[dir_choice]])
                else:
                    print(f"{RED}Invalid option.{RESET}")
            except ValueError:
                print(f"{RED}Please enter a valid number.{RESET}")
        elif choice == '3':
            print("\nSelect folder to clean:")
            keys = list(STANDARD_PATHS.keys())
            for idx, key in enumerate(keys, 1):
                print(f"  {idx}. {key} ({STANDARD_PATHS[key]})")
            try:
                clean_choice = int(input(f"\nSelect folder to clean (1-{len(keys)}): ")) - 1
                if 0 <= clean_choice < len(keys):
                    key = keys[clean_choice]
                    clean_path_safely(STANDARD_PATHS[key], key)
                else:
                    print(f"{RED}Invalid option.{RESET}")
            except ValueError:
                print(f"{RED}Please enter a valid number.{RESET}")
        elif choice == '4':
            try:
                threshold = int(input("Enter size threshold in MB (default 100): ") or "100")
            except ValueError:
                threshold = 100
            root = input("Enter directory to scan (default is your User Home folder '~'): ").strip() or "~"
            large_files = scan_large_files(root, threshold)
            if not large_files:
                print(f"{GREEN}No files found larger than {threshold}MB!{RESET}")
            else:
                print(f"\n{CYAN}--- Top 25 Large Files found (>{threshold}MB) ---{RESET}")
                for fp, sz in large_files[:25]:
                    print(f"  {format_size(sz):<12} - {fp}")
        elif choice == '5':
            root = input("Enter directory to scan for duplicates (default is '~/Downloads'): ").strip() or "~/Downloads"
            duplicates = find_duplicates(root)
            if not duplicates:
                print(f"{GREEN}No duplicate files (size > 5MB) found in {root}!{RESET}")
            else:
                print(f"\n{YELLOW}--- Duplicate Groups Found (Size > 5MB) ---{RESET}")
                total_wasted = 0
                for h, (sz, paths) in duplicates.items():
                    wasted_group = sz * (len(paths) - 1)
                    total_wasted += wasted_group
                    print(f"\n{BOLD}Duplicate Group (File Size: {format_size(sz)}, potential waste: {format_size(wasted_group)}):{RESET}")
                    for idx, p in enumerate(paths, 1):
                        print(f"  [{idx}] {p}")
                print(f"\n{CYAN}Total potential space saved by deleting duplicates: {format_size(total_wasted)}{RESET}")
        elif choice == '6':
            try:
                min_size = int(input("Enter minimum app size in MB (default 100): ") or "100")
            except ValueError:
                min_size = 100
            try:
                days = int(input("Enter minimum days since last access (default 30): ") or "30")
            except ValueError:
                days = 30
            unused_apps = scan_unused_applications(min_size, days)
            if not unused_apps:
                print(f"{GREEN}No applications found matching those criteria!{RESET}")
            else:
                print(f"\n{CYAN}--- Unused Applications Found (Size > {min_size}MB, Unused > {days} days) ---{RESET}")
                print(f"{BOLD}{'Application Name':<45} | {'Size':<12} | {'Unused Days':<12} | {'Last Accessed':<12}{RESET}")
                print("-" * 90)
                for app in unused_apps:
                    print(f"{app['name']:<45} | {format_size(app['size']):<12} | {app['days_unused']:<12} | {app['last_accessed']:<12}")
        elif choice == '7':
            start_web_server()
        elif choice == '8':
            generate_full_report(audit_results)
        elif choice == '9':
            print(f"\n{GREEN}Goodbye!{RESET}")
            break
        else:
            print(f"{RED}Invalid choice. Please choose between 1 and 9.{RESET}")
        
        input(f"\n{YELLOW}Press Enter to return to menu...{RESET}")

if __name__ == "__main__":
    try:
        main_menu()
    except KeyboardInterrupt:
        print(f"\n\n{RED}Scan cancelled by user. Goodbye!{RESET}")
        sys.exit(0)
