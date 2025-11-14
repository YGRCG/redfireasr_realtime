/**
 * 实时语音识别前端应用
 */

/**
 * AudioCapture 音频采集模块
 * 负责管理麦克风访问和音频数据采集
 * 优化版本：支持AudioWorklet，降低延迟，提升性能
 */
class AudioCapture {
    constructor(sampleRate = 16000) {
        this.targetSampleRate = sampleRate;
        this.audioContext = null;
        this.mediaStream = null;
        this.sourceNode = null;
        this.processorNode = null;
        this.workletNode = null;
        this.isCapturing = false;
        this.audioDataCallback = null;
        this.errorCallback = null;
        this.useWorklet = false; // 是否使用AudioWorklet
        this.audioBuffer = []; // 音频缓冲区，用于批量发送
        this.bufferThreshold = 1600; // 缓冲区阈值（字节）
    }

    /**
     * 启动麦克风采集
     * 优化版本：优先使用AudioWorklet，降低延迟
     */
    async start() {
        try {
            console.log('开始启动音频采集...');
            console.log('浏览器信息:', {
                userAgent: navigator.userAgent,
                hasGetUserMedia: !!(navigator.mediaDevices && navigator.mediaDevices.getUserMedia),
                hasAudioContext: !!(window.AudioContext || window.webkitAudioContext),
                isSecureContext: window.isSecureContext,
                protocol: location.protocol,
                hostname: location.hostname
            });
            
            // 请求麦克风权限 - 优化音频约束以提升兼容性
            const constraints = {
                audio: {
                    channelCount: { ideal: 1 },
                    sampleRate: { ideal: this.targetSampleRate },
                    echoCancellation: { ideal: true },
                    noiseSuppression: { ideal: true },
                    autoGainControl: { ideal: true },
                    // 降低延迟
                    latency: { ideal: 0.01 }
                }
            };

            console.log('请求麦克风权限，约束条件:', constraints);
            this.mediaStream = await navigator.mediaDevices.getUserMedia(constraints);
            console.log('麦克风权限已获取，媒体流:', this.mediaStream);

            // 创建 AudioContext - 兼容性处理
            const AudioContextClass = window.AudioContext || window.webkitAudioContext;
            this.audioContext = new AudioContextClass({
                sampleRate: this.targetSampleRate,
                latencyHint: 'interactive' // 优化延迟
            });

            // 创建音频源节点
            this.sourceNode = this.audioContext.createMediaStreamSource(this.mediaStream);

            // 尝试使用 AudioWorklet（更低延迟，更好性能）
            // 如果不支持，回退到 ScriptProcessorNode
            try {
                if (this.audioContext.audioWorklet && typeof this.audioContext.audioWorklet.addModule === 'function') {
                    await this.startWithWorklet();
                } else {
                    throw new Error('AudioWorklet not supported');
                }
            } catch (workletError) {
                console.warn('AudioWorklet不可用，使用ScriptProcessorNode:', workletError.message);
                this.startWithScriptProcessor();
            }

            this.isCapturing = true;
            console.log(`音频采集已启动 (${this.useWorklet ? 'AudioWorklet' : 'ScriptProcessor'})`);
        } catch (error) {
            console.error('启动音频采集失败:', error);
            if (this.errorCallback) {
                this.errorCallback(error);
            }
            throw error;
        }
    }

    /**
     * 使用 AudioWorklet 启动（低延迟）
     */
    async startWithWorklet() {
        // 创建内联 AudioWorklet 处理器
        const workletCode = `
            class AudioCaptureProcessor extends AudioWorkletProcessor {
                constructor() {
                    super();
                    this.bufferSize = 0;
                    this.buffer = new Float32Array(4096);
                }
                
                process(inputs, outputs, parameters) {
                    const input = inputs[0];
                    if (input && input[0]) {
                        const inputData = input[0];
                        
                        // 累积音频数据
                        for (let i = 0; i < inputData.length; i++) {
                            this.buffer[this.bufferSize++] = inputData[i];
                            
                            // 当缓冲区达到800个样本时发送
                            if (this.bufferSize >= 800) {
                                this.port.postMessage(this.buffer.slice(0, this.bufferSize));
                                this.bufferSize = 0;
                            }
                        }
                    }
                    return true;
                }
            }
            
            registerProcessor('audio-capture-processor', AudioCaptureProcessor);
        `;

        const blob = new Blob([workletCode], { type: 'application/javascript' });
        const workletUrl = URL.createObjectURL(blob);

        await this.audioContext.audioWorklet.addModule(workletUrl);
        URL.revokeObjectURL(workletUrl);

        this.workletNode = new AudioWorkletNode(this.audioContext, 'audio-capture-processor');
        
        this.workletNode.port.onmessage = (event) => {
            if (!this.isCapturing) return;
            
            const float32Data = event.data;
            const pcmData = this.convertToPCM16(float32Data);
            
            if (this.audioDataCallback) {
                this.audioDataCallback(pcmData);
            }
        };

        this.sourceNode.connect(this.workletNode);
        this.workletNode.connect(this.audioContext.destination);
        this.useWorklet = true;
    }

