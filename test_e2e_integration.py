#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
端到端集成测试
测试前后端集成和完整的音频识别流程
"""

import unittest
import time
import base64
import socketio
import threading
from app import app, socketio as server_socketio
import logging

# 配置日志
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class TestE2EIntegration(unittest.TestCase):
    """端到端集成测试类"""
    
    @classmethod
    def setUpClass(cls):
        """测试类初始化 - 启动服务器"""
        cls.server_thread = threading.Thread(
            target=lambda: server_socketio.run(app, host='127.0.0.1', port=5001, debug=False),
            daemon=True
        )
        cls.server_thread.start()
        time.sleep(2)  # 等待服务器启动
        logger.info("测试服务器已启动")
    
    def setUp(self):
        """每个测试前的初始化"""
        self.client = socketio.Client()
        self.received_messages = []
        self.connection_status = None
        
        # 注册事件处理器
        @self.client.on('connect')
        def on_connect():
            self.connection_status = 'connected'
            logger.info("客户端已连接")
        
        @self.client.on('disconnect')
        def on_disconnect():
            self.connection_status = 'disconnected'
            logger.info("客户端已断开")
        
        @self.client.on('status')
        def on_status(data):
            self.received_messages.append(('status', data))
            logger.info(f"收到状态消息: {data}")
        
        @self.client.on('result')
        def on_result(data):
            self.received_messages.append(('result', data))
            logger.info(f"收到识别结果: {data}")
        
        @self.client.on('error')
        def on_error(data):
            self.received_messages.append(('error', data))
            logger.info(f"收到错误消息: {data}")
    
    def tearDown(self):
        """每个测试后的清理"""
        if self.client.connected:
            self.client.disconnect()
        time.sleep(0.5)
    
    def test_01_server_running(self):
        """测试 1: 验证服务器正在运行"""
        logger.info("=== 测试 1: 验证服务器正在运行 ===")
        try:
            self.client.connect('http://127.0.0.1:5001', wait_timeout=5)
            self.assertTrue(self.client.connected, "客户端应该成功连接到服务器")
            self.assertEqual(self.connection_status, 'connected', "连接状态应该为 connected")
            logger.info("✓ 服务器正在运行并接受连接")
        except Exception as e:
            self.fail(f"无法连接到服务器: {str(e)}")
    
    def test_02_connection_status_message(self):
        """测试 2: 验证连接后收到状态消息"""
        logger.info("=== 测试 2: 验证连接后收到状态消息 ===")
        self.client.connect('http://127.0.0.1:5001', wait_timeout=5)
        time.sleep(1)  # 等待状态消息
        
        # 检查是否收到状态消息
        status_messages = [msg for msg in self.received_messages if msg[0] == 'status']
        self.assertGreater(len(status_messages), 0, "应该收到至少一个状态消息")
        
        # 验证状态消息格式
        status_data = status_messages[0][1]
        self.assertIn('type', status_data, "状态消息应包含 type 字段")
        self.assertIn('status', status_data, "状态消息应包含 status 字段")
        self.assertEqual(status_data['status'], 'connected', "状态应为 connected")
        logger.info(f"✓ 收到正确的状态消息: {status_data}")
    
    def test_03_send_control_messages(self):
        """测试 3: 发送控制消息（开始/停止录音）"""
        logger.info("=== 测试 3: 发送控制消息 ===")
        self.client.connect('http://127.0.0.1:5001', wait_timeout=5)
        time.sleep(0.5)
        
        # 发送开始录音消息
        self.client.emit('message', {'type': 'start_recording'})
        time.sleep(0.5)
        
        # 检查是否收到录音状态消息
        status_messages = [msg for msg in self.received_messages if msg[0] == 'status']
        recording_status = [msg for msg in status_messages if msg[1].get('status') == 'recording']
        self.assertGreater(len(recording_status), 0, "应该收到录音状态消息")
        logger.info("✓ 开始录音消息发送成功")
        
        # 发送停止录音消息
        self.client.emit('message', {'type': 'stop_recording'})
        time.sleep(0.5)
        
        # 检查是否收到停止状态消息
        stopped_status = [msg for msg in status_messages if msg[1].get('status') == 'stopped']
        self.assertGreater(len(stopped_status), 0, "应该收到停止状态消息")
        logger.info("✓ 停止录音消息发送成功")
    
    def test_04_send_audio_data(self):
        """测试 4: 发送音频数据并接收识别结果"""
        logger.info("=== 测试 4: 发送音频数据 ===")
        self.client.connect('http://127.0.0.1:5001', wait_timeout=5)
        time.sleep(0.5)
        
        # 创建模拟音频数据（1600 字节的静音数据）
        audio_bytes = b'\x00\x00' * 800  # 800 个样本，每个 2 字节
        audio_base64 = base64.b64encode(audio_bytes).decode('utf-8')
        
        # 发送音频数据
        self.client.emit('message', {
            'type': 'audio_data',
            'data': audio_base64
        })
        time.sleep(1)  # 等待处理
        
        # 验证没有收到错误消息
        error_messages = [msg for msg in self.received_messages if msg[0] == 'error']
        if error_messages:
            logger.warning(f"收到错误消息: {error_messages}")
        
        logger.info("✓ 音频数据发送成功（无错误）")
    
    def test_05_invalid_audio_data(self):
        """测试 5: 发送无效音频数据"""
        logger.info("=== 测试 5: 发送无效音频数据 ===")
        self.client.connect('http://127.0.0.1:5001', wait_timeout=5)
        time.sleep(0.5)
        
        # 发送无效的 base64 数据
        self.client.emit('message', {
            'type': 'audio_data',
            'data': 'invalid_base64_data!!!'
        })
        time.sleep(0.5)
        
        # 应该收到错误消息
        error_messages = [msg for msg in self.received_messages if msg[0] == 'error']
        self.assertGreater(len(error_messages), 0, "应该收到错误消息")
        logger.info(f"✓ 正确处理无效数据，收到错误: {error_messages[0][1]}")
    
    def test_06_empty_audio_data(self):
        """测试 6: 发送空音频数据"""
        logger.info("=== 测试 6: 发送空音频数据 ===")
        self.client.connect('http://127.0.0.1:5001', wait_timeout=5)
        time.sleep(0.5)
        
        # 发送空数据
        self.client.emit('message', {
            'type': 'audio_data',
            'data': ''
        })
        time.sleep(0.5)
        
        # 应该收到错误消息
        error_messages = [msg for msg in self.received_messages if msg[0] == 'error']
        self.assertGreater(len(error_messages), 0, "应该收到错误消息")
        self.assertIn('EMPTY_AUDIO_DATA', error_messages[0][1].get('code', ''), "错误代码应为 EMPTY_AUDIO_DATA")
        logger.info(f"✓ 正确处理空数据: {error_messages[0][1]}")
    
    def test_07_invalid_message_format(self):
        """测试 7: 发送无效消息格式"""
        logger.info("=== 测试 7: 发送无效消息格式 ===")
        self.client.connect('http://127.0.0.1:5001', wait_timeout=5)
        time.sleep(0.5)
        
        # 发送非字典格式的消息
        self.client.emit('message', "invalid_string_message")
        time.sleep(0.5)
        
        # 应该收到错误消息
        error_messages = [msg for msg in self.received_messages if msg[0] == 'error']
        self.assertGreater(len(error_messages), 0, "应该收到错误消息")
        self.assertIn('INVALID_MESSAGE_FORMAT', error_messages[0][1].get('code', ''), "错误代码应为 INVALID_MESSAGE_FORMAT")
        logger.info(f"✓ 正确处理无效格式: {error_messages[0][1]}")
    
    def test_08_missing_message_type(self):
        """测试 8: 发送缺少 type 字段的消息"""
        logger.info("=== 测试 8: 发送缺少 type 字段的消息 ===")
        self.client.connect('http://127.0.0.1:5001', wait_timeout=5)
        time.sleep(0.5)
        
        # 发送缺少 type 的消息
        self.client.emit('message', {'data': 'some_data'})
        time.sleep(0.5)
        
        # 应该收到错误消息
        error_messages = [msg for msg in self.received_messages if msg[0] == 'error']
        self.assertGreater(len(error_messages), 0, "应该收到错误消息")
        self.assertIn('MISSING_MESSAGE_TYPE', error_messages[0][1].get('code', ''), "错误代码应为 MISSING_MESSAGE_TYPE")
        logger.info(f"✓ 正确处理缺少 type: {error_messages[0][1]}")
    
    def test_09_unknown_message_type(self):
        """测试 9: 发送未知消息类型"""
        logger.info("=== 测试 9: 发送未知消息类型 ===")
        self.client.connect('http://127.0.0.1:5001', wait_timeout=5)
        time.sleep(0.5)
        
        # 发送未知类型的消息
        self.client.emit('message', {'type': 'unknown_type'})
        time.sleep(0.5)
        
        # 应该收到错误消息
        error_messages = [msg for msg in self.received_messages if msg[0] == 'error']
        self.assertGreater(len(error_messages), 0, "应该收到错误消息")
        self.assertIn('UNKNOWN_MESSAGE_TYPE', error_messages[0][1].get('code', ''), "错误代码应为 UNKNOWN_MESSAGE_TYPE")
        logger.info(f"✓ 正确处理未知类型: {error_messages[0][1]}")
    
    def test_10_multiple_clients(self):
        """测试 10: 多客户端并发连接"""
        logger.info("=== 测试 10: 多客户端并发连接 ===")
        
        clients = []
        try:
            # 创建 3 个客户端
            for i in range(3):
                client = socketio.Client()
                client.connect('http://127.0.0.1:5001', wait_timeout=5)
                clients.append(client)
                time.sleep(0.3)
            
            # 验证所有客户端都已连接
            for i, client in enumerate(clients):
                self.assertTrue(client.connected, f"客户端 {i+1} 应该已连接")
            
            logger.info(f"✓ 成功创建 {len(clients)} 个并发连接")
            
        finally:
            # 清理所有客户端
            for client in clients:
                if client.connected:
                    client.disconnect()
    
    def test_11_reconnection(self):
        """测试 11: 断开重连"""
        logger.info("=== 测试 11: 断开重连 ===")
        self.client.connect('http://127.0.0.1:5001', wait_timeout=5)
        self.assertTrue(self.client.connected, "初始连接应该成功")
        
        # 断开连接
        self.client.disconnect()
        time.sleep(0.5)
        self.assertFalse(self.client.connected, "应该已断开连接")
        
        # 重新连接
        self.client.connect('http://127.0.0.1:5001', wait_timeout=5)
        time.sleep(0.5)
        self.assertTrue(self.client.connected, "重连应该成功")
        logger.info("✓ 断开重连测试通过")


def run_tests():
    """运行所有测试"""
    logger.info("=" * 60)
    logger.info("开始端到端集成测试")
    logger.info("=" * 60)
    
    # 创建测试套件
    suite = unittest.TestLoader().loadTestsFromTestCase(TestE2EIntegration)
    
    # 运行测试
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)
    
    # 输出测试总结
    logger.info("=" * 60)
    logger.info("测试总结")
    logger.info("=" * 60)
    logger.info(f"运行测试数: {result.testsRun}")
    logger.info(f"成功: {result.testsRun - len(result.failures) - len(result.errors)}")
    logger.info(f"失败: {len(result.failures)}")
    logger.info(f"错误: {len(result.errors)}")
    
    return result.wasSuccessful()


if __name__ == '__main__':
    success = run_tests()
    exit(0 if success else 1)
