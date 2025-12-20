import json
import os
import sys
import threading
import time
import tkinter as tk
from tkinter import filedialog, messagebox, scrolledtext

# --- 2. ARCHITECTURE: MODEL IMPORT ---
# We import the "Model" (scan.py) so we can control it.
from src.eagleeye import scan


# --- 3. ARCHITECTURE: THREAD-SAFE LOGGING ---
class TextRedirector:
    """
    Intercepts sys.stdout (print statements) and sends them to the GUI.
    Uses .after() to ensure thread safety (View Layer).
    """

    def __init__(self, widget, tag="stdout"):
        self.widget = widget
        self.tag = tag

    def write(self, str_content):
        # Schedule the UI update on the Main Thread
        self.widget.after(0, self._append_text, str_content)

    def _append_text(self, str_content):
        self.widget.configure(state="normal")
        self.widget.insert(tk.END, str_content, (self.tag,))
        self.widget.see(tk.END)  # Auto-scroll to bottom
        self.widget.configure(state="disabled")

    def flush(self):
        pass  # Required for python file-like objects


# --- 4. ARCHITECTURE: CONTROLLER & VIEW ---
class EagleEyeApp:
    def __init__(self, root):
        self.root = root
        self.root.title("EagleEye Duplicate Detector")
        self.root.geometry("750x600")

        # State Variables
        self.target_path = tk.StringVar()
        self.is_scanning = False

        self._setup_ui()

    def _setup_ui(self):
        """Constructs the View Layer."""
        # Header
        header_frame = tk.Frame(self.root, pady=15, bg="#f0f0f0")
        header_frame.pack(fill=tk.X)
        tk.Label(
            header_frame,
            text="EagleEye Duplicate Detector",
            font=("Segoe UI", 16, "bold"),
            bg="#f0f0f0",
        ).pack()

        # Configuration Section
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

        # Logging Area
        log_frame = tk.LabelFrame(self.root, text="Live Progress Log", padx=5, pady=5)
        log_frame.pack(fill=tk.BOTH, expand=True, padx=15, pady=(0, 15))

        self.log_text = scrolledtext.ScrolledText(
            log_frame, state="disabled", font=("Consolas", 9)
        )
        self.log_text.pack(fill=tk.BOTH, expand=True)

        # Redirect standard output to our text box
        sys.stdout = TextRedirector(self.log_text)
        sys.stderr = TextRedirector(self.log_text)

        # Layout Weights
        control_frame.columnconfigure(1, weight=1)

    def select_folder(self):
        folder = filedialog.askdirectory()
        if folder:
            self.target_path.set(folder)

    def start_scan_thread(self):
        """Controller logic: Validates input and spawns Worker Thread."""
        path = self.target_path.get()
        if not path:
            messagebox.showwarning(
                "Input Required", "Please select a target folder first."
            )
            return

        if not os.path.isdir(path):
            messagebox.showerror("Error", "Selected path is not a valid directory.")
            return

        # UI State: Busy
        self.btn_start.config(
            state="disabled", text="Scanning... Please Wait", bg="#cccccc"
        )
        self.btn_browse.config(state="disabled")
        self.is_scanning = True

        # Clear log
        self.log_text.configure(state="normal")
        self.log_text.delete(1.0, tk.END)
        self.log_text.configure(state="disabled")

        # --- ARCHITECTURE: CONCURRENCY ---
        # Run the heavy lifting in a daemon thread so GUI doesn't freeze
        threading.Thread(target=self.run_model_logic, args=(path,), daemon=True).start()

    def run_model_logic(self, target_path):
        """Worker Thread: Calls the Model (scan.py) and handles Data Flow."""
        try:
            print(f"Initializing scan for: {target_path}")
            print("Please wait, analyzing visual hashes...")
            start_time = time.time()

            # 1. Call Model (The heavy lifting)
            # IMPORTANT: Matches your scan.py return signature (records, skipped)
            records, skipped_files = scan.scan_directory(target_path)

            print(f"\nScan complete. Found {len(records)} valid images.")
            if skipped_files:
                print(f"Skipped {len(skipped_files)} unsupported/corrupt files.")

            print("Generating business insights...")
            insights = scan.generate_business_insights(records)

            duration = time.time() - start_time

            # 2. Build Report Object
            report = {
                "metadata": {
                    "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
                    "target_path": os.path.abspath(target_path),
                    "duration_seconds": round(duration, 2),
                    "total_images_found": len(records),
                    "skipped_files_count": len(skipped_files),
                },
                "business_insights": insights,
            }

            # 3. Save to Desktop (User Flow)
            desktop = os.path.join(os.path.expanduser("~"), "Desktop")
            filename = f"EagleEye_Report_{int(time.time())}.json"
            output_path = os.path.join(desktop, filename)

            with open(output_path, "w") as f:
                json.dump(report, f, indent=4)

            print("\nSUCCESS! Report saved to Desktop.")
            print(f"File: {filename}")

            # 4. Notify User (Schedule on Main Thread)
            self.root.after(
                0,
                lambda: messagebox.showinfo(
                    "Scan Complete",
                    f"Successfully processed {len(records)} images.\n\nReport saved to Desktop:\n{filename}",
                ),
            )

        except Exception as e:
            print(f"\nCRITICAL ERROR: {e}")
            self.root.after(
                0,
                lambda err=e: messagebox.showerror(
                    "Error", f"An error occurred:\n{err}"
                ),
            )

        finally:
            # Reset UI (Schedule on Main Thread)
            self.root.after(0, self.reset_ui)

    def reset_ui(self):
        self.btn_start.config(state="normal", text="START SCAN", bg="#0078D7")
        self.btn_browse.config(state="normal")
        self.is_scanning = False


if __name__ == "__main__":
    root = tk.Tk()
    app = EagleEyeApp(root)
    root.mainloop()
