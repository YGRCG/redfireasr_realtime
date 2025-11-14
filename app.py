#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
WebSocket 服务器应用
提供基于网页的实时语音识别服务

本模块实现了基于 Flask 和 Flask-SocketIO 的 WebSocket 服务器，
用于处理客户端的实时语音识别请求。

主要功能：
1. WebSocket 连接管理：处理客户端连接、断开和消息
2. 会话管理：为每个客户端创建和管理识别会话
3. 音频数据处理：接收音频数据并调用识别引擎
4. 结果推送：将识别结果实时推送给客户端
5. 错误处理：处理各种错误情况并返回友好的错误信息
6. HTTP API：提供状态查询和统计信息接口

技术栈：
- Flask: Web 框架
- Flask-SocketIO: WebSocket 支持
- Eventlet: 异步 I/O
- SessionManager: 会话管理

使用方法：
    python app.py

访问地址：
    http://localhost:5000

作者: FireRedASR Team
版本: 1.0
"""

from flask import Flask, render_template, send_from_directory, request
from flask_socketio import SocketIO, emit, disconnect
from flask_cors import CORS
import logging
import os
import threading
import time
from session_manager import SessionManager

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# 创建 Flask 应用
app = Flask(__name__, 
            static_folder='static',
            template_folder='templates')

# 配置
app.config['SECRET_KEY'] = 'your-secret-key-here'  # 生产环境应使用环境变量

# 启用 CORS
CORS(app, resources={r"/*": {"origins": "*"}})

# 创建 SocketIO 实例（优化配置）
socketio = SocketIO(
    app,
    cors_allowed_origins="*",
    async_mode='eventlet',
    logger=True,
    engineio_logger=True,
    # 性能优化配置
    ping_timeout=60,  # ping超时时间
    ping_interval=25,  # ping间隔
    max_http_buffer_size=1024 * 1024,  # 最大HTTP缓冲区大小 1MB
    compression_threshold=1024,  # 压缩阈值
    # 启用消息压缩以减少带宽
    compression=True
)

# 创建会话管理器
session_manager = SessionManager(
    model_dir="pretrained_models",
    use_gpu=True,
    max_sessions=10,
    session_timeout=1800  # 30 分钟
)


# 后台清理任务
def cleanup_task():
    """
    后台任务：定期清理超时会话
    每 5 分钟执行一次
    """
    while True:
        try:
            time.sleep(300)  # 5 分钟
            logger.info("执行定期会话清理...")
            cleaned_count = session_manager.cleanup_all_timeout_sessions()
            if cleaned_count > 0:
                logger.info(f"定期清理完成，清理了 {cleaned_count} 个超时会话")
        except Exception as e:
            logger.error(f"定期清理任务出错: {str(e)}", exc_info=True)


# 启动后台清理线程
cleanup_thread = threading.Thread(target=cleanup_task, daemon=True)
cleanup_thread.start()
logger.info("后台会话清理任务已启动")


# WebSocket 事件处理器

@socketio.on('connect')
def handle_connect():
    """处理客户端连接"""
    logger.info(f'客户端已连接: {request.sid}')
    
    try:
        # 创建会话
        session_manager.create_session(request.sid)
        
        # 发送连接成功消息
        emit('status', {
            'type': 'status',
            'status': 'connected', 
            'message': '已连接到服务器',
            'session_count': session_manager.get_session_count()
        })
        
        logger.info(f'会话创建成功: {request.sid}')
        
    except RuntimeError as e:
        # 会话数量限制错误
        logger.error(f'创建会话失败（资源限制）: {str(e)}')
        emit('error', {
            'type': 'error',
            'code': 'SESSION_LIMIT_EXCEEDED',
            'message': str(e)
        })
        disconnect()
        
    except Exception as e:
        # 其他未预期的错误
        logger.error(f'连接处理失败: {str(e)}', exc_info=True)
        emit('error', {
            'type': 'error',
            'code': 'CONNECTION_FAILED',
            'message': '服务器错误，无法建立连接'
        })
        disconnect()


@socketio.on('disconnect')
def handle_disconnect():
    """处理客户端断开连接"""
    logger.info(f'客户端已断开: {request.sid}')
    
    # 移除会话
    session_manager.remove_session(request.sid)


@socketio.on('message')
def handle_message(data):
    """处理客户端消息"""
    logger.info(f'收到消息: {request.sid} - {type(data)}')
    
    try:
        # 验证消息格式
        if not isinstance(data, dict):
            logger.warning(f'无效的消息格式: {type(data)}')
            emit('error', {
                'type': 'error',
                'code': 'INVALID_MESSAGE_FORMAT',
                'message': f'消息格式错误，期望 dict，实际 {type(data).__name__}'
            })
            return
        
        # 获取会话
        session = session_manager.get_session(request.sid)
        if not session:
            logger.error(f'会话不存在: {request.sid}')
            emit('error', {
                'type': 'error',
                'code': 'SESSION_NOT_FOUND',
                'message': '会话不存在，请重新连接'
            })
            return
        
        # 获取消息类型
        message_type = data.get('type')
        if not message_type:
            logger.warning('消息缺少 type 字段')
            emit('error', {
                'type': 'error',
                'code': 'MISSING_MESSAGE_TYPE',
                'message': '消息缺少 type 字段'
            })
            return
        
        logger.info(f'消息类型: {message_type}')
        
        # 处理不同类型的消息
        if message_type == 'audio_data':
            # 处理音频数据
            audio_data = data.get('data')
            if not audio_data:
                logger.warning('音频数据为空')
                emit('error', {
                    'type': 'error',
                    'code': 'EMPTY_AUDIO_DATA',
                    'message': '音频数据为空'
                })
                return
            
            try:
                # 调用会话处理音频数据
                results = session.process_audio(audio_data)
                
                # 将识别结果发送回客户端
                for result in results:
                    emit('result', result)
                    logger.debug(f'发送识别结果: {result}')
                
            except ValueError as e:
                # 音频数据格式或验证错误
                logger.error(f'音频数据验证失败: {str(e)}')
                emit('error', {
                    'type': 'error',
                    'code': 'AUDIO_VALIDATION_FAILED',
                    'message': str(e)
                })
            except Exception as e:
                # 其他处理错误
                logger.error(f'音频处理失败: {str(e)}', exc_info=True)
                emit('error', {
                    'type': 'error',
                    'code': 'AUDIO_PROCESSING_FAILED',
                    'message': f'音频处理失败: {str(e)}'
                })
                
        elif message_type == 'start_recording':
            try:
                session.start_recording()
                emit('status', {
                    'type': 'status',
                    'status': 'recording', 
                    'message': '开始录音'
                })
            except Exception as e:
                logger.error(f'启动录音失败: {str(e)}')
                emit('error', {
                    'type': 'error',
                    'code': 'START_RECORDING_FAILED',
                    'message': f'启动录音失败: {str(e)}'
                })
                
        elif message_type == 'stop_recording':
            try:
                session.stop_recording()
                emit('status', {
                    'type': 'status',
                    'status': 'stopped', 
                    'message': '停止录音'
                })
            except Exception as e:
                logger.error(f'停止录音失败: {str(e)}')
                emit('error', {
                    'type': 'error',
                    'code': 'STOP_RECORDING_FAILED',
                    'message': f'停止录音失败: {str(e)}'
                })
                
        else:
            logger.warning(f'未知消息类型: {message_type}')
            emit('error', {
                'type': 'error',
                'code': 'UNKNOWN_MESSAGE_TYPE',
                'message': f'未知消息类型: {message_type}'
            })
            
    except Exception as e:
        logger.error(f'处理消息时出错: {str(e)}', exc_info=True)
        emit('error', {
            'type': 'error',
            'code': 'INTERNAL_ERROR',
            'message': f'服务器内部错误: {str(e)}'
        })


@socketio.on('error')
def handle_error(e):
    """处理 WebSocket 错误"""
    logger.error(f'WebSocket 错误: {str(e)}', exc_info=True)


# HTTP 路由

@app.route('/')
def index():
    """主页路由"""
    return render_template('index.html')


@app.route('/browser-check')
def browser_check():
    """浏览器兼容性检查页面"""
    return render_template('browser-check.html')


@app.route('/static/<path:path>')
def send_static(path):
    """静态文件服务"""
    return send_from_directory('static', path)


@app.route('/api/status')
def api_status():
    """
    API 状态端点
    返回服务器和会话状态信息
    """
    try:
        return {
            'status': 'ok',
            'session_count': session_manager.get_session_count(),
            'max_sessions': session_manager.max_sessions,
            'session_timeout': session_manager.session_timeout
        }, 200
    except Exception as e:
        logger.error(f'获取状态失败: {str(e)}')
        return {
            'status': 'error',
            'message': str(e)
        }, 500


@app.route('/api/sessions')
def api_sessions():
    """
    会话列表端点
    返回当前所有会话的信息
    """
    try:
        session_ids = session_manager.get_all_session_ids()
        sessions_info = []
        
        for sid in session_ids:
            info = session_manager.get_session_info(sid)
            if info:
                sessions_info.append(info)
        
        return {
            'status': 'ok',
            'count': len(sessions_info),
            'sessions': sessions_info
        }, 200
    except Exception as e:
        logger.error(f'获取会话列表失败: {str(e)}')
        return {
            'status': 'error',
            'message': str(e)
        }, 500


@app.route('/api/statistics')
def api_statistics():
    """
    统计信息端点
    返回服务器性能和会话统计信息
    """
    try:
        stats = session_manager.get_statistics()
        return {
            'status': 'ok',
            'statistics': stats
        }, 200
    except Exception as e:
        logger.error(f'获取统计信息失败: {str(e)}')
        return {
            'status': 'error',
            'message': str(e)
        }, 500


@app.errorhandler(404)
def not_found(error):
    """404 错误处理"""
    return {'error': 'Not found'}, 404


@app.errorhandler(500)
def internal_error(error):
    """500 错误处理"""
    logger.error(f'内部服务器错误: {str(error)}', exc_info=True)
    return {'error': 'Internal server error'}, 500


if __name__ == '__main__':
    # 确保必要的目录存在
    os.makedirs('static', exist_ok=True)
    os.makedirs('templates', exist_ok=True)
    
    logger.info('启动 WebSocket 服务器...')
    logger.info('访问 http://localhost:5000 使用语音识别服务')
    
    # 启动服务器
    socketio.run(
        app,
        host='0.0.0.0',
        port=5000,
        debug=True,
        use_reloader=False  # 避免在 eventlet 模式下重载问题
    )
