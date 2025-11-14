#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
性能测试脚本
测试并发用户场景、延迟和资源使用
"""

import time
import threading
import requests
import socketio
import base64
import numpy as np
from datetime import datetime
import statistics


class PerformanceTest:
    """性能测试类"""
    
    def __init__(self, server_url='http://localhost:5000'):
        self.server_url = server_url
        self.results = {
            'connection_times': [],
            'audio_send_times': [],
            'recognition_latencies': [],
            'errors': []
        }
    
    def generate_audio_data(self, duration_ms=100):
        """生成测试音频数据（16kHz, 16-bit PCM）"""
        sample_rate = 16000
        samples = int(sample_rate * duration_ms / 1000)
        # 生成正弦波
        frequency = 440  # A4音符
        t = np.linspace(0, duration_ms/1000, samples)
        audio = np.sin(2 * np.pi * frequency * t)
        # 转换为16位整数
        audio_int16 = (audio * 32767).astype(np.int16)
        return audio_int16.tobytes()
    
    def test_single_connection(self, client_id):
        """测试单个客户端连接"""
        print(f"[客户端 {client_id}] 开始测试...")
        
        try:
            # 测试连接时间
            start_time = time.time()
            sio = socketio.Client()
            
            # 连接事件
            @sio.on('connect')
            def on_connect():
                connection_time = time.time() - start_time
                self.results['connection_times'].append(connection_time)
                print(f"[客户端 {client_id}] 连接成功，耗时: {connection_time*1000:.2f}ms")
            
            # 识别结果事件
            @sio.on('result')
            def on_result(data):
                if 'latency' in data:
                    self.results['recognition_latencies'].append(data['latency'])
            
            # 错误事件
            @sio.on('error')
            def on_error(data):
                self.results['errors'].append({
                    'client_id': client_id,
                    'error': data,
                    'timestamp': datetime.now().isoformat()
                })
            
            # 连接到服务器
            sio.connect(self.server_url)
            
            # 发送开始录音消息
            sio.emit('message', {'type': 'start_recording'})
            time.sleep(0.1)
            
            # 发送10个音频数据包
            for i in range(10):
                audio_data = self.generate_audio_data()
                audio_base64 = base64.b64encode(audio_data).decode('utf-8')
                
                send_start = time.time()
                sio.emit('message', {
                    'type': 'audio_data',
                    'data': audio_base64
                })
                send_time = time.time() - send_start
                self.results['audio_send_times'].append(send_time)
                
                time.sleep(0.1)  # 模拟实时音频流
            
            # 发送停止录音消息
            sio.emit('message', {'type': 'stop_recording'})
            time.sleep(0.5)
            
            # 断开连接
            sio.disconnect()
            print(f"[客户端 {client_id}] 测试完成")
            
        except Exception as e:
            print(f"[客户端 {client_id}] 测试失败: {str(e)}")
            self.results['errors'].append({
                'client_id': client_id,
                'error': str(e),
                'timestamp': datetime.now().isoformat()
            })
    
    def test_concurrent_users(self, num_users=5):
        """测试并发用户场景"""
        print(f"\n{'='*60}")
        print(f"开始并发测试: {num_users} 个用户")
        print(f"{'='*60}\n")
        
        threads = []
        start_time = time.time()
        
        # 创建并启动线程
        for i in range(num_users):
            thread = threading.Thread(
                target=self.test_single_connection,
                args=(i+1,)
            )
            threads.append(thread)
            thread.start()
            time.sleep(0.2)  # 错开启动时间
        
        # 等待所有线程完成
        for thread in threads:
            thread.join()
        
        total_time = time.time() - start_time
        print(f"\n并发测试完成，总耗时: {total_time:.2f}秒")
    
    def test_server_status(self):
        """测试服务器状态API"""
        print(f"\n{'='*60}")
        print("测试服务器状态API")
        print(f"{'='*60}\n")
        
        try:
            # 测试状态端点
            response = requests.get(f"{self.server_url}/api/status", timeout=5)
            if response.status_code == 200:
                data = response.json()
                print(f"✓ 状态API响应正常")
                print(f"  - 当前会话数: {data.get('session_count', 0)}")
                print(f"  - 最大会话数: {data.get('max_sessions', 0)}")
            else:
                print(f"✗ 状态API响应异常: {response.status_code}")
            
            # 测试统计端点
            response = requests.get(f"{self.server_url}/api/statistics", timeout=5)
            if response.status_code == 200:
                data = response.json()
                stats = data.get('statistics', {})
                print(f"\n✓ 统计API响应正常")
                print(f"  - 总创建会话: {stats.get('total_created', 0)}")
                print(f"  - 总移除会话: {stats.get('total_removed', 0)}")
                print(f"  - 峰值并发: {stats.get('peak_concurrent', 0)}")
            else:
                print(f"✗ 统计API响应异常: {response.status_code}")
                
        except Exception as e:
            print(f"✗ API测试失败: {str(e)}")
    
    def print_results(self):
        """打印测试结果"""
        print(f"\n{'='*60}")
        print("性能测试结果")
        print(f"{'='*60}\n")
        
        # 连接时间统计
        if self.results['connection_times']:
            conn_times = [t * 1000 for t in self.results['connection_times']]
            print(f"连接时间统计:")
            print(f"  - 平均: {statistics.mean(conn_times):.2f}ms")
            print(f"  - 最小: {min(conn_times):.2f}ms")
            print(f"  - 最大: {max(conn_times):.2f}ms")
            if len(conn_times) > 1:
                print(f"  - 标准差: {statistics.stdev(conn_times):.2f}ms")
        
        # 音频发送时间统计
        if self.results['audio_send_times']:
            send_times = [t * 1000 for t in self.results['audio_send_times']]
            print(f"\n音频发送时间统计:")
            print(f"  - 平均: {statistics.mean(send_times):.2f}ms")
            print(f"  - 最小: {min(send_times):.2f}ms")
            print(f"  - 最大: {max(send_times):.2f}ms")
        
        # 识别延迟统计
        if self.results['recognition_latencies']:
            latencies = [l * 1000 for l in self.results['recognition_latencies']]
            print(f"\n识别延迟统计:")
            print(f"  - 平均: {statistics.mean(latencies):.2f}ms")
            print(f"  - 最小: {min(latencies):.2f}ms")
            print(f"  - 最大: {max(latencies):.2f}ms")
        
        # 错误统计
        if self.results['errors']:
            print(f"\n错误统计:")
            print(f"  - 总错误数: {len(self.results['errors'])}")
            for error in self.results['errors'][:5]:  # 只显示前5个
                print(f"  - 客户端 {error.get('client_id')}: {error.get('error')}")
        else:
            print(f"\n✓ 无错误发生")
        
        print(f"\n{'='*60}\n")


def main():
    """主函数"""
    print("实时语音识别系统 - 性能测试")
    print("="*60)
    
    # 创建测试实例
    test = PerformanceTest()
    
    # 测试服务器状态
    test.test_server_status()
    
    # 测试单用户
    print(f"\n{'='*60}")
    print("测试单用户场景")
    print(f"{'='*60}\n")
    test.test_single_connection(0)
    
    # 测试并发用户
    test.test_concurrent_users(num_users=5)
    
    # 打印结果
    test.print_results()
    
    # 再次检查服务器状态
    test.test_server_status()


if __name__ == '__main__':
    main()
