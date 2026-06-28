# 🔥 Free Fire Info API — OB54 | 32 Endpoints

A Flask REST API that queries Free Fire player data via the game's internal protobuf protocol.
**Deploy-ready for both Vercel (serverless) and Railway (persistent).**

---

## Quick Start

```bash
pip install -r requirements.txt
python app.py
# → http://localhost:5000
```

---

## Deploy to Vercel

```bash
npm i -g vercel
vercel --prod
```
- Entry point: `wsgi.py` → `handler = app`  
- Config: `vercel.json` (maxDuration 60s)  
- Background health-check thread **auto-disabled** on Vercel (`VERCEL` env var)

## Deploy to Railway

```bash
npm i -g @railway/cli
railway login && railway init && railway up
```
- `Procfile`: `web: python app.py`  
- `railway.json`: auto-restart on failure  
- `PORT` env var injected automatically by Railway

---

## All 32 Endpoints

| # | Endpoint | Required Params |
|---|----------|-----------------|
| 1 | `GET /server_status` | — |
| 2 | `GET /get_player_personal_show` | server, uid |
| 3 | `GET /get_player_stats` | server, uid, type (br/cs), mode (CAREER/RANKED/NORMAL) |
| 4 | `GET /get_all_br_stats` | server, uid |
| 5 | `GET /get_all_cs_stats` | server, uid |
| 6 | `GET /get_player_rank_info` | server, uid |
| 7 | `GET /get_player_gallery` | server, uid |
| 8 | `GET /get_player_brief_info` | server, uid (comma-sep, max 5) |
| 9 | `GET /get_search_account_by_keyword` | server, keyword |
| 10 | `GET /get_player_pet_info` | server, uid |
| 11 | `GET /get_player_credit_score` | server, uid |
| 12 | `GET /get_player_mmr` | server, uid |
| 13 | `GET /get_player_spark_info` | server, uid |
| 14 | `GET /get_player_ep_history` | server, uid |
| 15 | `GET /get_player_occupation` | server, uid |
| 16 | `GET /get_player_leaderboard_titles` | server, uid |
| 17 | `GET /get_player_prime_info` | server, uid |
| 18 | `GET /get_player_social_tags` | server, uid |
| 19 | `GET /get_player_news` | server, uid |
| 20 | `GET /get_player_blacklist_status` | server, uid |
| 21 | `GET /get_player_account_summary` | server, uid |
| 22 | `GET /get_player_skills` | server, uid |
| 23 | `GET /get_past_season_ranking` | server, uid |
| 24 | `GET /get_clan_info` | server, uid (any clan member) |
| 25 | `GET /get_player_full_stats` | server, uid |
| 26 | `GET /get_other_player_skills` | server, uid *(404 on IND — game-server limit)* |
| 27 | `GET /get_clan_members` | server, clan_id *(404 on IND — game-server limit)* |
| 28 | `GET /get_endpoints` | — |
| 29 | `GET /health` | — |
| 30 | `GET /download` | — |

### Quick examples
```bash
curl "http://localhost:5000/get_player_personal_show?server=IND&uid=87479880"
curl "http://localhost:5000/get_all_br_stats?server=IND&uid=87479880"
curl "http://localhost:5000/get_player_full_stats?server=IND&uid=87479880"
curl "http://localhost:5000/server_status"
```

---

## Supported Servers / Regions

`IND` · `SG` · `BR` · `US` · `VN` · `TH` · `ID` · `ME` · `PK` · `CIS` · `BD` · `RU` · `TW`

---

## Bug Fixes Applied (vs. upstream)

| Bug | Fix |
|-----|-----|
| `ValueError: BASE_PATH cannot be empty` | `BASE_PATH = os.environ.get("BASE_PATH","").rstrip("/")` |
| `TypeError: need_gallery / need_spark` | Fixed to `need_gallery_info` / `need_spark_info` in `extras_blueprint.py` |
| `protobuf==7.34.1` breaks compiled protos | Pinned to `protobuf==6.33.1` |
| Background thread crash on Vercel | Disabled when `VERCEL` env var is set |

---

## Requirements

```
Flask
Flask-Cors
protobuf==6.33.1    ← do NOT upgrade to 7.x
pycryptodome==3.20.0
requests
```

---

## Project Structure

```
freefireinfoapiob54/
├── app.py                          # Main Flask app — 32 endpoints
├── wsgi.py                         # Vercel WSGI entry point
├── vercel.json                     # Vercel config (maxDuration 60s)
├── Procfile                        # Railway / Heroku: web: python app.py
├── railway.json                    # Railway restart policy
├── requirements.txt
├── Configuration/
│   ├── AccountConfiguration.json  # Add your game accounts here
│   └── APIConfiguration.py
├── Api/
│   ├── Account.py   InGame.py   Extra.py
│   ├── Skills.py                   # GetOtherPlayerSkills
│   ├── Clan.py                     # GetClanBasicInfoWithMemberList
│   └── PlayerExtras.py             # Pet, credit, MMR, spark, EP, etc.
├── Routes/
│   └── extras_blueprint.py         # /get_player_pet_info … routes
├── HealthCheck/
├── Proto/compiled/
└── Utilities/until.py
```

---

## Test Results — UID 87479880 (IND)

Tested 2026-06-28 · **30/32 passed**

| Result | Count | Note |
|--------|-------|------|
| ✅ Pass | 30 | All player/stats/clan endpoints working |
| ❌ Game-server 404 | 2 | `get_other_player_skills`, `get_clan_members` — IND server doesn't expose these RPCs |
