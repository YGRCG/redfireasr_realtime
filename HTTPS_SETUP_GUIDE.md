# HTTPS 配置指南

本指南介绍如何为实时语音识别系统配置 HTTPS，包括开发环境和生产环境的配置方法。

## 为什么需要 HTTPS？

浏览器的 `getUserMedia` API（用于访问麦克风）出于安全考虑，要求：
- 生产环境必须使用 HTTPS
- 开发环境可以使用 `localhost` 或 `127.0.0.1`（HTTP 也可以）

## 方案一：开发环境 - 自签名证书（推荐用于本地测试）

### 1. 生成自签名证书

使用 OpenSSL 生成自签名证书：

```bash
# 创建证书目录
mkdir -p certs

# 生成私钥和证书（一步完成）
openssl req -x509 -newkey rsa:4096 -nodes \
  -out certs/cert.pem \
  -keyout certs/key.pem \
  -days 365 \
  -subj "/C=CN/ST=Beijing/L=Beijing/O=Dev/OU=Dev/CN=localhost"
```

参数说明：
- `-x509`: 生成自签名证书
- `-newkey rsa:4096`: 生成 4096 位 RSA 密钥
- `-nodes`: 不加密私钥
- `-days 365`: 证书有效期 365 天
- `-subj`: 证书主题信息

### 2. 修改 Flask 应用以支持 HTTPS

创建一个新的启动脚本 `app_https.py`：

```python
#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
HTTPS 模式的 WebSocket 服务器
"""

from app import app, socketio
import os
import logging

logger = logging.getLogger(__name__)

if __name__ == '__main__':
    # 证书文件路径
    cert_file = 'certs/cert.pem'
    key_file = 'certs/key.pem'
    
    # 检查证书文件是否存在
    if not os.path.exists(cert_file) or not os.path.exists(key_file):
        logger.error('证书文件不存在！')
        logger.error('请先运行以下命令生成证书：')
        logger.error('mkdir -p certs')
        logger.error('openssl req -x509 -newkey rsa:4096 -nodes -out certs/cert.pem -keyout certs/key.pem -days 365 -subj "/C=CN/ST=Beijing/L=Beijing/O=Dev/OU=Dev/CN=localhost"')
        exit(1)
    
    logger.info('启动 HTTPS WebSocket 服务器...')
    logger.info('访问 https://localhost:5000 使用语音识别服务')
    logger.warning('注意：使用自签名证书，浏览器会显示安全警告，请点击"继续访问"')
    
    # 启动 HTTPS 服务器
    socketio.run(
        app,
        host='0.0.0.0',
        port=5000,
        debug=True,
        use_reloader=False,
        certfile=cert_file,
        keyfile=key_file
    )
```

### 3. 启动 HTTPS 服务器

```bash
python app_https.py
```

### 4. 访问应用

在浏览器中访问：`https://localhost:5000`

**注意**：浏览器会显示安全警告（因为是自签名证书），点击"高级" → "继续访问"即可。

### 5. 信任自签名证书（可选，避免警告）

#### macOS:
```bash
# 将证书添加到钥匙串
sudo security add-trusted-cert -d -r trustRoot -k /Library/Keychains/System.keychain certs/cert.pem
```

#### Windows:
1. 双击 `certs/cert.pem`
2. 点击"安装证书"
3. 选择"本地计算机"
4. 选择"将所有证书放入下列存储" → "受信任的根证书颁发机构"
5. 完成安装

#### Linux (Ubuntu/Debian):
```bash
sudo cp certs/cert.pem /usr/local/share/ca-certificates/localhost.crt
sudo update-ca-certificates
```

## 方案二：开发环境 - 使用 mkcert（最简单）

`mkcert` 是一个零配置的本地 HTTPS 证书生成工具。

### 1. 安装 mkcert

#### macOS:
```bash
brew install mkcert
brew install nss  # 如果使用 Firefox
```

#### Linux:
```bash
# Ubuntu/Debian
sudo apt install libnss3-tools
wget https://github.com/FiloSottile/mkcert/releases/download/v1.4.4/mkcert-v1.4.4-linux-amd64
chmod +x mkcert-v1.4.4-linux-amd64
sudo mv mkcert-v1.4.4-linux-amd64 /usr/local/bin/mkcert
```

#### Windows:
```bash
# 使用 Chocolatey
choco install mkcert

# 或下载二进制文件
# https://github.com/FiloSottile/mkcert/releases
```

