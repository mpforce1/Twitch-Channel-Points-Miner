# -*- coding: utf-8 -*-

import datetime
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from TwitchChannelPointsMiner import TwitchChannelPointsMiner
from TwitchChannelPointsMiner.classes.entities.Streamer import (
    Streamer,
    StreamerSettings,
)
from TwitchChannelPointsMiner.classes.events.Event import (
    ChangingWatchSlots,
    DropClaim,
    DropProgress,
    GainForClaim,
    GainForWatch,
    GainForWatchStreak,
    GainForWeeklyRewards,
    PredictionLose,
    PredictionMade,
    PredictionRefund,
    PredictionWin,
    WatchStreakRecovery,
)
from TwitchChannelPointsMiner.classes.events.Events import Events
from TwitchChannelPointsMiner.dashboard import (
    DashboardState,
    create_dashboard,
)
from TwitchChannelPointsMiner.dashboard.server import create_app


def _make_streamer(username: str, points: int = 1000, online: bool = True) -> Streamer:
    settings = StreamerSettings()
    settings.default()
    streamer = Streamer(
        username, settings=settings, channel_points=points, is_online=online
    )
    if online:
        streamer.stream.title = f"Playing on {username}"
        streamer.stream.viewers_count = 420
        streamer.stream.game = SimpleNamespace(
            name="Dota 2", id="29595", display_name="Dota 2"
        )
    return streamer


