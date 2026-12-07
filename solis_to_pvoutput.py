import base64
import hashlib
import hmac
import json
import os
from datetime import datetime, timezone
from zoneinfo import ZoneInfo
import requests

SOLIS_KEY_ID = os.environ["SOLIS_KEY_ID"].strip().strip('"').strip("'")
SOLIS_KEY_SECRET = os.environ["SOLIS_KEY_SECRET"].strip().strip('"').strip("'")
SOLIS_API_URL = "https://www.soliscloud.com:13333"
PVOUTPUT_API_KEY = os.environ["PVOUTPUT_API_KEY"].strip().strip('"').strip("'")
PVOUTPUT_SYSTEM_ID = os.environ["PVOUTPUT_SYSTEM_ID"].strip().strip('"').strip("'")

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

    # Production solaire
    prod_w = int(float(station.get("power") or 0) * 1000)
    prod_wh = int(float(station.get("dayEnergy") or 0) * 1000)

    # Consommation maison
    conso_w = int(float(station.get("familyLoadPower") or 0) * 1000)
    conso_wh = int(float(station.get("homeLoadTodayEnergy") or 0) * 1000)

    # Réseau (psum : négatif = tirage réseau, positif = injection) & Batterie
    grid_w = int(float(station.get("psum") or 0) * 1000)
    grid_import_w = abs(grid_w) if grid_w < 0 else 0
    battery_soc = int(float(station.get("batteryPercent") or 0))

    return prod_w, prod_wh, conso_w, conso_wh, grid_import_w, battery_soc

def send_to_pvoutput(prod_w, prod_wh, conso_w, conso_wh, grid_import_w, battery_soc):
    now_fr = datetime.now(ZoneInfo("Europe/Paris"))
    payload = {
        "d": now_fr.strftime("%Y%m%d"),
        "t": now_fr.strftime("%H:%M"),
        "v1": prod_wh,   # Production du jour (Wh)
        "v2": prod_w,    # Puissance production (W)
        "v3": conso_wh,  # Consommation du jour (Wh)
        "v4": conso_w,   # Puissance consommation (W)
        # --- Décommenter les 2 lignes ci-dessous si vous avez un compte Donateur PVOutput ---
        # "v7": grid_import_w,  # Tirage réseau (W)
        # "v8": battery_soc,    # Batterie (%)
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
    print(f"Prod: {prod_w} W ({prod_wh} Wh) | Conso: {conso_w} W ({conso_wh} Wh)")
    print(f"Tirage réseau: {grid_import_w} W | Batterie: {battery_soc} %")
    print(f"PVOutput -> {response.status_code} : {response.text}")

if __name__ == "__main__":
    data = get_solis_data()
    send_to_pvoutput(*data)
