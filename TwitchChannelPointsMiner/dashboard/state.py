# -*- coding: utf-8 -*-

from __future__ import annotations

import json
import os
import threading
import time
from collections import deque
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

from TwitchChannelPointsMiner.classes.events.Event import (
    BonusPointsClaim,
    ChangingWatchSlots,
    ChatMention,
    DropClaim,
    DropProgress,
    Error,
    Event,
    GainForRefund,
    GainPoints,
    JoinRaid,
    MomentClaim,
    PointsSpent,
    PredictionFailed,
    PredictionLose,
    PredictionMade,
    PredictionRefund,
    PredictionWin,
    StreamerOffline,
    StreamerOnline,
    WatchStreakMissing,
    WatchStreakRecovery,
    WeeklyRewardsUpdate,
)
from TwitchChannelPointsMiner.classes.events.Events import Events
from TwitchChannelPointsMiner.classes.events.Handler import EventHandler

DEFAULT_DATA_DIR = Path.cwd() / "analytics"
STATS_FILENAME = "dashboard_stats.json"
SOURCE_KEYS = (
    "WATCH",
    "CLAIM",
    "WATCH_STREAK",
    "WEEKLY_REWARDS",
    "RAID",
    "PREDICTION",
    "OTHER",
)
MAX_DAILY_DAYS = 30
MAX_RECENT_BETS = 100
MAX_RECENT_EVENTS = 150
MAX_CLAIMED_DROPS = 50


def _empty_sources() -> dict[str, int]:
    return {key: 0 for key in SOURCE_KEYS}


def _normalize_source(reason: str) -> str:
    upper = (reason or "OTHER").upper()
    if upper in (
        "WATCH",
        "CLAIM",
        "WATCH_STREAK",
        "WEEKLY_REWARDS",
        "RAID",
        "PREDICTION",
    ):
        return upper
    return "OTHER"


def _local_now() -> datetime:
    return datetime.now().astimezone()


