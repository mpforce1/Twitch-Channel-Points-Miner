# -*- coding: utf-8 -*-

import logging

from colorama import Fore

from TwitchChannelPointsMiner import TwitchChannelPointsMiner
from TwitchChannelPointsMiner.classes import WatchStreakRecovery, WeeklyRewardsProgressor
from TwitchChannelPointsMiner.classes.Anonymiser import ConsistentAnonymiser
from TwitchChannelPointsMiner.classes.Chat import ChatPresence
from TwitchChannelPointsMiner.classes.Settings import Priority, Events, FollowersOrder
from TwitchChannelPointsMiner.classes.Translator import Translator
from TwitchChannelPointsMiner.classes.entities.Bet import (
    Strategy, BetSettings, Condition, OutcomeKeys,
    FilterCondition, DelayMode
)
from TwitchChannelPointsMiner.classes.entities.Streamer import HLSSettings, Streamer, StreamerSettings
from TwitchChannelPointsMiner.classes.events.handlers.hooks import discord, gotify, matrix, pushover, telegram, webhook
from TwitchChannelPointsMiner.logger import LoggerSettings, ColorPalette
from TwitchChannelPointsMiner.utils import AttemptStrategy

twitch_miner = TwitchChannelPointsMiner(
    username="your-twitch-username",
    password="write-your-secure-psw",           # If no password will be provided, the script will ask interactively
    claim_drops_startup=False,                  # If you want to auto claim all drops from Twitch inventory on the startup
    priority=[                                  # Custom priority in this case for example:
        Priority.STREAK,                        # - We want first of all to catch all watch streak from all streamers
        Priority.DROPS,                         # - When we don't have anymore watch streak to catch, wait until all drops are collected over the streamers
        Priority.ORDER                          # - When we have all of the drops claimed and no watch-streak available, use the order priority (POINTS_ASCENDING, POINTS_DESCENDING)
    ],
    enable_analytics=False,                     # Disables Analytics if False. Disabling it significantly reduces memory consumption
    disable_ssl_cert_verification=False,        # Set to True at your own risk and only to fix SSL: CERTIFICATE_VERIFY_FAILED error
    disable_at_in_nickname=False,               # Set to True if you want to check for your nickname mentions in the chat even without @ sign
    use_hermes=False,                           # Set to True if you want to use the Hermes WebSocket API instead of the PubSub WebSocket API
    logger_settings=LoggerSettings(
        save=True,                              # If you want to save logs in a file (suggested)
        console_enabled=True,                   # Set to False to disable console logging
        console_level=logging.INFO,             # Level of logs - use logging.DEBUG for more info
        console_username=False,                 # Adds a username to every console log line if True. Also adds it to Telegram, Discord, etc. Useful when you have several accounts
        console_truncate=False,                 # Set to an int (e.g. 30) to cause logs to truncate to that many characters, set to "console" to automatically truncate to your console width
        auto_clear=True,                        # Create a file rotation handler with interval = 1D and backupCount = 7 if True (default)
        time_zone="",                           # Set a specific time zone for console and file loggers. Use tz database names. Example: "America/Denver"
        file_level=logging.DEBUG,               # Level of logs - If you think the log file it's too big, use logging.INFO
        emoji=True,                             # On Windows, we have a problem printing emoji. Set to false if you have a problem
        username=None,                          # Set to a string (e.g. "myusername") to prepend a username to each log message
        less=False,                             # If you think that the logs are too verbose, set this to True
        colored=True,                           # If you want to print colored text
        color_palette=ColorPalette(             # You can also create a custom palette color (for the common message).
            STREAMER_online="GREEN",            # Don't worry about lower/upper case. The script will parse all the values.
            streamer_offline="red",             # Read more in README.md
            BET_wiN=Fore.MAGENTA                # Color allowed are: [BLACK, RED, GREEN, YELLOW, BLUE, MAGENTA, CYAN, WHITE, RESET].
        ),
        redact_secrets=False,                                                         # Set to True to redact secrets like passwords or authentication tokens
        anonymiser=ConsistentAnonymiser(                                              # Set this to an Anonymiser to anonymise channel usernames, ids, and points
            random_points_min=100,                                                    # Optionally set this to set the per channel minimum for the random channel points
            random_points_max=1_000_000                                               # Optionally set this to se the per channel maximum for the random channel points
        ),
        translator=Translator(            # Set this to override Translation for Event strings in default handler messages, can be left as None for the default English translation
            locales_directory="locales",  # The directory containing your locale files
            default_locale="en",          # The default locale to use
        ),
        locale="en",                      # Override the default locale
    ),
    handlers=[                                                                      # An optional list of EventHandler or EventHandlerFactory, these will recieve Events generated by the miner
        telegram(                                                                   # You can omit or set to None if you don't want to receive updates on Telegram
            chat_id=123456789,                                                      # Chat ID to send messages @getmyid_bot
            token="123456789:shfuihreuifheuifhiu34578347",                          # Telegram API token @BotFather
            events=[Events.STREAMER_ONLINE, Events.STREAMER_OFFLINE,
                    Events.PREDICTION_LOSE, Events.CHAT_MENTION],                          # Only these events will be sent to the chat
            disable_notification=True,                                              # Revoke the notification (sound/vibration)
        ),
        discord(
            webhook_api_url="https://discord.com/api/webhooks/0123456789/0a1B2c3D4e5F6g7H8i9J",  # Discord Webhook URL
            events=[Events.STREAMER_ONLINE, Events.STREAMER_OFFLINE,
                    Events.PREDICTION_LOSE, Events.CHAT_MENTION],                                       # Only these events will be sent to the chat
        ),
        discord(                                                                                 # Add as many additional handlers, of each type, as required
            webhook_api_url="https://discord.com/api/webhooks/9876543210/78ad737ba0e951cdfbde",
            events=[Events.GAIN_FOR_RAID, Events.GAIN_FOR_WATCH,
                    Events.GAIN_FOR_CLAIM, Events.GAIN_FOR_WATCH_STREAK],
        ),
        webhook(
            webhook_api_url="https://example.com/webhook",                                 # Webhook URL
            method="get",                                                           # GET or POST
            events=[Events.STREAMER_ONLINE, Events.STREAMER_OFFLINE,
                    Events.PREDICTION_LOSE, Events.CHAT_MENTION],                          # Only these events will be sent to the endpoint
        ),
        matrix(
            username="twitch_miner",                                                   # Matrix username (without homeserver)
            password="...",                                                            # Matrix password
            homeserver="matrix.org",                                                   # Matrix homeserver
            room_id="...",                                                             # Room ID
            events=[Events.STREAMER_ONLINE, Events.STREAMER_OFFLINE,
                    Events.PREDICTION_LOSE],                                           # Only these events will be sent
        ),
        pushover(
            userkey="YOUR-ACCOUNT-TOKEN",                                             # Login to https://pushover.net/, the user token is on the main page
            token="YOUR-APPLICATION-TOKEN",                                           # Create a application on the website, and use the token shown in your application
            priority=0,                                                               # Read more about priority here: https://pushover.net/api#priority
            sound="pushover",                                                         # A list of sounds can be found here: https://pushover.net/api#sounds
            events=[Events.CHAT_MENTION, Events.DROP_CLAIM],                          # Only these events will be sent
        ),
        gotify(
            webhook_api_url="https://example.com/message?token=TOKEN",       # The URL of the Gotify server
            priority=8,                                               # The message priority (higher is more important) (https://gotify.net/docs/priority#how-clients-handle-priorities)
            events=[Events.STREAMER_ONLINE, Events.STREAMER_OFFLINE,
                    Events.PREDICTION_LOSE, Events.CHAT_MENTION],            # Only these events will be sent
        ),
    ],
    streamer_settings=StreamerSettings(
        make_predictions=True,                  # If you want to Bet / Make prediction
        follow_raid=True,                       # Follow raid to obtain more points
        claim_drops=True,                       # We can't filter rewards base on stream. Set to False for skip viewing counter increase and you will never obtain a drop reward from this script. Issue #21
        claim_moments=True,                     # If set to True, https://help.twitch.tv/s/article/moments will be claimed when available
        watch_streak=True,                      # If a streamer go online change the priority of streamers array and catch the watch screak. Issue #11
        community_goals=False,                  # If True, contributes the max channel points per stream to the streamers' community challenge goals
        chat=ChatPresence.ONLINE,               # Join irc chat to increase watch-time [ALWAYS, NEVER, ONLINE, OFFLINE]
        simulate_hls_playback=HLSSettings(      # Set to False to disable HLS playback.
            refresh_before=120,                 # Set to the number of seconds before expiry to refresh the PlaybackAccessToken.
            watch_all_segments="drops",         # Set to "enable", "disable", or "drops" to control the playback mode
        ),
        weekly_rewards=True,                    # Automatically progress Weekly Rewards
        points_limit=50000,                     # The limit on the number of points the miner will attempt to mine for the` Streamer
        bet=BetSettings(
            strategy=Strategy.SMART,            # Choose you strategy!
            percentage=5,                       # Place the x% of your channel points
            percentage_gap=20,                  # Gap difference between outcomesA and outcomesB (for SMART strategy)
            max_points=50000,                   # If the x percentage of your channel points is gt bet_max_points set this value
            stealth_mode=True,                  # If the calculated amount of channel points is GT the highest bet, place the highest value minus 1-2 points Issue #33
            delay_mode=DelayMode.FROM_END,      # When placing a bet, we will wait until `delay` seconds before the end of the timer
            delay=6,
            minimum_points=20000,               # Place the bet only if we have at least 20k points. Issue #113
            filter_condition=FilterCondition(
                by=OutcomeKeys.TOTAL_USERS,     # Where apply the filter. Allowed [PERCENTAGE_USERS, ODDS_PERCENTAGE, ODDS, TOP_POINTS, TOTAL_USERS, TOTAL_POINTS]
                where=Condition.LTE,            # 'by' must be [GT, LT, GTE, LTE] than value
                value=800
            )
        )
    ),
    gql=AttemptStrategy(
        attempts=3,                             # Number of attempts to make per GQL request
        attempt_interval_seconds=1              # Number of seconds to wait between attempts
    ),
    weekly_rewards=WeeklyRewardsProgressor.BasicConfiguration(     # Set to None in order to use this default configuration, False to disable, can also use a custom factory
        max_concurrent=2,                                          # The maximum number of streamers to attempt to progress concurrently
        max_clip_watch_seconds=30,                                 # The maximum number of seconds to attempt to watch Clips
        max_vod_watch_seconds=8*60,                                # The maximum number of seconds to attempt to watch VODs
        interval_seconds=20,                                       # The number of seconds between checking if a streamer needs progression
        max_failures_per_streamer=1,                               # The maximum number of failed progression attempts for each streamer before they get put on cooldown
        failure_cooldown_seconds=60*60,                            # The number of seconds a streamer is on cooldown, during which time we won't attempt to make progress
    ),
    watch_streak_recovery=WatchStreakRecovery.BasicConfiguration(  # Same as weekly_rewards
        max_concurrent=2,
        max_clip_watch_seconds=30,
        max_vod_watch_seconds=8*60,
        interval_seconds=20,
        max_failures_per_streamer=1,
        failure_cooldown_seconds=60*60,
    ),
)

