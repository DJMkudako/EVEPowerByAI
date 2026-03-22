#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
高精度模板匹配系统
- 支持每个模板单独设置精度
- 针对数字变化场景优化（如0变1变2）
- 多尺度 + 多方法融合匹配
"""

import cv2
import numpy as np
import os
import json
from typing import List, Dict, Tuple, Optional
from dataclasses import dataclass, field
from datetime import datetime


@dataclass
class TemplateConfig:
    """模板配置"""
    name: str
    path: str
    threshold: float = 0.85  # 默认高精度
    scales: List[float] = field(default_factory=lambda: [0.8, 0.9, 1.0, 1.1, 1.2])  # 更精细的缩放
    match_method: str = "multi"  # single/multi/adaptive
    is_number: bool = False  # 是否是数字类模板（会变化）
    number_tolerance: float = 0.15  # 数字变化容忍度
    use_mask: bool = False  # 是否使用掩码（忽略变化区域）


@dataclass
class MatchResult:
    """匹配结果"""
    found: bool
    template_name: str
    bbox: Optional[Dict] = None
    center: Optional[Tuple[int, int]] = None
    confidence: float = 0.0
    scale: float = 1.0
    method: str = ""
    debug_info: Dict = field(default_factory=dict)


class AdvancedTemplateMatcher:
    """高精度模板匹配器"""
    
    def __init__(self, template_dir: str = "templates", config_file: str = None):
        self.template_dir = template_dir
        self.config_file = config_file or os.path.join(template_dir, "config.json")
        self.templates: Dict[str, TemplateConfig] = {}
        self.template_images: Dict[str, np.ndarray] = {}
        
        os.makedirs(template_dir, exist_ok=True)
        self._load_templates()
        self._load_config()
    
    def _load_templates(self):
        """加载所有模板图片"""
        if not os.path.exists(self.template_dir):
            return
        
        for filename in sorted(os.listdir(self.template_dir)):
            if filename.lower().endswith(('.png', '.jpg', '.jpeg')):
                name = os.path.splitext(filename)[0]
                path = os.path.join(self.template_dir, filename)
                
                img = cv2.imread(path)
                if img is not None:
                    self.template_images[name] = img
                    self.templates[name] = TemplateConfig(
                        name=name,
                        path=path,
                        threshold=0.85  # 默认高精度
                    )
                    print(f"[模板] 已加载: {name} ({img.shape[1]}x{img.shape[0]})")
    
    def _load_config(self):
        """加载模板配置"""
        if not os.path.exists(self.config_file):
            return
        
        try:
            with open(self.config_file, 'r', encoding='utf-8') as f:
                config = json.load(f)
            
            for name, cfg in config.get("templates", {}).items():
                if name in self.templates:
                    self.templates[name].threshold = cfg.get("threshold", 0.85)
                    self.templates[name].scales = cfg.get("scales", [0.8, 0.9, 1.0, 1.1, 1.2])
                    self.templates[name].match_method = cfg.get("method", "multi")
                    self.templates[name].is_number = cfg.get("is_number", False)
                    self.templates[name].number_tolerance = cfg.get("number_tolerance", 0.15)
                    self.templates[name].use_mask = cfg.get("use_mask", False)
                    print(f"[配置] {name}: threshold={self.templates[name].threshold}, "
                          f"is_number={self.templates[name].is_number}")
        except Exception as e:
            print(f"[警告] 加载配置失败: {e}")
    
    def save_config(self):
        """保存模板配置"""
        config = {"templates": {}}
        for name, cfg in self.templates.items():
            config["templates"][name] = {
                "threshold": cfg.threshold,
                "scales": cfg.scales,
                "method": cfg.match_method,
                "is_number": cfg.is_number,
                "number_tolerance": cfg.number_tolerance,
                "use_mask": cfg.use_mask
            }
        
        with open(self.config_file, 'w', encoding='utf-8') as f:
            json.dump(config, f, indent=2, ensure_ascii=False)
        print(f"[配置] 已保存到: {self.config_file}")
    
    def set_template_config(self, name: str, **kwargs):
        """设置模板配置"""
        if name not in self.templates:
            print(f"[错误] 模板不存在: {name}")
            return
        
        cfg = self.templates[name]
        for key, value in kwargs.items():
            if hasattr(cfg, key):
                setattr(cfg, key, value)
        
        print(f"[配置] {name}: {kwargs}")
    
    def match_single_scale(self, image: np.ndarray, template: np.ndarray,
                           method: int = cv2.TM_CCOEFF_NORMED) -> Tuple[float, Tuple[int, int]]:
        """单尺度匹配"""
        result = cv2.matchTemplate(image, template, method)
        _, max_val, _, max_loc = cv2.minMaxLoc(result)
        return max_val, max_loc
    
    def match_with_mask(self, image: np.ndarray, template: np.ndarray,
                        mask: np.ndarray = None) -> Tuple[float, Tuple[int, int]]:
        """使用掩码的匹配（忽略变化区域）"""
        if mask is not None:
            result = cv2.matchTemplate(image, template, cv2.TM_CCORR_NORMED, mask=mask)
        else:
            result = cv2.matchTemplate(image, template, cv2.TM_CCOEFF_NORMED)
        
        _, max_val, _, max_loc = cv2.minMaxLoc(result)
        return max_val, max_loc
    
    def match_number_template(self, image: np.ndarray, template: np.ndarray,
                              scales: List[float], tolerance: float = 0.15) -> MatchResult:
        """
        针对数字变化的特殊匹配
        数字会变化（如0变1变2），但背景/位置不变
        """
        h, w = template.shape[:2]
        ih, iw = image.shape[:2]
        
        best_confidence = 0
        best_result = None
        best_scale = 1.0
        all_scores = []
        
        for scale in scales:
            scaled_w = int(w * scale)
            scaled_h = int(h * scale)
            
            if scaled_w < 20 or scaled_h < 20:
                continue
            if scaled_w > iw or scaled_h > ih:
                continue
            
            # 缩放模板
            scaled_template = cv2.resize(template, (scaled_w, scaled_h), 
                                         interpolation=cv2.INTER_AREA)
            
            # 方法1: 标准匹配
            conf1, loc1 = self.match_single_scale(image, scaled_template)
            
            # 方法2: 边缘匹配（对数字变化更鲁棒）
            template_edges = cv2.Canny(scaled_template, 50, 150)
            image_edges = cv2.Canny(image, 50, 150)
            
            if template_edges.sum() > 0:  # 确保有边缘
                conf2, loc2 = self.match_single_scale(image_edges, template_edges)
            else:
                conf2 = 0
            
            # 方法3: 结构相似性（忽略细节变化）
            conf3 = self._structural_similarity(image, scaled_template, loc1)
            
            # 综合评分（加权平均）
            combined_conf = conf1 * 0.5 + conf2 * 0.3 + conf3 * 0.2
            
            all_scores.append({
                "scale": scale,
                "standard": conf1,
                "edge": conf2,
                "structural": conf3,
                "combined": combined_conf,
                "location": loc1
            })
            
            if combined_conf > best_confidence:
                best_confidence = combined_conf
                best_result = (loc1[0], loc1[1], scaled_w, scaled_h)
                best_scale = scale
        
        # 数字模板：降低阈值要求，但要求位置稳定
        if best_confidence > 0.6:  # 数字类阈值较低
            # 检查位置稳定性（多个尺度的匹配位置应该接近）
            top_scores = sorted(all_scores, key=lambda x: x["combined"], reverse=True)[:3]
            if len(top_scores) >= 2:
                positions = [(s["location"][0], s["location"][1]) for s in top_scores]
                # 计算位置方差
                x_var = np.var([p[0] for p in positions])
                y_var = np.var([p[1] for p in positions])
                
                # 位置稳定才认为是可靠的
                if x_var < 100 and y_var < 100:  # 位置变化小于10像素
                    x, y, bw, bh = best_result
                    return MatchResult(
                        found=True,
                        template_name="",
                        bbox={"x": x, "y": y, "width": bw, "height": bh},
                        center=(x + bw // 2, y + bh // 2),
                        confidence=best_confidence,
                        scale=best_scale,
                        method="number_adaptive",
                        debug_info={"all_scores": all_scores[:5]}
                    )
        
        return MatchResult(found=False, template_name="", confidence=best_confidence)
    
    def _structural_similarity(self, image: np.ndarray, template: np.ndarray,
                               location: Tuple[int, int]) -> float:
        """计算结构相似性（简化版）"""
        x, y = location
        h, w = template.shape[:2]
        
        if y + h > image.shape[0] or x + w > image.shape[1]:
            return 0.0
        
        roi = image[y:y+h, x:x+w]
        
        # 转换为灰度
        if len(template.shape) == 3:
            template_gray = cv2.cvtColor(template, cv2.COLOR_BGR2GRAY)
            roi_gray = cv2.cvtColor(roi, cv2.COLOR_BGR2GRAY)
        else:
            template_gray = template
            roi_gray = roi
        
        # 归一化互相关
        template_norm = (template_gray - np.mean(template_gray)) / (np.std(template_gray) + 1e-7)
        roi_norm = (roi_gray - np.mean(roi_gray)) / (np.std(roi_gray) + 1e-7)
        
        similarity = np.mean(template_norm * roi_norm)
        return max(0, similarity)
    
    def match(self, image: np.ndarray, template_name: str) -> MatchResult:
        """
        高精度匹配
        
        Args:
            image: 目标图片
            template_name: 模板名称
        
        Returns:
            MatchResult
        """
        if template_name not in self.templates:
            return MatchResult(found=False, template_name=template_name)
        
        if template_name not in self.template_images:
            return MatchResult(found=False, template_name=template_name)
        
        cfg = self.templates[template_name]
        template = self.template_images[template_name]
        
        # 根据模板类型选择匹配方法
        if cfg.is_number:
            # 数字类模板使用特殊匹配
            result = self.match_number_template(
                image, template, cfg.scales, cfg.number_tolerance
            )
            result.template_name = template_name
            # 数字类使用较低阈值
            result.found = result.confidence >= max(0.65, cfg.threshold - 0.2)
        else:
            # 普通模板使用标准多尺度匹配
            result = self._standard_multi_scale_match(
                image, template, template_name, cfg.scales, cfg.threshold
            )
        
        return result
    
    def _standard_multi_scale_match(self, image: np.ndarray, template: np.ndarray,
                                    name: str, scales: List[float], 
                                    threshold: float) -> MatchResult:
        """标准多尺度匹配"""
        h, w = template.shape[:2]
        ih, iw = image.shape[:2]
        
        best_confidence = 0
        best_result = None
        best_scale = 1.0
        
        for scale in scales:
            scaled_w = int(w * scale)
            scaled_h = int(h * scale)
            
            if scaled_w < 20 or scaled_h < 20:
                continue
            if scaled_w > iw or scaled_h > ih:
                continue
            
            scaled_template = cv2.resize(template, (scaled_w, scaled_h),
                                         interpolation=cv2.INTER_AREA)
            
            confidence, (x, y) = self.match_single_scale(image, scaled_template)
            
            if confidence > best_confidence:
                best_confidence = confidence
                best_result = (x, y, scaled_w, scaled_h)
                best_scale = scale
        
        if best_confidence >= threshold and best_result:
            x, y, bw, bh = best_result
            return MatchResult(
                found=True,
                template_name=name,
                bbox={"x": x, "y": y, "width": bw, "height": bh},
                center=(x + bw // 2, y + bh // 2),
                confidence=best_confidence,
                scale=best_scale,
                method="standard_multi_scale"
            )
        
        return MatchResult(
            found=False,
            template_name=name,
            confidence=best_confidence
        )
    
    def match_all(self, image: np.ndarray) -> List[MatchResult]:
        """匹配所有模板"""
        results = []
        for name in self.templates:
            result = self.match(image, name)
            results.append(result)
        return results
    
    def create_default_config(self):
        """创建默认配置文件"""
        config = {
            "templates": {}
        }
        
        for name in self.templates:
            # 根据名称自动判断是否是数字类
            is_number = any(kw in name.lower() for kw in 
                          ["number", "digit", "count", "amount", "isk", "hp", "shield"])
            
            config["templates"][name] = {
                "threshold": 0.88 if not is_number else 0.75,  # 数字类阈值较低
                "scales": [0.85, 0.9, 0.95, 1.0, 1.05, 1.1, 1.15],  # 更精细
                "method": "adaptive",
                "is_number": is_number,
                "number_tolerance": 0.15,
                "use_mask": False
            }
        
        with open(self.config_file, 'w', encoding='utf-8') as f:
            json.dump(config, f, indent=2, ensure_ascii=False)
        
        print(f"[配置] 已创建默认配置: {self.config_file}")
        return config


if __name__ == "__main__":
    # 测试
    matcher = AdvancedTemplateMatcher()
    
    if not matcher.templates:
        print("[提示] templates/ 目录为空")
    else:
        print(f"\n已加载 {len(matcher.templates)} 个模板")
        print("\n创建默认配置...")
        matcher.create_default_config()
