import time
import numpy as np
import sounddevice as sd

print("\n=== MICROPHONE DEVICE TEST ===")
devices = sd.query_devices()
inputs = [(i, d) for i, d in enumerate(devices) if int(d["max_input_channels"]) > 0]
if not inputs:
    print("Windows ko koi microphone input device nahi mil raha.")
    raise SystemExit(1)

for i, d in inputs:
    print(f'[{i}] {d["name"]} | inputs={d["max_input_channels"]} | rate={d["default_samplerate"]}')

try:
    print("\nDefault input:", sd.default.device[0])
except Exception:
    pass

print("\n8 seconds normal awaaz mein boliye. Numbers bolne par barhne chahiye.")
def callback(indata, frames, timing, status):
    if status:
        print("Stream warning:", status)
    x = indata[:, 0]
    level = float(np.sqrt(np.mean(x * x)))
    peak = float(np.max(np.abs(x)))
    print(f"RMS={level:.6f} | PEAK={peak:.6f}")

# Test each available input at its own default sample rate
for device_id, info in inputs:
    print(f"\nTesting device [{device_id}] {info['name']}")
    try:
        rate = int(round(float(info["default_samplerate"])))
        with sd.InputStream(device=device_id, samplerate=rate, channels=1,
                            dtype="float32", callback=callback):
            time.sleep(8)
    except Exception as exc:
        print("Device error:", type(exc).__name__, exc)
    break

print("\nTest complete. Jis device par bolne se RMS/PEAK barhein uska number MIC_DEVICE mein set karein.")
