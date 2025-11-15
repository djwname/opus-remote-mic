# opus-remote-mic

A remote microphone project based on **Opus encoding**, providing a complete example of real‑time audio receiving, decoding, storing, and web playback. The project includes a **Python client** and an **ESP32 client**, both ready to run.

---

## ✨ Overview

* **Server**

  * Receives real‑time **raw Opus stream** from clients
  * Decodes incoming audio into **PCM**
  * Saves decoded audio to local `.pcm` files
  * Offers a WebSocket endpoint for browser‑based real‑time playback

* **Python Client**

  * Provided in `opus_client.py`
  * Captures microphone → Opus encode → Stream to server

* **ESP32 Client**

  * Provided in `arduino.ino`
  * Captures audio, encodes it, and sends it to the server

* **Web Player (static/player.html)**

  * Receives Opus data over WebSocket
  * Decodes and plays audio directly in browser

---

## 📦 Project Structure

```
.
├── main.py                 # Server entry point
├── opus_client.py          # Python client
├── arduino.ino             # ESP32 client code
├── static/
│   └── player.html         # Web real‑time player
└── README.md
```

---

## 🚀 Getting Started

### 1️⃣ Install dependencies

This project uses **uv**, a fast Python package manager:

```
uv pip install -r requirements.txt
```

### 2️⃣ Start the server

```
uv run main.py
```

The server will:

* Listen for incoming Opus audio streams
* Decode and save PCM files
* Provide a WebSocket endpoint for the web player

### 3️⃣ Run the Python client

```
uv run python opus_client.py
```

The Python client captures your microphone and streams audio to the server.

---

## 🔌 ESP32 Client

Upload `arduino.ino` to your ESP32.

* Captures audio → Encodes with Opus → Sends to server
* Suitable for remote audio monitoring, wireless audio link, etc.

---

## 🌐 Web Real‑Time Audio Player

Open:

```
static/player.html
```

Features:

* WebSocket real‑time Opus stream receiving
* Browser‑side Opus decoding and playback

Works on modern browsers without plugins.