### 2. 安装本地 CA

```bash
mkcert -install
```

### 3. 生成证书

```bash
# 创建证书目录
mkdir -p certs

# 生成证书
mkcert -key-file certs/key.pem -cert-file certs/cert.pem localhost 127.0.0.1 ::1
```

### 4. 启动服务器

```bash
python app_https.py
```

访问 `https://localhost:5000`，不会有任何安全警告！

## 方案三：生产环境 - 使用 Let's Encrypt（免费）

### 1. 安装 Certbot

#### Ubuntu/Debian:
```bash
sudo apt update
sudo apt install certbot python3-certbot-nginx
```

#### CentOS/RHEL:
```bash
sudo yum install certbot python3-certbot-nginx
```

### 2. 获取证书

```bash
# 假设你的域名是 example.com
sudo certbot certonly --standalone -d example.com -d www.example.com
```

证书会保存在：
- 证书：`/etc/letsencrypt/live/example.com/fullchain.pem`
- 私钥：`/etc/letsencrypt/live/example.com/privkey.pem`

### 3. 配置 Nginx 反向代理（推荐）

创建 Nginx 配置文件 `/etc/nginx/sites-available/asr`:

```nginx
server {
    listen 80;
    server_name example.com www.example.com;
    
    # 重定向到 HTTPS
    return 301 https://$server_name$request_uri;
}

server {
    listen 443 ssl http2;
    server_name example.com www.example.com;
    
    # SSL 证书配置
    ssl_certificate /etc/letsencrypt/live/example.com/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/example.com/privkey.pem;
    
    # SSL 优化配置
    ssl_protocols TLSv1.2 TLSv1.3;
    ssl_ciphers HIGH:!aNULL:!MD5;
    ssl_prefer_server_ciphers on;
    ssl_session_cache shared:SSL:10m;
    ssl_session_timeout 10m;
    
    # 静态文件
    location /static/ {
        alias /path/to/your/app/static/;
        expires 30d;
        add_header Cache-Control "public, immutable";
    }
    
    # WebSocket 代理
    location /socket.io/ {
        proxy_pass http://127.0.0.1:5000;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "upgrade";
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        
        # WebSocket 超时设置
        proxy_read_timeout 86400;
        proxy_send_timeout 86400;
    }
    
    # 其他请求
    location / {
        proxy_pass http://127.0.0.1:5000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

启用配置：
```bash
sudo ln -s /etc/nginx/sites-available/asr /etc/nginx/sites-enabled/
sudo nginx -t
sudo systemctl reload nginx
```

### 4. 使用 Gunicorn + Eventlet 运行应用

创建 `gunicorn_config.py`：

```python
import multiprocessing

# 绑定地址
bind = "127.0.0.1:5000"

# Worker 类型（必须使用 eventlet）
worker_class = "eventlet"

# Worker 数量
workers = 1  # Socket.IO 建议使用单个 worker

# 超时设置
timeout = 120
keepalive = 5

# 日志
accesslog = "logs/access.log"
errorlog = "logs/error.log"
loglevel = "info"

# 进程名称
proc_name = "asr-websocket-server"
```

启动应用：
```bash
# 创建日志目录
mkdir -p logs

# 安装依赖
pip install gunicorn eventlet

# 启动服务
gunicorn -c gunicorn_config.py app:app
```

### 5. 设置自动续期

Let's Encrypt 证书有效期 90 天，需要定期续期：

```bash
# 测试续期
sudo certbot renew --dry-run

# 设置自动续期（添加到 crontab）
sudo crontab -e

# 添加以下行（每天凌晨 2 点检查并续期）
0 2 * * * certbot renew --quiet --post-hook "systemctl reload nginx"
```

## 方案四：生产环境 - 使用 Cloudflare（最简单）

### 1. 注册 Cloudflare 账号

访问 https://www.cloudflare.com 注册账号

### 2. 添加网站

1. 添加你的域名
2. 更新域名的 DNS 服务器为 Cloudflare 提供的服务器

### 3. 配置 SSL/TLS

1. 进入 SSL/TLS 设置
2. 选择"完全"或"完全（严格）"模式
3. Cloudflare 会自动为你的域名提供免费的 SSL 证书

### 4. 配置 DNS

添加 A 记录指向你的服务器 IP

### 5. 启动应用

```bash
# 后端只需要监听 HTTP（Cloudflare 会处理 HTTPS）
python app.py
```

## 快速启动脚本

创建 `start_https.sh`：

```bash
#!/bin/bash

