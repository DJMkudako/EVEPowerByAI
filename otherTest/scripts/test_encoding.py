#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
测试编码输出
"""

import sys
import os

# 强制 UTF-8
sys.stdout.reconfigure(encoding='utf-8')

print("测试中文输出")
print("Test Chinese: 中文测试")
print("Test Japanese: 日本語テスト")
print("Test Korean: 한국어 테스트")
print("Test Emoji: 🎉 ✅ ❌")
print("Special chars: ▶ ⏹ ◆ □")
