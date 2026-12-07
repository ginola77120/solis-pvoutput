import base64
import hashlib
import hmac
import json
import os
from datetime import datetime, timezone
from zoneinfo import ZoneInfo
import requests

SOLIS_KEY_ID = os.environ["SOLIS_KEY_ID"]
SOLIS_KEY_SECRET = os.environ["SOLIS_KEY_SECRET"]
SOLIS_API_URL = "https://www.soliscloud.com:13333"
PVOUTPUT_API_KEY = os.environ["PVOUTPUT_API_KEY"]
PVOUTPUT_SYSTEM_ID = os.environ["PVOUTPUT_SYSTEM_ID"]

def get_solis_data():
    endpoint = "/v1/api/userStationList"
    body = json.dumps({"pageNo": 1, "pageSize": 10})
    content_md5 = base64.b64encode(hashlib.md5(body.encode("utf-8")).digest()).decode("utf-8")
    content_type = "application/json"
    date_gmt = datetime.now(timezone.utc).strftime("%a, %d %b %Y %H:%M:%S GMT")

    sign_str = f"POST\n{content_md5}\n{content_type}\n{date_gmt}\n{endpoint}"
    signature = base64.b64encode(
        hmac.new(SOLIS_KEY_SECRET.encode("utf-8"), sign_str.encode("utf-8"), hashlib.sha1).digest()
    ).decode("utf-8")

    headers = {
        "Content-MD5": content_md5,
        "Content-Type": content_type,
        "Date": date_gmt,
        "Authorization": f"API {SOLIS_KEY_ID}:{signature}"
    }

    url = SOLIS_API_URL.rstrip("/") + endpoint
    response = requests.post(url, headers=headers, data=body, timeout=45)
    response.raise_for_status()

    station = response.json()["data"]["page"]["records"][0]
    power_w = int(float(station.get("power", 0)) * 1000)
    day_energy_wh = int(float(station.get("dayEnergy", 0)) * 1000)
    return power_w, day_energy_wh

def send_to_pvoutput(power_w, day_energy_wh):
    now_fr = datetime.now(ZoneInfo("Europe/Paris"))
    payload = {
        "d": now_fr.strftime("%Y%m%d"),
        "t": now_fr.strftime("%H:%M"),
        "v1": day_energy_wh,
        "v2": power_w
    }
    headers = {
        "X-Pvoutput-Apikey": PVOUTPUT_API_KEY,
        "X-Pvoutput-SystemId": PVOUTPUT_SYSTEM_ID
    }
    response = requests.post(
        "https://pvoutput.org/service/r2/addstatus.jsp",
        headers=headers,
        data=payload,
        timeout=30
    )
    print(f"Solis -> Puissance: {power_w} W | Énergie du jour: {day_energy_wh} Wh")
    print(f"PVOutput -> {response.status_code} : {response.text}")

if __name__ == "__main__":
    p_w, e_wh = get_solis_data()
    send_to_pvoutput(p_w, e_wh)
