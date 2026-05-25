# 🤖 AiAssistor — 桌面 AI 语音助手

> 语音唤醒 → 语音识别 → DeepSeek 大模型对话 → 豆包 TTS 朗读，全链路桌面 AI 助手。

一个采用 Python 构建的桌面端 AI 助手，支持**语音唤醒**、**语音识别 (ASR)**、**大模型对话** 以及 **语音合成 (TTS)** 四大核心能力，对话以调用codewhale实现语言对话。
# 目前仅为测试阶段，语言功能未完善有bug！！！并且ui界面不美观，建议研究源代码后自行优化！！！
---

## ✨ 功能特点

| 模块 | 说明                                                            |
|------|---------------------------------------------------------------|
| 🎤 **语音唤醒** | 基于 `openwakeword`，支持 "hey jarvis" 等内置唤醒词，低资源实时检测              |
| 🎙️ **语音识别** | 基于 `faster-whisper` 本地识别，支持流式转录与实时字幕                          |
| 🧠 **大模型对话** | 接入 DeepSeek API（`deepseek-v4-flash`），支持 Function Calling 工具调用 |
| 🔊 **语音合成** | 接入火山引擎豆包 TTS，8 种音色可选，自然流畅                                     |
| 🫧 **悬浮窗 UI** | 圆形悬浮窗，待机/聆听/思考/回复四态动画，可拖拽界面简陋还在完善                             |
| 💬 **对话窗口** | 完整聊天界面，消息气泡 + 流式输出 + 实时转录                                     |
| ⚙️ **设置面板** | API Key、音色、唤醒词、ASR 模型等可视化配置                                   |
| 🛠️ **工具能力** | AI 可调用文件读写、目录浏览、代码搜索、Shell 执行等工具                              |

### 🫧 悬浮窗四态动画

| 状态 | 颜色 | 说明 |
|------|------|------|
| 待机中 | 暗紫 `#3D3D5C` | 静默等待唤醒词或点击 |
| 聆听中 | 亮紫 `#6C5CE7` | 正在录音，脉动增强 |
| 思考中 | 琥珀 `#F9A825` | AI 处理中，柔和脉动 |
| 回复中 | 翠绿 `#00E676` | TTS 朗读中 |

---

## 🏗️ 系统架构

```
┌─────────────────────────────────────────────────────┐
│                     用户交互层                       │
│  ┌──────────┐  ┌──────────────┐  ┌───────────────┐  │
│  │ 悬浮窗 UI │  │  对话窗口 UI  │  │  设置窗口 UI   │ │
│  └────┬─────┘  └──────┬───────┘  └───────┬───────┘  │
│       │                │                   │          │
├───────┼────────────────┼───────────────────┼──────────┤
│       │          核心调度层 (AiAssistorApp)  │          │
├───────┼────────────────┼───────────────────┼──────────┤
│       │                │                   │          │
│  ┌────▼─────┐  ┌───────▼──────┐  ┌────────▼───────┐  │
│  │ 语音唤醒  │  │  语音识别 ASR │  │  DeepSeek LLM  │  │
│  │openwake  │  │ faster-whisper│  │  + codewhale   │  │
│  │  word    │  │  + silero-vad │  │    CLI / API   │  │
│  └──────────┘  └──────────────┘  └────────┬───────┘  │
│                                           │          │
│                                     ┌─────▼──────┐   │
│                                     │  豆包 TTS   │   │
│                                     │ 火山引擎 API │   │
│                                     └────────────┘   │
└─────────────────────────────────────────────────────┘
```

**交互流程：**

```
语音唤醒 → 自动录音 (silero-vad + 静音超时)
    → faster-whisper 语音识别
    → DeepSeek 大模型处理 (codewhale CLI 流式输出)
    → 豆包 TTS 语音朗读
```

同时支持直接从对话窗口**文本输入**，跳过唤醒和 ASR 环节。

---

## 📋 环境要求

| 依赖 | 最低版本 | 说明 |
|------|----------|------|
| Python | 3.10+ | 推荐 3.11 |
| pip | 23.0+ | 包管理 |
| 麦克风 | — | 语音唤醒与录音必需 |
| 扬声器 | — | TTS 播放必需 |
| CUDA (可选) | 11.8+ | GPU 加速 ASR，需 NVIDIA 显卡 |

> **操作系统**：目前主要适配 **Windows**（部分路径和功能 Windows 专属），macOS/Linux 可运行但需调整。

