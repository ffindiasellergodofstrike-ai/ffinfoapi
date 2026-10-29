import requests
import os
import json
from google.protobuf import json_format
import Proto.compiled.MajorLogin_pb2
from Utilities.until import encode_protobuf, decode_protobuf
from Configuration.APIConfiguration import RELEASEVERSION, DEBUG


def get_garena_token(uid, password):
    """
    Get Garena token using uid and password
    
    Args:
        uid (str): User ID
        password (str): Password
    
    Returns:
        dict: JSON response from the API
    """
    url = "https://ffmconnect.live.gop.garenanow.com/oauth/guest/token/grant"

    payload = {
        'uid': uid,
        'password': password,
        'response_type': "token",
        'client_type': "2",
        'client_secret': "2ee44819e9b4598845141067b281621874d0d5d7af9d8f7e00c1e54715b7d1e3",
        'client_id': "100067"
    }

    headers = {
        'User-Agent': "GarenaMSDK/4.0.19P9(A063 ;Android 13;en;IN;)",
        'Connection': "Keep-Alive",
        'Accept-Encoding': "gzip"
    }

    try:
        response = requests.post(url, data=payload, headers=headers)
        response.raise_for_status()
        if DEBUG:
            print("[oauth/guest/token/grant] Response(raw):", response.content, "\n")
        return response.json()
    except requests.exceptions.RequestException as e:
        print(f"Error making request: {e}")
        return None
    except json.JSONDecodeError as e:
        print(f"Error parsing JSON response: {e}")
        return None


def get_major_login(logintoken, openid):
    """
    Perform major login with the provided credentials
    
    Args:
        logintoken (str): The login token
        openid (str): The open ID
    
    Returns:
        dict: JSON response from the login API
    """
    # Create encrypted payload
    encrypted_payload = encode_protobuf({
        "openid": openid,
        "logintoken": logintoken,
        "platform": "4",
    }, Proto.compiled.MajorLogin_pb2.request())

    primary_url = os.getenv("FREE_FIRE_MAJOR_LOGIN_URL", "https://loginbp.ggpolarbear.com/MajorLogin")
    candidate_urls = [primary_url]
    fallback_url = "https://loginbp.ggblueshark.com/MajorLogin"
    if fallback_url not in candidate_urls:
        candidate_urls.append(fallback_url)

    # Headers
    headers = {
        'User-Agent': "Dalvik/2.1.0 (Linux; U; Android 13; A063 Build/TKQ1.221220.001)",
        'Connection': "Keep-Alive",
        'Accept-Encoding': "gzip",
        'Expect': "100-continue",
        'Authorization': "Bearer",
        'X-Unity-Version': os.getenv("FREE_FIRE_UNITY_VERSION", "2018.4.12f1"),
        'X-GA': "v1 1",
        'X-GA-SV': os.getenv("FREE_FIRE_GA_SIGNATURE_VERSION", "1"),
        'ReleaseVersion': RELEASEVERSION,
        'Content-Type': "application/x-www-form-urlencoded",
    }

    for url in candidate_urls:
        try:
            response = requests.post(url, data=encrypted_payload, headers=headers, timeout=15)
            if DEBUG:
                print(f"[MajorLogin] Response(raw from {url}):", response.content, "\n")
            if response.status_code != 200 or not response.content:
                continue

            # Step 1: Try standard decode
            try:
                message = decode_protobuf(response.content, Proto.compiled.MajorLogin_pb2.response)
                if message and message.get("token") and message.get("serverUrl"):
                    return message
            except Exception:
                pass

            # Step 2: Try preamble offset scanning for variable framing
            raw = response.content
            max_scan = min(256, len(raw))
            for offset in range(0, max_scan):
                try:
                    instance = Proto.compiled.MajorLogin_pb2.response()
                    instance.ParseFromString(raw[offset:])
                    if instance.token and instance.serverUrl:
                        return json.loads(json_format.MessageToJson(instance, preserving_proto_field_name=True))
                except Exception:
                    pass
        except Exception as e:
            if DEBUG:
                print(f"[MajorLogin] Error requesting {url}:", e)

    return False
