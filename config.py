import os
from pathlib import Path
from hashlib import sha256
from dotenv import load_dotenv

BASE = Path(__file__).resolve().parent
load_dotenv(BASE/".env",encoding="utf-8-sig",interpolate=False)
GROUP_ID = int(os.getenv("GROUP_CHAT_ID") or 0)
EXPECTED = '2f8d5d89281bb60cbe917be8be8fc945bb08262502b6cc5720ca6cf90b9923ba'


def config():
    if sha256(str(GROUP_ID).encode()).hexdigest()!=EXPECTED:
        raise ValueError("Проверьте GROUP_CHAT_ID в переменных окружения")
    if not os.getenv("BOT_TOKEN"):
        raise ValueError("Не задан BOT_TOKEN")
    return dict(os.environ)
