"""
Api/PlayerExtras.py
Derived player-data endpoints — all extracted from GetPlayerPersonalShow response.
No additional RPC calls needed; these parse fields already returned by the existing endpoint.
"""

import json


# ─────────────────────────────────────────────
#  Pet info
# ─────────────────────────────────────────────

def get_player_pet_from_profile(profile: dict) -> dict:
    """Extract equipped pet details from a full personal-show profile."""
    b = profile.get("basicinfo", {})
    pet = profile.get("petinfo", {})
    return {
        "accountid": b.get("accountid"),
        "nickname": b.get("nickname"),
        "pet": {
            "id": pet.get("id"),
            "name": pet.get("name"),
            "level": pet.get("level"),
            "exp": pet.get("exp"),
            "is_selected": pet.get("isselected"),
            "skin_id": pet.get("skinid"),
            "selected_skill_id": pet.get("selectedskillid"),
            "actions": pet.get("actions", []),
            "skills": [
                {
                    "pet_id": s.get("petid"),
                    "skill_id": s.get("skillid"),
                    "skill_level": s.get("skilllevel"),
                }
                for s in pet.get("skills", [])
            ],
            "is_marked_star": pet.get("ismarkedstar"),
            "end_time": pet.get("endtime"),
        } if pet else None,
    }


# ─────────────────────────────────────────────
#  Credit score
# ─────────────────────────────────────────────

def get_player_credit_score_from_profile(profile: dict) -> dict:
    """Extract credit score / behavior system data."""
    b = profile.get("basicinfo", {})
    cs = profile.get("creditscoreinfo", {})
    return {
        "accountid": b.get("accountid"),
        "nickname": b.get("nickname"),
        "credit_score": cs.get("creditscore"),
        "is_initialized": cs.get("isinit"),
        "reward_state": cs.get("rewardstate"),
        "periodic_summary_like_count": cs.get("periodicsummarylikecnt"),
        "periodic_summary_illegal_count": cs.get("periodicsummaryillegalcnt"),
        "weekly_match_count": cs.get("weeklymatchcnt"),
        "summary_start_time": cs.get("periodicsummarystarttime"),
        "summary_end_time": cs.get("periodicsummaryendtime"),
        "summary_level": cs.get("periodicsummarylevel"),
    }


# ─────────────────────────────────────────────
#  MMR info
# ─────────────────────────────────────────────

_GAMEMODE_NAMES = {
    0: "unknown",
    1: "br_normal",
    2: "br_ranked",
    4: "clash_squad_normal",
    5: "clash_squad_ranked",
    6: "cs_ranked_alt",
    15: "clash_squad",
    18: "lone_wolf",
    22: "craftland",
    24: "hippo_ranked",
    29: "br_ranked_duo",
}


def get_player_mmr_from_profile(profile: dict) -> dict:
    """Extract per-gamemode MMR ratings."""
    b = profile.get("basicinfo", {})
    mmr_list = profile.get("mmrlist", [])
    return {
        "accountid": b.get("accountid"),
        "nickname": b.get("nickname"),
        "mmr_by_mode": [
            {
                "gamemode_id": entry.get("gamemode"),
                "gamemode_name": _GAMEMODE_NAMES.get(entry.get("gamemode", 0), "unknown"),
                "mmr": entry.get("mmr"),
                "bot_point": entry.get("botpoint"),
                "streak_wins": entry.get("streakwins"),
            }
            for entry in mmr_list
        ],
    }


# ─────────────────────────────────────────────
#  Spark info
# ─────────────────────────────────────────────

def get_player_spark_from_profile(profile: dict) -> dict:
    """Extract Spark companion system data."""
    b = profile.get("basicinfo", {})
    user_spark = profile.get("user_spark_info", {})
    collab_spark = profile.get("collab_spark_info", {})
    return {
        "accountid": b.get("accountid"),
        "nickname": b.get("nickname"),
        "user_spark": {
            "state": user_spark.get("state"),
            "level": user_spark.get("level"),
            "exp": user_spark.get("exp"),
            "login_streak_days": user_spark.get("loginStreakDays"),
            "temper": user_spark.get("temper"),
            "appearance_stage": user_spark.get("appearanceStage"),
            "dormant_recover_progress": user_spark.get("dormantRecoverProgress"),
            "extinguished_recover_progress": user_spark.get("extinguishedRecoverProgress"),
            "appearance_item_ids": user_spark.get("appearanceItemIds", []),
        } if user_spark else None,
        "collab_spark": {
            "state": collab_spark.get("state"),
            "level": collab_spark.get("level"),
            "exp": collab_spark.get("exp"),
            "login_streak_days": collab_spark.get("loginStreakDays"),
            "temper": collab_spark.get("temper"),
        } if collab_spark else None,
    }


# ─────────────────────────────────────────────
#  Elite Pass history
# ─────────────────────────────────────────────

