import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path


def setup():
    Path("data").mkdir(exist_ok=True)
    logger = logging.getLogger("kgk")
    logger.setLevel(logging.INFO)
    f = RotatingFileHandler("data/bot.log",maxBytes=200000,backupCount=2,encoding="utf8")
    f.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
    logger.addHandler(f)
    logger.addHandler(logging.StreamHandler())
    return logger
