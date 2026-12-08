import logging
from typing import Callable, Any

from TwitchChannelPointsMiner.JsonParser import (
    InvalidJsonShapeError,
    expect_int,
    expect_str,
    describe_value,
    expect_dict,
    parse_expected_value,
    parse_value,
    list_parser,
    expect_bool,
    optional_parser,
    expect_iso_8601,
    expect_list,
    JsonParentContext,
    dig,
    expect_any,
    with_default,
)
from TwitchChannelPointsMiner.classes.entities.GiftSub import GiftSub, Gifter, Target
from TwitchChannelPointsMiner.classes.gql.Errors import (
    GQLResponseErrors,
)
from TwitchChannelPointsMiner.classes.gql.data.response import (
    ChannelPointsContext,
    Predictions,
    Drops,
    PlaybackAccessToken,
    SubscriptionManagement,
    WeeklyRewards,
    WithIsStreamLiveQuery,
    RewardList,
    FilterableVideoTower,
    ClipsCardsUser,
)
from TwitchChannelPointsMiner.classes.gql.data.response.BroadcastSettings import (
    BroadcastSettings,
    GameBroadcastSettings,
)
from TwitchChannelPointsMiner.classes.gql.data.response.ChannelFollows import (
    ChannelFollowsResponse,
    Follow,
)
from TwitchChannelPointsMiner.classes.gql.data.response.ChannelPointsContext import (
    ChannelPointsContextResponse,
    ContributeToCommunityGoalResponse,
)
from TwitchChannelPointsMiner.classes.gql.data.response.ChatRoomBanStatus import (
    ChatRoomBanStatusResponse,
)
from TwitchChannelPointsMiner.classes.gql.data.response.Drops import (
    DropsError,
    DropsHighlightServiceAvailableDropsResponse,
    InventoryResponse,
)
from TwitchChannelPointsMiner.classes.gql.data.response.Error import Error
from TwitchChannelPointsMiner.classes.gql.data.response.GetIdFromLogin import (
    GetIdFromLoginResponse,
)
from TwitchChannelPointsMiner.classes.gql.data.response.Pagination import (
    PageInfo,
    Paginated,
    Edge,
)
from TwitchChannelPointsMiner.classes.gql.data.response.PlaybackAccessToken import (
    PlaybackAccessTokenResponse,
    VideoPlaybackAccessToken,
)
from TwitchChannelPointsMiner.classes.gql.data.response.RewardList import (
    RewardListResponse,
)
from TwitchChannelPointsMiner.classes.gql.data.response.Stream import Stream, Tag
from TwitchChannelPointsMiner.classes.gql.data.response.VideoPlayerStreamInfoOverlayChannel import (
    User,
    VideoPlayerStreamInfoOverlayChannelResponse,
)
from TwitchChannelPointsMiner.classes.gql.data.response.WithIsStreamLiveQuery import (
    WithIsStreamLiveQueryResponse,
)

logger = logging.getLogger(__name__)


def skipping_list_parser[T](
    value_type_parser: Callable[[Any], T],
    item_name: str,
    reported: set[str],
) -> Callable[[Any], list[T]]:
    """
    Like `list_parser`, but an item that cannot be parsed is skipped, and logged, instead of failing the whole list.
    Twitch sometimes sends unexpected data for a single item (e.g. a new kind of Drop Campaign), which shouldn't stop
    the rest of the list from being used.
    :param value_type_parser: The parser for each value in the list.
    :param item_name: The name of the items, used in the log message.
    :param reported: Keys of the items that were already reported, each one is only logged as a warning once.
    :return: The list parser function.
    """

    def inner_parser(source: Any) -> list[T]:
        expect_list(source)
        result = []
        for index, item in enumerate(source):
            try:
                with JsonParentContext(index):
                    result.append(value_type_parser(item))
            except InvalidJsonShapeError as e:
                item_id = item.get("id") if isinstance(item, dict) else None
                message = (
                    f"Skipping {item_name} '{item_id}' that could not be parsed: {e}"
                )
                key = f"{item_id}: {e.message}"
                if key in reported:
                    logger.debug(message)
                else:
                    reported.add(key)
                    logger.warning(message)
        return result

    return inner_parser


# Parsers for GQL response types


def error_path_item_parser(value: Any) -> str | int:
    try:
        return expect_int(value)
    except InvalidJsonShapeError:
        try:
            return expect_str(value)
        except InvalidJsonShapeError:
            raise InvalidJsonShapeError(
                [], f"string or int expected, got {describe_value(value)}"
            )


def error_parser(value: Any) -> Error:
    expect_dict(value)
    message = parse_expected_value(value, "message", expect_str)
    recoverable = message in [
        "service timeout",
        "service unavailable",
        # service error is potentially recoverable
        "service error",
        "context deadline exceeded",
        "PersistedQueryUnavailable",
    ]
    return Error(
        recoverable,
        message,
        parse_value(value, "path", list_parser(error_path_item_parser)),
    )


def page_info_parser(value: Any) -> PageInfo:
    return PageInfo(
        has_next_page=parse_expected_value(value, "hasNextPage", expect_bool),
        start_cursor=parse_value(value, "startCursor", expect_str),
        end_cursor=parse_value(value, "endCursor", expect_str),
    )


def paginated_parser[T](
    value_parser: Callable[[Any], T],
) -> Callable[[Any], Paginated[T]]:
    """
    Gets a parser for Paginated values.
    :param value_parser: The parser for the `node` of the paginated data.
    :return: The Paginated data.
    """

    def edge_parser(edge: Any) -> Edge[T]:
        cursor = parse_expected_value(edge, "cursor", optional_parser(expect_str))
        node = parse_expected_value(edge, "node", value_parser)
        return Edge(cursor, node)

    def inner_parser(container: Any) -> Paginated[T]:
        edges = parse_expected_value(container, "edges", list_parser(edge_parser))
        page_info = parse_expected_value(container, "pageInfo", page_info_parser)
        return Paginated(edges, page_info)

    return inner_parser


def tag_parser(value: Any) -> Tag:
    expect_dict(value)
    return Tag(
        _id=parse_expected_value(value, "id", expect_str),
        localized_name=parse_expected_value(value, "localizedName", expect_str),
    )


