#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
后台截图工具 - 即使窗口被遮挡也能捕获画面
使用 Windows PrintWindow API 实现
"""

import win32gui
import win32ui
import win32con
import win32api
from ctypes import windll
from PIL import Image
import numpy as np
import cv2


def capture_window_background(hwnd):
    """
    捕获窗口内容，即使被遮挡也能截图
    
    Args:
        hwnd: 窗口句柄
        
    Returns:
        PIL.Image 对象，失败返回 None
    """
    try:
        # 获取窗口客户区大小
        left, top, right, bottom = win32gui.GetClientRect(hwnd)
        width = right - left
        height = bottom - top
        
        if width == 0 or height == 0:
            print("[错误] 窗口大小为 0")
            return None
        
        # 获取设备上下文
        hwndDC = win32gui.GetWindowDC(hwnd)
        mfcDC = win32ui.CreateDCFromHandle(hwndDC)
        saveDC = mfcDC.CreateCompatibleDC()
        
        # 创建位图
        saveBitMap = win32ui.CreateBitmap()
        saveBitMap.CreateCompatibleBitmap(mfcDC, width, height)
        saveDC.SelectObject(saveBitMap)
        
        # 使用 PrintWindow 捕获窗口内容（即使被遮挡）
        # PW_RENDERFULLCONTENT = 0x00000002 (Windows 8+)
        # 这个标志可以捕获硬件加速渲染的内容
        result = windll.user32.PrintWindow(hwnd, saveDC.GetSafeHdc(), 3)
        
        if result == 0:
            # 如果失败，尝试使用 BitBlt（只能捕获可见部分）
            print("[警告] PrintWindow 失败，尝试 BitBlt")
            saveDC.BitBlt((0, 0), (width, height), mfcDC, (0, 0), win32con.SRCCOPY)
        
        # 转换为 PIL Image
        bmpinfo = saveBitMap.GetInfo()
        bmpstr = saveBitMap.GetBitmapBits(True)
        
        # 创建图像 (BGR 格式)
        img = Image.frombuffer(
            'RGB',
            (bmpinfo['bmWidth'], bmpinfo['bmHeight']),
            bmpstr, 'raw', 'BGRX', 0, 1
        )
        
        # 清理资源
        win32gui.DeleteObject(saveBitMap.GetHandle())
        saveDC.DeleteDC()
        mfcDC.DeleteDC()
        win32gui.ReleaseDC(hwnd, hwndDC)
        
        return img
        
    except Exception as e:
        print("[错误] 后台截图失败: {}".format(e))
        return None


def capture_window_printwindow(hwnd):
    """
    使用 PrintWindow API 捕获窗口（推荐方法）
    支持被遮挡窗口截图
    
    Args:
        hwnd: 窗口句柄
        
    Returns:
        numpy.ndarray (OpenCV BGR 格式)，失败返回 None
    """
    try:
        # 获取窗口客户区大小
        left, top, right, bottom = win32gui.GetClientRect(hwnd)
        width = right - left
        height = bottom - top
        
        if width == 0 or height == 0:
            return None
        
        # 创建设备上下文
        hwndDC = win32gui.GetWindowDC(hwnd)
        mfcDC = win32ui.CreateDCFromHandle(hwndDC)
        saveDC = mfcDC.CreateCompatibleDC()
        
        # 创建位图
        saveBitMap = win32ui.CreateBitmap()
        saveBitMap.CreateCompatibleBitmap(mfcDC, width, height)
        saveDC.SelectObject(saveBitMap)
        
        # 使用 PrintWindow
        # 参数说明：
        #   0 = 只捕获客户区
        #   1 = 捕获整个窗口（包括标题栏）
        #   2 = 捕获客户区（更好的硬件加速支持）
        #   3 = 捕获整个窗口（更好的硬件加速支持）
        PW_CLIENTONLY = 0
        PW_RENDERFULLCONTENT = 0x00000002
        
        result = windll.user32.PrintWindow(hwnd, saveDC.GetSafeHdc(), 3)
        
        if result == 0:
            print("[警告] PrintWindow 返回值 0，可能截图不完整")
        
        # 获取位图数据
        bmpinfo = saveBitMap.GetInfo()
        bmpstr = saveBitMap.GetBitmapBits(True)
        
        # 转换为 numpy 数组 (BGRA)
        img_array = np.frombuffer(bmpstr, dtype=np.uint8)
        img_array.shape = (bmpinfo['bmHeight'], bmpinfo['bmWidth'], 4)
        
        # 转换为 BGR (去掉 Alpha 通道)
        img_bgr = cv2.cvtColor(img_array, cv2.COLOR_BGRA2BGR)
        
        # 清理资源
        win32gui.DeleteObject(saveBitMap.GetHandle())
        saveDC.DeleteDC()
        mfcDC.DeleteDC()
        win32gui.ReleaseDC(hwnd, hwndDC)
        
        return img_bgr
        
    except Exception as e:
        print("[错误] PrintWindow 截图失败: {}".format(e))
        return None


def capture_window_dwm(hwnd):
    """
    使用 DWM (Desktop Window Manager) API 截图
    适用于 Windows Vista+，可以捕获 Aero 效果
    
    Args:
        hwnd: 窗口句柄
        
    Returns:
        numpy.ndarray (OpenCV BGR 格式)，失败返回 None
    """
    try:
        # 获取窗口大小（包括非客户区）
        rect = win32gui.GetWindowRect(hwnd)
        width = rect[2] - rect[0]
        height = rect[3] - rect[1]
        
        # 获取客户区偏移
        client_rect = win32gui.GetClientRect(hwnd)
        client_left, client_top = win32gui.ClientToScreen(hwnd, (0, 0))
        
        # 计算客户区在窗口中的位置
        border_left = client_left - rect[0]
        border_top = client_top - rect[1]
        
        # 创建设备上下文
        hwndDC = win32gui.GetWindowDC(hwnd)
        mfcDC = win32ui.CreateDCFromHandle(hwndDC)
        saveDC = mfcDC.CreateCompatibleDC()
        
        # 创建位图
        saveBitMap = win32ui.CreateBitmap()
        saveBitMap.CreateCompatibleBitmap(mfcDC, width, height)
        saveDC.SelectObject(saveBitMap)
        
        # 使用 PrintWindow 捕获整个窗口
        result = windll.user32.PrintWindow(hwnd, saveDC.GetSafeHdc(), 2)
        
        if result == 0:
            print("[警告] DWM 截图可能不完整")
        
        # 获取位图数据
        bmpinfo = saveBitMap.GetInfo()
        bmpstr = saveBitMap.GetBitmapBits(True)
        
        # 转换为 numpy 数组
        img_array = np.frombuffer(bmpstr, dtype=np.uint8)
        img_array.shape = (bmpinfo['bmHeight'], bmpinfo['bmWidth'], 4)
        
        # 裁剪到客户区（去掉标题栏和边框）
        client_width = client_rect[2] - client_rect[0]
        client_height = client_rect[3] - client_rect[1]
        
        img_cropped = img_array[border_top:border_top+client_height, 
                                border_left:border_left+client_width]
        
        # 转换为 BGR
        img_bgr = cv2.cvtColor(img_cropped, cv2.COLOR_BGRA2BGR)
        
        # 清理资源
        win32gui.DeleteObject(saveBitMap.GetHandle())
        saveDC.DeleteDC()
        mfcDC.DeleteDC()
        win32gui.ReleaseDC(hwnd, hwndDC)
        
        return img_bgr
        
    except Exception as e:
        print("[错误] DWM 截图失败: {}".format(e))
        return None


def find_window(title_substring):
    """
    查找包含指定标题的窗口
    
    Args:
        title_substring: 窗口标题包含的字符串
        
    Returns:
        窗口句柄列表
    """
    results = []
    
    def callback(hwnd, extra):
        if win32gui.IsWindow(hwnd) and win32gui.IsWindowEnabled(hwnd):
            title = win32gui.GetWindowText(hwnd)
            if title_substring.lower() in title.lower():
                results.append((hwnd, title))
    
    win32gui.EnumWindows(callback, None)
    return results


def capture_eve_window(window_title="MuMu模拟器", method="printwindow"):
    """
    捕获 EVE 窗口（主函数）
    
    Args:
        window_title: 窗口标题（部分匹配）
        method: 截图方法 ("printwindow", "dwm", "background")
        
    Returns:
        numpy.ndarray (OpenCV BGR 格式)，失败返回 None
    """
    # 查找窗口
    windows = find_window(window_title)
    
    if not windows:
        print("[错误] 未找到包含 '{}' 的窗口".format(window_title))
        return None
    
    if len(windows) > 1:
        print("[信息] 找到 {} 个匹配窗口:".format(len(windows)))
        for hwnd, title in windows:
            print("  - {} (句柄: {})".format(title, hwnd))
        print("[信息] 使用第一个窗口")
    
    hwnd, title = windows[0]
    print("[信息] 捕获窗口: {} (句柄: {})".format(title, hwnd))
    
    # 根据方法选择截图方式
    if method == "printwindow":
        return capture_window_printwindow(hwnd)
    elif method == "dwm":
        return capture_window_dwm(hwnd)
    elif method == "background":
        img = capture_window_background(hwnd)
        if img is not None:
            return cv2.cvtColor(np.array(img), cv2.COLOR_RGB2BGR)
        return None
    else:
        print("[错误] 未知截图方法: {}".format(method))
        return None


if __name__ == "__main__":
    # 测试代码
    import os
    from datetime import datetime
    
    print("=" * 60)
    print("后台截图工具测试")
    print("=" * 60)
    print()
    
    # 测试 PrintWindow 方法
    print("[测试] PrintWindow 方法...")
    img = capture_eve_window("MuMu", method="printwindow")
    
    if img is not None:
        # 保存截图
        screenshot_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "screenshots")
        os.makedirs(screenshot_dir, exist_ok=True)
        
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = "background_capture_{}.png".format(timestamp)
        filepath = os.path.join(screenshot_dir, filename)
        
        cv2.imwrite(filepath, img)
        print("[成功] 截图已保存: {}".format(filepath))
        print("[信息] 尺寸: {}x{}".format(img.shape[1], img.shape[0]))
    else:
        print("[失败] 截图失败")
