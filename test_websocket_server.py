#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
测试 WebSocket 服务器基础功能
"""

import socketio
import time
import sys

def test_websocket_connection():
    """测试 WebSocket 连接"""
    print("开始测试 WebSocket 服务器...")
    
    # 创建 Socket.IO 客户端
    sio = socketio.Client()
    
    # 连接状态
    connected = False
    received_status = False
    
    @sio.on('connect')
    def on_connect():
        nonlocal connected
        connected = True
        print("✓ 成功连接到服务器")
    
    @sio.on('disconnect')
    def on_disconnect():
        print("✓ 已断开连接")
    
    @sio.on('status')
    def on_status(data):
        nonlocal received_status
        received_status = True
        print(f"✓ 收到状态消息: {data}")
    
    @sio.on('error')
    def on_error(data):
        print(f"✗ 收到错误消息: {data}")
    
    try:
        # 连接到服务器
        print("\n1. 测试连接...")
        sio.connect('http://localhost:5000', transports=['websocket'])
        time.sleep(1)
        
        if not connected:
            print("✗ 连接失败")
            return False
        
        # 测试发送开始录音消息
        print("\n2. 测试发送开始录音消息...")
        sio.emit('message', {'type': 'start_recording'})
        time.sleep(1)
        
        # 测试发送停止录音消息
        print("\n3. 测试发送停止录音消息...")
        sio.emit('message', {'type': 'stop_recording'})
        time.sleep(1)
        
        # 断开连接
        print("\n4. 测试断开连接...")
        sio.disconnect()
        time.sleep(1)
        
        print("\n" + "="*50)
        print("测试完成!")
        print("="*50)
        print(f"连接测试: {'✓ 通过' if connected else '✗ 失败'}")
        print(f"状态消息: {'✓ 通过' if received_status else '✗ 失败'}")
        
        return connected and received_status
        
    except Exception as e:
        print(f"\n✗ 测试失败: {str(e)}")
        return False

if __name__ == '__main__':
    print("="*50)
    print("WebSocket 服务器测试")
    print("="*50)
    print("\n请确保服务器正在运行: python app.py")
    print("按 Ctrl+C 取消测试\n")
    
    try:
        time.sleep(2)  # 等待用户准备
        success = test_websocket_connection()
        sys.exit(0 if success else 1)
    except KeyboardInterrupt:
        print("\n\n测试已取消")
        sys.exit(1)
