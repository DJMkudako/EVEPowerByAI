#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
简化版模板定位 - 手动放置模板，自动匹配
用法: python locate.py <模板名称>
"""

import cv2
import numpy as np
import os
import sys

# 配置
TEMPLATE_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "templates")
SCREENSHOT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "screenshots")
os.makedirs(TEMPLATE_DIR, exist_ok=True)
os.makedirs(SCREENSHOT_DIR, exist_ok=True)

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from utils.capture_helper import auto_capture


def match_template(image, template_path, threshold=0.75):
    """多尺度模板匹配"""
    template = cv2.imread(template_path)
    if template is None:
        print(f"[错误] 无法读取模板: {template_path}")
        return None
    
    best_confidence = 0
    best_result = None
    best_scale = 1.0
    
    # 多尺度搜索 0.5x ~ 1.5x
    for scale in np.linspace(0.5, 1.5, 21):
        scaled_w = int(template.shape[1] * scale)
        scaled_h = int(template.shape[0] * scale)
        
        if scaled_w < 20 or scaled_h < 20:
            continue
        if scaled_w > image.shape[1] or scaled_h > image.shape[0]:
            continue
        
        scaled_template = cv2.resize(template, (scaled_w, scaled_h))
        result = cv2.matchTemplate(image, scaled_template, cv2.TM_CCOEFF_NORMED)
        _, max_val, _, max_loc = cv2.minMaxLoc(result)
        
        if max_val > best_confidence:
            best_confidence = max_val
            best_result = (max_loc[0], max_loc[1], scaled_w, scaled_h)
            best_scale = scale
    
    if best_confidence >= threshold:
        x, y, w, h = best_result
        return {
            "found": True,
            "x": x, "y": y, "width": w, "height": h,
            "center_x": x + w // 2,
            "center_y": y + h // 2,
            "confidence": best_confidence,
            "scale": best_scale
        }
    return {"found": False, "confidence": best_confidence}


def draw_result(image, result, template_name):
    """绘制结果"""
    if not result["found"]:
        return image
    
    img = image.copy()
    x, y = result["x"], result["y"]
    w, h = result["width"], result["height"]
    cx, cy = result["center_x"], result["center_y"]
    conf = result["confidence"]
    
    # 颜色根据置信度
    color = (0, 255, 0) if conf > 0.85 else (0, 165, 255)
    
    # 绘制矩形和中心点
    cv2.rectangle(img, (x, y), (x + w, y + h), color, 2)
    cv2.circle(img, (cx, cy), 5, (0, 0, 255), -1)
    cv2.circle(img, (cx, cy), 7, (255, 255, 255), 2)
    
    # 标签
    label = f"{template_name} ({conf:.2f})"
    cv2.putText(img, label, (x, y - 10),
                cv2.FONT_HERSHEY_SIMPLEX, 0.6, color, 2)
    
    # 坐标信息
    info = f"({cx}, {cy}) scale:{result['scale']:.2f}x"
    cv2.putText(img, info, (x, y + h + 20),
                cv2.FONT_HERSHEY_SIMPLEX, 0.5, (200, 200, 200), 1)
    
    return img


def locate(template_name, threshold=0.75, show=True):
    """
    定位模板
    
    Args:
        template_name: 模板文件名(不含扩展名)
        threshold: 匹配阈值
        show: 是否显示结果图
    
    Returns:
        匹配结果字典
    """
    # 查找模板文件
    template_path = None
    for ext in ['.png', '.jpg', '.jpeg']:
        path = os.path.join(TEMPLATE_DIR, template_name + ext)
        if os.path.exists(path):
            template_path = path
            break
    
    if not template_path:
        print(f"[错误] 找不到模板: {template_name}")
        print(f"[提示] 请确保 templates/{template_name}.png 存在")
        return None
    
    # 截图
    print(f"[截图] 捕获窗口...")
    img, _ = auto_capture("MuMu", SCREENSHOT_DIR)
    if img is None:
        print("[错误] 截图失败")
        return None
    
    # 匹配
    print(f"[匹配] 查找模板: {template_name}")
    result = match_template(img, template_path, threshold)
    
    if result and result["found"]:
        print(f"[成功] 找到目标!")
        print(f"  坐标: ({result['center_x']}, {result['center_y']})")
        print(f"  区域: x={result['x']}, y={result['y']}, "
              f"w={result['width']}, h={result['height']}")
        print(f"  置信度: {result['confidence']:.3f}")
        print(f"  缩放: {result['scale']:.2f}x")
        
        if show:
            annotated = draw_result(img, result, template_name)
            # 保存结果图
            result_path = os.path.join(SCREENSHOT_DIR, f"match_{template_name}_{__import__('datetime').datetime.now().strftime('%m%d_%H%M%S')}.png")
            cv2.imwrite(result_path, annotated)
            print(f"[保存] 结果图: {result_path}")
        
        return result
    else:
        conf = result["confidence"] if result else 0
        print(f"[失败] 未找到目标 (最佳匹配: {conf:.3f})")
        return result


def locate_all(threshold=0.75):
    """匹配所有模板"""
    # 获取所有模板
    templates = []
    for f in os.listdir(TEMPLATE_DIR):
        if f.lower().endswith(('.png', '.jpg', '.jpeg')):
            templates.append(os.path.splitext(f)[0])
    
    if not templates:
        print("[错误] templates/ 目录为空")
        return []
    
    # 截图
    print(f"[截图] 捕获窗口...")
    img, _ = auto_capture("MuMu", SCREENSHOT_DIR)
    if img is None:
        return []
    
    # 匹配所有
    print(f"[匹配] 搜索 {len(templates)} 个模板...")
    results = []
    annotated = img.copy()
    colors = [(0, 255, 0), (255, 0, 0), (0, 0, 255), (255, 255, 0), (255, 0, 255)]
    
    for i, name in enumerate(templates):
        for ext in ['.png', '.jpg', '.jpeg']:
            path = os.path.join(TEMPLATE_DIR, name + ext)
            if os.path.exists(path):
                result = match_template(img, path, threshold)
                if result and result["found"]:
                    results.append({"name": name, **result})
                    
                    # 绘制
                    color = colors[i % len(colors)]
                    x, y = result["x"], result["y"]
                    w, h = result["width"], result["height"]
                    cv2.rectangle(annotated, (x, y), (x+w, y+h), color, 2)
                    cv2.circle(annotated, (result["center_x"], result["center_y"]), 
                              5, (0, 0, 255), -1)
                    label = f"{name} ({result['confidence']:.2f})"
                    cv2.putText(annotated, label, (x, y-5),
                               cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 2)
                break
    
    print(f"[完成] 找到 {len(results)}/{len(templates)} 个")
    for r in results:
        print(f"  - {r['name']}: ({r['center_x']}, {r['center_y']}) "
              f"conf={r['confidence']:.2f}")
    
    # 保存结果图
    result_path = os.path.join(SCREENSHOT_DIR, f"match_all_{__import__('datetime').datetime.now().strftime('%m%d_%H%M%S')}.png")
    cv2.imwrite(result_path, annotated)
    print(f"[保存] 结果图: {result_path}")
    
    return results


def main():
    import argparse
    parser = argparse.ArgumentParser(description='模板定位工具')
    parser.add_argument('template', nargs='?', help='模板名称')
    parser.add_argument('-t', '--threshold', type=float, default=0.75, 
                       help='匹配阈值 (默认0.75)')
    parser.add_argument('-a', '--all', action='store_true',
                       help='匹配所有模板')
    parser.add_argument('--no-show', action='store_true',
                       help='不显示结果图')
    args = parser.parse_args()
    
    if args.all:
        locate_all(args.threshold)
    elif args.template:
        locate(args.template, args.threshold, not args.no_show)
    else:
        # 交互模式
        print("=" * 50)
        print("模板定位工具")
        print("=" * 50)
        print()
        
        # 列出可用模板
        templates = []
        if os.path.exists(TEMPLATE_DIR):
            for f in os.listdir(TEMPLATE_DIR):
                if f.lower().endswith(('.png', '.jpg', '.jpeg')):
                    templates.append(os.path.splitext(f)[0])
        
        if templates:
            print(f"可用模板 ({len(templates)}个):")
            for name in templates:
                print(f"  - {name}")
        else:
            print("[提示] templates/ 目录为空")
            print("      请将模板图片放入此目录")
        print()
        
        name = input("输入模板名称: ").strip()
        if name:
            locate(name)


if __name__ == "__main__":
    main()
