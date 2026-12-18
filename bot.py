import requests
from config import GROUP_ID
from picture import render


class Telegram:
    def __init__(self,token):
        self.base = "https://api.telegram.org/bot"+token+"/"

    def call(self,method,files=None,**data):
        r = requests.post(self.base+method,data=data,files=files,timeout=(8,45),allow_redirects=False)
        if r.status_code!=200:
            raise RuntimeError("Telegram")
        payload = r.json()
        if not payload.get("ok"):
            raise RuntimeError("Telegram")
        return payload["result"]

    def photo(self,plan):
        result = self.call("sendPhoto",chat_id=GROUP_ID,caption=plan.caption,
                           files={"photo":("schedule.png",render(plan),"image/png")})
        if result["chat"]["id"]!=GROUP_ID or not result.get("photo"):
            raise RuntimeError("Нет подтверждения")
        return result["message_id"]