def game_parser(value: Any) -> GameBroadcastSettings:
    expect_dict(value)
    return GameBroadcastSettings(
        _id=parse_expected_value(value, "id", expect_str),
        display_name=parse_expected_value(value, "displayName", expect_str),
        name=parse_expected_value(value, "name", expect_str),
    )


def broadcast_settings_parser(value: Any) -> BroadcastSettings:
    expect_dict(value)
    return BroadcastSettings(
        _id=parse_expected_value(value, "id", expect_str),
        title=parse_expected_value(value, "title", expect_str),
        game=parse_expected_value(value, "game", optional_parser(game_parser)),
    )


def stream_parser(value: Any) -> Stream:
    expect_dict(value)
    return Stream(
        _id=parse_expected_value(value, "id", expect_str),
        viewers_count=parse_expected_value(value, "viewersCount", expect_int),
        tags=parse_expected_value(value, "tags", list_parser(tag_parser)),
    )


def user_parser(value: Any) -> User:
    expect_dict(value)
    _id = parse_expected_value(value, "id", expect_str)
    profile_url = parse_expected_value(value, "profileURL", expect_str)
    display_name = parse_expected_value(value, "displayName", expect_str)
    login = parse_expected_value(value, "login", expect_str)
    profile_image_url = parse_expected_value(value, "profileImageURL", expect_str)
    broadcast_settings = parse_expected_value(
        value, "broadcastSettings", broadcast_settings_parser
    )
    stream = parse_value(value, "stream", optional_parser(stream_parser))
    return User(
        _id=_id,
        profile_url=profile_url,
        display_name=display_name,
        login=login,
        profile_image_url=profile_image_url,
        broadcast_settings=broadcast_settings,
        stream=stream,
    )


def follow_self_follower_parser(value: Any) -> Follow.SelfEdge.Follower:
    expect_dict(value)
    return Follow.SelfEdge.Follower(
        disable_notifications=parse_expected_value(
            value, "disableNotifications", expect_bool
        ),
        followed_at=parse_expected_value(value, "followedAt", expect_iso_8601),
    )


def follow_self_edge_parser(value: Any) -> Follow.SelfEdge:
    expect_dict(value)
    return Follow.SelfEdge(
        can_follow=parse_expected_value(value, "canFollow", expect_bool),
        follower=parse_expected_value(value, "follower", follow_self_follower_parser),
    )


def follow_parser(value: Any) -> Follow:
    expect_dict(value)
    return Follow(
        _id=parse_expected_value(value, "id", expect_str),
        banner_image_url=parse_expected_value(
            value, "bannerImageURL", optional_parser(expect_str)
        ),
        display_name=parse_expected_value(value, "displayName", expect_str),
        login=parse_expected_value(value, "login", expect_str),
        profile_image_url=parse_expected_value(value, "profileImageURL", expect_str),
        _self=parse_expected_value(value, "self", follow_self_edge_parser),
    )


def authorization_parser(value: Any) -> PlaybackAccessToken.Authorization:
    expect_dict(value)
    return PlaybackAccessToken.Authorization(
        is_forbidden=parse_expected_value(value, "isForbidden", expect_bool),
        forbidden_reason_code=parse_expected_value(
            value, "forbiddenReasonCode", expect_str
        ),
    )


def claim_parser(value: Any) -> ChannelPointsContext.Properties.Claim:
    expect_dict(value)
    return ChannelPointsContext.Properties.Claim(
        _id=parse_expected_value(value, "id", expect_str),
    )


def multiplier_parser(value: Any) -> ChannelPointsContext.Properties.Multiplier:
    expect_dict(value)
    return ChannelPointsContext.Properties.Multiplier(
        factor=parse_expected_value(value, "factor", float),
    )


def community_points_parser(value: Any) -> ChannelPointsContext.Properties:
    expect_dict(value)
    return ChannelPointsContext.Properties(
        available_claim=parse_expected_value(
            value, "availableClaim", optional_parser(claim_parser)
        ),
        balance=parse_expected_value(value, "balance", expect_int),
        active_multipliers=parse_expected_value(
            value, "activeMultipliers", list_parser(multiplier_parser)
        ),
    )


def channel_self_edge_parser(
    value: Any,
) -> ChannelPointsContext.Channel.ChannelSelfEdge:
    expect_dict(value)
    return ChannelPointsContext.Channel.ChannelSelfEdge(
        community_points=parse_expected_value(
            value, "communityPoints", community_points_parser
        ),
    )


def community_goal_parser(value: Any) -> ChannelPointsContext.CommunityGoal:
    expect_dict(value)
    return ChannelPointsContext.CommunityGoal(
        amount_needed=parse_expected_value(value, "amountNeeded", expect_int),
        _id=parse_expected_value(value, "id", expect_str),
        is_in_stock=parse_expected_value(value, "isInStock", expect_bool),
        per_stream_user_maximum_contribution=parse_expected_value(
            value, "perStreamUserMaximumContribution", expect_int
        ),
        points_contributed=parse_expected_value(value, "pointsContributed", expect_int),
        status=parse_expected_value(value, "status", expect_str),
        title=parse_expected_value(value, "title", expect_str),
    )


def community_points_settings_parser(
    value: Any,
) -> ChannelPointsContext.CommunityPointsSettings:
    expect_dict(value)
    return ChannelPointsContext.CommunityPointsSettings(
        is_enabled=parse_expected_value(value, "isEnabled", expect_bool),
        goals=parse_expected_value(value, "goals", list_parser(community_goal_parser)),
    )


def channel_parser(value: Any) -> ChannelPointsContext.Channel:
    expect_dict(value)
    return ChannelPointsContext.Channel(
        _id=parse_expected_value(value, "id", expect_str),
        edge=parse_expected_value(value, "self", channel_self_edge_parser),
        community_points_settings=parse_expected_value(
            value, "communityPointsSettings", community_points_settings_parser
        ),
    )


def community_parser(value: Any) -> ChannelPointsContext.CommunityUser:
    expect_dict(value)
    return ChannelPointsContext.CommunityUser(
        _id=parse_expected_value(value, "id", expect_str),
        display_name=parse_expected_value(value, "displayName", expect_str),
        channel=parse_expected_value(value, "channel", channel_parser),
    )


