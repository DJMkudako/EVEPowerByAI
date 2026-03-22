import cv2
import numpy as np

def is_loading_screen(img):
    """检测黑屏加载页"""
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    return gray.mean() < 15 and img.size > 10000

def detect_warp_animation(img):
    """用简单模板匹配检测'正在跃迁...'文字"""
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    # 检查是否有“跃迁”关键词（中文OCR轻量版）
    text_regions = [
        (int(img.shape[1]*0.3), int(img.shape[0]*0.1), int(img.shape[1]*0.7), int(img.shape[0]*0.2))
    ]
    for x1, y1, x2, y2 in text_regions:
        roi = gray[y1:y2, x1:x2]
        # 简单阈值判断：高对比度文字区域
        if cv2.countNonZero(roi > 200) > roi.size * 0.3:
            return True
    return False

def detect_enemy_lock(img):
    """检测红色边框+三角箭头（简化版）"""
    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
    # 红色范围
    mask1 = cv2.inRange(hsv, (0, 100, 100), (10, 255, 255))
    mask2 = cv2.inRange(hsv, (160, 100, 100), (180, 255, 255))
    red_mask = cv2.bitwise_or(mask1, mask2)
    contours, _ = cv2.findContours(red_mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    for cnt in contours:
        area = cv2.contourArea(cnt)
        if 500 < area < 5000:
            x, y, w, h = cv2.boundingRect(cnt)
            aspect = w / h
            if 0.8 < aspect < 1.2:
                return True
    return False