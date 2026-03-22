#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
截图辅助工具 - 提供多种截图方法
针对模拟器和游戏窗口优化
"""

import os
import time
import numpy as np
import cv2
from datetime import datetime


def capture_with_mss(region=None):
    """
    使用 mss 库截图 - 高性能，支持后台窗口
    
    Args:
        region: 截图区域 (left, top, width, height)，None 表示全屏
        
    Returns:
        numpy.ndarray (BGR 格式)
    """
    try:
        import mss
        import mss.tools
        
        with mss.mss() as sct:
            if region:
                monitor = {"left": region[0], "top": region[1], 
                          "width": region[2], "height": region[3]}
            else:
                monitor = sct.monitors[1]  # 主显示器
            
            # 截图
            screenshot = sct.grab(monitor)
            
            # 转为 numpy 数组
            img = np.array(screenshot)
            # mss 返回的是 BGRA，转换为 BGR
            img = cv2.cvtColor(img, cv2.COLOR_BGRA2BGR)
            
            return img
            
    except ImportError:
        print("[错误] 未安装 mss 库，请运行: pip install mss")
        return None
    except Exception as e:
        print("[错误] mss 截图失败: {}".format(e))
        return None


def capture_window_win32(title_substring, prefer_title=None):
    """
    使用 win32gui 截图 - 基础方法
    
    Args:
        title_substring: 窗口标题包含的字符串
        prefer_title: 优先匹配的标题（如 "安卓设备"）
        
    Returns:
        numpy.ndarray (BGR 格式)
    """
    try:
        import win32gui
        import win32ui
        import win32con
        from ctypes import windll
        
        # 查找窗口 - 优先选择亮度正常的窗口
        def enum_windows_callback(hwnd, windows):
            if win32gui.IsWindow(hwnd) and win32gui.IsWindowVisible(hwnd):
                title = win32gui.GetWindowText(hwnd)
                if title_substring.lower() in title.lower():
                    client_rect = win32gui.GetClientRect(hwnd)
                    width = client_rect[2] - client_rect[0]
                    height = client_rect[3] - client_rect[1]
                    # 计算面积用于排序
                    area = width * height
                    # 检查是否是优先窗口
                    is_preferred = prefer_title and prefer_title in title
                    windows.append((hwnd, title, area, is_preferred))
        
        windows = []
        win32gui.EnumWindows(enum_windows_callback, windows)
        
        if not windows:
            print("[错误] 未找到包含 '{}' 的窗口".format(title_substring))
            return None
        
        # 排序：优先窗口 > 面积最大
        windows.sort(key=lambda x: (not x[3], -x[2]))
        
        hwnd, title, area, is_preferred = windows[0]
        print("[信息] 选择窗口: {} (优先: {})".format(title, is_preferred))
        
        # 获取窗口客户区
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
        
        # 尝试 PrintWindow（支持后台）
        result = windll.user32.PrintWindow(hwnd, saveDC.GetSafeHdc(), 3)
        
        if result == 0:
            # 失败则使用 BitBlt（仅前台）
            saveDC.BitBlt((0, 0), (width, height), mfcDC, (0, 0), win32con.SRCCOPY)
        
        # 获取位图数据
        bmpinfo = saveBitMap.GetInfo()
        bmpstr = saveBitMap.GetBitmapBits(True)
        
        # 转换为 numpy
        img = np.frombuffer(bmpstr, dtype=np.uint8)
        img.shape = (bmpinfo['bmHeight'], bmpinfo['bmWidth'], 4)
        img = cv2.cvtColor(img, cv2.COLOR_BGRA2BGR)
        
        # 清理
        win32gui.DeleteObject(saveBitMap.GetHandle())
        saveDC.DeleteDC()
        mfcDC.DeleteDC()
        win32gui.ReleaseDC(hwnd, hwndDC)
        
        return img
        
    except Exception as e:
        print("[错误] win32 截图失败: {}".format(e))
        return None


def capture_screen_region(region):
    """
    截取屏幕指定区域（适用于知道窗口位置的情况）
    
    Args:
        region: (left, top, right, bottom) 屏幕坐标
        
    Returns:
        numpy.ndarray (BGR 格式)
    """
    try:
        from PIL import ImageGrab
        
        left, top, right, bottom = region
        img = ImageGrab.grab(bbox=(left, top, right, bottom))
        img_cv = cv2.cvtColor(np.array(img), cv2.COLOR_RGB2BGR)
        return img_cv
        
    except Exception as e:
        print("[错误] 区域截图失败: {}".format(e))
        return None


def find_window_region(title_substring):
    """
    查找窗口并返回其屏幕坐标（优先选择可见且大小正常的窗口）
    
    Args:
        title_substring: 窗口标题包含的字符串
        
    Returns:
        (left, top, right, bottom) 或 None
    """
    try:
        import win32gui
        
        def callback(hwnd, windows):
            if win32gui.IsWindow(hwnd) and win32gui.IsWindowVisible(hwnd):
                title = win32gui.GetWindowText(hwnd)
                if title_substring.lower() in title.lower():
                    rect = win32gui.GetWindowRect(hwnd)
                    # 计算客户区大小
                    client_rect = win32gui.GetClientRect(hwnd)
                    width = client_rect[2] - client_rect[0]
                    height = client_rect[3] - client_rect[1]
                    
                    # 只保留大小正常的窗口（排除最小化或隐藏的）
                    if width > 100 and height > 100:
                        windows.append((hwnd, title, rect, width * height))
        
        windows = []
        win32gui.EnumWindows(callback, windows)
        
        if windows:
            # 按面积排序，选择最大的窗口（通常是主窗口）
            windows.sort(key=lambda x: x[3], reverse=True)
            hwnd, title, rect, area = windows[0]
            print("[信息] 选择窗口 '{}' ({}x{})".format(
                title, rect[2]-rect[0], rect[3]-rect[1]))
            return rect
        return None
        
    except Exception as e:
        print("[错误] 查找窗口失败: {}".format(e))
        return None


def auto_capture(title_substring="MuMu", save_dir=None, prefer_title="安卓设备", exact_title=None):
    """
    自动选择最佳截图方法（支持最小化窗口）
    
    Args:
        title_substring: 窗口标题（模糊匹配）
        save_dir: 保存目录，None表示不保存
        prefer_title: 优先匹配的子标题（如 "安卓设备"）
        exact_title: 精确窗口标题（如果提供，优先使用精确匹配）
        
    Returns:
        (image_array, filepath) 或 (None, None)
    """
    print("[截图] 尝试多种方法捕获窗口...")
    
    # 如果提供了精确标题，使用精确匹配
    if exact_title:
        try:
            import win32gui
            import win32ui
            import win32con
            from win32con import SRCCOPY, PW_RENDERFULLCONTENT
            
            # 查找精确匹配的窗口
            hwnd = win32gui.FindWindow(None, exact_title)
            if hwnd == 0:
                # 尝试枚举查找
                def callback(hwnd, extra):
                    if win32gui.IsWindow(hwnd) and win32gui.IsWindowVisible(hwnd):
                        title = win32gui.GetWindowText(hwnd)
                        if title == exact_title:
                            extra.append(hwnd)
                
                handles = []
                win32gui.EnumWindows(callback, handles)
                if handles:
                    hwnd = handles[0]
            
            if hwnd != 0:
                # 获取窗口尺寸
                left, top, right, bottom = win32gui.GetWindowRect(hwnd)
                width = right - left
                height = bottom - top
                
                if width > 0 and height > 0:
                    # 截图
                    hwndDC = win32gui.GetWindowDC(hwnd)
                    mfcDC = win32ui.CreateDCFromHandle(hwndDC)
                    saveDC = mfcDC.CreateCompatibleDC()
                    
                    saveBitMap = win32ui.CreateBitmap()
                    saveBitMap.CreateCompatibleBitmap(mfcDC, width, height)
                    saveDC.SelectObject(saveBitMap)
                    
                    # 使用 PrintWindow
                    try:
                        result = win32gui.PrintWindow(hwnd, saveDC.GetSafeHdc(), 3)
                    except:
                        result = win32gui.PrintWindow(hwnd, saveDC.GetSafeHdc(), 0)
                    
                    # 转换为numpy数组
                    bmpinfo = saveBitMap.GetInfo()
                    bmpstr = saveBitMap.GetBitmapBits(True)
                    img = np.frombuffer(bmpstr, dtype=np.uint8).reshape(
                        (bmpinfo['bmHeight'], bmpinfo['bmWidth'], 4))
                    img = cv2.cvtColor(img, cv2.COLOR_BGRA2BGR)
                    
                    # 清理
                    win32gui.DeleteObject(saveBitMap.GetHandle())
                    saveDC.DeleteDC()
                    mfcDC.DeleteDC()
                    win32gui.ReleaseDC(hwnd, hwndDC)
                    
                    if not is_black_screen(img):
                        print("[截图] 使用精确标题匹配成功")
                        return save_image(img, save_dir)
        except Exception as e:
            print("[信息] 精确匹配失败: {}".format(e))
    
    # 方法 1: 智能截图（处理最小化）
    try:
        from .minimized_capture import smart_capture
        img, filepath = smart_capture(title_substring, save_dir)
        if img is not None and not is_black_screen(img):
            print("[截图] 使用智能截图成功")
            return img, filepath
    except Exception as e:
        print("[信息] 智能截图失败: {}".format(e))
    
    # 方法 2: win32 PrintWindow（优先选择正确的窗口）
    img = capture_window_win32(title_substring, prefer_title=prefer_title)
    if img is not None and not is_black_screen(img):
        print("[截图] 使用 win32 PrintWindow 方法成功")
        return save_image(img, save_dir)
    
    # 方法 3: mss（如果窗口可见）
    try:
        import mss
        region = find_window_region(title_substring)
        if region and region[0] >= 0:  # 检查不是最小化位置
            left, top, right, bottom = region
            width = right - left
            height = bottom - top
            
            img = capture_with_mss((left, top, width, height))
            if img is not None and not is_black_screen(img):
                print("[截图] 使用 mss 方法成功")
                return save_image(img, save_dir)
    except ImportError:
        pass
    
    print("[错误] 所有截图方法都失败")
    return None, None


def is_black_screen(img, threshold=10):
    """
    检查图片是否为黑屏（截图失败）
    
    Args:
        img: numpy 数组
        threshold: 亮度阈值
        
    Returns:
        True 如果是黑屏
    """
    if img is None:
        return True
    
    # 确保img是numpy数组
    if not isinstance(img, np.ndarray):
        return True
    
    # 检查数组是否为空
    if img.size == 0:
        return True
    
    try:
        # 计算平均亮度
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        mean_brightness = float(np.mean(gray))
        
        return mean_brightness < threshold
    except Exception as e:
        print("[警告] 检查黑屏时出错: {}".format(e))
        return True


def save_image(img, save_dir):
    """保存图片并返回路径"""
    if save_dir is None:
        return img, None
    
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = "capture_{}.png".format(timestamp)
    filepath = os.path.join(save_dir, filename)
    
    cv2.imwrite(filepath, img)
    return img, filepath


if __name__ == "__main__":
    # 测试
    print("=" * 60)
    print("截图工具测试")
    print("=" * 60)
    print()
    
    img, path = auto_capture("MuMu")
    
    if img is not None:
        print("[成功] 截图已保存: {}".format(path))
        print("[信息] 尺寸: {}x{}".format(img.shape[1], img.shape[0]))
        
        # 检查是否为黑屏
        if is_black_screen(img):
            print("[警告] 截图可能是黑屏，建议检查窗口是否最小化或被遮挡")
        else:
            print("[成功] 截图内容正常")
    else:
        print("[失败] 截图失败")