class TestDashboard(unittest.TestCase):
    def test_events_state_persistence_and_routes(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = Path(tmpdir)
            logs_dir = tmp / "logs"
            logs_dir.mkdir()
            (logs_dir / "testuser.log").write_text(
                "26/12/26 16:00:00 - INFO - test - [run]: Miner started\n"
                "26/12/26 16:00:05 - ERROR - test - [run]: Sample error line\n",
                encoding="utf-8",
            )

            state, handler = create_dashboard(
                username="testuser",
                data_dir=tmp / "data",
                logs_dir=logs_dir,
            )
            self.assertEqual(handler.handles(), Events.all())

            s1 = _make_streamer("alpha", points=1_430_000, online=True)
            s2 = _make_streamer("beta", points=443_280, online=True)
            s3 = _make_streamer("offline_ch", points=500, online=False)

            miner = MagicMock()
            miner.username = "testuser"
            miner.session_id = "sess-1"
            miner.running = True
            miner.use_hermes = True
            miner.ws_pool = object()
            miner.start_datetime = datetime.datetime.now() - datetime.timedelta(
                minutes=30
            )
            miner.logs_file = str(logs_dir / "testuser.log")
            miner.streamers = [s1, s2, s3]
            miner.original_streamers = [1_429_500, 443_280, 500]
            state.attach_miner(miner)

            now_utc = datetime.datetime.now(tz=datetime.timezone.utc)
            handler.handle(ChangingWatchSlots(adding=[s1, s2], dropping=[]))
            handler.handle(
                GainForWatch(
                    timestamp=now_utc, streamer=s1, amount=10, balance=1_430_010
                )
            )
            handler.handle(
                GainForClaim(
                    timestamp=now_utc, streamer=s1, amount=50, balance=1_430_060
                )
            )
            handler.handle(
                GainForWatchStreak(
                    timestamp=now_utc, streamer=s1, amount=450, balance=1_430_510
                )
            )
            handler.handle(
                GainForWeeklyRewards(
                    timestamp=now_utc, streamer=s2, amount=200, balance=443_480
                )
            )
            handler.handle(WatchStreakRecovery(streamer=s3))

            pred_win = SimpleNamespace(
                event_id="ev-win",
                title="Will team A win?",
                prediction=SimpleNamespace(
                    points=1000, result=SimpleNamespace(points_won=2500)
                ),
            )
            handler.handle(
                PredictionMade(
                    streamer=s1,
                    prediction_event=pred_win,
                    prediction=pred_win.prediction,
                    amount=1000,
                    previous_amount=0,
                )
            )
            handler.handle(PredictionWin(streamer=s1, prediction_event=pred_win))

            pred_lose = SimpleNamespace(
                event_id="ev-lose",
                title="First blood?",
                prediction=SimpleNamespace(
                    points=400, result=SimpleNamespace(points_won=0)
                ),
            )
            handler.handle(
                PredictionMade(
                    streamer=s2,
                    prediction_event=pred_lose,
                    prediction=pred_lose.prediction,
                    amount=400,
                    previous_amount=0,
                )
            )
            handler.handle(PredictionLose(streamer=s2, prediction_event=pred_lose))

            pred_refund = SimpleNamespace(
                event_id="ev-ref",
                title="Draw?",
                prediction=SimpleNamespace(points=200, result=None),
            )
            handler.handle(
                PredictionMade(
                    streamer=s1,
                    prediction_event=pred_refund,
                    prediction=pred_refund.prediction,
                    amount=200,
                    previous_amount=0,
                )
            )
            handler.handle(PredictionRefund(streamer=s1, prediction_event=pred_refund))

            drop_obj = SimpleNamespace(
                id="drop-1",
                name="Skin Crate",
                benefit="Crate x1",
                current_minutes_watched=30,
                minutes_required=60,
            )
            handler.handle(DropProgress(streamer=s1, drop=drop_obj, progress=50))
            snap = state.snapshot()
            self.assertEqual(snap["meta"]["status"], "running")
            self.assertEqual(snap["meta"]["watching_count"], 2)
            self.assertEqual(snap["meta"]["online_count"], 2)
            self.assertEqual(snap["meta"]["total_streamers"], 3)
            self.assertEqual(snap["sources"]["session"]["WATCH"], 10)
            self.assertEqual(snap["sources"]["session"]["CLAIM"], 50)
            self.assertEqual(snap["sources"]["session"]["WATCH_STREAK"], 450)
            self.assertEqual(snap["sources"]["session"]["WEEKLY_REWARDS"], 200)
            self.assertEqual(snap["predictions"]["wins"], 1)
            self.assertEqual(snap["predictions"]["losses"], 1)
            self.assertEqual(snap["predictions"]["refunds"], 1)
            self.assertEqual(snap["predictions"]["net"], 1100)
            self.assertEqual(snap["predictions"]["win_rate"], 50.0)
            self.assertEqual(len(snap["drops"]["active"]), 1)
            self.assertEqual(snap["drops"]["active"][0]["percentage"], 50.0)

            handler.handle(DropClaim(streamer=s1, drop=drop_obj))
            snap_after = state.snapshot()
            self.assertEqual(len(snap_after["drops"]["active"]), 0)
            self.assertEqual(len(snap_after["drops"]["claimed"]), 1)

            reloaded = DashboardState(
                username="testuser", data_dir=tmp / "data", logs_dir=logs_dir
            )
            r_snap = reloaded.snapshot()
            self.assertEqual(r_snap["predictions"]["wins"], 1)
            self.assertEqual(r_snap["predictions"]["refunds"], 1)
            self.assertEqual(r_snap["predictions"]["net"], 1100)
            self.assertEqual(r_snap["meta"]["today_gained"], 710)
            self.assertEqual(len(r_snap["drops"]["claimed"]), 1)

            app = create_app(state)
            client = app.test_client()
            with client.get("/") as resp_index:
                self.assertEqual(resp_index.status_code, 200)
                self.assertIn("Twitch Miner", resp_index.get_data(as_text=True))

            with client.get("/static/styles.css") as resp_css:
                self.assertEqual(resp_css.status_code, 200)

            with client.get("/static/app.js") as resp_js:
                self.assertEqual(resp_js.status_code, 200)

            with client.get("/api/state") as resp_state:
                self.assertEqual(resp_state.status_code, 200)
                self.assertEqual(resp_state.get_json()["meta"]["username"], "testuser")

            with client.get("/api/logs?level=ERROR") as resp_logs:
                self.assertEqual(resp_logs.status_code, 200)
                log_json = resp_logs.get_json()
                self.assertEqual(len(log_json["lines"]), 1)
                self.assertIn("Sample error line", log_json["lines"][0])

    def test_miner_dashboard_method_wires_handler_and_shutdown(self):
        miner = TwitchChannelPointsMiner.__new__(TwitchChannelPointsMiner)
        miner.username = "testuser"
        miner.event_manager = MagicMock()

        fake_server = MagicMock()
        with patch(
            "TwitchChannelPointsMiner.dashboard.DashboardServer",
            return_value=fake_server,
        ) as mock_cls:
            result = miner.dashboard(host="127.0.0.1", port=5099)

        self.assertIs(result, fake_server)
        mock_cls.assert_called_once()
        fake_server.start.assert_called_once()
        miner.event_manager.add_handler.assert_called_once()
        added_handler = miner.event_manager.add_handler.call_args.args[0]
        added_handler.shutdown()
        fake_server.shutdown.assert_called_once()


if __name__ == "__main__":
    unittest.main()
