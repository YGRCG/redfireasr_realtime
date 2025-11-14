#!/bin/bash

# 生产环境部署脚本
# 用于快速部署实时语音识别系统到生产环境

set -e  # 遇到错误立即退出

echo "=========================================="
echo "实时语音识别系统 - 生产环境部署"
echo "=========================================="
echo ""

# ============================================
# 配置变量
# ============================================

DOMAIN="example.com"  # 修改为你的域名
EMAIL="admin@example.com"  # 修改为你的邮箱
APP_DIR="/var/www/asr"  # 应用目录
APP_USER="www-data"  # 运行应用的用户
PYTHON_VERSION="python3"

# ============================================
# 检查权限
# ============================================

if [ "$EUID" -ne 0 ]; then 
    echo "❌ 请使用 root 权限运行此脚本"
    echo "   sudo ./deploy_production.sh"
    exit 1
fi

echo "✅ 权限检查通过"
echo ""

# ============================================
# 安装系统依赖
# ============================================

echo "📦 安装系统依赖..."
echo ""

apt update
apt install -y \
    python3 \
    python3-pip \
    python3-venv \
    nginx \
    certbot \
    python3-certbot-nginx \
    git \
    supervisor

echo "✅ 系统依赖安装完成"
echo ""

# ============================================
# 创建应用目录
# ============================================

echo "📁 创建应用目录..."
echo ""

mkdir -p $APP_DIR
mkdir -p $APP_DIR/logs
mkdir -p $APP_DIR/certs

echo "✅ 应用目录创建完成"
echo ""

# ============================================
# 复制应用文件
# ============================================

echo "📋 复制应用文件..."
echo ""

