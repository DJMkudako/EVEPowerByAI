# EVE AI 模板定位器 (Template Locator)

## 功能简介

EVE AI 模板定位器是一个用于游戏自动化测试的工具，主要功能包括：

- **多窗口模板匹配**：同时检测多个游戏窗口中的UI元素
- **OCR文字识别**：识别游戏界面中的时间和地点信息
- **高精度匹配**：支持多尺度模板匹配（0.5x-1.5x），适应不同窗口缩放
- **可视化界面**：图形化操作界面，支持复选框选择模板和窗口

## 技术栈

| 组件 | 用途 | 版本 |
|------|------|------|
| Python | 运行环境 | 3.9+ |
| OpenCV | 图像处理、模板匹配 | 4.8+ |
| PaddleOCR | 文字识别 | 3.4.0 |
| PaddlePaddle | OCR底层框架 | 3.0.0 |
| pywin32 | Windows窗口操作 | 306+ |
| NumPy | 数值计算 | 1.24+ |
| Tkinter | GUI界面 | 内置 |

## 安装依赖

### 方法1：使用pip安装

```bash
pip install opencv-python==4.8.1.78
pip install paddlepaddle==3.0.0
pip install paddleocr==3.4.0
pip install pywin32==306
pip install numpy==1.24.3
```

### 方法2：使用requirements.txt

```bash
pip install -r requirements.txt
```

### requirements.txt 内容

```
opencv-python==4.8.1.78
paddlepaddle==3.0.0
paddleocr==3.4.0
pywin32==306
numpy==1.24.3
```

## 文件结构

```
template_locator/
├── eve红白报警工具.bat   # 启动脚本（双击直接启动，无CMD窗口）
├── launcher.py           # 启动器（防多开、窗口激活）
├── README.md             # 本说明文档
├── requirements.txt      # 依赖列表
├── gui_config.json       # 配置文件（自动生成）
├── gui/
│   └── template_locator_gui.py    # 主程序
├── utils/
│   ├── advanced_template_matcher.py  # 模板匹配核心
│   ├── ocr_helper.py                 # OCR识别
│   ├── capture_helper.py             # 截图工具
│   └── minimized_capture.py          # 最小化窗口截图
├── templates/            # 模板图片存放目录
│   ├── config.json      # 模板配置
│   └── *.png            # 模板图片
└── match_results/       # 匹配结果存放目录
    └── *.png            # 识别结果图片
```

## 使用方法

### 1. 准备模板

将需要识别的UI元素截图保存到 `templates/` 目录：
- 支持 PNG 格式
- 建议尺寸：与游戏中实际显示尺寸一致
- 命名规范：英文+数字，如 `enemyList.png`, `inHome.png`

### 2. 配置模板参数

首次启动后，在GUI中：
1. 选择模板
2. 设置精度阈值（0.65-0.95）
3. 如果是数字类模板（如血量、金额），勾选"数字类模板"
4. 点击"保存配置"

### 3. 配置OCR区域

在OCR配置区域设置：
- **时间区域**：游戏界面左上角时间显示位置 (x, y, w, h)
- **地点区域**：游戏界面地点名称显示位置 (x, y, w, h)

默认配置：
- 时间区域: 0, 75, 50, 20
- 地点区域: 80, 50, 110, 50

### 4. 启动检测

1. 双击 `eve红白报警工具.bat`
   - **无CMD窗口**：直接启动GUI，不会闪现命令行窗口
   - **防多开**：如果程序已在运行，会自动激活已有窗口，不会启动多个实例
2. 在GUI中点击"查找"刷新窗口列表
3. 勾选要检测的窗口
4. 选择要匹配的模板
5. 点击"检测选中窗口"
2. 在GUI中点击"查找"刷新窗口列表
3. 勾选要检测的窗口
4. 选择要匹配的模板
5. 点击"检测选中窗口"

## 注意事项

### PaddleOCR模型下载

首次运行时会自动下载OCR模型（约100MB），下载位置：
- Windows: `C:\Users\<用户名>\.paddlex\official_models\`

如果下载失败，可以手动下载模型文件放到上述目录。

### 窗口检测

支持检测的窗口类型：
- `MuMu安卓设备` - 游戏主窗口
- `#N1 星战前夜：无烬星河 - MuMu` - 多开窗口（#N1, #N2等）

### 精度设置建议

| 场景 | 推荐阈值 | 说明 |
|------|----------|------|
| 普通UI元素 | 0.85-0.90 | 按钮、图标等 |
| 数字变化元素 | 0.65-0.75 | 血量、金额等 |
| 固定文字 | 0.90-0.95 | 标题、标签等 |

## 故障排除

### 启动失败

1. 检查Python是否安装：`python --version`
2. 检查依赖是否安装：`pip list | findstr paddle`
3. 查看错误日志：用命令行运行 `python launcher.py`

### 双击无反应

如果双击 `eve红白报警工具.bat` 没有反应：
1. 检查是否已有实例在运行（看任务栏或任务管理器）
2. 手动删除 `.instance.lock` 文件后重试
3. 用命令行运行 `python launcher.py` 查看错误信息

### OCR识别失败

1. 检查PaddleOCR模型是否下载完整
2. 调整OCR区域坐标
3. 检查游戏界面文字是否清晰

### 模板匹配失败

1. 降低精度阈值
2. 重新截取模板图片
3. 检查窗口是否被遮挡或最小化

## 更新日志

### 2025-03-21
- 从EasyOCR切换到PaddleOCR，提高识别精度
- 整理项目结构，独立为template_locator模块
- 添加详细说明文档
- 优化启动方式：双击直接启动，无CMD窗口闪现
- 添加防多开功能：自动检测并激活已有窗口

## 对外部署注意事项

### 1. 安全警告

**微信自动化风险**：
- 使用自动化工具可能违反微信用户协议
- 可能导致微信账号被限制或封禁
- 建议仅用于个人小号，勿用于重要账号

**隐私保护**：
- `gui_config.json` 包含敏感配置，不要提交到公开仓库
- `match_results/` 目录包含游戏截图，定期清理

### 2. 首次部署步骤

```bash
# 1. 克隆仓库
git clone https://github.com/DJMkudako/EVEPowerByAI.git
cd EVEPowerByAI/template_locator

# 2. 安装依赖
pip install -r requirements.txt

# 3. 复制配置模板
cp config.example.json gui_config.json

# 4. 准备模板图片
# 将游戏截图放入 templates/ 目录

# 5. 启动程序
eve红白报警工具.bat
```

### 3. 生产环境建议

- **禁用微信分享**：如需使用，建议改用邮件/钉钉等更安全的通知方式
- **定期清理截图**：`match_results/` 目录会占用大量磁盘空间
- **使用虚拟环境**：避免依赖冲突
- **设置开机自启**：可配置 Windows 任务计划程序

## 许可证

本项目仅供学习研究使用。

**免责声明**：使用本工具产生的任何后果（包括但不限于账号封禁、游戏处罚）由使用者自行承担。
