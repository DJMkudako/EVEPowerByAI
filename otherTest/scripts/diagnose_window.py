#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
窗口状态诊断工具
检查模拟器窗口的各种状态
"""

import win32gui
import win32con
import win32process
import psutil


def get_window_info(title_substring="MuMu"):
    """获取窗口详细信息"""
    
    def callback(hwnd, windows):
        if win32gui.IsWindow(hwnd):
            title = win32gui.GetWindowText(hwnd)
            if title_substring.lower() in title.lower():
                # 获取窗口状态
                is_visible = win32gui.IsWindowVisible(hwnd)
                is_enabled = win32gui.IsWindowEnabled(hwnd)
                is_iconic = win32gui.IsIconic(hwnd)  # 最小化
                # 检查是否最大化
                try:
                    placement = win32gui.GetWindowPlacement(hwnd)
                    is_zoomed = placement[1] == win32con.SW_SHOWMAXIMIZED
                except:
                    is_zoomed = False
                
                # 获取窗口位置和大小
                rect = win32gui.GetWindowRect(hwnd)
                client_rect = win32gui.GetClientRect(hwnd)
                
                # 获取进程信息
                try:
                    _, pid = win32process.GetWindowThreadProcessId(hwnd)
                    process = psutil.Process(pid)
                    process_name = process.name()
                    process_status = process.status()
                except:
                    pid = None
                    process_name = "Unknown"
                    process_status = "Unknown"
                
                windows.append({
                    'hwnd': hwnd,
                    'title': title,
                    'visible': is_visible,
                    'enabled': is_enabled,
                    'minimized': is_iconic,
                    'maximized': is_zoomed,
                    'window_rect': rect,
                    'client_rect': client_rect,
                    'pid': pid,
                    'process': process_name,
                    'process_status': process_status
                })
    
    windows = []
    win32gui.EnumWindows(callback, windows)
    return windows


def print_window_info(windows):
    """打印窗口信息"""
    if not windows:
        print("[错误] 未找到匹配的窗口")
        return
    
    print("=" * 60)
    print("窗口诊断报告")
    print("=" * 60)
    print()
    
    for i, win in enumerate(windows, 1):
        print(f"窗口 #{i}")
        print("-" * 60)
        print(f"  标题: {win['title']}")
        print(f"  句柄: {win['hwnd']}")
        print(f"  进程: {win['process']} (PID: {win['pid']})")
        print(f"  进程状态: {win['process_status']}")
        print()
        print(f"  可见性: {'可见' if win['visible'] else '不可见'}")
        print(f"  启用状态: {'已启用' if win['enabled'] else '已禁用'}")
        print(f"  最小化: {'是' if win['minimized'] else '否'}")
        print(f"  最大化: {'是' if win['maximized'] else '否'}")
        print()
        print(f"  窗口位置: {win['window_rect']}")
        print(f"  客户区大小: {win['client_rect'][2]}x{win['client_rect'][3]}")
        print()
        
        # 诊断建议
        if win['minimized']:
            print("  [警告] 窗口已最小化，模拟器可能停止渲染")
            print("  [建议] 恢复窗口但不要最大化")
        elif not win['visible']:
            print("  [警告] 窗口不可见")
            print("  [建议] 检查窗口是否被隐藏或关闭")
        elif win['client_rect'][2] == 0 or win['client_rect'][3] == 0:
            print("  [警告] 窗口大小为 0")
            print("  [建议] 窗口可能正在初始化或已损坏")
        else:
            print("  [正常] 窗口状态正常")
        
        print()


def main():
    """主函数"""
    print("\n")
    print("[扫描] 正在扫描 MuMu 模拟器窗口...")
    print()
    
    windows = get_window_info("MuMu")
    print_window_info(windows)
    
    print("=" * 60)
    print("诊断完成")
    print("=" * 60)
    print()
    
    if windows:
        win = windows[0]
        if win['minimized']:
            print("[建议] 下一步:")
            print("  1. 点击任务栏的 MuMu 图标恢复窗口")
            print("  2. 将窗口拖到屏幕边缘（不要最小化）")
            print("  3. 重新运行测试脚本")
        elif win['client_rect'][2] > 0 and win['client_rect'][3] > 0:
            print("[建议] 窗口看起来正常，如果截图仍是黑屏:")
            print("  1. 检查模拟器内是否有游戏在运行")
            print("  2. 尝试在模拟器内点击一下激活画面")
            print("  3. 检查模拟器设置中的渲染模式")


if __name__ == "__main__":
    main()
