#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
模板匹配定位系统 - 基于OpenCV的多尺度模板匹配
支持窗口缩放，通过多尺度搜索确保准确定位
"""

import cv2
import numpy as np
import os
import json
from typing import List, Dict, Tuple, Optional
from dataclasses import dataclass
from datetime import datetime


@dataclass
class MatchResult:
    """匹配结果"""
    found: bool
    bbox: Optional[Dict]  # {"x": int, "y": int, "width": int, "height": int}
    center: Optional[Tuple[int, int]]
    confidence: float
    scale: float  # 匹配时的缩放比例
    template_name: str


class TemplateMatcher:
    """多尺度模板匹配器"""
    
    def __init__(self, template_dir: str = "templates"):
        """
        Args:
            template_dir: 模板图片存放目录
        """
        self.template_dir = template_dir
        self.templates = {}  # 缓存加载的模板
        self.scales = np.linspace(0.5, 1.5, 21)  # 缩放范围 0.5x ~ 1.5x，步长0.05
        
        os.makedirs(template_dir, exist_ok=True)
        self._load_all_templates()
    
    def _load_all_templates(self):
        """预加载所有模板"""
        if not os.path.exists(self.template_dir):
            return
        
        for filename in os.listdir(self.template_dir):
            if filename.lower().endswith(('.png', '.jpg', '.jpeg')):
                template_id = os.path.splitext(filename)[0]
                filepath = os.path.join(self.template_dir, filename)
                self.load_template(template_id, filepath)
    
    def load_template(self, template_id: str, filepath: str) -> bool:
        """加载单个模板"""
        try:
            template = cv2.imread(filepath)
            if template is None:
                print(f"[错误] 无法加载模板: {filepath}")
                return False
            
            self.templates[template_id] = {
                "image": template,
                "path": filepath,
                "original_size": (template.shape[1], template.shape[0])
            }
            print(f"[模板] 已加载: {template_id} ({template.shape[1]}x{template.shape[0]})")
            return True
        except Exception as e:
            print(f"[错误] 加载模板失败 {filepath}: {e}")
            return False
    
    def match_single_scale(self, image: np.ndarray, template: np.ndarray, 
                           threshold: float = 0.8) -> Optional[Tuple[float, Tuple, Tuple]]:
        """
        单尺度模板匹配
        
        Returns:
            (confidence, (x, y), (w, h)) 或 None
        """
        # 获取模板尺寸
        h, w = template.shape[:2]
        ih, iw = image.shape[:2]
        
        # 如果模板比图片大，跳过
        if h > ih or w > iw:
            return None
        
        # 模板匹配
        result = cv2.matchTemplate(image, template, cv2.TM_CCOEFF_NORMED)
        min_val, max_val, min_loc, max_loc = cv2.minMaxLoc(result)
        
        if max_val >= threshold:
            return (max_val, max_loc, (w, h))
        return None
    
    def match_multi_scale(self, image: np.ndarray, template_id: str, 
                          threshold: float = 0.75) -> MatchResult:
        """
        多尺度模板匹配 - 自动适应不同缩放比例
        
        Args:
            image: 目标图片
            template_id: 模板ID
            threshold: 匹配阈值
            
        Returns:
            MatchResult
        """
        if template_id not in self.templates:
            return MatchResult(False, None, None, 0.0, 1.0, template_id)
        
        template_info = self.templates[template_id]
        template = template_info["image"]
        
        best_match = None
        best_confidence = 0
        best_scale = 1.0
        
        # 遍历所有缩放比例
        for scale in self.scales:
            # 缩放模板
            scaled_w = int(template.shape[1] * scale)
            scaled_h = int(template.shape[0] * scale)
            
            # 跳过过大或过小的
            if scaled_w < 20 or scaled_h < 20:
                continue
            if scaled_w > image.shape[1] or scaled_h > image.shape[0]:
                continue
            
            # 缩放模板
            scaled_template = cv2.resize(template, (scaled_w, scaled_h), 
                                         interpolation=cv2.INTER_AREA)
            
            # 匹配
            match = self.match_single_scale(image, scaled_template, threshold)
            
            if match and match[0] > best_confidence:
                best_confidence = match[0]
                best_match = match
                best_scale = scale
        
        if best_match:
            confidence, (x, y), (w, h) = best_match
            center_x = x + w // 2
            center_y = y + h // 2
            
            return MatchResult(
                found=True,
                bbox={"x": x, "y": y, "width": w, "height": h},
                center=(center_x, center_y),
                confidence=confidence,
                scale=best_scale,
                template_name=template_id
            )
        
        return MatchResult(False, None, None, 0.0, 1.0, template_id)
    
    def match_all(self, image: np.ndarray, threshold: float = 0.75) -> List[MatchResult]:
        """匹配所有模板"""
        results = []
        for template_id in self.templates:
            result = self.match_multi_scale(image, template_id, threshold)
            results.append(result)
        return results
    
    def match_multiple_instances(self, image: np.ndarray, template_id: str,
                                  threshold: float = 0.75, 
                                  max_results: int = 10) -> List[MatchResult]:
        """
        在图中找到多个匹配实例（如多个相同的按钮）
        """
        if template_id not in self.templates:
            return []
        
        template = self.templates[template_id]["image"]
        results = []
        
        # 对每个尺度进行匹配
        for scale in self.scales:
            scaled_w = int(template.shape[1] * scale)
            scaled_h = int(template.shape[0] * scale)
            
            if scaled_w < 20 or scaled_h < 20:
                continue
            if scaled_w > image.shape[1] or scaled_h > image.shape[0]:
                continue
            
            scaled_template = cv2.resize(template, (scaled_w, scaled_h))
            
            # 获取匹配结果矩阵
            match_result = cv2.matchTemplate(image, scaled_template, cv2.TM_CCOEFF_NORMED)
            
            # 找到所有超过阈值的点
            locations = np.where(match_result >= threshold)
            
            for pt in zip(*locations[::-1]):  # 转换为(x,y)
                x, y = pt
                confidence = match_result[y, x]
                
                # 检查是否与已有结果重叠（NMS简单版）
                is_overlapping = False
                for existing in results:
                    if existing.bbox:
                        ex, ey = existing.bbox["x"], existing.bbox["y"]
                        ew, eh = existing.bbox["width"], existing.bbox["height"]
                        # 计算重叠
                        overlap_x = abs(x - ex) < max(scaled_w, ew) * 0.5
                        overlap_y = abs(y - ey) < max(scaled_h, eh) * 0.5
                        if overlap_x and overlap_y:
                            is_overlapping = True
                            # 保留置信度更高的
                            if confidence > existing.confidence:
                                existing.bbox = {"x": x, "y": y, "width": scaled_w, "height": scaled_h}
                                existing.center = (x + scaled_w // 2, y + scaled_h // 2)
                                existing.confidence = confidence
                                existing.scale = scale
                            break
                
                if not is_overlapping and len(results) < max_results:
                    results.append(MatchResult(
                        found=True,
                        bbox={"x": x, "y": y, "width": scaled_w, "height": scaled_h},
                        center=(x + scaled_w // 2, y + scaled_h // 2),
                        confidence=float(confidence),
                        scale=scale,
                        template_name=template_id
                    ))
        
        # 按置信度排序
        results.sort(key=lambda x: x.confidence, reverse=True)
        return results[:max_results]


class VisualLocator:
    """可视化定位器 - 整合截图和模板匹配"""
    
    def __init__(self, template_dir: str = "templates"):
        self.matcher = TemplateMatcher(template_dir)
        self.last_screenshot = None
        
    def capture_and_locate(self, window_title: str = "MuMu", 
                           template_id: str = None,
                           threshold: float = 0.75) -> Tuple[Optional[np.ndarray], Optional[MatchResult]]:
        """
        截图并定位
        
        Returns:
            (截图图片, 匹配结果)
        """
        try:
            import sys
            sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
            from utils.capture_helper import auto_capture
            
            # 截图
            img, filepath = auto_capture(window_title)
            if img is None:
                return None, None
            
            self.last_screenshot = img
            
            # 定位
            if template_id:
                result = self.matcher.match_multi_scale(img, template_id, threshold)
                return img, result
            else:
                return img, None
                
        except Exception as e:
            print(f"[错误] 截图定位失败: {e}")
            return None, None
    
    def draw_result(self, image: np.ndarray, result: MatchResult, 
                    save_path: str = None) -> np.ndarray:
        """绘制匹配结果"""
        if not result.found or result.bbox is None:
            return image
        
        img_copy = image.copy()
        bbox = result.bbox
        x, y = bbox["x"], bbox["y"]
        w, h = bbox["width"], bbox["height"]
        cx, cy = result.center
        
        # 绘制矩形
        color = (0, 255, 0) if result.confidence > 0.85 else (0, 165, 255)
        cv2.rectangle(img_copy, (x, y), (x + w, y + h), color, 2)
        
        # 绘制中心点
        cv2.circle(img_copy, (cx, cy), 5, (0, 0, 255), -1)
        cv2.circle(img_copy, (cx, cy), 7, (255, 255, 255), 2)
        
        # 绘制标签
        label = f"{result.template_name} ({result.confidence:.2f})"
        label_size = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.6, 2)[0]
        
        # 标签背景
        cv2.rectangle(img_copy, 
                      (x, y - label_size[1] - 10),
                      (x + label_size[0], y),
                      color, -1)
        
        # 标签文字
        cv2.putText(img_copy, label, (x, y - 5),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
        
        # 绘制坐标信息
        info_text = f"({cx}, {cy}) scale:{result.scale:.2f}"
        cv2.putText(img_copy, info_text, (x, y + h + 20),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.5, (200, 200, 200), 1)
        
        if save_path:
            cv2.imwrite(save_path, img_copy)
        
        return img_copy


def create_template_from_screenshot(screenshot_path: str, bbox: Tuple[int, int, int, int],
                                    template_name: str, output_dir: str = "templates"):
    """
    从截图创建模板
    
    Args:
        screenshot_path: 截图路径
        bbox: (x, y, width, height) 区域
        template_name: 模板名称
        output_dir: 输出目录
    """
    os.makedirs(output_dir, exist_ok=True)
    
    # 读取截图
    img = cv2.imread(screenshot_path)
    if img is None:
        print(f"[错误] 无法读取截图: {screenshot_path}")
        return None
    
    # 裁剪
    x, y, w, h = bbox
    template = img[y:y+h, x:x+w]
    
    # 保存
    output_path = os.path.join(output_dir, f"{template_name}.png")
    cv2.imwrite(output_path, template)
    
    print(f"[模板] 已创建: {output_path} ({w}x{h})")
    return output_path


# 预定义的UI元素模板配置
UI_ELEMENT_TEMPLATES = {
    "mission_reward": {
        "description": "任务奖励金额区域",
        "category": "mission",
        "roi_hint": {"x": 1000, "y": 300, "width": 500, "height": 200}
    },
    "mission_accept_btn": {
        "description": "接受任务按钮",
        "category": "mission",
        "roi_hint": {"x": 900, "y": 500, "width": 300, "height": 150}
    },
    "health_bar": {
        "description": "血量条",
        "category": "combat",
        "roi_hint": {"x": 0, "y": 0, "width": 400, "height": 150}
    },
    "shield_bar": {
        "description": "护盾条",
        "category": "combat",
        "roi_hint": {"x": 0, "y": 50, "width": 400, "height": 100}
    },
    "warp_button": {
        "description": "跃迁按钮",
        "category": "navigation",
        "roi_hint": {"x": 600, "y": 800, "width": 400, "height": 200}
    },
    "local_chat": {
        "description": "本地聊天窗口",
        "category": "chat",
        "roi_hint": {"x": 0, "y": 100, "width": 400, "height": 600}
    }
}


if __name__ == "__main__":
    # 测试
    print("=" * 60)
    print("模板匹配系统测试")
    print("=" * 60)
    print()
    
    matcher = TemplateMatcher()
    print(f"已加载 {len(matcher.templates)} 个模板")
    print()
    
    # 列出所有模板
    if matcher.templates:
        print("可用模板:")
        for tid, info in matcher.templates.items():
            w, h = info["original_size"]
            print(f"  - {tid}: {w}x{h}")
    else:
        print("templates/ 目录为空，请先创建模板")
        print()
        print("创建模板方法:")
        print("1. 先截图保存到 screenshots/")
        print("2. 使用 create_template_from_screenshot() 裁剪目标区域")
