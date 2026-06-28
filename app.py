from flask import Flask, request, jsonify, send_file
from flask_cors import CORS
import json
import os
import io
import sys
import zipfile
import concurrent.futures

sys.path.insert(0, os.path.dirname(__file__))

from Utilities.until import load_accounts
from Api.Account import get_garena_token, get_major_login
from Api.InGame import get_player_personal_show, get_player_stats, search_account_by_keyword
from Api.Extra import (get_clan_info, get_player_brief_info_from_profile,
                       get_player_skills_from_profile, get_past_season_ranking)
# HealthCheck imports HealthCheck.py which runs os.makedirs() at module level —
# Vercel's filesystem is read-only, so importing it crashes the function.
# On Vercel we skip it entirely and use no-op stubs instead.
if os.environ.get("VERCEL"):
    def start_background_health_check(*args, **kwargs):
        pass
    def get_last_report():
        return {"status": "disabled", "note": "Health check not available on Vercel serverless"}
else:
    from HealthCheck import start_background_health_check, get_last_report

from Routes.extras_blueprint import extras_bp

BASE_PATH = os.environ.get("BASE_PATH", "").rstrip("/")

accounts = load_accounts()

app = Flask(__name__)
CORS(app, resources={r"/*": {"origins": "*"}})

# Start background health check only on persistent runtimes (Railway, local)
if not os.environ.get("VERCEL"):
    start_background_health_check(accounts, interval_seconds=3600)
app.register_blueprint(extras_bp)


# ─────────────────────────────────────────────
#  Shared helpers
# ─────────────────────────────────────────────

def _auth(server: str):
    if server not in accounts:
        raise ValueError(f"Invalid server '{server}'. Available: {list(accounts.keys())}")
    garena = get_garena_token(accounts[server]["uid"], accounts[server]["password"])
    if not garena or "access_token" not in garena:
        raise ConnectionError("Garena authentication failed")
    major = get_major_login(garena["access_token"], garena["open_id"])
    if not major or "token" not in major or "serverUrl" not in major:
        raise ConnectionError("Major login failed — server may be in maintenance")
    return garena, major


def _require_uid(uid_str):
    if not uid_str:
        raise ValueError("Missing required parameter: uid")
    if not str(uid_str).strip().isdigit():
        raise ValueError("uid must be a numeric value")
    uid = int(uid_str)
    if uid <= 0:
        raise ValueError("uid must be a positive integer")
    return uid


def _error(message, code=400, error_code="BAD_REQUEST"):
    return jsonify({"status": "error", "error": error_code, "message": message}), code


# ─────────────────────────────────────────────
#  1. GET /  — Landing page
# ─────────────────────────────────────────────

