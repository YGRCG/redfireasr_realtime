#!/bin/bash

echo "=========================================="
echo "HTTPS 服务器启动脚本"
echo "=========================================="
echo ""

# 检查证书是否存在
if [ ! -f "certs/cert.pem" ] || [ ! -f "certs/key.pem" ]; then
    echo "📝 证书不存在，正在生成自签名证书..."
    echo ""
    
    # 创建证书目录
    mkdir -p certs
    
    # 生成自签名证书
    openssl req -x509 -newkey rsa:4096 -nodes \
        -out certs/cert.pem \
        -keyout certs/key.pem \
        -days 365 \
        -subj "/C=CN/ST=Beijing/L=Beijing/O=Dev/OU=Dev/CN=localhost"
    
    if [ $? -eq 0 ]; then
        echo ""
        echo "✅ 证书生成完成！"
        echo ""
        echo "证书位置："
        echo "  - 证书: certs/cert.pem"
        echo "  - 私钥: certs/key.pem"
        echo "  - 有效期: 365 天"
        echo ""
    else
        echo ""
        echo "❌ 证书生成失败！"
        echo "请检查是否安装了 OpenSSL"
        exit 1
    fi
else
    echo "✅ 证书已存在"
    echo ""
    echo "证书信息："
    openssl x509 -in certs/cert.pem -noout -subject -dates
    echo ""
fi

# 设置私钥权限
chmod 600 certs/key.pem
echo "🔒 已设置私钥权限"
echo ""

echo "=========================================="
echo "🚀 启动 HTTPS 服务器..."
echo "=========================================="
echo ""

# 启动服务器
python3 app_https.py
