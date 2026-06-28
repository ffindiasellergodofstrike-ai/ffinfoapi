"""
HealthCheck.py
Automatically detects banned/broken accounts, regenerates them (up to 3 times),
verifies all endpoints, and reports final status.
Can be imported by app.py or run standalone: python HealthCheck.py
"""

import sys
import os
import json
import time
import threading
from datetime import datetime

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CONFIG_PATH = os.path.join(BASE_DIR, "Configuration", "AccountConfiguration.json")

# Vercel's filesystem is read-only — use /tmp for logs there; local/Railway use project results/
_RESULTS_DIR = "/tmp/fireapi_results" if os.environ.get("VERCEL") else os.path.join(BASE_DIR, "results")
LOG_PATH = os.path.join(_RESULTS_DIR, "health_log.json")

try:
    os.makedirs(_RESULTS_DIR, exist_ok=True)
except OSError:
    pass  # read-only filesystem — logging will be skipped

# Add BASE_DIR to path so we can import project modules
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from Api.Account import get_garena_token, get_major_login
from Api.InGame import get_player_personal_show
from Additional.GenerateAccounts import register

ALL_REGIONS = ['IND', 'SG', 'RU', 'ID', 'TW', 'US', 'VN', 'TH', 'ME', 'PK', 'CIS', 'BR', 'BD']

# Test UID known to exist in IND server — used only to probe if auth + game connection works
_TEST_UID = 87479880

# ─────────────────────────────────────────────
#  Account health tests
# ─────────────────────────────────────────────

def _test_garena(uid, password):
    """Returns (access_token, open_id) or (None, reason_string)."""
    result = get_garena_token(uid, password)
    if not result:
        return None, "garena_timeout_or_network"
    if "error" in result:
        desc = result.get("error_description", result.get("error", "unknown"))
        return None, f"garena_error: {desc}"
    token = result.get("access_token")
    oid = result.get("open_id") or result.get("openId") or result.get("openid")
    if not token or not oid:
        return None, f"garena_missing_fields: {list(result.keys())}"
    return (token, oid), None


def _test_major(access_token, open_id):
    """Returns major_data or (None, reason)."""
    result = get_major_login(access_token, open_id)
    if not result:
        return None, "major_login_failed"
    # queueInfo means the game server is under maintenance — credentials are fine
    if not result.get("token"):
        if result.get("queueInfo") or result.get("queue_info"):
            return None, "maintenance"
        return None, f"major_no_token: {list(result.keys())}"
    return result, None


# Reasons that mean the account itself is bad → trigger regeneration
_REGEN_REASONS = {
    "garena_timeout_or_network",
    "major_login_failed",
}
# Garena error strings that indicate a banned / invalidated credential
_GARENA_BAN_KEYWORDS = ("banned", "invalid", "revoked", "disabled", "expired")


def _is_regen_needed(reason: str) -> bool:
    """True if the failure is due to a bad account (not server maintenance)."""
    if reason in _REGEN_REASONS:
        return True
    if reason.startswith("garena_error:"):
        desc = reason.lower()
        return any(kw in desc for kw in _GARENA_BAN_KEYWORDS)
    if reason.startswith("garena_missing_fields:"):
        return True
    return False


def check_account(uid, password, region):
    """
    Full account health check.
    Returns dict: {ok, uid, reason, token, server_url, maintenance}
    """
    garena_result, err = _test_garena(uid, password)
    if err:
        return {"ok": False, "uid": uid, "reason": err, "maintenance": False}

    access_token, open_id = garena_result
    major, err = _test_major(access_token, open_id)
    if err:
        is_maint = err == "maintenance"
        return {"ok": False, "uid": uid, "reason": err,
                "maintenance": is_maint}

    return {
        "ok": True,
        "uid": uid,
        "reason": "ok",
        "token": major.get("token"),
        "server_url": major.get("serverUrl"),
        "maintenance": False,
    }


# ─────────────────────────────────────────────
#  Regeneration
# ─────────────────────────────────────────────

