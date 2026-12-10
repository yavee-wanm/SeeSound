import tkinter as tk
from tkinter import ttk, messagebox
import cv2
from PIL import Image, ImageTk
import threading
import queue
import time
import os
import sys
import tempfile
import winsound

try:
    import sounddevice as sd
    import soundfile as sf
    import numpy as np
except Exception:
    sd = sf = np = None

try:
    from pythaiasr import asr as thai_asr
except Exception:
    thai_asr = None

# SeeSound: offline-first visual assistant for Windows
# Optional dependencies: ultralytics (YOLO), pytesseract (Tesseract OCR), pythaitts (Thai offline TTS)

try:
    from pythaitts import TTS
except Exception:
    TTS = None

try:
    from ultralytics import YOLO
except Exception:
    YOLO = None

try:
    import pytesseract
except Exception:
    pytesseract = None


APP_DIR = os.path.dirname(os.path.abspath(__file__))
MODEL_PATH = os.path.join(APP_DIR, "models", "yolov8n.pt")
TESSERACT_PATH = r"C:\Program Files\Tesseract-OCR\tesseract.exe"

THAI_LABELS = {
    "person": "คน", "bicycle": "จักรยาน", "car": "รถยนต์", "motorcycle": "รถจักรยานยนต์",
    "bus": "รถโดยสาร", "train": "รถไฟ", "truck": "รถบรรทุก", "traffic light": "สัญญาณไฟจราจร",
    "fire hydrant": "หัวจ่ายน้ำดับเพลิง", "stop sign": "ป้ายหยุด", "bench": "ม้านั่ง",
    "bird": "นก", "cat": "แมว", "dog": "สุนัข", "horse": "ม้า", "sheep": "แกะ",
    "cow": "วัว", "elephant": "ช้าง", "bear": "หมี", "zebra": "ม้าลาย", "giraffe": "ยีราฟ",
    "backpack": "กระเป๋าเป้", "umbrella": "ร่ม", "handbag": "กระเป๋าถือ", "tie": "เนกไท",
    "suitcase": "กระเป๋าเดินทาง", "bottle": "ขวด", "wine glass": "แก้วไวน์", "cup": "ถ้วย",
    "fork": "ส้อม", "knife": "มีด", "spoon": "ช้อน", "bowl": "ชาม", "banana": "กล้วย",
    "apple": "แอปเปิล", "sandwich": "แซนด์วิช", "orange": "ส้ม", "broccoli": "บรอกโคลี",
    "carrot": "แครอต", "hot dog": "ฮอตดอก", "pizza": "พิซซ่า", "donut": "โดนัท",
    "cake": "เค้ก", "chair": "เก้าอี้", "couch": "โซฟา", "potted plant": "กระถางต้นไม้",
    "bed": "เตียง", "dining table": "โต๊ะอาหาร", "toilet": "โถสุขภัณฑ์", "tv": "โทรทัศน์",
    "laptop": "แล็ปท็อป", "mouse": "เมาส์", "remote": "รีโมต", "keyboard": "แป้นพิมพ์",
    "cell phone": "โทรศัพท์มือถือ", "microwave": "ไมโครเวฟ", "oven": "เตาอบ",
    "toaster": "เครื่องปิ้งขนมปัง", "sink": "อ่างล้างจาน", "refrigerator": "ตู้เย็น",
    "book": "หนังสือ", "clock": "นาฬิกา", "vase": "แจกัน", "scissors": "กรรไกร",
    "teddy bear": "ตุ๊กตาหมี", "hair drier": "ไดร์เป่าผม", "toothbrush": "แปรงสีฟัน"
}

