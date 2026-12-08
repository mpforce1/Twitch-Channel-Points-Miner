import logging

from TwitchChannelPointsMiner.classes.gql.data.Parser import (
    Parser,
    drops_progress_criteria_parser,
)


def progress_criteria(categories):
    return {
        "requirementType": "MINUTES_WATCHED",
        "requirements": {"minutesWatched": 60, "subs": None, "turboSubs": None},
        "repeatableConfig": None,
        "categories": categories,
    }


def channel_campaign(_id: str, categories=None, name="test campaign"):
    return {
        "id": _id,
        "name": name,
        "startAt": "2026-12-01T00:00:00Z",
        "endAt": "2026-12-31T00:00:00Z",
        "game": {"id": "123", "name": "Test Game"},
        "rewardGroups": [
            {
                "id": f"{_id}-group",
                "name": "test reward group",
                "track": None,
                "lane": None,
                "progressCriteria": progress_criteria(categories),
                "rewards": [
                    {
                        "id": f"{_id}-reward",
                        "name": "test reward",
                        "isAccountConnected": True,
                        "accountLinkURL": None,
                    }
                ],
                "self": {
                    "status": "IN_PROGRESS",
                    "currentMinutesWatched": 10,
                    "currentSubs": None,
                    "grantCount": 0,
                    "currentWindow": None,
                },
            }
        ],
    }


def channel_campaigns_response(campaigns):
    return {
        "data": {"channelDropCampaignsProgress": campaigns},
        "extensions": {"operationName": "DropChannelCampaignsProgress"},
    }


def inventory_campaign(_id: str, name="test campaign"):
    return {
        "id": _id,
        "name": name,
        "startAt": "2026-12-01T00:00:00Z",
        "endAt": "2026-12-31T00:00:00Z",
        "status": "ACTIVE",
        "self": {"isAccountConnected": True},
        "accountLinkURL": None,
        "game": {"id": "123", "name": "Test Game"},
        "timeBasedDrops": [],
    }


def inventory_response(campaigns):
    return {
        "data": {"currentUser": {"inventory": {"dropCampaignsInProgress": campaigns}}},
        "extensions": {"operationName": "Inventory"},
    }


def test_progress_criteria_null_categories_is_empty_list():
    result = drops_progress_criteria_parser(progress_criteria(None))

    assert result.categories == []
    assert result.requirements.minutes_watched == 60


def test_progress_criteria_categories_are_parsed():
    result = drops_progress_criteria_parser(
        progress_criteria([{"id": "1", "displayName": "Test Game"}])
    )

    assert [category.display_name for category in result.categories] == ["Test Game"]


def test_channel_campaigns_with_null_categories_are_parsed():
    # Shape of the response from the reported error: the 3rd campaign's first reward group has `categories: null`
    response = channel_campaigns_response(
        [
            channel_campaign("campaign-1", categories=[]),
            channel_campaign("campaign-2", categories=[]),
            channel_campaign("campaign-3", categories=None),
        ]
    )

    result = Parser().parse_drop_channel_campaigns_progress(response)

    assert [campaign.id for campaign in result.campaigns] == [
        "campaign-1",
        "campaign-2",
        "campaign-3",
    ]


def test_channel_campaigns_invalid_campaign_is_skipped(caplog):
    response = channel_campaigns_response(
        [
            channel_campaign("campaign-1"),
            channel_campaign("campaign-broken", name=None),
            channel_campaign("campaign-3"),
        ]
    )

    with caplog.at_level(logging.DEBUG):
        result = Parser().parse_drop_channel_campaigns_progress(response)

    assert [campaign.id for campaign in result.campaigns] == [
        "campaign-1",
        "campaign-3",
    ]
    warnings = [r for r in caplog.records if r.levelno == logging.WARNING]
    assert len(warnings) == 1
    assert "campaign-broken" in warnings[0].getMessage()


def test_channel_campaigns_invalid_campaign_is_only_warned_once(caplog):
    parser = Parser()
    response = lambda: channel_campaigns_response(
        [channel_campaign("campaign-broken", name=None)]
    )

    with caplog.at_level(logging.DEBUG):
        parser.parse_drop_channel_campaigns_progress(response())
        parser.parse_drop_channel_campaigns_progress(response())

    warnings = [r for r in caplog.records if r.levelno == logging.WARNING]
    assert len(warnings) == 1


def test_channel_campaigns_null_list_is_none():
    result = Parser().parse_drop_channel_campaigns_progress(
        channel_campaigns_response(None)
    )

    assert result.campaigns is None


def test_inventory_invalid_campaign_is_skipped():
    response = inventory_response(
        [
            inventory_campaign("campaign-1"),
            inventory_campaign("campaign-broken", name=None),
            inventory_campaign("campaign-3"),
        ]
    )

    result = Parser().parse_inventory_response(response)

    assert [campaign.id for campaign in result.campaigns] == [
        "campaign-1",
        "campaign-3",
    ]