# You can customize the settings for each streamer. If not settings were provided, the script would use the streamer_settings from TwitchChannelPointsMiner.
# If no streamer_settings are provided in TwitchChannelPointsMiner the script will use default settings.
# The streamers array can be a String -> username or Streamer instance.

# The settings priority are: settings in mine function, settings in TwitchChannelPointsMiner instance, default settings.
# For example, if in the mine function you don't provide any value for 'make_prediction' but you have set it on TwitchChannelPointsMiner instance, the script will take the value from here.
# If you haven't set any value even in the instance the default one will be used

#twitch_miner.analytics(host="127.0.0.1", port=5000, refresh=5, days_ago=7)   # Start the Analytics web-server
#twitch_miner.dashboard(host="127.0.0.1", port=5025)   # Start the Material 3 Expressive web dashboard

twitch_miner.mine(
    [
        Streamer("streamer-username01", settings=StreamerSettings(make_predictions=True  , follow_raid=False , claim_drops=True  , watch_streak=True , community_goals=False , bet=BetSettings(strategy=Strategy.SMART      , percentage=5 , stealth_mode=True,  percentage_gap=20 , max_points=234   , filter_condition=FilterCondition(by=OutcomeKeys.TOTAL_USERS,      where=Condition.LTE, value=800 ) ) )),
        Streamer("streamer-username02", settings=StreamerSettings(make_predictions=False , follow_raid=True  , claim_drops=False ,                                             bet=BetSettings(strategy=Strategy.PERCENTAGE , percentage=5 , stealth_mode=False, percentage_gap=20 , max_points=1234  , filter_condition=FilterCondition(by=OutcomeKeys.TOTAL_POINTS,     where=Condition.GTE, value=250 ) ) )),
        Streamer("streamer-username03", settings=StreamerSettings(make_predictions=True  , follow_raid=False ,                     watch_streak=True , community_goals=True  , bet=BetSettings(strategy=Strategy.SMART      , percentage=5 , stealth_mode=False, percentage_gap=30 , max_points=50000 , filter_condition=FilterCondition(by=OutcomeKeys.ODDS,             where=Condition.LT,  value=300 ) ) )),
        Streamer("streamer-username04", settings=StreamerSettings(make_predictions=False , follow_raid=True  ,                     watch_streak=True ,                                                                                                                                                                                                                                                       )),
        Streamer("streamer-username05", settings=StreamerSettings(make_predictions=True  , follow_raid=True  , claim_drops=True ,  watch_streak=True , community_goals=True  , bet=BetSettings(strategy=Strategy.HIGH_ODDS  , percentage=7 , stealth_mode=True,  percentage_gap=20 , max_points=90    , filter_condition=FilterCondition(by=OutcomeKeys.PERCENTAGE_USERS, where=Condition.GTE, value=300 ) ) )),
        Streamer("streamer-username06"),
        Streamer("streamer-username07"),
        Streamer("streamer-username08"),
        "streamer-username09",
        "streamer-username10",
        "streamer-username11"
    ],                                  # Array of streamers (order = priority)
    followers=False,                    # Automatic download the list of your followers
    followers_order=FollowersOrder.ASC  # Sort the followers list by follow date. ASC or DESC
)