class SeeSoundApp:
    def __init__(self, root):
        self.root = root
        self.root.title("SeeSound | ผู้ช่วยการมองเห็น")
        self.root.geometry("1120x760")
        self.root.minsize(960, 680)
        self.root.configure(bg="#F1F8FC")

        self.cap = None
        self.running = False
        self.frame = None
        self.photo = None
        self.model = None
        self.tts_queue = queue.Queue()
        self.tts_engine = None
        self.speech_ready = False
        self.last_message = ""
        self.busy = False
        self.listening = False
        self.listener_thread = None
        self.is_speaking = False
        self.last_speech_end = 0.0
        self.closing = False

        self._setup_style()
        self._build_ui()
        self._init_tts()
        self.root.protocol("WM_DELETE_WINDOW", self.close)

    def _setup_style(self):
        style = ttk.Style()
        try:
            style.theme_use("clam")
        except Exception:
            pass
        style.configure("Header.TLabel", background="#F1F8FC", foreground="#126B83", font=("Tahoma", 25, "bold"))
        style.configure("Sub.TLabel", background="#F1F8FC", foreground="#587789", font=("Tahoma", 10))

    def _build_ui(self):
        header = tk.Frame(self.root, bg="#F1F8FC")
        header.pack(fill="x", padx=24, pady=(16, 10))
        brand = tk.Frame(header, bg="#F1F8FC")
        brand.pack(side="left", fill="x", expand=True)
        tk.Label(brand, text="SeeSound", bg="#F1F8FC", fg="#126B83", font=("Tahoma", 27, "bold")).pack(anchor="w")
        tk.Label(brand, text="ผู้ช่วยการมองเห็นด้วยกล้องและเสียง", bg="#F1F8FC", fg="#587789", font=("Tahoma", 10)).pack(anchor="w", pady=(1, 0))
        tk.Label(header, text="OFFLINE-FIRST  •  ผู้ช่วยการรับรู้", bg="#E2F3F2", fg="#168575", font=("Tahoma", 9, "bold"), padx=13, pady=8).pack(side="right", pady=(8, 0))

        body = tk.Frame(self.root, bg="#F1F8FC")
        body.pack(fill="both", expand=True, padx=24, pady=(4, 12))

        left = tk.Frame(body, bg="#FFFFFF", highlightthickness=1, highlightbackground="#D8E8EE")
        left.pack(side="left", fill="both", expand=True, padx=(0, 12))
        camera_header = tk.Frame(left, bg="#FFFFFF")
        camera_header.pack(fill="x", padx=16, pady=(13, 8))
        tk.Label(camera_header, text="ภาพจากกล้อง", bg="#FFFFFF", fg="#176B87", font=("Tahoma", 14, "bold")).pack(side="left")
        tk.Label(camera_header, text="LIVE VIEW", bg="#EAF4F8", fg="#527789", font=("Tahoma", 8, "bold"), padx=9, pady=4).pack(side="right")
        self.video_label = tk.Label(left, text="กำลังเตรียมกล้อง...", bg="#EAF4F8", fg="#527789", font=("Tahoma", 15), width=65, height=23, bd=0, highlightthickness=0)
        self.video_label.pack(fill="both", expand=True, padx=14, pady=(0, 14))

        right = tk.Frame(body, bg="#FFFFFF", width=320, highlightthickness=1, highlightbackground="#D8E8EE")
        right.pack(side="right", fill="y")
        right.pack_propagate(False)
        tk.Label(right, text="สถานะการทำงาน", bg="#FFFFFF", fg="#176B87", font=("Tahoma", 14, "bold")).pack(anchor="w", padx=15, pady=(14, 9))
        self.status = tk.Label(right, text="สถานะ: กำลังเตรียมระบบ", bg="#E7F5F1", fg="#167D68", font=("Tahoma", 10, "bold"), wraplength=270, justify="left", padx=12, pady=12, anchor="w")
        self.status.pack(fill="x", padx=12, pady=(0, 8))
        self.listen_label = tk.Label(right, text="ไมโครโฟน: กำลังเตรียม", bg="#EAF4F8", fg="#176B87", font=("Tahoma", 9), padx=10, pady=10, anchor="w")
        self.listen_label.pack(fill="x", padx=12, pady=(0, 14))
        tk.Frame(right, bg="#E5EFF3", height=1).pack(fill="x", padx=12)
        tk.Label(right, text="ผลการวิเคราะห์", bg="#FFFFFF", fg="#176B87", font=("Tahoma", 13, "bold")).pack(anchor="w", padx=15, pady=(13, 7))

        result_wrap = tk.Frame(right, bg="#F5FAFC")
        result_wrap.pack(fill="both", expand=True, padx=12, pady=(0, 12))
        self.result = tk.Text(result_wrap, height=16, wrap="word", font=("Tahoma", 10), bg="#F5FAFC", fg="#294B5A", insertbackground="#176B87", relief="flat", padx=12, pady=12, spacing1=3, spacing3=3, borderwidth=0)
        result_scroll = tk.Scrollbar(result_wrap, orient="vertical", command=self.result.yview)
        self.result.configure(yscrollcommand=result_scroll.set)
        self.result.pack(side="left", fill="both", expand=True)
        result_scroll.pack(side="right", fill="y")
        self.result.insert("1.0", "ยินดีต้อนรับสู่ SeeSound\n\nพูดคำสั่งเพื่อเริ่มใช้งานได้เลย\n\nคำสั่งที่รองรับ\n• ตรวจจับสิ่งของ\n• อ่านข้อความ\n• อธิบายภาพ\n• เปิดกล้อง / ปิดกล้อง\n• ฟังซ้ำ / หยุดเสียง\n• ช่วยเหลือ\n\nหมายเหตุ: ใช้เพื่อช่วยรับรู้ข้อมูล ไม่ใช่อุปกรณ์นำทาง")
        self.result.config(state="disabled")

        controls = tk.Frame(self.root, bg="#F1F8FC")
        controls.pack(fill="x", padx=24, pady=(0, 9))
        buttons = [
            ("เปิดกล้อง", self.start_camera, "#238DA5"),
            ("ปิดกล้อง", self.stop_camera, "#6B9EAA"),
            ("ตรวจจับสิ่งของ", self.detect_objects, "#168A78"),
            ("อ่านข้อความ", self.read_text, "#279C91"),
            ("อธิบายภาพ", self.describe_scene, "#438DB5"),
            ("ฟังซ้ำ", self.repeat_message, "#438DB5"),
            ("หยุดเสียง", self.stop_speech, "#D97757"),
        ]
        for i, (label, command, color) in enumerate(buttons):
            button = tk.Button(controls, text=label, command=command, font=("Tahoma", 10, "bold"), bg=color, fg="#FFFFFF", activebackground="#126B83", activeforeground="#FFFFFF", relief="flat", padx=10, pady=11, cursor="hand2", bd=0, takefocus=True)
            button.grid(row=i // 4, column=i % 4, padx=4, pady=4, sticky="ew")
            button.bind("<Enter>", lambda event, b=button: b.configure(bg="#126B83" if b["bg"] != "#D97757" else "#BC6247"))
            button.bind("<Leave>", lambda event, b=button, c=color: b.configure(bg=c))
        for col in range(4):
            controls.grid_columnconfigure(col, weight=1)

        footer = tk.Label(self.root, text="SeeSound เป็นเครื่องมือช่วยเหลือ ไม่ควรใช้แทนไม้เท้าขาวหรือผู้ช่วยนำทาง", bg="#F1F8FC", fg="#587789", font=("Tahoma", 9))
        footer.pack(pady=(0, 8))

    def _init_tts(self):
        """Start one background worker for Thai speech synthesis and playback."""
        if TTS is None:
            self._set_status("ไม่พบ PyThaiTTS กรุณาติดตั้งด้วย python -m pip install pythaitts")
            return
        self._set_status("กำลังเตรียมระบบเสียงภาษาไทย...")
        threading.Thread(target=self._speech_worker, daemon=True).start()

    def _speech_worker(self):
        try:
            # Paradee is a compact Thai voice model that runs locally.
            self.tts_engine = TTS(pretrained="makham_paradee")
            self.speech_ready = True
            self.root.after(0, self._voice_system_ready)
        except Exception as e:
            self.root.after(0, lambda err=str(e): self._set_status("เตรียมเสียงภาษาไทยไม่สำเร็จ: " + err))
            return

        while True:
            try:
                message = self.tts_queue.get(timeout=0.25)
            except queue.Empty:
                continue

            wav_path = None
            try:
                fd, wav_path = tempfile.mkstemp(prefix="seesound_", suffix=".wav")
                os.close(fd)
                self.tts_engine.tts(message, filename=wav_path)
                self.is_speaking = True
                winsound.PlaySound(wav_path, winsound.SND_FILENAME)
                self.is_speaking = False
                self.last_speech_end = time.monotonic()
            except Exception as e:
                self.is_speaking = False
                self.root.after(0, lambda err=str(e): self._set_status("เล่นเสียงไม่สำเร็จ: " + err))
            finally:
                if wav_path and os.path.exists(wav_path):
                    try:
                        os.remove(wav_path)
                    except OSError:
                        pass
                self.tts_queue.task_done()

    def _voice_system_ready(self):
        self._set_status("ระบบเสียงพร้อม กำลังเตรียมไมโครโฟน")
        self.speak("ยินดีต้อนรับสู่ SeeSound ระบบพร้อมใช้งาน สามารถพูดคำสั่งได้เลยค่ะ")
        self.start_camera(silent=True)
        self.root.after(6000, self.start_listening)

    def start_listening(self):
        if self.listening:
            return
        if thai_asr is None or sd is None or sf is None or np is None:
            self.listen_label.config(text="ไมโครโฟน: ยังไม่ได้ติดตั้งระบบรับเสียง")
            self._set_status("ติดตั้งระบบรับคำสั่งเสียงก่อนใช้งาน")
            self.speak("ระบบรับคำสั่งเสียงยังไม่พร้อม กรุณาติดตั้งส่วนเสริมก่อนค่ะ")
            return
        self.listening = True
        self.listen_label.config(text="ไมโครโฟน: กำลังฟังคำสั่งอัตโนมัติ")
        self.listener_thread = threading.Thread(target=self._listen_worker, daemon=True)
        self.listener_thread.start()

    def _listen_worker(self):
        self.root.after(0, lambda: self._set_status("กำลังเตรียมระบบรู้จำเสียงภาษาไทย"))
        while self.listening and not self.closing:
            wav_path = None
            try:
                if self.is_speaking:
                    time.sleep(0.25)
                    continue
                # Read short microphone windows. Recognition runs locally after the first model download.
                audio = sd.rec(int(4.0 * 16000), samplerate=16000, channels=1, dtype="int16")
                sd.wait()
                if not self.listening or self.closing:
                    break
                if self.is_speaking or time.monotonic() - self.last_speech_end < 1.2:
                    continue
                level = float(np.sqrt(np.mean(audio.astype(np.float32) ** 2)))
                if level < 220:
                    continue
                fd, wav_path = tempfile.mkstemp(prefix="seesound_mic_", suffix=".wav")
                os.close(fd)
                sf.write(wav_path, audio, 16000, subtype="PCM_16")
                recognized = thai_asr(wav_path, device="cpu")
                if isinstance(recognized, dict):
                    recognized = recognized.get("text", "")
                recognized = str(recognized or "").strip()
                if recognized and self.listening and not self.is_speaking:
                    self.root.after(0, lambda phrase=recognized: self._handle_voice_command(phrase))
            except Exception as e:
                self.root.after(0, lambda err=str(e): self._voice_error(err))
                time.sleep(2)
            finally:
                if wav_path and os.path.exists(wav_path):
                    try:
                        os.remove(wav_path)
                    except OSError:
                        pass

    def _voice_error(self, error):
        self._set_status("ระบบรับเสียงมีปัญหา: " + error[:100])
        self.listen_label.config(text="ไมโครโฟน: ตรวจสอบอุปกรณ์เสียง")

    def _handle_voice_command(self, phrase):
        if self.closing:
            return
        command = phrase.replace(" ", "").replace("ค่ะ", "").replace("ครับ", "")
        self._set_status("ได้ยินคำสั่ง: " + phrase)

        if any(x in command for x in ("ตรวจจับสิ่งของ", "ตรวจจับวัตถุ", "ดูสิ่งของ")):
            self.speak("กำลังตรวจจับสิ่งของค่ะ")
            self.detect_objects()
        elif any(x in command for x in ("อ่านข้อความ", "อ่านตัวหนังสือ", "อ่านหนังสือ")):
            self.speak("กำลังอ่านข้อความค่ะ")
            self.read_text()
        elif any(x in command for x in ("อธิบายภาพ", "บอกสิ่งที่เห็น", "ดูภาพ")):
            self.speak("กำลังอธิบายภาพค่ะ")
            self.describe_scene()
        elif any(x in command for x in ("เปิดกล้อง", "เริ่มกล้อง")):
            self.start_camera(silent=True)
            self.speak("เปิดกล้องแล้วค่ะ")
        elif any(x in command for x in ("ปิดกล้อง", "หยุดกล้อง")):
            self.stop_camera()
            self.speak("ปิดกล้องแล้วค่ะ")
        elif any(x in command for x in ("ฟังอีกครั้ง", "ฟังซ้ำ", "พูดอีกครั้ง")):
            self.repeat_message()
        elif any(x in command for x in ("หยุดเสียง", "หยุดพูด")):
            self.stop_speech()
        elif any(x in command for x in ("ช่วยเหลือ", "คำสั่ง", "วิธีใช้")):
            self.speak("คุณสามารถพูดว่า ตรวจจับสิ่งของ อ่านข้อความ อธิบายภาพ ฟังซ้ำ หยุดเสียง เปิดกล้อง หรือปิดกล้องค่ะ")
        elif any(x in command for x in ("ปิดโปรแกรม", "ออกจากโปรแกรม", "ปิดซีซาวด์")):
            self.speak("กำลังปิดโปรแกรมค่ะ")
            self.root.after(1200, self.close)

    def _set_status(self, text):
        self.status.config(text="สถานะ: " + text)

    def _set_result(self, text):
        self.result.config(state="normal")
        self.result.delete("1.0", "end")
        self.result.insert("1.0", text)
        self.result.config(state="disabled")
        self.last_message = text

    def speak(self, text):
        if text:
            self.tts_queue.put(text)

    def start_camera(self, silent=False):
        if self.running:
            return
        self.cap = cv2.VideoCapture(0, cv2.CAP_DSHOW)
        if not self.cap.isOpened():
            self.cap.release()
            self.cap = cv2.VideoCapture(0)
        if not self.cap.isOpened():
            self._set_status("ไม่สามารถเปิดกล้องได้ กรุณาตรวจสอบการเชื่อมต่อ")
            if not silent:
                messagebox.showerror("เปิดกล้องไม่ได้", "ไม่พบกล้องหรือกล้องกำลังถูกใช้งานโดยโปรแกรมอื่น")
            else:
                self.speak("ไม่สามารถเปิดกล้องได้ กรุณาตรวจสอบการเชื่อมต่อค่ะ")
            return
        self.running = True
        self._set_status("เปิดกล้องแล้ว")
        self._update_camera()

    def _update_camera(self):
        if not self.running or self.cap is None:
            return
        ok, frame = self.cap.read()
        if ok:
            self.frame = frame.copy()
            display = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            h, w = display.shape[:2]
            max_w, max_h = 720, 500
            scale = min(max_w / w, max_h / h)
            display = cv2.resize(display, (int(w * scale), int(h * scale)))
            image = Image.fromarray(display)
            self.photo = ImageTk.PhotoImage(image=image)
            self.video_label.config(image=self.photo, text="")
        self.root.after(30, self._update_camera)

    def stop_camera(self):
        self.running = False
        if self.cap is not None:
            self.cap.release()
            self.cap = None
        self.video_label.config(image="", text="ปิดกล้องแล้ว\nพูดว่า เปิดกล้อง เพื่อเริ่มใหม่", bg="#EAF4F8", fg="#527789")
        self.photo = None
        self._set_status("ปิดกล้องแล้ว")

    def _get_frame(self):
        if self.frame is None:
            messagebox.showwarning("ยังไม่มีกล้อง", "กรุณาเปิดกล้องก่อน")
            return None
        return self.frame.copy()

    def _load_model(self):
        if YOLO is None:
            messagebox.showerror("ยังไม่ได้ติดตั้ง YOLO", "กรุณาติดตั้ง dependencies ด้วยไฟล์ install.bat")
            return None
        if not os.path.exists(MODEL_PATH):
            messagebox.showerror("ไม่พบโมเดล", "กรุณาดาวน์โหลดไฟล์ yolov8n.pt แล้ววางไว้ในโฟลเดอร์ models\nดูขั้นตอนใน README_TH.txt")
            return None
        if self.model is None:
            self.model = YOLO(MODEL_PATH)
        return self.model

    def detect_objects(self):
        frame = self._get_frame()
        if frame is None or self.busy:
            return
        model = self._load_model()
        if model is None:
            return
        self.busy = True
        self._set_status("กำลังตรวจจับสิ่งของ...")
        threading.Thread(target=self._detect_worker, args=(frame, model), daemon=True).start()

    def _detect_worker(self, frame, model):
        try:
            results = model(frame, verbose=False)
            found = []
            annotated = frame.copy()
            h, w = frame.shape[:2]
            for box in results[0].boxes:
                cls_id = int(box.cls[0])
                conf = float(box.conf[0])
                if conf < 0.35:
                    continue
                label = model.names.get(cls_id, str(cls_id))
                thai = THAI_LABELS.get(label, label)
                x1, y1, x2, y2 = map(int, box.xyxy[0].tolist())
                cx = (x1 + x2) / 2
                direction = "ด้านซ้าย" if cx < w * 0.38 else ("ด้านขวา" if cx > w * 0.62 else "ด้านหน้า")
                found.append((thai, direction, conf))
                cv2.rectangle(annotated, (x1, y1), (x2, y2), (40, 220, 120), 2)
                cv2.putText(annotated, f"{label} {conf:.0%}", (x1, max(25, y1-8)),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.6, (40, 220, 120), 2)
            self.root.after(0, lambda: self._show_detection(found, annotated))
        except Exception as e:
            self.root.after(0, lambda: self._finish_error("ตรวจจับไม่สำเร็จ: " + str(e)))
        finally:
            self.busy = False

    def _show_detection(self, found, annotated):
        if found:
            # Keep concise, mention each distinct item once.
            unique = []
            for item in found:
                key = (item[0], item[1])
                if key not in unique:
                    unique.append(key)
            lines = [f"พบ{obj}อยู่{direction}" for obj, direction in unique[:12]]
            text = "ตรวจพบสิ่งของดังนี้\n" + "\n".join("• " + x for x in lines)
            spoken = "ตรวจพบ " + " และ ".join(lines[:6])
        else:
            text = "ยังไม่พบสิ่งของที่ระบบรู้จำได้ชัดเจน ลองขยับกล้องหรือเพิ่มแสงสว่าง"
            spoken = text
        self._set_result(text)
        self._set_status("ตรวจจับเสร็จแล้ว")
        self.speak(spoken)
        # show annotated still image
        rgb = cv2.cvtColor(annotated, cv2.COLOR_BGR2RGB)
        h, w = rgb.shape[:2]
        scale = min(720/w, 500/h)
        rgb = cv2.resize(rgb, (int(w*scale), int(h*scale)))
        self.photo = ImageTk.PhotoImage(Image.fromarray(rgb))
        self.video_label.config(image=self.photo)

    def read_text(self):
        frame = self._get_frame()
        if frame is None:
            return
        if pytesseract is None:
            messagebox.showerror("ยังไม่ได้ติดตั้ง OCR", "กรุณาติดตั้ง dependencies ด้วยไฟล์ install.bat และติดตั้ง Tesseract OCR ตาม README_TH.txt")
            return
        if os.path.exists(TESSERACT_PATH):
            pytesseract.pytesseract.tesseract_cmd = TESSERACT_PATH
        self._set_status("กำลังอ่านข้อความ...")
        threading.Thread(target=self._ocr_worker, args=(frame,), daemon=True).start()

    def _ocr_worker(self, frame):
        try:
            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            gray = cv2.resize(gray, None, fx=1.5, fy=1.5, interpolation=cv2.INTER_CUBIC)
            text = pytesseract.image_to_string(gray, lang="tha+eng")
            text = " ".join(text.split())
            if not text:
                text = "ไม่พบข้อความที่อ่านได้ กรุณาจัดภาพให้ตรงและมีแสงเพียงพอ"
            self.root.after(0, lambda: self._show_ocr(text))
        except Exception as e:
            self.root.after(0, lambda: self._finish_error("อ่านข้อความไม่สำเร็จ: " + str(e) +
                "\nตรวจสอบว่าได้ติดตั้ง Tesseract และภาษาไทยแล้ว"))
    def _show_ocr(self, text):
        self._set_result("ผลการอ่านข้อความ\n\n" + text)
        self._set_status("อ่านข้อความเสร็จแล้ว")
        self.speak(text)

    def describe_scene(self):
        frame = self._get_frame()
        if frame is None or self.busy:
            return
        model = self._load_model()
        if model is None:
            return
        self.busy = True
        self._set_status("กำลังอธิบายภาพ...")
        threading.Thread(target=self._scene_worker, args=(frame, model), daemon=True).start()

    def _scene_worker(self, frame, model):
        """Describe detected objects using counts, image positions and simple spatial relations."""
        try:
            results = model(frame, verbose=False)
            height, width = frame.shape[:2]
            objects = []
            counts = {}

            for box in results[0].boxes:
                conf = float(box.conf[0])
                if conf < 0.35:
                    continue

                label = model.names.get(int(box.cls[0]), "สิ่งของ")
                thai = THAI_LABELS.get(label, label)
                x1, y1, x2, y2 = map(float, box.xyxy[0].tolist())
                cx = (x1 + x2) / 2
                cy = (y1 + y2) / 2

                # These describe locations in the camera image, not real-world distance.
                if cx < width / 3:
                    horizontal = "ซ้าย"
                elif cx > width * 2 / 3:
                    horizontal = "ขวา"
                else:
                    horizontal = "กลาง"

                if cy < height / 3:
                    vertical = "ด้านบน"
                elif cy > height * 2 / 3:
                    vertical = "ด้านล่าง"
                else:
                    vertical = "บริเวณกึ่งกลาง"

                if vertical == "บริเวณกึ่งกลาง":
                    position = f"บริเวณ{horizontal}ของภาพ"
                elif horizontal == "กลาง":
                    position = f"{vertical}ตรงกลางภาพ"
                else:
                    position = f"{vertical}ทาง{horizontal}ของภาพ"

                objects.append({
                    "name": thai, "cx": cx / width, "cy": cy / height,
                    "position": position
                })
                counts[thai] = counts.get(thai, 0) + 1

            if not objects:
                spoken = "ยังไม่พบวัตถุที่ระบบรู้จำได้ชัดเจนในภาพ ลองขยับกล้องหรือเพิ่มแสงสว่างค่ะ"
            else:
                count_parts = [f"{name} {count} {('ชิ้น' if name not in ('คน', 'นก', 'แมว', 'สุนัข') else 'คน')}"
                               for name, count in counts.items()]
                position_parts = [
                    f"{obj['name']} อยู่{obj['position']}"
                    for obj in objects[:8]
                ]

                # Describe only simple left/right or above/below relations between
                # nearby, different detected classes. Do not infer actions or contact.
                relations = []
                used_pairs = set()
                for i, first in enumerate(objects):
                    nearest = None
                    nearest_distance = 0.45
                    for j, second in enumerate(objects):
                        if i == j or first["name"] == second["name"]:
                            continue
                        pair = tuple(sorted((i, j)))
                        if pair in used_pairs:
                            continue
                        dx = second["cx"] - first["cx"]
                        dy = second["cy"] - first["cy"]
                        distance = (dx * dx + dy * dy) ** 0.5
                        if distance < nearest_distance:
                            nearest = (j, dx, dy, distance)
                            nearest_distance = distance
                    if nearest:
                        j, dx, dy, _ = nearest
                        second = objects[j]
                        if abs(dx) >= abs(dy):
                            relation = (f"{first['name']} ปรากฏอยู่ทาง"
                                        f"{'ซ้าย' if dx > 0 else 'ขวา'}ของ{second['name']}")
                        else:
                            relation = (f"{first['name']} ปรากฏอยู่"
                                        f"{'เหนือ' if dy > 0 else 'ใต้'}{second['name']}ในภาพ")
                        relations.append(relation)
                        used_pairs.add(tuple(sorted((i, j))))

                spoken = "จากภาพ พบ " + " และ ".join(count_parts[:8]) + "ค่ะ "
                spoken += "ตำแหน่งที่พบ ได้แก่ " + " และ ".join(position_parts) + "ค่ะ"
                if relations:
                    spoken += " นอกจากนี้ " + " และ ".join(relations[:3]) + "ค่ะ"

            self.root.after(0, lambda: self._show_scene(spoken))
        except Exception as e:
            self.root.after(0, lambda: self._finish_error("อธิบายภาพไม่สำเร็จ: " + str(e)))
        finally:
            self.busy = False

    def _show_scene(self, text):
        self._set_result("คำอธิบายภาพ\n\n" + text)
        self._set_status("อธิบายภาพเสร็จแล้ว")
        self.speak(text)

    def _finish_error(self, text):
        self._set_status("เกิดข้อผิดพลาด")
        self._set_result(text)
        messagebox.showerror("เกิดข้อผิดพลาด", text)

    def repeat_message(self):
        if self.last_message:
            self.speak(self.last_message)
        else:
            self.speak("ยังไม่มีผลลัพธ์ให้ฟัง")

    def stop_speech(self):
        # Stop current WAV playback and clear messages waiting in the queue.
        try:
            winsound.PlaySound(None, winsound.SND_PURGE)
        except Exception:
            pass
        with self.tts_queue.mutex:
            self.tts_queue.queue.clear()
        self.is_speaking = False
        self._set_status("หยุดเสียงแล้ว")

    def close(self):
        self.closing = True
        self.listening = False
        self.stop_camera()
        self.stop_speech()
        self.root.destroy()


if __name__ == "__main__":
    root = tk.Tk()
    app = SeeSoundApp(root)
    root.mainloop()