def regenerate_account_for_region(region, max_tries=3):
    """
    Attempts to register a fresh guest account for the region.
    Returns (uid, password) on success, (None, None) on failure.
    """
    for attempt in range(1, max_tries + 1):
        print(f"  [{region}] Regenerating account (attempt {attempt}/{max_tries})...")
        uid, password = register(region)
        if uid and password:
            print(f"  [{region}] ✅ New account registered — UID: {uid}")
            return uid, password
        time.sleep(2)
    print(f"  [{region}] ❌ All {max_tries} regeneration attempts failed")
    return None, None


# ─────────────────────────────────────────────
#  Endpoint verification
# ─────────────────────────────────────────────

def verify_endpoints(accounts):
    """
    Tests key endpoints on one working server.
    Returns list of {endpoint, ok, error}.
    """
    results = []

    # Find a working server
    working = None
    for region, creds in accounts.items():
        status = check_account(creds["uid"], creds["password"], region)
        if status["ok"]:
            working = (region, status["token"], status["server_url"])
            break

    if not working:
        return [{"endpoint": "ALL", "ok": False, "error": "No working accounts to test"}]

    region, token, server_url = working

    # Test: get_player_personal_show
    try:
        data = get_player_personal_show(server_url, token, _TEST_UID)
        results.append({
            "endpoint": "GetPlayerPersonalShow",
            "ok": bool(data and data.get("basicinfo")),
            "server": region,
        })
    except Exception as ex:
        results.append({"endpoint": "GetPlayerPersonalShow", "ok": False, "error": str(ex)})

    return results


# ─────────────────────────────────────────────
#  Main health check routine
# ─────────────────────────────────────────────

def run_health_check(accounts_store: dict, max_regen_tries: int = 3) -> dict:
    """
    Full health check + auto-fix cycle.

    accounts_store: mutable dict (region → {uid, password}) — UPDATED IN PLACE
    Returns a status report dict.
    """
    report = {
        "started_at": datetime.utcnow().isoformat() + "Z",
        "regions": {},
        "endpoints_ok": False,
    }

    print("\n" + "=" * 60)
    print("FireAPI Health Check — " + report["started_at"])
    print("=" * 60)

    changed = False

    for region in ALL_REGIONS:
        creds = accounts_store.get(region)
        region_report = {"region": region}

        if not creds:
            print(f"[{region}] ⚠️  No credentials — will generate")
            region_report["initial_status"] = "missing"
            status = {"ok": False, "reason": "missing"}
        else:
            print(f"[{region}] Checking UID {creds['uid']}...")
            status = check_account(creds["uid"], creds["password"], region)
            region_report["initial_status"] = status["reason"]

        if status["ok"]:
            print(f"[{region}] ✅ Account OK")
            region_report["final_status"] = "ok"
            region_report["uid"] = creds["uid"] if creds else status.get("uid")

        elif status.get("maintenance"):
            # Server is under game maintenance — credentials are fine, nothing to fix
            print(f"[{region}] 🔧 Server under maintenance (account credentials OK)")
            region_report["final_status"] = "maintenance"
            region_report["uid"] = creds["uid"] if creds else status.get("uid")

        elif not _is_regen_needed(status["reason"]):
            # Unknown failure that isn't credential-related — don't wipe good account
            print(f"[{region}] ⚠️  Non-credential failure: {status['reason']} — keeping account")
            region_report["final_status"] = "unknown_error"
            region_report["uid"] = creds["uid"] if creds else None

        else:
            print(f"[{region}] ❌ Account bad ({status['reason']}) — regenerating")

            success = False
            for attempt in range(1, max_regen_tries + 1):
                print(f"[{region}]   Regeneration attempt {attempt}/{max_regen_tries}...")
                uid, password = register(region)
                if uid and password:
                    new_status = check_account(uid, password, region)
                    if new_status["ok"]:
                        accounts_store[region] = {"uid": uid, "password": password}
                        changed = True
                        print(f"[{region}] ✅ Regenerated & verified (UID: {uid})")
                        region_report["final_status"] = "regenerated"
                        region_report["uid"] = uid
                        success = True
                        break
                    elif new_status.get("maintenance"):
                        print(f"[{region}]   Server in maintenance — keeping new account anyway")
                        accounts_store[region] = {"uid": uid, "password": password}
                        changed = True
                        region_report["final_status"] = "regenerated_maintenance"
                        region_report["uid"] = uid
                        success = True
                        break
                    else:
                        print(f"[{region}]   New account check failed: {new_status['reason']}")
                else:
                    print(f"[{region}]   Registration API returned no UID")
                time.sleep(2)

            if not success:
                print(f"[{region}] ❌ Could not recover after {max_regen_tries} attempts")
                region_report["final_status"] = "failed"
                region_report["uid"] = creds["uid"] if creds else None

        report["regions"][region] = region_report

    # Save updated config if anything changed
    if changed:
        _save_config(accounts_store)
        print("\n✅ AccountConfiguration.json updated with new accounts")

    # Verify endpoints
    print("\n--- Verifying endpoints ---")
    ep_results = verify_endpoints(accounts_store)
    report["endpoint_checks"] = ep_results
    report["endpoints_ok"] = all(r["ok"] for r in ep_results)
    for ep in ep_results:
        mark = "✅" if ep["ok"] else "❌"
        print(f"  {mark} {ep['endpoint']} — {'ok' if ep['ok'] else ep.get('error','failed')}")

    # Summary
    ok_count = sum(1 for r in report["regions"].values() if r["final_status"] in ("ok", "regenerated"))
    total = len(ALL_REGIONS)
    print(f"\nSummary: {ok_count}/{total} regions healthy | Endpoints: {'✅' if report['endpoints_ok'] else '❌'}")

    report["finished_at"] = datetime.utcnow().isoformat() + "Z"
    report["healthy_count"] = ok_count
    report["total_count"] = total

    # Write log
    _write_log(report)

    return report


