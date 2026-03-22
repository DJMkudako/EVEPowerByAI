#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
EVE AI 环境检查脚本（无 emoji 版）
"""

import sys

def test_imports():
    """测试所有必需的 Python 包"""
    print("=" * 60)
    print("EVE AI 环境检查")
    print("=" * 60)
    
    packages = [
        ('cv2', 'OpenCV'),
        ('pyautogui', 'PyAutoGUI'),
        ('win32gui', 'PyWin32'),
        ('PIL', 'Pillow'),
        ('transitions', 'Transitions'),
        ('flask', 'Flask'),
        ('redis', 'Redis-py'),
        ('json_logic', 'JSON Logic'),
        ('psutil', 'PSUtil'),
        ('requests', 'Requests'),
    ]
    
    failed = []
    success = []
    
    for pkg, name in packages:
        try:
            mod = __import__(pkg)
            version = getattr(mod, '__version__', 'unknown')
            print("[OK] {} {}".format(name, version))
            success.append((name, version))
        except ImportError as e:
            print("[FAIL] {} - {}".format(name, e))
            failed.append((pkg, name))
    
    print("\n" + "=" * 60)
    
    if failed:
        print("发现 {} 个缺失的包：".format(len(failed)))
        for pkg, name in failed:
            print("  - {} ({})".format(name, pkg))
        
        print("\n安装命令：")
        print("-" * 60)
        install_cmd = "pip install " + " ".join([pkg for pkg, _ in failed])
        print(install_cmd)
        print("-" * 60)
        return False
    else:
        print("所有 Python 包已就绪！")
        return True


def test_redis_connection():
    """测试 Redis 连接"""
    print("\n" + "=" * 60)
    print("Redis 服务检查")
    print("=" * 60)
    
    try:
        import redis
        r = redis.Redis(host='localhost', port=6379, db=0, socket_timeout=2)
        response = r.ping()
        
        if response:
            print("[OK] Redis 服务器连接成功")
            
            # 测试 Pub/Sub
            try:
                pubsub = r.pubsub()
                pubsub.subscribe('test_channel')
                pubsub.unsubscribe('test_channel')
                print("[OK] Redis Pub/Sub 功能正常")
                return True
            except Exception as e:
                print("[WARN] Redis Pub/Sub 异常：{}".format(e))
                return False
        else:
            print("[FAIL] Redis 服务器无响应")
            return False
            
    except redis.exceptions.ConnectionError:
        print("[FAIL] Redis 服务器未运行或未安装")
        print("\n解决方案：")
        print("  1. 启动服务：redis-server --service-start")
        print("  2. 验证：redis-cli ping (应返回 PONG)")
        return False
    except Exception as e:
        print("[FAIL] Redis 测试失败：{}".format(e))
        return False


def test_lm_studio():
    """测试 LM Studio API 连接"""
    print("\n" + "=" * 60)
    print("LM Studio 模型服务检查")
    print("=" * 60)
    
    try:
        import requests
        response = requests.get("http://localhost:1234/v1/models", timeout=3)
        
        if response.status_code == 200:
            data = response.json()
            models = data.get('data', [])
            print("[OK] LM Studio API 可访问，已加载 {} 个模型".format(len(models)))
            
            # 检查是否有 Qwen3-VL 模型
            qwen_models = [m for m in models if 'qwen' in m.get('id', '').lower()]
            if qwen_models:
                print("[OK] 检测到 Qwen 系列模型:")
                for model in qwen_models:
                    print("   - {}".format(model.get('id')))
            else:
                print("[WARN] 未检测到 Qwen3-VL 模型，请确保已在 LM Studio 中加载")
            
            return True
        else:
            print("[FAIL] LM Studio API 返回错误状态码：{}".format(response.status_code))
            return False
            
    except requests.exceptions.ConnectionError:
        print("[FAIL] LM Studio 未运行或 API 地址不可达")
        print("\n解决方案：")
        print("  1. 启动 LM Studio")
        print("  2. 加载 Qwen3-VL-2B-Instruct 模型")
        print("  3. 开启 Local Server（默认端口 1234）")
        return False
    except Exception as e:
        print("[FAIL] LM Studio 测试失败：{}".format(e))
        return False


def test_window_capture():
    """测试窗口截图功能"""
    print("\n" + "=" * 60)
    print("窗口截图功能检查")
    print("=" * 60)
    
    try:
        import win32gui
        
        # 枚举所有窗口（找模拟器）
        def callback(hwnd, windows):
            if win32gui.IsWindowVisible(hwnd):
                title = win32gui.GetWindowText(hwnd)
                if title and ('mumu' in title.lower() or '模拟器' in title or 'eve' in title.lower()):
                    windows.append((hwnd, title))
        
        windows = []
        win32gui.EnumWindows(callback, windows)
        
        if windows:
            print("[OK] 检测到 {} 个模拟器/游戏窗口:".format(len(windows)))
            for hwnd, title in windows:
                print("   - {}".format(title))
        else:
            print("[WARN] 未检测到模拟器窗口，请确保模拟器已启动")
            print("   常见窗口名：'MuMu 模拟器', '雷电模拟器', 'EVE Online'")
        
        return True
        
    except Exception as e:
        print("[FAIL] 窗口截图功能测试失败：{}".format(e))
        return False


def main():
    """主函数"""
    print("\n")
    
    # 1. Python 包检查
    python_ok = test_imports()
    
    # 2. Redis 检查
    redis_ok = test_redis_connection() if python_ok else False
    
    # 3. LM Studio 检查
    lm_ok = test_lm_studio() if python_ok else False
    
    # 4. 窗口截图检查
    window_ok = test_window_capture() if python_ok else False
    
    # 总结
    print("\n" + "=" * 60)
    print("环境检查总结")
    print("=" * 60)
    
    checks = [
        ("Python 依赖包", python_ok),
        ("Redis 服务", redis_ok),
        ("LM Studio 模型", lm_ok),
        ("窗口截图功能", window_ok),
    ]
    
    all_ok = all(ok for _, ok in checks)
    
    for name, ok in checks:
        status = "[OK]" if ok else "[FAIL]"
        print("{} {}".format(status, name))
    
    print("=" * 60)
    
    if all_ok:
        print("\n环境完全就绪！可以开始运行 EVE AI 系统")
        print("\n下一步建议：")
        print("1. 启动 Agent: python agents/agent_core.py --id miner_01")
        print("2. 启动调度器：python orchestrator/app.py")
        return 0
    else:
        print("\n部分组件未就绪，请先安装缺失的依赖")
        return 1


if __name__ == "__main__":
    sys.exit(main())
