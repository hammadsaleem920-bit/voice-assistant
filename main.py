import asyncio

import ctypes

import itertools

import json
import math

import os

import queue

import re

import tempfile

import threading

import time

import tkinter as tk

from collections import deque

from tkinter import font as tkfont



import edge_tts

import numpy as np

import pygame

import sounddevice as sd

from faster_whisper import WhisperModel

from groq import Groq



# ============================ SETTINGS ============================
# API key .env file se load hoti hai (security ke liye)
def _load_env():

    env_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env")

    if os.path.exists(env_path):

        with open(env_path, "r") as f:

            for line in f:

                line = line.strip()

                if line and not line.startswith("#") and "=" in line:

                    k, v = line.split("=", 1)

                    os.environ.setdefault(k.strip(), v.strip())



_load_env()

GROQ_API_KEY = os.environ.get("GROQ_API_KEY", "")



# The previous Llama 4 Scout ID was retired by Groq on 17 July 2026.
GROQ_MODEL = os.environ.get("GROQ_MODEL", "openai/gpt-oss-120b").strip()
GROQ_MODEL_FALLBACKS = ["openai/gpt-oss-20b", "qwen/qwen3.8-27b"]

WHISPER_SIZE = "small"  # tez. Behtar Urdu ke liye "medium"

LANGUAGE_MODE = "auto"  # "auto", "ur" (sirf Urdu), "en" (sirf English)

HISTORY_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "chat_history.json")

MAX_CONTEXT_MESSAGES = 10  # recent conversation context for follow-up questions



VOICE_UR = "ur-PK-UzmaNeural"  # male: ur-PK-AsadNeural

VOICE_EN = "en-US-AriaNeural"



SAMPLE_RATE = 16000  # Whisper target rate
MIC_DEVICE = os.environ.get("MIC_DEVICE", "").strip()  # blank = Windows default

BLOCK_SECONDS = 0.1

SILENCE_SECONDS = 0.9  # thori zyada silence tolerance, taake jumla jaldi cut na ho

MAX_RECORD_SECONDS = 30

MIN_SPEECH_SECONDS = 0.25

PRE_ROLL_BLOCKS = 5



# Beech mein rokna (barge-in)
BARGE_IN_ENABLED = True

BARGE_BLOCKS = 2  # itni der (3 x 0.1s) lagatar bolen to assistant ruk jaye

BARGE_FACTOR = 1.5  # mahol ke shor se kitna zyada

BARGE_ECHO_MULT = 1.4  # speaker ki goonj se kitna zyada (headphones best hain)



MIN_SENTENCE_CHARS = 12  # is se chhota tukra TTS ko nahi bhejte

MAX_TOKENS = 450  # enough room for complete spoken answers

NUM_CTX = 2048

PLAY_VOLUME = 0.6  # kam volume = speaker ki goonj kam = beech mein rokna aasan

SHOW_TIMINGS = True  # console mein har step ka waqt



SYSTEM_PROMPT = (
    "You are JARVIS, a helpful, intelligent, friendly personal AI assistant. "
    "Understand the user's full question and answer it directly and accurately. "
    "If the user writes or speaks Urdu, reply naturally in Urdu script (اردو); "
    "if the user uses English, reply in clear, simple English. "
    "Use the recent conversation to understand follow-up questions and references. "
    "Do not give empty replies, placeholder text, or one-word answers when an explanation is needed. "
    "Normally give a useful answer in 2-4 sentences. If the user asks for details, says explain, "
    "asks for more information, or the topic needs it, give a fuller answer with clear steps or examples. "
    "Keep the answer focused and avoid repeating yourself. "
    "Do not reveal hidden reasoning. Avoid markdown tables, emojis, and decorative symbols; "
    "simple numbered steps are allowed when they make instructions clearer."
)

# ================================================================
HALLUCINATIONS = [

    "thank you for watching", "thanks for watching", "subscribe", "please subscribe",

    "like and subscribe", "subtitles by", "amara.org", "شکریہ دیکھنے کے لیے",

    "دیکھنے کا شکریہ", "سبسکرائب",

]



CLEAR_TARGET = ["history", "ہسٹری", "chat", "چیٹ", "memory", "میموری", "everything", "سب کچھ"]

CLEAR_ACTION = ["delete", "clear", "erase", "remove", "forget", "ڈیلیٹ", "کلیئر", "صاف", "ختم", "مٹا", "بھول"]

EXIT_WORDS = ["goodbye", "good bye", "exit", "quit", "stop assistant", "close assistant",

              "خدا حافظ", "الوداع", "اللہ حافظ", "بند کرو", "بند کر دو", "بند کریں"]



URDU_PROMPT = "یہ اردو اور انگریزی میں گفتگو ہے۔"

URDU_LIKE = ("ur", "hi", "ar", "fa", "pa", "sd")



TMP = tempfile.gettempdir()

quit_event = threading.Event()



# GUI colours
BG = "#0f172a"

HEADER_BG = "#111827"

USER_BG = "#2563eb"

BOT_BG = "#1f2937"

TEXT_FG = "#f1f5f9"

MUTED = "#94a3b8"



STATUS_MAP = {

    "loading":     ("Models load ho rahe hain...", "#94a3b8"),

    "calibrating": ("Mahol ka shor naap raha hoon...", "#94a3b8"),

    "listening":   ("Listening - boliye", "#22c55e"),

    "thinking":    ("Soch raha hoon...", "#f59e0b"),

    "speaking":    ("Bol raha hoon - beech mein bol saktay hain", "#3b82f6"),

}





# ============================ Helpers ============================
def rms(x):

    return float(np.sqrt(np.mean(x ** 2)))





def is_urdu(text):

    return bool(re.search(r"[\u0600-\u06FF]", text))





def clean_for_speech(text):

    text = re.sub(r"[*_\`#>\~]", "", text)

    text = re.sub(r"[\U0001F300-\U0001FAFF\u2600-\u27BF]", "", text)

    return text.strip()





def has_any(text, words):

    t = text.lower()

    return any(w.lower() in t for w in words)





def n_words(text):

    return len(re.findall(r"\w+", text))





def is_clear_command(text):

    return n_words(text) <= 10 and has_any(text, CLEAR_TARGET) and has_any(text, CLEAR_ACTION)





def is_exit_command(text):

    return n_words(text) <= 6 and has_any(text, EXIT_WORDS)





def is_garbage(text):

    t = text.lower().strip()

    if len(t) < 2 or not re.search(r"\w", t):

        return True

    return any(h in t for h in HALLUCINATIONS)





SENT_END = re.compile(r"[.!?۔؟]+\s+|\n+")

FIRST_END = re.compile(r"[.!?۔؟,،]+\s+|\n+")  # pehla tukra jaldi bolne ke liye comma par bhi





