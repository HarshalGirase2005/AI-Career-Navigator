import tkinter as tk
from tkinter import messagebox, scrolledtext
import subprocess
import threading
import sys
import os
import webbrowser
import time

class DesktopLauncher:
    def __init__(self, root):
        self.root = root
        self.root.title("AI Career Navigator - Desktop Controller")
        self.root.geometry("800x550")
        self.root.configure(bg="#0c101b")

        self.server_process = None
        self.log_thread = None
        self.is_running = False

        # Custom Styling
        self.font_title = ("Courier New", 16, "bold")
        self.font_text = ("Segoe UI", 10)
        self.font_btn = ("Segoe UI", 10, "bold")
        self.color_bg = "#0c101b"
        self.color_sidebar = "#06090f"
        self.color_card = "#121a2a"
        self.color_text = "#f1f5f9"
        self.color_primary = "#a855f7"
        self.color_accent = "#06b6d4"
        self.color_danger = "#ef4444"

        self.setup_ui()
        self.root.protocol("WM_DELETE_WINDOW", self.on_close)

    def setup_ui(self):
        # Main Layout split into sidebar control panel and right side logging
        self.sidebar = tk.Frame(self.root, bg=self.color_sidebar, width=250)
        self.sidebar.pack(side=tk.LEFT, fill=tk.Y)
        self.sidebar.pack_propagate(False)

        self.log_panel = tk.Frame(self.root, bg=self.color_bg)
        self.log_panel.pack(side=tk.RIGHT, fill=tk.BOTH, expand=True)

        # 1. Sidebar Elements
        brand_label = tk.Label(
            self.sidebar, 
            text="✦ Career Navigator", 
            font=("Segoe UI", 13, "bold"), 
            bg=self.color_sidebar, 
            fg=self.color_accent
        )
        brand_label.pack(pady=25)

        status_label = tk.Label(
            self.sidebar,
            text="System Engine: OFFLINE",
            font=("Segoe UI", 9, "bold"),
            bg=self.color_sidebar,
            fg=self.color_text
        )
        status_label.pack(pady=5)
        self.status_label = status_label

        # Controls Header
        lbl_ctrl = tk.Label(self.sidebar, text="CONTROLS", font=("Segoe UI", 8, "bold"), bg=self.color_sidebar, fg="#8892b0")
        lbl_ctrl.pack(anchor="w", px=15, py=10)

        # Action Buttons
        self.btn_start = tk.Button(
            self.sidebar, 
            text="Start Servers", 
            command=self.start_servers,
            bg=self.color_primary, 
            fg="white", 
            activebackground="#c084fc",
            font=self.font_btn,
            bd=0, 
            height=2, 
            cursor="hand2"
        )
        self.btn_start.pack(fill=tk.X, padx=15, pady=8)

        self.btn_open = tk.Button(
            self.sidebar, 
            text="Open Web UI", 
            command=self.open_browser,
            bg=self.color_card, 
            fg=self.color_accent, 
            activebackground=self.color_sidebar,
            font=self.font_btn,
            bd=1,
            highlightcolor=self.color_accent,
            height=2, 
            state=tk.DISABLED,
            cursor="hand2"
        )
        self.btn_open.pack(fill=tk.X, padx=15, pady=8)

        self.btn_stop = tk.Button(
            self.sidebar, 
            text="Stop Servers", 
            command=self.stop_servers,
            bg=self.color_card, 
            fg=self.color_text, 
            font=self.font_btn,
            bd=0, 
            height=2, 
            state=tk.DISABLED,
            cursor="hand2"
        )
        self.btn_stop.pack(fill=tk.X, padx=15, pady=8)

        self.btn_clear = tk.Button(
            self.sidebar, 
            text="Reset SQLite DB", 
            command=self.reset_db,
            bg="#221111", 
            fg=self.color_danger, 
            font=self.font_btn,
            bd=0, 
            height=2, 
            cursor="hand2"
        )
        self.btn_clear.pack(fill=tk.X, padx=15, pady=25)

        # Footer
        footer = tk.Label(self.sidebar, text="Offline Multi-Agent Core v1.0\nADK & SQLite", font=("Segoe UI", 7), bg=self.color_sidebar, fg="#4b5563")
        footer.pack(side=tk.BOTTOM, pady=15)

        # 2. Right Log Panel Elements
        log_hdr = tk.Label(
            self.log_panel, 
            text="SYSTEM LIVE PROCESS LOGS", 
            font=("Segoe UI", 9, "bold"), 
            bg=self.color_bg, 
            fg="#8892b0"
        )
        log_hdr.pack(anchor="w", padx=20, pady=15)

        self.log_area = scrolledtext.ScrolledText(
            self.log_panel, 
            bg="#05070b", 
            fg="#e2e8f0", 
            insertbackground="white", 
            font=("Courier New", 9),
            bd=0,
            highlightthickness=1,
            highlightbackground=self.color_card
        )
        self.log_area.pack(fill=tk.BOTH, expand=True, padx=20, pady=(0, 20))
        self.write_log("[System Log] Desktop launcher ready. Click 'Start Servers' to host locally.")

    def write_log(self, message):
        self.log_area.configure(state=tk.NORMAL)
        self.log_area.insert(tk.END, message + "\n")
        self.log_area.configure(state=tk.DISABLED)
        self.log_area.see(tk.END)

    def start_servers(self):
        if self.is_running:
            return

        self.write_log("[System Log] Initializing Python Flask Application subprocess...")
        
        # Start Flask app using sys.executable to ensure we use the same Python interpreter
        app_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "app.py")
        
        try:
            self.server_process = subprocess.Popen(
                [sys.executable, app_path],
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                bufsize=1
            )
            self.is_running = True
            self.status_label.config(text="System Engine: RUNNING", fg=self.color_accent)
            self.btn_start.config(state=tk.DISABLED)
            self.btn_stop.config(state=tk.NORMAL)
            self.btn_open.config(state=tk.NORMAL)

            # Start thread to read outputs from process
            self.log_thread = threading.Thread(target=self.read_subprocess_output, daemon=True)
            self.log_thread.start()

            self.write_log("[System Log] Server successfully launched on http://127.0.0.1:5000")
            
            # Wait 1.5s then auto open browser
            self.root.after(1500, self.open_browser)

        except Exception as e:
            self.write_log(f"[Error] Failed to spawn app.py: {str(e)}")
            messagebox.showerror("Execution Error", f"Failed to start backend server:\n{str(e)}")

    def read_subprocess_output(self):
        while self.is_running and self.server_process:
            line = self.server_process.stdout.readline()
            if not line:
                break
            # Send log to main UI thread safely
            self.root.after(0, self.write_log, f"[Flask Server] {line.strip()}")
        
        self.root.after(0, self.server_exited)

    def server_exited(self):
        self.is_running = False
        self.status_label.config(text="System Engine: OFFLINE", fg=self.color_text)
        self.btn_start.config(state=tk.NORMAL)
        self.btn_stop.config(state=tk.DISABLED)
        self.btn_open.config(state=tk.DISABLED)
        self.write_log("[System Log] Server subprocess terminated.")

    def open_browser(self):
        if self.is_running:
            self.write_log("[System Log] Launching browser at http://127.0.0.1:5000")
            webbrowser.open("http://127.0.0.1:5000/")

    def stop_servers(self):
        if not self.is_running or not self.server_process:
            return

        self.write_log("[System Log] Terminating subprocesses...")
        self.server_process.terminate()
        try:
            self.server_process.wait(timeout=2)
        except subprocess.TimeoutExpired:
            self.server_process.kill()
        
        self.server_exited()

    def reset_db(self):
        if messagebox.askyesno("Reset database", "Are you sure you want to clear all user profiles and statistics from SQLite database?"):
            sys.path.append(os.path.dirname(os.path.abspath(__file__)))
            try:
                import database
                database.clear_database()
                database.clear_agent_logs()
                self.write_log("[System Log] SQLite database cleared successfully.")
                messagebox.showinfo("Success", "SQLite database and agent logs cleared successfully.")
            except Exception as e:
                self.write_log(f"[Error] Database clear failed: {str(e)}")
                messagebox.showerror("Database Error", f"Failed to clear database:\n{str(e)}")

    def on_close(self):
        if self.is_running:
            self.stop_servers()
        self.root.destroy()

if __name__ == "__main__":
    root = tk.Tk()
    app = DesktopLauncher(root)
    root.mainloop()