@app.route(f"{BASE_PATH}/", methods=["GET"])
def index():
    bp = BASE_PATH
    html = f"""<!DOCTYPE html>
<html lang="en"><head>
<meta charset="UTF-8"/><meta name="viewport" content="width=device-width,initial-scale=1"/>
<title>FireAPI</title>
<style>
*{{box-sizing:border-box;margin:0;padding:0}}
body{{min-height:100vh;background:#0f0f0f;font-family:'Segoe UI',sans-serif;color:#fff;padding:40px 20px}}
.hdr{{text-align:center;margin-bottom:36px}}
.hdr h1{{font-size:38px;font-weight:800;background:linear-gradient(90deg,#ff6b00,#ff9500);-webkit-background-clip:text;-webkit-text-fill-color:transparent}}
.hdr p{{color:#888;margin-top:8px;font-size:14px}}
.stats{{display:flex;gap:14px;justify-content:center;flex-wrap:wrap;margin-bottom:32px}}
.stat{{background:#1a1a1a;border:1px solid #2a2a2a;border-radius:10px;padding:18px 28px;text-align:center}}
.stat .lbl{{font-size:11px;color:#555;text-transform:uppercase;letter-spacing:1px}}
.stat .val{{font-size:26px;font-weight:700;color:#ff7c1a;margin-top:4px}}
.btns{{display:flex;gap:10px;justify-content:center;flex-wrap:wrap;margin-bottom:40px}}
.btn{{display:inline-block;padding:12px 28px;border-radius:8px;font-size:14px;font-weight:700;text-decoration:none;transition:opacity .15s,transform .15s}}
.btn:hover{{opacity:.85;transform:translateY(-1px)}}
.btn-p{{background:linear-gradient(135deg,#ff6b00,#ff9500);color:#fff}}
.btn-s{{background:#1a1a1a;border:1px solid #2f2f2f;color:#ccc}}
.eps{{max-width:860px;margin:0 auto}}
.eps h2{{font-size:18px;font-weight:700;margin-bottom:14px;color:#ff7c1a}}
.ep{{background:#1a1a1a;border:1px solid #222;border-radius:7px;padding:12px 16px;margin-bottom:7px;display:flex;gap:10px;align-items:flex-start}}
.mth{{background:#ff6b00;color:#fff;font-size:10px;font-weight:700;border-radius:3px;padding:2px 7px;white-space:nowrap;margin-top:2px;flex-shrink:0}}
.pth{{font-family:monospace;font-size:13px;color:#e0e0e0}}
.dsc{{font-size:11px;color:#555;margin-top:2px}}
</style></head><body>
<div class="hdr"><h1>🔥 FireAPI</h1><p>Real-time Free Fire player data · 13 regions · 30 endpoints · OB54</p></div>
<div class="stats">
  <div class="stat"><div class="lbl">Regions</div><div class="val">13</div></div>
  <div class="stat"><div class="lbl">Endpoints</div><div class="val">30</div></div>
  <div class="stat"><div class="lbl">Protocol</div><div class="val" style="font-size:16px;margin-top:6px">Protobuf+AES</div></div>
  <div class="stat"><div class="lbl">Version</div><div class="val" style="font-size:18px;margin-top:4px">OB54</div></div>
</div>
<div class="btns">
  <a class="btn btn-p" href="{bp}/download">⬇ Download ZIP</a>
  <a class="btn btn-s" href="{bp}/server_status">📡 Status</a>
  <a class="btn btn-s" href="{bp}/get_endpoints">📋 Endpoints</a>
  <a class="btn btn-s" href="{bp}/health">❤ Health</a>
</div>
<div class="eps"><h2>All Endpoints</h2>
  <div class="ep"><span class="mth">GET</span><div><div class="pth">{bp}/server_status</div><div class="dsc">API status, server list, all endpoint paths</div></div></div>
  <div class="ep"><span class="mth">GET</span><div><div class="pth">{bp}/get_endpoints</div><div class="dsc">Structured endpoint documentation with params</div></div></div>
  <div class="ep"><span class="mth">GET</span><div><div class="pth">{bp}/health</div><div class="dsc">Live account health per region + last check report</div></div></div>
  <div class="ep"><span class="mth">GET</span><div><div class="pth">{bp}/get_player_personal_show?server=IND&uid=87479880</div><div class="dsc">Full player profile — basicinfo, clan, pet, social info, gallery</div></div></div>
  <div class="ep"><span class="mth">GET</span><div><div class="pth">{bp}/get_player_stats?server=IND&uid=87479880&type=br&mode=CAREER</div><div class="dsc">BR or CS stats for a single match mode</div></div></div>
  <div class="ep"><span class="mth">GET</span><div><div class="pth">{bp}/get_all_br_stats?server=IND&uid=87479880</div><div class="dsc">All BR stats (CAREER + NORMAL + RANKED) in one parallel call</div></div></div>
  <div class="ep"><span class="mth">GET</span><div><div class="pth">{bp}/get_all_cs_stats?server=IND&uid=87479880</div><div class="dsc">All CS stats (CAREER + NORMAL + RANKED) in one parallel call</div></div></div>
  <div class="ep"><span class="mth">GET</span><div><div class="pth">{bp}/get_player_rank_info?server=IND&uid=87479880</div><div class="dsc">Quick rank card — BR/CS/Hippo rank, badges, likes, last login</div></div></div>
  <div class="ep"><span class="mth">GET</span><div><div class="pth">{bp}/get_player_gallery?server=IND&uid=87479880</div><div class="dsc">Showcase gallery — outfits, weapons, achievements</div></div></div>
  <div class="ep"><span class="mth">GET</span><div><div class="pth">{bp}/get_player_full_stats?server=IND&uid=87479880</div><div class="dsc">Everything at once — profile + all BR + all CS (7 parallel requests)</div></div></div>
  <div class="ep"><span class="mth">GET</span><div><div class="pth">{bp}/get_player_brief_info?server=IND&uid=87479880,12345678</div><div class="dsc">Brief profile for 1–5 UIDs (comma-separated)</div></div></div>
  <div class="ep"><span class="mth">GET</span><div><div class="pth">{bp}/get_player_skills?server=IND&uid=87479880</div><div class="dsc">Equipped character, active skill IDs, pet</div></div></div>
  <div class="ep"><span class="mth">GET</span><div><div class="pth">{bp}/get_past_season_ranking?server=IND&uid=87479880</div><div class="dsc">Current and peak season rank history</div></div></div>
  <div class="ep"><span class="mth">GET</span><div><div class="pth">{bp}/get_clan_info?server=IND&uid=87479880</div><div class="dsc">Clan details — pass any member UID</div></div></div>
  <div class="ep"><span class="mth">GET</span><div><div class="pth">{bp}/get_search_account_by_keyword?server=IND&keyword=AAWARA</div><div class="dsc">Fuzzy player name search (min 3 chars)</div></div></div>
  <div class="ep"><span class="mth">GET</span><div><div class="pth">{bp}/get_player_pet_info?server=IND&uid=87479880</div><div class="dsc">Equipped pet details: name, level, skills, skin, star status</div></div></div>
  <div class="ep"><span class="mth">GET</span><div><div class="pth">{bp}/get_player_credit_score?server=IND&uid=87479880</div><div class="dsc">Behavior/credit score, reward state, periodic summary stats</div></div></div>
  <div class="ep"><span class="mth">GET</span><div><div class="pth">{bp}/get_player_mmr?server=IND&uid=87479880</div><div class="dsc">Per-gamemode MMR (BR, CS, Hippo) with streak wins and bot points</div></div></div>
  <div class="ep"><span class="mth">GET</span><div><div class="pth">{bp}/get_player_spark_info?server=IND&uid=87479880</div><div class="dsc">Spark companion: state, level, exp, temper, appearance stage</div></div></div>
  <div class="ep"><span class="mth">GET</span><div><div class="pth">{bp}/get_player_ep_history?server=IND&uid=87479880</div><div class="dsc">Past Elite Pass seasons: owned status, badge count, max level</div></div></div>
  <div class="ep"><span class="mth">GET</span><div><div class="pth">{bp}/get_player_occupation?server=IND&uid=87479880</div><div class="dsc">Occupation/weapon-class mastery rankings per game mode and season</div></div></div>
  <div class="ep"><span class="mth">GET</span><div><div class="pth">{bp}/get_player_leaderboard_titles?server=IND&uid=87479880</div><div class="dsc">All leaderboard titles: weapon power, guild war, ranking, CS peak</div></div></div>
  <div class="ep"><span class="mth">GET</span><div><div class="pth">{bp}/get_player_prime_info?server=IND&uid=87479880</div><div class="dsc">Prime membership level, point totals, active privileges list</div></div></div>
  <div class="ep"><span class="mth">GET</span><div><div class="pth">{bp}/get_player_social_tags?server=IND&uid=87479880</div><div class="dsc">Social profile: gender, language, play times, mode preference, battle tags</div></div></div>
  <div class="ep"><span class="mth">GET</span><div><div class="pth">{bp}/get_player_news?server=IND&uid=87479880</div><div class="dsc">Recent in-game activity news (rank ups, purchases, elite pass, bundles)</div></div></div>
  <div class="ep"><span class="mth">GET</span><div><div class="pth">{bp}/get_player_blacklist_status?server=IND&uid=87479880</div><div class="dsc">Blacklist/ban status: reason, type, and duration</div></div></div>
  <div class="ep"><span class="mth">GET</span><div><div class="pth">{bp}/get_player_account_summary?server=IND&uid=87479880</div><div class="dsc">Compact all-in-one summary: identity, all ranks, social, clan, pet, credit, loadout</div></div></div>
  <div class="ep"><span class="mth">GET</span><div><div class="pth">{bp}/get_other_player_skills?server=IND&uid=87479880</div><div class="dsc">ALL owned characters and full skill trees (not just equipped set)</div></div></div>
  <div class="ep"><span class="mth">GET</span><div><div class="pth">{bp}/get_clan_members?server=IND&clan_id=71254597</div><div class="dsc">Full clan roster by clan_id: all members sorted by role and contribution</div></div></div>
  <div class="ep"><span class="mth">GET</span><div><div class="pth">{bp}/download</div><div class="dsc">Download full project as fireapi-main.zip</div></div></div>
</div></body></html>"""
    return html, 200, {"Content-Type": "text/html"}