def prediction_error_parser(value: Any) -> Predictions.Error:
    expect_dict(value)
    return Predictions.Error(
        code=parse_expected_value(value, "code", expect_str),
    )


def time_based_drop_self_edge_parser(
    value: Any,
) -> Drops.TimeBasedDropInProgress.SelfEdge:
    expect_dict(value)
    return Drops.TimeBasedDropInProgress.SelfEdge(
        has_preconditions_met=parse_expected_value(
            value, "hasPreconditionsMet", expect_bool
        ),
        current_minutes_watched=parse_expected_value(
            value, "currentMinutesWatched", expect_int
        ),
        current_subs=parse_expected_value(value, "currentSubs", expect_int),
        drop_instance_id=parse_expected_value(
            value, "dropInstanceID", optional_parser(expect_str)
        ),
        is_claimed=parse_expected_value(value, "isClaimed", expect_bool),
    )


def drop_benefits_parser(value: Any) -> list[str]:
    expect_list(value)
    benefits = []
    for index, edge in enumerate(value):
        with JsonParentContext(index):
            benefit = parse_expected_value(edge, "benefit", expect_dict)
            with JsonParentContext("benefit"):
                benefits.append(parse_expected_value(benefit, "name", expect_str))
    return benefits


def time_based_drop_details_parser(value: Any) -> Drops.TimeBasedDropDetails:
    expect_dict(value)
    return Drops.TimeBasedDropDetails(
        _id=parse_expected_value(value, "id", expect_str),
        name=parse_expected_value(value, "name", expect_str),
        end_at=parse_expected_value(value, "endAt", expect_iso_8601),
        start_at=parse_expected_value(value, "startAt", expect_iso_8601),
        benefits=parse_expected_value(value, "benefitEdges", drop_benefits_parser),
        required_minutes_watched=parse_expected_value(
            value, "requiredMinutesWatched", expect_int
        ),
        required_subs=parse_expected_value(value, "requiredSubs", expect_int),
    )


def drop_campaign_dashboard_parser(value: Any) -> Drops.DropCampaignDashboard:
    expect_dict(value)
    return Drops.DropCampaignDashboard(
        _id=parse_expected_value(value, "id", expect_str),
        status=parse_expected_value(value, "status", expect_str),
    )


def drops_game_details_parser(
    name_field_name: str,
) -> Callable[[object], Drops.GameDetails]:
    def inner(value: Any) -> Drops.GameDetails:
        expect_dict(value)
        return Drops.GameDetails(
            _id=parse_expected_value(value, "id", expect_str),
            display_name=parse_expected_value(value, name_field_name, expect_str),
        )

    return inner


def time_based_drop_in_progress_parser(value: Any) -> Drops.TimeBasedDropInProgress:
    expect_dict(value)
    return Drops.TimeBasedDropInProgress(
        _id=parse_expected_value(value, "id", expect_str),
        name=parse_expected_value(value, "name", expect_str),
        end_at=parse_expected_value(value, "endAt", expect_iso_8601),
        start_at=parse_expected_value(value, "startAt", expect_iso_8601),
        benefits=parse_expected_value(value, "benefitEdges", drop_benefits_parser),
        required_minutes_watched=parse_expected_value(
            value, "requiredMinutesWatched", expect_int
        ),
        required_subs=parse_expected_value(value, "requiredSubs", expect_int),
        self_edge=parse_expected_value(value, "self", time_based_drop_self_edge_parser),
    )


def drop_campaign_in_progress_parser(value: Any) -> Drops.DropCampaignInProgress:
    expect_dict(value)
    return Drops.DropCampaignInProgress(
        _id=parse_expected_value(value, "id", expect_str),
        name=parse_expected_value(value, "name", expect_str),
        start_at=parse_expected_value(value, "startAt", expect_iso_8601),
        end_at=parse_expected_value(value, "endAt", expect_iso_8601),
        status=parse_expected_value(value, "status", expect_str),
        is_account_connected=dig(value, ["self", "isAccountConnected"], expect_bool),
        account_link_url=parse_expected_value(
            value, "accountLinkURL", optional_parser(expect_str)
        ),
        game=parse_expected_value(
            value, "game", optional_parser(drops_game_details_parser("name"))
        ),
        time_based_drops=parse_expected_value(
            value, "timeBasedDrops", list_parser(time_based_drop_in_progress_parser)
        ),
    )


def drop_campaign_details_parser(value: Any) -> Drops.DropCampaignDetails:
    expect_dict(value)
    allow = parse_expected_value(value, "allow", expect_dict)
    # We only want the ids of allow channels, if they exist
    allow_channel_ids: list[str] | None = None
    with JsonParentContext("allow"):
        channels = parse_expected_value(allow, "channels", optional_parser(expect_list))
        if channels is not None:
            allow_channel_ids = []
            with JsonParentContext("channels"):
                for index, channel in enumerate(channels):
                    with JsonParentContext(index):
                        allow_channel_ids.append(
                            parse_expected_value(channel, "id", expect_str)
                        )
    return Drops.DropCampaignDetails(
        _id=parse_expected_value(value, "id", expect_str),
        name=parse_expected_value(value, "name", expect_str),
        status=parse_expected_value(value, "status", expect_str),
        game=parse_expected_value(
            value, "game", drops_game_details_parser("displayName")
        ),
        allow_channel_ids=allow_channel_ids,
        start_at=parse_expected_value(value, "startAt", expect_iso_8601),
        end_at=parse_expected_value(value, "endAt", expect_iso_8601),
        time_based_drops=parse_expected_value(
            value, "timeBasedDrops", list_parser(time_based_drop_details_parser)
        ),
    )


def goal_contribution_parser(value: Any) -> ChannelPointsContext.GoalContribution:
    expect_dict(value)
    goal = parse_expected_value(value, "goal", expect_dict)
    with JsonParentContext("goal"):
        goal_id = parse_expected_value(goal, "id", expect_str)

    return ChannelPointsContext.GoalContribution(
        _id=goal_id,
        user_points_contributed_this_stream=parse_expected_value(
            value, "userPointsContributedThisStream", expect_int
        ),
    )