# 检查证书是否存在
if [ ! -f "certs/cert.pem" ] || [ ! -f "certs/key.pem" ]; then
    echo "证书不存在，正在生成自签名证书..."
    mkdir -p certs
    openssl req -x509 -newkey rsa:4096 -nodes \
        -out certs/cert.pem \
        -keyout certs/key.pem \
        -days 365 \
        -subj "/C=CN/ST=Beijing/L=Beijing/O=Dev/OU=Dev/CN=localhost"
    echo "证书生成完成！"
fi

echo "启动 HTTPS 服务器..."
python app_https.py
```

使用：
```bash
chmod +x start_https.sh
./start_https.sh
```

## 验证 HTTPS 配置

### 1. 检查证书

```bash
# 查看证书信息
openssl x509 -in certs/cert.pem -text -noout

# 验证证书和私钥匹配
openssl x509 -noout -modulus -in certs/cert.pem | openssl md5
openssl rsa -noout -modulus -in certs/key.pem | openssl md5
# 两个 MD5 值应该相同
```

### 2. 测试 HTTPS 连接

```bash
# 使用 curl 测试
curl -k https://localhost:5000

# 使用 openssl 测试
openssl s_client -connect localhost:5000 -servername localhost
```

### 3. 浏览器测试

1. 访问 `https://localhost:5000`
2. 打开开发者工具（F12）
3. 查看 Console 标签，确认没有安全警告
4. 查看 Network 标签，确认请求使用 HTTPS

## 常见问题

### Q1: 浏览器显示"您的连接不是私密连接"

**原因**：使用自签名证书

**解决方案**：
- 开发环境：点击"高级" → "继续访问"
- 或者：使用 mkcert 生成受信任的证书
- 生产环境：使用 Let's Encrypt 或购买商业证书

### Q2: WebSocket 连接失败

**原因**：HTTPS 页面无法连接到 HTTP WebSocket

**解决方案**：
- 确保 WebSocket 也使用 WSS（WebSocket Secure）
- 检查 Nginx 配置中的 WebSocket 代理设置

### Q3: 证书过期

**原因**：自签名证书或 Let's Encrypt 证书过期

**解决方案**：
- 自签名证书：重新生成证书
- Let's Encrypt：运行 `sudo certbot renew`

### Q4: 端口 443 被占用

**原因**：其他服务占用了 443 端口

**解决方案**：
```bash
# 查看占用端口的进程
sudo lsof -i :443

# 停止占用的服务或使用其他端口
```

## 推荐配置

### 开发环境
- **最简单**：使用 `localhost` + HTTP（无需配置）
- **推荐**：使用 mkcert 生成本地证书
- **备选**：使用自签名证书

### 生产环境
- **推荐**：Nginx + Let's Encrypt + Gunicorn
- **最简单**：Cloudflare（自动 HTTPS）
- **企业级**：购买商业 SSL 证书

## 性能优化建议

1. **启用 HTTP/2**：提升性能
2. **配置 SSL 会话缓存**：减少握手开销
3. **使用 CDN**：加速静态资源加载
4. **启用 Gzip 压缩**：减少传输数据量

## 安全建议

1. **禁用旧版 SSL/TLS**：只使用 TLSv1.2 和 TLSv1.3
2. **使用强加密套件**：避免弱加密算法
3. **启用 HSTS**：强制使用 HTTPS
4. **定期更新证书**：避免证书过期
5. **保护私钥**：设置适当的文件权限

```bash
# 设置私钥权限
chmod 600 certs/key.pem
```

## 相关资源

- [Let's Encrypt 官网](https://letsencrypt.org/)
- [mkcert GitHub](https://github.com/FiloSottile/mkcert)
- [Nginx 官方文档](https://nginx.org/en/docs/)
- [Flask-SocketIO 文档](https://flask-socketio.readthedocs.io/)
- [SSL Labs 测试工具](https://www.ssllabs.com/ssltest/)

## 下一步

配置完 HTTPS 后：
1. 重启服务器
2. 访问 `https://localhost:5000/browser-check` 检查兼容性
3. 测试麦克风功能
4. 查看浏览器控制台确认没有安全警告