# ─────────────────────────────────────────────
#  2. GET /server_status
# ─────────────────────────────────────────────

@app.route(f"{BASE_PATH}/server_status", methods=["GET"])
def server_status():
    bp = BASE_PATH
    return jsonify({
        "status": "online",
        "release_version": "OB54",
        "servers": list(accounts.keys()),
        "server_count": len(accounts),
        "endpoints": [
            f"GET {bp}/server_status",
            f"GET {bp}/get_endpoints",
            f"GET {bp}/health",
            f"GET {bp}/get_player_personal_show?server=IND&uid=<uid>",
            f"GET {bp}/get_player_stats?server=IND&uid=<uid>&type=br|cs&mode=CAREER|NORMAL|RANKED",
            f"GET {bp}/get_all_br_stats?server=IND&uid=<uid>",
            f"GET {bp}/get_all_cs_stats?server=IND&uid=<uid>",
            f"GET {bp}/get_player_rank_info?server=IND&uid=<uid>",
            f"GET {bp}/get_player_gallery?server=IND&uid=<uid>",
            f"GET {bp}/get_player_full_stats?server=IND&uid=<uid>",
            f"GET {bp}/get_player_brief_info?server=IND&uid=<uid>[,uid2,...,uid5]",
            f"GET {bp}/get_player_skills?server=IND&uid=<uid>",
            f"GET {bp}/get_past_season_ranking?server=IND&uid=<uid>",
            f"GET {bp}/get_clan_info?server=IND&uid=<uid>",
            f"GET {bp}/get_search_account_by_keyword?server=IND&keyword=<keyword>",
            f"GET {bp}/download",
            f"GET {bp}/get_player_pet_info?server=IND&uid=<uid>",
            f"GET {bp}/get_player_credit_score?server=IND&uid=<uid>",
            f"GET {bp}/get_player_mmr?server=IND&uid=<uid>",
            f"GET {bp}/get_player_spark_info?server=IND&uid=<uid>",
            f"GET {bp}/get_player_ep_history?server=IND&uid=<uid>",
            f"GET {bp}/get_player_occupation?server=IND&uid=<uid>",
            f"GET {bp}/get_player_leaderboard_titles?server=IND&uid=<uid>",
            f"GET {bp}/get_player_prime_info?server=IND&uid=<uid>",
            f"GET {bp}/get_player_social_tags?server=IND&uid=<uid>",
            f"GET {bp}/get_player_news?server=IND&uid=<uid>",
            f"GET {bp}/get_player_blacklist_status?server=IND&uid=<uid>",
            f"GET {bp}/get_player_account_summary?server=IND&uid=<uid>",
            f"GET {bp}/get_other_player_skills?server=IND&uid=<uid>",
            f"GET {bp}/get_clan_members?server=IND&clan_id=<clan_id>",
        ]
    }), 200


# ─────────────────────────────────────────────
#  3. GET /get_endpoints
# ─────────────────────────────────────────────