    /**
     * 使用 ScriptProcessorNode 启动（兼容性回退）
     */
    startWithScriptProcessor() {
        // 使用较小的缓冲区以降低延迟
        const bufferSize = 2048; // 降低到2048以减少延迟
        this.processorNode = this.audioContext.createScriptProcessor(bufferSize, 1, 1);

        // 音频处理回调 - 优化版本
        this.processorNode.onaudioprocess = (event) => {
            if (!this.isCapturing) return;

            const inputData = event.inputBuffer.getChannelData(0);
            const pcmData = this.convertToPCM16(inputData);

            // 添加到缓冲区
            this.audioBuffer.push(...pcmData);

            // 当缓冲区达到阈值时发送
            const samplesPerChunk = this.bufferThreshold / 2; // 800个样本
            while (this.audioBuffer.length >= samplesPerChunk) {
                const chunk = new Int16Array(this.audioBuffer.splice(0, samplesPerChunk));
                if (this.audioDataCallback) {
                    this.audioDataCallback(chunk);
                }
            }
        };

        // 连接音频节点
        this.sourceNode.connect(this.processorNode);
        this.processorNode.connect(this.audioContext.destination);
        this.useWorklet = false;
    }

    /**
     * 停止麦克风采集
     * 优化版本：正确清理所有资源
     */
    stop() {
        this.isCapturing = false;

        // 清理 AudioWorklet 节点
        if (this.workletNode) {
            try {
                this.workletNode.port.onmessage = null;
                this.workletNode.disconnect();
            } catch (e) {
                console.warn('清理worklet节点失败:', e);
            }
            this.workletNode = null;
        }

        // 清理 ScriptProcessor 节点
        if (this.processorNode) {
            try {
                this.processorNode.onaudioprocess = null;
                this.processorNode.disconnect();
            } catch (e) {
                console.warn('清理processor节点失败:', e);
            }
            this.processorNode = null;
        }

        // 清理音频源节点
        if (this.sourceNode) {
            try {
                this.sourceNode.disconnect();
            } catch (e) {
                console.warn('清理source节点失败:', e);
            }
            this.sourceNode = null;
        }

        // 停止媒体流
        if (this.mediaStream) {
            this.mediaStream.getTracks().forEach(track => {
                track.stop();
            });
            this.mediaStream = null;
        }

        // 关闭 AudioContext
        if (this.audioContext && this.audioContext.state !== 'closed') {
            this.audioContext.close().catch(e => {
                console.warn('关闭AudioContext失败:', e);
            });
            this.audioContext = null;
        }

        // 清空缓冲区
        this.audioBuffer = [];

        console.log('音频采集已停止，资源已清理');
    }

    /**
     * 将 Float32Array 音频数据转换为 16位 PCM 格式
     * @param {Float32Array} float32Array - 输入的浮点音频数据 (范围 -1.0 到 1.0)
     * @returns {Int16Array} 16位 PCM 数据
     */
    convertToPCM16(float32Array) {
        const int16Array = new Int16Array(float32Array.length);
        for (let i = 0; i < float32Array.length; i++) {
            // 将 -1.0 到 1.0 的浮点数转换为 -32768 到 32767 的整数
            let sample = Math.max(-1, Math.min(1, float32Array[i]));
            sample = sample < 0 ? sample * 0x8000 : sample * 0x7FFF;
            int16Array[i] = Math.round(sample);
        }
        return int16Array;
    }

    /**
     * 注册音频数据回调
     * @param {Function} callback - 回调函数，接收 Int16Array 参数
     */
    onAudioData(callback) {
        this.audioDataCallback = callback;
    }

    /**
     * 注册错误回调
     * @param {Function} callback - 回调函数，接收 Error 参数
     */
    onError(callback) {
        this.errorCallback = callback;
    }
}

/**
 * WebSocketClient 通信模块
 * 负责管理与后端的 WebSocket 连接和消息传输
 */
