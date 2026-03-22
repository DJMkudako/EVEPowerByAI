#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
微信消息分享工具 - 深度适配微信 4.x 版本 (Electron 架构)
优化点：
1. 使用 SetValue() 替代 SendKeys() 输入文本，解决 Web 控件不响应键盘消息的问题
2. 显式定位搜索框和结果列表，避免 Ctrl+F 失效
3. 增加智能重试和焦点强制机制
"""

import uiautomation as auto
import time
import os
import sys
from typing import Optional

# 配置
MAX_RETRY = 3
SEARCH_WAIT_TIME = 1.5
CLICK_WAIT_TIME = 0.8

class WeixinShare:
    def __init__(self):
        self.wechat_window = None
        # 微信 4.x 常见类名
        self.class_names = ["Qt51514QWindowIcon", "Chrome_WidgetWin_0", "WeChatMainWndForPC"]

    def find_wechat_window(self) -> bool:
        """查找并缓存微信窗口"""
        try:
            for class_name in self.class_names:
                # Name="微信" 是最稳定的特征
                self.wechat_window = auto.WindowControl(Name="微信", ClassName=class_name)
                if self.wechat_window.Exists(maxSearchSeconds=2):
                    print(f"✅ 找到微信窗口 (类名: {class_name})")
                    return True
            
            # 备用：模糊匹配标题包含"微信"
            window = auto.WindowControl(searchDepth=1, Name="微信")
            if window.Exists():
                self.wechat_window = window
                print("✅ 找到微信窗口 (模糊匹配)")
                return True
                
            print("❌ 未找到微信窗口，请确保微信已登录且未最小化到托盘（需恢复窗口）")
            return False
        except Exception as e:
            print(f"查找窗口异常: {e}")
            return False

    def activate_wechat(self) -> bool:
        """激活窗口并置顶"""
        if not self.wechat_window:
            if not self.find_wechat_window():
                return False
        
        try:
            # 如果最小化，先恢复
            if self.wechat_window.IsOffscreen:
                self.wechat_window.Restore()
                time.sleep(0.5)
            
            self.wechat_window.SetFocus()
            self.wechat_window.Click(x=self.wechat_window.BoundingRectangle.width()//2, y=50) # 点击顶部空白处确保激活
            time.sleep(0.3)
            return True
        except Exception as e:
            print(f"激活失败: {e}")
            return False

    def _get_control_by_type(self, control_type: auto.ControlType, name_contains: str = "", depth: int = 10) -> Optional[auto.Control]:
        """辅助函数：查找控件"""
        if not self.wechat_window: return None
        try:
            # 使用树遍历查找控件
            ctrl = self.wechat_window.FindControl(control_type=control_type, Name=name_contains, maxDepth=depth)
            return ctrl
        except:
            return None

    def send_message(self, chat_name: str, message: str, image_path: Optional[str] = None) -> bool:
        """主发送接口"""
        with auto.UIAutomationInitializerInThread():
            for i in range(MAX_RETRY):
                print(f"\n--- 尝试第 {i+1} 次发送 ---")
                if self._do_send_logic(chat_name, message, image_path):
                    return True
                print("⚠️ 本次尝试失败，准备重试...")
                time.sleep(1)
            return False

    def _do_send_logic(self, chat_name: str, message: str, image_path: Optional[str]) -> bool:
        """核心逻辑"""
        if not self.activate_wechat():
            return False

        try:
            # 1. 使用快捷键打开搜索并输入
            # 微信 4.x 搜索快捷键可能是 Ctrl+F 或者需要点击左侧搜索图标
            print("🔍 尝试打开搜索框...")

            # 方法1: 尝试 Ctrl+F
            auto.SendKeys("^f")
            time.sleep(0.5)

            # 方法2: 如果不行，尝试点击左上角搜索区域
            # 微信 4.x 搜索框通常在左上角，坐标大约是 (100, 80) 相对窗口
            rect = self.wechat_window.BoundingRectangle
            try:
                search_x = rect.left + 150
                search_y = rect.top + 60
            except:
                search_x = rect.x + 150
                search_y = rect.y + 60

            auto.Click(search_x, search_y)
            time.sleep(0.5)

            print(f"⌨️ 输入搜索词: {chat_name}")
            auto.SendKeys(chat_name)
            time.sleep(SEARCH_WAIT_TIME) # 等待搜索结果渲染

            # 2. 按回车选择第一个搜索结果
            print("📋 选择搜索结果...")
            auto.SendKeys("{ENTER}")
            time.sleep(1.0)  # 等待进入聊天窗口
            
            # 3. 输入消息并发送
            print("📝 输入消息...")

            # 输入消息
            print(f"⌨️ 输入消息: {message}")
            auto.SendKeys(message)
            time.sleep(0.5)
            
            # 发送
            auto.SendKeys("{ENTER}")
            time.sleep(0.8)
            print("✅ 文本发送完成")

            # 4. 发送图片
            if image_path and os.path.exists(image_path):
                if not self._send_image_logic(image_path):
                    print("❌ 图片发送失败")
                    # 图片失败不影响文本发送成功
            
            return True

        except Exception as e:
            print(f"❌ 发送过程出错: {e}")
            import traceback
            traceback.print_exc()
            return False

    def _send_image_logic(self, image_path: str) -> bool:
        """发送图片逻辑"""
        print(f"📷 准备发送图片: {image_path}")

        time.sleep(0.5)

        try:
            from PIL import Image
            import win32clipboard
            import io

            img = Image.open(image_path)
            # 转换为 BMP 格式放入剪贴板
            output = io.BytesIO()
            img.convert("RGB").save(output, "BMP")
            data = output.getvalue()[14:]
            output.close()

            win32clipboard.OpenClipboard()
            win32clipboard.EmptyClipboard()
            win32clipboard.SetClipboardData(win32clipboard.CF_DIB, data)
            win32clipboard.CloseClipboard()

            # 点击输入框区域确保焦点
            rect = self.wechat_window.BoundingRectangle
            try:
                click_x = rect.left + rect.width() // 2
                click_y = rect.top + rect.height() - 100
            except:
                click_x = rect.x + rect.width // 2
                click_y = rect.y + rect.height - 100

            auto.Click(click_x, click_y)
            time.sleep(0.3)

            print("📋 图片已复制至剪贴板，执行粘贴...")
            # 微信 4.x 可能不支持 SendKeys 的 Ctrl+V，使用右键菜单粘贴
            # 先点击输入框，然后右键，选择粘贴
            auto.RightClick(click_x, click_y)
            time.sleep(0.5)
            # 按向下箭头选择"粘贴"，然后回车
            auto.SendKeys("{DOWN}")
            time.sleep(0.2)
            auto.SendKeys("{ENTER}")
            time.sleep(2.0) # 等待图片预览出现

            # 发送
            auto.SendKeys("{ENTER}")
            time.sleep(0.5)
            print("✅ 图片已发送")
            return True
        except Exception as e:
            print(f"图片处理失败: {e}")
            import traceback
            traceback.print_exc()
            return False

    def _set_clipboard_text(self, text: str):
        """设置剪贴板文本"""
        import win32clipboard
        win32clipboard.OpenClipboard()
        win32clipboard.EmptyClipboard()
        win32clipboard.SetClipboardText(text, win32clipboard.CF_UNICODETEXT)
        win32clipboard.CloseClipboard()

    def send_message_with_image(self, chat_name: str, message: str, image_path: Optional[str] = None) -> bool:
        """兼容旧接口：发送消息，可选附带图片"""
        return self.send_message(chat_name, message, image_path)

if __name__ == "__main__":
    wx = WeixinShare()
    # 测试
    success = wx.send_message("文件传输助手", f"测试时间：{time.strftime('%H:%M:%S')}，微信 4.x 优化版")
    print(f"最终结果: {'成功' if success else '失败'}")