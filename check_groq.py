import os
from pathlib import Path
from groq import Groq

def load_env():
    p = Path(__file__).with_name(".env")
    if p.exists():
        for raw in p.read_text(encoding="utf-8").splitlines():
            line = raw.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))

load_env()
key = os.getenv("GROQ_API_KEY", "").strip()
if not key or key == "your_groq_api_key_here":
    print("API KEY MISSING: .env file mein GROQ_API_KEY ke baad apni key paste karein.")
    raise SystemExit(1)

try:
    client = Groq(api_key=key)
    models = client.models.list()
    ids = [m.id for m in models.data]
    print("API key accepted. Groq se connection theek hai.")
    print("Default model:", os.getenv("GROQ_MODEL", "openai/gpt-oss-120b"))
    print("\nActive models returned for this key:")
    for model_id in ids:
        if any(s in model_id.lower() for s in ("gpt-oss", "qwen3.8")):
            print(" -", model_id)
    print("\nAgar default model list mein nahi hai, .env mein GROQ_MODEL ko upar dikhaye gaye active model ID se replace karein.")
except Exception as exc:
    print("Groq check failed:", exc)
    print("API key sahi hai? Internet connected hai? Groq Console mein key active hai?")
    raise SystemExit(1)