class WebSocketClient {
    constructor(serverUrl = null) {
        this.serverUrl = serverUrl;
        this.socket = null;
        this.isConnected = false;
        this.resultCallback = null;
        this.statusCallback = null;
        this.errorCallback = null;
        this.reconnectAttempts = 3;
        this.reconnectDelay = 1000;
        this.currentReconnectAttempt = 0;
        this.manualDisconnect = false;
    }

    /**
     * 建立 WebSocket 连接
     */
    connect() {
        console.log('正在连接到服务器...');
        this.manualDisconnect = false;
        
        // 创建 Socket.IO 连接
        const options = {
            transports: ['websocket', 'polling'],
            reconnection: true,
            reconnectionAttempts: this.reconnectAttempts,
            reconnectionDelay: this.reconnectDelay,
            reconnectionDelayMax: 5000,
            timeout: 10000
        };

        this.socket = this.serverUrl ? io(this.serverUrl, options) : io(options);
        
        // 连接成功事件
        this.socket.on('connect', () => {
            console.log('WebSocket 已连接');
            this.isConnected = true;
            this.currentReconnectAttempt = 0;
            if (this.statusCallback) {
                this.statusCallback({ status: 'connected' });
            }
        });
        
        // 连接断开事件
        this.socket.on('disconnect', (reason) => {
            console.log('WebSocket 已断开:', reason);
            this.isConnected = false;
            
            let userMessage = '连接已断开';
            if (reason === 'io server disconnect') {
                userMessage = '服务器主动断开连接';
            } else if (reason === 'transport close') {
                userMessage = '网络连接中断';
            } else if (reason === 'ping timeout') {
                userMessage = '连接超时';
            }
            
            if (this.statusCallback) {
                this.statusCallback({ status: 'disconnected', reason: userMessage });
            }
            
            // 如果不是手动断开，尝试重连
            if (!this.manualDisconnect && reason !== 'io client disconnect') {
                this.handleReconnect();
            }
        });
        
        // 连接错误事件
        this.socket.on('connect_error', (error) => {
            console.error('连接错误:', error);
            this.currentReconnectAttempt++;
            
            let errorMessage = '连接失败';
            if (error.message.includes('timeout')) {
                errorMessage = '连接超时，请检查网络';
            } else if (error.message.includes('refused')) {
                errorMessage = '服务器拒绝连接，请确认服务器已启动';
            } else if (error.message.includes('ECONNREFUSED')) {
                errorMessage = '无法连接到服务器，请确认服务器地址';
            }
            
            if (this.currentReconnectAttempt <= this.reconnectAttempts) {
                errorMessage += ` (重试 ${this.currentReconnectAttempt}/${this.reconnectAttempts})`;
            } else {
                errorMessage += ' - 已达到最大重试次数';
            }
            
            if (this.errorCallback) {
                this.errorCallback({ message: errorMessage });
            }
            
            if (this.statusCallback) {
                this.statusCallback({ status: 'error' });
            }
        });
        
        // 重连尝试事件
        this.socket.on('reconnect_attempt', (attemptNumber) => {
            console.log(`尝试重连 (${attemptNumber}/${this.reconnectAttempts})...`);
            if (this.statusCallback) {
                this.statusCallback({ status: 'connecting' });
            }
        });
        
        // 重连失败事件
        this.socket.on('reconnect_failed', () => {
            console.error('重连失败，已达到最大重试次数');
            if (this.errorCallback) {
                this.errorCallback({ 
                    message: '无法连接到服务器，请检查网络连接或稍后重试',
                    critical: true
                });
            }
            if (this.statusCallback) {
                this.statusCallback({ status: 'error' });
            }
        });
        
        // 重连成功事件
        this.socket.on('reconnect', (attemptNumber) => {
            console.log(`重连成功 (尝试了 ${attemptNumber} 次)`);
            this.currentReconnectAttempt = 0;
            if (this.errorCallback) {
                this.errorCallback({ 
                    message: '重新连接成功',
                    type: 'success'
                });
            }
        });
        
        // 接收状态消息
        this.socket.on('status', (data) => {
            console.log('状态消息:', data);
            if (this.statusCallback) {
                this.statusCallback(data);
            }
        });
        
        // 接收识别结果
        this.socket.on('result', (data) => {
            console.log('识别结果:', data);
            if (this.resultCallback) {
                this.resultCallback(data);
            }
        });
        
        // 接收错误消息
        this.socket.on('error', (data) => {
            console.error('服务器错误:', data);
            if (this.errorCallback) {
                this.errorCallback(data);
            }
        });
    }
    
    /**
     * 处理重连逻辑
     */
    handleReconnect() {
        if (this.currentReconnectAttempt < this.reconnectAttempts) {
            console.log('准备重连...');
            if (this.statusCallback) {
                this.statusCallback({ status: 'connecting' });
            }
        }
    }

