"""
Routes/extras_blueprint.py
Flask Blueprint that adds 14 new endpoints to FireAPI.

REGISTRATION — add the following two lines to app.py (after the existing imports):

    from Routes.extras_blueprint import extras_bp
    app.register_blueprint(extras_bp)

All new endpoints follow the same patterns as the existing ones:
  - GET ?server=IND&uid=<uid>  (most endpoints)
  - GET ?server=IND&clan_id=<clan_id>  (get_clan_members)
  - Error envelope: {"status":"error","error":"CODE","message":"..."}
"""

import concurrent.futures
from flask import Blueprint, request, jsonify

# Existing project imports
from Api.Account import get_garena_token, get_major_login
from Api.InGame import get_player_personal_show as _get_player_personal_show

# New modules added in this update
from Api.PlayerExtras import (
    get_player_pet_from_profile,
    get_player_credit_score_from_profile,
    get_player_mmr_from_profile,
    get_player_spark_from_profile,
    get_player_ep_history_from_profile,
    get_player_occupation_from_profile,
    get_player_leaderboard_titles_from_profile,
    get_player_prime_from_profile,
    get_player_social_tags_from_profile,
    get_player_news_from_profile,
    get_player_blacklist_status_from_profile,
    get_player_account_summary_from_profile,
)
from Api.Skills import get_other_player_skills
from Api.Clan import get_clan_with_members, format_clan_members_response

extras_bp = Blueprint("extras", __name__)

# ─────────────────────────────────────────────
#  Shared helpers (mirror app.py patterns)
# ─────────────────────────────────────────────

_ALL_REGIONS = ["IND", "SG", "RU", "ID", "TW", "US", "VN", "TH", "ME", "PK", "CIS", "BR", "BD"]


def _load_accounts():
    from Utilities.until import load_accounts
    return load_accounts()


def _error(code: str, message: str, http: int = 400):
    return jsonify({"status": "error", "error": code, "message": message}), http


def _get_auth(server: str):
    """Authenticate against the game server. Returns (server_url, token) or raises."""
    accounts = _load_accounts()
    creds = accounts.get(server)
    if not creds:
        return None, None

    garena = get_garena_token(creds["uid"], creds["password"])
    if not garena or "access_token" not in garena:
        return None, None

    access_token = garena["access_token"]
    open_id = garena.get("open_id") or garena.get("openId") or garena.get("openid", "")
    major = get_major_login(access_token, open_id)
    if not major or not major.get("token"):
        return None, None

    return major.get("serverUrl"), major.get("token")


def _get_profile(server_url: str, token: str, uid: int, need_blacklist: bool = False):
    """Fetch full personal-show profile."""
    return _get_player_personal_show(
        server_url, token, uid,
        need_gallery_info=False,
        need_blacklist=need_blacklist,
        need_spark_info=True,
    )


def _validate_uid_server(req):
    """Parse and validate common ?server=&uid= params."""
    server = (req.args.get("server") or "IND").upper()
    uid_raw = req.args.get("uid", "").strip()
    if server not in _ALL_REGIONS:
        return None, None, f"Unknown server '{server}'. Valid: {', '.join(_ALL_REGIONS)}"
    if not uid_raw.isdigit():
        return None, None, "Parameter 'uid' must be a numeric player UID"
    return server, int(uid_raw), None


# ─────────────────────────────────────────────
#  Derived-from-PersonalShow endpoints
# ─────────────────────────────────────────────

def _profile_endpoint(extractor_fn, need_blacklist=False):
    """Factory for the 9 endpoints that just fetch profile then extract a sub-section."""
    server, uid, err = _validate_uid_server(request)
    if err:
        return _error("INVALID_PARAM", err)

    server_url, token = _get_auth(server)
    if not server_url:
        return _error("AUTH_FAILED", f"No working account for server '{server}'", 401)

    profile = _get_profile(server_url, token, uid, need_blacklist=need_blacklist)
    if not profile:
        return _error("PLAYER_NOT_FOUND", f"No data found for UID {uid}", 404)

    data = extractor_fn(profile)
    return jsonify({
        "status": "ok",
        "data": data,
        "meta": {"server": server, "uid": str(uid)},
    })


