#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
EVE AI 测试运行器 - GUI 界面
功能：启动/停止脚本，实时显示日志
"""

import tkinter as tk
from tkinter import ttk, scrolledtext, messagebox
import subprocess
import threading
import os
import sys
import signal
import locale

# 设置系统默认编码
sys.stdout.reconfigure(encoding='utf-8')
sys.stderr.reconfigure(encoding='utf-8')
os.environ['PYTHONIOENCODING'] = 'utf-8'


class TestRunnerGUI:
    def __init__(self, root):
        self.root = root
        self.root.title("EVE AI 测试运行器")
        self.root.geometry("900x700")
        self.root.minsize(800, 600)
        
        # 进程管理
        self.process = None
        self.is_running = False
        self.log_thread = None
        
        # 创建界面
        self.create_widgets()
        
        # 设置关闭事件
        self.root.protocol("WM_DELETE_WINDOW", self.on_close)
        
    def create_widgets(self):
        """创建界面组件"""
        # 主框架
        main_frame = ttk.Frame(self.root, padding="10")
        main_frame.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        
        # 配置网格权重
        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(0, weight=1)
        main_frame.columnconfigure(0, weight=1)
        main_frame.rowconfigure(2, weight=1)
        
        # ===== 顶部控制区 =====
        control_frame = ttk.LabelFrame(main_frame, text="控制面板", padding="10")
        control_frame.grid(row=0, column=0, sticky=(tk.W, tk.E), pady=(0, 10))
        control_frame.columnconfigure(1, weight=1)
        
        # 脚本选择
        ttk.Label(control_frame, text="选择脚本:").grid(row=0, column=0, sticky=tk.W, padx=(0, 5))
        self.script_var = tk.StringVar(value="test_vision.py")
        script_combo = ttk.Combobox(control_frame, textvariable=self.script_var, width=40)
        script_combo['values'] = self.get_available_scripts()
        script_combo.grid(row=0, column=1, sticky=(tk.W, tk.E), padx=(0, 10))
        
        # 刷新按钮
        ttk.Button(control_frame, text="刷新", command=self.refresh_scripts).grid(row=0, column=2, padx=(0, 5))
        
        # 启动/停止按钮
        self.run_button = ttk.Button(control_frame, text="▶ 启动", command=self.toggle_run, width=10)
        self.run_button.grid(row=0, column=3, padx=(0, 5))
        
        # 状态显示
        self.status_var = tk.StringVar(value="就绪")
        ttk.Label(control_frame, text="状态:").grid(row=0, column=4, padx=(10, 5))
        self.status_label = ttk.Label(control_frame, textvariable=self.status_var, foreground="gray")
        self.status_label.grid(row=0, column=5, sticky=tk.W)
        
        # ===== 参数设置区 =====
        params_frame = ttk.LabelFrame(main_frame, text="参数设置", padding="10")
        params_frame.grid(row=1, column=0, sticky=(tk.W, tk.E), pady=(0, 10))
        params_frame.columnconfigure(1, weight=1)
        
        # 工作目录
        ttk.Label(params_frame, text="工作目录:").grid(row=0, column=0, sticky=tk.W, padx=(0, 5))
        self.work_dir_var = tk.StringVar(value=os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        ttk.Entry(params_frame, textvariable=self.work_dir_var).grid(row=0, column=1, sticky=(tk.W, tk.E), padx=(0, 5))
        ttk.Button(params_frame, text="浏览", command=self.browse_dir).grid(row=0, column=2)
        
        # 额外参数
        ttk.Label(params_frame, text="额外参数:").grid(row=1, column=0, sticky=tk.W, padx=(0, 5), pady=(5, 0))
        self.args_var = tk.StringVar()
        ttk.Entry(params_frame, textvariable=self.args_var).grid(row=1, column=1, columnspan=2, sticky=(tk.W, tk.E), pady=(5, 0))
        
        # ===== 日志显示区 =====
        log_frame = ttk.LabelFrame(main_frame, text="运行日志", padding="10")
        log_frame.grid(row=2, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        log_frame.columnconfigure(0, weight=1)
        log_frame.rowconfigure(0, weight=1)
        
        # 日志文本框
        self.log_text = scrolledtext.ScrolledText(
            log_frame, 
            wrap=tk.WORD, 
            font=('Consolas', 10),
            state=tk.DISABLED
        )
        self.log_text.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        
        # 日志按钮区
        log_button_frame = ttk.Frame(log_frame)
        log_button_frame.grid(row=1, column=0, sticky=(tk.W, tk.E), pady=(5, 0))
        
        ttk.Button(log_button_frame, text="清空日志", command=self.clear_log).pack(side=tk.LEFT, padx=(0, 5))
        ttk.Button(log_button_frame, text="保存日志", command=self.save_log).pack(side=tk.LEFT, padx=(0, 5))
        ttk.Button(log_button_frame, text="复制到剪贴板", command=self.copy_log).pack(side=tk.LEFT)
        
        # ===== 快捷操作区 =====
        quick_frame = ttk.LabelFrame(main_frame, text="快捷操作", padding="10")
        quick_frame.grid(row=3, column=0, sticky=(tk.W, tk.E), pady=(10, 0))
        
        ttk.Button(quick_frame, text="打开截图目录", command=self.open_screenshots).pack(side=tk.LEFT, padx=(0, 5))
        ttk.Button(quick_frame, text="打开项目目录", command=self.open_project).pack(side=tk.LEFT, padx=(0, 5))
        ttk.Button(quick_frame, text="检查环境", command=self.check_environment).pack(side=tk.LEFT, padx=(0, 5))
        
    def get_available_scripts(self):
        """获取可用的脚本列表"""
        scripts = []
        base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        
        # 搜索目录
        search_dirs = [
            base_dir,
            os.path.join(base_dir, "scripts"),
            os.path.join(base_dir, "agents"),
            os.path.join(base_dir, "orchestrator"),
        ]
        
        for dir_path in search_dirs:
            if os.path.exists(dir_path):
                for file in os.listdir(dir_path):
                    if file.endswith('.py') and not file.startswith('__'):
                        full_path = os.path.join(dir_path, file)
                        rel_path = os.path.relpath(full_path, base_dir)
                        scripts.append(rel_path)
        
        return sorted(scripts) if scripts else ["test_vision.py"]
    
    def refresh_scripts(self):
        """刷新脚本列表"""
        scripts = self.get_available_scripts()
        # 更新下拉框的值
        for widget in self.root.winfo_children():
            if isinstance(widget, ttk.Frame):
                for child in widget.winfo_children():
                    if isinstance(child, ttk.LabelFrame):
                        for subchild in child.winfo_children():
                            if isinstance(subchild, ttk.Combobox):
                                subchild['values'] = scripts
                                break
    
    def browse_dir(self):
        """浏览工作目录"""
        from tkinter import filedialog
        dir_path = filedialog.askdirectory(initialdir=self.work_dir_var.get())
        if dir_path:
            self.work_dir_var.set(dir_path)
    
    def toggle_run(self):
        """启动或停止脚本"""
        if self.is_running:
            self.stop_script()
        else:
            self.start_script()
    
    def start_script(self):
        """启动脚本"""
        script_name = self.script_var.get()
        work_dir = self.work_dir_var.get()
        extra_args = self.args_var.get()
        
        if not script_name:
            messagebox.showerror("错误", "请选择要运行的脚本")
            return
        
        # 构建完整路径
        script_path = os.path.join(work_dir, script_name)
        if not os.path.exists(script_path):
            # 尝试直接作为相对路径
            script_path = os.path.abspath(script_name)
        
        if not os.path.exists(script_path):
            messagebox.showerror("错误", f"找不到脚本: {script_path}")
            return
        
        try:
            # 清空之前的日志
            self.clear_log()
            
            # 构建命令
            cmd = [sys.executable, script_path]
            if extra_args:
                cmd.extend(extra_args.split())
            
            self.log(f"[启动] {' '.join(cmd)}\n")
            self.log(f"[工作目录] {work_dir}\n")
            self.log("-" * 80 + "\n")
            
            # 设置环境变量确保 UTF-8 输出
            env = os.environ.copy()
            env['PYTHONIOENCODING'] = 'utf-8'
            env['PYTHONUTF8'] = '1'
            
            # 启动进程 - 使用字节模式读取，手动解码
            self.process = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                cwd=work_dir,
                bufsize=1,
                universal_newlines=False,  # 字节模式
                env=env
            )
            
            self.is_running = True
            self.update_status("运行中", "green")
            self.run_button.config(text="⏹ 停止")
            
            # 启动日志读取线程
            self.log_thread = threading.Thread(target=self.read_output, daemon=True)
            self.log_thread.start()
            
        except Exception as e:
            messagebox.showerror("错误", f"启动失败: {str(e)}")
            self.log(f"[错误] 启动失败: {str(e)}\n")
    
    def stop_script(self):
        """停止脚本"""
        if self.process and self.process.poll() is None:
            try:
                # 先尝试优雅终止
                if sys.platform == 'win32':
                    self.process.terminate()
                else:
                    self.process.send_signal(signal.SIGTERM)
                
                # 等待最多 3 秒
                try:
                    self.process.wait(timeout=3)
                except subprocess.TimeoutExpired:
                    # 强制终止
                    self.process.kill()
                    self.process.wait()
                
                self.log("\n" + "-" * 80 + "\n")
                self.log("[停止] 脚本已停止\n")
                
            except Exception as e:
                self.log(f"[错误] 停止时出错: {str(e)}\n")
        
        self.is_running = False
        self.process = None
        self.update_status("已停止", "red")
        self.run_button.config(text="▶ 启动")
    
    def read_output(self):
        """读取脚本输出"""
        try:
            while self.process and self.process.poll() is None:
                raw_line = self.process.stdout.readline()
                if raw_line:
                    # 尝试多种编码解码
                    line = self.decode_bytes(raw_line)
                    self.log(line)
            
            # 读取剩余输出
            if self.process:
                remaining = self.process.stdout.read()
                if remaining:
                    line = self.decode_bytes(remaining)
                    self.log(line)
                
                # 检查返回码
                return_code = self.process.poll()
                if return_code is not None:
                    self.log(f"\n[退出] 返回码: {return_code}\n")
                    
        except Exception as e:
            self.log(f"\n[错误] 读取输出时出错: {str(e)}\n")
        finally:
            # 更新状态
            self.root.after(0, self.on_process_exit)
    
    def decode_bytes(self, data):
        """解码字节数据为字符串"""
        if isinstance(data, str):
            return data
        
        # 首先尝试 UTF-8（Python 默认）
        try:
            return data.decode('utf-8')
        except:
            pass
        
        # 尝试 GBK/GB2312/CP936（Windows 中文）
        for enc in ['gbk', 'gb2312', 'cp936']:
            try:
                decoded = data.decode(enc)
                # 成功解码后转换为 UTF-8 字符串
                return decoded
            except:
                continue
        
        # 最后使用 UTF-8 强制解码
        return data.decode('utf-8', errors='replace')
    
    def on_process_exit(self):
        """进程退出时的处理"""
        if self.is_running:
            self.is_running = False
            self.update_status("已完成", "blue")
            self.run_button.config(text="▶ 启动")
    
    def log(self, message):
        """添加日志"""
        self.root.after(0, lambda: self._append_log(message))
    
    def _append_log(self, message):
        """在 GUI 线程中追加日志"""
        self.log_text.config(state=tk.NORMAL)
        self.log_text.insert(tk.END, message)
        self.log_text.see(tk.END)  # 自动滚动到底部
        self.log_text.config(state=tk.DISABLED)
    
    def update_status(self, text, color):
        """更新状态标签"""
        self.status_var.set(text)
        self.status_label.config(foreground=color)
    
    def clear_log(self):
        """清空日志"""
        self.log_text.config(state=tk.NORMAL)
        self.log_text.delete(1.0, tk.END)
        self.log_text.config(state=tk.DISABLED)
    
    def save_log(self):
        """保存日志到文件"""
        from tkinter import filedialog
        from datetime import datetime
        
        log_content = self.log_text.get(1.0, tk.END)
        if not log_content.strip():
            messagebox.showinfo("提示", "日志为空")
            return
        
        filename = filedialog.asksaveasfilename(
            defaultextension=".txt",
            filetypes=[("文本文件", "*.txt"), ("所有文件", "*.*")],
            initialfile=f"log_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt"
        )
        
        if filename:
            try:
                with open(filename, 'w', encoding='utf-8') as f:
                    f.write(log_content)
                messagebox.showinfo("成功", f"日志已保存到:\n{filename}")
            except Exception as e:
                messagebox.showerror("错误", f"保存失败: {str(e)}")
    
    def copy_log(self):
        """复制日志到剪贴板"""
        log_content = self.log_text.get(1.0, tk.END)
        self.root.clipboard_clear()
        self.root.clipboard_append(log_content)
        messagebox.showinfo("成功", "日志已复制到剪贴板")
    
    def open_screenshots(self):
        """打开截图目录"""
        screenshots_dir = os.path.join(self.work_dir_var.get(), "screenshots")
        os.makedirs(screenshots_dir, exist_ok=True)
        os.startfile(screenshots_dir)
    
    def open_project(self):
        """打开项目目录"""
        os.startfile(self.work_dir_var.get())
    
    def check_environment(self):
        """检查环境"""
        self.script_var.set("scripts/check_env.py")
        self.start_script()
    
    def on_close(self):
        """关闭窗口时的处理"""
        if self.is_running:
            if messagebox.askyesno("确认", "脚本正在运行，是否停止并退出？"):
                self.stop_script()
            else:
                return
        
        self.root.destroy()


def main():
    """主函数"""
    root = tk.Tk()
    
    # 设置 DPI 感知（Windows）
    try:
        from ctypes import windll
        windll.shcore.SetProcessDpiAwareness(1)
    except:
        pass
    
    app = TestRunnerGUI(root)
    root.mainloop()


if __name__ == "__main__":
    main()
