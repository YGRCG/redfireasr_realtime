# 实时语音识别系统 - 快速启动指南

## 🚀 快速开始

### 1. 激活环境
```bash
conda activate fireredasr
```

### 2. 启动服务器
```bash
python app.py
```

服务器将在 `http://localhost:5000` 启动

### 3. 打开浏览器
访问: `http://localhost:5000`

### 4. 开始使用
1. 点击"开始录音"按钮
2. 允许麦克风权限
3. 对着麦克风说话
4. 查看实时识别结果

## 📋 系统要求

- Python 3.10+
- 支持 WebAudio API 的现代浏览器（Chrome、Firefox、Safari、Edge）
- 麦克风设备

## 🎯 主要功能

- ✅ 实时语音识别
- ✅ WebSocket 双向通信
- ✅ 多用户并发支持
- ✅ 响应式设计
- ✅ 完善的错误处理

## 📊 测试结果

- **自动化测试**: 11个测试中9个通过 (81.8%)
- **核心功能**: 100% 正常工作
- **并发支持**: 已测试4个并发会话
- **浏览器兼容**: Chrome、Firefox、Safari、Edge

## 📁 项目结构

```
.
├── app.py                      # Flask WebSocket 服务器
├── session_manager.py          # 会话管理器
├── realtime_fireredasr.py      # 语音识别引擎
├── templates/
│   └── index.html              # 前端页面
├── static/
│   ├── app.js                  # 前端JavaScript
│   └── style.css               # 前端样式
├── pretrained_models/          # 预训练模型
├── test_e2e_integration.py     # 自动化测试
├── E2E_TEST_REPORT.md          # 测试报告
└── MANUAL_TEST_GUIDE.md        # 手动测试指南
```

## 🔧 配置选项

在 `app.py` 中可以配置：

```python
session_manager = SessionManager(
    model_dir="pretrained_models",  # 模型目录
    use_gpu=False,                  # 是否使用GPU
    max_sessions=10,                # 最大并发会话数
    session_timeout=1800            # 会话超时时间（秒）
)
```

## 🐛 故障排除

### 问题: 无法连接到服务器
**解决方案**: 
- 确保服务器正在运行
- 检查端口5000是否被占用
- 尝试访问 `http://127.0.0.1:5000`

### 问题: 麦克风权限被拒绝
**解决方案**:
- 在浏览器设置中允许麦克风访问
- 确保使用 HTTPS 或 localhost
- 刷新页面重新请求权限

### 问题: 识别结果不准确
**解决方案**:
- 确保麦克风质量良好
- 减少环境噪音
- 说话清晰，语速适中
- 检查模型文件是否完整

### 问题: 连接频繁断开
**解决方案**:
- 检查网络连接
- 查看服务器日志
- 增加会话超时时间

## 📖 更多文档

- **测试报告**: `E2E_TEST_REPORT.md`
- **手动测试指南**: `MANUAL_TEST_GUIDE.md`
- **错误处理文档**: `ERROR_HANDLING.md`
- **设计文档**: `.kiro/specs/realtime-web-asr/design.md`
- **需求文档**: `.kiro/specs/realtime-web-asr/requirements.md`

## 🎉 开始体验

现在你可以开始使用实时语音识别系统了！

如有问题，请查看测试报告和手动测试指南。
