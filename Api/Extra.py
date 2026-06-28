import requests
import json
from urllib.parse import urlparse
from Utilities.until import encode_protobuf, decode_protobuf
from Configuration.APIConfiguration import RELEASEVERSION, DEBUG
import Proto.compiled.ClanBasicInfo_pb2
import Proto.compiled.PlayerBriefInfo_pb2
import Proto.compiled.OtherPlayerSkills_pb2
import Proto.compiled.PastSeasonRanking_pb2


def _build_headers(server_url: str, auth_token: str, payload: bytes = b'') -> dict:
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


def _try_endpoints(server_url: str, auth_token: str, payload: bytes, proto_response_cls,
                   candidates: list, label: str):
    """Try a list of endpoint path candidates and return the first successful decode."""
    for path in candidates:
        url = f"{server_url}/{path}"
        headers = _build_headers(server_url, auth_token, payload)
        try:
            resp = requests.post(url, data=payload, headers=headers, timeout=15)
            if DEBUG:
                print(f"[{label}] {path} → HTTP {resp.status_code}")
            if resp.status_code != 200:
                continue
            result = decode_protobuf(resp.content, proto_response_cls)
            if result:
                return result
        except Exception as ex:
            if DEBUG:
                print(f"[{label}] {path} error: {ex}")
    return None


# ─────────────────────────────────────────────
#  Clan info by clan_id
# ─────────────────────────────────────────────

def get_clan_info(server_url: str, auth_token: str, clan_id: int) -> dict:
    payload = encode_protobuf(
        {"clanid": clan_id},
        Proto.compiled.ClanBasicInfo_pb2.request()
    )
    candidates = [
        "GetClanBasicInfo",
        "GetClanBasicInfoWithMemberList",
        "GetClanInfoByClanId",
        "GetClanInfo",
    ]
    return _try_endpoints(server_url, auth_token, payload,
                          Proto.compiled.ClanBasicInfo_pb2.response,
                          candidates, "GetClanInfo")


# ─────────────────────────────────────────────
#  Brief info — derived from PersonalShow data
# ─────────────────────────────────────────────

def get_player_brief_info_from_profile(profile: dict) -> dict:
    """Extract brief info fields from a full personal-show profile."""
    b = profile.get("basicinfo", {})
    clan = profile.get("clanbasicinfo", {})
    social = profile.get("socialinfo", {})
    return {
        "accountid": b.get("accountid"),
        "nickname": b.get("nickname"),
        "region": b.get("region"),
        "level": b.get("level"),
        "head_pic": b.get("headpic"),
        "banner_id": b.get("bannerid"),
        "br_rank": b.get("rank"),
        "br_ranking_points": b.get("rankingpoints"),
        "br_max_rank": b.get("maxrank"),
        "cs_rank": b.get("csrank"),
        "cs_ranking_points": b.get("csrankingpoints"),
        "cs_max_rank": b.get("csmaxrank"),
        "hippo_rank": b.get("hipporank"),
        "badge_id": b.get("badgeid"),
        "badge_count": b.get("badgecnt"),
        "liked": b.get("liked"),
        "has_elite_pass": b.get("haselitepass"),
        "last_login_at": b.get("lastloginat"),
        "title": b.get("title"),
        "pin_id": b.get("pinid"),
        "weapon_skin_shows": b.get("weaponskinshows", []),
        "season_id": b.get("seasonid"),
        "clan_id": clan.get("clanid"),
        "clan_name": clan.get("clanname"),
        "clan_level": clan.get("clanlevel"),
        "signature": social.get("signature"),
        "gender": social.get("gender"),
        "mode_prefer": social.get("modeprefer"),
    }


# ─────────────────────────────────────────────
#  Player skills — derived from PersonalShow data
# ─────────────────────────────────────────────

def get_player_skills_from_profile(profile: dict) -> dict:
    """Extract equipped skills / character info from a full personal-show profile."""
    b = profile.get("basicinfo", {})
    p = profile.get("profileinfo", {})
    return {
        "accountid": b.get("accountid"),
        "nickname": b.get("nickname"),
        "avatar_id": p.get("avatarid"),
        "equipped_skills": p.get("equipedskills", []),
        "pve_primary_weapon": p.get("pveprimaryweapon"),
        "pet": profile.get("petinfo"),
    }


# ─────────────────────────────────────────────
#  Past season ranking
# ─────────────────────────────────────────────

def get_past_season_ranking(server_url: str, auth_token: str, account_id: int) -> dict:
    payload = encode_protobuf(
        {"accountid": account_id},
        Proto.compiled.PastSeasonRanking_pb2.request()
    )
    candidates = [
        "GetPastSeasonRankInfo",
        "GetPlayerHistoryRank",
        "GetHistoryRankInfo",
        "GetPlayerPastSeasonRank",
        "GetPastRankInfo",
    ]
    return _try_endpoints(server_url, auth_token, payload,
                          Proto.compiled.PastSeasonRanking_pb2.response,
                          candidates, "GetPastSeasonRank")
