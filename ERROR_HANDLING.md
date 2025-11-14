# 错误处理和状态管理文档

## 概述

本文档描述了后端 WebSocket 服务器的错误处理和状态管理机制。

## 音频数据验证

### 验证规则

1. **数据类型验证**: 音频数据必须是字符串类型（Base64 编码）
2. **非空验证**: 音频数据不能为空或仅包含空白字符
3. **Base64 格式验证**: 数据必须是有效的 Base64 编码
4. **大小限制**: 
   - 最小: 100 字节
   - 最大: 10240 字节 (10KB)
5. **格式验证**: 数据长度必须为偶数（16位 PCM 格式要求）

### 错误代码

- `AUDIO_VALIDATION_FAILED`: 音频数据验证失败
- `AUDIO_PROCESSING_FAILED`: 音频处理过程中出错
- `EMPTY_AUDIO_DATA`: 音频数据为空

## 会话管理

### 会话超时机制

- **超时时间**: 默认 1800 秒（30 分钟）
- **清理策略**: 
  - 创建新会话时自动清理超时会话
  - 后台线程每 5 分钟执行一次定期清理
- **不活跃判定**: 基于最后活动时间（last_activity）

### 并发会话限制

- **最大会话数**: 默认 10 个
- **超限处理**: 返回错误码 `SESSION_LIMIT_EXCEEDED`
- **错误消息**: "服务器繁忙，当前会话数已达上限 (N)"

## 标准化错误消息格式

所有错误消息遵循统一格式：

```json
{
  "type": "error",
  "code": "ERROR_CODE",
  "message": "详细错误描述"
}
```

### 错误代码列表

| 错误代码 | 描述 | 触发条件 |
|---------|------|---------|
| `SESSION_LIMIT_EXCEEDED` | 会话数量超限 | 并发会话数达到上限 |
| `CONNECTION_FAILED` | 连接失败 | 服务器内部错误导致连接失败 |
| `SESSION_NOT_FOUND` | 会话不存在 | 使用无效的会话 ID |
| `INVALID_MESSAGE_FORMAT` | 消息格式错误 | 消息不是 dict 类型 |
| `MISSING_MESSAGE_TYPE` | 缺少消息类型 | 消息缺少 type 字段 |
| `EMPTY_AUDIO_DATA` | 音频数据为空 | audio_data 字段为空 |
| `AUDIO_VALIDATION_FAILED` | 音频验证失败 | 音频数据不符合验证规则 |
| `AUDIO_PROCESSING_FAILED` | 音频处理失败 | 识别引擎处理出错 |
| `START_RECORDING_FAILED` | 启动录音失败 | 启动录音时出错 |
| `STOP_RECORDING_FAILED` | 停止录音失败 | 停止录音时出错 |
| `UNKNOWN_MESSAGE_TYPE` | 未知消息类型 | 不支持的消息类型 |
| `INTERNAL_ERROR` | 内部错误 | 未预期的服务器错误 |

## 状态消息格式

状态消息格式：

```json
{
  "type": "status",
  "status": "connected|recording|stopped",
  "message": "状态描述",
  "session_count": 1  // 可选，仅在连接时返回
}
```

## 监控端点

### GET /api/status

返回服务器状态信息：

```json
{
  "status": "ok",
  "session_count": 3,
  "max_sessions": 10,
  "session_timeout": 1800
}
```

### GET /api/sessions

返回所有会话信息：

```json
{
  "status": "ok",
  "count": 3,
  "sessions": [
    {
      "sid": "session_id_1",
      "is_recording": true,
      "created_at": "2025-11-13T10:30:00",
      "last_activity": "2025-11-13T10:35:00",
      "inactive_duration": 120.5
    }
  ]
}
```

## 后台任务

### 会话清理任务

- **执行频率**: 每 5 分钟
- **执行内容**: 清理所有超时会话
- **线程类型**: 守护线程（daemon thread）
- **日志记录**: 记录清理的会话数量

## 日志级别

- **INFO**: 正常操作（连接、断开、会话创建/移除）
- **WARNING**: 异常情况但不影响服务（无效消息、会话不存在）
- **ERROR**: 错误情况（验证失败、处理失败）
- **DEBUG**: 详细调试信息（识别结果、音频数据大小）

## 最佳实践

1. **客户端重连**: 收到 `SESSION_NOT_FOUND` 错误时应重新连接
2. **错误处理**: 根据错误代码采取不同的处理策略
3. **超时管理**: 保持定期发送音频数据以避免会话超时
4. **资源清理**: 断开连接时会自动清理会话资源