@app.route(f"{BASE_PATH}/get_endpoints", methods=["GET"])
def get_endpoints():
    bp = BASE_PATH
    return jsonify({
        "status": "ok",
        "total": 30,
        "endpoints": [
            {"method": "GET", "path": f"{bp}/server_status", "params": [], "description": "API status, server list, all endpoint paths"},
            {"method": "GET", "path": f"{bp}/get_endpoints", "params": [], "description": "Structured endpoint documentation"},
            {"method": "GET", "path": f"{bp}/health", "params": [], "description": "Account health per region + last health check report"},
            {"method": "GET", "path": f"{bp}/get_player_personal_show", "params": ["server (default: IND)", "uid (required)", "need_gallery_info (bool, default: false)", "need_blacklist (bool, default: false)", "need_spark_info (bool, default: false)", "call_sign_src (int, default: 7)"], "description": "Full player profile — basicinfo, clan, pet, social info"},
            {"method": "GET", "path": f"{bp}/get_player_stats", "params": ["server (default: IND)", "uid (required)", "type: br|cs (default: br)", "mode: CAREER|NORMAL|RANKED (default: CAREER)"], "description": "BR or CS stats for a single match mode"},
            {"method": "GET", "path": f"{bp}/get_all_br_stats", "params": ["server (default: IND)", "uid (required)"], "description": "All BR stats — CAREER + NORMAL + RANKED in one response (3 parallel requests)"},
            {"method": "GET", "path": f"{bp}/get_all_cs_stats", "params": ["server (default: IND)", "uid (required)"], "description": "All CS stats — CAREER + NORMAL + RANKED in one response (3 parallel requests)"},
            {"method": "GET", "path": f"{bp}/get_player_rank_info", "params": ["server (default: IND)", "uid (required)"], "description": "Quick rank card: BR/CS/Hippo rank, badges, likes, elite pass, last login"},
            {"method": "GET", "path": f"{bp}/get_player_gallery", "params": ["server (default: IND)", "uid (required)"], "description": "Player showcase gallery — outfits, weapon skins, achievements"},
            {"method": "GET", "path": f"{bp}/get_player_full_stats", "params": ["server (default: IND)", "uid (required)"], "description": "Everything at once — profile + all BR + all CS stats (7 parallel requests)"},
            {"method": "GET", "path": f"{bp}/get_player_brief_info", "params": ["server (default: IND)", "uid (required, comma-separated, max 5)"], "description": "Brief profile for 1–5 UIDs in one request"},
            {"method": "GET", "path": f"{bp}/get_player_skills", "params": ["server (default: IND)", "uid (required)"], "description": "Equipped character (avatar), active skill IDs, and pet info"},
            {"method": "GET", "path": f"{bp}/get_past_season_ranking", "params": ["server (default: IND)", "uid (required)"], "description": "Current season rank + peak rank for BR, CS, Hippo"},
            {"method": "GET", "path": f"{bp}/get_clan_info", "params": ["server (default: IND)", "uid (required — any clan member UID)"], "description": "Clan details via member UID — name, level, capacity, captain info"},
            {"method": "GET", "path": f"{bp}/get_search_account_by_keyword", "params": ["server (default: IND)", "keyword (required, min 3 chars)"], "description": "Fuzzy player name search"},
            {"method": "GET", "path": f"{bp}/download", "params": [], "description": "Download the full project source as fireapi-main.zip"},
            {"method": "GET", "path": f"{bp}/get_player_pet_info", "params": ["server (default: IND)", "uid (required)"], "description": "Equipped pet details: name, level, skills, skin, star status"},
            {"method": "GET", "path": f"{bp}/get_player_credit_score", "params": ["server (default: IND)", "uid (required)"], "description": "Behavior/credit score, reward state, periodic summary stats"},
            {"method": "GET", "path": f"{bp}/get_player_mmr", "params": ["server (default: IND)", "uid (required)"], "description": "Per-gamemode MMR (BR Normal/Ranked, CS Normal/Ranked, Hippo Ranked)"},
            {"method": "GET", "path": f"{bp}/get_player_spark_info", "params": ["server (default: IND)", "uid (required)"], "description": "Spark companion: state, level, exp, temper, appearance stage"},
            {"method": "GET", "path": f"{bp}/get_player_ep_history", "params": ["server (default: IND)", "uid (required)"], "description": "Past Elite Pass seasons: owned status, badge count, max level"},
            {"method": "GET", "path": f"{bp}/get_player_occupation", "params": ["server (default: IND)", "uid (required)"], "description": "Occupation/weapon-class mastery rankings per game mode and season"},
            {"method": "GET", "path": f"{bp}/get_player_leaderboard_titles", "params": ["server (default: IND)", "uid (required)"], "description": "All leaderboard titles: weapon power, guild war, ranking, CS peak"},
            {"method": "GET", "path": f"{bp}/get_player_prime_info", "params": ["server (default: IND)", "uid (required)"], "description": "Prime membership level, point totals, and list of active privileges"},
            {"method": "GET", "path": f"{bp}/get_player_social_tags", "params": ["server (default: IND)", "uid (required)"], "description": "Social profile: gender, language, play times, mode preference, battle tags"},
            {"method": "GET", "path": f"{bp}/get_player_news", "params": ["server (default: IND)", "uid (required)"], "description": "Recent in-game activity news (rank ups, purchases, elite pass, bundles)"},
            {"method": "GET", "path": f"{bp}/get_player_blacklist_status", "params": ["server (default: IND)", "uid (required)"], "description": "Blacklist/ban status: reason, type, and duration"},
            {"method": "GET", "path": f"{bp}/get_player_account_summary", "params": ["server (default: IND)", "uid (required)"], "description": "Compact all-in-one summary: identity, all ranks, social, clan, pet, credit, loadout"},
            {"method": "GET", "path": f"{bp}/get_other_player_skills", "params": ["server (default: IND)", "uid (required)"], "description": "ALL owned characters and full skill trees (not just equipped set)"},
            {"method": "GET", "path": f"{bp}/get_clan_members", "params": ["server (default: IND)", "clan_id (required)"], "description": "Full clan roster by clan_id: all members sorted by role and contribution"},
        ]
    }), 200


# ─────────────────────────────────────────────
#  4. GET /health
# ─────────────────────────────────────────────

