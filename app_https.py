#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
HTTPS 模式的 WebSocket 服务器
用于开发环境的 HTTPS 测试

使用方法：
    1. 生成自签名证书：
       mkdir -p certs
       openssl req -x509 -newkey rsa:4096 -nodes -out certs/cert.pem -keyout certs/key.pem -days 365 -subj "/C=CN/ST=Beijing/L=Beijing/O=Dev/OU=Dev/CN=localhost"
    
    2. 启动服务器：
       python app_https.py
    
    3. 访问：
       https://localhost:5000

注意：浏览器会显示安全警告（因为是自签名证书），点击"继续访问"即可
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
        logger.error('=' * 80)
        logger.error('证书文件不存在！')
        logger.error('=' * 80)
        logger.error('')
        logger.error('请先运行以下命令生成自签名证书：')
        logger.error('')
        logger.error('mkdir -p certs')
        logger.error('openssl req -x509 -newkey rsa:4096 -nodes \\')
        logger.error('  -out certs/cert.pem \\')
        logger.error('  -keyout certs/key.pem \\')
        logger.error('  -days 365 \\')
        logger.error('  -subj "/C=CN/ST=Beijing/L=Beijing/O=Dev/OU=Dev/CN=localhost"')
        logger.error('')
        logger.error('或者使用快速启动脚本：')
        logger.error('  chmod +x start_https.sh')
        logger.error('  ./start_https.sh')
        logger.error('')
        logger.error('=' * 80)
        exit(1)
    
    # 确保必要的目录存在
    os.makedirs('static', exist_ok=True)
    os.makedirs('templates', exist_ok=True)
    
    logger.info('=' * 80)
    logger.info('启动 HTTPS WebSocket 服务器...')
    logger.info('=' * 80)
    logger.info('')
    logger.info('访问地址: https://localhost:5000')
    logger.info('浏览器检查: https://localhost:5000/browser-check')
    logger.info('')
    logger.warning('⚠️  注意：使用自签名证书，浏览器会显示安全警告')
    logger.warning('    请点击"高级" → "继续访问"即可')
    logger.info('')
    logger.info('按 Ctrl+C 停止服务器')
    logger.info('=' * 80)
    logger.info('')
    
    try:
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
    except KeyboardInterrupt:
        logger.info('')
        logger.info('服务器已停止')
    except Exception as e:
        logger.error(f'启动服务器失败: {str(e)}', exc_info=True)
        exit(1)
