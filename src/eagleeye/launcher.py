import os
import sys
import threading
import time
import tkinter as tk
from tkinter import filedialog, messagebox, scrolledtext

# --- IMPORT MODEL ---
try:
    from src.eagleeye import scan
except ImportError as e:
    try:
        import scan
    except ImportError:
        messagebox.showerror("Error", f"Could not import scan module.\n{e}")
        sys.exit(1)

# --- PATH FIX ---
current_dir = os.path.dirname(os.path.abspath(__file__))
if current_dir not in sys.path:
    sys.path.append(current_dir)


# --- LOGGING ---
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


# --- GUI CLASS ---
class EagleEyeLauncher:
    def __init__(self, root):
        self.root = root
        self.root.title("EagleEye Scanner v2.1")
        self.root.geometry("1000x750")  # Made wider to fit the Category column

        self.target_path = tk.StringVar()
        self.is_scanning = False

        # --- NEW SIMPLIFIED VARIABLES ---
        self.check_duplicates = tk.BooleanVar(value=True)  # Default ON
        self.check_quality = tk.BooleanVar(value=False)  # Default OFF

        self._setup_ui()

    def _setup_ui(self):
        # Header
        header_frame = tk.Frame(self.root, pady=15, bg="#f0f0f0")
        header_frame.pack(fill=tk.X)
        tk.Label(
            header_frame,
            text="EagleEye Audit Verification",
            font=("Segoe UI", 16, "bold"),
            bg="#f0f0f0",
        ).pack()

        # 1. Configuration
        control_frame = tk.LabelFrame(
            self.root, text="1. Configuration", padx=15, pady=15
        )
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
        control_frame.columnconfigure(1, weight=1)

        # 2. Scan Options (Simplified)
        options_frame = tk.LabelFrame(
            self.root, text="2. Scan Options", padx=15, pady=15
        )
        options_frame.pack(fill=tk.X, padx=15, pady=5)

        # OPTION A: Duplicates
        chk_dupe = tk.Checkbutton(
            options_frame,
            text="Scan for Duplicates (Cross-Brand & Re-use)",
            variable=self.check_duplicates,
            font=("Segoe UI", 10),
        )
        chk_dupe.grid(row=0, column=0, sticky="w", padx=20)

        # OPTION B: Quality
        chk_qual = tk.Checkbutton(
            options_frame,
            text="Analyze Image Quality (Blur, Lighting, Resolution)",
            variable=self.check_quality,
            font=("Segoe UI", 10),
        )
        chk_qual.grid(row=0, column=1, sticky="w", padx=20)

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
        self.btn_start.pack(fill=tk.X, padx=15, pady=15)

        # Logs
        log_frame = tk.LabelFrame(self.root, text="Live Progress Log", padx=5, pady=5)
        log_frame.pack(fill=tk.BOTH, expand=True, padx=15, pady=(0, 15))
        self.log_text = scrolledtext.ScrolledText(
            log_frame, state="disabled", font=("Consolas", 9)
        )
        self.log_text.pack(fill=tk.BOTH, expand=True)
        sys.stdout = TextRedirector(self.log_text)
        sys.stderr = TextRedirector(self.log_text)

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

        # Config Dictionary
        scan_options = {
            "check_duplicates": self.check_duplicates.get(),
            "check_quality": self.check_quality.get(),
        }

        threading.Thread(
            target=self.run_scan, args=(path, scan_options), daemon=True
        ).start()

    def run_scan(self, target_path, scan_options):
        try:
            print(f"Initializing scan for: {target_path}")
            print(
                f"Modes: Duplicates={'ON' if scan_options['check_duplicates'] else 'OFF'} | Quality={'ON' if scan_options['check_quality'] else 'OFF'}"
            )

            start_time = time.time()
            records, skipped_files = scan.scan_directory(target_path, scan_options)

            print(f"\nScan complete. Found {len(records)} valid images.")
            print("Generating business insights...")
            insights = scan.generate_business_insights(records)
            duration = time.time() - start_time

            # --- HTML REPORT GENERATION ---
            print("Formatting HTML report...")

            # 1. Auditor Table Helper
            def create_auditor_rows(stats):
                if not stats:
                    return "<tr><td colspan='4'>No auditor data found.</td></tr>"
                rows = ""
                for auditor, data in stats.items():
                    # If we didn't scan duplicates, we can't show efficiency
                    if data["unique_images"] == "N/A":
                        note = (
                            "<span style='color:#777;'>Duplicate Scan Disabled</span>"
                        )
                        unique_display = "-"
                    else:
                        unique_display = data["unique_images"]
                        if data["total_uploads"] > data["unique_images"]:
                            dupes = data["total_uploads"] - data["unique_images"]
                            note = f"<span style='color:orange; font-weight:bold;'>⚠️ {dupes} duplicates</span>"
                        else:
                            note = "<span style='color:green; font-weight:bold;'>✅ Clean</span>"

                    rows += f"<tr><td>{auditor}</td><td>{data['total_uploads']}</td><td>{unique_display}</td><td>{note}</td></tr>"
                return rows

            # 2. Conflict Table Helper (Duplicates)
            def create_conflict_rows(conflicts):
                if not scan_options["check_duplicates"]:
                    return "<tr><td colspan='7' style='text-align:center; color:#777;'>Duplicate scanning was disabled for this run.</td></tr>"
                if not conflicts:
                    return "<tr><td colspan='7' style='text-align:center; color:green;'>✅ No cross-brand conflicts found.</td></tr>"

                rows = ""
                group_id = 1
                for conflict in conflicts:
                    for index, f in enumerate(conflict["files"]):
                        number_display = (
                            f"<strong>{group_id}.</strong>" if index == 0 else ""
                        )
                        quality_note = ""
                        if "quality_flags" in f and f["quality_flags"]:
                            issues = ", ".join(f["quality_flags"])
                            quality_note = (
                                f"<br><span class='badge-quality'>⚠️ {issues}</span>"
                            )

                        rows += f"""
                        <tr class="group-{group_id % 2}">
                            <td style="vertical-align: top;">{number_display}</td>
                            <td>{f.get("category", "N/A")}</td> <td>{f.get("company", "N/A")}</td>
                            <td><span class="tag">{f.get("brand", "N/A")}</span></td>
                            <td>{f.get("region", "N/A")}</td>
                            <td>{f.get("auditor", "N/A")}</td>
                            <td class="filename" title="{f["path"]}">{os.path.basename(f["path"])} {quality_note}</td>
                        </tr>
                        """
                    rows += "<tr><td colspan='7' class='divider'></td></tr>"
                    group_id += 1
                return rows

            # 3. Quality Table Helper (Issues)
            def create_quality_rows(all_records):
                if not scan_options["check_quality"]:
                    return ""

                bad_images = [
                    r
                    for r in all_records
                    if r.quality_metrics and r.quality_metrics.get("quality_issues")
                ]
                if not bad_images:
                    return ""

                rows = """
                <h2>📷 Quality Control Flags</h2>
                <p>Images flagged as potentially unusable. Location details included.</p>
                <table>
                    <thead>
                        <tr>
                            <th style="width: 10%">Category</th> <th style="width: 10%">Company</th>
                            <th style="width: 10%">Brand</th>
                            <th style="width: 10%">Region</th>
                            <th style="width: 15%">Auditor</th>
                            <th style="width: 25%">Image File</th>
                            <th>Quality Issue</th>
                        </tr>
                    </thead>
                    <tbody>
                """
                for r in bad_images:
                    issues_html = ""
                    for issue in r.quality_metrics["quality_issues"]:
                        bg, txt, brd = "#ffe6e6", "#c0392b", "#ffcccc"
                        if "Very" in issue or "Too" in issue:
                            bg, txt, brd = "#fff0e6", "#d35400", "#fadbd8"
                        issues_html += f'<span style="background:{bg}; color:{txt}; padding:3px 8px; border-radius:10px; font-weight:bold; font-size:0.8em; margin-right:4px; border:1px solid {brd}; white-space:nowrap; display:inline-block; margin-bottom:2px;">{issue}</span>'

                    rows += f"""
                    <tr>
                        <td>{r.category or "N/A"}</td> <td>{r.company or "N/A"}</td>
                        <td>{r.brand or "N/A"}</td>
                        <td>{r.region or "N/A"}</td>
                        <td>{r.field_auditor or "N/A"}</td>
                        <td class="filename" title="{r.full_path}">{r.filename}</td>
                        <td>{issues_html}</td>
                    </tr>
                    """
                rows += "</tbody></table>"
                return rows

            # CSS & HTML Template
            css = """
            <style>
                body { font-family: 'Segoe UI', sans-serif; margin: 20px; background: #f4f4f9; color: #333; }
                .container { max-width: 1400px; margin: 0 auto; background: white; padding: 30px; border-radius: 8px; box-shadow: 0 2px 10px rgba(0,0,0,0.1); }
                h1 { color: #2c3e50; border-bottom: 2px solid #3498db; padding-bottom: 10px; }
                h2 { color: #34495e; margin-top: 30px; border-left: 5px solid #e74c3c; padding-left: 10px; }
                .meta { background: #e8f4f8; padding: 15px; border-radius: 5px; margin-bottom: 20px; border-left: 5px solid #3498db; }
                table { width: 100%; border-collapse: collapse; margin-top: 10px; table-layout: fixed; }
                th, td { padding: 12px 10px; text-align: left; border-bottom: 1px solid #eee; word-wrap: break-word; }
                th { background-color: #2c3e50; color: white; position: sticky; top: 0; }
                .divider { background-color: #ccc; height: 2px; padding: 0 !important; }
                .group-1 { background-color: #ffffff; }
                .group-0 { background-color: #f8fbff; }
                .tag { background-color: #e1ecf4; color: #39739d; padding: 2px 6px; border-radius: 4px; font-size: 0.9em; }
                .filename { font-family: 'Consolas', monospace; font-size: 0.9em; color: #d35400; }
                .footer { margin-top: 40px; font-size: 0.8em; text-align: center; color: #777; border-top: 1px solid #eee; padding-top: 20px;}
                .badge-quality { background-color: #ffe6e6; color: #c0392b; padding: 2px 6px; border-radius: 4px; font-size: 0.8em; border: 1px solid #ffcccc; display: inline-block; margin-top: 4px;}
            </style>
            """

            html_content = f"""
            <!DOCTYPE html>
            <html>
            <head><title>EagleEye Report</title>{css}</head>
            <body>
                <div class="container">
                    <h1>🦅 EagleEye Audit Report</h1>
                    <div class="meta">
                        <strong>Date:</strong> {time.strftime("%Y-%m-%d %H:%M:%S")}<br>
                        <strong>Target:</strong> {target_path}<br>
                        <strong>Time:</strong> {round(duration, 2)}s |
                        <strong>Images:</strong> {len(records)}<br>
                        <strong>Modes:</strong> Duplicates: {"ON" if scan_options["check_duplicates"] else "OFF"}, Quality: {"ON" if scan_options["check_quality"] else "OFF"}
                    </div>

                    <h2>👥 Auditor Performance</h2>
                    <table>
                        <thead><tr><th>Auditor</th><th>Uploads</th><th>Unique</th><th>Note</th></tr></thead>
                        <tbody>{create_auditor_rows(insights["auditor_stats"])}</tbody>
                    </table>

                    {create_quality_rows(records)}

                    <h2>⚠️ Cross-Brand Conflicts</h2>
                    <table>
                        <thead><tr>
                            <th style="width:50px">No.</th>
                            <th style="width:10%">Category</th> <th style="width:12%">Company</th>
                            <th style="width:12%">Brand</th>
                            <th style="width:10%">Region</th>
                            <th style="width:15%">Auditor</th>
                            <th>File</th>
                        </tr></thead>
                        <tbody>{create_conflict_rows(insights["cross_brand_duplicates"])}</tbody>
                    </table>

                    <div class="footer">Generated by EagleEye Scanner</div>
                </div>
            </body>
            </html>
            """

            # Save
            filename = f"EagleEye_Report_{int(time.time())}.html"
            output_path = os.path.join(os.path.expanduser("~"), "Downloads", filename)
            with open(output_path, "w", encoding="utf-8") as f:
                f.write(html_content)

            print("\nSUCCESS! Report saved.")
            self.root.after(
                0,
                lambda: messagebox.showinfo(
                    "Done", f"Scan Complete.\nReport: {filename}"
                ),
            )

        except Exception as e:
            print(f"Error: {e}")
            import traceback

            traceback.print_exc()
            self.root.after(0, lambda err=e: messagebox.showerror("Error", str(err)))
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