@app.route(f"{BASE_PATH}/health", methods=["GET"])
def health_endpoint():
    report = get_last_report()
    if not report:
        return jsonify({
            "status": "checking",
            "message": "Health check is running in the background. Retry in ~30 seconds."
        }), 202

    regions = report.get("regions", {})
    ok_statuses = ("ok", "regenerated", "maintenance", "regenerated_maintenance")
    ok_count = sum(1 for r in regions.values() if r.get("final_status") in ok_statuses)
    total = len(regions)

    region_summary = {}
    for region, info in regions.items():
        st = info.get("final_status", "unknown")
        entry = {"uid": info.get("uid"), "status": st}
        if info.get("initial_status") not in ("ok", None):
            entry["initial_issue"] = info["initial_status"]
        region_summary[region] = entry

    return jsonify({
        "status": "ok" if ok_count == total else "degraded",
        "healthy_accounts": ok_count,
        "total_accounts": total,
        "endpoints_verified": report.get("endpoints_ok", False),
        "last_check": report.get("finished_at"),
        "regions": region_summary,
        "endpoint_checks": report.get("endpoint_checks", []),
    }), 200


# ─────────────────────────────────────────────
#  5. GET /get_player_personal_show
# ─────────────────────────────────────────────

@app.route(f"{BASE_PATH}/get_player_personal_show", methods=["GET"])
def get_player_personal_show_endpoint():
    try:
        server = request.args.get("server", "IND").upper()
        uid = _require_uid(request.args.get("uid"))
        need_gallery = request.args.get("need_gallery_info", "false").lower() in ("true", "1", "yes")
        need_blacklist = request.args.get("need_blacklist", "false").lower() in ("true", "1", "yes")
        need_spark = request.args.get("need_spark_info", "false").lower() in ("true", "1", "yes")
        call_sign_src = int(request.args.get("call_sign_src", 7))

        _, major = _auth(server)
        result = get_player_personal_show(major["serverUrl"], major["token"], uid,
                                          need_gallery, call_sign_src, need_blacklist, need_spark)
        if not result:
            return _error(f"No data found for UID {uid}", 404, "PLAYER_NOT_FOUND")

        return app.response_class(
            response=json.dumps({"status": "ok", "data": result,
                                 "meta": {"server": server, "uid": str(uid)}},
                                 indent=2, ensure_ascii=False),
            status=200, mimetype="application/json"
        )
    except ValueError as e:
        return _error(str(e), 400, "INVALID_PARAM")
    except ConnectionError as e:
        return _error(str(e), 401, "AUTH_FAILED")
    except Exception as e:
        print(f"[get_player_personal_show] Error: {e}")
        return _error("Internal server error", 500, "INTERNAL_ERROR")


# ─────────────────────────────────────────────
#  6. GET /get_player_stats
# ─────────────────────────────────────────────

@app.route(f"{BASE_PATH}/get_player_stats", methods=["GET"])
def get_player_stats_endpoint():
    try:
        server = request.args.get("server", "IND").upper()
        uid = _require_uid(request.args.get("uid"))
        gamemode = request.args.get("type", request.args.get("gamemode", "br")).lower()
        matchmode = request.args.get("mode", request.args.get("matchmode", "CAREER")).upper()

        if gamemode not in ("br", "cs"):
            return _error("Parameter 'type' must be 'br' or 'cs'", 400, "INVALID_PARAM")
        if matchmode not in ("CAREER", "NORMAL", "RANKED"):
            return _error("Parameter 'mode' must be CAREER, NORMAL, or RANKED", 400, "INVALID_PARAM")

        _, major = _auth(server)
        stats = get_player_stats(major["token"], major["serverUrl"], gamemode, uid, matchmode)
        if not stats:
            return _error(f"No stats found for UID {uid}", 404, "PLAYER_NOT_FOUND")

        return jsonify({
            "status": "ok", "data": stats,
            "meta": {"server": server, "uid": str(uid), "gamemode": gamemode, "matchmode": matchmode}
        }), 200
    except ValueError as e:
        return _error(str(e), 400, "INVALID_PARAM")
    except ConnectionError as e:
        return _error(str(e), 401, "AUTH_FAILED")
    except Exception as e:
        print(f"[get_player_stats] Error: {e}")
        return _error("Internal server error", 500, "INTERNAL_ERROR")


# ─────────────────────────────────────────────
#  7. GET /get_all_br_stats
# ─────────────────────────────────────────────

@app.route(f"{BASE_PATH}/get_all_br_stats", methods=["GET"])
def get_all_br_stats():
    try:
        server = request.args.get("server", "IND").upper()
        uid = _require_uid(request.args.get("uid"))
        _, major = _auth(server)
        tok, surl = major["token"], major["serverUrl"]

        with concurrent.futures.ThreadPoolExecutor(max_workers=3) as ex:
            fc = ex.submit(get_player_stats, tok, surl, "br", uid, "CAREER")
            fn = ex.submit(get_player_stats, tok, surl, "br", uid, "NORMAL")
            fr = ex.submit(get_player_stats, tok, surl, "br", uid, "RANKED")

        return jsonify({
            "status": "ok",
            "meta": {"server": server, "uid": str(uid), "gamemode": "br"},
            "data": {"career": fc.result(), "normal": fn.result(), "ranked": fr.result()}
        }), 200
    except ValueError as e:
        return _error(str(e), 400, "INVALID_PARAM")
    except ConnectionError as e:
        return _error(str(e), 401, "AUTH_FAILED")
    except Exception as e:
        print(f"[get_all_br_stats] Error: {e}")
        return _error("Internal server error", 500, "INTERNAL_ERROR")


# ─────────────────────────────────────────────
#  8. GET /get_all_cs_stats
# ─────────────────────────────────────────────