def get_player_ep_history_from_profile(profile: dict) -> dict:
    """Extract past Elite Pass (Season Badge Pass) season data."""
    b = profile.get("basicinfo", {})
    ep_list = profile.get("historyepinfo", [])
    return {
        "accountid": b.get("accountid"),
        "nickname": b.get("nickname"),
        "current_season_id": b.get("seasonid"),
        "has_elite_pass": b.get("haselitepass"),
        "ep_history": [
            {
                "ep_event_id": ep.get("epeventid"),
                "owned_pass": ep.get("ownedpass"),
                "ep_badge": ep.get("epbadge"),
                "badge_count": ep.get("badgecnt"),
                "max_level": ep.get("maxlevel"),
                "event_name": ep.get("eventname"),
                "bp_icon": ep.get("bpicon"),
            }
            for ep in ep_list
        ],
    }


# ─────────────────────────────────────────────
#  Occupation / class system
# ─────────────────────────────────────────────

def get_player_occupation_from_profile(profile: dict) -> dict:
    """Extract occupation/class system data (weapon mastery ranks)."""
    b = profile.get("basicinfo", {})
    occupations = b.get("selectoccupations", [])
    return {
        "accountid": b.get("accountid"),
        "nickname": b.get("nickname"),
        "occupations": [
            {
                "season_id": occ.get("seasonid"),
                "gamemode": occ.get("gamemode"),
                "matchmode": occ.get("matchmode"),
                "occupation_id": occ.get("info", {}).get("occupationid"),
                "scores": occ.get("info", {}).get("scores"),
                "proficients": occ.get("info", {}).get("proficients"),
                "proficient_level": occ.get("info", {}).get("proficientlv"),
                "is_selected": occ.get("info", {}).get("isselect"),
                "extend_val": occ.get("extendval"),
            }
            for occ in occupations
        ],
    }


# ─────────────────────────────────────────────
#  Leaderboard titles
# ─────────────────────────────────────────────

def get_player_leaderboard_titles_from_profile(profile: dict) -> dict:
    """Extract all leaderboard titles earned (weapon power, guild war, ranking, CS peak)."""
    b = profile.get("basicinfo", {})
    social = profile.get("socialinfo", {})
    lb_titles = social.get("leaderboardtitles", {})
    return {
        "accountid": b.get("accountid"),
        "nickname": b.get("nickname"),
        "weapon_power_titles": lb_titles.get("weaponpowertitleinfo", []),
        "guild_war_titles": lb_titles.get("guildwartitleinfo", []),
        "ranking_titles": lb_titles.get("rankingtitleinfo", []),
        "cs_peak_titles": lb_titles.get("cspeaktitleinfo", []),
        "title_first_receive": lb_titles.get("titlefirstreceive"),
        "peak_title_first_receive": lb_titles.get("peaktitlefirstreceive"),
    }


# ─────────────────────────────────────────────
#  Prime membership
# ─────────────────────────────────────────────

_PRIME_PRIVILEGE_NAMES = {
    0: "NONE",
    1: "BADGE",
    2: "PROFILE_SKIN",
    3: "PROFILE_ANIMATION",
    4: "INTERFACE_SKIN",
    5: "SET_SHARE",
    6: "AVATAR_FRAME",
    7: "NAME_COLOR",
    8: "FESTIVAL",
    9: "BIG_SCREEN",
    10: "MATCHMAKING_BLACKLIST",
    11: "ADD_SET",
    12: "ADD_FRIEND",
    13: "EXCLUSIVE_SHOP",
    14: "EXCLUSIVE_GACHA",
    15: "EMOTE",
    16: "AVATAR_BANNER_1",
    17: "AVATAR_BANNER_2",
    18: "AVATAR_BANNER_3",
    19: "GLOO_WALL",
    20: "PRIME_LEADERBOARD",
    21: "PROFILE_BADGE",
}


def get_player_prime_from_profile(profile: dict) -> dict:
    """Extract Prime membership privilege details."""
    b = profile.get("basicinfo", {})
    prime = b.get("primeprivilegedetail", {})
    privilege_ids = prime.get("privilegeidlist", [])
    return {
        "accountid": b.get("accountid"),
        "nickname": b.get("nickname"),
        "is_prime_member": b.get("membershipstate", False),
        "prime_level": prime.get("primelevel"),
        "monthly_points": prime.get("monthlypoints"),
        "annually_points": prime.get("annuallypoints"),
        "total_points": prime.get("sumpoints"),
        "sharer_remain_times": prime.get("shareeremaintimes"),
        "privileges": [
            {
                "id": pid,
                "name": _PRIME_PRIVILEGE_NAMES.get(pid, f"PRIVILEGE_{pid}"),
            }
            for pid in privilege_ids
        ],
    }


# ─────────────────────────────────────────────
#  Social tags
# ─────────────────────────────────────────────

