import asyncio

import numpy as np
import opuslib
import sounddevice as sd
import websockets

WS_URL = "ws://192.168.1.2:8765/listen"

SAMPLE_RATE = 48000
CHANNELS = 1  # 如果之前双声道报错，改成 1
FRAME_SIZE = 960

decoder = opuslib.Decoder(SAMPLE_RATE, CHANNELS)


async def play_opus_stream():
    print(f"Connecting to {WS_URL}...")
    async with websockets.connect(WS_URL) as ws:
        print("Connected! Playing Opus stream...")

        with sd.OutputStream(
            samplerate=SAMPLE_RATE,
            channels=CHANNELS,
            dtype="int16",
            blocksize=FRAME_SIZE,
        ) as stream:
            while True:
                try:
                    opus_frame = await ws.recv()
                    if not isinstance(opus_frame, bytes):
                        continue

                    # 解码
                    pcm = decoder.decode(opus_frame, FRAME_SIZE, decode_fec=False)
                    pcm = np.frombuffer(pcm, dtype=np.int16)

                    # 播放
                    stream.write(pcm)

                except websockets.ConnectionClosed:
                    print("Connection closed.")
                    break
                except Exception as e:
                    print("Error:", e)
                    break


asyncio.run(play_opus_stream())
