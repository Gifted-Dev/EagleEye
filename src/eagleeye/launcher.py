import os
import sys
import threading
import time
import tkinter as tk
from tkinter import filedialog, messagebox, scrolledtext

# --- 2. ARCHITECTURE: MODEL IMPORT ---
try:
    from src.eagleeye import scan
except ImportError as e:
    messagebox.showerror(
        "Configuration Error",
        f"Could not import the scanner module.\n\nPython Error: {e}\n\nPlease ensure 'scan.py' is inside 'src/eagleeye/' and that 'launcher.py' is in the root folder.",
    )
    sys.exit(1)

# --- 1. ARCHITECTURE: PATH FIX ---
current_dir = os.path.dirname(os.path.abspath(__file__))
if current_dir not in sys.path:
    sys.path.append(current_dir)
# ---------------------------------


# --- 3. ARCHITECTURE: THREAD-SAFE LOGGING ---
class TextRedirector:
    def __init__(self, widget, tag="stdout"):
        self.widget = widget
        self.tag = tag

    def write(self, str_content):
        self.widget.after(0, self._append_text, str_content)

    def _append_text(self, str_content):
        self.widget.configure(state="normal")
        self.widget.insert(tk.END, str_content, (self.tag,))
        self.widget.see(tk.END)
        self.widget.configure(state="disabled")

    def flush(self):
        pass