    /**
     * 断开 WebSocket 连接
     */
    disconnect() {
        if (this.socket) {
            this.manualDisconnect = true;
            this.socket.disconnect();
            this.socket = null;
            this.isConnected = false;
            this.currentReconnectAttempt = 0;
            console.log('WebSocket 连接已断开');
        }
    }

    /**
     * 发送音频数据
     * @param {ArrayBuffer|Int16Array} audioData - 音频数据
     */
    sendAudioData(audioData) {
        if (!this.isConnected || !this.socket) {
            console.warn('WebSocket 未连接，无法发送音频数据');
            return;
        }

        try {
            // 将音频数据转换为 base64
            let base64Data;
            if (audioData instanceof Int16Array) {
                base64Data = this.arrayBufferToBase64(audioData.buffer);
            } else if (audioData instanceof ArrayBuffer) {
                base64Data = this.arrayBufferToBase64(audioData);
            } else {
                throw new Error('不支持的音频数据格式');
            }

            // 发送音频数据消息
            this.socket.emit('message', {
                type: 'audio_data',
                data: base64Data
            });
        } catch (error) {
            console.error('发送音频数据失败:', error);
            if (this.errorCallback) {
                this.errorCallback({ message: '发送音频数据失败: ' + error.message });
            }
        }
    }

    /**
     * 发送控制消息
     * @param {string} controlType - 控制类型 ('start_recording' 或 'stop_recording')
     */
    sendControl(controlType) {
        if (!this.isConnected || !this.socket) {
            console.warn('WebSocket 未连接，无法发送控制消息');
            return;
        }

        try {
            console.log('发送控制消息:', controlType);
            this.socket.emit('message', {
                type: controlType
            });
        } catch (error) {
            console.error('发送控制消息失败:', error);
            if (this.errorCallback) {
                this.errorCallback({ message: '发送控制消息失败: ' + error.message });
            }
        }
    }

    /**
     * 注册识别结果回调
     * @param {Function} callback - 回调函数，接收识别结果对象
     */
    onResult(callback) {
        this.resultCallback = callback;
    }

    /**
     * 注册状态变化回调
     * @param {Function} callback - 回调函数，接收状态对象
     */
    onStatus(callback) {
        this.statusCallback = callback;
    }

    /**
     * 注册错误回调
     * @param {Function} callback - 回调函数，接收错误对象
     */
    onError(callback) {
        this.errorCallback = callback;
    }

    /**
     * 将 ArrayBuffer 转换为 base64 字符串
     * @param {ArrayBuffer} buffer - 输入的 ArrayBuffer
     * @returns {string} base64 编码的字符串
     */
    arrayBufferToBase64(buffer) {
        const bytes = new Uint8Array(buffer);
        let binary = '';
        for (let i = 0; i < bytes.byteLength; i++) {
            binary += String.fromCharCode(bytes[i]);
        }
        return window.btoa(binary);
    }
}

/**
 * UIController 界面控制模块
 * 负责管理用户界面交互和显示
 */
class UIController {
    constructor() {
        // UI 元素
        this.connectionStatus = document.getElementById('connection-status');
        this.recordingStatus = document.getElementById('recording-status');
        this.startBtn = document.getElementById('start-btn');
        this.stopBtn = document.getElementById('stop-btn');
        this.clearBtn = document.getElementById('clear-btn');
        this.resultsDiv = document.getElementById('results');
        
        // 状态
        this.isConnected = false;
        this.isRecording = false;
        
        // 当前识别结果缓存（用于更新）
        this.currentResults = new Map(); // key: id, value: result element
        
        // 通知容器
        this.notificationContainer = null;
        this.createNotificationContainer();
        
        // 初始化按钮状态
        this.updateButtonStates();
    }
    
    /**
     * 创建通知容器
     */
    createNotificationContainer() {
        this.notificationContainer = document.createElement('div');
        this.notificationContainer.id = 'notification-container';
        this.notificationContainer.style.cssText = `
            position: fixed;
            top: 20px;
            right: 20px;
            z-index: 1000;
            max-width: 400px;
        `;
        document.body.appendChild(this.notificationContainer);
    }