def with_is_stream_live_query_stream_parser(value: Any) -> WithIsStreamLiveQuery.Stream:
    expect_dict(value)
    return WithIsStreamLiveQuery.Stream(
        _id=parse_expected_value(value, "id", expect_str),
        created_at=parse_expected_value(value, "createdAt", expect_iso_8601),
    )


def with_is_stream_live_query_user_parser(value: Any) -> WithIsStreamLiveQuery.User:
    expect_dict(value)
    return WithIsStreamLiveQuery.User(
        _id=parse_expected_value(value, "id", expect_str),
        stream=parse_expected_value(
            value, "stream", optional_parser(with_is_stream_live_query_stream_parser)
        ),
    )


def reward_list_viewer_milestone_parser(value: Any) -> RewardList.ViewerMilestone:
    expect_dict(value)
    return RewardList.ViewerMilestone(
        _id=parse_expected_value(value, "id", expect_str),
        value=parse_expected_value(value, "value", expect_str),
        achievement_timestamp=parse_expected_value(
            value, "achievementTimestamp", optional_parser(expect_iso_8601)
        ),
        share_status=parse_expected_value(value, "shareStatus", expect_str),
    )


def watch_streak_missed_stream_parser(value) -> set[str]:
    value = expect_list(value)
    ids = set()
    # Each missed stream is a dict containing a "broadcastIdentifiers", which is a list of dicts each containing an "id"
    for index in range(len(value)):
        stream = expect_dict(value[index])
        with JsonParentContext(index):
            broadcast_ids = parse_expected_value(
                stream, "broadcastIdentifiers", list_parser(expect_dict)
            )
            with JsonParentContext("broadcastIdentifiers"):
                for id_index in range(len(broadcast_ids)):
                    _id = broadcast_ids[id_index]
                    with JsonParentContext(id_index):
                        ids.add(parse_expected_value(_id, "id", expect_str))
    return ids


def reward_list_watch_streak_milestone_parser(
    value: Any,
) -> RewardList.WatchStreakMilestone:
    expect_dict(value)
    return RewardList.WatchStreakMilestone(
        viewer_milestone=parse_expected_value(
            value, "watchStreakMilestone", reward_list_viewer_milestone_parser
        ),
        threshold=parse_expected_value(value, "watchStreakThreshold", expect_int),
        copo_bonus=parse_expected_value(value, "watchStreakCopoBonus", expect_int),
        state=parse_expected_value(value, "state", expect_str),
        missed_streams=parse_expected_value(
            value, "missedStreams", optional_parser(watch_streak_missed_stream_parser)
        ),
        expires_at=parse_expected_value(
            value, "expiresAt", optional_parser(expect_iso_8601)
        ),
    )


def reward_list_channel_self_parser(value: Any) -> RewardList.Channel.SelfEdge:
    expect_dict(value)
    return RewardList.Channel.SelfEdge(
        watch_streak_milestone=parse_expected_value(
            value, "watchStreakMilestone", reward_list_watch_streak_milestone_parser
        )
    )


def reward_list_channel_parser(value: Any) -> RewardList.Channel:
    expect_dict(value)
    _id = parse_expected_value(value, "id", expect_str)
    return RewardList.Channel(
        _id=_id,
        _self=parse_expected_value(value, "self", reward_list_channel_self_parser),
    )


def subscription_benefit_parser(value) -> GiftSub:
    value = expect_dict(value)
    gift = parse_expected_value(value, "gift", expect_dict)
    with JsonParentContext("gift"):
        gifter_dict = parse_expected_value(gift, "gifter", optional_parser(expect_dict))
        if gifter_dict is None:
            gifter = None
        else:
            with JsonParentContext("gifter"):
                gifter = Gifter(
                    _id=parse_expected_value(gifter_dict, "id", expect_str),
                    username=parse_expected_value(gifter_dict, "login", expect_str),
                    display_name=parse_expected_value(
                        gifter_dict, "displayName", expect_str
                    ),
                )

    user = parse_expected_value(value, "user", optional_parser(expect_dict))
    target = None
    if user is not None:
        with JsonParentContext("user"):
            target = Target(
                _id=parse_expected_value(user, "id", expect_str),
                username=parse_expected_value(user, "login", expect_str),
                display_name=parse_expected_value(user, "displayName", expect_str),
            )

    # Tier = "1000"/"2000"/"3000"/"Custom"
    tier = parse_expected_value(value, "tier", expect_str)
    try:
        tier = int(tier[0])
    except ValueError:
        pass

    product = parse_expected_value(value, "product", expect_dict)
    with JsonParentContext("product"):
        display_name = parse_expected_value(product, "displayName", expect_str)

    # TODO I don't have an example of a multi-month gift sub
    ends_at = parse_expected_value(value, "endsAt", expect_iso_8601)

    return GiftSub(
        _id=parse_expected_value(value, "id", expect_str),
        target=target,
        gifter=gifter,
        tier=tier,
        display_name=display_name,
        ends_at=ends_at,
    )


# Weekly Rewards
def weekly_rewards_badge_parser(value) -> WeeklyRewards.Badge:
    value = expect_dict(value)
    return WeeklyRewards.Badge(
        _id=parse_expected_value(value, "id", expect_str),
        set_id=parse_expected_value(value, "setID", expect_str),
        version=parse_expected_value(value, "version", expect_str),
        title=parse_expected_value(value, "title", expect_str),
        image_1x=parse_expected_value(value, "image1x", expect_str),
        image_2x=parse_expected_value(value, "image2x", expect_str),
        image_4x=parse_expected_value(value, "image4x", expect_str),
        click_action=parse_expected_value(value, "clickAction", expect_str),
        click_url=parse_expected_value(value, "clickURL", expect_str),
    )


def weekly_rewards_tier_parser(value) -> WeeklyRewards.RewardTier:
    value = expect_dict(value)
    return WeeklyRewards.RewardTier(
        tier=parse_expected_value(value, "tier", expect_int),
        channel_points=parse_expected_value(value, "channelPoints", expect_int),
        badge=parse_expected_value(value, "badge", weekly_rewards_badge_parser),
    )


