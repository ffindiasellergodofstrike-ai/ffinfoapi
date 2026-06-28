import requests, random, hashlib, hmac, json, os
from urllib.parse import urlencode
from Crypto.Cipher import AES
from Crypto.Util.Padding import pad

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONFIG_PATH = os.path.join(BASE_DIR, "Configuration", "AccountConfiguration.json")

def register(region):
    s = b'2ee44819e9b4598845141067b281621874d0d5d7af9d8f7e00c1e54715b7d1e3'
    cid = "100067"
    ua = "GarenaMSDK/4.0.19P9(SM-S908E; Android 11; en; IN)"
    session = requests.Session()

    def e(x):
        k = [0,0,0,2,0,1,7,0,0,0,0,0,2,0,1,7,0,0,0,0,0,2,0,1,7,0,0,0,0,0,2,0]
        return bytes(b ^ k[i % len(k)] ^ 48 for i, b in enumerate(x.encode()))

    def aes_enc(h):
        c = AES.new(b"Yg&tc%DEuh6%Zc^8", AES.MODE_CBC, b"6oyZDr22E3ychjM%")
        return c.encrypt(pad(bytes.fromhex(h), 16)).hex()

    def ev(n):
        r = bytearray()
        while n:
            b = n & 0x7F
            n >>= 7
            r.append(b | (0x80 if n else 0))
        return bytes(r)

    def ef(f, v):
        if type(v) == int:
            return ev((f << 3) | 0) + ev(v)
        b = v.encode() if type(v) == str else v
        return ev((f << 3) | 2) + ev(len(b)) + b

    def ep(d):
        p = bytearray()
        for k in sorted(d):
            p.extend(ef(k, d[k]))
        return p

    try:
        pwd = str(random.randint(1000000000, 9999999999))
        ph = hashlib.sha256(pwd.encode()).hexdigest().upper()

        bd = urlencode({'password': ph, 'client_type': '2', 'source': '2', 'app_id': cid})
        sig = hmac.new(s, bd.encode(), hashlib.sha256).hexdigest()
        hd = {
            'User-Agent': ua,
            'Authorization': f"Signature {sig}",
            'Content-Type': 'application/x-www-form-urlencoded'
        }

        # Guest Register
        r1 = session.post(
            'https://ffmconnect.live.gop.garenanow.com/oauth/guest/register',
            data=bd, headers=hd, timeout=10
        )
        if r1.status_code != 200:
            print(f"[{region}] Register failed: HTTP {r1.status_code}")
            session.close()
            return None, None

        uid = r1.json().get("uid")
        if not uid:
            print(f"[{region}] Register failed: no UID in response")
            session.close()
            return None, None

        # Token Grant
        td = {
            'uid': str(uid),
            'password': ph,
            'response_type': "token",
            'client_type': "2",
            'client_secret': s.decode(),
            'client_id': cid
        }
        r2 = session.post(
            "https://ffmconnect.live.gop.garenanow.com/oauth/guest/token/grant",
            data=td, headers={'User-Agent': ua}, timeout=10
        )
        if r2.status_code != 200:
            print(f"[{region}] Token grant failed: HTTP {r2.status_code}")
            session.close()
            return None, None

        j = r2.json()
        at = j.get("access_token")
        oid = j.get("open_id") or j.get("openId") or j.get("openid")
        if not at or not oid:
            print(f"[{region}] Token grant failed: missing access_token or open_id")
            session.close()
            return None, None

        # Major Register
        pf = {
            1: f"0xMe{''.join('⁰¹²³⁴⁵⁶⁷⁸⁹'[int(d)] for d in str(random.randint(1, 9999)))}",
            2: at, 3: oid, 5: 102000007, 6: 4, 7: 1,
            13: 1, 14: e(oid), 15: region, 16: 1
        }
        ed = bytes.fromhex(aes_enc(ep(pf).hex()))

        hs = {
            "Authorization": f"Bearer {at}",
            "X-Unity-Version": "2018.4.11f1",
            "X-GA": "v1 1",
            "ReleaseVersion": "OB54",
            "Content-Type": "application/octet-stream",
            "Content-Length": str(len(ed)),
            "User-Agent": ua,
            "Host": "loginbp.ggblueshark.com",
            "Connection": "Keep-Alive",
            "Accept-Encoding": "gzip"
        }
        r3 = session.post(
            'https://loginbp.ggblueshark.com/MajorRegister',
            data=ed, headers=hs, timeout=10
        )
        session.close()

        if r3.status_code == 200:
            print(f"[{region}] ✅ Registered UID: {uid}")
            return uid, ph
        else:
            print(f"[{region}] MajorRegister failed: HTTP {r3.status_code}")
            return None, None

    except Exception as ex:
        session.close()
        print(f"[{region}] Exception: {ex}")
        return None, None


if __name__ == "__main__":
    regions = ['IND', 'SG', 'RU', 'ID', 'TW', 'US', 'VN', 'TH', 'ME', 'PK', 'CIS', 'BR', 'BD']
    accounts = {}

    for region in regions:
        uid, password = register(region)
        if uid and password:
            accounts[region] = {"uid": uid, "password": password}
        else:
            print(f"[{region}] ⚠️  Skipped (registration failed)")

    if accounts:
        with open(CONFIG_PATH, "w") as f:
            json.dump(accounts, f, indent=4)
        print(f"\nSaved {len(accounts)}/{len(regions)} accounts to:\n  {CONFIG_PATH} ✅")
    else:
        print("\n❌ No accounts were registered. Check your network or credentials.")