    /**
     * 更新连接状态显示
     * @param {string} text - 状态文本
     * @param {string} status - 状态类型 ('connected', 'disconnected', 'connecting', 'error')
     */
    updateStatus(status) {
        let text, statusClass;
        
        if (typeof status === 'string') {
            // 兼容旧的调用方式
            text = status;
            statusClass = 'disconnected';
        } else if (typeof status === 'object') {
            // 新的调用方式
            if (status.status === 'connected') {
                text = '已连接';
                statusClass = 'connected';
                this.isConnected = true;
            } else if (status.status === 'disconnected') {
                text = '未连接';
                statusClass = 'disconnected';
                this.isConnected = false;
                this.isRecording = false;
                this.updateRecordingState(false);
            } else if (status.status === 'connecting') {
                text = '连接中...';
                statusClass = 'connecting';
                this.isConnected = false;
            } else if (status.status === 'error') {
                text = '连接错误';
                statusClass = 'error';
                this.isConnected = false;
            } else {
                text = status.status || '未知状态';
                statusClass = 'disconnected';
            }
        }
        
        this.connectionStatus.textContent = text;
        this.connectionStatus.className = 'status-value status-' + statusClass;
        this.updateButtonStates();
    }

    /**
     * 更新录音状态显示
     * @param {boolean} isRecording - 是否正在录音
     */
    updateRecordingState(isRecording) {
        this.isRecording = isRecording;
        
        if (isRecording) {
            this.recordingStatus.textContent = '录音中';
            this.recordingStatus.className = 'status-value status-recording';
        } else {
            this.recordingStatus.textContent = '已停止';
            this.recordingStatus.className = 'status-value status-stopped';
        }
        
        this.updateButtonStates();
    }

    /**
     * 更新按钮状态
     */
    updateButtonStates() {
        this.startBtn.disabled = !this.isConnected || this.isRecording;
        this.stopBtn.disabled = !this.isConnected || !this.isRecording;
    }

    /**
     * 添加识别结果
     * @param {Object} result - 识别结果对象 {type, id, text, ts, latency}
     */
    appendResult(result) {
        const resultId = result.id || 0;
        
        // 如果是 'begin' 类型，创建新的结果项
        if (result.type === 'begin') {
            const resultItem = this.createResultElement(result);
            this.resultsDiv.appendChild(resultItem);
            this.currentResults.set(resultId, resultItem);
            this.scrollToBottom();
        }
        // 如果是 'changed' 或 'end' 类型，更新现有结果
        else if (result.type === 'changed' || result.type === 'end') {
            this.updateCurrentResult(result);
        }
    }

    /**
     * 更新当前识别结果
     * @param {Object} result - 识别结果对象
     */
    updateCurrentResult(result) {
        const resultId = result.id || 0;
        const existingItem = this.currentResults.get(resultId);
        
        if (existingItem) {
            // 更新现有结果的文本
            const textElement = existingItem.querySelector('.result-text');
            if (textElement && result.text) {
                textElement.textContent = result.text;
            }
            
            // 如果是 'end' 类型，标记为最终结果
            if (result.type === 'end') {
                existingItem.style.borderLeftColor = '#28a745'; // 绿色表示完成
                // 从缓存中移除，因为这是最终结果
                this.currentResults.delete(resultId);
            }
        } else {
            // 如果不存在，创建新的结果项
            const resultItem = this.createResultElement(result);
            this.resultsDiv.appendChild(resultItem);
            
            if (result.type !== 'end') {
                this.currentResults.set(resultId, resultItem);
            }
        }
        
        this.scrollToBottom();
    }

    /**
     * 创建结果元素
     * @param {Object} result - 识别结果对象
     * @returns {HTMLElement} 结果元素
     */
    createResultElement(result) {
        const resultItem = document.createElement('div');
        resultItem.className = 'result-item';
        resultItem.dataset.resultId = result.id || 0;
        
        // 根据类型设置边框颜色
        if (result.type === 'begin') {
            resultItem.style.borderLeftColor = '#ffc107'; // 黄色表示开始
        } else if (result.type === 'changed') {
            resultItem.style.borderLeftColor = '#17a2b8'; // 蓝色表示变化中
        } else if (result.type === 'end') {
            resultItem.style.borderLeftColor = '#28a745'; // 绿色表示完成
        }
        
        const timestamp = document.createElement('div');
        timestamp.className = 'result-timestamp';
        const time = new Date().toLocaleTimeString();
        const typeText = result.type === 'begin' ? '开始' : 
                        result.type === 'changed' ? '识别中' : '完成';
        timestamp.textContent = `[${time}] ID: ${result.id || 0} - ${typeText}`;
        
        const text = document.createElement('div');
        text.className = 'result-text';
        text.textContent = result.text || '(识别中...)';
        
        resultItem.appendChild(timestamp);
        resultItem.appendChild(text);
        
        return resultItem;
    }

