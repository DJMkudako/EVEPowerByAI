#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
EVE AI 定位追踪测试脚本
功能：截图 -> 使用模型定位UI元素 -> 返回精确坐标
"""

import base64
import json
import os
import requests
import time
import cv2
import numpy as np
from datetime import datetime

# 配置
LM_STUDIO_URL = "http://localhost:1234/v1/chat/completions"
MODEL_NAME = "qwen3-vl-2b-instruct"
WINDOW_TITLE = "MuMu"

# 截图保存路径
SCREENSHOT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "screenshots")
ANNOTATED_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "annotated")
os.makedirs(SCREENSHOT_DIR, exist_ok=True)
os.makedirs(ANNOTATED_DIR, exist_ok=True)


def capture_screen():
    """截图并转为 base64"""
    try:
        import sys
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        from utils.capture_helper import auto_capture, is_black_screen
        
        print("[截图] 正在捕获窗口...")
        img_cv, filepath = auto_capture(WINDOW_TITLE, SCREENSHOT_DIR)
        
        if img_cv is None:
            print("[错误] 截图失败")
            return None, None, None
        
        if is_black_screen(img_cv):
            print("[警告] 截图可能是黑屏")
        
        height, width = img_cv.shape[:2]
        print(f"[截图] 尺寸: {width}x{height}")
        
        # 压缩并转为 base64
        encode_param = [int(cv2.IMWRITE_JPEG_QUALITY), 85]
        _, buffer = cv2.imencode('.jpg', img_cv, encode_param)
        img_b64 = base64.b64encode(buffer).decode('utf-8')
        
        return img_b64, filepath, img_cv
        
    except Exception as e:
        print(f"[错误] 截图失败: {e}")
        import traceback
        traceback.print_exc()
        return None, None, None


def locate_element(image_b64, target_description, element_id="target"):
    """
    使用模型定位UI元素，返回坐标
    
    Args:
        image_b64: base64编码的图片
        target_description: 要定位的元素描述
        element_id: 元素标识符
    """
    
    system_prompt = f"""你是 EVE Online 游戏UI元素定位助手。

你的任务是：在提供的游戏截图中，找到用户描述的UI元素，并返回其精确的像素坐标。

## 坐标系统
- 坐标原点(0,0)在图片左上角
- x向右增加，y向下增加
- 返回的坐标必须是相对于截图的像素值

## 输出格式（严格JSON）
{{
  "found": true/false,
  "element": {{
    "id": "{element_id}",
    "description": "元素的简短描述",
    "bbox": {{
      "x": 左上角x坐标,
      "y": 左上角y坐标,
      "width": 宽度,
      "height": 高度
    }},
    "center": {{
      "x": 中心点x坐标,
      "y": 中心点y坐标
    }}
  }},
  "confidence": 0.0-1.0,
  "reasoning": "定位依据的简要说明"
}}

## 定位原则
1. bbox要精确包围目标元素，不要过大或过小
2. 对于文字区域，bbox要包含完整文字
3. 对于按钮，bbox要包含整个按钮区域
4. 如果找不到，found设为false，confidence设为0