@extras_bp.route("/get_player_pet_info", methods=["GET"])
def get_player_pet_info():
    """
    GET /get_player_pet_info?server=IND&uid=<uid>
    Equipped pet details: name, level, skills, skin, star status.
    """
    return _profile_endpoint(get_player_pet_from_profile)


@extras_bp.route("/get_player_credit_score", methods=["GET"])
def get_player_credit_score():
    """
    GET /get_player_credit_score?server=IND&uid=<uid>
    Behavior/credit score, reward state, periodic summary stats.
    """
    return _profile_endpoint(get_player_credit_score_from_profile)


@extras_bp.route("/get_player_mmr", methods=["GET"])
def get_player_mmr():
    """
    GET /get_player_mmr?server=IND&uid=<uid>
    Per-game-mode MMR (matchmaking rating) with streak wins and bot points.
    """
    return _profile_endpoint(get_player_mmr_from_profile)


@extras_bp.route("/get_player_spark_info", methods=["GET"])
def get_player_spark_info():
    """
    GET /get_player_spark_info?server=IND&uid=<uid>
    Spark companion system: state, level, exp, temper, appearance stage.
    """
    return _profile_endpoint(get_player_spark_from_profile)


@extras_bp.route("/get_player_ep_history", methods=["GET"])
def get_player_ep_history():
    """
    GET /get_player_ep_history?server=IND&uid=<uid>
    Past Elite Pass seasons: owned status, badge count, max level per season.
    """
    return _profile_endpoint(get_player_ep_history_from_profile)


@extras_bp.route("/get_player_occupation", methods=["GET"])
def get_player_occupation():
    """
    GET /get_player_occupation?server=IND&uid=<uid>
    Occupation / weapon-class mastery rankings per game mode and season.
    """
    return _profile_endpoint(get_player_occupation_from_profile)


@extras_bp.route("/get_player_leaderboard_titles", methods=["GET"])
def get_player_leaderboard_titles():
    """
    GET /get_player_leaderboard_titles?server=IND&uid=<uid>
    All leaderboard titles earned: weapon power, guild war, ranking, CS peak.
    """
    return _profile_endpoint(get_player_leaderboard_titles_from_profile)


@extras_bp.route("/get_player_prime_info", methods=["GET"])
def get_player_prime_info():
    """
    GET /get_player_prime_info?server=IND&uid=<uid>
    Prime membership level, point totals, and list of active privileges.
    """
    return _profile_endpoint(get_player_prime_from_profile)


@extras_bp.route("/get_player_social_tags", methods=["GET"])
def get_player_social_tags():
    """
    GET /get_player_social_tags?server=IND&uid=<uid>
    Social profile: gender, language, play times, mode preference, battle tags.
    """
    return _profile_endpoint(get_player_social_tags_from_profile)


@extras_bp.route("/get_player_news", methods=["GET"])
def get_player_news():
    """
    GET /get_player_news?server=IND&uid=<uid>
    Recent in-game activity news (rank ups, purchases, elite pass, bundles).
    """
    return _profile_endpoint(get_player_news_from_profile)


@extras_bp.route("/get_player_blacklist_status", methods=["GET"])
def get_player_blacklist_status():
    """
    GET /get_player_blacklist_status?server=IND&uid=<uid>
    Blacklist / ban status: reason, type, duration (requires needBlacklist=True).
    """
    return _profile_endpoint(
        get_player_blacklist_status_from_profile,
        need_blacklist=True,
    )


@extras_bp.route("/get_player_account_summary", methods=["GET"])
def get_player_account_summary():
    """
    GET /get_player_account_summary?server=IND&uid=<uid>
    Compact all-in-one summary: identity, all ranks, social, clan, pet, credit, loadout.
    """
    return _profile_endpoint(get_player_account_summary_from_profile)


