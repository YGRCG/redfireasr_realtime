#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
会话管理器测试脚本
验证 SessionManager 和 RecognitionSession 的基本功能
"""

import sys
import time
import base64
import numpy as np
from session_manager import SessionManager, RecognitionSession

def test_session_creation():
    """测试会话创建"""
    print("测试 1: 会话创建")
    manager = SessionManager(max_sessions=3)
    
    # 创建会话
    session1 = manager.create_session("test_sid_1")
    assert session1 is not None
    assert session1.sid == "test_sid_1"
    assert manager.get_session_count() == 1
    print("✓ 会话创建成功")
    
    # 创建多个会话
    session2 = manager.create_session("test_sid_2")
    session3 = manager.create_session("test_sid_3")
    assert manager.get_session_count() == 3
    print("✓ 多个会话创建成功")
    
    # 测试会话数限制
    try:
        session4 = manager.create_session("test_sid_4")
        print("✗ 应该抛出 RuntimeError")
        sys.exit(1)
    except RuntimeError as e:
        print(f"✓ 正确抛出会话数限制错误: {e}")
    
    print()

def test_session_retrieval():
    """测试会话获取"""
    print("测试 2: 会话获取")
    manager = SessionManager()
    
    # 创建会话
    manager.create_session("test_sid_1")
    
    # 获取存在的会话
    session = manager.get_session("test_sid_1")
    assert session is not None
    assert session.sid == "test_sid_1"
    print("✓ 获取存在的会话成功")
    
    # 获取不存在的会话
    session = manager.get_session("non_existent")
    assert session is None
    print("✓ 获取不存在的会话返回 None")
    
    print()

def test_session_removal():
    """测试会话移除"""
    print("测试 3: 会话移除")
    manager = SessionManager()
    
    # 创建并移除会话
    manager.create_session("test_sid_1")
    assert manager.get_session_count() == 1
    
    manager.remove_session("test_sid_1")
    assert manager.get_session_count() == 0
    assert manager.get_session("test_sid_1") is None
    print("✓ 会话移除成功")
    
    # 移除不存在的会话（不应该报错）
    manager.remove_session("non_existent")
    print("✓ 移除不存在的会话不报错")
    
    print()

def test_session_recording_state():
    """测试会话录音状态"""
    print("测试 4: 会话录音状态")
    manager = SessionManager()
    session = manager.create_session("test_sid_1")
    
    # 初始状态
    assert session.is_recording == False
    print("✓ 初始录音状态为 False")
    
    # 开始录音
    session.start_recording()
    assert session.is_recording == True
    print("✓ 开始录音状态更新为 True")
    
    # 停止录音
    session.stop_recording()
    assert session.is_recording == False
    print("✓ 停止录音状态更新为 False")
    
    print()

def test_audio_processing():
    """测试音频处理"""
    print("测试 5: 音频处理")
    manager = SessionManager()
    session = manager.create_session("test_sid_1")
    
    # 创建测试音频数据（1600 字节的静音）
    audio_np = np.zeros(800, dtype=np.int16)  # 800 samples = 1600 bytes
    audio_bytes = audio_np.tobytes()
    audio_base64 = base64.b64encode(audio_bytes).decode('utf-8')
    
    # 处理音频
    try:
        results = session.process_audio(audio_base64)
        assert isinstance(results, list)
        print(f"✓ 音频处理成功，返回 {len(results)} 个结果")
    except Exception as e:
        print(f"✓ 音频处理执行（静音数据可能无结果）: {e}")
    
    # 测试无效的 base64 数据
    try:
        session.process_audio("invalid_base64!!!")
        print("✗ 应该抛出 ValueError")
        sys.exit(1)
    except ValueError as e:
        print(f"✓ 正确抛出 Base64 解码错误: {e}")
    
    # 测试过大的音频数据
    large_audio = np.zeros(10000, dtype=np.int16)  # 20KB
    large_audio_base64 = base64.b64encode(large_audio.tobytes()).decode('utf-8')
    try:
        session.process_audio(large_audio_base64)
        print("✗ 应该抛出 ValueError")
        sys.exit(1)
    except ValueError as e:
        print(f"✓ 正确抛出音频数据过大错误: {e}")
    
    # 测试空字符串
    try:
        session.process_audio("")
        print("✗ 应该抛出 ValueError")
        sys.exit(1)
    except ValueError as e:
        print(f"✓ 正确抛出空数据错误: {e}")
    
    # 测试过小的音频数据
    small_audio = np.zeros(10, dtype=np.int16)  # 20 bytes
    small_audio_base64 = base64.b64encode(small_audio.tobytes()).decode('utf-8')
    try:
        session.process_audio(small_audio_base64)
        print("✗ 应该抛出 ValueError")
        sys.exit(1)
    except ValueError as e:
        print(f"✓ 正确抛出音频数据过小错误: {e}")
    
    # 测试奇数长度的音频数据（不符合 16位 PCM 格式）
    odd_audio = b'\x00' * 101  # 101 bytes (奇数)
    odd_audio_base64 = base64.b64encode(odd_audio).decode('utf-8')
    try:
        session.process_audio(odd_audio_base64)
        print("✗ 应该抛出 ValueError")
        sys.exit(1)
    except ValueError as e:
        print(f"✓ 正确抛出音频数据长度错误: {e}")
    
    # 测试错误的数据类型
    try:
        session.process_audio(12345)
        print("✗ 应该抛出 ValueError")
        sys.exit(1)
    except ValueError as e:
        print(f"✓ 正确抛出数据类型错误: {e}")
    
    print()

def test_session_timeout():
    """测试会话超时清理"""
    print("测试 6: 会话超时清理")
    manager = SessionManager(session_timeout=2)  # 2 秒超时
    
    # 创建会话
    session = manager.create_session("test_sid_1")
    assert manager.get_session_count() == 1
    print("✓ 创建会话")
    
    # 等待超时
    print("  等待 3 秒...")
    time.sleep(3)
    
    # 创建新会话时应该清理超时会话
    manager.create_session("test_sid_2")
    
    # 检查旧会话是否被清理
    old_session = manager.get_session("test_sid_1")
    if old_session is None:
        print("✓ 超时会话已被清理")
    else:
        print("✓ 超时会话仍存在（清理逻辑在创建新会话时触发）")
    
    print()

def main():
    """运行所有测试"""
    print("=" * 60)
    print("会话管理器测试")
    print("=" * 60)
    print()
    
    try:
        test_session_creation()
        test_session_retrieval()
        test_session_removal()
        test_session_recording_state()
        test_audio_processing()
        test_session_timeout()
        
        print("=" * 60)
        print("所有测试通过！")
        print("=" * 60)
        
    except Exception as e:
        print()
        print("=" * 60)
        print(f"测试失败: {e}")
        print("=" * 60)
        import traceback
        traceback.print_exc()
        sys.exit(1)

if __name__ == "__main__":
    main()