def save_tts_with_fallback(text, path, preferred_voice):
    """Edge TTS with short retries and alternate voices; raises only after all fail."""
    candidates = [preferred_voice]
    if is_urdu(text):
        candidates += ["ur-PK-AsadNeural"]
    else:
        candidates += ["en-US-GuyNeural", "en-GB-SoniaNeural"]
    last_error = None
    for voice in dict.fromkeys(candidates):
        for attempt in range(2):
            try:
                if os.path.exists(path):
                    os.remove(path)
                asyncio.run(edge_tts.Communicate(text, voice).save(path))
                if os.path.isfile(path) and os.path.getsize(path) > 100:
                    return voice
                raise RuntimeError("Edge TTS ne audio return nahi ki")
            except Exception as exc:
                last_error = exc
                print(f"[TTS retry] voice={voice}, attempt={attempt + 1}: {type(exc).__name__}: {exc}")
                time.sleep(0.6 * (attempt + 1))
    raise RuntimeError(f"Edge TTS se audio nahi mili. Last error: {last_error}")


def _mci_command(command, result_buffer=None):
    """Windows Multimedia Control Interface command helper."""
    return ctypes.windll.winmm.mciSendStringW(
        command, result_buffer, 0 if result_buffer is None else len(result_buffer), 0
    )


def _mci_error_message(code):
    try:
        buffer = ctypes.create_unicode_buffer(256)
        if ctypes.windll.winmm.mciGetErrorStringW(code, buffer, len(buffer)):
            return buffer.value
    except Exception:
        pass
    return f"Windows audio error {code}"


def play_audio_file(path, stop_event=None, on_started=None):
    """Play generated MP3 reliably on Windows, with pygame as a fallback."""
    stop_event = stop_event or threading.Event()
    errors = []

    if os.name == "nt":
        alias = f"jarvis_{os.getpid()}_{threading.get_ident()}_{int(time.time() * 1000)}"
        opened = False
        try:
            safe_path = os.path.abspath(path).replace('"', '')
            code = _mci_command(f'open "{safe_path}" type mpegvideo alias {alias}')
            if code:
                raise RuntimeError(_mci_error_message(code))
            opened = True
            code = _mci_command(f"setaudio {alias} volume to 700")
            if code:
                print(f"[MCI volume warning] {_mci_error_message(code)}")
            if stop_event.is_set() or quit_event.is_set():
                return
            code = _mci_command(f"play {alias}")
            if code:
                raise RuntimeError(_mci_error_message(code))
            if on_started:
                on_started()
            while not stop_event.is_set() and not quit_event.is_set():
                mode = ctypes.create_unicode_buffer(64)
                code = _mci_command(f"status {alias} mode", mode)
                if code:
                    raise RuntimeError(_mci_error_message(code))
                if mode.value.lower() != "playing":
                    break
                time.sleep(0.04)
            if stop_event.is_set() or quit_event.is_set():
                _mci_command(f"stop {alias}")
            return
        except Exception as exc:
            errors.append(f"Windows audio: {exc}")
            print(f"[MCI playback fallback] {type(exc).__name__}: {exc}")
        finally:
            if opened:
                _mci_command(f"stop {alias}")
                _mci_command(f"close {alias}")

    try:
        if stop_event.is_set() or quit_event.is_set():
            return
        if not pygame.mixer.get_init():
            pygame.mixer.init(frequency=24000, size=-16, channels=2, buffer=1024)
        pygame.mixer.music.stop()
        pygame.mixer.music.load(path)
        pygame.mixer.music.set_volume(PLAY_VOLUME)
        pygame.mixer.music.play()
        if on_started:
            on_started()
        while pygame.mixer.music.get_busy() and not stop_event.is_set() and not quit_event.is_set():
            time.sleep(0.04)
        if stop_event.is_set() or quit_event.is_set():
            pygame.mixer.music.stop()
        return
    except Exception as exc:
        errors.append(f"pygame audio: {exc}")
        raise RuntimeError(" | ".join(errors)) from exc
    finally:
        try:
            pygame.mixer.music.stop()
            pygame.mixer.music.unload()
        except Exception:
            pass


def split_for_tts(text, max_chars=220):
    """Long text ko chhote natural chunks mein divide karein."""
    text = clean_for_speech(text)
    if len(text) <= max_chars:
        return [text] if text else []
    parts = re.split(r"(?<=[.!?؟۔])\\s+|\\n+", text)
    chunks, current = [], ""
    for part in parts:
        part = part.strip()
        if not part:
            continue
        while len(part) > max_chars:
            cut = part.rfind(" ", 0, max_chars)
            if cut < 40:
                cut = max_chars
            piece, part = part[:cut].strip(), part[cut:].strip()
            if current:
                chunks.append(current)
                current = ""
            chunks.append(piece)
        candidate = (current + " " + part).strip()
        if len(candidate) > max_chars and current:
            chunks.append(current)
            current = part
        else:
            current = candidate
    if current:
        chunks.append(current)
    return chunks


# ============================ Microphone ============================
class Mic:
    """Windows microphone capture at its native rate, resampled for Whisper."""

    def __init__(self):
        self.q = queue.Queue()
        devices = sd.query_devices()
        device = None

        if MIC_DEVICE:
            try:
                device = int(MIC_DEVICE)
                info = sd.query_devices(device)
                if int(info["max_input_channels"]) < 1:
                    raise ValueError("Selected device has no input channel")
            except (ValueError, TypeError, IndexError):
                matches = [(i, d) for i, d in enumerate(devices)
                           if int(d["max_input_channels"]) > 0
                           and MIC_DEVICE.lower() in d["name"].lower()]
                if not matches:
                    raise RuntimeError(
                        f"MIC_DEVICE='{MIC_DEVICE}' nahi mila. MIC_TEST.bat chala kar device number dekhein."
                    )
                device = matches[0][0]
        else:
            try:
                default_id = sd.default.device[0]
                if default_id is not None and int(default_id) >= 0:
                    candidate = sd.query_devices(int(default_id))
                    if int(candidate["max_input_channels"]) > 0:
                        device = int(default_id)
            except Exception:
                device = None

            if device is None:
                available = [(i, d) for i, d in enumerate(devices)
                             if int(d["max_input_channels"]) > 0]
                if not available:
                    raise RuntimeError(
                        "Windows mein microphone input nahi mila. Settings > Privacy & security > Microphone mein access ON karein."
                    )
                device = available[0][0]

        info = sd.query_devices(device)
        self.device = device
        self.device_name = info["name"]
        self.native_rate = int(round(float(info["default_samplerate"])))
        self.native_block = max(1, int(self.native_rate * BLOCK_SECONDS))
        print(f"[mic] Using device #{device}: {self.device_name} "
              f"({self.native_rate} Hz -> {SAMPLE_RATE} Hz)")

        self.stream = sd.InputStream(
            device=device,
            samplerate=self.native_rate,
            channels=1,
            dtype="float32",
            blocksize=self.native_block,
            callback=self._cb,
        )

    def _cb(self, indata, frames, t, status):
        if status:
            print(f"[mic warning] {status}")
        audio = indata[:, 0].copy()
        if self.native_rate != SAMPLE_RATE and len(audio) > 1:
            new_len = max(1, int(round(len(audio) * SAMPLE_RATE / self.native_rate)))
            old_x = np.arange(len(audio), dtype=np.float32)
            new_x = np.linspace(0, len(audio) - 1, new_len, dtype=np.float32)
            audio = np.interp(new_x, old_x, audio).astype(np.float32)
        self.q.put(audio)

    def start(self):
        self.stream.start()

    def close(self):
        try:
            self.stream.stop()
            self.stream.close()
        except Exception:
            pass

    def flush(self):
        try:
            while True:
                self.q.get_nowait()
        except queue.Empty:
            pass

    def read(self, timeout=0.3):
        try:
            return self.q.get(timeout=timeout)
        except queue.Empty:
            return None