def weekly_rewards_event_config_parser(value) -> WeeklyRewards.EventConfig:
    value = expect_dict(value)
    return WeeklyRewards.EventConfig(
        _id=parse_expected_value(value, "id", expect_str),
        days_required_per_week=parse_expected_value(
            value, "daysRequiredPerWeek", expect_int
        ),
        end_date=parse_expected_value(value, "endDate", expect_iso_8601),
        week_reset_dates=parse_expected_value(
            value, "weekResetDates", list_parser(expect_iso_8601)
        ),
        reward_tiers=parse_expected_value(
            value, "rewardTiers", list_parser(weekly_rewards_tier_parser)
        ),
    )


def weekly_visit_rewards_parser(value) -> WeeklyRewards.WeeklyRewards:
    value = expect_dict(value)
    return WeeklyRewards.WeeklyRewards(
        days_visited_this_week=parse_expected_value(
            value, "daysVisitedThisWeek", expect_int
        ),
        accumulated_weeks=parse_expected_value(value, "accumulatedWeeks", expect_int),
        has_earned_weekly_reward_this_week=parse_expected_value(
            value, "hasEarnedWeeklyRewardThisWeek", expect_bool
        ),
        has_visited_today=parse_expected_value(value, "hasVisitedToday", expect_bool),
        current_reward=parse_expected_value(
            value, "currentReward", weekly_rewards_tier_parser
        ),
        event_config=parse_expected_value(
            value, "eventConfig", weekly_rewards_event_config_parser
        ),
    )


# VODs


def filterable_video_tower_video_edge_parser(value) -> FilterableVideoTower.VideoEdge:
    value = expect_dict(value)
    return FilterableVideoTower.VideoEdge(
        _id=parse_expected_value(value, "id", expect_str),
        broadcast_id=dig(value, ["broadcastIdentifier", "id"], expect_str),
        length_seconds=parse_expected_value(value, "lengthSeconds", expect_int),
    )


# Clips


def clips_cards_user_clip_edge_parser(value) -> ClipsCardsUser.Clip:
    value = expect_dict(value)

    broadcast_identifier = parse_expected_value(
        value, "broadcastIdentifier", optional_parser(expect_dict)
    )
    broadcast_id = None
    if broadcast_identifier is not None:
        with JsonParentContext("broadcastIdentifier"):
            broadcast_id = parse_expected_value(broadcast_identifier, "id", expect_str)
    return ClipsCardsUser.Clip(
        _id=parse_expected_value(value, "id", expect_str),
        broadcast_id=broadcast_id,
        slug=parse_expected_value(value, "slug", expect_str),
        url=parse_expected_value(value, "url", expect_str),
        title=parse_expected_value(value, "title", expect_str),
        duration_seconds=parse_expected_value(value, "durationSeconds", expect_int),
    )


# Channel Drop Campaigns Progress


def drops_unlock_requirement_parser(value) -> Drops.DropsUnlockRequirement:
    value = expect_dict(value)
    return Drops.DropsUnlockRequirement(
        minutes_watched=parse_expected_value(
            value, "minutesWatched", with_default(optional_parser(expect_int), 0)
        ),
        subs=parse_expected_value(
            value, "subs", with_default(optional_parser(expect_int), 0)
        ),
        turbo_subs=parse_expected_value(
            value, "turboSubs", with_default(optional_parser(expect_int), 0)
        ),
    )


def drops_repeatable_config_parser(value) -> Drops.DropsRepeatableConfig:
    value = expect_dict(value)
    return Drops.DropsRepeatableConfig(
        repeatable_times=parse_expected_value(value, "repeatableTimes", expect_int),
        reset_interval_seconds=parse_expected_value(
            value, "resetIntervalSeconds", expect_int
        ),
        is_last_chance_extension_enabled=parse_expected_value(
            value, "isLastChanceExtensionEnabled", expect_bool
        ),
        should_complete_all_repeats_to_earn=parse_expected_value(
            value, "shouldCompleteAllRepeatsToEarn", expect_bool
        ),
    )


def drops_progress_criteria_parser(value) -> Drops.DropsProgressCriteria:
    value = expect_dict(value)
    return Drops.DropsProgressCriteria(
        requirement_type=parse_expected_value(value, "requirementType", expect_str),
        requirements=parse_expected_value(
            value, "requirements", drops_unlock_requirement_parser
        ),
        repeatable_config=parse_expected_value(
            value, "repeatableConfig", optional_parser(drops_repeatable_config_parser)
        ),
        # Twitch sends null instead of an empty list for some campaigns
        categories=parse_expected_value(
            value,
            "categories",
            with_default(
                optional_parser(list_parser(drops_game_details_parser("displayName"))),
                [],
            ),
        ),
    )


#  Drop Channel Campaigns Progress


def drops_reward_progress_parser(value) -> Drops.DropsReward:
    value = expect_dict(value)
    return Drops.DropsReward(
        id=parse_expected_value(value, "id", expect_str),
        name=parse_expected_value(value, "name", expect_str),
        is_account_connected=parse_expected_value(
            value, "isAccountConnected", expect_bool
        ),
        account_link_url=parse_expected_value(
            value, "accountLinkURL", optional_parser(expect_str)
        ),
    )


def drops_progress_window_parser(value) -> Drops.DropsProgressWindow:
    value = expect_dict(value)
    return Drops.DropsProgressWindow(
        started_at=parse_expected_value(value, "startedAt", expect_iso_8601),
        expires_at=parse_expected_value(value, "expiresAt", expect_iso_8601),
    )


def drops_reward_group_self_edge_parser(value) -> Drops.DropsRewardGroupSelfEdge:
    value = expect_dict(value)
    return Drops.DropsRewardGroupSelfEdge(
        status=parse_expected_value(value, "status", expect_str),
        current_minutes_watched=parse_expected_value(
            value, "currentMinutesWatched", with_default(optional_parser(expect_int), 0)
        ),
        current_subs=parse_expected_value(
            value, "currentSubs", with_default(optional_parser(expect_int), 0)
        ),
        grant_count=parse_expected_value(value, "grantCount", expect_int),
        current_window=parse_expected_value(
            value, "currentWindow", optional_parser(drops_progress_window_parser)
        ),
    )


