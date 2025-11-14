# FireRedAsr-Streaming

基于 [FireRedASR](https://github.com/FireRedTeam/FireRedASR) 的低延迟实时语音识别系统（支持中英文语音识别）

A low-latency realtime ASR based on [FireRedASR](https://github.com/FireRedTeam/FireRedASR) (a SOTA ASR model for Chinese and English speech recognizing)

## 目录 / Table of Contents

- [功能特性](#功能特性)
- [系统架构](#系统架构)
- [快速开始](#快速开始)
- [使用方法](#使用方法)
- [API 文档](#api-文档)
- [浏览器兼容性](#浏览器兼容性)
- [已知问题和限制](#已知问题和限制)
- [性能优化](#性能优化)
- [故障排除](#故障排除)

## 功能特性

### 核心功能
- ✅ **实时语音识别**: 基于 FireRedASR 引擎的低延迟实时语音转文字
- ✅ **网页界面**: 通过浏览器访问，无需安装客户端
- ✅ **WebSocket 通信**: 实时双向通信，支持音频流传输
- ✅ **多会话管理**: 支持多个客户端同时使用（最多 10 个并发会话）
- ✅ **自动会话清理**: 超时会话自动清理，优化资源使用
- ✅ **错误处理**: 完善的错误处理和用户提示机制

### 技术特性
- 🎤 **音频采集**: 使用 Web Audio API 采集麦克风音频
- 🔄 **自动重连**: WebSocket 连接断开时自动重连
- 📊 **实时显示**: 识别结果实时更新显示
- 🎯 **VAD 检测**: 语音活动检测，自动分句
- ⚡ **低延迟**: 优化的音频处理和传输，延迟低至 100ms

## 系统架构

### 工作原理

本系统利用 Transformer Decoder 的自回归预测机制，在说话句子结束之前就开始输入音频数据到模型中，从而实现低延迟的实时识别。

```
┌─────────────────────────────────────────────────────────────┐
│                         浏览器端                              │
│  ┌──────────────────────────────────────────────────────┐   │
│  │              前端网页 (HTML/CSS/JS)                   │   │
│  │  ┌────────────┐  ┌──────────────┐  ┌─────────────┐  │   │
│  │  │ 麦克风采集  │  │ WebSocket客户端│  │  UI控制器   │  │   │
│  │  │ (Web Audio)│  │               │  │             │  │   │
│  │  └─────┬──────┘  └──────┬───────┘  └──────┬──────┘  │   │
│  │        │                │                 │          │   │
│  │        └────────────────┼─────────────────┘          │   │
│  └─────────────────────────┼────────────────────────────┘   │
└────────────────────────────┼─────────────────────────────────┘
                             │ WebSocket (音频数据 + 控制消息)
                             │
┌────────────────────────────┼─────────────────────────────────┐
│                  后端服务器 (Python)                          │
│  ┌─────────────────────────┼────────────────────────────┐   │
│  │         Flask + Flask-SocketIO                        │   │
│  │  ┌──────────────────────▼───────────────────────┐    │   │
│  │  │         WebSocket 服务端                      │    │   │
│  │  │  ┌──────────────┐  ┌──────────────────────┐  │    │   │
│  │  │  │ 连接管理器    │  │  音频数据处理器       │  │    │   │
│  │  │  └──────────────┘  └──────────┬───────────┘  │    │   │
│  │  └────────────────────────────────┼──────────────┘    │   │
│  │                                   │                   │   │
│  │  ┌────────────────────────────────▼──────────────┐   │   │
│  │  │      RealtimeSpeechRecognizer                  │   │   │
│  │  │  ┌──────────────┐  ┌──────────────────────┐   │   │   │
│  │  │  │SpeechDetector│  │ FireRedAsrStreaming  │   │   │   │
│  │  │  │    (VAD)     │  │   (ASR Engine)       │   │   │   │
│  │  │  └──────────────┘  └──────────────────────┘   │   │   │
│  │  └────────────────────────────────────────────────┘   │   │
│  └───────────────────────────────────────────────────────┘   │
└──────────────────────────────────────────────────────────────┘
```

## 快速开始

### 环境要求

- Python 3.8+
- 支持的浏览器：Chrome、Firefox、Safari、Edge（最新版本）
- 麦克风设备
- 至少 4GB 内存（推荐 8GB）
- **HTTPS 环境**（生产环境必需，开发环境可使用 localhost）

### 安装依赖

```bash
# 安装 Python 依赖
pip install -r requirements.txt
```

### 下载预训练模型

确保 `pretrained_models` 目录包含以下文件：
- `model.pth.tar` - FireRedASR 模型文件
- `dict.txt` - 词典文件
- `train_bpe1000.model` - BPE 分词模型
- `cmvn.ark` / `cmvn.txt` - CMVN 归一化文件
- `silero_vad.onnx` - VAD 模型文件
- `configuration.json` - 配置文件

### 启动服务

#### 方式一：HTTP 模式（仅限 localhost 开发）

```bash
# 启动 HTTP WebSocket 服务器
python app.py
```

服务器将在 `http://localhost:5000` 启动。

**注意**: HTTP 模式只能在 localhost 使用，生产环境必须使用 HTTPS。

#### 方式二：HTTPS 模式（推荐）

```bash
# 快速启动 HTTPS 服务器（自动生成自签名证书）
chmod +x start_https.sh
./start_https.sh
```

或手动生成证书：

```bash
# 1. 生成自签名证书
mkdir -p certs
openssl req -x509 -newkey rsa:4096 -nodes \
  -out certs/cert.pem \
  -keyout certs/key.pem \
  -days 365 \
  -subj "/C=CN/ST=Beijing/L=Beijing/O=Dev/OU=Dev/CN=localhost"

# 2. 启动 HTTPS 服务器
python app_https.py
```

服务器将在 `https://localhost:5000` 启动。

**注意**: 浏览器会显示安全警告（因为是自签名证书），点击"高级" → "继续访问"即可。

### 访问网页界面

#### HTTP 模式（开发环境）
```
http://localhost:5000
```

#### HTTPS 模式（推荐）
```
https://localhost:5000
```

### 检查浏览器兼容性

访问浏览器检查页面，确认您的浏览器支持所有必需功能：
```
http://localhost:5000/browser-check
或
https://localhost:5000/browser-check
```

## 使用方法

### 网页界面使用

1. **连接服务器**
   - 打开网页后，系统会自动连接到 WebSocket 服务器
   - 连接状态显示在页面顶部

2. **开始录音**
   - 点击"开始录音"按钮
   - 浏览器会请求麦克风权限，请允许访问
   - 录音状态会显示为"录音中"

3. **查看识别结果**
   - 说话时，识别结果会实时显示在结果区域
   - 每个句子会显示三种状态：
     - 🟡 **开始** (begin): 检测到语音开始
     - 🔵 **识别中** (changed): 正在识别，文本会实时更新
     - 🟢 **完成** (end): 句子识别完成

4. **停止录音**
   - 点击"停止录音"按钮停止音频采集
   - 麦克风资源会被释放

5. **清除记录**
   - 点击"清除记录"按钮清空识别结果
   - 不会影响当前的录音状态

### Python API 使用

#### 基本用法

```python
from realtime_fireredasr import RealtimeSpeechRecognizer

# 创建实时语音识别器实例
asr = RealtimeSpeechRecognizer(
    model_dir="pretrained_models",  # 模型目录
    use_gpu=False,                  # 是否使用 GPU
    sample_rate=16000,              # 音频采样率
    silence_duration_s=0.4,         # VAD 静音时长阈值
    transcribe_interval=1.0,        # 转录间隔（秒）
)

# 识别循环
stream = open_stream(filename)
while True:
    data = stream.read(1600)  # 读取 100ms 音频数据（1600 字节）
    if data == b"":
        break
    results = asr.recognize(data)
    if len(results) > 0:
        print(results)
```

#### 识别结果格式

```python
{
    "type": "begin" | "changed" | "end",  # 结果类型
    "id": 0,                               # 句子 ID
    "text": "识别的文本" | None,           # 识别文本
    "ts": 1.5,                             # 时间戳（秒）
    "latency": 0.015                       # 推理延迟（秒）
}
```

#### 性能示例

在 Tesla T4 GPU 上测试：
```
[{'type': 'begin', 'id': 0, 'text': None, 'ts': 0.672, 'latency': 0.0}]
[{'type': 'changed', 'id': 0, 'text': '甚至出现交', 'ts': 1.664, 'latency': 4.238}]
[{'type': 'changed', 'id': 0, 'text': '甚至出现交易几乎停', 'ts': 2.656, 'latency': 0.265}]
[{'type': 'changed', 'id': 0, 'text': '甚至出现交易几乎停滞的情况', 'ts': 3.648, 'latency': 0.222}]
[{'type': 'end', 'id': 0, 'text': '甚至出现交易几乎停滞的情况', 'ts': 4.128, 'latency': 0.117}]
```

**注意**: 句子结束时的识别延迟仅为 117ms，而传统的完整句子识别需要约 400ms。

## API 文档

### WebSocket API

#### 客户端 → 服务端消息

**1. 音频数据消息**
```json
{
  "type": "audio_data",
  "data": "<base64编码的音频数据>"
}
```

**2. 开始录音**
```json
{
  "type": "start_recording"
}
```

**3. 停止录音**
```json
{
  "type": "stop_recording"
}
```

#### 服务端 → 客户端消息

**1. 识别结果**
```json
{
  "type": "begin" | "changed" | "end",
  "id": 0,
  "text": "识别文本",
  "ts": 1.5,
  "latency": 0.015
}
```

**2. 状态消息**
```json
{
  "type": "status",
  "status": "connected" | "recording" | "stopped",
  "message": "状态描述"
}
```

**3. 错误消息**
```json
{
  "type": "error",
  "code": "ERROR_CODE",
  "message": "错误描述"
}
```

### HTTP API

#### GET /api/status
获取服务器状态

**响应**:
```json
{
  "status": "ok",
  "session_count": 2,
  "max_sessions": 10,
  "session_timeout": 1800
}
```

#### GET /api/sessions
获取当前所有会话信息

**响应**:
```json
{
  "status": "ok",
  "count": 2,
  "sessions": [
    {
      "sid": "session_id",
      "is_recording": true,
      "created_at": "2024-01-01T00:00:00",
      "last_activity": "2024-01-01T00:05:00",
      "inactive_duration": 300.5
    }
  ]
}
```

#### GET /api/statistics
获取服务器统计信息

**响应**:
```json
{
  "status": "ok",
  "statistics": {
    "current_sessions": 2,
    "max_sessions": 10,
    "total_created": 15,
    "total_removed": 13,
    "peak_concurrent": 5,
    "session_timeout": 1800
  }
}
```

## 浏览器兼容性

### 支持的浏览器

| 浏览器 | 最低版本 | 推荐版本 | 备注 |
|--------|---------|---------|------|
| Chrome | 74+ | 最新版 | 完全支持，推荐使用 |
| Firefox | 76+ | 最新版 | 完全支持 |
| Safari | 14.1+ | 最新版 | 支持，但性能略低 |
| Edge | 79+ | 最新版 | 完全支持（基于 Chromium）|

### 功能要求

- **Web Audio API**: 用于音频采集和处理
- **WebSocket / Socket.IO**: 用于实时通信
- **getUserMedia API**: 用于访问麦克风
- **AudioWorklet** (可选): 用于低延迟音频处理

### 注意事项

1. **HTTPS 要求**: 
   - 生产环境必须使用 HTTPS 才能访问麦克风
   - 开发环境可以使用 `localhost` 或 `127.0.0.1`（HTTP 也可以）
   - 详细配置请参考 [HTTPS_SETUP_GUIDE.md](HTTPS_SETUP_GUIDE.md)

2. **麦克风权限**: 首次使用时需要用户授权麦克风访问

3. **浏览器限制**: 某些浏览器可能限制后台标签页的音频采集

## 已知问题和限制

### 当前限制

1. **并发会话限制**
   - 最大并发会话数: 10 个
   - 超过限制时新连接会被拒绝
   - 建议: 根据服务器资源调整 `max_sessions` 参数

2. **会话超时**
   - 默认超时时间: 30 分钟（1800 秒）
   - 超时后会话会被自动清理
   - 建议: 长时间使用时定期发送音频数据保持会话活跃

3. **音频格式要求**
   - 采样率: 16000 Hz（固定）
   - 声道数: 1（单声道）
   - 位深度: 16 bit PCM
   - 数据块大小: 1600 字节（100ms）

4. **内存使用**
   - 每个会话约占用 500MB 内存
   - 建议服务器至少有 8GB 内存

5. **网络要求**
   - 上行带宽: 约 16KB/s 每用户
   - 延迟: 建议 < 100ms
   - 稳定性: 需要稳定的网络连接

### 已知问题

1. **Safari 浏览器**
   - 问题: AudioWorklet 支持不完整，会回退到 ScriptProcessorNode
   - 影响: 音频处理延迟略高（约 50-100ms）
   - 解决方案: 使用 Chrome 或 Firefox 以获得最佳性能

2. **移动设备**
   - 问题: 移动浏览器的音频采集可能受到系统限制
   - 影响: 后台运行时可能停止采集
   - 解决方案: 保持应用在前台运行

3. **网络不稳定**
   - 问题: 网络波动可能导致音频数据丢失
   - 影响: 识别结果可能不完整
   - 解决方案: 系统会自动重连，但丢失的音频无法恢复

4. **首次识别延迟**
   - 问题: 第一次识别时延迟较高（约 4 秒）
   - 原因: 模型初始化和预热
   - 影响: 仅影响第一个句子
   - 解决方案: 这是正常现象，后续识别会恢复正常延迟

### 不支持的功能

- ❌ 离线识别（需要服务器连接）
- ❌ 音频文件上传识别（仅支持实时麦克风输入）
- ❌ 多语言切换（当前仅支持中英文混合）
- ❌ 说话人识别
- ❌ 情感分析

## 性能优化

### 服务器端优化

1. **使用 GPU 加速**
   ```python
   session_manager = SessionManager(
       model_dir="pretrained_models",
       use_gpu=True,  # 启用 GPU
       max_sessions=10
   )
   ```

2. **调整会话参数**
   ```python
   session_manager = SessionManager(
       max_sessions=20,        # 增加最大会话数
       session_timeout=3600    # 延长超时时间到 1 小时
   )
   ```

3. **生产环境部署**
   ```bash
   # 使用 Gunicorn + Eventlet
   gunicorn --worker-class eventlet -w 1 --bind 0.0.0.0:5000 app:app
   ```

4. **使用 Nginx 反向代理**
   ```nginx
   location / {
       proxy_pass http://localhost:5000;
       proxy_http_version 1.1;
       proxy_set_header Upgrade $http_upgrade;
       proxy_set_header Connection "upgrade";
   }
   ```

### 客户端优化

1. **音频缓冲优化**
   - 系统已优化为 100ms 缓冲（1600 字节）
   - 平衡了延迟和网络效率

2. **使用 AudioWorklet**
   - 现代浏览器会自动使用 AudioWorklet
   - 比 ScriptProcessorNode 延迟更低

3. **网络优化**
   - 使用 WebSocket 压缩（已启用）
   - 音频数据使用 Base64 编码传输

## 故障排除

### 常见问题

**Q: 浏览器显示"浏览器不支持音频采集"**
- 访问 `/browser-check` 页面检查浏览器兼容性
- 确保使用最新版本的浏览器（Chrome 90+、Firefox 88+、Safari 14+、Edge 90+）
- 确保使用 HTTPS 或 localhost 访问
- 查看详细解决方案：[BROWSER_FIX_GUIDE.md](BROWSER_FIX_GUIDE.md)

**Q: 无法连接到服务器**
- 检查服务器是否已启动（`python app.py` 或 `python app_https.py`）
- 检查防火墙是否允许 5000 端口
- 检查浏览器控制台是否有错误信息

**Q: 麦克风权限被拒绝**
- 在浏览器设置中允许网站访问麦克风
- 刷新页面重新请求权限
- 确保使用 HTTPS 或 localhost
- 详细说明：[HTTPS_SETUP_GUIDE.md](HTTPS_SETUP_GUIDE.md)

**Q: 识别结果不准确**
- 确保麦克风质量良好
- 减少环境噪音
- 说话清晰，语速适中
- 检查麦克风音量设置

**Q: 连接频繁断开**
- 检查网络连接稳定性
- 检查服务器资源使用情况
- 查看服务器日志了解详细错误

**Q: 识别延迟很高**
- 首次识别延迟较高是正常现象
- 考虑使用 GPU 加速
- 检查网络延迟
- 减少并发会话数

### 日志查看

服务器日志会显示详细的运行信息：
```bash
# 启动服务器时会看到类似输出
INFO - 会话管理器初始化完成 - 最大会话数: 10, 超时: 1800秒
INFO - 后台会话清理任务已启动
INFO - 启动 WebSocket 服务器...
INFO - 访问 http://localhost:5000 使用语音识别服务
```

### 获取帮助

如果遇到问题：
1. 查看浏览器控制台（F12）的错误信息
2. 查看服务器终端的日志输出
3. 检查 [已知问题和限制](#已知问题和限制) 部分
4. 参考 [API 文档](#api-文档) 了解错误代码含义

## 生产环境部署

### 快速部署（推荐）

使用自动化部署脚本：

```bash
# 1. 修改配置
nano deploy_production.sh
# 修改 DOMAIN 和 EMAIL 变量

# 2. 运行部署脚本
sudo chmod +x deploy_production.sh
sudo ./deploy_production.sh
```

脚本会自动完成：
- 安装系统依赖（Nginx、Certbot、Supervisor）
- 配置 Python 虚拟环境
- 获取 Let's Encrypt SSL 证书
- 配置 Nginx 反向代理
- 配置 Supervisor 进程管理
- 设置证书自动续期

### 手动部署

详细的部署步骤请参考：
- [HTTPS_SETUP_GUIDE.md](HTTPS_SETUP_GUIDE.md) - HTTPS 配置指南
- [nginx.conf.example](nginx.conf.example) - Nginx 配置示例
- [gunicorn_config.py](gunicorn_config.py) - Gunicorn 配置

#### 基本步骤

1. **安装依赖**
```bash
sudo apt install nginx certbot python3-certbot-nginx supervisor
pip install gunicorn eventlet
```

2. **获取 SSL 证书**
```bash
sudo certbot certonly --nginx -d your-domain.com
```

3. **配置 Nginx**
```bash
sudo cp nginx.conf.example /etc/nginx/sites-available/asr
sudo ln -s /etc/nginx/sites-available/asr /etc/nginx/sites-enabled/
sudo nginx -t
sudo systemctl reload nginx
```

4. **启动应用**
```bash
gunicorn -c gunicorn_config.py app:app
```

5. **配置 Supervisor**（可选，用于进程管理）
```bash
sudo nano /etc/supervisor/conf.d/asr.conf
sudo supervisorctl reread
sudo supervisorctl update
```

### 部署架构

```
Internet
    ↓
Nginx (HTTPS, Port 443)
    ↓
Gunicorn + Eventlet (Port 5000)
    ↓
Flask + Flask-SocketIO
    ↓
RealtimeSpeechRecognizer
```

### 性能建议

- **CPU**: 4 核以上
- **内存**: 8GB 以上（每个会话约 500MB）
- **GPU**: 可选，显著提升性能
- **带宽**: 上行 16KB/s × 并发用户数
- **并发**: 建议不超过 10 个同时会话

## 开发文档

### 项目结构

```
.
├── app.py                      # Flask 应用和 WebSocket 服务器
├── session_manager.py          # 会话管理器
├── realtime_fireredasr.py     # 实时语音识别引擎封装
├── speech_detector.py          # VAD 语音检测
├── vad.py                      # VAD 模型接口
├── static/
│   ├── app.js                 # 前端 JavaScript
│   └── style.css              # 前端样式
├── templates/
│   └── index.html             # 前端 HTML
├── pretrained_models/         # 预训练模型文件
└── requirements.txt           # Python 依赖

```

### 代码注释

所有核心代码文件都包含详细的中文注释，包括：
- 模块说明
- 类和函数文档字符串
- 参数说明
- 返回值说明
- 异常说明

### 测试

```bash
# 运行单元测试
python test_session_manager.py
python test_websocket_server.py

# 运行端到端测试
python test_e2e_integration.py

# 运行性能测试
python test_performance.py
```

## 许可证

请参考项目许可证文件。

## 致谢

本项目基于 [FireRedASR](https://github.com/FireRedTeam/FireRedASR) 构建，感谢 FireRedTeam 提供优秀的语音识别模型。