# --- 4. ARCHITECTURE: CONTROLLER & VIEW ---
class EagleEyeLauncher:
    def __init__(self, root):
        self.root = root
        self.root.title("EagleEye Scanner")
        self.root.geometry("750x600")

        self.target_path = tk.StringVar()
        self.is_scanning = False

        self._setup_ui()

    def _setup_ui(self):
        # Header
        header_frame = tk.Frame(self.root, pady=15, bg="#f0f0f0")
        header_frame.pack(fill=tk.X)
        tk.Label(
            header_frame,
            text="EagleEye Duplicate Detector",
            font=("Segoe UI", 16, "bold"),
            bg="#f0f0f0",
        ).pack()

        # Configuration
        control_frame = tk.LabelFrame(self.root, text="Configuration", padx=15, pady=15)
        control_frame.pack(fill=tk.X, padx=15, pady=10)

        tk.Label(control_frame, text="Target Folder:").grid(row=0, column=0, sticky="w")

        self.lbl_path = tk.Entry(
            control_frame, textvariable=self.target_path, width=50, state="readonly"
        )
        self.lbl_path.grid(row=0, column=1, padx=10, sticky="ew")

        self.btn_browse = tk.Button(
            control_frame, text="Browse...", command=self.select_folder
        )
        self.btn_browse.grid(row=0, column=2)

        # Action Button
        self.btn_start = tk.Button(
            self.root,
            text="START SCAN",
            command=self.start_scan_thread,
            bg="#0078D7",
            fg="white",
            font=("Segoe UI", 12, "bold"),
            height=2,
        )
        self.btn_start.pack(fill=tk.X, padx=15, pady=5)

        # Logging
        log_frame = tk.LabelFrame(self.root, text="Live Progress Log", padx=5, pady=5)
        log_frame.pack(fill=tk.BOTH, expand=True, padx=15, pady=(0, 15))

        self.log_text = scrolledtext.ScrolledText(
            log_frame, state="disabled", font=("Consolas", 9)
        )
        self.log_text.pack(fill=tk.BOTH, expand=True)

        sys.stdout = TextRedirector(self.log_text)
        sys.stderr = TextRedirector(self.log_text)
        control_frame.columnconfigure(1, weight=1)

    def select_folder(self):
        folder = filedialog.askdirectory()
        if folder:
            self.target_path.set(folder)

    def start_scan_thread(self):
        path = self.target_path.get()
        if not path:
            messagebox.showwarning(
                "Input Required", "Please select a target folder first."
            )
            return

        if not os.path.isdir(path):
            messagebox.showerror("Error", "Selected path is not a valid directory.")
            return

        self.btn_start.config(
            state="disabled", text="Scanning... Please Wait", bg="#cccccc"
        )
        self.btn_browse.config(state="disabled")
        self.is_scanning = True

        self.log_text.configure(state="normal")
        self.log_text.delete(1.0, tk.END)
        self.log_text.configure(state="disabled")

        threading.Thread(target=self.run_scan, args=(path,), daemon=True).start()

    def run_scan(self, target_path):
        try:
            print(f"Initializing scan for: {target_path}")
            start_time = time.time()

            # 1. RUN MODEL logic
            records, skipped_files = scan.scan_directory(target_path)

            print(f"\nScan complete. Found {len(records)} valid images.")
            print("Generating business insights...")
            insights = scan.generate_business_insights(records)

            duration = time.time() - start_time

            # --- GENERATE HTML REPORT ---
            print("Formatting HTML report...")

            # Helper for Auditor Table
            def create_auditor_rows(stats):
                rows = ""
                if not stats:
                    return "<tr><td colspan='4'>No auditor data found.</td></tr>"
                for auditor, data in stats.items():
                    note = (
                        "<span style='color:green; font-weight:bold;'>✅ Clean</span>"
                    )
                    if data["total_uploads"] > data["unique_images"]:
                        dupes = data["total_uploads"] - data["unique_images"]
                        note = f"<span style='color:orange; font-weight:bold;'>⚠️ {dupes} duplicates</span>"

                    rows += f"""
                    <tr>
                        <td>{auditor}</td>
                        <td>{data["total_uploads"]}</td>
                        <td>{data["unique_images"]}</td>
                        <td>{note}</td>
                    </tr>
                    """
                return rows

            # --- UPDATED CONFLICT TABLE (No '#' symbol) ---
            def create_conflict_rows(conflicts):
                if not conflicts:
                    return "<tr><td colspan='6' style='text-align:center; color:green;'>✅ No cross-brand conflicts found. Excellent!</td></tr>"

                rows = ""
                group_id = 1

                for conflict in conflicts:
                    for index, f in enumerate(conflict["files"]):
                        # LOGIC: Only show "1." on the first row. Leave others blank.
                        # We removed the '#' so it looks like a standard list.
                        if index == 0:
                            number_display = f"<strong>{group_id}.</strong>"
                        else:
                            number_display = ""

                        filename = os.path.basename(f["path"])

                        # Region Fallback
                        region_display = f.get("region", "N/A")
                        if region_display == "N/A":
                            try:
                                parts = f["path"].split(os.sep)
                                if len(parts) > 3:
                                    region_display = parts[-3]
                            except Exception:
                                pass

                        rows += f"""
                        <tr class="group-{group_id % 2}">
                            <td style="vertical-align: top; color:#2c3e50;">{number_display}</td>
                            <td>{f.get("company", "N/A")}</td>
                            <td><span class="tag">{f.get("brand", "N/A")}</span></td>
                            <td>{region_display}</td>
                            <td>{f.get("auditor", "N/A")}</td>
                            <td class="filename" title="{f["path"]}">{filename}</td>
                        </tr>
                        """

                    # Add divider between groups
                    rows += "<tr><td colspan='6' class='divider'></td></tr>"
                    group_id += 1

                return rows

            # CSS Styling
            css = """
            <style>
                body { font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif; margin: 0; padding: 20px; background-color: #f4f4f9; color: #333; }
                .container { max-width: 1200px; margin: 0 auto; background: white; padding: 30px; border-radius: 8px; box-shadow: 0 2px 10px rgba(0,0,0,0.1); }
                h1 { color: #2c3e50; border-bottom: 2px solid #3498db; padding-bottom: 10px; }
                h2 { color: #34495e; margin-top: 30px; }
                .meta { background: #e8f4f8; padding: 15px; border-radius: 5px; margin-bottom: 20px; border-left: 5px solid #3498db; }

                table { width: 100%; border-collapse: collapse; margin-top: 10px; table-layout: fixed; }
                th, td { padding: 12px 10px; text-align: left; border-bottom: 1px solid #eee; word-wrap: break-word; }
                th { background-color: #2c3e50; color: white; position: sticky; top: 0; }

                /* Zebra Striping by Group */
                .divider { background-color: #ccc; height: 2px; padding: 0 !important; }
                .group-1 { background-color: #ffffff; }
                .group-0 { background-color: #f8fbff; }

                .tag { background-color: #e1ecf4; color: #39739d; padding: 2px 6px; border-radius: 4px; font-size: 0.9em; border: 1px solid #e1ecf4; }
                .filename { font-family: 'Consolas', monospace; font-size: 0.9em; color: #d35400; }

                .footer { margin-top: 40px; font-size: 0.8em; text-align: center; color: #777; border-top: 1px solid #eee; padding-top: 20px;}
            </style>
            """

            html_content = f"""
            <!DOCTYPE html>
            <html>
            <head>
                <title>EagleEye Scan Report</title>
                {css}
            </head>
            <body>
                <div class="container">
                    <h1>🦅 EagleEye Scan Report</h1>

                    <div class="meta">
                        <strong>Date:</strong> {time.strftime("%Y-%m-%d %H:%M:%S")}<br>
                        <strong>Target Folder:</strong> {target_path}<br>
                        <strong>Execution Time:</strong> {round(duration, 2)} seconds<br>
                        <strong>Total Images Scanned:</strong> {len(records)}
                    </div>

                    <h2>👥 Auditor Performance</h2>
                    <table>
                        <thead>
                            <tr>
                                <th>Auditor Name</th>
                                <th>Total Uploads</th>
                                <th>Unique Images</th>
                                <th>Efficiency Note</th>
                            </tr>
                        </thead>
                        <tbody>
                            {create_auditor_rows(insights["auditor_stats"])}
                        </tbody>
                    </table>

                    <h2>⚠️ Cross-Brand Conflict Details</h2>
                    <p>Images found in multiple brand folders simultaneously.</p>
                    <table>
                        <thead>
                            <tr>
                                <th style="width: 50px;">NO.</th>
                                <th style="width: 15%;">Company</th>
                                <th style="width: 15%;">Brand</th>
                                <th style="width: 15%;">Region</th>
                                <th style="width: 20%;">Auditor</th>
                                <th>Image File</th>
                            </tr>
                        </thead>
                        <tbody>
                            {create_conflict_rows(insights["cross_brand_duplicates"])}
                        </tbody>
                    </table>

                    <div class="footer">
                        Generated by EagleEye Scanner | Automated Duplicate Detection Tool
                    </div>
                </div>
            </body>
            </html>
            """

            # --- SAVE REPORT ---
            downloads_path = os.path.join(os.path.expanduser("~"), "Downloads")
            filename = f"EagleEye_Report_{int(time.time())}.html"
            output_path = os.path.join(downloads_path, filename)

            with open(output_path, "w", encoding="utf-8") as f:
                f.write(html_content)

            print("\nSUCCESS! HTML Report saved to Downloads.")
            self.root.after(
                0,
                lambda: messagebox.showinfo(
                    "Scan Complete",
                    f"Successfully processed {len(records)} images.\n\nHTML Report saved to Downloads:\n{filename}",
                ),
            )

        except Exception as e:
            print(f"\nCRITICAL ERROR: {e}")
            self.root.after(
                0,
                lambda error=e: messagebox.showerror(
                    "Error", f"An error occurred:\n{error}"
                ),
            )

        finally:
            self.root.after(0, self.reset_ui)

    def reset_ui(self):
        self.btn_start.config(state="normal", text="START SCAN", bg="#0078D7")
        self.btn_browse.config(state="normal")
        self.is_scanning = False


if __name__ == "__main__":
    root = tk.Tk()
    app = EagleEyeLauncher(root)
    root.mainloop()
