# -*- coding: utf-8 -*-

import logging
import os
import random
import signal
import sys
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timedelta
from pathlib import Path
from typing import Literal

from TwitchChannelPointsMiner.classes import WatchStreakRecovery, WeeklyRewardsProgressor
from TwitchChannelPointsMiner.classes.ClientSession import ClientSessionConfig, ClientSessionFactory, client_session_factory
from TwitchChannelPointsMiner.classes.DropsCampaignUpdater import DropsCampaignUpdater, DropsClaimer
from TwitchChannelPointsMiner.classes.Exceptions import StreamerDoesNotExistException
from TwitchChannelPointsMiner.classes.PubSub import PubSubHandler
from TwitchChannelPointsMiner.classes.Settings import FollowersOrder, Priority, Settings, StreamerSource
from TwitchChannelPointsMiner.classes.SlottedTaskRunner import SlottedTaskRunnerFactory, SlottedTaskRunnerThreadFactory
from TwitchChannelPointsMiner.classes.StreamerSelector import (
    StreamerSelector,
    StreamerSelectorFactory,
)
from TwitchChannelPointsMiner.classes.Twitch import Twitch
from TwitchChannelPointsMiner.classes.chat.Manager import ChatManagerFactory, chat_manager_factory
from TwitchChannelPointsMiner.classes.entities.Campaign import Campaign
from TwitchChannelPointsMiner.classes.entities.PubsubTopic import PubsubTopic
from TwitchChannelPointsMiner.classes.entities.Streamer import (
    DropsMode,
    Streamer,
    StreamerSettings,
)
from TwitchChannelPointsMiner.classes.entities.predictions.PredictionEvent import PredictionEvent
from TwitchChannelPointsMiner.classes.events.Event import Error, Shutdown
from TwitchChannelPointsMiner.classes.events.Handler import EventHandler
from TwitchChannelPointsMiner.classes.events.Transformer import EventTransformerFactory
from TwitchChannelPointsMiner.classes.events.handlers.Factory import EventHandlerFactory
from TwitchChannelPointsMiner.classes.events.handlers.Hook import EventHookAdapter
from TwitchChannelPointsMiner.classes.events.managers import DefaultEventManagerFactory
from TwitchChannelPointsMiner.classes.events.managers.Factory import EventManagerConfiguration, EventManagerFactory
from TwitchChannelPointsMiner.classes.events.transformers.hooks import DefaultEventTransformerFactory
from TwitchChannelPointsMiner.classes.gql.Integration import GQLFactory
from TwitchChannelPointsMiner.classes.systems.Drops import DropsSystem
from TwitchChannelPointsMiner.classes.systems.Notifications import NotificationsSystem
from TwitchChannelPointsMiner.classes.systems.Streamers import StreamerSystem
from TwitchChannelPointsMiner.classes.systems.Streams import StreamSystem
from TwitchChannelPointsMiner.classes.systems.predictions.Predictor import BasicPredictorFactory
from TwitchChannelPointsMiner.classes.systems.predictions.Tracker import PredictionTrackingSystemFactory
from TwitchChannelPointsMiner.classes.websocket.Factory import DefaultWebSocketPoolFactory
from TwitchChannelPointsMiner.classes.websocket.Pool import WebSocketPoolFactory
from TwitchChannelPointsMiner.classes.websocket.data.Parser import Parser as WebSocketJsonParser
from TwitchChannelPointsMiner.logger import LoggerSettings, configure_loggers
from TwitchChannelPointsMiner.utils import (
    millify,
    at_least_one_value_in_settings_is,
    check_versions,
    internet_connection_available,
    set_default_settings,
    AttemptStrategy,
    interruptible_sleep,
)
from TwitchChannelPointsMiner.utils.Entities import find_streamer
from TwitchChannelPointsMiner.utils.Utils import interruptible_repeating_task, normalise_username

# Suppress:
#   - chardet.charsetprober - [feed]
#   - chardet.charsetprober - [get_confidence]
#   - requests - [Starting new HTTPS connection (1)]
#   - Flask (werkzeug) logs
#   - irc.client - [process_data]
#   - irc.client - [_dispatcher]
#   - irc.client - [_handle_message]

