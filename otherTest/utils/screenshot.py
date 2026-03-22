import win32gui
import win32con
import cv2
import numpy as np
from PIL import ImageGrab

def capture_window_by_title(title):
    """根据窗口标题截取模拟器画面"""
    hwnd = win32gui.FindWindow(None, title)
    if not hwnd:
        return None
    left, top, right, bottom = win32gui.GetClientRect(hwnd)
    width, height = right - left, bottom - top
    if width == 0 or height == 0:
        return None
    # 获取窗口句柄位置（客户区）
    rect = win32gui.GetWindowRect(hwnd)
    x, y = rect[0] + left, rect[1] + top
    try:
        img = ImageGrab.grab(bbox=(x, y, x + width, y + height))
        return cv2.cvtColor(np.array(img), cv2.COLOR_RGB2BGR)
    except:
        return None