def drops_reward_group_progress_parser(value) -> Drops.DropsRewardGroup:
    value = expect_dict(value)
    return Drops.DropsRewardGroup(
        id=parse_expected_value(value, "id", expect_str),
        name=parse_expected_value(value, "name", expect_str),
        track=parse_expected_value(value, "track", optional_parser(expect_str)),
        lane=parse_expected_value(value, "lane", optional_parser(expect_str)),
        progress_criteria=parse_expected_value(
            value, "progressCriteria", drops_progress_criteria_parser
        ),
        rewards=parse_expected_value(
            value, "rewards", list_parser(drops_reward_progress_parser)
        ),
        self_edge=parse_expected_value(
            value, "self", optional_parser(drops_reward_group_self_edge_parser)
        ),
    )


def drops_campaign_progress_parser(value) -> Drops.DropsCampaign:
    value = expect_dict(value)
    return Drops.DropsCampaign(
        id=parse_expected_value(value, "id", expect_str),
        name=parse_expected_value(value, "name", expect_str),
        start_at=parse_expected_value(value, "startAt", expect_iso_8601),
        end_at=parse_expected_value(value, "endAt", expect_iso_8601),
        game=parse_expected_value(
            value, "game", optional_parser(drops_game_details_parser("name"))
        ),
        reward_groups=parse_expected_value(
            value, "rewardGroups", list_parser(drops_reward_group_progress_parser)
        ),
    )


def drops_claim_error_parser(value) -> DropsError:
    value = expect_dict(value)
    return DropsError(
        code=parse_expected_value(value, "code", expect_str),
        message=parse_expected_value(value, "message", expect_str),
    )