# Configure console logging for startup
logging.basicConfig(
    handlers=[logging.StreamHandler(stream=sys.stdout)], level=logging.DEBUG
)
logging.getLogger("chardet.charsetprober").setLevel(logging.ERROR)
logging.getLogger("requests").setLevel(logging.ERROR)
logging.getLogger("werkzeug").setLevel(logging.ERROR)
logging.getLogger("irc.client").setLevel(logging.ERROR)
logging.getLogger("seleniumwire").setLevel(logging.ERROR)
logging.getLogger("websocket").setLevel(logging.ERROR)
logging.getLogger("urllib3").setLevel(logging.ERROR)

logger = logging.getLogger(__name__)


class Factories:
    """Simple container for miner factories"""

    def __init__(
        self,
        streamer_selector: StreamerSelectorFactory | None = None,
        client_session: ClientSessionFactory | None = None,
        clip_vod_watcher_runner: SlottedTaskRunnerFactory | None = None,
        gql: GQLFactory | None = None,
        ws_pool: WebSocketPoolFactory | None = None,
        weekly_rewards: (
            WeeklyRewardsProgressor.WeeklyRewardsProgressorFactory | None
        ) = None,
        watch_streak_recovery: (
            WatchStreakRecovery.WatchStreakRecoveryFactory | None
        ) = None,
        default_event_transformer: EventTransformerFactory[str] | None = None,
        event_manager_runner: SlottedTaskRunnerFactory | None = None,
        event_manager: EventManagerFactory | None = None,
        chat_manager: ChatManagerFactory | None = None,
    ):
        # Setup defaults for any None value
        self.streamer_selector = (
            streamer_selector
            if streamer_selector is not None
            else StreamerSelectorFactory()
        )
        """Factory that produces a streamer selector for use selecting streamers to watch"""
        self.client_session: ClientSessionFactory = (
            client_session if client_session is not None else client_session_factory
        )
        """Factory that produces ClientSessions"""
        clip_vod_watcher_runner = (
            clip_vod_watcher_runner if clip_vod_watcher_runner is not None else SlottedTaskRunnerThreadFactory()
        )
        self.gql = gql if gql is not None else GQLFactory()
        """Factory that produces Twitch GQL API integrations"""
        self.ws_pool = ws_pool if ws_pool is not None else DefaultWebSocketPoolFactory()
        """Factory that produces Twitch WebSocket Client Pools"""
        self.weekly_rewards = (
            weekly_rewards
            if weekly_rewards is not None
            else WeeklyRewardsProgressor.BasicWeeklyRewardsProgressorFactory(
                runner_factory=clip_vod_watcher_runner
            )
        )
        """Factory that produces Weekly Rewards Progressors"""
        self.watch_streak_recovery = (
            watch_streak_recovery
            if watch_streak_recovery is not None
            else WatchStreakRecovery.BasicWatchStreakRecoveryFactory(
                runner_factory=clip_vod_watcher_runner
            )
        )
        """Factory that produces Watch Streak Recoveries"""
        self.default_event_transformer = (
            default_event_transformer
            if default_event_transformer is not None
            else DefaultEventTransformerFactory()
        )
        """Factory that produces Event to String EventTransformers for use in event hooks"""
        self.event_manager = (
            event_manager
            if event_manager is not None
            else DefaultEventManagerFactory(
                runner_factory=event_manager_runner,
                transformer_factory=self.default_event_transformer,
            )
        )
        """Factory that produces EventManagers"""
        self.chat_manager = (
            chat_manager if chat_manager is not None else chat_manager_factory
        )


