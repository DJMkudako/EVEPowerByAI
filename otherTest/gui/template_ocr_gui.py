#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
EVE AI 模板定位 + OCR识别 GUI
- 同一帧截图完成定位和OCR
- 支持时间/地点识别
"""

import tkinter as tk
from tkinter import ttk, scrolledtext, messagebox
import os
import sys
import subprocess
import threading
import cv2
import numpy as np
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from utils.advanced_template_matcher import AdvancedTemplateMatcher
from utils.ocr_helper import OCRHelper

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TEMPLATE_DIR = os.path.join(BASE_DIR, "templates")
MATCH_RESULT_DIR = os.path.join(BASE_DIR, "match_results")

os.makedirs(TEMPLATE_DIR, exist_ok=True)
os.makedirs(MATCH_RESULT_DIR, exist_ok=True)


def find_mumu_windows():
    """查找MuMu游戏窗口"""
    try:
        import win32gui
        import re
        
        windows = []
        seen_hwnds = set()
        
        def enum_callback(hwnd, extra):
            if win32gui.IsWindow(hwnd) and win32gui.IsWindowVisible(hwnd):
                title = win32gui.GetWindowText(hwnd)
                
                # 类型1: 主窗口
                if title == "MuMu安卓设备":
                    rect = win32gui.GetWindowRect(hwnd)
                    width = rect[2] - rect[0]
                    height = rect[3] - rect[1]
                    
                    if width > 200 and height > 200 and hwnd not in seen_hwnds:
                        seen_hwnds.add(hwnd)
                        windows.append({
                            "hwnd": hwnd,
                            "title": title,
                            "width": width,
                            "height": height,
                            "type": "主窗口",
                            "instance": "主"
                        })
                
                # 类型2: 多开窗口
                elif title.startswith("#N") and "星战前夜" in title and "MuMu" in title:
                    match = re.match(r"#N(\d+)", title)
                    instance_num = match.group(1) if match else "?"
                    
                    rect = win32gui.GetWindowRect(hwnd)
                    width = rect[2] - rect[0]
                    height = rect[3] - rect[1]
                    
                    if width > 200 and height > 200 and hwnd not in seen_hwnds:
                        seen_hwnds.add(hwnd)
                        windows.append({
                            "hwnd": hwnd,
                            "title": title,
                            "width": width,
                            "height": height,
                            "type": "多开窗口",
                            "instance": f"#{instance_num}"
                        })
        
        win32gui.EnumWindows(enum_callback, None)
        windows.sort(key=lambda x: (0 if x["type"] == "主窗口" else 1, x["instance"]))
        
        return windows
    except Exception as e:
        print(f"查找窗口失败: {e}")
        return []


class TemplateOCRGUI:
    def __init__(self, root):
        self.root = root
        self.root.title("EVE AI 模板定位 + OCR识别")
        self.root.geometry("1000x800")
        self.root.minsize(900, 700)
        
        self.matcher = AdvancedTemplateMatcher(TEMPLATE_DIR)
        self.ocr = OCRHelper(use_gpu=False)
        self.found_windows = []
        self.template_vars = {}
        self.window_vars = {}
        
        # OCR相对位置配置（基于红框模板）
        self.time_offset = {"x": 10, "y": 5, "width": 50, "height": 20}  # 左侧时间
        self.location_offset = {"x": 70, "y": 5, "width": 80, "height": 20}  # 右侧地点
        
        self.create_menu()
        self.create_main_layout()
        self.load_templates()
        
        self.log("模板定位 + OCR识别 已启动")
    
    def create_menu(self):
        menubar = tk.Menu(self.root)
        self.root.config(menu=menubar)
        
        file_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="文件", menu=file_menu)
        file_menu.add_command(label="刷新模板", command=self.load_templates)
        file_menu.add_command(label="查找窗口", command=self.scan_windows)
        file_menu.add_separator()
        file_menu.add_command(label="退出", command=self.root.quit)
        
        tools_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="工具", menu=tools_menu)
        tools_menu.add_command(label="打开模板目录", command=self.open_template_folder)
        tools_menu.add_command(label="打开结果目录", command=self.open_result_folder)
    
    def create_main_layout(self):
        main_frame = ttk.Frame(self.root, padding="10")
        main_frame.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        
        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(0, weight=1)
        main_frame.columnconfigure(1, weight=1)
        main_frame.rowconfigure(2, weight=1)
        
        # === 左侧面板 ===
        left_frame = ttk.Frame(main_frame)
        left_frame.grid(row=0, column=0, rowspan=3, sticky=(tk.W, tk.E, tk.N, tk.S), padx=(0, 10))
        left_frame.rowconfigure(1, weight=1)
        left_frame.rowconfigure(4, weight=1)
        
        # 模板列表
        ttk.Label(left_frame, text="模板 (选择红框区域)", font=("微软雅黑", 10, "bold")).grid(row=0, column=0, sticky=tk.W, pady=(0, 5))
        
        self.template_canvas = tk.Canvas(left_frame, width=220, height=150)
        scrollbar1 = ttk.Scrollbar(left_frame, orient=tk.VERTICAL, command=self.template_canvas.yview)
        self.template_checkbox_frame = ttk.Frame(self.template_canvas)
        
        self.template_checkbox_frame.bind("<Configure>",
            lambda e: self.template_canvas.configure(scrollregion=self.template_canvas.bbox("all")))
        
        self.template_canvas.create_window((0, 0), window=self.template_checkbox_frame, anchor=tk.NW)
        self.template_canvas.configure(yscrollcommand=scrollbar1.set)
        
        self.template_canvas.grid(row=1, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        scrollbar1.grid(row=1, column=1, sticky=(tk.N, tk.S))
        
        ttk.Button(left_frame, text="刷新模板", command=self.load_templates).grid(row=2, column=0, sticky=(tk.W, tk.E), pady=2)
        
        # 窗口列表
        ttk.Label(left_frame, text="MuMu窗口 (可多选)", font=("微软雅黑", 10, "bold")).grid(row=3, column=0, sticky=tk.W, pady=(10, 5))
        
        self.window_canvas = tk.Canvas(left_frame, width=220, height=150)
        scrollbar2 = ttk.Scrollbar(left_frame, orient=tk.VERTICAL, command=self.window_canvas.yview)
        self.window_checkbox_frame = ttk.Frame(self.window_canvas)
        
        self.window_checkbox_frame.bind("<Configure>",
            lambda e: self.window_canvas.configure(scrollregion=self.window_canvas.bbox("all")))
        
        self.window_canvas.create_window((0, 0), window=self.window_checkbox_frame, anchor=tk.NW)
        self.window_canvas.configure(yscrollcommand=scrollbar2.set)
        
        self.window_canvas.grid(row=4, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        scrollbar2.grid(row=4, column=1, sticky=(tk.N, tk.S))
        
        btn_frame = ttk.Frame(left_frame)
        btn_frame.grid(row=5, column=0, sticky=(tk.W, tk.E), pady=2)
        ttk.Button(btn_frame, text="查找", command=self.scan_windows).pack(side=tk.LEFT, fill=tk.X, expand=True)
        ttk.Button(btn_frame, text="全选", command=self.select_all_windows).pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(2, 0))
        
        # === 右侧面板 ===
        right_frame = ttk.Frame(main_frame)
        right_frame.grid(row=0, column=1, rowspan=2, sticky=(tk.W, tk.E, tk.N, tk.S))
        right_frame.columnconfigure(0, weight=1)
        
        # OCR配置
        ocr_config_frame = ttk.LabelFrame(right_frame, text="OCR区域配置 (相对红框)", padding="10")
        ocr_config_frame.grid(row=0, column=0, sticky=(tk.W, tk.E), pady=(0, 10))
        
        # 时间区域
        ttk.Label(ocr_config_frame, text="时间区域:").grid(row=0, column=0, sticky=tk.W)
        self.time_x_var = tk.StringVar(value="10")
        self.time_y_var = tk.StringVar(value="5")
        self.time_w_var = tk.StringVar(value="50")
        self.time_h_var = tk.StringVar(value="20")
        
        ttk.Entry(ocr_config_frame, textvariable=self.time_x_var, width=6).grid(row=0, column=1, padx=2)
        ttk.Entry(ocr_config_frame, textvariable=self.time_y_var, width=6).grid(row=0, column=2, padx=2)
        ttk.Entry(ocr_config_frame, textvariable=self.time_w_var, width=6).grid(row=0, column=3, padx=2)
        ttk.Entry(ocr_config_frame, textvariable=self.time_h_var, width=6).grid(row=0, column=4, padx=2)
        ttk.Label(ocr_config_frame, text="x,y,w,h").grid(row=0, column=5, padx=5)
        
        # 地点区域
        ttk.Label(ocr_config_frame, text="地点区域:").grid(row=1, column=0, sticky=tk.W, pady=5)
        self.loc_x_var = tk.StringVar(value="70")
        self.loc_y_var = tk.StringVar(value="5")
        self.loc_w_var = tk.StringVar(value="80")
        self.loc_h_var = tk.StringVar(value="20")
        
        ttk.Entry(ocr_config_frame, textvariable=self.loc_x_var, width=6).grid(row=1, column=1, padx=2)
        ttk.Entry(ocr_config_frame, textvariable=self.loc_y_var, width=6).grid(row=1, column=2, padx=2)
        ttk.Entry(ocr_config_frame, textvariable=self.loc_w_var, width=6).grid(row=1, column=3, padx=2)
        ttk.Entry(ocr_config_frame, textvariable=self.loc_h_var, width=6).grid(row=1, column=4, padx=2)
        
        # 操作按钮
        action_frame = ttk.LabelFrame(right_frame, text="操作", padding="10")
        action_frame.grid(row=1, column=0, sticky=(tk.W, tk.E), pady=(0, 10))
        
        ttk.Button(action_frame, text="定位+OCR识别", command=self.locate_and_ocr).pack(fill=tk.X, pady=2)
        
        # 结果
        result_frame = ttk.LabelFrame(right_frame, text="识别结果", padding="10")
        result_frame.grid(row=2, column=0, sticky=(tk.W, tk.E, tk.N, tk.S), pady=(0, 10))
        result_frame.columnconfigure(0, weight=1)
        result_frame.rowconfigure(0, weight=1)
        
        self.result_text = tk.Text(result_frame, height=20, wrap=tk.WORD, state=tk.DISABLED)
        self.result_text.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        
        # 日志
        log_frame = ttk.LabelFrame(main_frame, text="日志", padding="5")
        log_frame.grid(row=2, column=1, sticky=(tk.W, tk.E, tk.N, tk.S))
        log_frame.columnconfigure(0, weight=1)
        log_frame.rowconfigure(0, weight=1)
        
        self.log_text = scrolledtext.ScrolledText(log_frame, height=5, wrap=tk.WORD)
        self.log_text.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        
        ttk.Button(log_frame, text="清空", command=self.clear_log).grid(row=1, column=0, sticky=tk.W, pady=(5, 0))
    
    def log(self, message):
        timestamp = datetime.now().strftime("%H:%M:%S")
        self.log_text.insert(tk.END, f"[{timestamp}] {message}\n")
        self.log_text.see(tk.END)
    
    def clear_log(self):
        self.log_text.delete(1.0, tk.END)
    
    def load_templates(self):
        for widget in self.template_checkbox_frame.winfo_children():
            widget.destroy()
        self.template_vars.clear()
        
        self.matcher = AdvancedTemplateMatcher(TEMPLATE_DIR)
        
        for name in sorted(self.matcher.templates.keys()):
            cfg = self.matcher.templates[name]
            var = tk.BooleanVar(value=False)
            self.template_vars[name] = var
            
            display = f"{name} ({cfg.threshold:.2f})"
            if cfg.is_number:
                display += " [数]"
            
            cb = ttk.Checkbutton(self.template_checkbox_frame, text=display, variable=var,
                                command=lambda n=name: self.on_template_select(n))
            cb.pack(anchor=tk.W, pady=1)
        
        self.log(f"模板: {len(self.template_vars)}个")
    
    def on_template_select(self, selected_name):
        for name, var in self.template_vars.items():
            if name != selected_name:
                var.set(False)
    
    def scan_windows(self):
        for widget in self.window_checkbox_frame.winfo_children():
            widget.destroy()
        self.window_vars.clear()
        self.found_windows = find_mumu_windows()
        
        for i, win in enumerate(self.found_windows):
            var = tk.BooleanVar(value=False)
            self.window_vars[i] = var
            
            display = f"[{i+1}][{win['instance']}] {win['type']} ({win['width']}x{win['height']})"
            cb = ttk.Checkbutton(self.window_checkbox_frame, text=display, variable=var)
            cb.pack(anchor=tk.W, pady=1)
        
        self.log(f"窗口: {len(self.found_windows)}个")
    
    def select_all_windows(self):
        for var in self.window_vars.values():
            var.set(True)
    
    def get_selected_template(self):
        for name, var in self.template_vars.items():
            if var.get():
                return name
        return None
    
    def get_selected_windows(self):
        return [idx for idx, var in self.window_vars.items() if var.get()]
    
    def open_template_folder(self):
        subprocess.run(["explorer", TEMPLATE_DIR])
    
    def open_result_folder(self):
        subprocess.run(["explorer", MATCH_RESULT_DIR])
    
    def capture_by_hwnd(self, hwnd, width, height):
        """通过窗口句柄截图"""
        try:
            import win32gui
            import win32ui
            
            if hwnd == 0 or width <= 0 or height <= 0:
                return None
            
            hwndDC = win32gui.GetWindowDC(hwnd)
            if hwndDC == 0:
                return None
            
            mfcDC = win32ui.CreateDCFromHandle(hwndDC)
            saveDC = mfcDC.CreateCompatibleDC()
            
            saveBitMap = win32ui.CreateBitmap()
            saveBitMap.CreateCompatibleBitmap(mfcDC, width, height)
            saveDC.SelectObject(saveBitMap)
            
            # BitBlt
            saveDC.BitBlt((0, 0), (width, height), mfcDC, (0, 0), 0x00CC0020)
            
            bmpinfo = saveBitMap.GetInfo()
            bmpstr = saveBitMap.GetBitmapBits(True)
            img = np.frombuffer(bmpstr, dtype=np.uint8).reshape(
                (bmpinfo['bmHeight'], bmpinfo['bmWidth'], 4))
            img = cv2.cvtColor(img, cv2.COLOR_BGRA2BGR)
            
            win32gui.DeleteObject(saveBitMap.GetHandle())
            saveDC.DeleteDC()
            mfcDC.DeleteDC()
            win32gui.ReleaseDC(hwnd, hwndDC)
            
            return img
        except Exception as e:
            print(f"截图失败: {e}")
            return None
    
    def locate_and_ocr(self):
        """定位+OCR识别"""
        template_name = self.get_selected_template()
        window_indices = self.get_selected_windows()
        
        if not template_name:
            messagebox.showwarning("提示", "请选择模板（红框区域）")
            return
        if not window_indices:
            messagebox.showwarning("提示", "请选择至少一个窗口")
            return
        
        # 获取OCR区域配置
        try:
            time_offset = {
                "x": int(self.time_x_var.get()),
                "y": int(self.time_y_var.get()),
                "width": int(self.time_w_var.get()),
                "height": int(self.time_h_var.get())
            }
            location_offset = {
                "x": int(self.loc_x_var.get()),
                "y": int(self.loc_y_var.get()),
                "width": int(self.loc_w_var.get()),
                "height": int(self.loc_h_var.get())
            }
        except ValueError:
            messagebox.showerror("错误", "OCR区域配置必须是数字")
            return
        
        def do_locate_ocr():
            self.log(f"定位+OCR: {template_name} -> {len(window_indices)}个窗口")
            
            results = []
            for idx in window_indices:
                window = self.found_windows[idx]
                hwnd = window["hwnd"]
                
                self.log(f"  窗口{idx+1}[{window['instance']}]...")
                
                # 1. 截图（同一帧）
                img = self.capture_by_hwnd(hwnd, window["width"], window["height"])
                if img is None:
                    self.log(f"    截图失败")
                    continue
                
                # 检查黑屏
                gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
                brightness = float(np.mean(gray))
                if brightness < 10:
                    self.log(f"    黑屏")
                    continue
                
                # 2. 模板定位
                match_result = self.matcher.match(img, template_name)
                if not match_result.found:
                    self.log(f"    模板未找到 ({match_result.confidence:.2f})")
                    continue
                
                self.log(f"    模板找到 ({match_result.confidence:.2f})")
                
                # 3. OCR识别（基于模板位置的相对偏移）
                base_bbox = match_result.bbox
                ocr_result = self.ocr.recognize_with_relative_regions(
                    img, base_bbox, time_offset, location_offset
                )
                
                self.log(f"    时间: {ocr_result['time']} ({ocr_result['time_conf']})")
                self.log(f"    地点: {ocr_result['location']} ({ocr_result['location_conf']})")
                
                # 4. 保存结果图
                annotated = self.draw_result(img, match_result, template_name, ocr_result, base_bbox, time_offset, location_offset)
                result_path = os.path.join(MATCH_RESULT_DIR, f"win{idx+1}_{template_name}_ocr.png")
                cv2.imwrite(result_path, annotated)
                
                results.append({
                    "window_idx": idx + 1,
                    "instance": window["instance"],
                    "match_conf": match_result.confidence,
                    "ocr": ocr_result
                })
            
            # 显示汇总结果
            self.show_results(template_name, results)
            self.log(f"完成: {len(results)}个窗口")
        
        threading.Thread(target=do_locate_ocr, daemon=True).start()
    
    def draw_result(self, image, match_result, template_name, ocr_result, base_bbox, time_offset, location_offset):
        """绘制结果（模板框+OCR区域）"""
        img = image.copy()
        
        # 绘制模板匹配框（红色）
        bbox = match_result.bbox
        x, y = bbox["x"], bbox["y"]
        w, h = bbox["width"], bbox["height"]
        cv2.rectangle(img, (x, y), (x + w, y + h), (0, 0, 255), 2)
        cv2.putText(img, f"{template_name}", (x, y - 5), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 0, 255), 2)
        
        # 绘制OCR区域
        base_x, base_y = bbox["x"], bbox["y"]
        
        # 时间区域（绿色）
        tx = base_x + time_offset["x"]
        ty = base_y + time_offset["y"]
        tw = time_offset["width"]
        th = time_offset["height"]
        cv2.rectangle(img, (tx, ty), (tx + tw, ty + th), (0, 255, 0), 2)
        cv2.putText(img, f"Time: {ocr_result['time']}", (tx, ty - 5), cv2.FONT_HERSHEY_SIMPLEX, 0.4, (0, 255, 0), 1)
        
        # 地点区域（蓝色）
        lx = base_x + location_offset["x"]
        ly = base_y + location_offset["y"]
        lw = location_offset["width"]
        lh = location_offset["height"]
        cv2.rectangle(img, (lx, ly), (lx + lw, ly + lh), (255, 0, 0), 2)
        cv2.putText(img, f"Loc: {ocr_result['location']}", (lx, ly - 5), cv2.FONT_HERSHEY_SIMPLEX, 0.4, (255, 0, 0), 1)
        
        return img
    
    def show_results(self, template_name, results):
        """显示结果"""
        self.result_text.config(state=tk.NORMAL)
        self.result_text.delete(1.0, tk.END)
        
        text = f"模板: {template_name}\n"
        text += f"检测窗口: {len(results)}个\n"
        text += "=" * 40 + "\n\n"
        
        for r in results:
            text += f"窗口{r['window_idx']}[{r['instance']}]\n"
            text += f"  模板置信度: {r['match_conf']:.2f}\n"
            text += f"  时间: {r['ocr']['time']} (置信度:{r['ocr']['time_conf']})\n"
            text += f"  地点: {r['ocr']['location']} (置信度:{r['ocr']['location_conf']})\n\n"
        
        self.result_text.insert(tk.END, text)
        self.result_text.config(state=tk.DISABLED)


def main():
    root = tk.Tk()
    app = TemplateOCRGUI(root)
    root.mainloop()


if __name__ == "__main__":
    main()
