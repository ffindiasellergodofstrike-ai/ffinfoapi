"""
Api/Clan.py
GetClanBasicInfoWithMemberList — direct clan lookup by clan_id.
Returns full clan details including the complete member roster.
Complements Extra.get_clan_info() which derives clan data from a player's UID.
"""

import requests
from urllib.parse import urlparse
import Proto.compiled.ClanBasicInfo_pb2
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


def get_clan_with_members(server_url: str, auth_token: str, clan_id: int) -> dict:
    """
    Retrieve full clan information including member list via direct clan_id lookup.

    Uses GetClanBasicInfoWithMemberList (falls back to GetClanBasicInfo) which
    returns the complete ClanBasicInfo.response including the `members` repeated field.

    Args:
        server_url:  Game-server URL from MajorLogin
        auth_token:  Bearer token from MajorLogin
        clan_id:     Integer clan ID (visible in clan URLs / search results)

    Returns:
        dict with clan info and members list, or None on failure.
    """
    payload = encode_protobuf(
        {"clanid": int(clan_id)},
        Proto.compiled.ClanBasicInfo_pb2.request(),
    )

    candidates = [
        "GetClanBasicInfoWithMemberList",
        "GetClanBasicInfo",
        "GetGuildBasicInfoWithMemberList",
        "GetGuildBasicInfo",
    ]

    for path in candidates:
        url = f"{server_url}/{path}"
        headers = _build_headers(server_url, auth_token, payload)
        try:
            resp = requests.post(url, data=payload, headers=headers, timeout=15)
            if DEBUG:
                print(f"[GetClanWithMembers] {path} → HTTP {resp.status_code}")
            if resp.status_code != 200 or not resp.content:
                continue
            result = decode_protobuf(
                resp.content,
                Proto.compiled.ClanBasicInfo_pb2.response,
            )
            if result and (result.get("clanid") or result.get("clanname")):
                return result
        except Exception as ex:
            if DEBUG:
                print(f"[GetClanWithMembers] {path} error: {ex}")

    return None


def format_clan_members_response(clan_data: dict) -> dict:
    """
    Format raw ClanBasicInfo.response into a clean members endpoint response.
    Normalises field names and adds human-readable role labels.
    """
    if not clan_data:
        return None

    _ROLE_NAMES = {
        0: "member",
        1: "captain",
        2: "vice_captain",
        3: "officer",
    }

    members_raw = clan_data.get("members", [])
    members = []
    for m in members_raw:
        role_id = m.get("role", 0)
        members.append({
            "accountid": m.get("accountid"),
            "nickname": m.get("nickname"),
            "level": m.get("level"),
            "role_id": role_id,
            "role_name": _ROLE_NAMES.get(role_id, "member"),
            "last_login_at": m.get("lastloginat"),
            "head_pic": m.get("headpic"),
            "exp": m.get("exp"),
            "contribution": m.get("contribution"),
        })

    # Sort: captain first, then vice/officer, then members by contribution desc
    _ROLE_ORDER = {1: 0, 2: 1, 3: 2, 0: 3}
    members.sort(key=lambda m: (_ROLE_ORDER.get(m["role_id"], 3), -(m.get("contribution") or 0)))

    return {
        "clan_id": clan_data.get("clanid"),
        "clan_name": clan_data.get("clanname"),
        "captain_id": clan_data.get("captainid"),
        "clan_level": clan_data.get("clanlevel"),
        "capacity": clan_data.get("capacity"),
        "member_count": clan_data.get("membernum"),
        "clan_exp": clan_data.get("clanexp"),
        "clan_announcement": clan_data.get("clanannouncement"),
        "clan_badge_id": clan_data.get("clanbadgeid"),
        "clan_frame_id": clan_data.get("clanframeid"),
        "clan_created_time": clan_data.get("clancreatedtime"),
        "clan_glory_badge_id": clan_data.get("clanglorybadgeid"),
        "clan_glory_total": clan_data.get("clanglorytotal"),
        "clan_rank": clan_data.get("clanrank"),
        "win_score": clan_data.get("winscore"),
        "clan_type": clan_data.get("clantype"),
        "members": members,
    }
