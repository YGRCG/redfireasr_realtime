#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
会话管理模块
管理多个客户端的语音识别会话

本模块提供了会话管理功能，包括：
1. 会话创建和销毁
2. 会话状态管理
3. 音频数据处理
4. 超时会话清理
5. 资源管理和优化

核心类：
- RecognitionSession: 单个识别会话，封装识别器和状态
- SessionManager: 会话管理器，管理所有会话的生命周期

设计要点：
- 每个会话独立的识别器实例，避免状态混乱
- 自动清理超时会话，防止资源泄漏
- 并发会话数限制，保证服务质量
- 详细的错误处理和日志记录

使用示例：
    # 创建会话管理器
    manager = SessionManager(
        model_dir="pretrained_models",
        use_gpu=False,
        max_sessions=10,
        session_timeout=1800
    )
    
    # 创建会话
    session = manager.create_session("client_id")
    
    # 处理音频
    results = session.process_audio(base64_audio_data)
    
    # 移除会话
    manager.remove_session("client_id")

作者: FireRedASR Team
版本: 1.0
"""

import logging
from datetime import datetime
from typing import Dict, List, Optional
import base64
from realtime_fireredasr import RealtimeSpeechRecognizer

logger = logging.getLogger(__name__)


class RecognitionSession:
    """
    识别会话类
    封装单个客户端的识别状态和处理逻辑
    """
    
    def __init__(self, sid: str, model_dir: str = "pretrained_models", use_gpu: bool = False):
        """
        初始化识别会话
        
        Args:
            sid: Socket ID
            model_dir: 模型目录路径
            use_gpu: 是否使用 GPU
        """
        self.sid = sid
        self.model_dir = model_dir
        self.use_gpu = use_gpu
        self.is_recording = False
        self.created_at = datetime.now()
        self.last_activity = datetime.now()
        
        # 初始化语音识别器
        try:
            self.recognizer = RealtimeSpeechRecognizer(
                model_dir=model_dir,
                use_gpu=use_gpu,
                sample_rate=16000,
                silence_duration_s=0.4,
                transcribe_interval=1.0
            )
            logger.info(f"会话 {sid} 的识别器初始化成功")
        except Exception as e:
            logger.error(f"会话 {sid} 的识别器初始化失败: {str(e)}")
            raise
    
    def process_audio(self, audio_data: str) -> List[dict]:
        """
        处理音频数据
        
        Args:
            audio_data: Base64 编码的音频数据
            
        Returns:
            识别结果列表
            
        Raises:
            ValueError: 音频数据格式错误或验证失败
        """
        self.last_activity = datetime.now()
        
        # 验证输入数据类型
        if not isinstance(audio_data, str):
            raise ValueError(f"音频数据类型错误: 期望 str，实际 {type(audio_data).__name__}")
        
        # 验证数据不为空
        if not audio_data or len(audio_data.strip()) == 0:
            raise ValueError("音频数据为空")
        
        try:
            # Base64 解码
            audio_bytes = base64.b64decode(audio_data)
            
            # 验证解码后的数据不为空
            if len(audio_bytes) == 0:
                raise ValueError("解码后的音频数据为空")
            
            # 验证音频数据大小（最小 100 字节，最大 10KB）
            if len(audio_bytes) < 100:
                raise ValueError(f"音频数据过小: {len(audio_bytes)} 字节，最小需要 100 字节")
            
            if len(audio_bytes) > 10 * 1024:
                raise ValueError(f"音频数据过大: {len(audio_bytes)} 字节，最大允许 10240 字节")
            
            # 验证音频数据长度是否为偶数（16位 PCM 要求）
            if len(audio_bytes) % 2 != 0:
                raise ValueError(f"音频数据长度必须为偶数（16位 PCM 格式要求），当前长度: {len(audio_bytes)}")
            
            # 调用识别器处理音频
            results = self.recognizer.recognize(audio_bytes)
            
            logger.debug(f"会话 {self.sid} 处理了 {len(audio_bytes)} 字节音频，返回 {len(results)} 个结果")
            
            return results
            
        except base64.binascii.Error as e:
            logger.error(f"会话 {self.sid} Base64 解码失败: {str(e)}")
            raise ValueError("音频数据 Base64 解码失败，请检查数据格式")
        except ValueError:
            # 重新抛出 ValueError，保持错误信息
            raise
        except Exception as e:
            logger.error(f"会话 {self.sid} 音频处理失败: {str(e)}", exc_info=True)
            raise ValueError(f"音频处理失败: {str(e)}")
    
    def start_recording(self):
        """开始录音"""
        self.is_recording = True
        self.last_activity = datetime.now()
        logger.info(f"会话 {self.sid} 开始录音")
    
    def stop_recording(self):
        """停止录音"""
        self.is_recording = False
        self.last_activity = datetime.now()
        logger.info(f"会话 {self.sid} 停止录音")
    
    def reset(self):
        """重置会话状态"""
        self.recognizer.model.clear_state()
        self.recognizer.sentence_id = 0
        self.recognizer.speech_state = False
        self.recognizer.sample_count = 0
        self.recognizer.next_transcribe_time = 0.0
        self.last_activity = datetime.now()
        logger.info(f"会话 {self.sid} 已重置")
    
    def get_inactive_duration(self) -> float:
        """
        获取会话的不活跃时长（秒）
        
        Returns:
            不活跃时长（秒）
        """
        return (datetime.now() - self.last_activity).total_seconds()


class SessionManager:
    """
    会话管理器类
    管理多个客户端的识别会话
    """
    
    def __init__(self, 
                 model_dir: str = "pretrained_models",
                 use_gpu: bool = False,
                 max_sessions: int = 10,
                 session_timeout: int = 1800):
        """
        初始化会话管理器
        
        Args:
            model_dir: 模型目录路径
            use_gpu: 是否使用 GPU
            max_sessions: 最大并发会话数
            session_timeout: 会话超时时间（秒），默认 30 分钟
        """
        self.model_dir = model_dir
        self.use_gpu = use_gpu
        self.max_sessions = max_sessions
        self.session_timeout = session_timeout
        self.sessions: Dict[str, RecognitionSession] = {}
        
        # 性能监控
        self.total_sessions_created = 0
        self.total_sessions_removed = 0
        self.peak_concurrent_sessions = 0
        
        logger.info(f"会话管理器初始化完成 - 最大会话数: {max_sessions}, 超时: {session_timeout}秒")
    
    def create_session(self, sid: str) -> RecognitionSession:
        """
        创建新会话（优化版本：更好的资源管理）
        
        Args:
            sid: Socket ID
            
        Returns:
            创建的会话对象
            
        Raises:
            RuntimeError: 超过最大会话数限制
        """
        # 清理超时会话
        self._cleanup_timeout_sessions()
        
        # 检查会话数限制
        if len(self.sessions) >= self.max_sessions:
            logger.warning(f"达到最大会话数限制: {self.max_sessions}")
            # 尝试强制清理最旧的不活跃会话
            self._cleanup_oldest_inactive_session()
            
            # 再次检查
            if len(self.sessions) >= self.max_sessions:
                raise RuntimeError(f"服务器繁忙，当前会话数已达上限 ({self.max_sessions})")
        
        # 如果会话已存在，先移除旧会话
        if sid in self.sessions:
            logger.warning(f"会话 {sid} 已存在，将被替换")
            self.remove_session(sid)
        
        # 创建新会话
        try:
            session = RecognitionSession(sid, self.model_dir, self.use_gpu)
            self.sessions[sid] = session
            
            # 更新统计信息
            self.total_sessions_created += 1
            if len(self.sessions) > self.peak_concurrent_sessions:
                self.peak_concurrent_sessions = len(self.sessions)
            
            logger.info(f"创建会话 {sid} - 当前会话数: {len(self.sessions)}/{self.max_sessions}")
            return session
        except Exception as e:
            logger.error(f"创建会话 {sid} 失败: {str(e)}")
            raise
    
    def get_session(self, sid: str) -> Optional[RecognitionSession]:
        """
        获取会话
        
        Args:
            sid: Socket ID
            
        Returns:
            会话对象，如果不存在则返回 None
        """
        session = self.sessions.get(sid)
        if session:
            logger.debug(f"获取会话 {sid}")
        else:
            logger.warning(f"会话 {sid} 不存在")
        return session
    
    def remove_session(self, sid: str):
        """
        移除会话（优化版本：显式清理资源）
        
        Args:
            sid: Socket ID
        """
        if sid in self.sessions:
            session = self.sessions.pop(sid)
            
            # 显式清理会话资源
            try:
                if hasattr(session, 'recognizer') and session.recognizer:
                    # 清理识别器状态
                    if hasattr(session.recognizer, 'model'):
                        session.recognizer.model.clear_state()
                    session.recognizer = None
            except Exception as e:
                logger.warning(f"清理会话 {sid} 资源时出错: {str(e)}")
            
            # 更新统计信息
            self.total_sessions_removed += 1
            
            logger.info(f"移除会话 {sid} - 剩余会话数: {len(self.sessions)}/{self.max_sessions}")
            
            # 显式删除对象
            del session
        else:
            logger.warning(f"尝试移除不存在的会话: {sid}")
    
    def _cleanup_timeout_sessions(self):
        """清理超时的会话"""
        timeout_sids = []
        current_time = datetime.now()
        
        for sid, session in list(self.sessions.items()):
            try:
                inactive_duration = session.get_inactive_duration()
                if inactive_duration > self.session_timeout:
                    timeout_sids.append(sid)
                    logger.info(f"会话 {sid} 超时 - 不活跃时长: {inactive_duration:.1f}秒")
            except Exception as e:
                logger.error(f"检查会话 {sid} 超时状态时出错: {str(e)}")
                # 如果检查出错，也将其标记为需要清理
                timeout_sids.append(sid)
        
        # 清理超时会话
        for sid in timeout_sids:
            try:
                logger.info(f"清理超时会话: {sid}")
                self.remove_session(sid)
            except Exception as e:
                logger.error(f"清理会话 {sid} 时出错: {str(e)}")
        
        if timeout_sids:
            logger.info(f"清理了 {len(timeout_sids)} 个超时会话，剩余会话数: {len(self.sessions)}")
    
    def get_session_count(self) -> int:
        """
        获取当前会话数
        
        Returns:
            当前会话数
        """
        return len(self.sessions)
    
    def get_all_session_ids(self) -> List[str]:
        """
        获取所有会话 ID
        
        Returns:
            会话 ID 列表
        """
        return list(self.sessions.keys())
    
    def cleanup_all_timeout_sessions(self):
        """
        手动触发清理所有超时会话
        
        Returns:
            清理的会话数量
        """
        initial_count = len(self.sessions)
        self._cleanup_timeout_sessions()
        cleaned_count = initial_count - len(self.sessions)
        return cleaned_count
    
    def get_session_info(self, sid: str) -> Optional[dict]:
        """
        获取会话信息
        
        Args:
            sid: Socket ID
            
        Returns:
            会话信息字典，如果会话不存在则返回 None
        """
        session = self.sessions.get(sid)
        if not session:
            return None
        
        return {
            'sid': session.sid,
            'is_recording': session.is_recording,
            'created_at': session.created_at.isoformat(),
            'last_activity': session.last_activity.isoformat(),
            'inactive_duration': session.get_inactive_duration()
        }
    
    def _cleanup_oldest_inactive_session(self):
        """
        清理最旧的不活跃会话（当达到会话限制时使用）
        """
        if not self.sessions:
            return
        
        # 找到最不活跃的会话
        oldest_sid = None
        max_inactive_duration = 0
        
        for sid, session in self.sessions.items():
            try:
                inactive_duration = session.get_inactive_duration()
                if inactive_duration > max_inactive_duration:
                    max_inactive_duration = inactive_duration
                    oldest_sid = sid
            except Exception as e:
                logger.error(f"检查会话 {sid} 不活跃时长时出错: {str(e)}")
        
        # 如果找到不活跃会话（超过5分钟），清理它
        if oldest_sid and max_inactive_duration > 300:
            logger.info(f"强制清理最不活跃会话 {oldest_sid} (不活跃时长: {max_inactive_duration:.1f}秒)")
            self.remove_session(oldest_sid)
    
    def get_statistics(self) -> dict:
        """
        获取会话管理器统计信息
        
        Returns:
            统计信息字典
        """
        return {
            'current_sessions': len(self.sessions),
            'max_sessions': self.max_sessions,
            'total_created': self.total_sessions_created,
            'total_removed': self.total_sessions_removed,
            'peak_concurrent': self.peak_concurrent_sessions,
            'session_timeout': self.session_timeout
        }
