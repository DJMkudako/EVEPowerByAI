#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
最小化窗口截图工具
处理窗口最小化、被遮挡等情况
"""

import win32gui
import win32ui
import win32con
import win32api
from ctypes import windll, byref, c_int
import numpy as np
import cv2


def is_minimized(hwnd):
    """检查窗口是否最小化"""
    return win32gui.IsIconic(hwnd)


def restore_window(hwnd):
    """恢复最小化的窗口（不激活）"""
    try:
        # SW_RESTORE = 9, SW_SHOWNA = 8 (不激活显示)
        win32gui.ShowWindow(hwnd, win32con.SW_RESTORE)
        return True
    except Exception as e:
        print("[错误] 恢复窗口失败: {}".format(e))
        return False


def capture_minimized_window(title_substring):
    """
    捕获最小化或后台窗口的内容
    
    策略：
    1. 如果窗口最小化，先恢复它（不激活）
    2. 使用 PrintWindow 捕获内容
    3. 如果是最小化状态，捕获后保持原状态
    
    Args:
        title_substring: 窗口标题包含的字符串
        
    Returns:
        numpy.ndarray (BGR 格式)，失败返回 None
    """
    try:
        # 查找窗口
        def callback(hwnd, windows):
            if win32gui.IsWindow(hwnd):
                title = win32gui.GetWindowText(hwnd)
                if title_substring.lower() in title.lower():
                    windows.append((hwnd, title))
        
        windows = []
        win32gui.EnumWindows(callback, windows)
        
        if not windows:
            print("[错误] 未找到包含 '{}' 的窗口".format(title_substring))
            return None
        
        hwnd, title = windows[0]
        print("[信息] 找到窗口: {}".format(title))
        
        # 检查窗口状态
        was_minimized = is_minimized(hwnd)
        
        if was_minimized:
            print("[信息] 窗口已最小化，正在恢复...")
            restore_window(hwnd)
            # 等待窗口恢复
            import time
            time.sleep(0.5)
        
        # 获取窗口客户区大小
        left, top, right, bottom = win32gui.GetClientRect(hwnd)
        width = right - left
        height = bottom - top
        
        if width == 0 or height == 0:
            print("[错误] 窗口大小为 0")
            return None
        
        print("[信息] 窗口尺寸: {}x{}".format(width, height))
        
        # 创建设备上下文
        hwndDC = win32gui.GetWindowDC(hwnd)
        mfcDC = win32ui.CreateDCFromHandle(hwndDC)
        saveDC = mfcDC.CreateCompatibleDC()
        
        # 创建位图
        saveBitMap = win32ui.CreateBitmap()
        saveBitMap.CreateCompatibleBitmap(mfcDC, width, height)
        saveDC.SelectObject(saveBitMap)
        
        # 使用 PrintWindow 捕获
        # 参数 3 = PW_RENDERFULLCONTENT (捕获硬件加速内容)
        PW_RENDERFULLCONTENT = 0x00000002
        result = windll.user32.PrintWindow(hwnd, saveDC.GetSafeHdc(), 3)
        
        if result == 0:
            print("[警告] PrintWindow 返回 0，尝试其他方法...")
            # 尝试 BitBlt
            saveDC.BitBlt((0, 0), (width, height), mfcDC, (0, 0), win32con.SRCCOPY)
        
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
        
        # 如果之前是最小化状态，可以选择最小化回去
        # if was_minimized:
        #     win32gui.ShowWindow(hwnd, win32con.SW_MINIMIZE)
        
        return img
        
    except Exception as e:
        print("[错误] 捕获失败: {}".format(e))
        import traceback
        traceback.print_exc()
        return None


def capture_with_desktop_duplication(title_substring):
    """
    使用 DXGI Desktop Duplication API 截图
    可以捕获被遮挡的窗口（需要窗口在虚拟桌面中可见）
    
    注意：这需要更复杂的实现，这里提供思路
    """
    print("[信息] Desktop Duplication 需要额外实现")
    print("[提示] 对于模拟器，建议：")
    print("  1. 将窗口移到屏幕边缘但不最小化")
    print("  2. 使用 mss 截图屏幕区域")
    return None


def smart_capture(title_substring, save_dir=None):
    """
    智能截图 - 自动处理最小化等情况
    
    Args:
        title_substring: 窗口标题
        save_dir: 保存目录，None表示不保存
        
    Returns:
        (image_array, filepath) 或 (None, None)
    """
    import os
    from datetime import datetime
    
    print("[截图] 智能捕获模式...")
    
    # 尝试捕获（自动处理最小化）
    img = capture_minimized_window(title_substring)
    
    if img is not None:
        # 检查是否为黑屏
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        mean_brightness = np.mean(gray)
        
        if mean_brightness < 10:
            print("[警告] 截图可能是黑屏（亮度: {:.1f}）".format(mean_brightness))
            print("[提示] 某些模拟器在最小化时会停止渲染")
        else:
            print("[成功] 截图正常（亮度: {:.1f}）".format(mean_brightness))
        
        # 保存（仅在指定目录时）
        filepath = None
        if save_dir is not None:
            os.makedirs(save_dir, exist_ok=True)
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = "smart_capture_{}.png".format(timestamp)
            filepath = os.path.join(save_dir, filename)
            cv2.imwrite(filepath, img)
        
        return img, filepath
    
    return None, None


if __name__ == "__main__":
    # 测试
    print("=" * 60)
    print("最小化窗口截图测试")
    print("=" * 60)
    print()
    print("[提示] 请将 MuMu 模拟器最小化，然后运行此测试")
    print()
    
    img, path = smart_capture("MuMu")
    
    if img is not None:
        print("[成功] 截图已保存: {}".format(path))
        print("[信息] 尺寸: {}x{}".format(img.shape[1], img.shape[0]))
    else:
        print("[失败] 截图失败")
        print()
        print("[建议] 对于模拟器，窗口最小化时通常会停止渲染")
        print("  解决方案：")
        print("  1. 将窗口移到屏幕边缘（不最小化）")
        print("  2. 调整窗口大小为 1x1 像素（几乎不可见）")
        print("  3. 使用虚拟机或远程桌面运行模拟器")
