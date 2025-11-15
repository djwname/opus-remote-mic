#include <Arduino.h>
#include <WiFi.h>
#include <ArduinoWebsockets.h> // 0.5.4
#include <opus.h>
#include <driver/i2s.h>

using namespace websockets;

// === Wi-Fi 配置 ===
#define WIFI_SSID "Homefeel"
#define WIFI_PASS "20202020"

// === WebSocket 服务器 ===
#define WS_URL "ws://192.168.1.2:8765/send"

// === 麦克风 I2S 引脚 ===
#define I2S_BCK 19
#define I2S_WS 9
#define I2S_SD 5

// === Opus/音频参数 ===
#define AUDIO_SAMPLE_RATE 16000 // 改为 16kHz
#define AUDIO_OPUS_FRAME_MS 20 // 20ms 帧 = 320 samples @ 16kHz
#define AUDIO_OPUS_BITRATE 16000 // 16kHz 适合的码率
#define AUDIO_OPUS_COMPLEXITY 5 // 中等复杂度

// === 全局对象 ===
OpusEncoder *opus_encoder_;
WebsocketsClient wsClient;
TaskHandle_t audio_task_;

int16_t *opus_samples_;
int opus_samples_size_;
uint8_t *opus_bits_;
int opus_bits_size_ = 4000;

// 32bit 输入缓冲区 (I2S 读取用)
int32_t *i2s_buffer_;
int i2s_buffer_size_;

// === 32bit 转 16bit 转换函数 ===
void convert32to16(int32_t* input32, int16_t* output16, int samples) {
    for (int i = 0; i < samples; i++) {
        // 右移 14 位 (保留高 18 位，相当于除以 16384)
        // 然后限幅到 16bit 范围
        int32_t sample = input32[i] >> 14;
        if (sample > 32767) sample = 32767;
        if (sample < -32768) sample = -32768;
        output16[i] = (int16_t)sample;
    }
}

// === Wi-Fi 连接 ===
void setupWiFi() {
    Serial.print("Connecting to WiFi...");
    WiFi.begin(WIFI_SSID, WIFI_PASS);
    while (WiFi.status() != WL_CONNECTED) {
        delay(500);
        Serial.print(".");
    }
    Serial.println(" connected!");
}

// === I2S 麦克风初始化 ===
void setupI2SMic() {
    i2s_config_t i2s_mic_config = {
        .mode = (i2s_mode_t)(I2S_MODE_MASTER | I2S_MODE_RX),
        .sample_rate = AUDIO_SAMPLE_RATE,
        .bits_per_sample = I2S_BITS_PER_SAMPLE_32BIT,  // 修复: 改为 32bit
        .channel_format = I2S_CHANNEL_FMT_ONLY_LEFT,   // 修复: 改为 LEFT
        .communication_format = I2S_COMM_FORMAT_STAND_I2S,  // 修复: 使用标准格式
        .intr_alloc_flags = ESP_INTR_FLAG_LEVEL1,
        .dma_buf_count = 8,
        .dma_buf_len = 1024,
        .use_apll = false,
        .tx_desc_auto_clear = false,
        .fixed_mclk = 0
    };

    i2s_pin_config_t i2s_mic_pin_config = {
        .bck_io_num = I2S_BCK,
        .ws_io_num  = I2S_WS,
        .data_out_num = I2S_PIN_NO_CHANGE,
        .data_in_num  = I2S_SD
    };

    if (i2s_driver_install(I2S_NUM_0, &i2s_mic_config, 0, NULL) != ESP_OK) {
        Serial.println("Failed to install I2S mic driver");
    }
    if (i2s_set_pin(I2S_NUM_0, &i2s_mic_pin_config) != ESP_OK) {
        Serial.println("Failed to set I2S mic pins");
    }
}

// === Opus 编码器初始化 ===
void setupOpus() {
    int error;
    opus_encoder_ = opus_encoder_create(AUDIO_SAMPLE_RATE, 1, OPUS_APPLICATION_VOIP, &error);
    if (error != OPUS_OK) {
        Serial.printf("Failed to create OPUS encoder, error=%d\n", error);
        while (1) delay(1000);
    }

    opus_encoder_ctl(opus_encoder_, OPUS_SET_BITRATE(AUDIO_OPUS_BITRATE));
    opus_encoder_ctl(opus_encoder_, OPUS_SET_COMPLEXITY(AUDIO_OPUS_COMPLEXITY));
    opus_encoder_ctl(opus_encoder_, OPUS_SET_SIGNAL(OPUS_SIGNAL_VOICE));

    opus_samples_size_ = (int)(AUDIO_SAMPLE_RATE / 1000 * AUDIO_OPUS_FRAME_MS);
    opus_samples_ = (int16_t*)malloc(sizeof(int16_t) * opus_samples_size_);
    opus_bits_ = (uint8_t*)malloc(sizeof(uint8_t) * opus_bits_size_);

    // 分配 32bit I2S 缓冲区
    i2s_buffer_size_ = opus_samples_size_;
    i2s_buffer_ = (int32_t*)malloc(sizeof(int32_t) * i2s_buffer_size_);

    Serial.printf("Opus initialized: %d samples per frame\n", opus_samples_size_);
}

// === WebSocket 连接 ===
void setupWebSocket() {
    if(!wsClient.connect(WS_URL)) {
        Serial.println("WebSocket connection failed");
    } else {
        Serial.println("WebSocket connected!");
    }
}

// === 音频采集 + Opus 编码 + 发送 ===
void audio_task(void *param) {
    size_t bytes_read;
    while(true) {
        // 1. 读取 I2S 麦克风 32bit PCM
        i2s_read(I2S_NUM_0, i2s_buffer_, sizeof(int32_t) * i2s_buffer_size_, &bytes_read, portMAX_DELAY);

        if (bytes_read > 0 && bytes_read % 4 == 0) {
            // 2. 转换 32bit -> 16bit
            int samples = bytes_read / 4;
            convert32to16(i2s_buffer_, opus_samples_, samples);

            // 3. Opus 编码
            int encoded_size = opus_encode(opus_encoder_, opus_samples_, opus_samples_size_, opus_bits_, opus_bits_size_);
            if (encoded_size > 0) {
                // 4. 发送到 WebSocket
                if(wsClient.available()) {
                    wsClient.sendBinary((const char*)opus_bits_, encoded_size);
                }
            } else {
                Serial.printf("Opus encode error: %d\n", encoded_size);
            }
        }

        vTaskDelay(1);
    }
}

// === Arduino setup ===
void setup() {
    Serial.begin(115200);
    while(!Serial);

    setupWiFi();
    setupI2SMic();
    setupOpus();
    setupWebSocket();

    xTaskCreate(audio_task, "audio_task", 32000, NULL, 5, &audio_task_);

    Serial.println("Setup complete, streaming audio...");
}

// === Arduino loop ===
void loop() {
    wsClient.poll(); // WebSocket 必须轮询
    delay(10);
}
