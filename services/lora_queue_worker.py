# File: lora_queue_worker.py

import threading
import queue
import time
import atexit
from models.detection_result import FruitDetection
from services.lora_send_from_detection import send_detection_over_lora

lora_queue = queue.Queue()

class LoRaWorker(threading.Thread):
    def __init__(self):
        super().__init__(daemon=True)
        self._running = True

    def run(self):
        while self._running:
            try:
                detection, image_id = lora_queue.get(timeout=1)
                send_detection_over_lora(detection, image_id)
            except queue.Empty:
                continue
            except Exception as e:
                print(f"[LoRaWorker] Error: {e}")

    def stop(self):
        self._running = False

# Start worker
lora_worker = LoRaWorker()
lora_worker.start()

# Ensure clean exit
@atexit.register
def shutdown_worker():
    lora_worker.stop()
    lora_worker.join(timeout=2)
    print("[LoRaWorker] Shutdown complete.")

def enqueue_detection(detection: FruitDetection, image_id: str):
    lora_queue.put((detection, image_id))
