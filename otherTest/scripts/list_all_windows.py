#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
遍历电脑上所有窗口句柄
显示详细信息，包括可见性、大小、进程等
"""

import win32gui
import win32process
import win32con
import psutil


def get_window_placement(hwnd):
    """获取窗口显示状态"""
    try:
        placement = win32gui.GetWindowPlacement(hwnd)
        # placement[1] 是 showCmd
        states = {
            win32con.SW_HIDE: "隐藏",
            win32con.SW_SHOWNORMAL: "正常",
            win32con.SW_SHOWMINIMIZED: "最小化",
            win32con.SW_SHOWMAXIMIZED: "最大化",
            win32con.SW_SHOWNOACTIVATE: "显示不激活",
            win32con.SW_SHOW: "显示",
            win32con.SW_MINIMIZE: "最小化(激活)",
            win32con.SW_SHOWMINNOACTIVE: "最小化(不激活)",
            win32con.SW_SHOWNA: "显示(不激活)",
            win32con.SW_RESTORE: "恢复"
        }
        return states.get(placement[1], "未知({})".format(placement[1]))
    except:
        return "无法获取"


def get_window_info(hwnd):
    """获取单个窗口的详细信息"""
    try:
        # 基本属性
        title = win32gui.GetWindowText(hwnd)
        if not title:
            return None  # 跳过无标题窗口
        
        # 窗口状态
        is_visible = win32gui.IsWindowVisible(hwnd)
        is_enabled = win32gui.IsWindowEnabled(hwnd)
        
        # 位置和大小
        try:
            rect = win32gui.GetWindowRect(hwnd)
            window_width = rect[2] - rect[0]
            window_height = rect[3] - rect[1]
            
            client_rect = win32gui.GetClientRect(hwnd)
            client_width = client_rect[2] - client_rect[0]
            client_height = client_rect[3] - client_rect[1]
        except:
            rect = (0, 0, 0, 0)
            window_width = 0
            window_height = 0
            client_width = 0
            client_height = 0
        
        # 进程信息
        try:
            _, pid = win32process.GetWindowThreadProcessId(hwnd)
            process = psutil.Process(pid)
            process_name = process.name()
            process_exe = process.exe()
        except:
            pid = None
            process_name = "Unknown"
            process_exe = ""
        
        # 窗口样式
        try:
            style = win32gui.GetWindowLong(hwnd, win32con.GWL_STYLE)
            ex_style = win32gui.GetWindowLong(hwnd, win32con.GWL_EXSTYLE)
        except:
            style = 0
            ex_style = 0
        
        # 父窗口
        try:
            parent = win32gui.GetParent(hwnd)
        except:
            parent = None
        
        # 显示状态
        state = get_window_placement(hwnd)
        
        return {
            'hwnd': hwnd,
            'title': title,
            'visible': is_visible,
            'enabled': is_enabled,
            'rect': rect,
            'window_size': (window_width, window_height),
            'client_size': (client_width, client_height),
            'pid': pid,
            'process': process_name,
            'exe': process_exe,
            'style': style,
            'ex_style': ex_style,
            'parent': parent,
            'state': state
        }
    except Exception as e:
        return None


def list_all_windows(filter_visible=True, filter_min_size=True):
    """
    列出所有窗口
    
    Args:
        filter_visible: 只显示可见窗口
        filter_min_size: 只显示大小大于0的窗口
    """
    windows = []
    
    def callback(hwnd, extra):
        if win32gui.IsWindow(hwnd):
            info = get_window_info(hwnd)
            if info:
                # 应用过滤
                if filter_visible and not info['visible']:
                    return
                if filter_min_size and (info['client_size'][0] == 0 or info['client_size'][1] == 0):
                    return
                windows.append(info)
    
    win32gui.EnumWindows(callback, None)
    return windows


def print_window_list(windows, detailed=False):
    """打印窗口列表"""
    if not windows:
        print("[INFO] No windows found")
        return
    
    print("=" * 100)
    print("[INFO] Window List (total: {})".format(len(windows)))
    print("=" * 100)
    print()
    
    # 按进程分组
    from collections import defaultdict
    by_process = defaultdict(list)
    for win in windows:
        by_process[win['process']].append(win)
    
    for process_name in sorted(by_process.keys()):
        process_windows = by_process[process_name]
        print("\n[PID:{}] {} ({} windows)".format(
            process_windows[0]['pid'], 
            process_name,
            len(process_windows)
        ))
        print("-" * 100)
        
        for win in process_windows:
            if detailed:
                print("  句柄: {}".format(win['hwnd']))
                print("  标题: {}".format(win['title']))
                print("  状态: {}".format(win['state']))
                print("  可见: {}".format("是" if win['visible'] else "否"))
                print("  窗口大小: {}x{}".format(win['window_size'][0], win['window_size'][1]))
                print("  客户区大小: {}x{}".format(win['client_size'][0], win['client_size'][1]))
                print("  位置: ({}, {})".format(win['rect'][0], win['rect'][1]))
                print()
            else:
                state_str = win['state'].encode('ascii', 'replace').decode('ascii')
                title_str = win['title'][:50].encode('ascii', 'replace').decode('ascii')
                print("  [HWND:{}] {} - {}x{} - {}".format(
                    win['hwnd'],
                    title_str,
                    win['client_size'][0],
                    win['client_size'][1],
                    state_str
                ))


def find_windows_by_title(title_substring):
    """按标题搜索窗口"""
    all_windows = list_all_windows(filter_visible=False, filter_min_size=False)
    matching = [w for w in all_windows if title_substring.lower() in w['title'].lower()]
    return matching


def main():
    """主函数"""
    import sys
    
    print("\n")
    print("=" * 100)
    print("Windows Window Enumeration Tool")
    print("=" * 100)
    print()
    
    # 列出所有可见且大小正常的窗口
    print("[1] Listing all visible windows (size > 0)...")
    print()
    windows = list_all_windows(filter_visible=True, filter_min_size=True)
    print_window_list(windows, detailed=False)
    
    print("\n")
    print("=" * 100)
    print("Search specific windows")
    print("=" * 100)
    
    # 搜索常见游戏/模拟器窗口
    search_terms = ["MuMu", "EVE", "Player", "Android", "Game"]
    
    for term in search_terms:
        matching = find_windows_by_title(term)
        if matching:
            print("\nSearch '{}': found {} windows".format(term, len(matching)))
            for win in matching:
                print("  [HWND:{}] {} ({}x{}) - {}".format(
                    win['hwnd'],
                    win['title'],
                    win['client_size'][0],
                    win['client_size'][1],
                    win['state']
                ))
    
    # 搜索命令行参数
    if len(sys.argv) > 1:
        search_term = sys.argv[1]
        print("\n")
        print("=" * 100)
        print("Search '{}'".format(search_term))
        print("=" * 100)
        
        matching = find_windows_by_title(search_term)
        if matching:
            print("\nFound {} matching windows:".format(len(matching)))
            for win in matching:
                print("\n  HWND: {}".format(win['hwnd']))
                print("  Title: {}".format(win['title']))
                print("  Process: {} (PID: {})".format(win['process'], win['pid']))
                print("  Executable: {}".format(win['exe']))
                print("  State: {}".format(win['state']))
                print("  Visible: {}".format("Yes" if win['visible'] else "No"))
                print("  Enabled: {}".format("Yes" if win['enabled'] else "No"))
                print("  Window Size: {}x{}".format(win['window_size'][0], win['window_size'][1]))
                print("  Client Size: {}x{}".format(win['client_size'][0], win['client_size'][1]))
                print("  Position: ({}, {}) - ({}, {})".format(
                    win['rect'][0], win['rect'][1],
                    win['rect'][2], win['rect'][3]
                ))
                print("  Parent: {}".format(win['parent'] if win['parent'] else "None"))
                print("  Style: 0x{:08X}".format(win['style']))
                print("  ExStyle: 0x{:08X}".format(win['ex_style']))
        else:
            print("\nNo windows found containing '{}'".format(search_term))
    
    print("\n")
    print("=" * 100)
    print("Tip: Use 'python list_all_windows.py <keyword>' to search specific windows")
    print("=" * 100)


if __name__ == "__main__":
    main()