# ============================ GUI =================
class ChatUI:
    """JARVIS-inspired Tkinter interface. The assistant/backend remains unchanged."""
    def __init__(self, root):
        self.root = root
        self.q = queue.Queue()
        self.ids = itertools.count(1)
        self.msgs = {}
        self.cb = {}
        self.wrap = 420
        self.state = "loading"
        self.phase = 0.0
        self.particles = [(i * 2.399, 0.62 + (i % 5) * 0.075) for i in range(22)]

        root.title("J.A.R.V.I.S. | Personal AI System")
        root.geometry("1240x820")
        root.minsize(900, 650)
        root.configure(bg="#050b14")

        fams = set(tkfont.families(root))
        base = next((f for f in ("Segoe UI", "Bahnschrift", "Arial") if f in fams), "TkDefaultFont")
        self.f_msg = tkfont.Font(family=base, size=11)
        self.f_small = tkfont.Font(family=base, size=9)
        self.f_title = tkfont.Font(family=base, size=17, weight="bold")
        self.f_mono = tkfont.Font(family="Consolas", size=9)

        # Top command bar
        top = tk.Frame(root, bg="#081522", highlightbackground="#12364a", highlightthickness=1)
        top.pack(fill="x", padx=12, pady=(12, 8))
        brand = tk.Frame(top, bg="#081522")
        brand.pack(side="left", padx=18, pady=12)
        tk.Label(brand, text="◈  J.A.R.V.I.S.", bg="#081522", fg="#72eaff",
                 font=self.f_title).pack(anchor="w")
        tk.Label(brand, text="PERSONAL ARTIFICIAL INTELLIGENCE SYSTEM  /  ONLINE INTERFACE",
                 bg="#081522", fg="#527b91", font=self.f_mono).pack(anchor="w", pady=(3, 0))
        controls = tk.Frame(top, bg="#081522")
        controls.pack(side="right", padx=12)
        self._button(controls, "STOP VOICE", lambda: self.cb.get("stop", lambda:None)(), "#693d22").pack(side="left", padx=4)
        self._button(controls, "CLEAR CHAT", lambda: self.cb.get("clear", lambda:None)(), "#17394a").pack(side="left", padx=4)
        self._button(controls, "POWER OFF", lambda: self.cb.get("close", lambda:None)(), "#642d3a").pack(side="left", padx=4)

        # Main two-column workspace
        workspace = tk.Frame(root, bg="#050b14")
        workspace.pack(fill="both", expand=True, padx=12, pady=(0, 12))
        self.hero = tk.Frame(workspace, bg="#07111d", highlightbackground="#12364a", highlightthickness=1)
        self.hero.pack(side="left", fill="both", expand=True, padx=(0, 8))
        self.chat_panel = tk.Frame(workspace, bg="#081522", width=420, highlightbackground="#12364a", highlightthickness=1)
        self.chat_panel.pack(side="right", fill="both")
        self.chat_panel.pack_propagate(False)

        hero_head = tk.Frame(self.hero, bg="#07111d")
        hero_head.pack(fill="x", padx=20, pady=(16, 0))
        tk.Label(hero_head, text="HOLOGRAPHIC CORE", bg="#07111d", fg="#5e91a8",
                 font=self.f_mono).pack(side="left")
        tk.Label(hero_head, text="SYS  //  01", bg="#07111d", fg="#31576b",
                 font=self.f_mono).pack(side="right")

        self.face = tk.Canvas(self.hero, bg="#07111d", highlightthickness=0)
        self.face.pack(fill="both", expand=True, padx=8, pady=2)
        self.face.bind("<Configure>", lambda e: self._draw_face())

        self.status_lbl = tk.Label(self.hero, text="●  INITIALIZING SYSTEM",
                                   bg="#07111d", fg="#6bdff5", font=self.f_title)
        self.status_lbl.pack(pady=(0, 5))
        self.sub_status = tk.Label(self.hero, text="NEURAL INTERFACE STANDBY",
                                   bg="#07111d", fg="#426b7e", font=self.f_mono)
        self.sub_status.pack(pady=(0, 15))

        # Chat panel
        ch = tk.Frame(self.chat_panel, bg="#081522")
        ch.pack(fill="x", padx=16, pady=(17, 10))
        tk.Label(ch, text="LIVE COMMUNICATION", bg="#081522", fg="#7cecff",
                 font=self.f_title).pack(anchor="w")
        tk.Label(ch, text="ENCRYPTED SESSION  •  GROQ INTELLIGENCE CORE",
                 bg="#081522", fg="#527b91", font=self.f_mono).pack(anchor="w", pady=(3, 0))
        self.chat_canvas = tk.Canvas(self.chat_panel, bg="#081522", highlightthickness=0)
        self.scroll = tk.Scrollbar(self.chat_panel, command=self.chat_canvas.yview,
                                   bg="#102738", troughcolor="#081522")
        self.chat_canvas.configure(yscrollcommand=self.scroll.set)
        self.scroll.pack(side="right", fill="y", padx=(0, 5), pady=5)
        self.chat_canvas.pack(side="top", fill="both", expand=True, padx=8)
        self.inner = tk.Frame(self.chat_canvas, bg="#081522")
        self.win = self.chat_canvas.create_window((0, 0), window=self.inner, anchor="nw")
        self.inner.bind("<Configure>", lambda e: self.chat_canvas.configure(
            scrollregion=self.chat_canvas.bbox("all")))
        self.chat_canvas.bind("<Configure>", self._on_resize)
        self.chat_canvas.bind_all("<MouseWheel>",
            lambda e: self.chat_canvas.yview_scroll(int(-e.delta / 120), "units"))

        # Input area
        bottom = tk.Frame(self.chat_panel, bg="#0b1d2b", highlightbackground="#16465b", highlightthickness=1)
        bottom.pack(fill="x", padx=12, pady=12)
        self.chat_entry = tk.Entry(bottom, font=self.f_msg, bg="#102638", fg="#e3faff",
                                   insertbackground="#70eaff", relief="flat")
        self.chat_entry.pack(side="left", fill="x", expand=True, ipady=12, padx=(10, 6), pady=9)
        self.chat_entry.insert(0, "Message JARVIS...")
        self.chat_entry.bind("<FocusIn>", self._chat_placeholder)
        self.chat_entry.bind("<Return>", lambda e: self._send_chat())
        self._button(bottom, "SEND  ➤", self._send_chat, "#087b9b").pack(side="right", padx=8, pady=8)

        footer = tk.Label(root, text="VOICE INPUT ACTIVE  •  GROQ CORE  •  LOCAL CHAT HISTORY",
                          bg="#050b14", fg="#31576b", font=self.f_mono)
        footer.pack(side="bottom", pady=(0, 7))

        root.bind("<space>", lambda e: self.cb.get("stop", lambda:None)() if not isinstance(root.focus_get(), tk.Entry) else None)
        root.protocol("WM_DELETE_WINDOW", lambda: self.cb.get("close", lambda:None)())
        self.status("loading")
        self._poll()
        self._animate()

    def _button(self, parent, text, cmd, color):
        return tk.Button(parent, text=text, command=cmd, bg=color, fg="#e9fbff",
                         activebackground="#12617b", activeforeground="white",
                         relief="flat", bd=0, padx=12, pady=8, cursor="hand2",
                         font=self.f_small)

    def _chat_placeholder(self, _event=None):
        if self.chat_entry.get() == "Message JARVIS...":
            self.chat_entry.delete(0, "end")

    def _send_chat(self):
        text = self.chat_entry.get().strip()
        if not text or text == "Message JARVIS...":
            return
        self.chat_entry.delete(0, "end")
        callback = self.cb.get("chat")
        if callback:
            callback(text)

    def _on_resize(self, e):
        self.chat_canvas.itemconfig(self.win, width=e.width)
        self.wrap = max(180, int(e.width * 0.83))
        for label, _, role in self.msgs.values():
            label.config(wraplength=self.wrap)

    # Thread-safe interface used by the existing assistant workers
    def post(self, *cmd):
        self.q.put(cmd)

    def say(self, role, text):
        mid = next(self.ids)
        self.post("add", mid, role, text)
        return mid

    def append(self, mid, text):
        self.post("append", mid, text)

    def set_text(self, mid, text):
        self.post("set", mid, text)

    def status(self, key):
        self.post("status", key)

    def clear(self):
        self.post("clear")

    def quit(self):
        self.post("quit")

    def _poll(self):
        try:
            while True:
                cmd = self.q.get_nowait()
                getattr(self, "_" + cmd[0])(*cmd[1:])
        except queue.Empty:
            pass
        except tk.TclError:
            return
        self.root.after(35, self._poll)

    def _status(self, key):
        self.state = key if key in ("loading", "calibrating", "listening", "thinking",
                                    "typing", "speaking", "error") else "idle"
        mapping = {
            "loading": ("●  INITIALIZING SYSTEM", "#6bdff5", "CONNECTING TO NEURAL CORE"),
            "calibrating": ("◉  CALIBRATING AUDIO", "#65cde5", "ANALYZING ENVIRONMENT"),
            "listening": ("◉  LISTENING...", "#50e8ff", "VOICE INPUT READY"),
            "thinking": ("◌  THINKING...", "#8c9dff", "PROCESSING REQUEST"),
            "typing": ("◈  GENERATING RESPONSE", "#65dcff", "STREAMING INTELLIGENCE"),
            "speaking": ("◉  JARVIS IS SPEAKING", "#6cf4df", "VOICE OUTPUT ACTIVE"),
            "error": ("▲  SYSTEM WARNING", "#ff657a", "CHECK CONNECTION / AUDIO"),
        }
        title, color, sub = mapping.get(self.state, ("●  SYSTEM IDLE", "#6bdff5", "NEURAL INTERFACE STANDBY"))
        self.status_lbl.config(text=title, fg=color)
        self.sub_status.config(text=sub)

    def _add(self, mid, role, text):
        if role == "sys":
            row = tk.Frame(self.inner, bg="#081522")
            row.pack(fill="x", padx=8, pady=5)
            lbl = tk.Label(row, text="SYSTEM  //  " + text, bg="#102536", fg="#6b9bb0",
                           font=self.f_small, wraplength=self.wrap, justify="left",
                           padx=10, pady=8, anchor="w")
            lbl.pack(fill="x")
        else:
            row = tk.Frame(self.inner, bg="#081522")
            row.pack(fill="x", padx=8, pady=5)
            is_user = role == "user"
            color = "#103e58" if is_user else "#102637"
            accent = "#72dcff" if is_user else "#70f0dc"
            tag = "YOU" if is_user else "JARVIS"
            lbl = tk.Label(row, text=f"{tag}\n{text}", bg=color, fg="#e4f7ff",
                           font=self.f_msg, wraplength=self.wrap, justify="left",
                           padx=12, pady=10, anchor="w", highlightthickness=1,
                           highlightbackground=accent)
            lbl.pack(side="right" if is_user else "left", fill="x", expand=True)
        self.msgs[mid] = [lbl, text, role]
        self._to_bottom()

    def _append(self, mid, chunk):
        if mid in self.msgs:
            item = self.msgs[mid]
            item[1] += chunk
            prefix = "YOU\n" if item[2] == "user" else ("SYSTEM  //  " if item[2] == "sys" else "JARVIS\n")
            item[0].config(text=prefix + item[1])
            self._to_bottom()

    def _set(self, mid, text):
        if mid in self.msgs:
            item = self.msgs[mid]
            item[1] = text
            prefix = "YOU\n" if item[2] == "user" else ("SYSTEM  //  " if item[2] == "sys" else "JARVIS\n")
            item[0].config(text=prefix + text)

    def _clear(self):
        for child in self.inner.winfo_children():
            child.destroy()
        self.msgs.clear()

    def _quit(self):
        self.cb["close"]()

    def _to_bottom(self):
        self.root.after(35, lambda: self.chat_canvas.yview_moveto(1.0))

    def _draw_face(self):
        c = self.face
        if not c.winfo_exists():
            return
        c.delete("all")
        w = max(c.winfo_width(), 300)
        h = max(c.winfo_height(), 300)
        cx, cy = w * 0.5, h * 0.49
        radius = min(w, h) * 0.36
        p = self.phase
        state = self.state
        active = state in ("listening", "thinking", "typing", "speaking")
        glow = "#28dfff" if state != "error" else "#ff526c"
        # subtle HUD grid
        for x in range(18, w, 42):
            c.create_line(x, 0, x, h, fill="#0b1c2a")
        for y in range(12, h, 42):
            c.create_line(0, y, w, y, fill="#0b1c2a")
        # concentric holographic rings
        for k, col in [(1.00, "#16445b"), (.91, "#12617a"), (.80, "#123c52")]:
            r = radius * k
            c.create_oval(cx-r, cy-r, cx+r, cy+r, outline=col, width=1)
        c.create_arc(cx-radius*1.06, cy-radius*1.06, cx+radius*1.06, cy+radius*1.06,
                     start=(p*38)%360, extent=104, style="arc", outline=glow, width=3)
        c.create_arc(cx-radius*1.06, cy-radius*1.06, cx+radius*1.06, cy+radius*1.06,
                     start=(180-p*31)%360, extent=68, style="arc", outline="#287e9a", width=2)
        # orbital particles
        for i, (angle, rr) in enumerate(self.particles):
            a = angle + p * (0.025 if state == "thinking" else 0.009)
            x = cx + math.cos(a) * radius * rr
            y = cy + math.sin(a) * radius * rr
            size = 2.0 + (i % 3)
            c.create_oval(x-size, y-size, x+size, y+size, fill=glow if active else "#24718b", outline="")
        # face silhouette / hologram
        fw, fh = radius*.82, radius*1.08
        bob = math.sin(p*.8) * 3
        top, bottom = cy-fh*.83+bob, cy+fh*.91+bob
        outline = "#42c9e9" if state != "error" else "#ff526c"
        c.create_oval(cx-fw*.70, top, cx+fw*.70, bottom, fill="#0b2030",
                      outline=outline, width=2)
        # temples and jaw details
        c.create_arc(cx-fw*.72, cy-fh*.25+bob, cx+fw*.72, cy+fh*.95+bob,
                     start=200, extent=140, style="arc", outline="#2a819e", width=2)
        c.create_line(cx-fw*.68, cy+fh*.25, cx-fw*.48, cy+fh*.62, fill="#27738d", width=2)
        c.create_line(cx+fw*.68, cy+fh*.25, cx+fw*.48, cy+fh*.62, fill="#27738d", width=2)
        # forehead interface marks
        c.create_line(cx-18, top+18, cx+18, top+18, fill="#4bdcf6", width=2)
        c.create_text(cx, top+34, text="A I", fill="#4b9db6", font=("Consolas", 8))
        # eyes blink naturally; active states brighten
        blink = 0.12 if int(p*0.08)%47 == 0 and p%47 < 1.5 else 1.0
        eye_y = cy-fh*.12+bob
        eye_dx = fw*.34
        for ex in (cx-eye_dx, cx+eye_dx):
            ew, eh = fw*.22, max(2, fh*.105*blink)
            c.create_oval(ex-ew, eye_y-eh, ex+ew, eye_y+eh,
                          fill="#0a4058", outline="#39cbed", width=2)
            c.create_oval(ex-ew*.48, eye_y-eh*.52, ex+ew*.48, eye_y+eh*.52,
                          fill="#56eaff" if active else "#2a9fbd", outline="")
            c.create_oval(ex-3, eye_y-3, ex+3, eye_y+3, fill="#e6ffff", outline="")
            c.create_line(ex-ew*.8, eye_y-eh*1.8, ex+ew*.8, eye_y-eh*1.8,
                          fill="#2b718b", width=2)
        # nose bridge and mouth: animated only during actual generated/speech state
        c.create_line(cx, eye_y+8, cx-7, cy+fh*.34+bob, fill="#287b98", width=2)
        c.create_line(cx-7, cy+fh*.34+bob, cx+7, cy+fh*.37+bob, fill="#287b98", width=2)
        mouth_y = cy+fh*.57+bob
        mouth_w = fw*.30
        mouth_open = (abs(math.sin(p*.75))*12+3) if state in ("typing", "speaking") else (3 if state=="thinking" else 2)
        c.create_arc(cx-mouth_w, mouth_y-mouth_open, cx+mouth_w, mouth_y+mouth_open+8,
                     start=190, extent=160, style="arc", outline="#63eaff", width=3)
        if state in ("typing", "speaking"):
            c.create_oval(cx-mouth_w*.30, mouth_y, cx+mouth_w*.30, mouth_y+mouth_open,
                          fill="#164e65", outline="")
        # listening sound rings / speaking waveform
        if state == "listening":
            for j in range(3):
                r = radius*(1.12+j*.09) + math.sin(p*.22+j)*3
                c.create_arc(cx-r, cy-r, cx+r, cy+r, start=(p*7+j*65)%360,
                             extent=72, style="arc", outline="#39dffb", width=2)
        if state == "speaking":
            base_y = min(h-22, cy+radius*1.22)
            for i in range(37):
                x = cx-111+i*6.2
                amp = 4 + abs(math.sin(p*.45+i*.72))*18
                c.create_line(x, base_y-amp, x, base_y+amp, fill="#42dfe8", width=2)
        elif state == "thinking":
            for j in range(8):
                a = p*.09+j*math.pi/4
                x, y = cx+math.cos(a)*radius*1.22, cy+math.sin(a)*radius*1.22
                c.create_oval(x-3, y-3, x+3, y+3, fill="#8c9dff", outline="")
        # tiny labels
        c.create_text(cx, h-18, text="NEURAL AVATAR  •  LIVE STATE SYNCHRONIZATION",
                      fill="#315d72", font=("Consolas", 8))

    def _animate(self):
        self.phase += 1
        try:
            self._draw_face()
            self.root.after(45, self._animate)
        except tk.TclError:
            pass