只输出JSON，不要其他文字。"""

    payload = {
        "model": MODEL_NAME,
        "messages": [
            {"role": "system", "content": system_prompt},
            {
                "role": "user",
                "content": [
                    {"type": "image_url", "image_url": {"url": "data:image/jpeg;base64," + image_b64}},
                    {"type": "text", "text": f"请定位以下元素: {target_description}"}
                ]
            }
        ],
        "temperature": 0.1,
        "max_tokens": 512
    }
    
    try:
        print(f"[定位] 正在请求模型定位: {target_description}")
        start_time = time.time()
        
        response = requests.post(
            LM_STUDIO_URL,
            json=payload,
            timeout=30
        )
        
        elapsed = time.time() - start_time
        print(f"[定位] 耗时: {elapsed:.1f} 秒")
        
        if response.status_code == 200:
            result = response.json()
            content = result["choices"][0]["message"]["content"]
            return content
        else:
            print(f"[错误] API 返回状态码: {response.status_code}")
            return None
            
    except Exception as e:
        print(f"[错误] 请求失败: {e}")
        return None


def parse_location(result_text):
    """解析模型返回的定位结果"""
    try:
        # 提取JSON
        if "```json" in result_text:
            json_str = result_text.split("```json")[1].split("```")[0].strip()
        elif "```" in result_text:
            json_str = result_text.split("```")[1].split("```")[0].strip()
        else:
            start = result_text.find("{")
            end = result_text.rfind("}")
            if start != -1 and end != -1:
                json_str = result_text[start:end+1]
            else:
                json_str = result_text
        
        data = json.loads(json_str)
        return data
    except Exception as e:
        print(f"[警告] 解析失败: {e}")
        print(f"[原始内容] {result_text}")
        return None


def draw_bbox(image, bbox, label, color=(0, 255, 0)):
    """在图片上绘制bbox"""
    img_copy = image.copy()
    x, y, w, h = bbox["x"], bbox["y"], bbox["width"], bbox["height"]
    
    # 绘制矩形
    cv2.rectangle(img_copy, (x, y), (x + w, y + h), color, 2)
    
    # 绘制标签背景
    label_size = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.6, 2)[0]
    cv2.rectangle(img_copy, (x, y - label_size[1] - 10), 
                  (x + label_size[0], y), color, -1)
    
    # 绘制标签文字
    cv2.putText(img_copy, label, (x, y - 5), 
                cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
    
    # 绘制中心点
    center_x = x + w // 2
    center_y = y + h // 2
    cv2.circle(img_copy, (center_x, center_y), 5, (0, 0, 255), -1)
    
    return img_copy


def test_locate_single():
    """测试单个元素定位"""
    print("=" * 60)
    print("EVE AI 定位追踪测试 - 单元素")
    print("=" * 60)
    print()
    
    # 要定位的元素描述
    target = input("请输入要定位的元素描述 (如: '任务奖励金额', '接受按钮'): ").strip()
    if not target:
        target = "任务奖励金额显示区域"
    
    print()
    
    # 步骤 1: 截图
    print("[步骤 1] 截图...")
    image_b64, screenshot_path, img_cv = capture_screen()
    if not image_b64:
        print("[失败] 截图失败")
        return
    
    print()
    
    # 步骤 2: 定位
    print("[步骤 2] 模型定位...")
    result_text = locate_element(image_b64, target, "target_element")
    if not result_text:
        print("[失败] 定位失败")
        return
    
    print()
    print("=" * 60)
    print("模型返回:")
    print("=" * 60)
    print(result_text)
    print()
    
    # 步骤 3: 解析并可视化
    print("[步骤 3] 解析结果...")
    location_data = parse_location(result_text)
    
    if location_data and location_data.get("found"):
        element = location_data.get("element", {})
        bbox = element.get("bbox", {})
        center = element.get("center", {})
        confidence = location_data.get("confidence", 0)
        
        print()
        print("=" * 60)
        print("定位结果:")
        print("=" * 60)
        print(f"  元素: {element.get('description', 'N/A')}")
        print(f"  置信度: {confidence}")
        print(f"  BBox: x={bbox.get('x')}, y={bbox.get('y')}, "
              f"w={bbox.get('width')}, h={bbox.get('height')}")
        print(f"  中心点: ({center.get('x')}, {center.get('y')})")
        print(f"  说明: {location_data.get('reasoning', 'N/A')}")
        
        # 绘制标注图
        if bbox and img_cv is not None:
            annotated = draw_bbox(img_cv, bbox, f"{target} ({confidence:.2f})")
            
            # 保存标注图
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            annotated_path = os.path.join(ANNOTATED_DIR, f"located_{timestamp}.png")
            cv2.imwrite(annotated_path, annotated)
            
            print()
            print(f"  标注图已保存: {annotated_path}")
            
            # 显示图片（如果可能）
            try:
                cv2.imshow("Located Element", annotated)
                print("  按任意键关闭图片窗口...")
                cv2.waitKey(0)
                cv2.destroyAllWindows()
            except:
                pass
    else:
        print("[结果] 未找到目标元素")
    
    print()
    print("=" * 60)
    print("测试完成!")
    print("=" * 60)


def test_locate_multiple():
    """测试多个元素定位"""
    print("=" * 60)
    print("EVE AI 定位追踪测试 - 多元素")
    print("=" * 60)
    print()
    
    # 预定义的元素列表
    elements = [
        {"id": "reward", "desc": "任务奖励金额显示区域（ISK数字）"},
        {"id": "accept_btn", "desc": "接受任务按钮"},
        {"id": "close_btn", "desc": "关闭窗口按钮（X）"},
        {"id": "mission_title", "desc": "任务标题文字"},
    ]
    
    print("预定义元素列表:")
    for i, elem in enumerate(elements, 1):
        print(f"  {i}. {elem['desc']}")
    print()
    
    # 截图
    print("[步骤 1] 截图...")
    image_b64, screenshot_path, img_cv = capture_screen()
    if not image_b64:
        print("[失败] 截图失败")
        return
    
    print()
    
    # 逐个定位
    results = []
    annotated_img = img_cv.copy()
    colors = [(0, 255, 0), (255, 0, 0), (0, 0, 255), (255, 255, 0)]
    
    for i, elem in enumerate(elements):
        print(f"[步骤 {i+2}] 定位: {elem['desc']}...")
        result_text = locate_element(image_b64, elem['desc'], elem['id'])
        
        if result_text:
            location_data = parse_location(result_text)
            if location_data and location_data.get("found"):
                element = location_data.get("element", {})
                bbox = element.get("bbox", {})
                confidence = location_data.get("confidence", 0)
                
                results.append({
                    "id": elem['id'],
                    "desc": elem['desc'],
                    "bbox": bbox,
                    "confidence": confidence
                })
                
                # 绘制到标注图
                if bbox:
                    annotated_img = draw_bbox(
                        annotated_img, bbox, 
                        f"{elem['id']} ({confidence:.2f})",
                        colors[i % len(colors)]
                    )
                
                print(f"  ✓ 找到: {bbox}")
            else:
                print(f"  ✗ 未找到")
        
        time.sleep(0.5)  # 避免请求过快
    
    # 保存结果
    print()
    print("=" * 60)
    print("定位结果汇总:")
    print("=" * 60)
    for r in results:
        bbox = r['bbox']
        print(f"  {r['id']}: ({bbox.get('x')}, {bbox.get('y')}) "
              f"[{bbox.get('width')}x{bbox.get('height')}] "
              f"conf={r['confidence']:.2f}")
    
    # 保存标注图
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    annotated_path = os.path.join(ANNOTATED_DIR, f"multi_located_{timestamp}.png")
    cv2.imwrite(annotated_path, annotated_img)
    print()
    print(f"汇总图已保存: {annotated_path}")
    
    # 显示图片
    try:
        cv2.imshow("All Located Elements", annotated_img)
        print("按任意键关闭...")
        cv2.waitKey(0)
        cv2.destroyAllWindows()
    except:
        pass


def main():
    """主函数"""
    print()
    print("选择测试模式:")
    print("  1. 单元素定位测试")
    print("  2. 多元素定位测试")
    print()
    
    choice = input("请输入选项 (1/2): ").strip()
    
    if choice == "2":
        test_locate_multiple()
    else:
        test_locate_single()


if __name__ == "__main__":
    main()
