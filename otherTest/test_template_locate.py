#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
模板匹配定位测试脚本
支持从截图创建模板、测试定位、批量验证
"""

import cv2
import numpy as np
import os
import sys
import json
from datetime import datetime

# 添加项目路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from utils.template_matcher import TemplateMatcher, VisualLocator, create_template_from_screenshot
from utils.capture_helper import auto_capture

# 目录配置
SCREENSHOT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "screenshots")
TEMPLATE_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "templates")
RESULT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "match_results")

os.makedirs(SCREENSHOT_DIR, exist_ok=True)
os.makedirs(TEMPLATE_DIR, exist_ok=True)
os.makedirs(RESULT_DIR, exist_ok=True)


def create_template_interactive():
    """交互式创建模板"""
    print("=" * 60)
    print("创建模板 - 交互模式")
    print("=" * 60)
    print()
    
    # 列出可用截图
    screenshots = [f for f in os.listdir(SCREENSHOT_DIR) if f.endswith(('.png', '.jpg'))]
    if not screenshots:
        print("[提示] screenshots/ 目录为空，先进行截图...")
        print()
        
        # 自动截图
        img, path = auto_capture("MuMu", SCREENSHOT_DIR)
        if img is None:
            print("[错误] 截图失败")
            return
        screenshots = [os.path.basename(path)]
        print(f"[截图] 已保存: {path}")
        print()
    
    print("可用截图:")
    for i, name in enumerate(screenshots, 1):
        print(f"  {i}. {name}")
    print()
    
    # 选择截图
    choice = input("选择截图编号 (或按Enter使用最新): ").strip()
    if choice.isdigit() and 1 <= int(choice) <= len(screenshots):
        screenshot_name = screenshots[int(choice) - 1]
    else:
        screenshot_name = screenshots[-1]
    
    screenshot_path = os.path.join(SCREENSHOT_DIR, screenshot_name)
    print(f"[选择] {screenshot_name}")
    print()
    
    # 读取图片
    img = cv2.imread(screenshot_path)
    if img is None:
        print("[错误] 无法读取图片")
        return
    
    # 显示图片并选择区域
    print("[操作] 请在图片上框选要创建模板的区域")
    print("       鼠标左键拖拽选择，按 'q' 退出，按 'r' 重新选择")
    print()
    
    roi = cv2.selectROI("Select Template Region", img, fromCenter=False, showCrosshair=True)
    cv2.destroyAllWindows()
    
    if roi[2] == 0 or roi[3] == 0:
        print("[取消] 未选择区域")
        return
    
    x, y, w, h = roi
    print(f"[区域] x={x}, y={y}, width={w}, height={h}")
    print()
    
    # 预览裁剪结果
    template_preview = img[y:y+h, x:x+w]
    cv2.imshow("Template Preview", template_preview)
    print("[预览] 检查模板效果，按任意键继续...")
    cv2.waitKey(0)
    cv2.destroyAllWindows()
    
    # 输入模板名称
    template_name = input("输入模板名称 (如: mission_reward): ").strip()
    if not template_name:
        template_name = f"template_{datetime.now().strftime('%m%d_%H%M%S')}"
    
    # 创建模板
    output_path = create_template_from_screenshot(
        screenshot_path, (x, y, w, h), template_name, TEMPLATE_DIR
    )
    
    if output_path:
        print()
        print("=" * 60)
        print("模板创建成功!")
        print(f"路径: {output_path}")
        print("=" * 60)


def test_locate_single():
    """测试单个模板定位"""
    print("=" * 60)
    print("单模板定位测试")
    print("=" * 60)
    print()
    
    # 初始化匹配器
    matcher = TemplateMatcher(TEMPLATE_DIR)
    
    if not matcher.templates:
        print("[错误] 没有可用模板，请先创建模板")
        return
    
    # 选择模板
    print("可用模板:")
    templates_list = list(matcher.templates.keys())
    for i, name in enumerate(templates_list, 1):
        info = matcher.templates[name]
        w, h = info["original_size"]
        print(f"  {i}. {name} ({w}x{h})")
    print()
    
    choice = input("选择模板编号: ").strip()
    if not choice.isdigit() or not (1 <= int(choice) <= len(templates_list)):
        print("[错误] 无效选择")
        return
    
    template_id = templates_list[int(choice) - 1]
    print(f"[选择] {template_id}")
    print()
    
    # 设置阈值
    threshold_input = input("设置匹配阈值 (0.0-1.0, 默认0.75): ").strip()
    threshold = float(threshold_input) if threshold_input else 0.75
    
    # 截图
    print()
    print("[步骤 1] 截图...")
    img, path = auto_capture("MuMu", SCREENSHOT_DIR)
    if img is None:
        print("[失败] 截图失败")
        return
    
    print(f"[截图] 已保存: {path}")
    print()
    
    # 匹配
    print("[步骤 2] 模板匹配...")
    result = matcher.match_multi_scale(img, template_id, threshold)
    
    print()
    print("=" * 60)
    print("匹配结果:")
    print("=" * 60)
    
    if result.found:
        print(f"  ✓ 找到目标!")
        print(f"  模板: {result.template_name}")
        print(f"  置信度: {result.confidence:.3f}")
        print(f"  匹配缩放: {result.scale:.2f}x")
        print(f"  BBox: x={result.bbox['x']}, y={result.bbox['y']}, "
              f"w={result.bbox['width']}, h={result.bbox['height']}")
        print(f"  中心点: ({result.center[0]}, {result.center[1]})")
        
        # 可视化
        locator = VisualLocator(TEMPLATE_DIR)
        annotated = locator.draw_result(img, result)
        
        # 保存结果
        timestamp = datetime.now().strftime("%m%d_%H%M%S")
        result_path = os.path.join(RESULT_DIR, f"match_{template_id}_{timestamp}.png")
        cv2.imwrite(result_path, annotated)
        print()
        print(f"  结果图: {result_path}")
        
        # 显示
        cv2.imshow("Match Result", annotated)
        print()
        print("按任意键关闭...")
        cv2.waitKey(0)
        cv2.destroyAllWindows()
    else:
        print(f"  ✗ 未找到目标 (阈值: {threshold})")
        print()
        print("[提示] 可能原因:")
        print("  1. 模板与当前UI不匹配")
        print("  2. 阈值设置过高，尝试降低")
        print("  3. 游戏窗口缩放比例差异太大")


def test_locate_all():
    """测试所有模板"""
    print("=" * 60)
    print("全模板定位测试")
    print("=" * 60)
    print()
    
    matcher = TemplateMatcher(TEMPLATE_DIR)
    
    if not matcher.templates:
        print("[错误] 没有可用模板")
        return
    
    # 截图
    print("[步骤 1] 截图...")
    img, path = auto_capture("MuMu", SCREENSHOT_DIR)
    if img is None:
        print("[失败] 截图失败")
        return
    
    print(f"[截图] 已保存: {path}")
    print()
    
    # 匹配所有
    print("[步骤 2] 匹配所有模板...")
    results = matcher.match_all(img, threshold=0.7)
    
    # 过滤找到的结果
    found_results = [r for r in results if r.found]
    
    print()
    print("=" * 60)
    print(f"匹配完成: 找到 {len(found_results)}/{len(results)} 个模板")
    print("=" * 60)
    
    # 绘制所有结果
    annotated = img.copy()
    colors = [
        (0, 255, 0),    # 绿
        (255, 0, 0),    # 蓝
        (0, 0, 255),    # 红
        (255, 255, 0),  # 青
        (255, 0, 255),  # 紫
        (0, 255, 255),  # 黄
    ]
    
    for i, result in enumerate(found_results):
        color = colors[i % len(colors)]
        bbox = result.bbox
        x, y = bbox["x"], bbox["y"]
        w, h = bbox["width"], bbox["height"]
        cx, cy = result.center
        
        # 绘制矩形
        cv2.rectangle(annotated, (x, y), (x + w, y + h), color, 2)
        
        # 绘制中心点
        cv2.circle(annotated, (cx, cy), 5, (0, 0, 255), -1)
        
        # 标签
        label = f"{result.template_name} ({result.confidence:.2f})"
        label_size = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.5, 2)[0]
        cv2.rectangle(annotated, (x, y - label_size[1] - 8),
                      (x + label_size[0], y), color, -1)
        cv2.putText(annotated, label, (x, y - 5),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 2)
        
        print(f"  ✓ {result.template_name}: conf={result.confidence:.3f}, "
              f"scale={result.scale:.2f}x, center=({cx}, {cy})")
    
    # 显示未找到的
    not_found = [r.template_name for r in results if not r.found]
    if not_found:
        print()
        print("  未找到:")
        for name in not_found:
            print(f"    - {name}")
    
    # 保存结果
    timestamp = datetime.now().strftime("%m%d_%H%M%S")
    result_path = os.path.join(RESULT_DIR, f"match_all_{timestamp}.png")
    cv2.imwrite(result_path, annotated)
    print()
    print(f"结果图: {result_path}")
    
    # 显示
    cv2.imshow("All Matches", annotated)
    print()
    print("按任意键关闭...")
    cv2.waitKey(0)
    cv2.destroyAllWindows()


def test_multi_instance():
    """测试多实例匹配（如多个相同按钮）"""
    print("=" * 60)
    print("多实例匹配测试")
    print("=" * 60)
    print()
    
    matcher = TemplateMatcher(TEMPLATE_DIR)
    
    if not matcher.templates:
        print("[错误] 没有可用模板")
        return
    
    # 选择模板
    templates_list = list(matcher.templates.keys())
    print("可用模板:")
    for i, name in enumerate(templates_list, 1):
        print(f"  {i}. {name}")
    print()
    
    choice = input("选择模板编号: ").strip()
    if not choice.isdigit():
        print("[错误] 无效选择")
        return
    
    template_id = templates_list[int(choice) - 1]
    
    # 截图
    print()
    print("[步骤 1] 截图...")
    img, path = auto_capture("MuMu", SCREENSHOT_DIR)
    if img is None:
        print("[失败] 截图失败")
        return
    
    print()
    print("[步骤 2] 搜索多个实例...")
    results = matcher.match_multiple_instances(img, template_id, 
                                                threshold=0.75, 
                                                max_results=10)
    
    print()
    print("=" * 60)
    print(f"找到 {len(results)} 个实例:")
    print("=" * 60)
    
    # 绘制结果
    annotated = img.copy()
    for i, result in enumerate(results):
        bbox = result.bbox
        x, y = bbox["x"], bbox["y"]
        w, h = bbox["width"], bbox["height"]
        cx, cy = result.center
        
        # 不同实例用不同颜色
        hue = int(180 * i / max(len(results), 1))
        color = tuple(map(int, cv2.cvtColor(
            np.uint8([[[hue, 255, 255]]]), cv2.COLOR_HSV2BGR)[0][0]))
        
        cv2.rectangle(annotated, (x, y), (x + w, y + h), color, 2)
        cv2.circle(annotated, (cx, cy), 5, (0, 0, 255), -1)
        
        label = f"#{i+1} ({result.confidence:.2f})"
        cv2.putText(annotated, label, (x, y - 5),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 2)
        
        print(f"  #{i+1}: center=({cx}, {cy}), conf={result.confidence:.3f}")
    
    # 保存
    timestamp = datetime.now().strftime("%m%d_%H%M%S")
    result_path = os.path.join(RESULT_DIR, f"multi_{template_id}_{timestamp}.png")
    cv2.imwrite(result_path, annotated)
    print()
    print(f"结果图: {result_path}")
    
    cv2.imshow("Multi Instance", annotated)
    cv2.waitKey(0)
    cv2.destroyAllWindows()


def list_templates():
    """列出所有模板"""
    print("=" * 60)
    print("模板列表")
    print("=" * 60)
    print()
    
    matcher = TemplateMatcher(TEMPLATE_DIR)
    
    if not matcher.templates:
        print("[提示] templates/ 目录为空")
        print()
        print("创建模板方法:")
        print("  1. 运行脚本选择 '创建模板'")
        print("  2. 手动将截图放入 templates/ 目录")
        return
    
    print(f"共 {len(matcher.templates)} 个模板:\n")
    
    for name, info in matcher.templates.items():
        w, h = info["original_size"]
        size_kb = os.path.getsize(info["path"]) / 1024
        print(f"  {name}")
        print(f"    尺寸: {w}x{h}")
        print(f"    大小: {size_kb:.1f} KB")
        print(f"    路径: {info['path']}")
        print()


def delete_template():
    """删除模板"""
    matcher = TemplateMatcher(TEMPLATE_DIR)
    
    if not matcher.templates:
        print("[提示] 没有可删除的模板")
        return
    
    templates_list = list(matcher.templates.keys())
    print("选择要删除的模板:")
    for i, name in enumerate(templates_list, 1):
        print(f"  {i}. {name}")
    print()
    
    choice = input("输入编号 (或all删除全部): ").strip()
    
    if choice.lower() == "all":
        confirm = input("确认删除所有模板? (yes/no): ").strip().lower()
        if confirm == "yes":
            for name in templates_list:
                path = matcher.templates[name]["path"]
                os.remove(path)
            print(f"[完成] 已删除 {len(templates_list)} 个模板")
    elif choice.isdigit() and 1 <= int(choice) <= len(templates_list):
        name = templates_list[int(choice) - 1]
        path = matcher.templates[name]["path"]
        os.remove(path)
        print(f"[完成] 已删除模板: {name}")
    else:
        print("[取消]")


def main():
    """主菜单"""
    while True:
        print()
        print("=" * 60)
        print("模板匹配定位测试系统")
        print("=" * 60)
        print()
        print("  1. 创建模板 (从截图选择区域)")
        print("  2. 单模板定位测试")
        print("  3. 全模板定位测试")
        print("  4. 多实例匹配测试")
        print("  5. 查看模板列表")
        print("  6. 删除模板")
        print("  0. 退出")
        print()
        
        choice = input("请选择: ").strip()
        print()
        
        if choice == "1":
            create_template_interactive()
        elif choice == "2":
            test_locate_single()
        elif choice == "3":
            test_locate_all()
        elif choice == "4":
            test_multi_instance()
        elif choice == "5":
            list_templates()
        elif choice == "6":
            delete_template()
        elif choice == "0":
            print("再见!")
            break
        else:
            print("[错误] 无效选择")


if __name__ == "__main__":
    main()
