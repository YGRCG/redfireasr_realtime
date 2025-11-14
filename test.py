import pyaudio
import time
import io
import tempfile
from realtime_fireredasr import RealtimeSpeechRecognizer
# 尝试导入pydub进行音频格式转换
# 如果没有安装，可以通过 pip install pydub 安装
try:
    from pydub import AudioSegment
except ImportError:
    print("警告: 未安装pydub库，M4A文件可能无法正常处理。请运行 'pip install pydub' 安装")
    AudioSegment = None


def open_stream(filename=None):
    stream = None
    if filename is None:
        p = pyaudio.PyAudio()
        stream = p.open(format=pyaudio.paInt16,
                        channels=1,
                        rate=16000,
                        input=True,
                        frames_per_buffer=1600)
    else:
        # 检查文件扩展名
        if filename.lower().endswith('.m4a') and AudioSegment is not None:
            print(f"正在将M4A文件 {filename} 转换为WAV格式...")
            # 创建临时缓冲区存储转换后的WAV数据
            wav_buffer = io.BytesIO()
            # 加载M4A文件并转换为WAV格式
            audio = AudioSegment.from_file(filename, format="m4a")
            # 确保采样率为16000Hz，单声道
            audio = audio.set_frame_rate(16000).set_channels(1)
            # 导出为WAV格式到内存缓冲区
            audio.export(wav_buffer, format="wav")
            # 重置缓冲区指针到开头
            wav_buffer.seek(0)
            stream = wav_buffer
            print(f"M4A文件转换完成")
        else:
            # 非M4A文件或没有pydub库，直接打开
            stream = open(filename, "rb")
    return stream


# read wav from file
# filename = "examples/wav/BAC009S0764W0121.wav"
filename = "examples/wav/TEST_MEETING_T0000000001_S00000.wav"
# filename = "examples/3.m4a"

# capture wav from microphone
# filename = None

# create realtime speech recognizer instance
asr = RealtimeSpeechRecognizer(
    model_dir="pretrained_models",  # models' dir
    use_gpu=True,  # use gpu or not
    sample_rate=16000,  # audio sample rate
    silence_duration_s=0.4,  # silence duration for VAD cutting
    transcribe_interval=1.0,  # how many seconds to transcribe once
)

# recognization loop
stream = open_stream(filename)
total_inference_time = 0
frame_count = 0
while True:
    data = stream.read(1600)
    if data == b"":
        print(">>>wave EOF")
        break
    
    # 计算单帧推理时间
    start_time = time.time()
    results = asr.recognize(data)
    inference_time = time.time() - start_time
    
    # 累计统计信息
    total_inference_time += inference_time
    frame_count += 1
    
    if len(results) > 0:
        print(f"识别结果: {results}")
        print(f"本帧推理时间: {inference_time*1000:.2f} ms")

# 输出总体统计信息
if frame_count > 0:
    avg_inference_time = total_inference_time / frame_count
    print(f"\n=== 推理性能统计 ===")
    print(f"处理帧数: {frame_count}")
    print(f"总推理时间: {total_inference_time:.4f} 秒")
    print(f"平均推理时间: {avg_inference_time*1000:.2f} ms")
    print(f"帧率: {1/avg_inference_time:.2f} FPS")