# ─────────────────────────────────────────────
#  GetOtherPlayerSkills — direct RPC
# ─────────────────────────────────────────────

@extras_bp.route("/get_other_player_skills", methods=["GET"])
def get_other_player_skills_endpoint():
    """
    GET /get_other_player_skills?server=IND&uid=<uid>

    Returns ALL owned characters and their full skill trees — not just the
    currently equipped skills visible in GetPlayerPersonalShow.

    Response fields:
      - accountid
      - character_infos: list of {characterid, characterlevel, charactername, selected, skills}
      - active_character_ids: currently active/unlocked character IDs
      - equipped_skills: the active skill slot configuration
    """
    server, uid, err = _validate_uid_server(request)
    if err:
        return _error("INVALID_PARAM", err)

    server_url, token = _get_auth(server)
    if not server_url:
        return _error("AUTH_FAILED", f"No working account for server '{server}'", 401)

    raw = get_other_player_skills(server_url, token, uid)
    if not raw:
        return _error("NOT_FOUND", f"Skills data not found for UID {uid}", 404)

    # Normalise field names
    char_infos = raw.get("characterinfos", [])
    formatted = {
        "accountid": str(raw.get("accountid", uid)),
        "character_infos": [
            {
                "character_id": c.get("characterid"),
                "character_name": c.get("charactername"),
                "character_level": c.get("characterlevel"),
                "is_selected": c.get("selected"),
                "skills": [
                    {
                        "skill_id": s.get("skillid"),
                        "skill_level": s.get("skilllevel"),
                        "skill_type": s.get("skilltype"),
                    }
                    for s in c.get("skills", [])
                ],
            }
            for c in char_infos
        ],
        "active_character_ids": raw.get("activecharacterids", []),
        "equipped_skills": [
            {
                "skill_id": s.get("skillid"),
                "skill_level": s.get("skilllevel"),
                "skill_type": s.get("skilltype"),
            }
            for s in raw.get("equippedskills", [])
        ],
    }

    return jsonify({
        "status": "ok",
        "data": formatted,
        "meta": {"server": server, "uid": str(uid)},
    })


# ─────────────────────────────────────────────
#  GetClanBasicInfoWithMemberList — direct RPC
# ─────────────────────────────────────────────

@extras_bp.route("/get_clan_members", methods=["GET"])
def get_clan_members():
    """
    GET /get_clan_members?server=IND&clan_id=<clan_id>

    Direct clan lookup by clan_id — returns full clan details including
    the complete member roster (accountid, nickname, level, role, contribution).
    Members are sorted: captain → vice-captain → officer → members (by contribution).

    Use this instead of get_clan_info when you have a clan_id directly.
    get_clan_info requires a player UID and only returns summary data.
    """
    server = (request.args.get("server") or "IND").upper()
    clan_id_raw = request.args.get("clan_id", "").strip()

    if server not in _ALL_REGIONS:
        return _error("INVALID_PARAM", f"Unknown server '{server}'. Valid: {', '.join(_ALL_REGIONS)}")
    if not clan_id_raw.isdigit():
        return _error("INVALID_PARAM", "Parameter 'clan_id' must be a numeric clan ID")

    clan_id = int(clan_id_raw)

    server_url, token = _get_auth(server)
    if not server_url:
        return _error("AUTH_FAILED", f"No working account for server '{server}'", 401)

    raw = get_clan_with_members(server_url, token, clan_id)
    if not raw:
        return _error("CLAN_NOT_FOUND", f"Clan not found: {clan_id}", 404)

    formatted = format_clan_members_response(raw)
    if not formatted:
        return _error("CLAN_NOT_FOUND", f"No data for clan {clan_id}", 404)

    return jsonify({
        "status": "ok",
        "data": formatted,
        "meta": {"server": server, "clan_id": str(clan_id)},
    })
