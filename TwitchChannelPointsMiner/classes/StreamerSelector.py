import abc
import datetime
import logging
import sys
import time
from itertools import islice
from typing import Protocol, Sequence, Callable

from TwitchChannelPointsMiner.classes.Settings import Priority, StreamerSource
from TwitchChannelPointsMiner.classes.entities.Campaign import Campaign
from TwitchChannelPointsMiner.classes.entities.Streamer import Streamer
from TwitchChannelPointsMiner.utils.LimitedSet import LimitedSet
from TwitchChannelPointsMiner.utils.Utils import normalise_username

logger = logging.getLogger(__name__)


class StreamerSelector(abc.ABC):
    """Class for selecting streamers from a list."""

    @abc.abstractmethod
    def select(
        self,
        campaigns: dict[str, Campaign],
        streamers: Sequence[Streamer],
        max_amount: int,
    ) -> list[str]:
        """
        Selects streamers from the list.
        :param campaigns: The known drops campaigns.
        :param streamers: The streamers to consider.
        :param max_amount: The maximum amount of streamers to select.
        :return: The selected streamers.
        """
        pass


def under_points_limit(streamer: Streamer):
    """
    Returns whether the Streamer has fewer channel points than its points limit. Returns `True` if there is no limit.

    :param streamer: The Streamer to check.
    :return: `True` if there is no points limit or the Streamer has fewer points than it, `False` otherwise.
    """
    return (
        streamer.settings.points_limit is False
        or streamer.channel_points <= streamer.settings.points_limit
    )


def priority_order(
    campaigns: dict[str, Campaign], streamers: Sequence[Streamer], max_amount: int
) -> list[str]:
    return [
        streamer.channel_id
        for streamer in islice(filter(under_points_limit, streamers), max_amount)
    ]


def priority_points(
    campaigns: dict[str, Campaign],
    streamers: Sequence[Streamer],
    max_amount: int,
    descending: bool,
) -> list[str]:
    items = [
        {"points": streamer.channel_points, "id": streamer.channel_id}
        for streamer in streamers
        if under_points_limit(streamer)
    ]
    items = sorted(
        items,
        key=lambda x: x["points"],
        reverse=descending,
    )
    return [item["id"] for item in items][:max_amount]


def priority_points_ascending(
    campaigns: dict[str, Campaign], streamers: Sequence[Streamer], max_amount: int
) -> list[str]:
    return priority_points(campaigns, streamers, max_amount, False)


def priority_points_descending(
    campaigns: dict[str, Campaign], streamers: Sequence[Streamer], max_amount: int
) -> list[str]:
    return priority_points(campaigns, streamers, max_amount, True)