class Parser:
    """Class that can parse responses from the Twitch GQL API."""

    def __init__(self):
        # Invalid list items that were already logged, so the same warning isn't repeated on every update
        self.reported_invalid_items: set[str] = set()

    def parse_base_response(
        self, response: Any, allowed_errors: set[Error] | None = None
    ) -> tuple[list[Error], str, dict]:
        """
        Minimal parser for a base GQL response. Gets the `errors` and `data` fields and the `operationName` in
        `extensions`.
        :param response: The response to parse.
        :param allowed_errors: A list of errors that are allowed.
        :return: A tuple of a list of any (allowed) errors, the operation name, and the data dict.
        :raises GQLResponseErrors: If any errors are found that aren't in `allowed_errors`.
        """
        response_dict = expect_dict(response)
        if response_dict == {}:
            raise InvalidJsonShapeError([], "response was empty")
        errors = parse_value(response_dict, "errors", list_parser(error_parser), [])
        data = parse_value(response_dict, "data", expect_dict)
        extensions = parse_expected_value(response_dict, "extensions", expect_dict)
        with JsonParentContext("extensions"):
            operation_name = parse_expected_value(
                extensions, "operationName", expect_str
            )
        if errors is not None and len(errors) > 0:
            # Return errors not in the allowed list
            allowed_errors = allowed_errors if allowed_errors is not None else set()
            consumed_errors = []
            unconsumed_errors = []
            for error in errors:
                if error in allowed_errors:
                    consumed_errors.append(error)
                else:
                    unconsumed_errors.append(error)
            if len(unconsumed_errors) > 0:
                raise GQLResponseErrors(operation_name, unconsumed_errors)
            return consumed_errors, operation_name, data or {}
        return errors or [], operation_name, data or {}

    def parse_video_player_stream_info_overlay_channel_data(self, response: Any):
        """
        Parses responses to VideoPlayerStreamInfoOverlayChannel requests.
        :param response: The response to parse.
        :return: The parsed response.
        :raises: GQLError: If the response contains errors or there is an issue parsing the response.
        """
        _, _, data = self.parse_base_response(response)
        with JsonParentContext("data"):
            return VideoPlayerStreamInfoOverlayChannelResponse(
                user=parse_expected_value(data, "user", user_parser),
            )

    def parse_get_id_from_login_response(self, response: Any):
        """
        Parses responses to GetIDFromLogin requests.
        :param response: The response to parse.
        :return: The parsed response.
        :raises: GQLError: If the response contains errors or there is an issue parsing the response.
        """
        _, _, data = self.parse_base_response(response)
        with JsonParentContext("data"):
            user = parse_expected_value(data, "user", expect_dict)
            return GetIdFromLoginResponse(
                _id=parse_expected_value(user, "id", expect_str)
            )

    def parse_channel_follows_response(self, response: Any):
        """
        Parses responses to ChannelFollows requests.
        :param response: The response to parse.
        :return: The parsed response.
        :raises: GQLError: If the response contains errors or there is an issue parsing the response.
        """
        _, _, data = self.parse_base_response(response)
        with JsonParentContext("data"):
            user = parse_expected_value(data, "user", expect_dict)
            with JsonParentContext("user"):
                # Ignore the user layer, we don't need it right now
                return ChannelFollowsResponse(
                    _id=parse_expected_value(user, "id", expect_str),
                    follows=parse_expected_value(
                        user, "follows", paginated_parser(follow_parser)
                    ),
                )

    def parse_join_raid_response(self, response: Any):
        """
        Parses responses to JoinRaid requests.
        :param response: The response to parse.
        :raises: GQLError: If the response contains errors or there is an issue parsing the response.
        """
        self.parse_base_response(response)

    def parse_playback_access_token_response(self, response: Any):
        """
        Parses responses to PlaybackAccessToken requests.
        :param response: The response to parse.
        :return: The parsed response.
        :raises: GQLError: If the response contains errors or there is an issue parsing the response.
        """
        _, _, data = self.parse_base_response(response)
        with JsonParentContext("data"):
            # Ignore streamPlaybackAccessToken, it's the only value in data
            stream_playback_access_token = parse_expected_value(
                data, "streamPlaybackAccessToken", expect_dict
            )
            with JsonParentContext("streamPlaybackAccessToken"):
                return PlaybackAccessTokenResponse(
                    value=parse_expected_value(
                        stream_playback_access_token, "value", expect_str
                    ),
                    signature=parse_expected_value(
                        stream_playback_access_token, "signature", expect_str
                    ),
                    authorization=parse_expected_value(
                        stream_playback_access_token,
                        "authorization",
                        authorization_parser,
                    ),
                )

    def parse_vod_playback_access_token_response(self, response):
        _, _, data = self.parse_base_response(response)
        with JsonParentContext("data"):
            # Ignore streamPlaybackAccessToken, it's the only value in data
            stream_playback_access_token = parse_expected_value(
                data, "videoPlaybackAccessToken", expect_dict
            )
            with JsonParentContext("streamPlaybackAccessToken"):
                return VideoPlaybackAccessToken(
                    value=parse_expected_value(
                        stream_playback_access_token, "value", expect_str
                    ),
                    signature=parse_expected_value(
                        stream_playback_access_token, "signature", expect_str
                    ),
                )

    def parse_channel_points_context_response(self, response: Any):
        """
        Parses responses to ChannelPointsContext requests.
        :param response: The response to parse.
        :return: The parsed response.
        :raises: GQLError: If the response contains errors or there is an issue parsing the response.
        """
        _, _, data = self.parse_base_response(response)
        with JsonParentContext("data"):
            return ChannelPointsContextResponse(
                community=parse_expected_value(
                    data, "community", optional_parser(community_parser)
                ),
            )

    def parse_make_prediction_response(self, response: Any):
        """
        Parses responses to MakePrediction requests.
        :param response: The response to parse.
        :return: The parsed response.
        :raises: GQLError: If the response contains errors or there is an issue parsing the response.
        """
        _, _, data = self.parse_base_response(response)
        with JsonParentContext("data"):
            make_prediction = parse_expected_value(data, "makePrediction", expect_dict)
            with JsonParentContext("makePrediction"):
                # Ignore makePrediction, it's the only value in data
                return Predictions.MakePredictionResponse(
                    error=parse_expected_value(
                        make_prediction,
                        "error",
                        optional_parser(prediction_error_parser),
                    ),
                )

    def parse_claim_community_points_response(self, response: Any):
        """
        Parses responses to ClaimCommunityPoints requests.
        :param response: The response to parse.
        :raises: GQLError: If the response contains errors or there is an issue parsing the response.
        """
        self.parse_base_response(response)

    def parse_community_moment_callout_claim_response(self, response: Any):
        """
        Parses responses to CommunityMomentCalloutClaims requests.
        :param response: The response to parse.
        :raises: GQLError: If the response contains errors or there is an issue parsing the response.
        """
        self.parse_base_response(response)

    def parse_drops_highlight_service_available_drops(self, response: Any):
        """
        Parses responses to DropsHighlightServiceAvailableDrops requests.
        :param response: The response to parse.
        :return: The parsed response.
        :raises: GQLError: If the response contains errors or there is an issue parsing the response.
        """
        _, _, data = self.parse_base_response(response)
        # We're only interested in the ids
        with JsonParentContext("data"):
            channel = parse_expected_value(data, "channel", expect_dict)
            with JsonParentContext("channel"):
                viewer_drop_campaigns = parse_expected_value(
                    channel, "viewerDropCampaigns", optional_parser(expect_list)
                )
                ids = []
                if viewer_drop_campaigns is not None:
                    for index, campaign in enumerate(viewer_drop_campaigns):
                        with JsonParentContext(index):
                            ids.append(parse_expected_value(campaign, "id", expect_str))
                return DropsHighlightServiceAvailableDropsResponse(ids)

    def parse_inventory_response(self, response: Any):
        """
        Parses responses to Inventory requests.
        :param response: The response to parse.
        :return: The parsed response.
        :raises: GQLError: If the response contains errors or there is an issue parsing the response.
        """
        _, _, data = self.parse_base_response(response)
        # We're only interested in the campaigns
        with JsonParentContext("data"):
            return dig(
                data,
                ["currentUser", "inventory"],
                lambda inventory: InventoryResponse(
                    parse_expected_value(
                        inventory,
                        "dropCampaignsInProgress",
                        optional_parser(
                            skipping_list_parser(
                                drop_campaign_in_progress_parser,
                                "Inventory Drop Campaign",
                                self.reported_invalid_items,
                            )
                        ),
                    )
                ),
            )

    def parse_viewer_drops_dashboard_response(self, response: Any):
        """
        Parses responses to ViewerDropsDashboard requests.
        :param response: The response to parse.
        :return: The parsed response.
        :raises: GQLError: If the response contains errors or there is an issue parsing the response.
        """
        _, _, data = self.parse_base_response(response)
        with JsonParentContext("data"):
            current_user = parse_expected_value(data, "currentUser", expect_dict)
            with JsonParentContext("currentUser"):
                return Drops.ViewerDropsDashboardResponse(
                    campaigns=parse_expected_value(
                        current_user,
                        "dropCampaigns",
                        optional_parser(list_parser(drop_campaign_dashboard_parser)),
                    ),
                )

    def parse_drop_campaign_details_response(self, response: Any):
        """
        Parses responses to DropCampaignDetails requests.
        :param response: The response to parse.
        :return: The parsed response.
        :raises: GQLError: If the response contains errors or there is an issue parsing the response.
        """
        _, _, data = self.parse_base_response(response)
        # We're only interested in the campaign
        with JsonParentContext("data"):
            user = parse_expected_value(data, "user", expect_dict)
            with JsonParentContext("user"):
                return Drops.DropCampaignDetailsResponse(
                    campaign=parse_expected_value(
                        user, "campaign", drop_campaign_details_parser
                    ),
                )

    def parse_drop_page_claim_drop_rewards(self, response: Any):
        """
        Parses responses to DropPage_ClaimDropRewards requests.
        :param response: The response to parse.
        :return: The parsed response.
        :raises: GQLError: If the response contains errors or there is an issue parsing the response.
        """
        _, _, data = self.parse_base_response(response)
        status = None
        with JsonParentContext("data"):
            claim_drop_rewards = parse_expected_value(
                data, "claimDropRewards", optional_parser(expect_dict)
            )
            data_error = None
            # Apparently this can be None but I couldn't find a case where it was
            if claim_drop_rewards is not None:
                with JsonParentContext("claimDropRewards"):
                    status = parse_expected_value(
                        claim_drop_rewards, "status", expect_str
                    )
                    data_error = parse_value(
                        claim_drop_rewards,
                        "error",
                        optional_parser(drops_claim_error_parser),
                    )
            return Drops.DropsPageClaimDropsResponse(status, data_error)

    def parse_user_points_contribution(
        self, response: Any
    ) -> ChannelPointsContext.UserPointsContributionResponse:
        """
        Parses responses to UserPointsContribution requests.
        :param response: The response to parse.
        :return: The parsed response.
        :raises: GQLError: If the response contains errors or there is an issue parsing the response.
        """
        _, _, data = self.parse_base_response(response)
        with JsonParentContext("data"):
            return dig(
                data,
                ["user", "channel", "self", "communityPoints"],
                lambda community_points: ChannelPointsContext.UserPointsContributionResponse(
                    goal_contributions=parse_expected_value(
                        community_points,
                        "goalContributions",
                        list_parser(goal_contribution_parser),
                    ),
                ),
            )

    def parse_contribute_community_points_community_goal(
        self, response: Any
    ) -> ContributeToCommunityGoalResponse:
        """
        Parses responses to ContributeCommunityPointsCommunityGoal requests. Doesn't return anything, we're more
        interested in the errors.
        :param response: The response to parse.
        :raises: GQLError: If the response contains errors or there is an issue parsing the response.
        """
        _, _, data = self.parse_base_response(response)
        with JsonParentContext("data"):
            contribute = parse_expected_value(
                data, "contributeCommunityPointsCommunityGoal", expect_dict
            )
            with JsonParentContext("contributeCommunityPointsCommunityGoal"):
                return ContributeToCommunityGoalResponse(
                    error=parse_expected_value(
                        contribute, "error", optional_parser(expect_str)
                    ),
                )

    def parse_with_is_stream_live_query(
        self, response: Any
    ) -> WithIsStreamLiveQueryResponse:
        """
        Parses responses to WithIsStreamLiveQuery requests.
        :param response: The response to parse.
        :return: The parsed response.
        :raises GQLError: If the response contains errors or there is an issue parsing the response.
        """
        _, _, data = self.parse_base_response(response)
        with JsonParentContext("data"):
            return WithIsStreamLiveQueryResponse(
                user=parse_expected_value(
                    data, "user", with_is_stream_live_query_user_parser
                )
            )

    def parse_reward_list(self, response: Any) -> RewardListResponse:
        """
        Parses responses to RewardList requests.
        :param response: The response to parse.
        :return: The parsed response.
        :raises GQLError: If the response contains errors or there is an issue parsing the response.
        """
        _, _, data = self.parse_base_response(response)
        with JsonParentContext("data"):
            return RewardList.RewardListResponse(
                channel=parse_expected_value(
                    data, "channel", reward_list_channel_parser
                ),
            )

    def parse_chat_room_ban_status(self, response: Any) -> ChatRoomBanStatusResponse:
        """
        Parses responses to ChatRoomBanStatus requests.
        :param response: The response to parse.
        :return: The parsed response.
        :raises GQLError: If the response contains errors or there is an issue parsing the response.
        """
        _, _, data = self.parse_base_response(response)
        with JsonParentContext("data"):
            return ChatRoomBanStatusResponse(
                status=parse_expected_value(
                    data, "chatRoomBanStatus", optional_parser(expect_any)
                )
            )

    def parse_subscriptions_management_subscription_benefits(
        self, response
    ) -> SubscriptionManagement.SubscriptionBenefitResponse:
        """
        Parses responses to SubscriptionsManagement_SubscriptionBenefits requests.
        :param response: The response to parse.
        :return: The parsed response.
        :raises GQLError: If the response contains errors or there is an issue parsing the response.
        """
        _, _, data = self.parse_base_response(response)
        with JsonParentContext("data"):
            user = parse_expected_value(data, "currentUser", expect_dict)
            with JsonParentContext("currentUser"):
                return SubscriptionManagement.SubscriptionBenefitResponse(
                    pages=parse_expected_value(
                        user,
                        "subscriptionBenefits",
                        paginated_parser(subscription_benefit_parser),
                    ),
                )

    def parse_weekly_rewards(self, response) -> WeeklyRewards.WeeklyRewards | None:
        """
        Parses responses to WeeklyVisitRewardsQuery requests.
        :param response: The response to parse.
        :return: The parsed response.
        :raises GQLResponseErrors: If the response contains errors or there is an issue parsing the response.
        """
        errors, _, data = self.parse_base_response(
            response,
            {
                Error(
                    recoverable=False,
                    message='graphql: got nil for non-null "WeeklyVisitRewardTier"',
                    path=["channel", "self", "weeklyVisitRewards", "currentReward"],
                )
            },
        )
        if len(errors) > 0:
            # Twitch API bug:
            # In the last week of the event, but we've already completed all required weeks,
            # they attempt to get the next week which returns None and causes a GQL error.
            # Return None (as in the no active event case) since we can't get the data any more.
            return None
        with JsonParentContext("data"):
            return dig(
                data,
                ["channel", "self", "weeklyVisitRewards"],
                optional_parser(weekly_visit_rewards_parser),
            )

    def parse_filterable_video_tower_videos(
        self, response
    ) -> FilterableVideoTower.Videos:
        _, _, data = self.parse_base_response(response)
        with JsonParentContext("data"):
            return FilterableVideoTower.Videos(
                videos=dig(
                    data,
                    ["user", "videos"],
                    paginated_parser(filterable_video_tower_video_edge_parser),
                )
            )

    def parse_clips_cards_user(self, response) -> ClipsCardsUser.Response:
        _, _, data = self.parse_base_response(response)
        with JsonParentContext("data"):
            return ClipsCardsUser.Response(
                clips=dig(
                    data,
                    ["user", "clips"],
                    paginated_parser(clips_cards_user_clip_edge_parser),
                )
            )

    def parse_drop_channel_campaigns_progress(
        self, response
    ) -> Drops.DropChannelCampaignsProgressResponse:
        _, _, data = self.parse_base_response(response)
        with JsonParentContext("data"):
            return Drops.DropChannelCampaignsProgressResponse(
                campaigns=parse_expected_value(
                    data,
                    "channelDropCampaignsProgress",
                    optional_parser(
                        skipping_list_parser(
                            drops_campaign_progress_parser,
                            "Drop Campaign",
                            self.reported_invalid_items,
                        )
                    ),
                )
            )
