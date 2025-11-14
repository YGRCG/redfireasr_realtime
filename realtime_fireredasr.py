"""
实时语音识别引擎封装

本模块封装了 FireRedASR 模型，提供实时语音识别功能。

核心功能：
1. 语音活动检测 (VAD)：自动检测语音的开始和结束
2. 实时识别：在说话过程中就开始识别，降低延迟
3. 自动分句：根据静音时长自动分割句子
4. 增量更新：识别过程中持续更新结果

工作原理：
利用 Transformer Decoder 的自回归预测机制，在句子结束前就开始
输入音频数据到模型中，从而实现低延迟的实时识别。

识别流程：
1. 输入音频数据（16位 PCM，16000Hz）
2. VAD 检测语音活动
3. 检测到语音开始时，返回 'begin' 事件
4. 持续输入音频并定期转录，返回 'changed' 事件
5. 检测到语音结束时，返回最终结果 'end' 事件

使用示例：
    recognizer = RealtimeSpeechRecognizer(
        model_dir="pretrained_models",
        use_gpu=False,
        sample_rate=16000,
        silence_duration_s=0.4,
        transcribe_interval=1.0
    )
    
    # 处理音频数据（1600 字节 = 100ms）
    results = recognizer.recognize(audio_bytes)
    
    # 结果格式：
    # [
    #     {'type': 'begin', 'id': 0, 'text': None, 'ts': 0.5, 'latency': 0.0},
    #     {'type': 'changed', 'id': 0, 'text': '你好', 'ts': 1.5, 'latency': 0.1},
    #     {'type': 'end', 'id': 0, 'text': '你好世界', 'ts': 2.0, 'latency': 0.12}
    # ]

作者: FireRedASR Team
版本: 1.0
"""

from speech_detector import SpeechDetector
from fireredasr.models.fireredasr_streaming import FireRedAsrStreaming
import numpy as np
import time