@app.route(f"{BASE_PATH}/get_all_cs_stats", methods=["GET"])
def get_all_cs_stats():
    try:
        server = request.args.get("server", "IND").upper()
        uid = _require_uid(request.args.get("uid"))
        _, major = _auth(server)
        tok, surl = major["token"], major["serverUrl"]

        with concurrent.futures.ThreadPoolExecutor(max_workers=3) as ex:
            fc = ex.submit(get_player_stats, tok, surl, "cs", uid, "CAREER")
            fn = ex.submit(get_player_stats, tok, surl, "cs", uid, "NORMAL")
            fr = ex.submit(get_player_stats, tok, surl, "cs", uid, "RANKED")

        return jsonify({
            "status": "ok",
            "meta": {"server": server, "uid": str(uid), "gamemode": "cs"},
            "data": {"career": fc.result(), "normal": fn.result(), "ranked": fr.result()}
        }), 200
    except ValueError as e:
        return _error(str(e), 400, "INVALID_PARAM")
    except ConnectionError as e:
        return _error(str(e), 401, "AUTH_FAILED")
    except Exception as e:
        print(f"[get_all_cs_stats] Error: {e}")
        return _error("Internal server error", 500, "INTERNAL_ERROR")


# ─────────────────────────────────────────────
#  9. GET /get_player_rank_info
# ─────────────────────────────────────────────

@app.route(f"{BASE_PATH}/get_player_rank_info", methods=["GET"])
def get_player_rank_info():
    try:
        server = request.args.get("server", "IND").upper()
        uid = _require_uid(request.args.get("uid"))
        _, major = _auth(server)
        profile = get_player_personal_show(major["serverUrl"], major["token"], uid)
        if not profile:
            return _error(f"No data found for UID {uid}", 404, "PLAYER_NOT_FOUND")

        b = profile.get("basicinfo", {})
        return jsonify({
            "status": "ok",
            "data": {
                "accountid": b.get("accountid"),
                "nickname": b.get("nickname"),
                "region": b.get("region"),
                "level": b.get("level"),
                "br_rank": b.get("rank"),
                "br_ranking_points": b.get("rankingpoints"),
                "br_max_rank": b.get("maxrank"),
                "cs_rank": b.get("csrank"),
                "cs_ranking_points": b.get("csrankingpoints"),
                "cs_max_rank": b.get("csmaxrank"),
                "hippo_rank": b.get("hipporank"),
                "hippo_ranking_points": b.get("hipporankingpoints"),
                "badge_count": b.get("badgecnt"),
                "badge_id": b.get("badgeid"),
                "liked": b.get("liked"),
                "has_elite_pass": b.get("haselitepass"),
                "season_id": b.get("seasonid"),
                "last_login_at": b.get("lastloginat"),
                "title": b.get("title"),
            },
            "meta": {"server": server, "uid": str(uid)}
        }), 200
    except ValueError as e:
        return _error(str(e), 400, "INVALID_PARAM")
    except ConnectionError as e:
        return _error(str(e), 401, "AUTH_FAILED")
    except Exception as e:
        print(f"[get_player_rank_info] Error: {e}")
        return _error("Internal server error", 500, "INTERNAL_ERROR")


# ─────────────────────────────────────────────
#  10. GET /get_player_gallery
# ─────────────────────────────────────────────

@app.route(f"{BASE_PATH}/get_player_gallery", methods=["GET"])
def get_player_gallery():
    try:
        server = request.args.get("server", "IND").upper()
        uid = _require_uid(request.args.get("uid"))
        _, major = _auth(server)
        profile = get_player_personal_show(major["serverUrl"], major["token"], uid,
                                           need_gallery_info=True)
        if not profile:
            return _error(f"No data found for UID {uid}", 404, "PLAYER_NOT_FOUND")

        b = profile.get("basicinfo", {})
        p = profile.get("profileinfo", {})
        s = profile.get("socialinfo", {})
        return jsonify({
            "status": "ok",
            "data": {
                "accountid": b.get("accountid"),
                "nickname": b.get("nickname"),
                "gallery_info": profile.get("galleryinfo"),
                "profile_info": p,
                "social_info": s,
                "equipped_skills": p.get("equipedskills", []),
                "weapon_skin_shows": b.get("weaponskinshows", []),
            },
            "meta": {"server": server, "uid": str(uid)}
        }), 200
    except ValueError as e:
        return _error(str(e), 400, "INVALID_PARAM")
    except ConnectionError as e:
        return _error(str(e), 401, "AUTH_FAILED")
    except Exception as e:
        print(f"[get_player_gallery] Error: {e}")
        return _error("Internal server error", 500, "INTERNAL_ERROR")


# ─────────────────────────────────────────────
#  11. GET /get_player_full_stats
# ─────────────────────────────────────────────