    /**
     * 清除所有识别结果
     */
    clearResults() {
        this.resultsDiv.innerHTML = '';
        this.currentResults.clear();
        console.log('已清除识别结果');
    }

    /**
     * 显示错误消息
     * @param {string|Object} message - 错误消息或错误对象
     */
    showError(message) {
        let errorText = message;
        let errorType = 'error';
        let critical = false;
        
        if (typeof message === 'object') {
            errorText = message.message || '未知错误';
            errorType = message.type || 'error';
            critical = message.critical || false;
        }
        
        // 在结果区域显示错误
        const errorItem = document.createElement('div');
        errorItem.className = 'result-item error';
        errorItem.style.borderLeftColor = errorType === 'success' ? '#28a745' : '#dc3545';
        
        const timestamp = document.createElement('div');
        timestamp.className = 'result-timestamp';
        const typeLabel = errorType === 'success' ? '成功' : '错误';
        timestamp.textContent = `[${new Date().toLocaleTimeString()}] ${typeLabel}`;
        
        const text = document.createElement('div');
        text.className = 'result-text';
        text.style.color = errorType === 'success' ? '#28a745' : '#dc3545';
        text.textContent = errorText;
        
        errorItem.appendChild(timestamp);
        errorItem.appendChild(text);
        this.resultsDiv.appendChild(errorItem);
        
        this.scrollToBottom();
        
        // 显示通知
        this.showNotification(errorText, errorType, critical);
    }
    
    /**
     * 显示通知消息
     * @param {string} message - 通知消息
     * @param {string} type - 通知类型 ('error', 'success', 'warning', 'info')
     * @param {boolean} persistent - 是否持久显示（不自动消失）
     */
    showNotification(message, type = 'info', persistent = false) {
        const notification = document.createElement('div');
        notification.className = `notification notification-${type}`;
        
        // 设置样式
        const bgColors = {
            error: 'linear-gradient(135deg, #f8d7da 0%, #f5c6cb 100%)',
            success: 'linear-gradient(135deg, #d4edda 0%, #c3e6cb 100%)',
            warning: 'linear-gradient(135deg, #fff3cd 0%, #ffeaa7 100%)',
            info: 'linear-gradient(135deg, #d1ecf1 0%, #bee5eb 100%)'
        };
        
        const textColors = {
            error: '#721c24',
            success: '#155724',
            warning: '#856404',
            info: '#0c5460'
        };
        
        const borderColors = {
            error: '#dc3545',
            success: '#28a745',
            warning: '#ffc107',
            info: '#17a2b8'
        };
        
        const icons = {
            error: '❌',
            success: '✅',
            warning: '⚠️',
            info: 'ℹ️'
        };
        
        notification.style.cssText = `
            background: ${bgColors[type]};
            color: ${textColors[type]};
            padding: 14px 18px;
            border-radius: 8px;
            margin-bottom: 10px;
            border-left: 4px solid ${borderColors[type]};
            box-shadow: 0 4px 12px rgba(0, 0, 0, 0.15);
            animation: slideInRight 0.3s ease-out;
            display: flex;
            align-items: center;
            gap: 10px;
            font-size: 14px;
            line-height: 1.5;
            position: relative;
            max-width: 100%;
            word-wrap: break-word;
        `;
        
        // 添加图标
        const icon = document.createElement('span');
        icon.textContent = icons[type];
        icon.style.fontSize = '18px';
        notification.appendChild(icon);
        
        // 添加消息文本
        const messageText = document.createElement('span');
        messageText.textContent = message;
        messageText.style.flex = '1';
        messageText.style.whiteSpace = 'pre-wrap'; // 支持换行
        notification.appendChild(messageText);
        
        // 添加关闭按钮
        const closeBtn = document.createElement('button');
        closeBtn.textContent = '×';
        closeBtn.style.cssText = `
            background: none;
            border: none;
            color: ${textColors[type]};
            font-size: 24px;
            cursor: pointer;
            padding: 0;
            margin-left: 10px;
            line-height: 1;
            opacity: 0.7;
            transition: opacity 0.2s;
        `;
        closeBtn.onmouseover = () => closeBtn.style.opacity = '1';
        closeBtn.onmouseout = () => closeBtn.style.opacity = '0.7';
        closeBtn.onclick = () => {
            notification.style.animation = 'slideOutRight 0.3s ease-out';
            setTimeout(() => notification.remove(), 300);
        };
        notification.appendChild(closeBtn);
        
        // 添加到容器
        this.notificationContainer.appendChild(notification);
        
        // 自动消失（除非是持久通知或严重错误）
        if (!persistent) {
            const duration = type === 'error' ? 8000 : 5000;
            setTimeout(() => {
                if (notification.parentNode) {
                    notification.style.animation = 'slideOutRight 0.3s ease-out';
                    setTimeout(() => notification.remove(), 300);
                }
            }, duration);
        }
    }