class RealtimeSpeechRecognizer:
    def __init__(
        self,
        model_dir="pretrained_models",
        use_gpu=False,
        sample_rate=16000,
        silence_duration_s=0.4,
        transcribe_interval=1.0,
    ):
        """
        初始化实时语音识别器
        
        Args:
            model_dir (str): 模型文件目录路径，包含以下文件：
                - model.pth.tar: 模型权重
                - dict.txt: 词典文件
                - train_bpe1000.model: BPE 分词模型
                - cmvn.ark/cmvn.txt: CMVN 归一化文件
                - configuration.json: 配置文件
            use_gpu (bool): 是否使用 GPU 加速
                - True: 使用 GPU（需要 CUDA 支持）
                - False: 使用 CPU（默认）
            sample_rate (int): 音频采样率（Hz），必须为 16000
            silence_duration_s (float): VAD 静音时长阈值（秒）
                - 静音超过此时长则认为句子结束
                - 推荐值: 0.3-0.5 秒
            transcribe_interval (float): 转录间隔（秒）
                - 每隔此时长进行一次转录
                - 推荐值: 0.5-1.5 秒
                - 值越小延迟越低，但计算量越大
        
        Raises:
            FileNotFoundError: 模型文件不存在
            RuntimeError: 模型加载失败
        """
        # 初始化 FireRedASR 流式识别模型
        self.model = FireRedAsrStreaming(model_dir,
                                         use_gpu=use_gpu,
                                         sample_rate=sample_rate)
        
        # 初始化语音活动检测器（VAD）
        self.detector = SpeechDetector(model_dir,
                                       framerate=sample_rate,
                                       silence_duration_s=silence_duration_s)
        
        # 保存配置参数
        self.sample_rate = sample_rate
        self.transcribe_interval = transcribe_interval
        
        # 初始化状态变量
        self.sentence_id = 0              # 当前句子 ID
        self.speech_state = False         # 当前是否在说话
        self.sample_count = 0             # 已处理的音频样本数
        self.next_transcribe_time = 0.0   # 下次转录的时间点

    def gen_result(self, t, text=None, latency=0.0):
        """
        生成识别结果对象
        
        Args:
            t (str): 结果类型，可选值：
                - "begin": 检测到语音开始
                - "changed": 识别结果更新
                - "end": 句子识别完成
            text (str, optional): 识别的文本内容
            latency (float): 推理延迟（秒）
        
        Returns:
            dict: 识别结果对象，包含以下字段：
                - type: 结果类型
                - id: 句子 ID
                - text: 识别文本
                - ts: 时间戳（秒）
                - latency: 推理延迟（秒）
        """
        return {
            "type": t,
            "id": self.sentence_id,
            "text": text,
            "ts": self.sample_count/self.sample_rate,
            "latency": latency,
        }

    def transcribe(self):
        """
        执行一次转录
        
        调用模型进行推理，将当前输入的音频转换为文本。
        
        Returns:
            tuple: (text, latency)
                - text (str): 识别的文本
                - latency (float): 推理耗时（秒）
        """
        start_time = time.time()
        text = self.model.transcribe()
        return text, time.time() - start_time

    def recognize(self, audio_bytes):
        """
        识别音频数据
        
        这是主要的识别接口，处理输入的音频数据并返回识别结果。
        
        处理流程：
        1. 将音频字节转换为 numpy 数组
        2. 使用 VAD 检测语音活动
        3. 根据语音状态变化生成相应的事件：
           - 语音开始: 生成 'begin' 事件
           - 语音持续: 定期生成 'changed' 事件
           - 语音结束: 生成 'end' 事件
        
        Args:
            audio_bytes (bytes): 音频数据（16位 PCM 格式）
                - 采样率: 16000 Hz
                - 声道数: 1（单声道）
                - 位深度: 16 bit
                - 推荐大小: 1600 字节（100ms）
        
        Returns:
            list: 识别结果列表，每个元素为一个结果对象
                可能包含 0 到多个结果，取决于语音状态变化
        
        Example:
            >>> recognizer = RealtimeSpeechRecognizer()
            >>> audio_data = b'...'  # 1600 字节音频数据
            >>> results = recognizer.recognize(audio_data)
            >>> print(results)
            [{'type': 'begin', 'id': 0, 'text': None, 'ts': 0.5, 'latency': 0.0}]
        """
        results = []
        
        # 将字节数据转换为 float32 numpy 数组
        wav_np = np.frombuffer(audio_bytes, dtype=np.int16).astype(np.float32)
        
        # 使用 VAD 检测语音活动，逐帧处理
        for frame_np, is_speech in self.detector.detect(wav_np):
            # 如果检测到语音，将音频帧输入到模型
            if is_speech:
                self.model.input(frame_np)
            
            # 语音开始：从静音转为语音
            if is_speech and not self.speech_state:
                results.append(self.gen_result("begin"))
                self.next_transcribe_time = self.transcribe_interval
            
            # 语音结束：从语音转为静音
            elif self.speech_state and not is_speech:
                # 执行最终转录
                text, cost = self.transcribe()
                results.append(self.gen_result("end", text, cost))
                
                # 清理模型状态，准备下一句
                self.model.clear_state()
                self.sentence_id += 1
            
            # 语音持续：定期转录更新结果
            elif self.speech_state:
                # 计算当前时间戳
                cur_ts = self.model.get_input_length() / self.sample_rate
                
                # 如果达到转录间隔，执行转录
                if cur_ts >= self.next_transcribe_time:
                    text, cost = self.transcribe()
                    results.append(self.gen_result("changed", text, cost))
                    
                    # 更新下次转录时间
                    self.next_transcribe_time = cur_ts + self.transcribe_interval
            
            # 更新语音状态
            self.speech_state = is_speech
            
            # 累计处理的样本数
            self.sample_count += len(frame_np)
        
        return results
