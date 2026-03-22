#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
EVE AI 多窗口模板定位器 GUI
- 复选框选择模板和窗口
- 多窗口同时检测
- 集成OCR识别（同一帧处理）
"""

import tkinter as tk
from tkinter import ttk, scrolledtext, messagebox
import os
import sys
import subprocess
import threading
import cv2
import numpy as np
import re
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from utils.advanced_template_matcher import AdvancedTemplateMatcher
from utils.ocr_helper import OCRHelper
from utils.weixinshare import WeixinShare

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TEMPLATE_DIR = os.path.join(BASE_DIR, "templates")
MATCH_RESULT_DIR = os.path.join(BASE_DIR, "match_results")
CONFIG_FILE = os.path.join(BASE_DIR, "gui_config.json")

os.makedirs(TEMPLATE_DIR, exist_ok=True)
os.makedirs(MATCH_RESULT_DIR, exist_ok=True)


def find_mumu_windows():
    """查找MuMu游戏窗口"""
    try:
        import win32gui
        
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


class TemplateLocatorGUI:
    def __init__(self, root):
        self.root = root
        self.root.title("EVE AI 多窗口红白报警工具")
        self.root.geometry("1000x800")
        self.root.minsize(900, 700)
        
        self.matcher = AdvancedTemplateMatcher(TEMPLATE_DIR)
        self.ocr = OCRHelper()
        self.weixin = WeixinShare()
        self.found_windows = []
        self.template_vars = {}
        self.window_vars = {}

        # 地点相对位置配置（基于模板位置）
        self.location_offset = {"x": 70, "y": 5, "width": 80, "height": 20}

        # 循环监控控制
        self.loop_running = False
        self.loop_thread = None
        self.loop_current = 0
        self.loop_total = 0
        
        self.create_menu()
        self.create_main_layout()
        self.load_templates()
        self.load_ocr_config()
        
        self.log("定位器已启动 (集成OCR)")
    
    def load_ocr_config(self):
        """加载OCR配置"""
        import json
        if os.path.exists(CONFIG_FILE):
            try:
                with open(CONFIG_FILE, 'r', encoding='utf-8') as f:
                    config = json.load(f)

                ocr_config = config.get("ocr", {})
                loc_cfg = ocr_config.get("location", {"x": 80, "y": 50, "w": 110, "h": 50})

                # 加载OCR启用状态和精度
                self.ocr_enabled_var.set(ocr_config.get("enabled", True))
                self.ocr_precision_var.set(ocr_config.get("precision", "高"))

                self.loc_x_var.set(str(loc_cfg.get("x", 80)))
                self.loc_y_var.set(str(loc_cfg.get("y", 50)))
                self.loc_w_var.set(str(loc_cfg.get("w", 110)))
                self.loc_h_var.set(str(loc_cfg.get("h", 50)))

                # 加载微信分享配置
                weixin_config = config.get("weixin", {})
                self.weixin_enabled_var.set(weixin_config.get("enabled", False))
                self.weixin_target_var.set(weixin_config.get("target", ""))

                self.log("已加载配置")
            except Exception as e:
                self.log(f"加载配置失败: {e}")
    
    def save_ocr_config(self):
        """保存OCR配置"""
        import json
        try:
            config = {}
            if os.path.exists(CONFIG_FILE):
                with open(CONFIG_FILE, 'r', encoding='utf-8') as f:
                    config = json.load(f)

            config["ocr"] = {
                "enabled": self.ocr_enabled_var.get(),
                "precision": self.ocr_precision_var.get(),
                "location": {
                    "x": int(self.loc_x_var.get()),
                    "y": int(self.loc_y_var.get()),
                    "w": int(self.loc_w_var.get()),
                    "h": int(self.loc_h_var.get())
                }
            }

            # 保存微信分享配置
            config["weixin"] = {
                "enabled": self.weixin_enabled_var.get(),
                "target": self.weixin_target_var.get()
            }

            with open(CONFIG_FILE, 'w', encoding='utf-8') as f:
                json.dump(config, f, indent=2, ensure_ascii=False)

            self.log("已保存配置")
        except Exception as e:
            self.log(f"保存配置失败: {e}")
    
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
        # 固定比例：模板2，窗口2，日志6，总计10
        left_frame.rowconfigure(1, weight=2)
        left_frame.rowconfigure(4, weight=2)
        left_frame.rowconfigure(7, weight=6)
        
        # 模板列表
        ttk.Label(left_frame, text="模板 (单选)", font=("微软雅黑", 10, "bold")).grid(row=0, column=0, sticky=tk.W, pady=(0, 2))

        self.template_canvas = tk.Canvas(left_frame, width=220, height=80)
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
        ttk.Label(left_frame, text="MuMu窗口 (可多选)", font=("微软雅黑", 10, "bold")).grid(row=3, column=0, sticky=tk.W, pady=(5, 2))

        self.window_canvas = tk.Canvas(left_frame, width=220, height=80)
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
        ttk.Button(btn_frame, text="全不选", command=self.deselect_all_windows).pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(2, 0))

        # 日志区域
        ttk.Label(left_frame, text="日志", font=("微软雅黑", 10, "bold")).grid(row=6, column=0, sticky=tk.W, pady=(5, 2))

        self.log_text = scrolledtext.ScrolledText(left_frame, height=16, wrap=tk.WORD)
        self.log_text.grid(row=7, column=0, columnspan=2, sticky=(tk.W, tk.E, tk.N, tk.S))

        ttk.Button(left_frame, text="清空日志", command=self.clear_log).grid(row=8, column=0, sticky=tk.W, pady=2)
        
        # === 右侧面板 ===
        right_frame = ttk.Frame(main_frame)
        right_frame.grid(row=0, column=1, rowspan=2, sticky=(tk.W, tk.E, tk.N, tk.S))
        right_frame.columnconfigure(0, weight=1)
        
        # 模板配置
        config_frame = ttk.LabelFrame(right_frame, text="模板配置", padding="10")
        config_frame.grid(row=0, column=0, sticky=(tk.W, tk.E), pady=(0, 10))
        
        ttk.Label(config_frame, text="精度阈值:").grid(row=0, column=0, sticky=tk.W)
        self.threshold_var = tk.StringVar(value="0.85")
        ttk.Entry(config_frame, textvariable=self.threshold_var, width=10).grid(row=0, column=1, sticky=tk.W, padx=5)
        
        self.is_number_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(config_frame, text="数字类模板", variable=self.is_number_var).grid(row=0, column=2, sticky=tk.W, padx=10)
        
        ttk.Button(config_frame, text="保存配置", command=self.save_template_config).grid(row=0, column=3, padx=10)
        
        # OCR配置
        ocr_frame = ttk.LabelFrame(right_frame, text="地点识别配置 (相对截图左上角)", padding="10")
        ocr_frame.grid(row=1, column=0, sticky=(tk.W, tk.E), pady=(0, 10))

        # OCR启用复选框和精度设置
        ocr_top_frame = ttk.Frame(ocr_frame)
        ocr_top_frame.grid(row=0, column=0, columnspan=5, sticky=tk.W, pady=(0, 5))

        self.ocr_enabled_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(ocr_top_frame, text="启用地点识别", variable=self.ocr_enabled_var).pack(side=tk.LEFT, padx=(0, 20))

        ttk.Label(ocr_top_frame, text="识别精度:").pack(side=tk.LEFT)
        self.ocr_precision_var = tk.StringVar(value="高")
        precision_combo = ttk.Combobox(ocr_top_frame, textvariable=self.ocr_precision_var, values=["高", "中", "低"], width=6, state="readonly")
        precision_combo.pack(side=tk.LEFT, padx=5)
        ttk.Label(ocr_top_frame, text="(高精度慢，低精度快)").pack(side=tk.LEFT)

        # 地点区域
        ttk.Label(ocr_frame, text="地点区域 (x,y,w,h):").grid(row=1, column=0, sticky=tk.W, pady=5)
        self.loc_x_var = tk.StringVar(value="80")
        self.loc_y_var = tk.StringVar(value="50")
        self.loc_w_var = tk.StringVar(value="110")
        self.loc_h_var = tk.StringVar(value="50")
        ttk.Entry(ocr_frame, textvariable=self.loc_x_var, width=6).grid(row=1, column=1, padx=2)
        ttk.Entry(ocr_frame, textvariable=self.loc_y_var, width=6).grid(row=1, column=2, padx=2)
        ttk.Entry(ocr_frame, textvariable=self.loc_w_var, width=6).grid(row=1, column=3, padx=2)
        ttk.Entry(ocr_frame, textvariable=self.loc_h_var, width=6).grid(row=1, column=4, padx=2)

        # 保存OCR配置按钮
        ttk.Button(ocr_frame, text="保存配置", command=self.save_ocr_config).grid(row=2, column=0, columnspan=5, pady=5)
        
        # 操作按钮
        action_frame = ttk.LabelFrame(right_frame, text="操作", padding="10")
        action_frame.grid(row=2, column=0, sticky=(tk.W, tk.E), pady=(0, 10))

        ttk.Button(action_frame, text="检测选中窗口", command=self.locate_selected).pack(fill=tk.X, pady=2)

        # 循环监控控制
        loop_frame = ttk.LabelFrame(right_frame, text="循环监控", padding="10")
        loop_frame.grid(row=3, column=0, sticky=(tk.W, tk.E), pady=(0, 10))

        # 间隔时间
        interval_frame = ttk.Frame(loop_frame)
        interval_frame.pack(fill=tk.X, pady=2)
        ttk.Label(interval_frame, text="间隔(秒):").pack(side=tk.LEFT)
        self.loop_interval_var = tk.StringVar(value="5")
        ttk.Entry(interval_frame, textvariable=self.loop_interval_var, width=6).pack(side=tk.LEFT, padx=5)

        # 循环次数
        count_frame = ttk.Frame(loop_frame)
        count_frame.pack(fill=tk.X, pady=2)
        ttk.Label(count_frame, text="次数:").pack(side=tk.LEFT)
        self.loop_count_var = tk.StringVar(value="0")
        ttk.Entry(count_frame, textvariable=self.loop_count_var, width=6).pack(side=tk.LEFT, padx=5)
        ttk.Label(count_frame, text="(0=无限)").pack(side=tk.LEFT)

        # 开始/停止按钮
        btn_frame = ttk.Frame(loop_frame)
        btn_frame.pack(fill=tk.X, pady=5)
        self.loop_button = ttk.Button(btn_frame, text="开始循环", command=self.toggle_loop)
        self.loop_button.pack(fill=tk.X, expand=True)

        # 循环状态
        self.loop_status_var = tk.StringVar(value="状态: 停止")
        ttk.Label(loop_frame, textvariable=self.loop_status_var).pack(fill=tk.X)
        
        # 微信分享配置
        weixin_frame = ttk.LabelFrame(right_frame, text="微信分享", padding="10")
        weixin_frame.grid(row=4, column=0, sticky=(tk.W, tk.E, tk.N, tk.S), pady=(0, 10))
        weixin_frame.columnconfigure(1, weight=1)

        # 微信分享启用复选框
        self.weixin_enabled_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(weixin_frame, text="启用微信分享", variable=self.weixin_enabled_var).grid(row=0, column=0, columnspan=2, sticky=tk.W, pady=(0, 5))

        # 接收对象输入
        ttk.Label(weixin_frame, text="接收对象:").grid(row=1, column=0, sticky=tk.W, pady=2)
        self.weixin_target_var = tk.StringVar(value="")
        ttk.Entry(weixin_frame, textvariable=self.weixin_target_var, width=25).grid(row=1, column=1, sticky=(tk.W, tk.E), padx=5, pady=2)
        ttk.Label(weixin_frame, text="(群名或好友名)").grid(row=1, column=2, sticky=tk.W, pady=2)

        # 保存配置按钮
        ttk.Button(weixin_frame, text="保存配置", command=self.save_ocr_config).grid(row=2, column=0, columnspan=3, pady=5)
    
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
        
        if selected_name in self.matcher.templates:
            cfg = self.matcher.templates[selected_name]
            self.threshold_var.set(str(cfg.threshold))
            self.is_number_var.set(cfg.is_number)
    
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
    
    def deselect_all_windows(self):
        for var in self.window_vars.values():
            var.set(False)
    
    def get_selected_template(self):
        for name, var in self.template_vars.items():
            if var.get():
                return name
        return None
    
    def get_selected_windows(self):
        return [idx for idx, var in self.window_vars.items() if var.get()]
    
    def save_template_config(self):
        template_name = self.get_selected_template()
        if not template_name:
            messagebox.showwarning("提示", "请先选择模板")
            return
        
        try:
            threshold = float(self.threshold_var.get())
        except:
            messagebox.showerror("错误", "阈值必须是数字")
            return
        
        self.matcher.set_template_config(template_name, threshold=threshold, is_number=self.is_number_var.get())
        self.matcher.save_config()
        self.log(f"已保存: {template_name}")
        self.load_templates()
    
    def open_template_folder(self):
        subprocess.run(["explorer", TEMPLATE_DIR])
    
    def open_result_folder(self):
        subprocess.run(["explorer", MATCH_RESULT_DIR])
    
    def capture_by_hwnd(self, hwnd, width, height):
        """通过窗口句柄截图（MuMu模拟器需要窗口可见）"""
        try:
            import win32gui
            import win32ui
            import win32con
            import time

            if hwnd == 0 or width <= 0 or height <= 0:
                return None

            # 检查窗口是否最小化，如果是则恢复
            if win32gui.IsIconic(hwnd):
                win32gui.ShowWindow(hwnd, win32con.SW_RESTORE)
                time.sleep(0.1)

            # 获取窗口DC（不需要激活窗口，但窗口必须可见）
            hwndDC = win32gui.GetWindowDC(hwnd)
            if hwndDC == 0:
                return None

            mfcDC = win32ui.CreateDCFromHandle(hwndDC)
            saveDC = mfcDC.CreateCompatibleDC()

            saveBitMap = win32ui.CreateBitmap()
            saveBitMap.CreateCompatibleBitmap(mfcDC, width, height)
            saveDC.SelectObject(saveBitMap)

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

            # 检查是否是黑屏（MuMu模拟器硬件加速问题）
            gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
            if gray.mean() < 10:
                self.log("    警告: 截图黑屏，窗口可能被遮挡或最小化")
                return None

            return img
        except Exception as e:
            print(f"截图失败: {e}")
            return None
    
    def locate_selected(self):
        """检测选中窗口（模板匹配 + OCR）"""
        template_name = self.get_selected_template()
        window_indices = self.get_selected_windows()
        
        if not template_name:
            messagebox.showwarning("提示", "请选择模板")
            return
        if not window_indices:
            messagebox.showwarning("提示", "请选择至少一个窗口")
            return
        
        # 获取地点配置
        try:
            location_offset = {
                "x": int(self.loc_x_var.get()),
                "y": int(self.loc_y_var.get()),
                "width": int(self.loc_w_var.get()),
                "height": int(self.loc_h_var.get())
            }
        except ValueError:
            messagebox.showerror("错误", "地点区域配置必须是数字")
            return
        
        def do_locate():
            self.log(f"检测: {template_name} -> {len(window_indices)}个窗口")
            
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
                    # 检查是否是 enemylist 模板且低于阈值（说明本地有敌人）
                    if template_name.lower() == "enemylist" and match_result.confidence < self.matcher.templates.get(template_name, type('obj', (object,), {'threshold': 0.85})()).threshold:
                        # 获取地点信息用于日志
                        window_key = f"win{idx}_{window['instance']}"
                        location_text = ""
                        if self.ocr_enabled_var.get() and self.ocr.ocr:
                            precision = self.ocr_precision_var.get()
                            scale = 2.0 if precision == "高" else (1.5 if precision == "中" else 1.0)
                            contrast = 1.5 if precision == "高" else (1.2 if precision == "中" else 1.0)
                            ocr_data = self.ocr.extract_time_location(
                                img, location_offset,
                                scale=scale, contrast=contrast,
                                window_id=window_key
                            )
                            location_text = ocr_data.get('location', '')
                        # 输出特殊格式日志：预定星域 时间 地点 进入敌人
                        current_time = datetime.now().strftime("%H:%M")
                        alert_message = f"预定星域  {current_time} {location_text}  进入敌人"
                        self.log(alert_message)

                        # 保存截图（用于微信发送和记录）
                        result_path = os.path.join(MATCH_RESULT_DIR, f"win{idx+1}_{template_name}.png")
                        cv2.imwrite(result_path, img)

                        # 发送微信消息
                        if self.weixin_enabled_var.get():
                            target = self.weixin_target_var.get().strip()
                            if target:
                                # 在新线程中发送微信消息，避免阻塞
                                threading.Thread(
                                    target=self._send_weixin_alert,
                                    args=(target, alert_message, result_path),
                                    daemon=True
                                ).start()
                    else:
                        self.log(f"    模板未找到 ({match_result.confidence:.2f})")
                    continue

                self.log(f"    模板找到 ({match_result.confidence:.2f})")

                # 3. OCR识别（可选）
                ocr_data = {"time": "", "location": "", "time_conf": 0, "location_conf": 0}

                # 生成窗口唯一标识
                window_key = f"win{idx}_{window['instance']}"

                if self.ocr_enabled_var.get() and self.ocr.ocr:
                    # 根据精度设置调整识别参数
                    precision = self.ocr_precision_var.get()
                    scale = 2.0 if precision == "高" else (1.5 if precision == "中" else 1.0)
                    contrast = 1.5 if precision == "高" else (1.2 if precision == "中" else 1.0)

                    ocr_data = self.ocr.extract_time_location(
                        img, location_offset,
                        scale=scale, contrast=contrast,
                        window_id=window_key
                    )
                    cache_info = " [复用]" if ocr_data.get('location_cached') else ""
                    self.log(f"    时间:{ocr_data['time']} 地点:{ocr_data['location']}{cache_info}")
                else:
                    self.log(f"    地点识别已跳过")
                
                # 4. 保存结果图
                annotated = self.draw_result(img, match_result, template_name, ocr_data, location_offset)
                result_path = os.path.join(MATCH_RESULT_DIR, f"win{idx+1}_{template_name}.png")
                cv2.imwrite(result_path, annotated)
                
                results.append({
                    "window_idx": idx + 1,
                    "instance": window["instance"],
                    "match_conf": match_result.confidence,
                    "ocr": ocr_data
                })
            
            # 显示结果
            self.show_results(template_name, results)
            if self.ocr_enabled_var.get():
                found_count = sum(1 for r in results if r["ocr"]["location"])
                self.log(f"完成: {len(results)}个窗口, {found_count}个识别到地点")
            else:
                self.log(f"完成: {len(results)}个窗口 (地点识别已禁用)")
        
        threading.Thread(target=do_locate, daemon=True).start()
    
    def draw_result(self, image, match_result, template_name, ocr_data, location_bbox):
        """绘制结果"""
        img = image.copy()

        # 模板框（红色）
        bbox = match_result.bbox
        x, y = bbox["x"], bbox["y"]
        w, h = bbox["width"], bbox["height"]
        cv2.rectangle(img, (x, y), (x + w, y + h), (0, 0, 255), 2)
        cv2.putText(img, template_name, (x, y - 5), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 0, 255), 2)

        # 地点区域（蓝色）- 绝对坐标
        lx, ly = location_bbox["x"], location_bbox["y"]
        lw, lh = location_bbox["width"], location_bbox["height"]
        cv2.rectangle(img, (lx, ly), (lx + lw, ly + lh), (255, 0, 0), 2)
        cv2.putText(img, f"L:{ocr_data['location']}", (lx, ly - 5), cv2.FONT_HERSHEY_SIMPLEX, 0.4, (255, 0, 0), 1)
        
        return img

    def toggle_loop(self):
        """开始/停止循环监控"""
        if self.loop_running:
            self.stop_loop()
        else:
            self.start_loop()

    def start_loop(self):
        """开始循环监控"""
        try:
            interval = int(self.loop_interval_var.get())
            count = int(self.loop_count_var.get())
        except ValueError:
            messagebox.showerror("错误", "间隔时间和次数必须是整数")
            return

        if interval < 1:
            messagebox.showerror("错误", "间隔时间至少1秒")
            return

        # 检查是否选择了模板和窗口
        selected_templates = [name for name, var in self.template_vars.items() if var.get()]
        selected_windows = [i for i, var in enumerate(self.window_vars.values()) if var.get()]

        if not selected_templates:
            messagebox.showerror("错误", "请先选择至少一个模板")
            return
        if not selected_windows:
            messagebox.showerror("错误", "请先选择至少一个窗口")
            return

        self.loop_running = True
        self.loop_current = 0
        self.loop_total = count
        self.loop_button.config(text="停止")
        self.loop_status_var.set(f"运行中: 0/{count if count > 0 else '∞'}")
        self.log(f"开始循环: 间隔{interval}秒, 次数{count if count > 0 else '无限'}")

        # 在新线程中运行循环
        self.loop_thread = threading.Thread(target=self._loop_worker, args=(interval, count), daemon=True)
        self.loop_thread.start()

    def stop_loop(self):
        """停止循环监控"""
        self.loop_running = False
        self.loop_button.config(text="开始循环")
        self.loop_status_var.set(f"停止: {self.loop_current}次")
        self.log("循环已停止")

    def _loop_worker(self, interval: int, count: int):
        """循环工作线程"""
        import time

        while self.loop_running:
            self.loop_current += 1

            # 更新状态显示
            status_text = f"运行中: {self.loop_current}/{count if count > 0 else '∞'}"
            try:
                self.loop_status_var.set(status_text)
            except:
                pass

            # 执行检测（直接调用，不创建新线程）
            try:
                self._do_loop_check()
            except Exception as e:
                print(f"循环检测错误: {e}")

            # 检查是否达到指定次数
            if count > 0 and self.loop_current >= count:
                try:
                    self.stop_loop()
                except:
                    pass
                break

            # 等待间隔时间（分段等待以便及时响应停止）
            waited = 0
            while waited < interval and self.loop_running:
                time.sleep(0.5)
                waited += 0.5

    def _do_loop_check(self):
        """执行单次循环检测"""
        # 获取选中的模板和窗口
        selected_templates = [name for name, var in self.template_vars.items() if var.get()]
        selected_windows = [(i, w) for i, w in enumerate(self.found_windows) if self.window_vars.get(i, tk.BooleanVar()).get()]

        if not selected_templates or not selected_windows:
            return

        template_name = selected_templates[0]
        self.log(f"[# {self.loop_current}] 检测: {template_name}")

        # 获取地点配置
        try:
            location_offset = {
                "x": int(self.loc_x_var.get()),
                "y": int(self.loc_y_var.get()),
                "width": int(self.loc_w_var.get()),
                "height": int(self.loc_h_var.get())
            }
        except:
            self.log("配置错误")
            return

        # 检测每个窗口
        for idx, window in selected_windows:
            hwnd = window["hwnd"]

            # 截图
            img = self.capture_by_hwnd(hwnd, window["width"], window["height"])
            if img is None:
                self.log(f"  {window['instance']}: 截图失败")
                continue

            # 检查黑屏
            gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
            if np.mean(gray) < 10:
                self.log(f"  {window['instance']}: 黑屏")
                continue

            # 模板匹配
            match_result = self.matcher.match(img, template_name)
            if not match_result.found:
                # 检查是否是 enemylist 模板且低于阈值（说明本地有敌人）
                if template_name.lower() == "enemylist" and match_result.confidence < self.matcher.templates.get(template_name, type('obj', (object,), {'threshold': 0.85})()).threshold:
                    # 获取地点信息用于日志
                    window_key = f"win{idx}_{window['instance']}"
                    location_text = ""
                    if self.ocr_enabled_var.get() and self.ocr.ocr:
                        precision = self.ocr_precision_var.get()
                        scale = 2.0 if precision == "高" else (1.5 if precision == "中" else 1.0)
                        contrast = 1.5 if precision == "高" else (1.2 if precision == "中" else 1.0)
                        ocr_data = self.ocr.extract_time_location(
                            img, location_offset,
                            scale=scale, contrast=contrast,
                            window_id=window_key
                        )
                        location_text = ocr_data.get('location', '')
                    # 输出特殊格式日志：预定星域 时间 地点 进入敌人
                    current_time = datetime.now().strftime("%H:%M")
                    alert_message = f"预定星域  {current_time} {location_text}  进入敌人"
                    self.log(alert_message)

                    # 保存截图（用于微信发送和记录）
                    result_path = os.path.join(MATCH_RESULT_DIR, f"win{idx+1}_{template_name}.png")
                    cv2.imwrite(result_path, img)

                    # 发送微信消息
                    if self.weixin_enabled_var.get():
                        target = self.weixin_target_var.get().strip()
                        if target:
                            # 在新线程中发送微信消息，避免阻塞
                            threading.Thread(
                                target=self._send_weixin_alert,
                                args=(target, alert_message, result_path),
                                daemon=True
                            ).start()
                else:
                    self.log(f"  {window['instance']}: 未找到模板")
                continue

            # OCR识别
            window_key = f"win{idx}_{window['instance']}"
            if self.ocr_enabled_var.get() and self.ocr.ocr:
                precision = self.ocr_precision_var.get()
                scale = 2.0 if precision == "高" else (1.5 if precision == "中" else 1.0)
                contrast = 1.5 if precision == "高" else (1.2 if precision == "中" else 1.0)

                ocr_data = self.ocr.extract_time_location(
                    img, location_offset,
                    scale=scale, contrast=contrast,
                    window_id=window_key
                )
                cache_info = " [复用]" if ocr_data.get('location_cached') else ""
                self.log(f"  {window['instance']}: {ocr_data['time']} {ocr_data['location']}{cache_info}")
            else:
                self.log(f"  {window['instance']}: 模板找到")

            # 保存结果图
            result_path = os.path.join(MATCH_RESULT_DIR, f"win{idx+1}_{template_name}.png")
            annotated = self.draw_result(img, match_result, template_name,
                                         {"time": "", "location": "", "time_conf": 0, "location_conf": 0},
                                         location_offset)
            cv2.imwrite(result_path, annotated)

            # 释放内存
            del img, gray, annotated

        # 定期垃圾回收
        if self.loop_current % 10 == 0:
            import gc
            gc.collect()

    def _send_weixin_alert(self, target: str, message: str, image_path: str):
        """发送微信报警（在独立线程中执行）"""
        import traceback
        import io
        import sys

        # 捕获所有打印输出
        old_stdout = sys.stdout
        sys.stdout = mystdout = io.StringIO()

        try:
            self.log(f"  正在发送微信消息到 {target}...")

            # 检查图片是否存在
            if os.path.exists(image_path):
                self.log(f"  截图存在: {image_path}")
            else:
                self.log(f"  截图不存在: {image_path}")
                image_path = None  # 如果没有图片，只发文字

            success = self.weixin.send_message_with_image(target, message, image_path)

            # 获取打印的日志
            sys.stdout = old_stdout
            output = mystdout.getvalue()

            # 将详细日志输出到 GUI
            for line in output.strip().split('\n'):
                if line.strip():
                    self.log(f"    [微信] {line}")

            if success:
                self.log(f"  微信消息发送成功")
            else:
                self.log(f"  微信消息发送失败")
        except Exception as e:
            sys.stdout = old_stdout
            output = mystdout.getvalue()
            for line in output.strip().split('\n'):
                if line.strip():
                    self.log(f"    [微信] {line}")
            self.log(f"  微信发送异常: {e}")
            self.log(f"  详细错误: {traceback.format_exc()}")

    def show_results(self, template_name, results):
        """显示结果"""
        self.result_text.config(state=tk.NORMAL)
        self.result_text.delete(1.0, tk.END)
        
        text = f"模板: {template_name}\n"
        text += f"检测窗口: {len(results)}个\n"
        text += "=" * 40 + "\n\n"
        
        for r in results:
            text += f"窗口{r['window_idx']}[{r['instance']}]\n"
            text += f"  模板: {r['match_conf']:.2f}\n"
            text += f"  时间: {r['ocr']['time']} ({r['ocr']['time_conf']})\n"
            text += f"  地点: {r['ocr']['location']} ({r['ocr']['location_conf']})\n\n"
        
        self.result_text.insert(tk.END, text)
        self.result_text.config(state=tk.DISABLED)


def main():
    root = tk.Tk()
    app = TemplateLocatorGUI(root)
    root.mainloop()


if __name__ == "__main__":
    main()
