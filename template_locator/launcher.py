#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
EVE红白报警工具启动器
- 防止多开
- 自动激活已有窗口
"""

import os
import sys
import subprocess

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
GUI_SCRIPT = os.path.join(SCRIPT_DIR, "gui", "template_locator_gui.py")
LOCK_FILE = os.path.join(SCRIPT_DIR, ".instance.lock")

def find_and_activate_window():
    """查找并激活已有窗口"""
    try:
        import win32gui
        import win32con

        found = [False]

        def callback(hwnd, extra):
            if win32gui.IsWindowVisible(hwnd):
                title = win32gui.GetWindowText(hwnd)
                if "EVE AI 多窗口红白报警工具" in title:
                    win32gui.ShowWindow(hwnd, win32con.SW_RESTORE)
                    win32gui.SetForegroundWindow(hwnd)
                    extra[0] = True
                    return False
            return True

        try:
            win32gui.EnumWindows(callback, found)
        except:
            pass

        return found[0]
    except:
        return False

def is_already_running():
    """检查是否已有实例在运行"""
    # 方法1: 查找窗口
    if find_and_activate_window():
        return True

    # 方法2: 检查锁文件
    if os.path.exists(LOCK_FILE):
        try:
            with open(LOCK_FILE, 'r') as f:
                saved_pid = f.read().strip()

            if saved_pid:
                # 检查进程是否还在
                try:
                    import psutil
                    if psutil.pid_exists(int(saved_pid)):
                        return True
                except:
                    import time
                    mtime = os.path.getmtime(LOCK_FILE)
                    if time.time() - mtime < 300:
                        return True

            os.remove(LOCK_FILE)
        except:
            try:
                os.remove(LOCK_FILE)
            except:
                pass

    return False

def main():
    if is_already_running():
        print("程序已在运行")
        return

    os.environ['PYTHONIOENCODING'] = 'utf-8'
    os.environ['PYTHONUTF8'] = '1'

    try:
        # 使用 pythonw 启动 GUI，避免显示命令行窗口
        proc = subprocess.Popen(['pythonw', GUI_SCRIPT],
                               creationflags=subprocess.CREATE_NO_WINDOW,
                               stdout=subprocess.PIPE,
                               stderr=subprocess.PIPE)

        try:
            with open(LOCK_FILE, 'w') as f:
                f.write(str(proc.pid))
        except Exception as e:
            print(f"写入锁文件失败: {e}")

        print(f"程序已启动，PID: {proc.pid}")

    except Exception as e:
        print(f"启动失败: {e}")
        # 尝试使用当前 Python 解释器启动
        try:
            proc = subprocess.Popen([sys.executable, GUI_SCRIPT])
            print(f"使用备用方式启动，PID: {proc.pid}")
        except Exception as e2:
            print(f"备用启动也失败: {e2}")

if __name__ == '__main__':
    main()