@app.route(f"{BASE_PATH}/get_player_full_stats", methods=["GET"])
def get_player_full_stats():
    try:
        server = request.args.get("server", "IND").upper()
        uid = _require_uid(request.args.get("uid"))
        _, major = _auth(server)
        tok, surl = major["token"], major["serverUrl"]

        with concurrent.futures.ThreadPoolExecutor(max_workers=7) as ex:
            fp   = ex.submit(get_player_personal_show, surl, tok, uid)
            fbrc = ex.submit(get_player_stats, tok, surl, "br", uid, "CAREER")
            fbrn = ex.submit(get_player_stats, tok, surl, "br", uid, "NORMAL")
            fbrr = ex.submit(get_player_stats, tok, surl, "br", uid, "RANKED")
            fcsc = ex.submit(get_player_stats, tok, surl, "cs", uid, "CAREER")
            fcsn = ex.submit(get_player_stats, tok, surl, "cs", uid, "NORMAL")
            fcsr = ex.submit(get_player_stats, tok, surl, "cs", uid, "RANKED")

        profile = fp.result()
        if not profile:
            return _error(f"No data found for UID {uid}", 404, "PLAYER_NOT_FOUND")

        return jsonify({
            "status": "ok",
            "data": {
                "profile": profile,
                "br_career_stats": fbrc.result(),
                "br_normal_stats": fbrn.result(),
                "br_ranked_stats": fbrr.result(),
                "cs_career_stats": fcsc.result(),
                "cs_normal_stats": fcsn.result(),
                "cs_ranked_stats": fcsr.result(),
            },
            "meta": {"server": server, "uid": str(uid)}
        }), 200
    except ValueError as e:
        return _error(str(e), 400, "INVALID_PARAM")
    except ConnectionError as e:
        return _error(str(e), 401, "AUTH_FAILED")
    except Exception as e:
        print(f"[get_player_full_stats] Error: {e}")
        return _error("Internal server error", 500, "INTERNAL_ERROR")


# ─────────────────────────────────────────────
#  12. GET /get_player_brief_info
# ─────────────────────────────────────────────

@app.route(f"{BASE_PATH}/get_player_brief_info", methods=["GET"])
def get_player_brief_info():
    try:
        server = request.args.get("server", "IND").upper()
        uid_raw = request.args.get("uid", "").strip()
        if not uid_raw:
            return _error("Missing required parameter: uid", 400, "INVALID_PARAM")

        uid_list = [u.strip() for u in uid_raw.split(",") if u.strip()]
        if not uid_list:
            return _error("No valid UIDs provided", 400, "INVALID_PARAM")
        if len(uid_list) > 5:
            return _error("Maximum 5 UIDs per request", 400, "INVALID_PARAM")
        for u in uid_list:
            if not u.isdigit() or int(u) <= 0:
                return _error(f"Invalid UID: {u}", 400, "INVALID_PARAM")

        uids = [int(u) for u in uid_list]
        _, major = _auth(server)
        tok, surl = major["token"], major["serverUrl"]

        def fetch_brief(uid_val):
            profile = get_player_personal_show(surl, tok, uid_val)
            if not profile:
                return None
            return get_player_brief_info_from_profile(profile)

        with concurrent.futures.ThreadPoolExecutor(max_workers=5) as ex:
            futures = {ex.submit(fetch_brief, u): u for u in uids}
            results = [f.result() for f in concurrent.futures.as_completed(futures)
                       if f.result() is not None]

        return jsonify({
            "status": "ok",
            "data": results,
            "meta": {"server": server, "uids": uids, "found": len(results)}
        }), 200
    except ValueError as e:
        return _error(str(e), 400, "INVALID_PARAM")
    except ConnectionError as e:
        return _error(str(e), 401, "AUTH_FAILED")
    except Exception as e:
        print(f"[get_player_brief_info] Error: {e}")
        return _error("Internal server error", 500, "INTERNAL_ERROR")


# ─────────────────────────────────────────────
#  13. GET /get_player_skills
# ─────────────────────────────────────────────

@app.route(f"{BASE_PATH}/get_player_skills", methods=["GET"])
def get_player_skills():
    try:
        server = request.args.get("server", "IND").upper()
        uid = _require_uid(request.args.get("uid"))
        _, major = _auth(server)
        profile = get_player_personal_show(major["serverUrl"], major["token"], uid)
        if not profile:
            return _error(f"No data found for UID {uid}", 404, "PLAYER_NOT_FOUND")

        skills = get_player_skills_from_profile(profile)
        return jsonify({
            "status": "ok", "data": skills,
            "meta": {"server": server, "uid": str(uid)}
        }), 200
    except ValueError as e:
        return _error(str(e), 400, "INVALID_PARAM")
    except ConnectionError as e:
        return _error(str(e), 401, "AUTH_FAILED")
    except Exception as e:
        print(f"[get_player_skills] Error: {e}")
        return _error("Internal server error", 500, "INTERNAL_ERROR")


# ─────────────────────────────────────────────
#  14. GET /get_past_season_ranking
# ─────────────────────────────────────────────

@app.route(f"{BASE_PATH}/get_past_season_ranking", methods=["GET"])
def get_past_season_ranking_endpoint():
    try:
        server = request.args.get("server", "IND").upper()
        uid = _require_uid(request.args.get("uid"))
        _, major = _auth(server)
        tok, surl = major["token"], major["serverUrl"]

        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as ex:
            fs = ex.submit(get_past_season_ranking, surl, tok, uid)
            fp = ex.submit(get_player_personal_show, surl, tok, uid)

        profile = fp.result()
        if not profile:
            return _error(f"No data found for UID {uid}", 404, "PLAYER_NOT_FOUND")

        b = profile.get("basicinfo", {})
        result = {
            "accountid": b.get("accountid"),
            "nickname": b.get("nickname"),
            "current_season_id": b.get("seasonid"),
            "br": {
                "current_rank": b.get("rank"),
                "current_rank_points": b.get("rankingpoints"),
                "peak_rank": b.get("maxrank"),
            },
            "cs": {
                "current_rank": b.get("csrank"),
                "current_rank_points": b.get("csrankingpoints"),
                "peak_rank": b.get("csmaxrank"),
            },
            "hippo": {
                "current_rank": b.get("hipporank"),
                "current_rank_points": b.get("hipporankingpoints"),
            },
            "cs_peak_tournament_rank": b.get("cspeaktournamentrankpos"),
            "past_season_data": fs.result(),
        }
        return jsonify({"status": "ok", "data": result, "meta": {"server": server, "uid": str(uid)}}), 200
    except ValueError as e:
        return _error(str(e), 400, "INVALID_PARAM")
    except ConnectionError as e:
        return _error(str(e), 401, "AUTH_FAILED")
    except Exception as e:
        print(f"[get_past_season_ranking] Error: {e}")
        return _error("Internal server error", 500, "INTERNAL_ERROR")