def _save_config(accounts_store: dict):
    """Persist accounts_store to AccountConfiguration.json."""
    with open(CONFIG_PATH, "w") as f:
        json.dump(accounts_store, f, indent=4)


def _write_log(report: dict):
    """Append the report to the health log file."""
    logs = []
    if os.path.exists(LOG_PATH):
        try:
            with open(LOG_PATH) as f:
                logs = json.load(f)
        except Exception:
            logs = []
    logs.insert(0, report)
    logs = logs[:50]  # keep last 50 runs
    with open(LOG_PATH, "w") as f:
        json.dump(logs, f, indent=2)


# ─────────────────────────────────────────────
#  Background scheduler (used by app.py)
# ─────────────────────────────────────────────

_last_report: dict = {}
_check_lock = threading.Lock()


def start_background_health_check(accounts_store: dict, interval_seconds: int = 3600):
    """
    Runs an immediate health check, then repeats every interval_seconds.
    accounts_store is mutated in place when accounts are regenerated.
    """
    def loop():
        global _last_report
        while True:
            with _check_lock:
                try:
                    report = run_health_check(accounts_store)
                    _last_report = report
                except Exception as ex:
                    print(f"[HealthCheck] Unexpected error: {ex}")
                    _last_report = {"error": str(ex)}
            time.sleep(interval_seconds)

    t = threading.Thread(target=loop, daemon=True)
    t.start()
    return t


def get_last_report() -> dict:
    return _last_report


# ─────────────────────────────────────────────
#  Standalone entry point
# ─────────────────────────────────────────────

if __name__ == "__main__":
    try:
        with open(CONFIG_PATH) as f:
            accounts = json.load(f)
    except Exception:
        accounts = {}

    report = run_health_check(accounts)

    ok = report.get("healthy_count", 0)
    total = report.get("total_count", len(ALL_REGIONS))
    ep_ok = report.get("endpoints_ok", False)

    print("\n" + "=" * 60)
    if ok == total and ep_ok:
        print(f"🎉 All {total} accounts healthy and endpoints working!")
    else:
        print(f"⚠️  {ok}/{total} accounts healthy | Endpoints: {'✅' if ep_ok else '❌'}")
    print("=" * 60)
