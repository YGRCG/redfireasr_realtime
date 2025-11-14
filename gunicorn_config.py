#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Gunicorn 配置文件
用于生产环境部署

使用方法：
    gunicorn -c gunicorn_config.py app:app

注意：
    - 必须使用 eventlet worker（Socket.IO 要求）
    - 建议使用单个 worker（Socket.IO 最佳实践）
    - 配合 Nginx 反向代理使用
"""

import multiprocessing
import os

# ============================================
# 服务器套接字
# ============================================

# 绑定地址和端口
# 生产环境建议只监听 127.0.0.1（通过 Nginx 代理）
bind = "127.0.0.1:5000"

# 反向代理设置
# 如果使用 Nginx 等反向代理，需要设置
forwarded_allow_ips = '*'
proxy_protocol = False
proxy_allow_ips = '*'

# ============================================
# Worker 进程
# ============================================

# Worker 类型（Socket.IO 必须使用 eventlet）
worker_class = "eventlet"

# Worker 数量
# Socket.IO 建议使用单个 worker
# 如果需要多个 worker，需要配置 Redis 等消息队列
workers = 1

# 每个 worker 的线程数（eventlet 不使用此设置）
threads = 1

# Worker 连接数
# eventlet worker 的最大并发连接数
worker_connections = 1000

# ============================================
# 超时设置
# ============================================

# Worker 超时时间（秒）
# 如果 worker 在此时间内没有响应，将被重启
timeout = 120

# Keep-Alive 超时时间（秒）
keepalive = 5

# 优雅关闭超时时间（秒）
graceful_timeout = 30

# ============================================
# 日志
# ============================================

# 访问日志文件
accesslog = "logs/access.log"

# 错误日志文件
errorlog = "logs/error.log"

# 日志级别
# debug, info, warning, error, critical
loglevel = "info"

# 访问日志格式
access_log_format = '%(h)s %(l)s %(u)s %(t)s "%(r)s" %(s)s %(b)s "%(f)s" "%(a)s" %(D)s'

# ============================================
# 进程命名
# ============================================

# 进程名称
proc_name = "asr-websocket-server"

# ============================================
# 服务器机制
# ============================================

# 守护进程模式（生产环境建议使用 systemd 管理）
daemon = False

# PID 文件
pidfile = "logs/gunicorn.pid"

# 用户和组（需要 root 权限）
# user = "www-data"
# group = "www-data"

# 临时目录
tmp_upload_dir = None

# ============================================
# SSL/TLS（如果不使用 Nginx，可以直接配置 HTTPS）
# ============================================

# SSL 证书文件
# keyfile = "certs/key.pem"
# certfile = "certs/cert.pem"

# SSL 版本
# ssl_version = 2  # TLSv1.2

# SSL 加密套件
# ciphers = "TLSv1.2"

# ============================================
# 服务器钩子
# ============================================

def on_starting(server):
    """服务器启动时调用"""
    print("=" * 80)
    print("Gunicorn 服务器启动中...")
    print("=" * 80)
    print(f"Workers: {workers}")
    print(f"Worker Class: {worker_class}")
    print(f"Bind: {bind}")
    print(f"Timeout: {timeout}s")
    print("=" * 80)


def on_reload(server):
    """服务器重载时调用"""
    print("服务器配置已重载")


def when_ready(server):
    """服务器准备就绪时调用"""
    print("=" * 80)
    print("✅ 服务器已启动并准备接受连接")
    print("=" * 80)
    
    # 创建日志目录
    os.makedirs("logs", exist_ok=True)


def worker_int(worker):
    """Worker 收到 SIGINT 信号时调用"""
    print(f"Worker {worker.pid} 收到中断信号")


def worker_abort(worker):
    """Worker 收到 SIGABRT 信号时调用"""
    print(f"Worker {worker.pid} 异常终止")


def pre_fork(server, worker):
    """Worker fork 之前调用"""
    pass


def post_fork(server, worker):
    """Worker fork 之后调用"""
    print(f"Worker {worker.pid} 已启动")


def pre_exec(server):
    """服务器重新执行之前调用"""
    print("服务器准备重新执行")


def pre_request(worker, req):
    """处理请求之前调用"""
    # 可以在这里添加请求日志或监控
    pass


def post_request(worker, req, environ, resp):
    """处理请求之后调用"""
    # 可以在这里添加响应日志或监控
    pass


def child_exit(server, worker):
    """Worker 退出时调用"""
    print(f"Worker {worker.pid} 已退出")


def worker_exit(server, worker):
    """Worker 退出时调用"""
    pass


def nworkers_changed(server, new_value, old_value):
    """Worker 数量变化时调用"""
    print(f"Worker 数量从 {old_value} 变更为 {new_value}")


def on_exit(server):
    """服务器退出时调用"""
    print("=" * 80)
    print("服务器已停止")
    print("=" * 80)


# ============================================
# 其他配置
# ============================================

# 最大请求数（处理此数量请求后重启 worker，防止内存泄漏）
max_requests = 1000
max_requests_jitter = 50

# 环境变量
raw_env = [
    # 'DJANGO_SETTINGS_MODULE=myproject.settings',
]

# 预加载应用（可以减少内存使用，但会影响热重载）
preload_app = False

# 重用端口（Linux 3.9+）
reuse_port = False

# 发送文件（使用 sendfile 系统调用）
sendfile = False

# 限制请求行大小
limit_request_line = 4094

# 限制请求头字段数量
limit_request_fields = 100

# 限制请求头字段大小
limit_request_field_size = 8190