def priority_streak(
    campaigns: dict[str, Campaign], streamers: Sequence[Streamer], max_amount: int
) -> list[str]:
    result = []
    for streamer in streamers:
        if len(result) >= max_amount:
            break
        if (
            streamer.settings.watch_streak is True
            and streamer.stream.watch_streak_missing is True
            and (
                streamer.offline_at == 0
                or ((time.time() - streamer.offline_at) // 60) > 30
            )
        ):
            result.append(streamer.channel_id)
    return result


def priority_drops(
    campaigns: dict[str, Campaign], streamers: Sequence[Streamer], max_amount: int
) -> list[str]:
    # max_amount can be ignored due to 1 drop limit
    for streamer in streamers:
        if streamer.any_campaign_has_progressable_drop(campaigns):
            return [streamer.channel_id]
    return []


def priority_subscribed(
    campaigns: dict[str, Campaign], streamers: Sequence[Streamer], max_amount: int
) -> list[str]:
    streamers_with_multiplier = [
        streamer
        for streamer in streamers
        if under_points_limit(streamer) and streamer.viewer_has_points_multiplier()
    ]
    streamers_with_multiplier = sorted(
        streamers_with_multiplier,
        key=lambda x: x.total_points_multiplier(),
        reverse=True,
    )
    return [streamer.channel_id for streamer in streamers_with_multiplier[:max_amount]]


def priority_watch(
    campaigns: dict[str, Campaign], streamers: Sequence[Streamer], max_amount: int
) -> list[str]:
    """
    Returns streamer ids that have yet to receive a WATCH for a watch attempt session, where the session has been less than
    7 minutes.
    :param streamers: The Streamers from which to select.
    :param max_amount: The maximum amount of streamer ids to select.
    :return: The selected streamer ids.
    """

    return list(
        islice(
            (
                streamer.channel_id
                for streamer in streamers
                if streamer.stream.watch_session_state is not None
                and (
                    (
                        datetime.datetime.now(datetime.timezone.utc)
                        - streamer.stream.watch_session_state
                    ).total_seconds()
                    <= 60 * 7
                )
            ),
            max_amount,
        )
    )


def priority_weekly_rewards(
    campaigns: dict[str, Campaign], streamers: Sequence[Streamer], max_amount: int
) -> list[str]:
    return list(
        islice(
            (
                streamer.channel_id
                for streamer in streamers
                # We should have obtained the reward if we've already got the streak
                if streamer.stream.watch_streak_missing is True
                and streamer.missing_weekly_reward()
            ),
            max_amount,
        )
    )


class PriorityFunction(Protocol):
    def __call__(
        self,
        campaigns: dict[str, Campaign],
        streamers: Sequence[Streamer],
        max_amount: int,
    ) -> list[str]: ...


priority_functions: dict[Priority, PriorityFunction] = {
    Priority.ORDER: priority_order,
    Priority.POINTS_ASCENDING: priority_points_ascending,
    Priority.POINTS_DESCENDING: priority_points_descending,
    Priority.STREAK: priority_streak,
    Priority.DROPS: priority_drops,
    Priority.SUBSCRIBED: priority_subscribed,
    Priority.WATCH_SESSION: priority_watch,
    Priority.WEEKLY_REWARDS: priority_weekly_rewards,
}


class PrioritySelector(StreamerSelector):
    """StreamerSelector that considers a given list of Priorities."""

    def __init__(
        self,
        priorities: list[Priority] | None = None,
        priority_function_overrides: dict[Priority, PriorityFunction] | None = None,
    ):
        self.priorities = (
            priorities
            if priorities is not None
            else [Priority.STREAK, Priority.DROPS, Priority.ORDER]
        )
        if priority_function_overrides is not None:
            self.priority_functions = {
                priority: priority_function_overrides.get(
                    priority, priority_functions[priority]
                )
                for priority in priority_functions.keys()
            }
        else:
            self.priority_functions = priority_functions

    def select(
        self,
        campaigns: dict[str, Campaign],
        streamers: Sequence[Streamer],
        max_amount: int,
    ) -> list[str]:
        selected = LimitedSet[str](max_amount)
        unselected = {streamer.channel_id: streamer for streamer in streamers}
        for priority in self.priorities:
            if selected.remaining() <= 0 or len(unselected) <= 0:
                break

            if priority in self.priority_functions:
                to_add = self.priority_functions[priority](
                    campaigns, list(unselected.values()), selected.remaining()
                )
                logger.debug(f"Selecting {to_add} for {priority}")
                if not selected.add(*to_add):
                    break
                else:
                    for streamer in selected:
                        unselected.pop(streamer, None)
            else:
                logger.warning(f"Unknown priority {priority}")

        return list(selected)[:max_amount]


def all_filter(streamers: Sequence[Streamer]) -> Sequence[Streamer]:
    """
    Filter that just returns the original sequence.

    :param streamers: The list of streamers to filter.
    :return: The filtered list.
    """
    return streamers


def in_list_filter(
    filter_streamers: list[str],
) -> Callable[[Sequence[Streamer]], Sequence[Streamer]]:
    """
    Returns a filter function that filters out any streamers that aren't in the given list (based on usernames).

    :param filter_streamers: The usernames of Streamers to keep.
    :return: The filter function.
    """

    def sub_filter(streamers: Sequence[Streamer]) -> Sequence[Streamer]:
        streamers_by_usernames = {streamer.username: streamer for streamer in streamers}
        return [
            streamers_by_usernames[streamer_username]
            for streamer_username in filter_streamers
            if streamer_username in streamers_by_usernames
        ]

    return sub_filter


def from_source_filter(
    filter_source: StreamerSource,
) -> Callable[[Sequence[Streamer]], Sequence[Streamer]]:
    """
    Returns a filter function that filters out any streamers that aren't sourced in the given way.

    :param filter_source: The source of Streamers to keep.
    :return: The filter function.
    """
    return lambda streamers: [
        streamer for streamer in streamers if streamer.source == filter_source
    ]


def arbitrary_filter(
    filter_function: Callable[[Streamer], bool],
) -> Callable[[Sequence[Streamer]], Sequence[Streamer]]:
    """
    Filters out any streamers that don't return `True` for the given function.

    :param filter_function: The function to use when filtering, should return `True` to keep the Streamer.
    :return: The filter function.
    """
    return lambda streamers: [
        streamer for streamer in streamers if filter_function(streamer)
    ]


class PriorityGroupSelector(StreamerSelector):
    """Selects streamers based on the given streamers filter."""

    def __init__(
        self,
        streamers: list[str] | StreamerSource | Callable[[Streamer], bool] | None,
        selector: StreamerSelector,
    ) -> None:
        self.streamers = (
            streamers
            if not isinstance(streamers, list)
            else [normalise_username(streamer) for streamer in streamers]
        )
        """
        If `list[str]` selects from only those streamers with the matching usernames.
        Automatically normalises names by converting to lowercase and stripping spaces.
        
        If `StreamerSource` selects from only streamers sourced in the given way.
        
        If `Callable` selects from only those streamers that, when passed, return `True`.
        
        If `None` selects from all streamers. 
        """
        self.selector = selector
        """ The `StreamerSelector` to use for the given streamers. """

        # Cache filter function now to avoid doing isinstance every time
        self._filter: Callable[[Sequence[Streamer]], Sequence[Streamer]]
        if self.streamers is None:
            # Use all streamers if None
            self._filter = all_filter
        elif isinstance(self.streamers, StreamerSource):
            # Filter streamers to only those from the given source
            self._filter = from_source_filter(self.streamers)
        elif isinstance(self.streamers, Callable):
            # Filter streamers by filter function
            self._filter = arbitrary_filter(self.streamers)
        elif isinstance(self.streamers, list):
            if len(self.streamers) > 0:
                # Filter out streamers that aren't in the list
                self._filter = in_list_filter(self.streamers)
            else:
                # Use all streamers if list is empty
                self._filter = all_filter
        else:
            raise TypeError(
                "Streamers must be one of list[str], StreamerSource, Callable, or None"
            )

    def select(
        self,
        campaigns: dict[str, Campaign],
        streamers: Sequence[Streamer],
        max_amount: int,
    ) -> list[str]:
        sub_streamers = self._filter(streamers)
        selection = self.selector.select(campaigns, sub_streamers, max_amount)
        return selection[:max_amount]


class NestedSelector(StreamerSelector):
    """Selects streamers using the given selectors in order."""

    def __init__(self, selectors: list[StreamerSelector]) -> None:
        self.selectors = selectors

    def select(
        self,
        campaigns: dict[str, Campaign],
        streamers: Sequence[Streamer],
        max_amount: int,
    ) -> list[str]:
        selected = LimitedSet(max_amount)
        unselected = {streamer.channel_id: streamer for streamer in streamers}
        for selector in self.selectors:
            selection = selector.select(
                campaigns, list(unselected.values()), selected.remaining()
            )
            if not selected.add(*selection):
                break
            else:
                for streamer in selected:
                    unselected.pop(streamer, None)
        return list(selected)[:max_amount]


# Custom priority functions


def priority_streak_by_earliest_stream_created_at(
    campaigns: dict[str, Campaign], streamers: Sequence[Streamer], max_amount: int
) -> list[str]:
    """
    Prioritises only streamers that have streaks, ordered by ascending stream.created_at to prioritise streams that came
    online first.
    :param campaigns: The known drops campaigns.
    :param streamers: The streamers to consider.
    :param max_amount: The maximum amount of streamers to select.
    :return: The selected streamer ids.
    """
    ordered = sorted(
        streamers,
        key=lambda streamer: (
            streamer.stream.created_at.timestamp()
            if streamer.stream.created_at is not None
            else 0
        ),
        reverse=False,
    )
    return priority_streak(campaigns, ordered, max_amount)


def priority_subscribed_by_highest_multiplier_then_least_points(
    campaigns: dict[str, Campaign], streamers: Sequence[Streamer], max_amount: int
) -> list[str]:
    streamers_with_multiplier = [
        streamer
        for streamer in streamers
        if under_points_limit(streamer) and streamer.viewer_has_points_multiplier()
    ]
    streamers_with_multiplier = sorted(
        streamers_with_multiplier,
        key=lambda x: (-x.total_points_multiplier(), x.channel_points),
    )
    return [streamer.channel_id for streamer in streamers_with_multiplier[:max_amount]]


# Convenience functions for easier selector construction
# most selectors first filter out streamers then sort them


class GetSortKey(Protocol):
    """A function that, given a Streamer, returns an object that supports rich comparison (<, >, <=, >=, ==, !=)."""

    def __call__(
        self, campaigns: dict[str, Campaign], streamer: Streamer
    ) -> object: ...


class FilterFunction(Protocol):
    """A function that, given a Streamer, returns True if they pass the filter."""

    def __call__(self, campaigns: dict[str, Campaign], streamer: Streamer) -> bool: ...


class FilterSortSelector(StreamerSelector):
    """
    A StreamerSelector that first filters the streamers according to a custom filter function, then sorts them according
    to a list of sort keys derived from a custom function.
    """

    def __init__(
        self,
        reason: object,
        _filter: FilterFunction,
        sorting: list[GetSortKey] | None = None,
        max_select: int | None = None,
    ):
        self.reason = reason
        """A description of the reason for selection. (i.e. 'WATCH_STREAK')"""
        self.filter = _filter
        """A function that should return True if the Streamer can be selected."""
        self.sorting: list[GetSortKey] = sorting if sorting is not None else []
        """
        A function that should return a sorting key.
        (i.e. `streamer.channel_points` or `-streamer.channel_points`)
        """
        self.max_select = max_select
        """An override to the maximum number of streamers to select."""

    def select(
        self,
        campaigns: dict[str, Campaign],
        streamers: Sequence[Streamer],
        max_amount: int,
    ) -> list[str]:
        selected = list(
            islice(
                map(
                    lambda streamer: streamer.channel_id,
                    sorted(
                        (
                            streamer
                            for streamer in streamers
                            if self.filter(campaigns, streamer)
                        ),
                        key=lambda streamer: [
                            get_sort_key(campaigns, streamer)
                            for get_sort_key in self.sorting
                        ],
                    ),
                ),
                max_amount if self.max_select is None else self.max_select,
            )
        )
        logger.debug(f"Selecting {selected} for {self.reason}")
        return selected


# Filters


def match_order(campaigns: dict[str, Campaign], streamer: Streamer):
    return under_points_limit(streamer)


def match_points(campaigns: dict[str, Campaign], streamer: Streamer):
    return under_points_limit(streamer)


def needs_watch_streak(campaigns: dict[str, Campaign], streamer: Streamer):
    return (
        streamer.settings.watch_streak is True
        and streamer.stream.watch_streak_missing is True
        and (
            streamer.offline_at == 0 or ((time.time() - streamer.offline_at) // 60) > 30
        )
    )


def has_drops(campaigns: dict[str, Campaign], streamer: Streamer):
    return streamer.any_campaign_has_progressable_drop(campaigns)


def is_subscribed(campaigns: dict[str, Campaign], streamer: Streamer):
    return under_points_limit(streamer) and streamer.viewer_has_points_multiplier()


def in_watch_session(campaigns: dict[str, Campaign], streamer: Streamer):
    return streamer.stream.watch_session_state is not None and (
        (
            datetime.datetime.now(datetime.timezone.utc)
            - streamer.stream.watch_session_state
        ).total_seconds()
        <= 60 * 7
    )


def needs_weekly_reward(campaigns: dict[str, Campaign], streamer: Streamer):
    # We should have obtained the reward if we've already got the streak
    return (
        streamer.stream.watch_streak_missing is True
        and streamer.missing_weekly_reward()
    )


# Sorting


def sort_points(ascending: bool) -> GetSortKey:
    return lambda campaigns, streamer: (
        streamer.channel_points if ascending else -streamer.channel_points
    )


sort_points_ascending = sort_points(ascending=True)
sort_points_descending = sort_points(ascending=False)


def sort_oldest_stream(campaigns: dict[str, Campaign], streamer: Streamer):
    return (
        streamer.stream.created_at.timestamp()
        if streamer.stream.created_at is not None
        else 0
    )


def sort_newest_stream(campaigns: dict[str, Campaign], streamer: Streamer):
    return -sort_oldest_stream(campaigns, streamer)


def sort_multiplier(ascending: bool):
    def inner(campaigns: dict[str, Campaign], streamer: Streamer):
        if streamer.total_points_multiplier() == 0:
            return sys.maxsize
        return streamer.total_points_multiplier() * (1 if ascending else -1)

    return inner


sort_multiplier_ascending = sort_multiplier(ascending=True)
sort_multiplier_descending = sort_multiplier(ascending=False)


def sort_subscription_ends_at(ascending: bool):
    def inner(campaigns: dict[str, Campaign], streamer: Streamer):
        if streamer.gift_sub is None:
            return sys.maxsize
        return streamer.gift_sub.ends_at.timestamp() * (1 if ascending else -1)

    return inner


sort_subscription_ends_at_ascending = sort_subscription_ends_at(ascending=True)
sort_subscription_ends_at_descending = sort_subscription_ends_at(ascending=False)


def sort_drop_count(ascending: bool):
    """
    Returns a sorting function that uses the total number of remaining drops.
    :param ascending: True for ascending numbers of drops, False for descending.
    """

    def inner(campaigns: dict[str, Campaign], streamer: Streamer):
        return streamer.remaining_drop_count(campaigns) * (1 if ascending else -1)

    return inner


sort_drop_count_ascending = sort_drop_count(ascending=True)
sort_drop_count_descending = sort_drop_count(ascending=False)


def sort_drop_end_date(soonest: bool):
    """
    Returns a sorting function that uses the drop campaign end date.
    :param soonest: True for soonest end dates first, False for soonest last.
    """

    def inner(campaigns: dict[str, Campaign], streamer: Streamer):
        date = (
            streamer.min_drop_end_date(campaigns)
            if soonest
            else streamer.max_drop_end_date(campaigns)
        )
        if date is None:
            return sys.maxsize
        else:
            return date.timestamp() * (1 if soonest else -1)

    return inner


sort_campaign_ending_soonest = sort_drop_end_date(soonest=True)
sort_campaign_ending_latest = sort_drop_end_date(soonest=False)


def sort_drop_progress(ascending: bool):
    """
    Returns a sorting function that uses the progress of the current reward group.
    :param ascending: True to consider the current drop with the least progress first.
                      False to consider the current drop with the most progress first.
    """

    def inner(campaigns: dict[str, Campaign], streamer: Streamer):
        progress = (
            streamer.min_drop_progress(campaigns)
            if ascending
            else (streamer.max_drop_progress(campaigns))
        )
        if progress is None:
            return sys.maxsize
        return progress * (1 if ascending else -1)

    return inner


sort_drop_progress_ascending = sort_drop_progress(ascending=True)
sort_drop_progress_descending = sort_drop_progress(ascending=False)


def sort_drop_percentage_progress(ascending: bool):
    """
    Returns a sorting function that uses the percentage progress of the current reward group.
    :param ascending: True to consider the current drop with the least progress first.
                      False to consider the current drop with the most progress first.
    """

    def inner(campaigns: dict[str, Campaign], streamer: Streamer):
        progress = (
            streamer.min_drop_percentage_progress(campaigns)
            if ascending
            else streamer.max_drop_percentage_progress(campaigns)
        )
        if progress is None:
            return sys.maxsize
        return progress * (1 if ascending else -1)

    return inner


sort_drop_percentage_progress_ascending = sort_drop_percentage_progress(ascending=True)
sort_drop_percentage_progress_descending = sort_drop_percentage_progress(
    ascending=False
)


# Priorities


def order(sorting: list[GetSortKey] | None = None):
    return FilterSortSelector(
        reason=Priority.ORDER, _filter=match_order, sorting=sorting
    )


def watch_streak(sorting: list[GetSortKey] | None = None):
    if sorting is None:
        sorting = [sort_oldest_stream]
    return FilterSortSelector(
        reason=Priority.STREAK, _filter=needs_watch_streak, sorting=sorting
    )


def drops(sorting: list[GetSortKey] | None = None):
    if sorting is None:
        sorting = [sort_drop_progress_descending]
    return FilterSortSelector(
        reason=Priority.DROPS, _filter=has_drops, sorting=sorting, max_select=1
    )


def subscribed(sorting: list[GetSortKey] | None = None):
    if sorting is None:
        sorting = [sort_multiplier_descending]
    return FilterSortSelector(
        reason=Priority.SUBSCRIBED, _filter=is_subscribed, sorting=sorting
    )


def points(reason: object, ascending: bool, sorting: list[GetSortKey] | None = None):
    # insert points sorting at the front
    sorting_with_default = [
        sort_points_ascending if ascending else sort_points_descending
    ]
    if sorting is not None:
        sorting_with_default.extend(sorting)
    return FilterSortSelector(
        reason=reason, _filter=match_points, sorting=sorting_with_default
    )


def points_ascending(sorting: list[GetSortKey] | None = None):
    return points(reason=Priority.POINTS_ASCENDING, ascending=True, sorting=sorting)


def points_descending(sorting: list[GetSortKey] | None = None):
    return points(reason=Priority.POINTS_DESCENDING, ascending=False, sorting=sorting)


def watch_session(sorting: list[GetSortKey] | None = None):
    return FilterSortSelector(
        reason=Priority.WATCH_SESSION, _filter=in_watch_session, sorting=sorting
    )


def weekly_rewards(sorting: list[GetSortKey] | None = None):
    return FilterSortSelector(
        reason=Priority.WEEKLY_REWARDS, _filter=needs_weekly_reward, sorting=sorting
    )


# Group
def group(
    streamers: list[str] | StreamerSource | Callable[[Streamer], bool] | None,
    selector: StreamerSelector | None = None,
):
    if selector is None:
        selector = order()
    return PriorityGroupSelector(streamers=streamers, selector=selector)


class StreamerSelectorFactory:
    def create(
        self,
        priority: (
            None | Priority | list[Priority] | StreamerSelector | list[StreamerSelector]
        ),
    ) -> StreamerSelector:
        # Convert priority setting into a StreamerSelector
        if priority is None:
            # Default priorities
            return NestedSelector(
                [
                    watch_session(),
                    watch_streak(),
                    weekly_rewards(),
                    drops(),
                    order(),
                ]
            )
        elif isinstance(priority, Priority):
            # Priority -> PrioritySelector
            return PrioritySelector([priority])
        elif isinstance(priority, StreamerSelector):
            # Already a selector
            return priority
        elif isinstance(priority, list):
            # Check which type of list we have
            is_list_priority = True
            is_list_selector = True
            for item in priority:
                if isinstance(item, Priority):
                    is_list_selector = False
                elif isinstance(item, StreamerSelector):
                    is_list_priority = False
            if is_list_priority:
                # list[Priority] -> PrioritySelector
                return PrioritySelector(
                    priority  # pyright: ignore [reportArgumentType]
                )
            elif is_list_selector:
                # list[StreamerSelector] -> NestedSelector
                return NestedSelector(priority)  # pyright: ignore [reportArgumentType]
            else:
                raise ValueError(
                    f"Unable to parse priority list, cannot contain a mix of Priority and StreamerSelector."
                )
        else:
            raise ValueError(
                f"priority must be an instance of one of None, Priority, StreamerSelector, list[Priority], or list[StreamerSelector]"
            )