class DashboardState:
    """Thread-safe state store backed by miner events and atomic JSON persistence."""

    def __init__(
        self,
        username: str = "",
        data_dir: Path | None = None,
        logs_dir: Path | None = None,
    ):
        self._lock = threading.RLock()
        self._cond = threading.Condition(self._lock)
        self._version = 0

        self.username = username
        self.data_dir = Path(data_dir) if data_dir is not None else DEFAULT_DATA_DIR
        self.stats_file = self.data_dir / STATS_FILENAME
        self.logs_dir = Path(logs_dir) if logs_dir is not None else Path.cwd() / "logs"

        self.miner: Any = None
        self.started_at = time.time()

        self.watching: set[str] = set()
        self.session_sources: dict[str, int] = _empty_sources()
        self.session_spent = 0
        self.hourly_buckets: dict[str, int] = {}

        self.daily_stats: dict[str, dict[str, Any]] = {}
        self.prediction_stats: dict[str, Any] = {
            "total": 0,
            "wins": 0,
            "losses": 0,
            "refunds": 0,
            "wagered": 0,
            "won": 0,
            "net": 0,
            "recent": [],
        }
        self._active_bets: dict[str, dict[str, Any]] = {}

        self.active_drops: dict[str, dict[str, Any]] = {}
        self.claimed_drops: list[dict[str, Any]] = []
        self.recent_events: deque[dict[str, Any]] = deque(maxlen=MAX_RECENT_EVENTS)

        self._load_stats()

    def attach_miner(self, miner: Any) -> None:
        with self._cond:
            self.miner = miner
            if not self.username:
                self.username = getattr(miner, "username", "") or ""
            self._notify_locked()

    def _notify_locked(self) -> None:
        self._version += 1
        self._cond.notify_all()

    def wait_for_update(self, last_version: int, timeout: float = 3.0) -> int:
        with self._cond:
            if self._version == last_version:
                self._cond.wait(timeout=timeout)
            return self._version

    def _load_stats(self) -> None:
        if not self.stats_file.is_file():
            return
        try:
            raw = json.loads(self.stats_file.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return

        daily = raw.get("daily_stats")
        if isinstance(daily, dict):
            self.daily_stats = daily

        preds = raw.get("prediction_stats")
        if isinstance(preds, dict):
            for key in ("total", "wins", "losses", "refunds", "wagered", "won", "net"):
                val = preds.get(key)
                if isinstance(val, (int, float)):
                    self.prediction_stats[key] = int(val)
            recent = preds.get("recent")
            if isinstance(recent, list):
                self.prediction_stats["recent"] = recent[:MAX_RECENT_BETS]

        claimed = raw.get("claimed_drops")
        if isinstance(claimed, list):
            self.claimed_drops = claimed[:MAX_CLAIMED_DROPS]

    def _save_stats_locked(self) -> None:
        try:
            self.data_dir.mkdir(parents=True, exist_ok=True)
            sorted_days = sorted(self.daily_stats.keys())
            if len(sorted_days) > MAX_DAILY_DAYS:
                for old_day in sorted_days[:-MAX_DAILY_DAYS]:
                    self.daily_stats.pop(old_day, None)

            payload = {
                "daily_stats": self.daily_stats,
                "prediction_stats": self.prediction_stats,
                "claimed_drops": self.claimed_drops[:MAX_CLAIMED_DROPS],
            }
            tmp_file = self.stats_file.with_suffix(".json.tmp")
            tmp_file.write_text(
                json.dumps(payload, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
            os.replace(tmp_file, self.stats_file)
        except OSError:
            pass

    def _append_event_locked(
        self,
        kind: str,
        title: str,
        detail: str = "",
        streamer: str | None = None,
        tone: str = "neutral",
        amount: int | None = None,
    ) -> None:
        now = _local_now()
        self.recent_events.appendleft(
            {
                "id": f"{time.time_ns()}",
                "ts": now.isoformat(),
                "time": now.strftime("%H:%M:%S"),
                "kind": kind,
                "tone": tone,
                "title": title,
                "detail": detail,
                "streamer": streamer,
                "amount": amount,
            }
        )

    def _record_gain_locked(self, reason: str, amount: int) -> None:
        if amount <= 0:
            return
        source = _normalize_source(reason)
        now = _local_now()
        day_key = now.strftime("%Y-%m-%d")
        hour_key = now.strftime("%Y-%m-%d %H")

        self.session_sources[source] = self.session_sources.get(source, 0) + amount
        self.hourly_buckets[hour_key] = self.hourly_buckets.get(hour_key, 0) + amount

        if len(self.hourly_buckets) > 48:
            for old_h in sorted(self.hourly_buckets.keys())[:-48]:
                self.hourly_buckets.pop(old_h, None)

        day_entry = self.daily_stats.setdefault(
            day_key, {"total": 0, "sources": _empty_sources()}
        )
        day_entry["total"] = int(day_entry.get("total", 0)) + amount
        day_sources = day_entry.setdefault("sources", _empty_sources())
        day_sources[source] = int(day_sources.get(source, 0)) + amount

        self._save_stats_locked()

    def _extract_prediction_points(self, event: Any) -> tuple[int, int]:
        """Return (staked_points, won_points) from a PredictionResult event."""
        pe = getattr(event, "prediction_event", None)
        pred = getattr(pe, "prediction", None) if pe is not None else None
        event_id = getattr(pe, "event_id", None) if pe is not None else None

        staked = getattr(pred, "points", None)
        if not isinstance(staked, int) and event_id in self._active_bets:
            staked = self._active_bets[event_id].get("amount", 0)
        staked = int(staked or 0)

        result = getattr(pred, "result", None) if pred is not None else None
        won = getattr(result, "points_won", None)
        if won is None and result is not None:
            won = getattr(result, "points", None)
        won = int(won or 0)
        return staked, won

    def _upsert_recent_bet_locked(
        self,
        event_id: str,
        streamer: str,
        title: str,
        amount: int,
        outcome: str,
        delta: int,
    ) -> None:
        now = _local_now()
        entry = {
            "event_id": event_id,
            "ts": now.isoformat(),
            "time": now.strftime("%d.%m %H:%M"),
            "streamer": streamer,
            "title": title,
            "amount": int(amount),
            "outcome": outcome,
            "delta": int(delta),
        }
        recent: list[dict[str, Any]] = self.prediction_stats["recent"]
        for i, existing in enumerate(recent):
            if existing.get("event_id") == event_id and event_id:
                recent[i] = entry
                return
        recent.insert(0, entry)
        del recent[MAX_RECENT_BETS:]

    def handle_event(self, event: Event) -> None:
        with self._cond:
            if isinstance(event, ChangingWatchSlots):
                for s in event.dropping or []:
                    name = getattr(s, "username", None)
                    if name:
                        self.watching.discard(name)
                for s in event.adding or []:
                    name = getattr(s, "username", None)
                    if name:
                        self.watching.add(name)
                added = ", ".join(s.username for s in (event.adding or []))
                dropped = ", ".join(s.username for s in (event.dropping or []))
                if added or dropped:
                    detail = " • ".join(
                        part
                        for part in [
                            f"▶ {added}" if added else "",
                            f"⏸ {dropped}" if dropped else "",
                        ]
                        if part
                    )
                    self._append_event_locked(
                        "slots", "Watch slots updated", detail, tone="primary"
                    )

            elif isinstance(event, GainForRefund):
                name = getattr(event.streamer, "username", None)
                self._append_event_locked(
                    "prediction",
                    f"Prediction refunded +{event.amount:,}",
                    f"Channel: {name}" if name else "",
                    streamer=name,
                    tone="neutral",
                    amount=event.amount,
                )

            elif isinstance(event, GainPoints):
                name = getattr(event.streamer, "username", None)
                reason = event.reason or "OTHER"
                self._record_gain_locked(reason, int(event.amount))
                labels = {
                    "WATCH": "Watch",
                    "CLAIM": "Bonus Claim",
                    "WATCH_STREAK": "Watch Streak",
                    "WEEKLY_REWARDS": "Weekly Reward",
                    "RAID": "Raid",
                    "PREDICTION": "Prediction Win",
                }
                label = labels.get(reason.upper(), reason)
                tone = (
                    "success"
                    if reason.upper()
                    in (
                        "CLAIM",
                        "WATCH_STREAK",
                        "WEEKLY_REWARDS",
                        "RAID",
                        "PREDICTION",
                    )
                    else "neutral"
                )
                self._append_event_locked(
                    reason.lower(),
                    f"+{event.amount:,} • {label}",
                    f"Balance: {event.balance:,}",
                    streamer=name,
                    tone=tone,
                    amount=int(event.amount),
                )

            elif isinstance(event, PointsSpent):
                name = getattr(event.streamer, "username", None)
                self.session_spent += int(event.amount)
                self._append_event_locked(
                    "spent",
                    f"-{event.amount:,} spent",
                    f"Balance: {event.balance:,}",
                    streamer=name,
                    tone="warning",
                    amount=-int(event.amount),
                )

            elif isinstance(event, PredictionMade):
                name = getattr(event.streamer, "username", "") or ""
                pe = event.prediction_event
                event_id = getattr(pe, "event_id", "") or ""
                title = getattr(pe, "title", "") or "Prediction"
                amount = int(getattr(event, "amount", 0) or 0)
                prev_amount = int(getattr(event, "previous_amount", 0) or 0)
                wager_delta = max(amount - prev_amount, 0)
                self._active_bets[event_id] = {
                    "streamer": name,
                    "title": title,
                    "amount": amount,
                }
                self.prediction_stats["wagered"] = (
                    int(self.prediction_stats.get("wagered", 0)) + wager_delta
                )
                self._upsert_recent_bet_locked(
                    event_id, name, title, amount, "PENDING", -amount
                )
                self._save_stats_locked()
                self._append_event_locked(
                    "prediction",
                    f"Prediction placed {amount:,}",
                    title,
                    streamer=name,
                    tone="primary",
                    amount=-amount,
                )

            elif isinstance(event, PredictionWin):
                name = getattr(event.streamer, "username", "") or ""
                pe = event.prediction_event
                event_id = getattr(pe, "event_id", "") or ""
                title = getattr(pe, "title", "") or "Prediction"
                staked, won = self._extract_prediction_points(event)
                delta = won - staked if won > 0 else 0
                self.prediction_stats["total"] += 1
                self.prediction_stats["wins"] += 1
                self.prediction_stats["won"] += won
                self.prediction_stats["net"] += delta
                self._active_bets.pop(event_id, None)
                self._upsert_recent_bet_locked(
                    event_id, name, title, staked, "WIN", delta
                )
                self._save_stats_locked()
                self._append_event_locked(
                    "prediction_win",
                    f"Prediction won +{won:,}",
                    title,
                    streamer=name,
                    tone="success",
                    amount=delta,
                )

            elif isinstance(event, PredictionLose):
                name = getattr(event.streamer, "username", "") or ""
                pe = event.prediction_event
                event_id = getattr(pe, "event_id", "") or ""
                title = getattr(pe, "title", "") or "Prediction"
                staked, _ = self._extract_prediction_points(event)
                delta = -staked
                self.prediction_stats["total"] += 1
                self.prediction_stats["losses"] += 1
                self.prediction_stats["net"] += delta
                self._active_bets.pop(event_id, None)
                self._upsert_recent_bet_locked(
                    event_id, name, title, staked, "LOSE", delta
                )
                self._save_stats_locked()
                self._append_event_locked(
                    "prediction_lose",
                    f"Prediction lost -{staked:,}",
                    title,
                    streamer=name,
                    tone="error",
                    amount=delta,
                )

            elif isinstance(event, PredictionRefund):
                name = getattr(event.streamer, "username", "") or ""
                pe = event.prediction_event
                event_id = getattr(pe, "event_id", "") or ""
                title = getattr(pe, "title", "") or "Prediction"
                staked, _ = self._extract_prediction_points(event)
                self.prediction_stats["total"] += 1
                self.prediction_stats["refunds"] += 1
                self._active_bets.pop(event_id, None)
                self._upsert_recent_bet_locked(
                    event_id, name, title, staked, "REFUND", 0
                )
                self._save_stats_locked()
                self._append_event_locked(
                    "prediction",
                    "Prediction refunded",
                    title,
                    streamer=name,
                    tone="neutral",
                )

            elif isinstance(event, PredictionFailed):
                name = getattr(event.streamer, "username", "") or ""
                pe = event.prediction_event
                title = getattr(pe, "title", "") or "Prediction"
                self._append_event_locked(
                    "error",
                    f"Prediction failed: {event.error_code}",
                    title,
                    streamer=name,
                    tone="error",
                )

            elif isinstance(event, DropProgress):
                drop = event.drop
                drop_id = getattr(drop, "id", getattr(drop, "name", ""))
                streamer_name = getattr(event.streamer, "username", None)
                minutes = int(getattr(drop, "current_minutes_watched", 0) or 0)
                required = int(getattr(drop, "minutes_required", 0) or 0)
                pct = round(
                    min(100.0, (minutes / required) * 100.0) if required > 0 else 0.0,
                    1,
                )
                self.active_drops[str(drop_id)] = {
                    "id": str(drop_id),
                    "name": getattr(drop, "name", "Drop"),
                    "benefit": getattr(drop, "benefit", ""),
                    "streamer": streamer_name,
                    "current_minutes": minutes,
                    "required_minutes": required,
                    "percentage": pct,
                    "updated_at": _local_now().strftime("%H:%M:%S"),
                }

            elif isinstance(event, DropClaim):
                drop = event.drop
                drop_id = str(getattr(drop, "id", getattr(drop, "name", "")))
                self.active_drops.pop(drop_id, None)
                now = _local_now()
                entry = {
                    "id": drop_id,
                    "name": getattr(drop, "name", "Drop"),
                    "benefit": getattr(drop, "benefit", ""),
                    "streamer": getattr(event.streamer, "username", None),
                    "claimed_at": now.strftime("%d.%m %H:%M"),
                }
                self.claimed_drops.insert(0, entry)
                del self.claimed_drops[MAX_CLAIMED_DROPS:]
                self._save_stats_locked()
                self._append_event_locked(
                    "drop",
                    f"Drop claimed: {entry['name']}",
                    entry["benefit"],
                    streamer=entry["streamer"],
                    tone="success",
                )

            elif isinstance(event, StreamerOnline):
                name = getattr(event.streamer, "username", None)
                self._append_event_locked(
                    "online", "Stream online", streamer=name, tone="success"
                )

            elif isinstance(event, StreamerOffline):
                name = getattr(event.streamer, "username", None)
                if name:
                    self.watching.discard(name)
                self._append_event_locked(
                    "offline", "Stream offline", streamer=name, tone="neutral"
                )

            elif isinstance(event, WatchStreakRecovery):
                name = getattr(event.streamer, "username", None)
                self._append_event_locked(
                    "streak",
                    "Watch Streak recovery",
                    streamer=name,
                    tone="primary",
                )

            elif isinstance(event, WatchStreakMissing):
                name = getattr(event.streamer, "username", None)
                self._append_event_locked(
                    "streak",
                    "Watch Streak missing",
                    streamer=name,
                    tone="warning",
                )

            elif isinstance(event, WeeklyRewardsUpdate):
                name = getattr(event.streamer, "username", None)
                self._append_event_locked(
                    "weekly",
                    f"Weekly Rewards: {event.update_type}",
                    streamer=name,
                    tone="primary",
                )

            elif isinstance(event, BonusPointsClaim):
                name = getattr(event.streamer, "username", None)
                self._append_event_locked(
                    "claim", "Bonus claimed", streamer=name, tone="success"
                )

            elif isinstance(event, JoinRaid):
                name = getattr(event.streamer, "username", None)
                self._append_event_locked(
                    "raid",
                    f"Joined raid → {event.target_username}",
                    streamer=name,
                    tone="primary",
                )

            elif isinstance(event, MomentClaim):
                name = getattr(event.streamer, "username", None)
                self._append_event_locked(
                    "moment", "Moment claimed", streamer=name, tone="success"
                )

            elif isinstance(event, ChatMention):
                name = getattr(event.streamer, "username", None)
                self._append_event_locked(
                    "mention",
                    f"Mention from {event.actor}",
                    event.message[:140],
                    streamer=name,
                    tone="warning",
                )

            elif isinstance(event, Error):
                self._append_event_locked(
                    "error",
                    f"Error: {event.context}",
                    str(event.message)[:160],
                    tone="error",
                )

            self._notify_locked()

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            miner = self.miner
            now = _local_now()
            today_key = now.strftime("%Y-%m-%d")

            streamers_list: list[dict[str, Any]] = []
            watching_list: list[dict[str, Any]] = []
            total_balance = 0
            session_gained = 0
            online_count = 0

            if miner is not None:
                raw_streamers = list(getattr(miner, "streamers", []) or [])
                original_map = getattr(miner, "original_streamers", None)
                for idx, s in enumerate(raw_streamers):
                    username = getattr(s, "username", "")
                    points = int(getattr(s, "channel_points", 0) or 0)
                    total_balance += points

                    orig = 0
                    if isinstance(original_map, dict):
                        orig = int(original_map.get(username, points) or 0)
                    elif isinstance(original_map, list) and idx < len(original_map):
                        orig = int(original_map[idx] or 0)

                    history = getattr(s, "history", {}) or {}
                    hist_gained = sum(
                        int(v.get("amount", 0) or 0)
                        for v in history.values()
                        if isinstance(v, dict)
                    )
                    gained = points - orig if orig > 0 else hist_gained
                    if gained < hist_gained and hist_gained > 0:
                        gained = hist_gained
                    session_gained += max(gained, 0)

                    is_online = bool(getattr(s, "is_online", False))
                    if is_online:
                        online_count += 1

                    is_watching = username in self.watching and is_online
                    status = (
                        "watching"
                        if is_watching
                        else ("online" if is_online else "offline")
                    )

                    stream = getattr(s, "stream", None)
                    game = (
                        stream.game_name()
                        if (stream is not None and is_online)
                        else None
                    )
                    title = (
                        getattr(stream, "title", None)
                        if (stream is not None and is_online)
                        else None
                    )
                    viewers = (
                        int(getattr(stream, "viewers_count", 0) or 0)
                        if (stream is not None and is_online)
                        else 0
                    )
                    minute_watched = (
                        round(float(getattr(stream, "minute_watched", 0.0) or 0.0), 1)
                        if stream is not None
                        else 0.0
                    )
                    streak_missing = (
                        bool(getattr(stream, "watch_streak_missing", False))
                        if stream is not None
                        else False
                    )

                    try:
                        needs_recovery = bool(s.needs_watch_streak_recovery())
                    except Exception:
                        needs_recovery = False
                    try:
                        weekly_missing = bool(s.missing_weekly_reward())
                    except Exception:
                        weekly_missing = False
                    try:
                        multiplier = round(float(s.total_points_multiplier()), 2)
                    except Exception:
                        multiplier = 0.0

                    item = {
                        "username": username,
                        "status": status,
                        "channel_points": points,
                        "session_gained": int(gained),
                        "game": game,
                        "title": title,
                        "viewers": viewers,
                        "minute_watched": minute_watched,
                        "watch_streak_missing": streak_missing and is_online,
                        "needs_streak_recovery": needs_recovery,
                        "weekly_rewards_missing": weekly_missing,
                        "multiplier": multiplier,
                        "history": {
                            k: {
                                "counter": int(v.get("counter", 0)),
                                "amount": int(v.get("amount", 0)),
                            }
                            for k, v in list(history.items())
                            if isinstance(v, dict)
                        },
                        "url": f"https://www.twitch.tv/{username}",
                    }
                    streamers_list.append(item)
                    if is_watching:
                        watching_list.append(item)

            source_session_total = sum(self.session_sources.values())
            if source_session_total > session_gained:
                session_gained = source_session_total

            start_dt = (
                getattr(miner, "start_datetime", None) if miner is not None else None
            )
            if start_dt is not None:
                try:
                    uptime_seconds = max(
                        0, int((datetime.now() - start_dt).total_seconds())
                    )
                except TypeError:
                    uptime_seconds = max(0, int(time.time() - self.started_at))
                started_iso = start_dt.isoformat()
            else:
                uptime_seconds = max(0, int(time.time() - self.started_at))
                started_iso = datetime.fromtimestamp(self.started_at).isoformat()

            points_per_hour = (
                int(round(session_gained / max(uptime_seconds / 3600.0, 1.0 / 60.0)))
                if uptime_seconds >= 60 and session_gained > 0
                else 0
            )

            today_entry = self.daily_stats.get(
                today_key, {"total": 0, "sources": _empty_sources()}
            )
            today_gained = max(int(today_entry.get("total", 0)), 0)

            daily_chart = []
            for offset in range(13, -1, -1):
                day = now - timedelta(days=offset)
                key = day.strftime("%Y-%m-%d")
                entry = self.daily_stats.get(
                    key, {"total": 0, "sources": _empty_sources()}
                )
                daily_chart.append(
                    {
                        "date": key,
                        "label": day.strftime("%d.%m"),
                        "total": int(entry.get("total", 0)),
                        "sources": dict(entry.get("sources", _empty_sources())),
                    }
                )

            hourly_chart = []
            for offset in range(23, -1, -1):
                dt = now - timedelta(hours=offset)
                key = dt.strftime("%Y-%m-%d %H")
                hourly_chart.append(
                    {
                        "hour": dt.strftime("%H:00"),
                        "points": int(self.hourly_buckets.get(key, 0)),
                    }
                )

            wins = int(self.prediction_stats.get("wins", 0))
            losses = int(self.prediction_stats.get("losses", 0))
            decided = wins + losses
            win_rate = round((wins / decided) * 100.0, 1) if decided > 0 else 0.0

            ws_pool = getattr(miner, "ws_pool", None) if miner is not None else None
            status_str = (
                "running"
                if ws_pool is not None
                else ("starting" if miner is not None else "idle")
            )
            if miner is not None and not getattr(miner, "running", True):
                status_str = "stopping"

            return {
                "meta": {
                    "username": self.username or getattr(miner, "username", ""),
                    "version": "2.4.0",
                    "fork": "mpforce1",
                    "session_id": (
                        getattr(miner, "session_id", "") if miner is not None else ""
                    ),
                    "status": status_str,
                    "started_at": started_iso,
                    "uptime_seconds": uptime_seconds,
                    "use_hermes": (
                        bool(getattr(miner, "use_hermes", True))
                        if miner is not None
                        else True
                    ),
                    "total_streamers": len(streamers_list),
                    "online_count": online_count,
                    "watching_count": len(watching_list),
                    "total_balance": total_balance,
                    "session_gained": session_gained,
                    "session_spent": self.session_spent,
                    "today_gained": today_gained,
                    "points_per_hour": points_per_hour,
                    "updated_at": now.strftime("%H:%M:%S"),
                    "version_seq": self._version,
                },
                "watching": watching_list,
                "streamers": streamers_list,
                "sources": {
                    "session": dict(self.session_sources),
                    "today": {
                        k: int(today_entry.get("sources", {}).get(k, 0))
                        for k in SOURCE_KEYS
                    },
                },
                "daily_chart": daily_chart,
                "hourly_chart": hourly_chart,
                "predictions": {
                    "total": int(self.prediction_stats.get("total", 0)),
                    "wins": wins,
                    "losses": losses,
                    "refunds": int(self.prediction_stats.get("refunds", 0)),
                    "wagered": int(self.prediction_stats.get("wagered", 0)),
                    "won": int(self.prediction_stats.get("won", 0)),
                    "net": int(self.prediction_stats.get("net", 0)),
                    "win_rate": win_rate,
                    "recent": list(self.prediction_stats.get("recent", [])),
                },
                "drops": {
                    "active": sorted(
                        self.active_drops.values(),
                        key=lambda d: d.get("percentage", 0),
                        reverse=True,
                    ),
                    "claimed": list(self.claimed_drops),
                },
                "events": list(self.recent_events)[:80],
            }

    def read_logs(
        self, tail: int = 200, level: str = "ALL", query: str = ""
    ) -> dict[str, Any]:
        tail = max(10, min(int(tail or 200), 1000))
        level_upper = (level or "ALL").upper()
        needle = (query or "").strip().lower()

        log_path: Path | None = None
        if self.miner is not None and getattr(self.miner, "logs_file", None):
            candidate = Path(self.miner.logs_file)
            if candidate.is_file():
                log_path = candidate
        if log_path is None and self.username:
            candidate = self.logs_dir / f"{self.username}.log"
            if candidate.is_file():
                log_path = candidate

        if log_path is None:
            return {"lines": [], "total_bytes": 0, "path": ""}

        try:
            size = log_path.stat().st_size
            read_bytes = min(size, 512 * 1024)
            with log_path.open("rb") as fh:
                if size > read_bytes:
                    fh.seek(size - read_bytes)
                raw = fh.read().decode("utf-8", errors="replace")
        except OSError:
            return {"lines": [], "total_bytes": 0, "path": str(log_path)}

        lines = raw.splitlines()
        if size > read_bytes and lines:
            lines = lines[1:]

        if level_upper in ("INFO", "WARNING", "ERROR", "DEBUG"):
            marker = f" - {level_upper} - "
            lines = [line for line in lines if marker in line]

        if needle:
            lines = [line for line in lines if needle in line.lower()]

        return {
            "lines": lines[-tail:],
            "total_bytes": size,
            "path": log_path.name,
        }


class DashboardEventHandler(EventHandler):
    """EventHandler forwarding all miner events to DashboardState."""

    def __init__(self, state: DashboardState):
        self.state = state
        self._server: Any = None

    def attach_server(self, server: Any) -> None:
        self._server = server

    def handles(self) -> Events:
        return Events.all()

    def handle(self, event: Event) -> None:
        self.state.handle_event(event)

    def shutdown(self) -> None:
        if self._server is not None:
            try:
                self._server.shutdown()
            except Exception:
                pass
