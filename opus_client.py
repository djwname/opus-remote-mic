import asyncio

import opuslib
import sounddevice as sd
import websockets

SERVER_URI = "ws://127.0.0.1:8765/send"
SAMPLE_RATE, CHANNELS, FRAME_SIZE = 16000, 1, 320

encoder = opuslib.Encoder(SAMPLE_RATE, CHANNELS, opuslib.APPLICATION_AUDIO)
queue = asyncio.Queue(maxsize=10)
loop = None


def audio_callback(indata, frames, time, status):
    """音频采集回调"""
    if status:
        print(f"⚠️ {status}")
    try:
        data = encoder.encode(indata.tobytes(), FRAME_SIZE)
        if loop and not loop.is_closed():
            asyncio.run_coroutine_threadsafe(queue.put(data), loop)
    except Exception as e:
        print(f"❌ Encode error: {e}")


async def send_audio():
    """发送音频数据到服务器"""
    global loop
    loop = asyncio.get_running_loop()
    frame_count = 0

    try:
        async with websockets.connect(SERVER_URI) as ws:
            print(f"✅ Connected: {SERVER_URI}")
            with sd.InputStream(
                samplerate=SAMPLE_RATE,
                channels=CHANNELS,
                blocksize=FRAME_SIZE,
                dtype="int16",
                callback=audio_callback,
            ):
                print("🎤 Recording... Press Ctrl+C to stop")
                while True:
                    try:
                        data = await queue.get()
                        await ws.send(data)
                        frame_count += 1
                        if frame_count % 100 == 0:
                            sec = frame_count * FRAME_SIZE / SAMPLE_RATE
                            print(f"📡 Sent {frame_count} frames ({sec:.1f}s)")
                    except asyncio.CancelledError:
                        break  # ⛔️ 安静退出，不打印异常
    except KeyboardInterrupt:
        print("\n🛑 Stopped by user")
    except Exception as e:
        print(f"❌ {e}")
    finally:
        dur = frame_count * FRAME_SIZE / SAMPLE_RATE
        print(f"📊 {frame_count} frames sent ({dur:.1f}s)")
        loop = None


if __name__ == "__main__":
    try:
        asyncio.run(send_audio())
    except KeyboardInterrupt:
        print("\n👋 Goodbye!")