# ============================ Assistant ============================
class Assistant:

    def __init__(self, ui):

        self.ui = ui

        self.lock = threading.RLock()

        self.history = self._load_history()

        self.mic = None

        self.stt = None

        self.current_stop = threading.Event()

        self.turn_id = 0

        self._closing = False

        # Keep TTS playback from overlapping between typed and spoken turns.
        self.tts_lock = threading.Lock()
        self.tts_stop = threading.Event()
        # One lightweight countdown timer; no personal-memory feature is used.
        self.timer_event = threading.Event()
        self.timer_deadline = None
        self.timer_task = None
        self.timer_lock = threading.Lock()



    # ---------- simple local commands: timer, clock and date ----------
    def handle_simple_command(self, text):
        raw = text.strip()
        low = raw.lower()

        if any(phrase in low for phrase in (
            "cancel timer", "stop timer", "timer cancel", "timer band",
            "timer rok do", "timer hatao"
        )):
            with self.timer_lock:
                active = self.timer_deadline is not None
                self.timer_event.set()
                self.timer_deadline = None
            return "Timer cancel kar diya hai." if active else "Abhi koi timer chalu nahi hai."

        if any(phrase in low for phrase in (
            "timer status", "check timer", "time remaining", "timer kitna",
            "kitna time baqi", "timer status batao"
        )):
            with self.timer_lock:
                deadline = self.timer_deadline
            if deadline is None:
                return "Abhi koi timer chalu nahi hai."
            remaining = max(0, int(deadline - time.time() + 0.999))
            return f"Timer mein {self._format_duration(remaining)} baqi hain."

        timer_match = re.search(
            r"(?:set\s+(?:a\s+)?timer(?:\s+for)?|start\s+(?:a\s+)?timer(?:\s+for)?|timer\s+for|timer\s+in|set\s+timer\s+for|timer)\s*(?:of\s+)?(\d+)\s*(seconds?|secs?|s|minutes?|mins?|m|hours?|hrs?|h)\b",
            low, re.I
        )
        if not timer_match:
            timer_match = re.search(
                r"(\d+)\s*(seconds?|secs?|minutes?|mins?|hours?|hrs?)\s*(?:ka\s+)?timer(?:\s+(?:laga\s+do|set\s+kar\s+do))?",
                low, re.I
            )
        if timer_match:
            amount = int(timer_match.group(1))
            unit = timer_match.group(2).lower()
            factor = 3600 if unit.startswith("h") else 60 if unit.startswith("m") else 1
            seconds = amount * factor
            if seconds < 1 or seconds > 24 * 60 * 60:
                return "Timer 1 second se 24 hours ke darmiyan set karein."
            with self.timer_lock:
                self.timer_event.set()
                self.timer_event = threading.Event()
                event = self.timer_event
                self.timer_deadline = time.time() + seconds
                self.timer_task = threading.Thread(
                    target=self._timer_worker, args=(event, seconds), daemon=True
                )
                self.timer_task.start()
            return f"Timer {self._format_duration(seconds)} ke liye set kar diya hai."

        if any(phrase in low for phrase in ("what time is it", "current time", "time batao", "abhi time", "waqt batao")):
            return "Abhi time " + time.strftime("%I:%M %p") + " hai."
        if any(phrase in low for phrase in ("what is the date", "today's date", "today date", "date batao", "aaj ki date", "aaj tareekh")):
            return "Aaj ki date " + time.strftime("%d %B %Y") + " hai."
        return None

    @staticmethod
    def _format_duration(seconds):
        seconds = max(0, int(seconds))
        hours, remainder = divmod(seconds, 3600)
        minutes, secs = divmod(remainder, 60)
        parts = []
        if hours:
            parts.append(f"{hours} hour" + ("s" if hours != 1 else ""))
        if minutes:
            parts.append(f"{minutes} minute" + ("s" if minutes != 1 else ""))
        if secs or not parts:
            parts.append(f"{secs} second" + ("s" if secs != 1 else ""))
        return " ".join(parts)

    def _timer_worker(self, event, seconds):
        if event.wait(seconds):
            return
        with self.timer_lock:
            if self.timer_event is not event or self._closing:
                return
            self.timer_deadline = None
        message = "Timer complete! Waqt poora ho gaya hai."
        self.ui.say("sys", message)
        threading.Thread(target=self._speak_text_reply, args=(message,), daemon=True).start()

    # ---------- history ----------
    def _load_history(self):

        if os.path.exists(HISTORY_FILE):

            try:

                with open(HISTORY_FILE, "r", encoding="utf-8") as f:

                    return json.load(f)

            except Exception:

                return []

        return []



    def _save_history(self):

        with self.lock:

            with open(HISTORY_FILE, "w", encoding="utf-8") as f:

                json.dump(self.history, f, ensure_ascii=False, indent=2)



    def clear_history(self):

        with self.lock:

            self.history = []

            self._save_history()

        self.ui.clear()

        self.ui.say("sys", "Chat history delete ho gayi.")



    def add_message(self, role, text):

        with self.lock:

            if self.history and self.history[-1]["role"] == role:

                self.history[-1]["content"] += "\n" + text

            else:

                self.history.append({"role": role, "content": text})

            self._save_history()



    # ---------- typed chat ----------
    def send_chat_message(self, text):
        """Answer typed questions through Groq without requiring microphone input."""
        self.ui.say("user", text)
        self.add_message("user", text)
        local_reply = self.handle_simple_command(text)
        if local_reply is not None:
            self.add_message("assistant", local_reply)
            self.ui.say("bot", local_reply)
            threading.Thread(target=self._speak_text_reply, args=(local_reply,), daemon=True).start()
            return
        reply_id = self.ui.say("bot", "Soch raha hoon...")
        self.ui.status("typing")

        def worker():
            try:
                if not GROQ_API_KEY:
                    raise RuntimeError("GROQ_API_KEY nahi mili. Project folder ki .env file check karein.")
                with self.lock:
                    context = list(self.history[-MAX_CONTEXT_MESSAGES:])
                client = Groq(api_key=GROQ_API_KEY, timeout=30.0, max_retries=1)
                models = [GROQ_MODEL] + [m for m in GROQ_MODEL_FALLBACKS if m != GROQ_MODEL]
                last_error = None
                answer = None
                for model in models:
                    try:
                        result = client.chat.completions.create(
                            model=model,
                            messages=[{"role": "system", "content": SYSTEM_PROMPT}, *context],
                            max_tokens=500,
                            temperature=0.5,
                        )
                        answer = (result.choices[0].message.content or "").strip()
                        if not answer:
                            answer = "Maazrat, mujhe jawab nahi mila. Dobara koshish karein."
                        break
                    except Exception as exc:
                        last_error = exc
                        msg = str(exc).lower()
                        if not any(term in msg for term in ("model", "not found", "decommission", "unsupported")):
                            raise
                if answer is None:
                    raise RuntimeError(f"Koi configured Groq model kaam nahi kar raha: {last_error}")
                self.add_message("assistant", answer)
                self.ui.set_text(reply_id, answer)
                # Typed-chat answers should also be spoken, not only displayed.
                threading.Thread(target=self._speak_text_reply, args=(answer,), daemon=True).start()
            except Exception as exc:
                self.ui.set_text(reply_id, f"Error: {exc}")
                self.ui.status("error")

        threading.Thread(target=worker, daemon=True).start()

    def _speak_text_reply(self, text):
        """Speak a typed-chat answer with clear diagnostics and safe cleanup."""
        text = clean_for_speech(text)
        if not text or self._closing or quit_event.is_set():
            return
        path = None
        self.ui.status("thinking")
        try:
            with self.tts_lock:
                self.tts_stop.clear()
                for index, chunk in enumerate(split_for_tts(text)):
                    if self._closing or quit_event.is_set() or self.tts_stop.is_set():
                        return
                    path = os.path.join(TMP, f"va_chat_{os.getpid()}_{int(time.time() * 1000)}_{index}.mp3")
                    try:
                        voice = VOICE_UR if is_urdu(chunk) else VOICE_EN
                        used_voice = save_tts_with_fallback(chunk, path, voice)
                        print(f"[TTS] typed reply chunk {index} using {used_voice}")
                        play_audio_file(path, self.tts_stop, on_started=lambda: self.ui.status("speaking"))
                    finally:
                        try:
                            if os.path.exists(path):
                                os.remove(path)
                        except OSError:
                            pass
        except Exception as exc:
            print(f"[TTS playback error] {type(exc).__name__}: {exc}")
            self.ui.say("sys", f"Jawab text mein aa gaya, lekin voice generate/play nahi hui: {exc}. Internet, speaker aur Windows output device check karein.")
        finally:
            try:
                if os.path.exists(path):
                    os.remove(path)
            except OSError:
                pass
            if not self._closing and not quit_event.is_set():
                self.ui.status("listening")

    # ---------- GUI buttons ----------
    def stop_speaking(self):

        self.current_stop.set()
        self.tts_stop.set()
        try:
            pygame.mixer.music.stop()
        except Exception:
            pass



    def shutdown(self):

        if self._closing:

            return

        self._closing = True

        quit_event.set()

        self.current_stop.set()

        try:

            pygame.mixer.music.stop()

        except Exception:

            pass

        if self.mic:

            self.mic.close()

        try:

            self.ui.root.destroy()

        except Exception:

            pass



    # ---------- listening ----------
    def calibrate(self):
        self.ui.status("calibrating")
        self.mic.flush()
        levels = []
        deadline = time.time() + 4.0
        print("[mic] 3 seconds khamosh rahen; background noise measure ho raha hai.")
        while len(levels) < 25 and time.time() < deadline and not quit_event.is_set():
            data = self.mic.read(0.25)
            if data is not None and len(data):
                levels.append(rms(data))
        if not levels:
            raise RuntimeError("Microphone stream se koi audio data nahi aa raha. MIC_TEST.bat run karein.")
        ambient = float(np.median(levels))
        threshold = min(max(ambient * 2.2, 0.0008), 0.008)
        print(f"[mic] Ambient RMS={ambient:.6f}; speech threshold={threshold:.6f}")
        print("[mic] Ab normal awaaz mein boliye.")
        return threshold



    def listen(self, threshold, initial=None):

        """Bolne ka intezar, phir khamoshi tak record. initial = barge-in ke frames."""

        pre_roll = deque(maxlen=PRE_ROLL_BLOCKS)

        frames, started, silent = [], False, 0

        if initial:

            frames, started = list(initial), True

        else:

            self.mic.flush()

        silence_needed = int(SILENCE_SECONDS / BLOCK_SECONDS)

        max_blocks = int(MAX_RECORD_SECONDS / BLOCK_SECONDS)

        n = 0

        while n < max_blocks and not quit_event.is_set():

            data = self.mic.read()

            if data is None:

                continue

            n += 1

            loud = rms(data) > threshold

            if not started:

                pre_roll.append(data)

                if loud:

                    started = True

                    frames.extend(pre_roll)

                    silent = 0

            else:

                frames.append(data)

                if loud:

                    silent = 0

                else:

                    silent += 1

                    if silent >= silence_needed:

                        break

        if not frames:

            return None

        audio = np.concatenate(frames)

        if len(audio) < SAMPLE_RATE * MIN_SPEECH_SECONDS:

            return None

        peak = float(np.max(np.abs(audio)))
        level = rms(audio)
        print(f"[mic] Captured {len(audio)/SAMPLE_RATE:.2f}s | RMS={level:.6f} | peak={peak:.6f}")
        if peak > 0.003:
            audio = audio / peak * 0.85
        return audio.astype(np.float32)



    # ---------- speech to text ----------
    def transcribe(self, audio):

        kw = dict(

            task="transcribe", beam_size=1, best_of=1, temperature=0.0,

            vad_filter=True, vad_parameters={"min_silence_duration_ms": 400},

            condition_on_previous_text=False, no_speech_threshold=0.6,

        )



        def join(segs):

            return " ".join(s.text.strip() for s in segs).strip()



        if LANGUAGE_MODE in ("ur", "en"):

            segs, _ = self.stt.transcribe(

                audio, language=LANGUAGE_MODE,

                initial_prompt=URDU_PROMPT if LANGUAGE_MODE == "ur" else None, **kw)

            return join(segs), LANGUAGE_MODE



        # auto: ek hi pass mein language bhi pehchanta hai (pehle do pass thay)
        segs, info = self.stt.transcribe(audio, language=None, **kw)

        text = join(segs)

        probs = dict(getattr(info, "all_language_probs", None) or [])

        if probs:

            en = probs.get("en", 0.0)

            ur_like = sum(probs.get(k, 0.0) for k in URDU_LIKE)

            lang = "en" if en > ur_like else "ur"

        else:

            lang = "en" if info.language == "en" else "ur"

        if lang == info.language:

            return text, lang

        # Hindi/Arabic wagera pakri gayi to Urdu mein dobara
        segs, _ = self.stt.transcribe(

            audio, language=lang,

            initial_prompt=URDU_PROMPT if lang == "ur" else None, **kw)

        return join(segs), lang



    # ---------- LLM (streaming, jumle ke jumle) ----------
    def llm_sentences(self, stop, mid, info):

        self.ui.status("typing")

        with self.lock:

            ctx = list(self.history[-MAX_CONTEXT_MESSAGES:])

        messages = [{"role": "system", "content": SYSTEM_PROMPT}] + ctx

        buf, first = "", True
        info.setdefault("generated", "")

        stream = None

        t0 = time.time()

        try:

            if not GROQ_API_KEY or GROQ_API_KEY.strip() in ("", "your_groq_api_key_here"):
                raise RuntimeError("GROQ_API_KEY missing hai. Project folder ki .env file mein apni Groq API key paste karein.")

            client = Groq(api_key=GROQ_API_KEY.strip())
            models_to_try = list(dict.fromkeys([GROQ_MODEL] + GROQ_MODEL_FALLBACKS))
            last_model_error = None
            for model_name in models_to_try:
                try:
                    stream = client.chat.completions.create(
                        model=model_name,
                        messages=messages,
                        max_tokens=MAX_TOKENS,
                        temperature=0.7,
                        stream=True,
                    )
                    print(f"[Groq] Using model: {model_name}")
                    break
                except Exception as model_error:
                    message = str(model_error).lower()
                    if any(term in message for term in ("model_not_found", "model not found", "decommission", "does not exist", "not supported")):
                        last_model_error = model_error
                        print(f"[Groq] Model unavailable: {model_name}; trying fallback.")
                        continue
                    raise
            if stream is None:
                raise RuntimeError(
                    "Aapke Groq account par configured/fallback models available nahin. "
                    f"Groq Console ke active Models mein se model ID .env ke GROQ_MODEL mein set karein. Last error: {last_model_error}"
                )

            for part in stream:

                if stop.is_set():

                    return

                chunk = part.choices[0].delta.content or ""

                if not chunk:

                    continue

                if SHOW_TIMINGS and first and not buf:

                    print(f"[time] LLM pehla token: {time.time() - t0:.1f}s")

                info["generated"] += chunk
                self.ui.append(mid, chunk)

                buf += chunk

                while True:

                    m = (FIRST_END if first else SENT_END).search(buf, MIN_SENTENCE_CHARS)

                    if not m:

                        break

                    sent, buf = buf[:m.end()], buf[m.end():]

                    sent = clean_for_speech(sent)

                    if sent:

                        first = False

                        yield sent

            tail = clean_for_speech(buf)

            if tail and not stop.is_set():
                yield tail

            if not info.get("generated", "").strip() and not stop.is_set():
                fallback_reply = "معذرت، مجھے اس سوال کا جواب نہیں ملا۔ براہِ کرم دوبارہ پوچھیں۔"
                info["generated"] = fallback_reply
                yield fallback_reply

        except Exception as e:

            info["failed"] = True
            self.ui.status("error")

            error_text = str(e)
            self.ui.say("sys", f"Groq error: {error_text}")
            if "GROQ_API_KEY missing" in error_text:
                fallback_reply = "Groq API key set nahi hai. Project folder ki .env file check karein."
            elif any(term in error_text.lower() for term in ("401", "authentication", "invalid api key", "unauthorized")):
                fallback_reply = "Groq API key invalid hai. .env file mein sahi key paste karein."
            elif any(term in error_text.lower() for term in ("429", "rate limit", "quota")):
                fallback_reply = "Groq ki request limit filhal poori ho gayi hai. Thori dair baad dobara koshish karein."
            elif any(term in error_text.lower() for term in ("timeout", "timed out", "connection")):
                fallback_reply = "Groq server se connection nahi ho saka. Internet check karke dobara try karein."
            else:
                fallback_reply = "Maazrat, abhi jawab generate nahi ho saka. Dobara koshish karein."

            # Preserve any partial answer already generated; otherwise show a useful fallback.
            if not info.get("generated", "").strip():
                info["generated"] = fallback_reply
                yield fallback_reply

        finally:

            try:

                if stream is not None:

                    stream.close()

            except Exception:

                pass



    # ---------- text to speech + beech mein rokna ----------
    def speak_turn(self, sentences, stop, threshold):

        """sentences bolta hai. Agar user beech mein bole to ruk jata hai.

        Return: (bole gaye jumle, barge-in ke frames ya None)"""

        self.turn_id += 1

        tid = self.turn_id

        audio_q = queue.Queue()

        spoken = []

        state = {"play_start": None}



        def producer():

            try:

                chunk_index = 0
                for sentence in sentences:
                    for s in split_for_tts(sentence):
                        if stop.is_set() or quit_event.is_set():
                            break
                        if not s:
                            continue
                        path = os.path.join(TMP, f"va_{os.getpid()}_{tid}_{chunk_index}.mp3")
                        voice = VOICE_UR if is_urdu(s) else VOICE_EN
                        try:
                            t1 = time.time()
                            used_voice = save_tts_with_fallback(s, path, voice)
                            if SHOW_TIMINGS:
                                print(f"[time] TTS chunk {chunk_index} ({used_voice}): {time.time() - t1:.1f}s")
                        except Exception as e:
                            print(f"[TTS error] {type(e).__name__}: {e}")
                            self.ui.say("sys", f"Voice generation failed after retries: {e}")
                            chunk_index += 1
                            continue
                        audio_q.put((s, path))
                        chunk_index += 1

            except Exception as e:

                self.ui.say("sys", f"Error: {e}")

            finally:

                audio_q.put(None)



        def player():

            while not stop.is_set() and not quit_event.is_set():

                try:

                    item = audio_q.get(timeout=0.1)

                except queue.Empty:

                    continue

                if item is None:

                    break

                s, path = item

                try:

                    def mark_speaking():
                        if state["play_start"] is None:
                            state["play_start"] = time.time()
                        self.ui.status("speaking")

                    with self.tts_lock:
                        play_audio_file(path, stop, on_started=mark_speaking)
                    if not stop.is_set() and not quit_event.is_set():
                        spoken.append(s)

                except Exception as e:

                    # Previously playback failures were silently ignored.
                    print(f"[audio playback error] {type(e).__name__}: {e}")
                    self.ui.say("sys", f"Audio playback error: {e}. Windows Sound Output check karein.")

                finally:

                    try:

                        pygame.mixer.music.stop()

                        pygame.mixer.music.unload()

                        os.remove(path)

                    except Exception:

                        pass



        tp = threading.Thread(target=producer, daemon=True)

        tpl = threading.Thread(target=player, daemon=True)

        self.mic.flush()

        tp.start()

        tpl.start()



        # ---- monitor: user beech mein bole to roko ----
        barge = None

        recent = deque(maxlen=PRE_ROLL_BLOCKS + BARGE_BLOCKS)

        loud_run = 0

        cal, echo = [], None

        while tpl.is_alive() and not quit_event.is_set():

            data = self.mic.read(0.2)

            if data is None or not BARGE_IN_ENABLED:

                continue

            level = rms(data)

            recent.append(data)

            playing = state["play_start"] is not None

            if playing and echo is None:

                # awaz shuru hone ke baad speaker ki goonj naapo
                if time.time() - state["play_start"] < 0.25:

                    continue

                cal.append(level)

                if len(cal) >= 3:

                    echo = sum(cal) / len(cal)

                continue

            limit = threshold * BARGE_FACTOR if not playing \
                else max(threshold * BARGE_FACTOR, echo * BARGE_ECHO_MULT)

            if level > limit:

                loud_run += 1

                if loud_run >= BARGE_BLOCKS:

                    barge = list(recent)

                    break

            else:

                loud_run = 0

                if playing and echo is not None:

                    echo = 0.95 * echo + 0.05 * level



        if barge is not None:

            stop.set()

        tpl.join(timeout=2)

        try:

            pygame.mixer.music.stop()

            pygame.mixer.music.unload()

        except Exception:

            pass

        # bache hue temp files saaf
        try:

            while True:

                item = audio_q.get_nowait()

                if item:

                    os.remove(item[1])

        except Exception:

            pass

        if barge is None:

            time.sleep(0.25)  # apni awaz mic mein na aaye

            self.mic.flush()

        return spoken, barge



    def speak_simple(self, text, threshold):

        stop = threading.Event()

        self.current_stop = stop

        self.speak_turn(iter([text]), stop, threshold)



    # ---------- main loop ----------
    def run(self):

        try:

            self.ui.status("loading")

            threading.Thread(target=self._warmup_llm, daemon=True).start()

            self.stt = WhisperModel(WHISPER_SIZE, device="auto", compute_type="int8")

            self.mic = Mic()

            self.mic.start()

            threshold = self.calibrate()

            self.ui.say("sys", "Tayyar hoon. Boliye (beech mein bhi bol saktay hain).")

            self.speak_simple("السلام علیکم! میں تیار ہوں۔", threshold)



            barge = None

            while not quit_event.is_set():

                self.ui.status("listening")

                audio = self.listen(threshold, barge)

                barge = None

                if audio is None:

                    continue



                self.ui.status("thinking")

                t_stt = time.time()

                user_text, lang = self.transcribe(audio)

                if SHOW_TIMINGS:

                    print(f"[time] STT ({WHISPER_SIZE}): {time.time() - t_stt:.1f}s -> {user_text}")

                if not user_text or is_garbage(user_text):

                    continue

                self.ui.say("user", user_text)



                if is_exit_command(user_text):

                    self.speak_simple("خدا حافظ!" if is_urdu(user_text) else "Goodbye!", threshold)

                    self.ui.quit()

                    return



                if is_clear_command(user_text):

                    self.clear_history()

                    self.speak_simple(

                        "ہسٹری ڈیلیٹ کر دی گئی ہے۔" if is_urdu(user_text) else "Chat history deleted.",

                        threshold)

                    continue



                local_reply = self.handle_simple_command(user_text)
                if local_reply is not None:
                    self.add_message("user", user_text)
                    self.add_message("assistant", local_reply)
                    self.ui.say("bot", local_reply)
                    threading.Thread(target=self._speak_text_reply, args=(local_reply,), daemon=True).start()
                    continue

                self.add_message("user", user_text)
                stop = threading.Event()

                self.current_stop = stop

                mid = self.ui.say("bot", "...")

                self.ui.set_text(mid, "")

                info = {"failed": False}

                spoken, barge = self.speak_turn(

                    self.llm_sentences(stop, mid, info), stop, threshold)



                # Text generation and audio playback are separate: a TTS failure
                # must never erase a valid answer that Groq already generated.
                reply = (info.get("generated", "") or " ".join(spoken)).strip()

                if not reply:
                    reply = "معذرت، ابھی جواب مکمل نہیں ہو سکا۔ براہِ کرم دوبارہ پوچھیں۔"

                self.ui.set_text(mid, reply)
                self.add_message("assistant", reply)

                if info.get("failed"):
                    self.ui.status("error")

        except Exception as e:

            self.ui.status("error")

            self.ui.say("sys", f"Error: {e}")



    def _warmup_llm(self):

        # Groq cloud hai, warmup ki zarurat nahi
        pass





# ============================ Main ============================
def main():

    # Audio playback is initialized lazily. Windows MCI is the primary MP3
    # backend; pygame is retained as a fallback for other systems/devices.
    try:
        pygame.mixer.init(frequency=24000, size=-16, channels=2, buffer=1024)
        pygame.mixer.music.set_volume(PLAY_VOLUME)
    except pygame.error as exc:
        print(f"[audio init] pygame unavailable; Windows native playback will be used: {exc}")

    root = tk.Tk()

    ui = ChatUI(root)

    app = Assistant(ui)

    ui.cb = {"clear": app.clear_history, "stop": app.stop_speaking, "close": app.shutdown, "chat": app.send_chat_message}



    for m in app.history[-30:]:

        ui.say("user" if m["role"] == "user" else "bot", m["content"])



    threading.Thread(target=app.run, daemon=True).start()

    root.mainloop()

    quit_event.set()

    os._exit(0)





if __name__ == "__main__":

    main()