---

## 🚀 安装与配置

### 1. 克隆仓库

```bash
git clone https://github.com/your-username/AiAssistor.git
cd AiAssistor
```

### 2. 创建虚拟环境（推荐）

```bash
python -m venv venv

# Windows
venv\Scripts\activate

# macOS / Linux
source venv/bin/activate
```

### 3. 安装依赖

```bash
pip install -r requirements.txt
```

> **注意**：`pyaudio` 在 Windows 上可能需要通过 wheel 安装。如果 `pip install pyaudio` 失败：
> ```bash
> pip install pipwin
> pipwin install pyaudio
> ```
> 或从 [PyAudio 非官方 wheel](https://www.lfd.uci.edu/~gohlke/pythonlibs/#pyaudio) 下载对应版本安装。

### 4. 安装 codewhale CLI（可选）

本项目默认通过 `codewhale` CLI 调用 DeepSeek 大模型。如果你还没有安装：

```bash
# 参考 DeepSeek CodeWhale 官方文档安装
# 安装完成后确认可用：
codewhale --version
```

> 也可以通过 `src/llm.py` 直接调用 DeepSeek API（使用 OpenAI SDK），无需 CLI。

### 5. 配置 API 密钥

编辑项目根目录的 `config.yaml`，填入你的 API 密钥：

```yaml
deepseek:
  api_key: "sk-xxxxxxxxxxxxxxxx"        # DeepSeek API Key（从 platform.deepseek.com 获取）
  base_url: "https://api.deepseek.com"
  model: "deepseek-v4-flash"

doubao:
  app_id: "xxxxxxxxxx"                  # 火山引擎豆包 App ID
  access_token: "xxxxxxxxxxxxxxxx"      # 火山引擎豆包 Access Token
  voice_type: "BV700_streaming"         # 音色，见下方音色列表
```

> **安全提示**：请勿将包含真实 API Key 的 `config.yaml` 提交到 Git！建议将其加入 `.gitignore`，或使用环境变量覆盖：
> ```bash
> set DEEPSEEK_API_KEY=sk-xxxxxxxxxxxxxxxx
> set DOUBAO_APP_ID=xxxxxxxxxx
> set DOUBAO_ACCESS_TOKEN=xxxxxxxxxxxxxxxx
> ```

---

## 🎮 使用方法

### 启动应用

```bash
python main.py
```

### 交互方式

| 方式 | 操作 | 说明 |
|------|------|------|
| 🎤 语音唤醒 | 说出唤醒词（默认 "hey jarvis"） | 自动开始录音、识别、对话、朗读 |
| 🖱️ 点击悬浮窗 | 单击圆形悬浮窗 | 打开对话窗口 |
| ⌨️ 文本输入 | 在对话窗口输入文字，点击发送 | 跳过语音环节，直接文字对话 |
| 🎙️ 语音输入 | 在对话窗口点击麦克风按钮 | 实时流式语音转文字，松开后发送 |
| ⌨️ 快捷键 | `Ctrl+Alt+C` | 快速呼出对话窗口 |

### 可配置唤醒词

在 `config.yaml` 中修改 `wake_word.model` 字段，可选值：

- `alexa`
- `hey_mycroft`
- `hey_jarvis`（默认）
- `computer`
- `smart_mirror`
- `hey google`
- `ok google`

### 可用音色

| 音色 ID | 描述 |
|---------|------|
| `BV001_streaming` | 通用女声 |
| `BV002_streaming` | 通用男声 |
| `BV700_streaming` | 灿灿（女，默认） |
| `BV701_streaming` | 炀炀（男） |
| `BV405_streaming` | 甜美少女 |
| `BV406_streaming` | 温暖男声 |
| `BV407_streaming` | 知性女声 |
| `BV503_streaming` | 成熟男声 |

---

## ⚙️ 配置项详解

完整配置见 `config.yaml`，关键配置项：

```yaml
# --- DeepSeek API ---
deepseek:
  api_key: ""              # API Key
  model: "deepseek-v4-flash"  # 模型选择
  temperature: 0.7         # 生成温度 (0-2)
  system_prompt: "..."     # 系统提示词

# --- 豆包 TTS ---
doubao:
  voice_type: "BV700_streaming"  # 音色
  speed_ratio: 1.0         # 语速 (0.5-2.0)
  volume_ratio: 1.0        # 音量 (0.5-2.0)

# --- 语音唤醒 ---
wake_word:
  enabled: true            # 是否启用唤醒
  keyword: "hey assistant" # 唤醒词文本（仅标识用）
  model: "hey_jarvis"      # openwakeword 内置模型
  sensitivity: 0.5         # 灵敏度 (0.0-1.0)

# --- 语音识别 ---
asr:
  engine: "whisper"        # whisper (本地) / doubao (云端)
  model: "small"           # tiny/base/small/medium/large
  language: "zh"           # 识别语言
  device: "auto"           # auto/cpu/cuda

# --- UI ---
ui:
  theme: "dark"
  wake_window_size: [120, 120]
  chat_window_size: [800, 600]
  always_on_top: true      # 悬浮窗置顶

# --- 快捷键 ---
hotkeys:
  toggle_listen: "ctrl+alt+space"
  show_chat: "ctrl+alt+c"
```

---

## 📁 项目结构

```
AiAssistor/
├── main.py                 # 主程序入口，应用控制器
├── config.yaml             # 全局配置文件
├── requirements.txt        # Python 依赖清单
├── assets/
│   └── icons/              # 图标资源
├── src/
│   ├── __init__.py
│   ├── asr.py              # 语音识别模块 (faster-whisper)
│   ├── config.py           # 配置管理模块 (单例模式)
│   ├── llm.py              # DeepSeek 大模型对话模块
│   ├── tools.py            # Function Calling 工具集
│   ├── tts.py              # 豆包 TTS 语音合成模块
│   ├── utils.py            # 日志、路径等工具函数
│   ├── wake_word.py        # 语音唤醒模块 (openwakeword)
│   └── gui/
│       ├── __init__.py
│       ├── main_window.py  # 主对话窗口 UI
│       ├── settings.py     # 设置面板 UI
│       ├── styles.py       # 颜色、字体、动画参数
│       └── wake_ui.py      # 悬浮唤醒窗 UI (圆形呼吸灯)
```

---

## 🛠️ AI 工具能力

通过 Function Calling，AI 助手可以调用以下工具执行实际任务：

| 工具 | 功能 |
|------|------|
| `read_file` | 读取工作区文件内容 |
| `list_dir` | 列出目录中的文件和子目录 |
| `grep_files` | 正则搜索代码/文本 |
| `file_search` | 按名称模糊搜索文件 |
| `exec_shell` | 执行只读 Shell 命令 |
| `write_file` | 创建或覆写文件 |

工作区根目录默认为项目文件夹，AI 可以在其中自由操作文件。

---

## ❓ 常见问题

**Q: 启动后提示找不到 `codewhale`？**  
A: 请确认已安装 codewhale CLI 并加入系统 PATH，或修改 `main.py` 中 `common_paths` 列表为你的安装路径。

**Q: 语音唤醒没有反应？**  
A: 检查麦克风是否正常工作、`config.yaml` 中 `wake_word.enabled` 是否为 `true`。首次运行需要下载 openwakeword 模型（约 30MB），请确保网络通畅。

**Q: faster-whisper 模型下载慢？**  
A: 模型从 HuggingFace 下载，国内用户可设置镜像：
```bash
set HF_ENDPOINT=https://hf-mirror.com
```

**Q: TTS 没有声音？**  
A: 检查 `config.yaml` 中豆包 API 的 `app_id` 和 `access_token` 是否正确。豆包 TTS 需要火山引擎账号开通语音合成服务。

**Q: 如何不使用 codewhale CLI，直接用 API？**  
A: 修改 `main.py` 第 269 行附近，将 `_process_codewhale` 方法替换为使用 `src/llm.py` 的 `DeepSeekLLM` 类直接调用 OpenAI SDK。

---

## 📄 License

MIT License

---

## 🙏 致谢

- [openwakeword](https://github.com/frodobaggins/openWakeWord) — 语音唤醒
- [faster-whisper](https://github.com/SYSTRAN/faster-whisper) — 语音识别
- [silero-vad](https://github.com/snakers4/silero-vad) — 语音活动检测
- [DeepSeek](https://www.deepseek.com/) — 大模型 API
- [火山引擎豆包 TTS](https://www.volcengine.com/product/tts) — 语音合成
- [customtkinter](https://github.com/TomSchimansky/CustomTkinter) — 现代化 GUI 框架