# 假设当前目录是应用源码目录
cp -r ./* $APP_DIR/
chown -R $APP_USER:$APP_USER $APP_DIR

echo "✅ 应用文件复制完成"
echo ""

# ============================================
# 创建 Python 虚拟环境
# ============================================

echo "🐍 创建 Python 虚拟环境..."
echo ""

cd $APP_DIR
sudo -u $APP_USER $PYTHON_VERSION -m venv venv
sudo -u $APP_USER venv/bin/pip install --upgrade pip
sudo -u $APP_USER venv/bin/pip install -r requirements.txt
sudo -u $APP_USER venv/bin/pip install gunicorn eventlet

echo "✅ Python 环境配置完成"
echo ""

# ============================================
# 配置 Nginx
# ============================================

echo "🌐 配置 Nginx..."
echo ""

# 创建 Nginx 配置
cat > /etc/nginx/sites-available/asr << EOF
server {
    listen 80;
    listen [::]:80;
    server_name $DOMAIN www.$DOMAIN;
    
    location /.well-known/acme-challenge/ {
        root /var/www/certbot;
    }
    
    location / {
        return 301 https://\$server_name\$request_uri;
    }
}

server {
    listen 443 ssl http2;
    listen [::]:443 ssl http2;
    server_name $DOMAIN www.$DOMAIN;
    
    ssl_certificate /etc/letsencrypt/live/$DOMAIN/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/$DOMAIN/privkey.pem;
    
    ssl_protocols TLSv1.2 TLSv1.3;
    ssl_ciphers HIGH:!aNULL:!MD5;
    ssl_prefer_server_ciphers on;
    ssl_session_cache shared:SSL:10m;
    ssl_session_timeout 10m;
    
    add_header Strict-Transport-Security "max-age=63072000" always;
    
    access_log /var/log/nginx/asr_access.log;
    error_log /var/log/nginx/asr_error.log;
    
    location /static/ {
        alias $APP_DIR/static/;
        expires 30d;
        add_header Cache-Control "public, immutable";
    }
    
    location /socket.io/ {
        proxy_pass http://127.0.0.1:5000;
        proxy_http_version 1.1;
        proxy_set_header Upgrade \$http_upgrade;
        proxy_set_header Connection "upgrade";
        proxy_set_header Host \$host;
        proxy_set_header X-Real-IP \$remote_addr;
        proxy_set_header X-Forwarded-For \$proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto \$scheme;
        proxy_read_timeout 86400;
        proxy_send_timeout 86400;
        proxy_buffering off;
    }
    
    location / {
        proxy_pass http://127.0.0.1:5000;
        proxy_set_header Host \$host;
        proxy_set_header X-Real-IP \$remote_addr;
        proxy_set_header X-Forwarded-For \$proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto \$scheme;
    }
    
    client_max_body_size 10M;
}
EOF

# 启用站点
ln -sf /etc/nginx/sites-available/asr /etc/nginx/sites-enabled/

# 测试配置
nginx -t

echo "✅ Nginx 配置完成"
echo ""

# ============================================
# 获取 SSL 证书
# ============================================

echo "🔒 获取 SSL 证书..."
echo ""

# 临时启动 Nginx（用于 Let's Encrypt 验证）
systemctl start nginx

# 获取证书
certbot certonly --nginx -d $DOMAIN -d www.$DOMAIN --email $EMAIL --agree-tos --non-interactive

# 重载 Nginx
systemctl reload nginx

echo "✅ SSL 证书获取完成"
echo ""

# ============================================
# 配置 Supervisor
# ============================================

echo "⚙️  配置 Supervisor..."
echo ""

cat > /etc/supervisor/conf.d/asr.conf << EOF
[program:asr]
command=$APP_DIR/venv/bin/gunicorn -c $APP_DIR/gunicorn_config.py app:app
directory=$APP_DIR
user=$APP_USER
autostart=true
autorestart=true
redirect_stderr=true
stdout_logfile=$APP_DIR/logs/supervisor.log
environment=PATH="$APP_DIR/venv/bin"
EOF

# 重载 Supervisor
supervisorctl reread
supervisorctl update
supervisorctl start asr

echo "✅ Supervisor 配置完成"
echo ""

# ============================================
# 配置自动续期
# ============================================

echo "🔄 配置证书自动续期..."
echo ""

# 添加 cron 任务
(crontab -l 2>/dev/null; echo "0 2 * * * certbot renew --quiet --post-hook 'systemctl reload nginx'") | crontab -

echo "✅ 自动续期配置完成"
echo ""

# ============================================
# 配置防火墙
# ============================================

echo "🔥 配置防火墙..."
echo ""

if command -v ufw &> /dev/null; then
    ufw allow 'Nginx Full'
    ufw allow OpenSSH
    ufw --force enable
    echo "✅ UFW 防火墙配置完成"
elif command -v firewall-cmd &> /dev/null; then
    firewall-cmd --permanent --add-service=http
    firewall-cmd --permanent --add-service=https
    firewall-cmd --reload
    echo "✅ Firewalld 防火墙配置完成"
else
    echo "⚠️  未检测到防火墙，请手动配置"
fi

echo ""

# ============================================
# 检查服务状态
# ============================================

echo "🔍 检查服务状态..."
echo ""

echo "Nginx 状态:"
systemctl status nginx --no-pager | head -n 3

echo ""
echo "应用状态:"
supervisorctl status asr

echo ""

# ============================================
# 完成
# ============================================

echo "=========================================="
echo "✅ 部署完成！"
echo "=========================================="
echo ""
echo "访问地址: https://$DOMAIN"
echo "浏览器检查: https://$DOMAIN/browser-check"
echo ""
echo "管理命令:"
echo "  - 查看应用日志: tail -f $APP_DIR/logs/supervisor.log"
echo "  - 重启应用: supervisorctl restart asr"
echo "  - 停止应用: supervisorctl stop asr"
echo "  - 启动应用: supervisorctl start asr"
echo "  - 重载 Nginx: systemctl reload nginx"
echo "  - 续期证书: certbot renew"
echo ""
echo "注意事项:"
echo "  1. 确保域名 DNS 已正确指向服务器 IP"
echo "  2. 检查防火墙是否允许 80 和 443 端口"
echo "  3. 定期检查日志文件"
echo "  4. 定期更新系统和依赖包"
echo ""
echo "=========================================="
