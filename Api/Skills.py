"""
Api/Skills.py
GetOtherPlayerSkills — returns ALL owned characters and their full skill trees,
not just the currently equipped set returned by GetPlayerPersonalShow.
"""

import requests
import json
from urllib.parse import urlparse
import Proto.compiled.OtherPlayerSkills_pb2
from Utilities.until import encode_protobuf, decode_protobuf
from Configuration.APIConfiguration import RELEASEVERSION, DEBUG


def _build_headers(server_url: str, auth_token: str, payload: bytes = b"") -> dict:
    parsed = urlparse(server_url)
    host = parsed.netloc
    return {
        "User-Agent": "UnityPlayer/2022.3.47f1 (UnityWebRequest/1.0, libcurl/8.5.0-DEV)",
        "Accept": "*/*",
        "Accept-Encoding": "deflate, gzip",
        "Authorization": f"Bearer {auth_token}",
        "X-GA": "v1 1",
        "ReleaseVersion": RELEASEVERSION,
        "Content-Type": "application/x-www-form-urlencoded",
        "X-Unity-Version": "2022.3.47f1",
        "Content-Length": str(len(payload)),
        "Host": host,
    }


def get_other_player_skills(server_url: str, auth_token: str, account_id: int) -> dict:
    """
    Retrieve ALL characters and full skill trees for a player via GetOtherPlayerSkills.

    Returns a dict with:
      - accountid
      - character_infos: list of all owned characters and their skills
      - active_character_ids: IDs of characters currently active/selected
      - equipped_skills: the currently slotted skill set

    Args:
        server_url:   Game-server URL from MajorLogin (e.g. https://client.ind.freefiremobile.com)
        auth_token:   Bearer token from MajorLogin
        account_id:   Integer UID of the target player
    """
    payload = encode_protobuf(
        {"accountid": int(account_id)},
        Proto.compiled.OtherPlayerSkills_pb2.request(),
    )

    # Multiple candidate endpoint names — try each in order
    candidates = [
        "GetOtherPlayerSkills",
        "GetPlayerCharacters",
        "GetPlayerSkills",
        "GetCharacterInfo",
        "GetPlayerCharacterInfo",
    ]

    for path in candidates:
        url = f"{server_url}/{path}"
        headers = _build_headers(server_url, auth_token, payload)
        try:
            resp = requests.post(url, data=payload, headers=headers, timeout=15)
            if DEBUG:
                print(f"[GetOtherPlayerSkills] {path} → HTTP {resp.status_code}")
            if resp.status_code != 200 or not resp.content:
                continue
            result = decode_protobuf(
                resp.content,
                Proto.compiled.OtherPlayerSkills_pb2.response,
            )
            if result:
                return result
        except Exception as ex:
            if DEBUG:
                print(f"[GetOtherPlayerSkills] {path} error: {ex}")

    return None