    /**
     * 滚动到底部（显示最新结果）
     */
    scrollToBottom() {
        this.resultsDiv.scrollTop = this.resultsDiv.scrollHeight;
    }

    /**
     * 注册按钮点击事件
     * @param {Function} onStart - 开始录音回调
     * @param {Function} onStop - 停止录音回调
     * @param {Function} onClear - 清除记录回调
     */
    registerEventHandlers(onStart, onStop, onClear) {
        this.startBtn.addEventListener('click', onStart);
        this.stopBtn.addEventListener('click', onStop);
        this.clearBtn.addEventListener('click', onClear);
    }
}

// WebSocketClient 实例
let wsClient = null;

// AudioCapture 实例
let audioCapture = null;

// UIController 实例
let uiController = null;

// 状态
let isConnected = false;
let isRecording = false;

/**
 * 初始化 WebSocket 连接
 */
function initWebSocket() {
    console.log('初始化 WebSocket 客户端...');
    uiController.updateStatus({ status: 'connecting' });
    uiController.showNotification('正在连接到服务器...', 'info');
    
    // 创建 WebSocketClient 实例
    wsClient = new WebSocketClient();
    
    // 注册状态回调
    wsClient.onStatus((data) => {
        if (data.status === 'connected') {
            isConnected = true;
            uiController.updateStatus(data);
            uiController.showNotification('已成功连接到服务器', 'success');
        } else if (data.status === 'disconnected') {
            isConnected = false;
            isRecording = false;
            uiController.updateStatus(data);
            
            // 如果正在录音，停止音频采集
            if (audioCapture) {
                audioCapture.stop();
            }
            
            // 显示断开连接的原因
            if (data.reason) {
                uiController.showNotification(data.reason, 'warning');
            }
        } else if (data.status === 'connecting') {
            uiController.updateStatus(data);
        } else if (data.status === 'error') {
            uiController.updateStatus(data);
        } else if (data.status === 'recording') {
            uiController.updateRecordingState(true);
        } else if (data.status === 'stopped') {
            uiController.updateRecordingState(false);
        }
    });
    
    // 注册识别结果回调
    wsClient.onResult((result) => {
        uiController.appendResult(result);
    });
    
    // 注册错误回调
    wsClient.onError((error) => {
        uiController.showError(error);
    });
    
    // 建立连接
    try {
        wsClient.connect();
    } catch (error) {
        console.error('初始化 WebSocket 失败:', error);
        uiController.showError({
            message: '初始化连接失败: ' + error.message,
            critical: true
        });
        uiController.updateStatus({ status: 'error' });
    }
}



/**
 * 开始录音
 */
async function startRecording() {
    if (!isConnected) {
        uiController.showError({
            message: '未连接到服务器，请等待连接建立',
            type: 'warning'
        });
        return;
    }
    
    try {
        // 创建 AudioCapture 实例
        if (!audioCapture) {
            audioCapture = new AudioCapture(16000);
            
            // 注册音频数据回调
            audioCapture.onAudioData((pcmData) => {
                if (isRecording && wsClient && isConnected) {
                    // 使用 WebSocketClient 发送音频数据
                    wsClient.sendAudioData(pcmData);
                }
            });
            
            // 注册错误回调
            audioCapture.onError((error) => {
                console.error('音频采集错误:', error);
                handleAudioError(error);
                stopRecording();
            });
        }
        
        // 启动音频采集
        await audioCapture.start();
        
        // 使用 WebSocketClient 发送开始录音消息
        wsClient.sendControl('start_recording');
        isRecording = true;
        uiController.updateRecordingState(true);
        uiController.showNotification('开始录音', 'success');
    } catch (error) {
        console.error('启动录音失败:', error);
        handleAudioError(error);
        isRecording = false;
        uiController.updateRecordingState(false);
    }
}

/**
 * 处理音频错误
 * @param {Error} error - 错误对象
 */
