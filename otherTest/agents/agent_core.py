import argparse
import time
import json
import requests
import base64
import pyautogui
import cv2
from state_machine import EVEAgentState
from keyframe_detector import *
from utils.screenshot import capture_window_by_title

# 全局配置
LM_URL = "http://localhost:1234/v1/chat/completions"
MODEL_NAME = "Qwen3-VL-2B-Instruct"

def load_ui_knowledge():
    with open("config/ui_knowledge.json", "r", encoding="utf-8") as f:
        return json.load(f)

def build_system_prompt(knowledge):
    ui_list = "\n".join([
        f"- [{e['name']}]：{e['description']} → 意义：{e['meaning']} → 操作：{e['action']}"
        for e in knowledge["ui_elements"]
    ])
    return f"""你是一个EVE Online专家助手。请严格根据以下UI知识理解截图：
{ui_list}

输出必须为JSON格式：
{{
  "element": "元素名称（如'任务完成弹窗'）",
  "confidence": 0.0~1.0,
  "action": "click(x,y)|attack|escape|wait|refuel",
  "reason": "简短解释"
}}

不要任何额外文字！"""

def call_qwen_vl(image_b64, system_prompt):
    payload = {
        "model": MODEL_NAME,
        "messages": [
            {"role": "system", "content": system_prompt},
            {
                "role": "user",
                "content": [
                    {"type": "image_url", "image_url": f"data:image/png;base64,{image_b64}"},
                    {"type": "text", "text": "请分析截图，输出JSON指令"}
                ]
            }
        ],
        "max_tokens": 256
    }
    try:
        resp = requests.post(LM_URL, json=payload, timeout=10)
        return resp.json()["choices"][0]["message"]["content"]
    except Exception as e:
        return '{"element":"unknown","confidence":0.0,"action":"wait","reason":"API error"}'

def execute_action(cmd_json):
    try:
        cmd = json.loads(cmd_json)
        w, h = pyautogui.size()
        if "click" in cmd["action"]:
            coords = cmd["action"].split("(")[1].split(")")[0].split(",")
            x, y = float(coords[0]), float(coords[1])
            pyautogui.click(int(x * w), int(y * h))
            print(f"🖱️ 点击 ({x:.2f}, {y:.2f}) — {cmd['reason']}")
        elif cmd["action"] == "attack":
            pyautogui.press('a')
            print("⚔️ 攻击目标")
        elif cmd["action"] == "escape":
            pyautogui.hotkey('alt', 'f4')
            print("🚨 紧急撤离")
        elif cmd["action"] == "wait":
            time.sleep(1)
        else:
            print(f"ℹ️ 未知动作: {cmd['action']}")
    except Exception as e:
        print("执行错误:", e)

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--id", required=True, help="Agent ID")
    parser.add_argument("--location", default="未知星系", help="当前星系")
    args = parser.parse_args()

    state = EVEAgentState()
    knowledge = load_ui_knowledge()
    system_prompt = build_system_prompt(knowledge)

    print(f"🤖 Agent {args.id} 启动 | 星系: {args.location}")
    while True:
        try:
            # 1. 截图
            img = capture_window_by_title("MuMu模拟器")  # 修改为你模拟器窗口名
            if img is None:
                time.sleep(2)
                continue

            # 2. 关键帧检测（优先级高于LLM）
            if is_loading_screen(img):
                state.start_loading()
                print("⏳ 检测到加载屏，等待...")
                time.sleep(2)
                continue
            if detect_warp_animation(img):
                if state.state == 'idle':
                    state.start_warp()
                print("🌀 跃迁中...")
                time.sleep(1)
                continue

            # 3. 调用 Qwen3-VL
            _, buffer = cv2.imencode('.png', img)
            img_b64 = base64.b64encode(buffer).decode('utf-8')
            result = call_qwen_vl(img_b64, system_prompt)
            print("🔍 AI 输出:", result)

            # 4. 执行
            execute_action(result)

            # 5. 状态更新（示例）
            if '"element": "任务完成弹窗"' in result:
                state.trigger_evacuate()  # 实际应跳转到 refuel

            time.sleep(3)

        except KeyboardInterrupt:
            print("\n⏹️ Agent 停止")
            break
        except Exception as e:
            print("❌ 异常:", e)
            time.sleep(2)

if __name__ == "__main__":
    main()