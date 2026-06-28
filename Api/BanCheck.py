"""
Ban status check via the public Free Fire info API.
"""
import requests

INFO_API = "https://ff.garena.com/api/antihack/check_banned"

REGION_HEADERS = {
    "IND": "IN",
    "SG":  "SG",
    "RU":  "RU",
    "ID":  "ID",
    "TW":  "TW",
    "US":  "US",
    "VN":  "VN",
    "TH":  "TH",
    "ME":  "ME",
    "PK":  "PK",
    "CIS": "CIS",
    "BR":  "BR",
    "BD":  "BD",
}

def check_ban(uid: int | str, region: str) -> dict:
    region = region.upper()
    try:
        r = requests.get(
            INFO_API,
            params={"uid": uid, "region": region},
            headers={
                "User-Agent": "Mozilla/5.0",
                "Referer":    "https://ff.garena.com/",
                "Accept":     "application/json",
            },
            timeout=15,
        )
        if r.status_code == 200:
            data = r.json()
            inner = data.get("data", {})
            return {
                "uid":              int(uid),
                "is_banned":        bool(inner.get("is_banned", False)),
                "is_cs_rank_banned":bool(inner.get("is_cs_rank_banned", False)),
                "ban_info":         inner.get("ban_info", {}),
                "nickname":         inner.get("nickname"),
                "raw":              data,
            }
        return {"error": f"Ban API returned {r.status_code}", "raw": r.text[:200]}
    except Exception as e:
        return {"error": str(e)}