def get_player_social_tags_from_profile(profile: dict) -> dict:
    """Extract social preferences and tags."""
    b = profile.get("basicinfo", {})
    social = profile.get("socialinfo", {})
    return {
        "accountid": b.get("accountid"),
        "nickname": b.get("nickname"),
        "gender": social.get("gender"),
        "language": social.get("language"),
        "time_online": social.get("timeonline"),
        "time_active": social.get("timeactive"),
        "mode_prefer": social.get("modeprefer"),
        "rank_show": social.get("rankshow"),
        "signature": social.get("signature"),
        "battle_tags": social.get("battletag", []),
        "social_tags": social.get("socialtag", []),
        "battle_tag_counts": social.get("battletagcount", []),
    }


# ─────────────────────────────────────────────
#  Account news
# ─────────────────────────────────────────────

_NEWS_TYPE_NAMES = {
    0: "NONE",
    1: "RANK",
    2: "LOTTERY",
    3: "PURCHASE",
    4: "TREASURE_BOX",
    5: "ELITE_PASS",
    6: "EXCHANGE_STORE",
    7: "BUNDLE",
    8: "LOTTERY_SPECIAL_EXCHANGE",
    9: "OTHERS",
}


def get_player_news_from_profile(profile: dict) -> dict:
    """Extract recent in-game news / activity items."""
    b = profile.get("basicinfo", {})
    news_list = profile.get("news", [])
    return {
        "accountid": b.get("accountid"),
        "nickname": b.get("nickname"),
        "recent_news": [
            {
                "type_id": item.get("type"),
                "type_name": _NEWS_TYPE_NAMES.get(item.get("type", 0), "UNKNOWN"),
                "update_time": item.get("updatetime"),
                "content": item.get("content", {}),
            }
            for item in news_list
        ],
    }


# ─────────────────────────────────────────────
#  Blacklist / ban status
# ─────────────────────────────────────────────

def get_player_blacklist_status_from_profile(profile: dict) -> dict:
    """Extract blacklist/ban status if available (requires needBlacklist=True)."""
    b = profile.get("basicinfo", {})
    bl = b.get("blacklist", {})
    return {
        "accountid": b.get("accountid"),
        "nickname": b.get("nickname"),
        "is_in_blacklist": bl.get("isInBlacklist", False),
        "ban_reason": bl.get("banReason"),
        "ban_reason_detail": bl.get("banReasonDetail"),
        "ban_type": bl.get("banType"),
        "ban_time": bl.get("banTime"),
        "ban_expire_duration": bl.get("banExpireDuration"),
        "device_id": bl.get("deviceId"),
    }


# ─────────────────────────────────────────────
#  Account summary (compact all-in-one)
# ─────────────────────────────────────────────

def get_player_account_summary_from_profile(profile: dict) -> dict:
    """Compact summary of the most important fields across all profile sections."""
    b = profile.get("basicinfo", {})
    clan = profile.get("clanbasicinfo", {})
    social = profile.get("socialinfo", {})
    pet = profile.get("petinfo", {})
    prime = b.get("primeprivilegedetail", {})
    cs = profile.get("creditscoreinfo", {})
    return {
        # Identity
        "accountid": b.get("accountid"),
        "nickname": b.get("nickname"),
        "region": b.get("region"),
        "level": b.get("level"),
        "exp": b.get("exp"),
        "title": b.get("title"),
        "head_pic": b.get("headpic"),
        "banner_id": b.get("bannerid"),
        "last_login_at": b.get("lastloginat"),
        "created_at": b.get("createat"),
        # Ranks
        "br_rank": b.get("rank"),
        "br_rank_points": b.get("rankingpoints"),
        "br_peak_rank": b.get("maxrank"),
        "br_peak_rank_points": b.get("maxrankingpoints"),
        "cs_rank": b.get("csrank"),
        "cs_rank_points": b.get("csrankingpoints"),
        "cs_peak_rank": b.get("csmaxrank"),
        "cs_peak_rank_pos": b.get("cspeakrankpos"),
        "hippo_rank": b.get("hipporank"),
        "hippo_rank_points": b.get("hipporankingpoints"),
        # Social
        "liked": b.get("liked"),
        "badge_id": b.get("badgeid"),
        "badge_count": b.get("badgecnt"),
        "has_elite_pass": b.get("haselitepass"),
        "is_prime_member": b.get("membershipstate", False),
        "season_id": b.get("seasonid"),
        "signature": social.get("signature"),
        "gender": social.get("gender"),
        "mode_prefer": social.get("modeprefer"),
        # Clan
        "clan_id": clan.get("clanid"),
        "clan_name": clan.get("clanname"),
        "clan_level": clan.get("clanlevel"),
        # Pet
        "pet_id": pet.get("id"),
        "pet_name": pet.get("name"),
        "pet_level": pet.get("level"),
        # Credit score
        "credit_score": cs.get("creditscore"),
        # Equipped
        "avatar_id": profile.get("profileinfo", {}).get("avatarid"),
        "equipped_skills": profile.get("profileinfo", {}).get("equipedskills", []),
        "weapon_skin_shows": b.get("weaponskinshows", []),
        "pin_id": b.get("pinid"),
    }