class TwitchChannelPointsMiner:
    __slots__ = [
        "username",
        "event_manager",
        "client_session",
        "twitch",
        "claim_drops_startup",
        "enable_analytics",
        "disable_ssl_cert_verification",
        "disable_at_in_nickname",
        "streamer_selector",
        "chat_manager",
        "campaigns",
        "streamers",
        "prediction_events",
        "background_tasks",
        "ws_pool",
        "session_id",
        "running",
        "start_datetime",
        "original_streamers",
        "logs_file",
        "queue_listener",
        "weekly_rewards_factory",
        "watch_streak_recovery_factory",
    ]

    def __init__(
        self,
        username: str,
        password: str = None,
        claim_drops_startup: bool = False,
        enable_analytics: bool = False,
        disable_ssl_cert_verification: bool = False,
        disable_at_in_nickname: bool = False,
        # Settings for logging and selenium as you can see.
        priority: StreamerSelector | list[StreamerSelector] | list[Priority] | Priority | None = None,
        # This settings will be global shared throughout Settings class
        logger_settings: LoggerSettings = LoggerSettings(),
        # Default values for all streamers
        streamer_settings: StreamerSettings = StreamerSettings(),
        # GQL Integration
        gql: AttemptStrategy | None = None,
        # True if we want to use the Hermes WebSocket API, False falls back to the old PubSub API
        use_hermes: bool = True,
        # Client session
        client_session_config: ClientSessionConfig = ClientSessionConfig(),
        # Weekly Rewards Progression
        weekly_rewards: (
            WeeklyRewardsProgressor.BasicConfiguration | Literal[False] | None
        ) = None,
        # Watch Streak Recovery
        watch_streak_recovery: (
            WatchStreakRecovery.BasicConfiguration | Literal[False] | None
        ) = None,
        # Event Management
        event_manager: EventManagerConfiguration | Literal[True] | None = True,
        # Event Handlers
        handlers: list[EventHandler | EventHandlerFactory] | None = None,
        # Factories
        factories: Factories | None = None,
    ):
        # Validate the user has changed default username and password
        startup_error = None
        if not username:
            startup_error = "No username"
        elif username == "your-twitch-username":
            startup_error = "Username not changed from default"
        elif not password:
            startup_error = "No password"
        elif password == "write-your-secure-psw":
            startup_error = "Password not changed from default"

        if startup_error is not None:
            logger.error("Please edit your configuration file (run.py) and try again.")
            logger.error(f"{startup_error}, exiting...")
            sys.exit(0)

        # This disables certificate verification and allows the connection to proceed, but also makes it vulnerable to man-in-the-middle (MITM) attacks.
        Settings.disable_ssl_cert_verification = disable_ssl_cert_verification

        Settings.disable_at_in_nickname = disable_at_in_nickname

        Settings.use_hermes = use_hermes

        # Wait for Twitch.tv connectivity with a timeout to avoid hanging forever
        error_printed = False
        connectivity_interval = 5
        connectivity_timeout = 60
        connectivity_start = time.time()
        while not internet_connection_available(host="twitch.tv", port=443):
            if not error_printed:
                logger.error("Waiting for Twitch.tv connectivity...")
                error_printed = True
            if (time.time() - connectivity_start) >= connectivity_timeout:
                logger.error("Unable to reach Twitch.tv after 60 seconds, exiting...")
                sys.exit(0)
            time.sleep(connectivity_interval)

        # Analytics switch
        Settings.enable_analytics = enable_analytics

        if enable_analytics is True:
            Settings.analytics_path = os.path.join(
                Path().absolute(), "analytics", username
            )
            Path(Settings.analytics_path).mkdir(parents=True, exist_ok=True)

        self.username = username

        # Set as global config
        Settings.logger = logger_settings

        # Init as default all the missing values
        streamer_settings.default()
        streamer_settings.bet.default()
        Settings.streamer_settings = streamer_settings

        # State objects
        self.campaigns: dict[str, Campaign] = dict()
        self.streamers: list[Streamer] = []
        self.prediction_events: dict[str, PredictionEvent] = dict()
        self.background_tasks: list[threading.Thread] = []

        # Factory setup
        factories = factories if factories is not None else Factories()

        # Default event transformer
        default_event_transformer = factories.default_event_transformer.create(
            logger_settings, self.username
        )

        # Set up event manager
        self.event_manager = factories.event_manager.create(
            config=event_manager,
            settings=logger_settings,
            account_username=self.username,
            background_tasks=self.background_tasks,
        )

        # Add handlers to event manager
        if handlers is not None:
            for handler in handlers:
                if isinstance(handler, EventHandlerFactory):
                    handler = handler(
                        logger_settings,
                        self.background_tasks,
                        default_event_transformer,
                        self.username,
                    )
                self.event_manager.add_handler(handler)

        # Add hooks to event manager
        for hook in logger_settings.hooks:
            self.event_manager.add_handler(
                EventHookAdapter(
                    hook=hook,
                    transformer=default_event_transformer,
                )
            )

        # Client session
        self.client_session = factories.client_session(
            username=username,
            password=password,
            config=client_session_config,
        )

        # GQL API
        # TODO timeout configuration
        gql_request_timeout = None
        gql_api = factories.gql.create(
            client_session=self.client_session,
            strategy=gql,
            request_timeout=gql_request_timeout,
        )

        # Twitch API
        self.twitch = Twitch(
            event_manager=self.event_manager,
            username=username,
            client_session=self.client_session,
            gql=gql_api,
        )

        # WebSockets
        self.ws_pool = factories.ws_pool.create(
            self.twitch, self.event_manager, use_hermes
        )

        # Weekly reward progression
        factories.weekly_rewards.create(
            config=weekly_rewards,
            twitch=self.twitch,
            streamers=self.streamers,
            background_tasks=self.background_tasks,
            event_manager=self.event_manager,
        )

        # Watch streak recovery
        factories.watch_streak_recovery.create(
            config=watch_streak_recovery,
            twitch=self.twitch,
            streamers=self.streamers,
            background_tasks=self.background_tasks,
            event_manager=self.event_manager,
        )

        self.claim_drops_startup = claim_drops_startup

        # Streamer Selector
        self.streamer_selector = factories.streamer_selector.create(priority)

        # Chat manager
        self.chat_manager = factories.chat_manager(
            self.username,
            self.streamers,
            self.background_tasks,
            self.event_manager,
            self.twitch.client_session,
        )

        # Remaining state
        self.session_id = str(uuid.uuid4())
        self.running = False
        self.start_datetime = None
        self.original_streamers = []

        # Reset logging
        logging.basicConfig(handlers=[], force=True)
        # Setup logging based on settings
        # TODO factory setup
        self.logs_file, self.queue_listener = configure_loggers(
            self.username, logger_settings
        )

        # Check for the latest version of the script
        current_version, github_version = check_versions()

        logger.info(
            f"Twitch Channel Points Miner-{current_version} (fork by mpforce1)",
            extra={"force_console": True}
        )
        logger.info(
            "https://github.com/mpforce1/Twitch-Channel-Points-Miner",
            extra={"force_console": True},
        )

        if github_version == "0.0.0":
            logger.error(
                "Unable to detect if you have the latest version of this script",
                extra={"force_console": True},
            )
        elif current_version != github_version:
            logger.info(
                f"You are running version {current_version} of this script",
                extra={"force_console": True},
            )
            logger.info(
                f"The latest version on GitHub is {github_version}",
                extra={"force_console": True},
            )

        # Setup termination signals for miner shutdown
        for sign in [signal.SIGINT, signal.SIGSEGV, signal.SIGTERM]:
            signal.signal(sign, self.end_signal)

    def analytics(
        self,
        host: str = "127.0.0.1",
        port: int = 5000,
        refresh: int = 5,
        days_ago: int = 7,
    ):
        # Analytics switch
        if Settings.enable_analytics is True:
            from TwitchChannelPointsMiner.classes.AnalyticsServer import AnalyticsServer

            days_ago = days_ago if days_ago <= 365 * 15 else 365 * 15
            http_server = AnalyticsServer(
                host=host,
                port=port,
                refresh=refresh,
                days_ago=days_ago,
                username=self.username,
            )
            http_server.daemon = True
            http_server.name = "Analytics Thread"
            http_server.start()
        else:
            logger.error(
                "Can't start analytics(), please set enable_analytics=True",
                extra={"force_console": True},
            )

    def dashboard(
        self,
        host: str = "127.0.0.1",
        port: int = 5025,
        data_dir: str | Path | None = None,
    ):
        from TwitchChannelPointsMiner.dashboard import (
            DashboardServer,
            create_dashboard,
        )

        state, handler = create_dashboard(
            username=self.username,
            data_dir=Path(data_dir) if data_dir is not None else None,
        )
        state.attach_miner(self)
        server = DashboardServer(state=state, host=host, port=port)
        handler.attach_server(server)
        self.event_manager.add_handler(handler)
        server.start()
        return server

    def mine(
        self,
        streamers: list[Streamer | str] | None = None,
        blacklist: list[str] | None = None,
        followers: bool = False,
        followers_order: FollowersOrder = FollowersOrder.ASC,
    ):
        self.run(
            streamers=streamers,
            blacklist=blacklist,
            followers=followers,
            followers_order=followers_order,
        )

    def run(
        self,
        streamers: list[Streamer | str] | None = None,
        blacklist: list[str] | None = None,
        followers: bool = False,
        followers_order: FollowersOrder = FollowersOrder.ASC,
    ):
        if self.running:
            logger.error(
                "You can't start multiple sessions of this instance!",
                extra={"force_console": True},
            )
            return

        streamers_input = [] if streamers is None else list(streamers)
        blacklist_input = (
            [] if blacklist is None else [normalise_username(n) for n in blacklist]
        )

        logger.info(
            f"Start session: '{self.session_id}'",
            extra={"emoji": ":bomb:", "force_console": True},
        )
        self.running = True
        self.start_datetime = datetime.now()

        try:
            self.twitch.login()

            streamers_pre_loaded: list[tuple[str, StreamerSource]] = []
            streamers_dict: dict[str, str | Streamer] = {}

            for streamer in streamers_input:
                raw_username = (
                    streamer.username
                    if isinstance(streamer, Streamer)
                    else str(streamer)
                )
                username = normalise_username(raw_username)
                if username in streamers_dict:
                    logger.warning(
                        f"Duplicate found in streamers list, ignoring duplicate. Please remove one of '{raw_username}'.",
                        extra={"force_console": True},
                    )
                    continue
                if username not in blacklist_input:
                    streamers_pre_loaded.append((username, StreamerSource.Streamers))
                    streamers_dict[username] = streamer

            if followers is True:
                followers_array = self.twitch.get_followers(order=followers_order)
                logger.info(
                    f"Load {len(followers_array)} followers from your profile!",
                    extra={"emoji": ":clipboard:", "force_console": True},
                )
                for username in followers_array:
                    norm = normalise_username(username)
                    if norm not in streamers_dict and norm not in blacklist_input:
                        streamers_pre_loaded.append((norm, StreamerSource.Followers))
                        streamers_dict[norm] = norm

            logger.info(
                f"Loading data for {len(streamers_pre_loaded)} streamers. Please wait...",
                extra={"emoji": ":nerd_face:", "force_console": True},
            )
            load_workers = max(1, min(10, len(streamers_pre_loaded))) if streamers_pre_loaded else 0

            def build_streamer(username: str, source: StreamerSource):
                streamer_obj = streamers_dict[username]
                streamer: Streamer = (
                    streamer_obj
                    if isinstance(streamer_obj, Streamer)
                    else Streamer(username)
                )
                streamer.source = source
                streamer.channel_id = self.twitch.get_channel_id(username)
                streamer.settings = set_default_settings(
                    streamer.settings, Settings.streamer_settings
                )
                streamer.settings.bet = set_default_settings(
                    streamer.settings.bet, Settings.streamer_settings.bet
                )
                return streamer

            streamers_loaded: list[None | Streamer] = [None] * len(streamers_pre_loaded)
            if streamers_pre_loaded:
                with ThreadPoolExecutor(max_workers=load_workers or 1) as executor:
                    futures = {
                        executor.submit(build_streamer, username, source): index
                        for index, (username, source) in enumerate(streamers_pre_loaded)
                    }
                    for future in as_completed(futures):
                        index = futures[future]
                        username, _ = streamers_pre_loaded[index]
                        try:
                            streamers_loaded[index] = future.result()
                        except StreamerDoesNotExistException:
                            logger.info(
                                f"Streamer {Settings.logger.anonymiser.username(username)} does not exist",
                                extra={"emoji": ":cry:", "force_console": True},
                            )
                        except Exception:
                            logger.error(
                                f"Failed to load streamer {Settings.logger.anonymiser.username(username)}",
                                extra={"force_console": True},
                                exc_info=True,
                            )

            self.streamers.extend([
                streamer for streamer in streamers_loaded if streamer is not None
            ])

            # Populate the streamers with default values.
            # 1. Load channel points and auto-claim bonus
            # 2. Check if streamers are online
            # 3. DEACTIVATED: Check if the user is a moderator. (was used before the 5th of April 2021 to deactivate predictions)
            invalid_streamers = self.twitch.initialize_streamers_context(self.streamers)
            if invalid_streamers:
                # Keep original list
                self.streamers[:] = [streamer for streamer in self.streamers if streamer.username not in invalid_streamers]
                if len(self.streamers) == 0:
                    logger.error(
                        "No valid streamers available after initialization.",
                        extra={"force_console": True},
                    )
                    self.end("No valid streamer in config")
                    return

            self.original_streamers = [
                streamer.channel_points for streamer in self.streamers
            ]

            # Miner Systems
            # TODO system config options

            drops_system = DropsSystem(
                campaigns=self.campaigns,
                streamers=self.streamers,
                twitch=self.twitch,
                event_manager=self.event_manager,
            )

            streamer_system = StreamerSystem(
                twitch=self.twitch,
                streamers=self.streamers,
                event_manager=self.event_manager,
            )

            stream_system = StreamSystem(
                twitch=self.twitch,
                campaigns=self.campaigns,
                streamers=self.streamers,
                event_manager=self.event_manager,
            )

            prediction_system_factory = PredictionTrackingSystemFactory()
            predictor_factory = BasicPredictorFactory(create_timer=threading.Timer)
            prediction_system = prediction_system_factory.create(
                streamers=self.streamers,
                prediction_events=self.prediction_events,
                event_manager=self.event_manager,
                predictor=predictor_factory.create(
                    twitch=self.twitch,
                    streamers=self.streamers,
                    prediction_events=self.prediction_events,
                    event_manager=self.event_manager
                )
            )

            notification_system = NotificationsSystem(
                streamers=self.streamers,
                drops_system=drops_system,
                event_manager=self.event_manager,
            )

            # Claim any drops now
            if self.claim_drops_startup is True:
                drops_system.claim_all_drops()

            # If we have at least one streamer with settings = make_predictions True
            make_predictions = at_least_one_value_in_settings_is(
                self.streamers, "make_predictions", True
            )

            background_task_sleep_step = timedelta(seconds=5).total_seconds()

            # If we have at least one streamer with settings.claim_drops ALL or LINKED
            # Spawn a thread for sync inventory and dashboard
            any_streamer_claim_drops = False
            for streamer in self.streamers:
                if streamer.settings.claim_drops in {DropsMode.ALL, DropsMode.LINKED}:
                    any_streamer_claim_drops = True
                    break
            if any_streamer_claim_drops:
                # TODO config + factory setup
                drops_campaign_updater = DropsCampaignUpdater(
                    streamers=self.streamers,
                    twitch=self.twitch,
                    stream_system=stream_system,
                )
                drops_campaign_updater.start()
                self.background_tasks.append(drops_campaign_updater)

                drops_claimer = DropsClaimer(
                    event_manager=self.event_manager,
                    twitch=self.twitch,
                    inventory_system=drops_system,
                )
                drops_claimer.start()
                self.background_tasks.append(drops_claimer)

            minute_watcher_thread = threading.Thread(
                target=self.twitch.send_minute_watched_events,
                args=(self.campaigns, self.streamers, self.streamer_selector),
            )
            minute_watcher_thread.name = "Minute watcher"
            minute_watcher_thread.start()
            self.background_tasks.append(minute_watcher_thread)

            # Periodic task to update the client version
            update_client_version_period = timedelta(hours=10).total_seconds()
            update_client_version_thread = threading.Thread(
                target=lambda: interruptible_repeating_task(
                    self.twitch.update_client_version,
                    lambda: self.running,
                    lambda: self.client_session.version_outdated,
                    update_client_version_period,
                    background_task_sleep_step,
                ),
            )
            update_client_version_thread.name = "Update client version"
            update_client_version_thread.start()
            self.background_tasks.append(update_client_version_thread)

            # Periodic task to sync gift subs
            sync_gift_subs_period = timedelta(minutes=30).total_seconds()
            sync_gift_subs_step = 1.0
            sync_gift_subs_thread = threading.Thread(
                target=self.twitch.sync_gift_subs,
                args=(
                    self.streamers,
                    sync_gift_subs_period,
                    sync_gift_subs_step,
                ),
            )
            sync_gift_subs_thread.name = "Sync gift subs"
            sync_gift_subs_thread.start()
            self.background_tasks.append(sync_gift_subs_thread)

            # WebSocket
            pubsub_handlers = [
                PubSubHandler(
                    streamer_system=streamer_system,
                    stream_system=stream_system,
                    prediction_system=prediction_system,
                    notification_system=notification_system,
                    drops_system=drops_system,
                    parser=WebSocketJsonParser(),
                )
            ]
            for listener in pubsub_handlers:
                self.ws_pool.add_listener(listener)
            self.ws_pool.start()

            # Subscribe to community-points-user. Get update for points spent or gains
            user_id = self.client_session.login.get_user_id()
            # print(f"!!!!!!!!!!!!!! USER_ID: {user_id}")

            # Fixes 'ERR_BADAUTH'
            if not user_id:
                logger.error(
                    "No user_id, exiting...",
                    extra={"force_console": True},
                )
                self.end("Unable to get user id")
                return

            self.ws_pool.submit(
                PubsubTopic(
                    "community-points-user-v1",
                    user_id=user_id,
                )
            )

            # Going to subscribe to predictions-user-v1. Get update when we place a new prediction (confirm)
            if make_predictions is True:
                self.ws_pool.submit(
                    PubsubTopic(
                        "predictions-user-v1",
                        user_id=user_id,
                    )
                )

            # on-site-notifications gives us information about claimable drops and gift subs
            self.ws_pool.submit(PubsubTopic("onsite-notifications", user_id=user_id))

            # user-subscribe-events-v1 gives us subscription related events (e.g. new gift subs)
            self.ws_pool.submit(
                PubsubTopic("user-subscribe-events-v1", user_id=user_id)
            )

            # viewer-milestones gives us information about recovered streaks
            self.ws_pool.submit(PubsubTopic("viewer-milestones", user_id=user_id))

            # user-drop-events gives us information about drops campaigns
            if any_streamer_claim_drops:
                self.ws_pool.submit(PubsubTopic("user-drop-events", user_id=user_id))

            for streamer in self.streamers:
                self.ws_pool.submit(
                    PubsubTopic("video-playback-by-id", channel_id=streamer.channel_id)
                )

                if streamer.settings.follow_raid is True:
                    self.ws_pool.submit(
                        PubsubTopic("raid", channel_id=streamer.channel_id)
                    )

                if streamer.settings.make_predictions is True:
                    self.ws_pool.submit(
                        PubsubTopic(
                            "predictions-channel-v1", channel_id=streamer.channel_id
                        )
                    )

                if streamer.settings.claim_moments is True:
                    self.ws_pool.submit(
                        PubsubTopic(
                            "community-moments-channel-v1",
                            channel_id=streamer.channel_id,
                        )
                    )

                if streamer.settings.community_goals is True:
                    self.ws_pool.submit(
                        PubsubTopic(
                            "community-points-channel-v1",
                            channel_id=streamer.channel_id,
                        )
                    )

                if streamer.settings.weekly_rewards is True:
                    self.ws_pool.submit(
                        PubsubTopic(
                            "weekly-rewards",
                            user_id=user_id,
                            channel_id=streamer.channel_id,
                        )
                    )

            # Periodic task to check the websockets for stale connections
            websocket_jitter_min = timedelta(seconds=20).total_seconds()
            websocket_jitter_max = timedelta(seconds=60).total_seconds()

            def websocket_task():
                while (
                    self.running
                    and self.ws_pool is not None
                    and interruptible_sleep(
                        lambda: self.running,
                        random.uniform(websocket_jitter_min, websocket_jitter_max),
                        background_task_sleep_step,
                    )
                ):
                    try:
                        self.ws_pool.check_stale_connections()
                    except Exception as e:
                        # Report the error but allow the task to continue
                        logger.error(f"Error when checking stale websocket connections: {e}")
                        self.event_manager.manage(
                            Error(
                                context="WebSocket",
                                message="Error when checking stale websocket connections: ",
                                error=e,
                            )
                        )

            ws_thread = threading.Thread(target=websocket_task)
            ws_thread.name = "WebSocket check stale connections"
            ws_thread.start()
            self.background_tasks.append(ws_thread)

            # Periodic task to refresh all channel points contexts
            context_refresh_period = timedelta(minutes=30).total_seconds()
            context_refresh_thread = threading.Thread(
                target=lambda: interruptible_repeating_task(
                    lambda: self.twitch.refresh_streamer_contexts(self.streamers),
                    lambda: self.running,
                    lambda: False,
                    context_refresh_period,
                    background_task_sleep_step,
                ),
            )
            context_refresh_thread.name = "Refresh channel points contexts"
            context_refresh_thread.start()
            self.background_tasks.append(context_refresh_thread)

            # General streamer state
            sync_streamer_state_period = timedelta(minutes=60).total_seconds()
            sync_streamer_state_thread = threading.Thread(
                name="Sync Streamer State",
                target=self.twitch.sync_streamers_state,
                args=(self.streamers, sync_streamer_state_period),
            )
            sync_streamer_state_thread.start()
            self.background_tasks.append(sync_streamer_state_thread)

            # Main loop, sleeps and checks on background tasks/running state
            main_loop_period = timedelta(seconds=30).total_seconds()

            def not_is_alive(thread: threading.Thread):
                return not thread.is_alive()

            while self.running:
                interruptible_sleep(lambda: self.running, main_loop_period, 5)
                if any(map(not_is_alive, self.background_tasks)):
                    stopped = list(map(lambda task: task.name, filter(not_is_alive, self.background_tasks)))
                    logger.error(
                        f"Background task(s) {stopped} have stopped working. Stopping application.",
                        extra={"force_console": True},
                    )
                    self.event_manager.manage(
                        Error(
                            context="Background tasks",
                            message=f"{stopped} have stopped working. Stopping application.",
                            error=None,
                        )
                    )
                    break
        except Exception as e:
            logger.exception(
                f"Error in main miner loop",
                exc_info=e,
                extra={"force_console": True},
            )
            self.event_manager.manage(
                Error(
                    context="Main Miner Loop",
                    message="Error in main miner loop",
                    error=e
                )
            )
        finally:
            logger.info(
                f"Shutting down",
                extra={"force_console": True},
            )
            self.end("Top Level Error")

    def end_signal(self, signum, frame):
        if not self.running:
            return

        logger.info(
            "CTRL+C Detected! Please wait just a moment!",
            extra={"force_console": True},
        )
        self.end("CTRL-C")

    def end(self, reason: str):
        if not self.running:
            return

        self.event_manager.manage(Shutdown(reason=reason))

        logger.info("Shutting down services")
        self.running = self.twitch.running = False
        self.chat_manager.stop()
        self.event_manager.shutdown()

        logger.info("Shutting down background tasks")
        for task in self.background_tasks:
            logger.info(f"Shutting down {task.name}")
            task.join()

        logger.info("Shutting down websocket pool")
        if self.ws_pool is not None:
            self.ws_pool.end()

        logger.info("Shutting down HTTP Session")
        if self.client_session is not None:
            self.client_session.session.close()

        # Check if all the mutex are unlocked.
        # Prevent breaks of .json file
        logger.info("Preparing streamer json files")
        for streamer in self.streamers:
            if streamer.mutex.locked():
                streamer.mutex.acquire()
                streamer.mutex.release()

        self.__print_report()

        # Stop the queue listener to make sure all messages have been logged
        logger.info("Closing logger")
        self.queue_listener.stop()
        print("Miner shut down")
        sys.exit(0)

    def __print_report(self):
        print("\n")
        logger.info(
            f"Ending session: '{self.session_id}'", extra={"emoji": ":stop_sign:"}
        )
        if self.logs_file is not None:
            redacted_logs_file = self.logs_file.replace(self.username, Settings.logger.anonymiser.username(self.username))
            logger.info(
                f"Logs file: {redacted_logs_file}", extra={"emoji": ":page_facing_up:"}
            )
        logger.info(
            f"Duration {datetime.now() - self.start_datetime}",
            extra={"emoji": ":hourglass:"},
        )

        if not Settings.logger.less and self.prediction_events != {}:
            print("")
            for event_id in self.prediction_events:
                try:
                    event = self.prediction_events[event_id]
                    streamer = find_streamer(self.streamers, event_id)
                    if (
                            event.prediction is not None
                            and streamer.settings.make_predictions is True
                    ):
                        logger.info(
                            f"{streamer.settings.bet}",
                            extra={"emoji": ":wrench:"},
                        )
                        if streamer.settings.bet.filter_condition is not None:
                            logger.info(
                                f"{streamer.settings.bet.filter_condition}",
                                extra={"emoji": ":pushpin:"},
                            )
                        logger.info(
                            f"{event.describe_result()}",
                            extra={"emoji": ":bar_chart:"},
                        )
                except KeyError:
                    pass

        print("")
        for streamer_index in range(0, len(self.streamers)):
            if self.streamers[streamer_index].history != {}:
                gained = self.streamers[streamer_index].channel_points - self.original_streamers[streamer_index]

                from colorama import Fore
                streamer_highlight = Fore.YELLOW

                streamer_gain = (
                    f"{streamer_highlight}{self.streamers[streamer_index]}{Fore.RESET}, Total Points Gained: {millify(gained)}"
                    if Settings.logger.less
                    else f"{streamer_highlight}{repr(self.streamers[streamer_index])}{Fore.RESET}, Total Points Gained (after farming - before farming): {millify(gained)}"
                )

                indent = ' ' * 25
                streamer_history = '\n'.join(
                    f"{indent}{history}" for history in self.streamers[streamer_index].print_history().split('; ')
                )

                logger.info(
                    f"{streamer_gain}\n{streamer_history}",
                    extra={"emoji": ":moneybag:"},
                )
