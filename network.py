import time
from urllib.parse import urljoin, urlsplit
import requests


def fetch(url, domains):
    for attempt in range(2):
        try:
            for _ in range(6):
                u = urlsplit(url)
                if u.scheme!="https" or not any(u.hostname==d or (u.hostname or "").endswith("."+d) for d in domains):
                    raise ValueError("Недопустимый адрес")
                with requests.get(url,timeout=(15,25),stream=True,allow_redirects=False) as r:
                    if r.is_redirect:
                        url = urljoin(url,r.headers["Location"])
                        continue
                    if r.status_code in (408,500,502,503,504):
                        raise requests.Timeout()
                    r.raise_for_status()
                    body = bytearray()
                    for block in r.iter_content(65536):
                        body.extend(block)
                        if len(body)>20_000_000:
                            raise ValueError("Слишком большой файл")
                    return bytes(body)
            raise ValueError("Перенаправления")
        except (requests.Timeout,requests.ConnectionError,requests.exceptions.ChunkedEncodingError):
            if attempt:
                raise
            time.sleep(1)
