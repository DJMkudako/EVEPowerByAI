#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Simple Test Runner - English only to avoid encoding issues
"""

import tkinter as tk
from tkinter import ttk, scrolledtext, messagebox
import subprocess
import threading
import os
import sys


class SimpleRunner:
    def __init__(self, root):
        self.root = root
        self.root.title("EVE AI Test Runner")
        self.root.geometry("900x700")
        
        self.process = None
        self.is_running = False
        
        # Store base directory
        self.base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        
        self.create_ui()
        self.root.protocol("WM_DELETE_WINDOW", self.on_close)
    
    def get_scripts(self):
        """Get list of available Python scripts"""
        scripts = []
        search_dirs = [
            self.base_dir,
            os.path.join(self.base_dir, "scripts"),
            os.path.join(self.base_dir, "agents"),
            os.path.join(self.base_dir, "orchestrator"),
            os.path.join(self.base_dir, "utils"),
        ]
        
        for dir_path in search_dirs:
            if os.path.exists(dir_path):
                for file in sorted(os.listdir(dir_path)):
                    if file.endswith('.py') and not file.startswith('__'):
                        full_path = os.path.join(dir_path, file)
                        rel_path = os.path.relpath(full_path, self.base_dir)
                        scripts.append(rel_path)
        
        # Prioritize common test scripts
        priority = ['test_vision.py', 'scripts/check_env.py', 'scripts/test_encoding.py']
        for p in reversed(priority):
            if p in scripts:
                scripts.remove(p)
                scripts.insert(0, p)
        
        return scripts if scripts else ["test_vision.py"]
        
    def create_ui(self):
        # Main frame
        main = ttk.Frame(self.root, padding="10")
        main.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(0, weight=1)
        main.columnconfigure(0, weight=1)
        main.rowconfigure(2, weight=1)
        
        # Control panel
        ctrl = ttk.LabelFrame(main, text="Control", padding="10")
        ctrl.grid(row=0, column=0, sticky=(tk.W, tk.E), pady=(0, 10))
        
        ttk.Label(ctrl, text="Script:").grid(row=0, column=0, sticky=tk.W)
        self.script_var = tk.StringVar(value="test_vision.py")
        # Get available scripts
        self.script_list = self.get_scripts()
        script_combo = ttk.Combobox(ctrl, textvariable=self.script_var, 
                    values=self.script_list,
                    width=40)
        script_combo.grid(row=0, column=1, sticky=(tk.W, tk.E), padx=5)
        if self.script_list:
            self.script_var.set(self.script_list[0])
        
        self.run_btn = ttk.Button(ctrl, text="START", command=self.toggle_run, width=10)
        self.run_btn.grid(row=0, column=2, padx=5)
        
        self.status_var = tk.StringVar(value="Ready")
        ttk.Label(ctrl, text="Status:").grid(row=0, column=3, padx=(20, 5))
        ttk.Label(ctrl, textvariable=self.status_var).grid(row=0, column=4)
        
        # Log area
        log_frame = ttk.LabelFrame(main, text="Log", padding="10")
        log_frame.grid(row=1, column=0, rowspan=2, sticky=(tk.W, tk.E, tk.N, tk.S), pady=(0, 10))
        log_frame.columnconfigure(0, weight=1)
        log_frame.rowconfigure(0, weight=1)
        
        self.log_text = scrolledtext.ScrolledText(log_frame, wrap=tk.WORD, 
                                                   font=('Consolas', 10), state=tk.DISABLED)
        self.log_text.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        
        # Buttons
        btn_frame = ttk.Frame(main)
        btn_frame.grid(row=3, column=0, sticky=(tk.W, tk.E))
        
        ttk.Button(btn_frame, text="Clear Log", command=self.clear_log).pack(side=tk.LEFT, padx=5)
        ttk.Button(btn_frame, text="Open Screenshots", command=self.open_dir).pack(side=tk.LEFT, padx=5)
        
    def log(self, msg):
        self.root.after(0, lambda: self._append(msg))
        
    def _append(self, msg):
        self.log_text.config(state=tk.NORMAL)
        self.log_text.insert(tk.END, msg)
        self.log_text.see(tk.END)
        self.log_text.config(state=tk.DISABLED)
        
    def toggle_run(self):
        if self.is_running:
            self.stop()
        else:
            self.start()
            
    def start(self):
        script = self.script_var.get()
        work_dir = self.base_dir
        script_path = os.path.join(work_dir, script)
        
        if not os.path.exists(script_path):
            self.log(f"[ERROR] Script not found: {script_path}\n")
            return
        
        self.clear_log()
        self.log(f"[START] {script}\n")
        self.log("-" * 60 + "\n")
        
        try:
            # Use CREATE_NO_WINDOW to hide console window
            CREATE_NO_WINDOW = 0x08000000
            
            self.process = subprocess.Popen(
                [sys.executable, script_path],
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                cwd=work_dir,
                creationflags=CREATE_NO_WINDOW,
                bufsize=1,
                universal_newlines=True,  # Text mode with auto encoding
                encoding='utf-8',
                errors='replace'
            )
            
            self.is_running = True
            self.status_var.set("Running")
            self.run_btn.config(text="STOP")
            
            # Start reader thread
            threading.Thread(target=self.read_output, daemon=True).start()
            
        except Exception as e:
            self.log(f"[ERROR] {str(e)}\n")
            
    def read_output(self):
        try:
            while self.process and self.process.poll() is None:
                line = self.process.stdout.readline()
                if line:
                    self.log(line)
                    
            if self.process:
                remaining = self.process.stdout.read()
                if remaining:
                    self.log(remaining)
                    
                code = self.process.poll()
                self.log(f"\n[EXIT] Code: {code}\n")
                
        except Exception as e:
            self.log(f"\n[ERROR] Read failed: {str(e)}\n")
        finally:
            self.root.after(0, self.on_finish)
            
    def on_finish(self):
        self.is_running = False
        self.status_var.set("Done")
        self.run_btn.config(text="START")
        
    def stop(self):
        if self.process and self.process.poll() is None:
            try:
                self.process.terminate()
                self.process.wait(timeout=3)
            except:
                self.process.kill()
                self.process.wait()
                
        self.is_running = False
        self.status_var.set("Stopped")
        self.run_btn.config(text="START")
        self.log("\n[STOPPED]\n")
        
    def clear_log(self):
        self.log_text.config(state=tk.NORMAL)
        self.log_text.delete(1.0, tk.END)
        self.log_text.config(state=tk.DISABLED)
        
    def open_dir(self):
        path = os.path.join(self.base_dir, "screenshots")
        os.makedirs(path, exist_ok=True)
        os.startfile(path)
        
    def on_close(self):
        if self.is_running:
            self.stop()
        self.root.destroy()


def main():
    root = tk.Tk()
    app = SimpleRunner(root)
    root.mainloop()


if __name__ == "__main__":
    main()
