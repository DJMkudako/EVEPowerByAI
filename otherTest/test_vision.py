#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
最简单的 EVE AI 视觉测试脚本
功能：截图 -> 发送给 Qwen3-VL -> 获取分析结果
"""

import base64
import json
import os
import requests
import time
from datetime import datetime

# 配置
LM_STUDIO_URL = "http://localhost:1234/v1/chat/completions"
MODEL_NAME = "qwen3-vl-2b-instruct"
WINDOW_TITLE = "MuMu"  # 修改为你的窗口标题（部分匹配）

# 截图保存路径
SCREENSHOT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "screenshots")
os.makedirs(SCREENSHOT_DIR, exist_ok=True)


def capture_screen():
    """截图并转为 base64，同时保存到文件（支持后台截图）"""
    try:
        import sys
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        from utils.capture_helper import auto_capture, is_black_screen
        import cv2
        
        # 使用自动截图（尝试多种方法）
        print("[截图] 使用自动截图模式（支持后台/遮挡）...")
        img_cv, filepath = auto_capture(WINDOW_TITLE, SCREENSHOT_DIR)
        
        if img_cv is None:
            print("[错误] 所有截图方法都失败")
            return None, None
        
        # 检查是否为黑屏
        if is_black_screen(img_cv):
            print("[警告] 截图可能是黑屏（窗口可能被最小化或使用硬件加速）")
            print("[提示] 请确保窗口可见，或尝试安装 mss: pip install mss")
        
        # 获取图片尺寸
        height, width = img_cv.shape[:2]
        
        print("[截图] 已保存: {}".format(filepath))
        
        # 压缩并转为 base64（JPEG 格式，减小传输大小）
        encode_param = [int(cv2.IMWRITE_JPEG_QUALITY), 85]
        _, buffer = cv2.imencode('.jpg', img_cv, encode_param)
        img_b64 = base64.b64encode(buffer).decode('utf-8')
        
        print("[截图] 尺寸: {}x{}, 文件大小: {:.1f} KB, Base64大小: {:.1f} KB".format(
            width, height, 
            os.path.getsize(filepath) / 1024,
            len(img_b64) / 1024))
        
        return img_b64, filepath
        
    except Exception as e:
        print("[错误] 截图失败: {}".format(e))
        import traceback
        traceback.print_exc()
        return None, None


def analyze_with_model(image_b64):
    """发送给 Qwen3-VL 分析"""
    
    # 系统提示词 - 告诉模型如何分析 EVE 截图
    system_prompt = """你是 EVE Online 游戏助手。请分析游戏截图，识别当前画面中的关键元素。

请输出 JSON 格式：
{
  "scene": "场景描述（如：空间站、太空、战斗、采矿等）",
  "elements": [
    {"name": "元素名称", "description": "描述", "location": "大致位置"}
  ],
  "actions": ["可能的操作建议"],
  "urgency": "low/medium/high - 紧急程度"
}

只输出 JSON，不要其他文字。"""

    # 构建请求
    payload = {
        "model": MODEL_NAME,
        "messages": [
            {"role": "system", "content": system_prompt},
            {
                "role": "user",
                "content": [
                    {"type": "image_url", "image_url": {"url": "data:image/jpeg;base64," + image_b64}},
                    {"type": "text", "text": "请分析这张 EVE Online 游戏截图"}
                ]
            }
        ],
        "temperature": 0.3,
        "max_tokens": 512
    }
    
    try:
        print("[发送] 正在请求模型分析...")
        start_time = time.time()
        
        response = requests.post(
            LM_STUDIO_URL,
            json=payload,
            timeout=60
        )
        
        elapsed = time.time() - start_time
        print("[接收] 耗时: {:.1f} 秒".format(elapsed))
        
        if response.status_code == 200:
            result = response.json()
            content = result["choices"][0]["message"]["content"]
            return content
        else:
            print("[错误] API 返回状态码: {}".format(response.status_code))
            print(response.text)
            return None
            
    except requests.exceptions.Timeout:
        print("[错误] 请求超时（60秒）")
        return None
    except Exception as e:
        print("[错误] 请求失败: {}".format(e))
        return None


def parse_result(content):
    """解析模型返回的结果"""
    try:
        # 尝试直接解析 JSON
        data = json.loads(content)
        return data
    except json.JSONDecodeError:
        # 如果失败，尝试提取 JSON 部分
        try:
            # 查找 JSON 代码块
            if "```json" in content:
                json_str = content.split("```json")[1].split("```")[0].strip()
            elif "```" in content:
                json_str = content.split("```")[1].split("```")[0].strip()
            else:
                # 尝试直接提取花括号内容
                start = content.find("{")
                end = content.rfind("}")
                if start != -1 and end != -1:
                    json_str = content[start:end+1]
                else:
                    json_str = content
            
            data = json.loads(json_str)
            return data
        except Exception as e:
            print("[警告] 无法解析为 JSON，返回原始文本")
            return {"raw_text": content}


def main():
    """主函数"""
    print("=" * 60)
    print("EVE AI 视觉测试 - 截图分析")
    print("=" * 60)
    print()
    print("配置信息:")
    print("  模型: {}".format(MODEL_NAME))
    print("  API: {}".format(LM_STUDIO_URL))
    print("  窗口: {}".format(WINDOW_TITLE))
    print()
    
    # 步骤 1: 截图
    print("[步骤 1] 正在截图...")
    print("[信息] 截图保存目录: {}".format(SCREENSHOT_DIR))
    image_b64, screenshot_path = capture_screen()
    
    if not image_b64:
        print("\n[失败] 截图失败，退出")
        return 1
    
    print()
    
    # 步骤 2: 发送给模型
    print("[步骤 2] 发送给模型分析...")
    result = analyze_with_model(image_b64)
    
    if not result:
        print("\n[失败] 模型分析失败，退出")
        return 1
    
    print()
    
    # 步骤 3: 解析并显示结果
    print("[步骤 3] 解析结果...")
    print()
    print("=" * 60)
    print("模型返回的原始内容:")
    print("=" * 60)
    print(result)
    print()
    
    print("=" * 60)
    print("解析后的数据:")
    print("=" * 60)
    parsed = parse_result(result)
    
    if "raw_text" in parsed:
        print("[原始文本]")
        print(parsed["raw_text"])
    else:
        # 美化打印 JSON
        print(json.dumps(parsed, indent=2, ensure_ascii=False))
    
    print()
    print()
    print("=" * 60)
    print("截图文件保存位置:")
    print("  {}".format(screenshot_path))
    print()
    print("历史截图目录:")
    print("  {}".format(SCREENSHOT_DIR))
    print()
    print("测试完成!")
    print("=" * 60)
    
    return 0


if __name__ == "__main__":
    exit(main())
