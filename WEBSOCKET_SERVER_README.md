# WebSocket 服务器使用说明

## 概述

这是一个基于 Flask 和 Flask-SocketIO 的 WebSocket 服务器，用于提供实时语音识别服务。

## 安装依赖

```bash
pip install -r requirements.txt
```

## 启动服务器

```bash
python app.py
```

服务器将在 `http://localhost:5000` 上运行。

## 访问网页界面

在浏览器中打开 `http://localhost:5000` 即可访问语音识别界面。

## 功能特性

### 已实现功能（任务 1）

- ✅ Flask 应用和 Flask-SocketIO 集成
- ✅ WebSocket 连接处理（连接、断开、消息接收）
- ✅ CORS 配置
- ✅ 静态文件服务
- ✅ 基本的前端界面（HTML/CSS/JavaScript）
- ✅ 连接状态显示
- ✅ 控制按钮（开始录音、停止录音、清除记录）

### 待实现功能（后续任务）

- ⏳ 会话管理系统
- ⏳ 音频数据处理
- ⏳ 语音识别引擎集成
- ⏳ 实时识别结果推送
- ⏳ 错误处理和状态管理

## WebSocket 消息格式

### 客户端 → 服务端

**开始录音:**
```json
{
  "type": "start_recording"
}
```

**停止录音:**
```json
{
  "type": "stop_recording"
}
```

**音频数据:**
```json
{
  "type": "audio_data",
  "data": "<base64编码的音频数据>"
}
```

### 服务端 → 客户端

**状态消息:**
```json
{
  "status": "connected|recording|stopped",
  "message": "状态描述"
}
```

**识别结果:**
```json
{
  "type": "begin|changed|end",
  "id": 0,
  "text": "识别文本",
  "ts": 1.5,
  "latency": 0.012
}
```

**错误消息:**
```json
{
  "message": "错误描述"
}
```

## 测试

运行测试脚本验证服务器功能：

```bash
# 先启动服务器
python app.py

# 在另一个终端运行测试
python test_websocket_server.py
```

## 目录结构

```
.
├── app.py                      # Flask 应用主文件
├── static/                     # 静态文件目录
│   ├── style.css              # 样式文件
│   └── app.js                 # 前端 JavaScript
├── templates/                  # 模板目录
│   └── index.html             # 主页模板
└── test_websocket_server.py   # 测试脚本
```

## 浏览器兼容性

支持以下浏览器：
- Chrome (推荐)
- Firefox
- Safari
- Edge

## 注意事项

1. 确保端口 5000 未被占用
2. 生产环境应修改 `SECRET_KEY` 配置
3. 音频采集功能需要 HTTPS（本地开发除外）
4. 确保浏览器允许麦克风权限

## 故障排除

### 连接失败

- 检查服务器是否正在运行
- 检查防火墙设置
- 查看浏览器控制台错误信息

### 无法访问页面

- 确认访问地址正确：`http://localhost:5000`
- 检查 `templates` 和 `static` 目录是否存在
- 查看服务器日志输出

## 下一步

完成任务 1 后，接下来将实现：
- 任务 2: 会话管理系统
- 任务 3: 音频数据处理
- 任务 4: 错误处理和状态管理
