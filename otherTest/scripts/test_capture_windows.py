#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
测试捕获不同的 MuMu 窗口
找出哪个窗口可以正常截图
"""

import win32gui
import win32ui
import win32con
from ctypes import windll
import numpy as np
import cv2
import os
from datetime import datetime


def capture_window_by_hwnd(hwnd, name="unknown"):
    """捕获指定句柄的窗口"""
    try:
        # 获取窗口信息
        title = win32gui.GetWindowText(hwnd)
        rect = win32gui.GetWindowRect(hwnd)
        client_rect = win32gui.GetClientRect(hwnd)
        width = client_rect[2] - client_rect[0]
        height = client_rect[3] - client_rect[1]
        
        if width == 0 or height == 0:
            return None, "Size is 0"
        
        print("  Capturing: {} ({}x{})".format(title[:30], width, height))
        
        # 创建设备上下文
        hwndDC = win32gui.GetWindowDC(hwnd)
        mfcDC = win32ui.CreateDCFromHandle(hwndDC)
        saveDC = mfcDC.CreateCompatibleDC()
        
        # 创建位图
        saveBitMap = win32ui.CreateBitmap()
        saveBitMap.CreateCompatibleBitmap(mfcDC, width, height)
        saveDC.SelectObject(saveBitMap)
        
        # 使用 PrintWindow
        result = windll.user32.PrintWindow(hwnd, saveDC.GetSafeHdc(), 3)
        
        # 获取位图数据
        bmpinfo = saveBitMap.GetInfo()
        bmpstr = saveBitMap.GetBitmapBits(True)
        
        # 转换为 numpy
        img = np.frombuffer(bmpstr, dtype=np.uint8)
        img.shape = (bmpinfo['bmHeight'], bmpinfo['bmWidth'], 4)
        img = cv2.cvtColor(img, cv2.COLOR_BGRA2BGR)
        
        # 清理资源
        win32gui.DeleteObject(saveBitMap.GetHandle())
        saveDC.DeleteDC()
        mfcDC.DeleteDC()
        win32gui.ReleaseDC(hwnd, hwndDC)
        
        # 检查亮度
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        brightness = np.mean(gray)
        
        return img, "Brightness: {:.1f}".format(brightness)
        
    except Exception as e:
        return None, "Error: {}".format(e)


def test_mumu_windows():
    """测试所有 MuMu 窗口"""
    
    # 查找所有 MuMu 窗口
    mumu_windows = []
    
    def callback(hwnd, windows):
        if win32gui.IsWindow(hwnd):
            title = win32gui.GetWindowText(hwnd)
            if "MuMu" in title:
                client_rect = win32gui.GetClientRect(hwnd)
                width = client_rect[2] - client_rect[0]
                height = client_rect[3] - client_rect[1]
                windows.append((hwnd, title, width, height))
    
    win32gui.EnumWindows(callback, mumu_windows)
    
    print("=" * 80)
    print("Testing {} MuMu windows".format(len(mumu_windows)))
    print("=" * 80)
    print()
    
    # 创建保存目录
    save_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "screenshots", "test_windows")
    os.makedirs(save_dir, exist_ok=True)
    
    results = []
    
    for hwnd, title, width, height in mumu_windows:
        print("\n[HWND:{}] {} ({}x{})".format(hwnd, title, width, height))
        
        if width == 0 or height == 0:
            print("  Skipped: Size is 0")
            results.append((hwnd, title, "Skipped", "Size is 0"))
            continue
        
        img, status = capture_window_by_hwnd(hwnd)
        
        if img is not None:
            # 保存截图
            timestamp = datetime.now().strftime("%H%M%S")
            filename = "{}_{}.png".format(timestamp, hwnd)
            filepath = os.path.join(save_dir, filename)
            
            try:
                cv2.imwrite(filepath, img)
                file_size = os.path.getsize(filepath) / 1024
                print("  Saved: {} ({:.1f} KB) - {}".format(filename, file_size, status))
            except Exception as e:
                print("  Save failed: {}".format(e))
                results.append((hwnd, title, "SaveFailed", str(e)))
                continue
            
            results.append((hwnd, title, "Success", status, filepath))
        else:
            print("  Failed: {}".format(status))
            results.append((hwnd, title, "Failed", status))
    
    # 总结
    print("\n")
    print("=" * 80)
    print("Summary")
    print("=" * 80)
    
    success_count = sum(1 for r in results if r[2] == "Success")
    print("\nTotal: {}, Success: {}, Failed: {}".format(
        len(results), success_count, len(results) - success_count))
    
    print("\nSuccessful captures:")
    for hwnd, title, status, info, *extra in results:
        if status == "Success":
            brightness = info.split(":")[1].strip() if ":" in info else "?"
            print("  [HWND:{}] {} - Brightness: {}".format(hwnd, title[:40], brightness))
    
    print("\nAll screenshots saved to: {}".format(save_dir))


if __name__ == "__main__":
    test_mumu_windows()