# ─────────────────────────────────────────────
#  15. GET /get_clan_info
# ─────────────────────────────────────────────

@app.route(f"{BASE_PATH}/get_clan_info", methods=["GET"])
def get_clan_info_endpoint():
    try:
        server = request.args.get("server", "IND").upper()
        uid = _require_uid(request.args.get("uid"))
        _, major = _auth(server)

        profile = get_player_personal_show(major["serverUrl"], major["token"], uid)
        if not profile:
            return _error(f"No data found for UID {uid}", 404, "PLAYER_NOT_FOUND")

        clan_basic = profile.get("clanbasicinfo", {})
        clan_id = clan_basic.get("clanid")
        if not clan_id:
            return _error(f"Player {uid} is not in a clan", 404, "NO_CLAN")

        clan_data = get_clan_info(major["serverUrl"], major["token"], int(clan_id))
        captain = profile.get("captainbasicinfo", {})

        result = {
            "clan_id": clan_basic.get("clanid"),
            "clan_name": clan_basic.get("clanname"),
            "clan_level": clan_basic.get("clanlevel"),
            "capacity": clan_basic.get("capacity"),
            "member_count": clan_basic.get("membernum"),
            "captain_id": clan_basic.get("captainid"),
            "captain_nickname": captain.get("nickname"),
            "captain_level": captain.get("level"),
            "captain_br_rank": captain.get("rank"),
            "captain_cs_rank": captain.get("csrank"),
            "full_clan_data": clan_data,
        }
        return jsonify({"status": "ok", "data": result, "meta": {"server": server, "via_uid": str(uid)}}), 200
    except ValueError as e:
        return _error(str(e), 400, "INVALID_PARAM")
    except ConnectionError as e:
        return _error(str(e), 401, "AUTH_FAILED")
    except Exception as e:
        print(f"[get_clan_info] Error: {e}")
        return _error("Internal server error", 500, "INTERNAL_ERROR")


# ─────────────────────────────────────────────
#  16. GET /get_search_account_by_keyword
# ─────────────────────────────────────────────

@app.route(f"{BASE_PATH}/get_search_account_by_keyword", methods=["GET"])
def get_search_account_by_keyword_endpoint():
    try:
        server = request.args.get("server", "IND").upper()
        keyword = request.args.get("keyword", "").strip()

        if not keyword:
            return _error("Missing required parameter: keyword", 400, "INVALID_PARAM")
        if len(keyword) < 3:
            return _error("keyword must be at least 3 characters", 400, "INVALID_PARAM")
        if server not in accounts:
            return _error(f"Invalid server '{server}'. Available: {list(accounts.keys())}", 400, "INVALID_PARAM")

        _, major = _auth(server)
        result = search_account_by_keyword(major["serverUrl"], major["token"], keyword)
        return app.response_class(
            response=json.dumps({"status": "ok", "data": result,
                                 "meta": {"server": server, "keyword": keyword}},
                                 indent=2, ensure_ascii=False),
            status=200, mimetype="application/json"
        )
    except ValueError as e:
        return _error(str(e), 400, "INVALID_PARAM")
    except ConnectionError as e:
        return _error(str(e), 401, "AUTH_FAILED")
    except Exception as e:
        print(f"[get_search_account_by_keyword] Error: {e}")
        return _error("Internal server error", 500, "INTERNAL_ERROR")


# ─────────────────────────────────────────────
#  GET /download — Project ZIP
# ─────────────────────────────────────────────

_SKIP_DIRS = {"__pycache__", ".git", "results", ".pythonlibs", "node_modules"}
_SKIP_EXTS = {".pyc", ".pyo", ".log"}


@app.route(f"{BASE_PATH}/download", methods=["GET"])
def download_project():
    base = os.path.dirname(os.path.abspath(__file__))
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for root, dirs, files in os.walk(base):
            dirs[:] = [d for d in dirs if d not in _SKIP_DIRS]
            for fname in files:
                ext = os.path.splitext(fname)[1]
                if ext in _SKIP_EXTS:
                    continue
                full_path = os.path.join(root, fname)
                arcname = os.path.join("fireapi-main", os.path.relpath(full_path, base))
                zf.write(full_path, arcname)
    buf.seek(0)
    return send_file(buf, mimetype="application/zip", as_attachment=True,
                     download_name="fireapi-main.zip")




# ─────────────────────────────────────────────
#  Error handlers
# ─────────────────────────────────────────────

@app.errorhandler(404)
def not_found(e):
    return jsonify({"status": "error", "error": "NOT_FOUND",
                    "message": "Endpoint not found. See /server_status for all available routes."}), 404


@app.errorhandler(405)
def method_not_allowed(e):
    return jsonify({"status": "error", "error": "METHOD_NOT_ALLOWED",
                    "message": "Method not allowed on this endpoint."}), 405


@app.errorhandler(500)
def internal_error(e):
    return jsonify({"status": "error", "error": "INTERNAL_ERROR",
                    "message": "Internal server error."}), 500


# ─────────────────────────────────────────────
#  Entry point
# ─────────────────────────────────────────────

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 8000))
    app.run(debug=False, host="0.0.0.0", port=port)