function handleAudioError(error) {
    let errorMessage = '音频采集错误';
    let suggestions = '';
    
    console.error('音频错误详情:', {
        name: error.name,
        message: error.message,
        stack: error.stack
    });
    
    if (error.name === 'NotAllowedError' || error.name === 'PermissionDeniedError') {
        errorMessage = '麦克风权限被拒绝';
        suggestions = '请点击浏览器地址栏的麦克风图标，允许访问麦克风，然后重新点击"开始录音"';
    } else if (error.name === 'NotFoundError' || error.name === 'DevicesNotFoundError') {
        errorMessage = '未找到麦克风设备';
        suggestions = '请检查：1) 麦克风是否已连接 2) 系统设置中麦克风是否启用 3) 浏览器是否有权限访问麦克风';
    } else if (error.name === 'NotReadableError' || error.name === 'TrackStartError') {
        errorMessage = '无法访问麦克风';
        suggestions = '麦克风可能正被其他应用占用。请关闭其他使用麦克风的应用（如视频会议软件、录音软件等），然后重试';
    } else if (error.name === 'OverconstrainedError' || error.name === 'ConstraintNotSatisfiedError') {
        errorMessage = '麦克风不支持所需的音频格式';
        suggestions = '您的麦克风可能不支持 16000Hz 采样率。请尝试使用其他麦克风设备';
    } else if (error.name === 'TypeError') {
        errorMessage = '浏览器不支持音频采集功能';
        suggestions = '请使用以下浏览器的最新版本：Chrome 90+、Firefox 88+、Safari 14+、Edge 90+';
    } else if (error.name === 'SecurityError') {
        errorMessage = '安全限制阻止访问麦克风';
        suggestions = '请确保：1) 使用 HTTPS 协议访问（或在 localhost 测试）2) 浏览器安全设置允许麦克风访问';
    } else {
        errorMessage = '音频采集失败';
        suggestions = `错误信息: ${error.message}。请尝试：1) 刷新页面 2) 重启浏览器 3) 检查麦克风设备`;
    }
    
    const fullMessage = suggestions ? `${errorMessage}\n\n${suggestions}` : errorMessage;
    
    uiController.showError({
        message: fullMessage,
        type: 'error',
        critical: true
    });
}

/**
 * 停止录音
 */
function stopRecording() {
    // 停止音频采集
    if (audioCapture) {
        audioCapture.stop();
    }
    
    // 使用 WebSocketClient 发送停止录音消息
    if (isConnected && wsClient) {
        wsClient.sendControl('stop_recording');
    }
    
    isRecording = false;
    uiController.updateRecordingState(false);
}

/**
 * 检查浏览器兼容性
 * @returns {Object} { supported: boolean, reason: string, suggestion: string }
 */
function checkBrowserCompatibility() {
    // 检查是否支持 getUserMedia
    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
        return {
            supported: false,
            reason: '您的浏览器不支持麦克风访问功能',
            suggestion: '请使用最新版本的 Chrome、Firefox、Safari 或 Edge 浏览器'
        };
    }
    
    // 检查是否是安全上下文（HTTPS 或 localhost）
    const isSecureContext = window.isSecureContext || 
                           location.protocol === 'https:' || 
                           location.hostname === 'localhost' || 
                           location.hostname === '127.0.0.1';
    
    if (!isSecureContext) {
        return {
            supported: false,
            reason: '麦克风访问需要安全连接（HTTPS）',
            suggestion: '请使用 HTTPS 协议访问本页面，或在 localhost 环境下使用'
        };
    }
    
    // 检查 AudioContext 支持
    const AudioContextClass = window.AudioContext || window.webkitAudioContext;
    if (!AudioContextClass) {
        return {
            supported: false,
            reason: '您的浏览器不支持音频处理功能',
            suggestion: '请更新浏览器到最新版本'
        };
    }
    
    return {
        supported: true,
        reason: '',
        suggestion: ''
    };
}

// 页面加载完成后初始化
document.addEventListener('DOMContentLoaded', () => {
    console.log('页面加载完成，初始化应用');
    
    // 创建 UIController 实例
    uiController = new UIController();
    
    // 检查浏览器兼容性
    const compatibility = checkBrowserCompatibility();
    if (!compatibility.supported) {
        console.error('浏览器兼容性检查失败:', compatibility.reason);
        uiController.showError({
            message: `${compatibility.reason}。${compatibility.suggestion}`,
            type: 'error',
            critical: true
        });
        
        // 禁用开始录音按钮
        const startBtn = document.getElementById('start-btn');
        if (startBtn) {
            startBtn.disabled = true;
            startBtn.title = compatibility.reason;
        }
        
        // 仍然尝试连接 WebSocket（用于显示其他功能）
        initWebSocket();
        return;
    }
    
    // 注册按钮事件处理器
    uiController.registerEventHandlers(
        startRecording,  // 开始录音
        stopRecording,   // 停止录音
        () => uiController.clearResults()  // 清除记录
    );
    
    // 初始化 WebSocket 连接
    initWebSocket();
});
