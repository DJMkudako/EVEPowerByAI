#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
OCR文字识别助手 - 使用PaddleOCR
- 高精度文字识别
- 支持中英文
"""

import os
os.environ['PADDLE_PDX_DISABLE_MODEL_SOURCE_CHECK'] = 'True'

import cv2
import numpy as np
import re
from typing import Dict, List, Optional
from dataclasses import dataclass


@dataclass
class OCRResult:
    """OCR识别结果"""
    text: str
    confidence: float
    bbox: Dict


class OCRHelper:
    """OCR助手类 - PaddleOCR"""

    def __init__(self):
        self.ocr = None
        self._init_ocr()
        # 地点缓存（按窗口分开，成功一次后复用）
        # 格式: {window_id: str}
        self._location_cache = {}
    
    def _init_ocr(self):
        """初始化PaddleOCR - 高精度模式"""
        try:
            from paddleocr import PaddleOCR
            # PaddleOCR 3.x 简化配置
            self.ocr = PaddleOCR(lang='en')
            print("[OCR] PaddleOCR 初始化成功")
        except Exception as e:
            print(f"[OCR] 初始化失败: {e}")
            self.ocr = None
    
    def recognize_region(self, image: np.ndarray,
                         bbox: Optional[Dict] = None,
                         scale: float = 2.0,
                         contrast: float = 1.5) -> List[OCRResult]:
        """
        识别指定区域的文字

        Args:
            image: 完整截图
            bbox: 指定区域 {"x", "y", "width", "height"}
            scale: 放大倍数 (1.0-2.0)
            contrast: 对比度增强系数 (1.0-1.5)

        Returns:
            OCR结果列表
        """
        if self.ocr is None:
            print("[OCR] 未初始化")
            return []

        # 裁剪区域
        if bbox:
            x, y = bbox["x"], bbox["y"]
            w, h = bbox["width"], bbox["height"]
            roi = image[y:y+h, x:x+w]
            offset_x, offset_y = x, y
        else:
            roi = image
            offset_x, offset_y = 0, 0

        # 根据精度设置调整放大倍数
        if scale != 1.0:
            roi = cv2.resize(roi, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC)

        # 预处理（传入对比度参数）
        roi = self._preprocess(roi, contrast)
        
        # OCR识别
        try:
            results = list(self.ocr.predict(roi))
        except Exception as e:
            print(f"[OCR] 识别失败: {e}")
            return []

        # 解析结果
        ocr_results = []
        for r in results:
            try:
                json_data = r.json
                if isinstance(json_data, dict):
                    res = json_data.get('res', json_data)
                else:
                    continue

                rec_texts = res.get('rec_texts', [])
                rec_scores = res.get('rec_scores', [])
                rec_boxes = res.get('rec_boxes', [])

                for i, text in enumerate(rec_texts):
                    conf = float(rec_scores[i]) if i < len(rec_scores) else 0.0

                    # 解析bbox（缩放回原始尺寸）
                    if i < len(rec_boxes):
                        box = rec_boxes[i]
                        if hasattr(box, 'tolist'):
                            box = box.tolist()
                        x1, y1, x2, y2 = box[0], box[1], box[2], box[3]
                        result_bbox = {
                            "x": int(x1/2) + offset_x,
                            "y": int(y1/2) + offset_y,
                            "width": int((x2-x1)/2),
                            "height": int((y2-y1)/2)
                        }
                    else:
                        result_bbox = {"x": offset_x, "y": offset_y, "width": 0, "height": 0}

                    ocr_results.append(OCRResult(
                        text=text.strip(),
                        confidence=conf,
                        bbox=result_bbox
                    ))
            except Exception as e:
                print(f"[OCR] 解析结果失败: {e}")
                continue

        return ocr_results
    
    def clear_location_cache(self, window_id: str = None):
        """清除地点缓存，如果指定window_id则只清除该窗口，否则清除所有"""
        if window_id:
            if window_id in self._location_cache:
                del self._location_cache[window_id]
                print(f"[OCR] 窗口 {window_id} 地点缓存已清除")
        else:
            self._location_cache.clear()
            print("[OCR] 所有地点缓存已清除")

    def _preprocess(self, image: np.ndarray, contrast: float = 1.5) -> np.ndarray:
        """图像预处理 - 针对白色文字优化"""
        # 转为灰度
        if len(image.shape) == 3:
            gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        else:
            gray = image

        # 反色（白色文字变黑色）
        inverted = 255 - gray

        # 对比度增强（可调整）
        enhanced = cv2.convertScaleAbs(inverted, alpha=contrast, beta=0)

        # PaddleOCR需要3通道BGR图像
        if len(enhanced.shape) == 2:
            enhanced = cv2.cvtColor(enhanced, cv2.COLOR_GRAY2BGR)

        return enhanced

    def extract_time_location(self, image: np.ndarray,
                              location_bbox: Dict,
                              scale: float = 2.0,
                              contrast: float = 1.5,
                              window_id: str = "default") -> Dict:
        """
        提取系统时间和地点

        Args:
            image: 完整截图
            location_bbox: 地点区域
            scale: 放大倍数
            contrast: 对比度增强系数
            window_id: 窗口标识，用于分开缓存

        Returns:
            {"time": str, "location": str, "time_conf": float, "location_conf": float}
        """
        # 使用系统当前时间（替代OCR识别）
        from datetime import datetime
        time_text = datetime.now().strftime("%H:%M")
        time_conf = 1.0

        # 识别地点（成功一次后复用）
        location_text = ""
        location_conf = 0.0
        used_cache = False

        # 检查是否已有缓存
        if window_id in self._location_cache and self._location_cache[window_id]:
            # 复用缓存的地点
            location_text = self._location_cache[window_id]
            location_conf = 1.0
            used_cache = True
        else:
            # 正常识别
            location_results = self.recognize_region(image, location_bbox, scale=scale, contrast=contrast)
            if location_results:
                location_text = " ".join([r.text for r in location_results])
                location_conf = sum([r.confidence for r in location_results]) / len(location_results)
                location_text = location_text.strip().upper()
                # 缓存成功识别的地点
                if location_text:
                    self._location_cache[window_id] = location_text

        return {
            "time": time_text,
            "location": location_text,
            "time_conf": round(time_conf, 3),
            "location_conf": round(location_conf, 3),
            "location_cached": used_cache
        }


if __name__ == "__main__":
    import cv2
    import numpy as np
    
    print("测试PaddleOCR...")
    ocr = OCRHelper()
    
    if ocr.ocr:
        # 创建测试图片
        img = np.ones((100, 400, 3), dtype=np.uint8) * 30
        cv2.putText(img, '19:05', (20, 60), cv2.FONT_HERSHEY_SIMPLEX, 1.2, (255,255,255), 2)
        cv2.putText(img, 'CHA2', (150, 60), cv2.FONT_HERSHEY_SIMPLEX, 1.0, (255,255,255), 2)
        
        result = ocr.recognize_region(img)
        print(f"识别结果: {len(result)}个")
        for r in result:
            print(f"  [{r.text}] conf={r.confidence:.2f}")
    else:
        print("OCR不可用")
