import asyncio
import wave
from datetime import datetime

import numpy as np
import opuslib
import sounddevice as sd
import websockets

HOST, PORT = "0.0.0.0", 8765
# 16000，1，320
# 48000，1，960

SAMPLE_RATE, CHANNELS, FRAME_SIZE = 16000, 1, 320

listeners = set()  # 浏览器监听者集合
pcm_queue = asyncio.Queue()


# 后台写入文件
async def wav_writer(filename: str, queue: asyncio.Queue):
    wf = wave.open(filename, "wb")
    wf.setnchannels(CHANNELS)
    wf.setsampwidth(2)
    wf.setframerate(SAMPLE_RATE)
    try:
        while True:
            frame = await queue.get()
            if frame is None:  # 用 None 作为结束信号
                break
            await asyncio.to_thread(wf.writeframes, frame)
    finally:
        await asyncio.to_thread(wf.close)


async def broadcast_opus(packet: bytes):
    """广播 Opus 数据给所有网页客户端"""
    disconnected = set()
    # 使用 copy() 避免迭代时集合被修改
    for ws in listeners.copy():
        try:
            await ws.send(bytes(packet))
        except Exception:
            disconnected.add(ws)

    # 清理断开的连接
    listeners.difference_update(disconnected)


async def handle_sender(ws):
    client = ws.remote_address
    filename = f"audio/{client[0].replace('.', '-')}_{datetime.now():%Y%m%d_%H%M%S}.wav"
    print(f"🎤 Sender connected: {client}")

    decoder = opuslib.Decoder(SAMPLE_RATE, CHANNELS)
    pcm_queue = asyncio.Queue()  # 每个 sender 单独队列

    # 启动后台写入任务
    writer_task = asyncio.create_task(wav_writer(filename, pcm_queue))

    frames = 0
    try:
        async for packet in ws:
            pcm = decoder.decode(packet, FRAME_SIZE)

            # 放入队列（非阻塞）
            pcm_queue.put_nowait(pcm)

            # 广播 Opus
            await broadcast_opus(packet)

            frames += 1
            if frames % 100 == 0:
                print(f"📊 {frames * FRAME_SIZE / SAMPLE_RATE:.1f}s recorded")

    except websockets.exceptions.ConnectionClosed:
        print(f"👋 Sender disconnected: {client}")
    finally:
        # 发送结束信号，让后台写入关闭
        await pcm_queue.put(None)
        await writer_task
        print(f"✅ Saved {filename} ({frames * FRAME_SIZE / SAMPLE_RATE:.1f}s)")


async def handle_listener(ws):
    """浏览器监听端"""
    listeners.add(ws)
    print(f"🌐 Listener connected: {ws.remote_address} (Total: {len(listeners)})")
    try:
        # 保持连接直到客户端断开
        async for _ in ws:
            pass  # 不处理客户端发来的消息
    except websockets.exceptions.ConnectionClosed:
        pass
    finally:
        listeners.discard(ws)
        print(
            f"❎ Listener disconnected: {ws.remote_address} (Remaining: {len(listeners)})"
        )


async def router(ws):
    """根据 URL path 区分角色"""
    path = ws.request.path
    if path == "/send":
        await handle_sender(ws)
    elif path == "/listen":
        await handle_listener(ws)
    else:
        await ws.close(code=4000, reason="Unknown path")


async def main():
    async with websockets.serve(router, HOST, PORT):
        print(f"✅ Server listening on ws://{HOST}:{PORT}")
        print("   /send   → audio source (Python client)")
        print("   /listen → audio listener (browser)")
        await asyncio.Future()  # run forever


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("👋 Bye!")
