import datetime
import json
import pathlib

import pytest

from TwitchChannelPointsMiner.classes.gql.data.Parser import Parser
from TwitchChannelPointsMiner.classes.gql.data.response.Drops import (
    DropChannelCampaignsProgressResponse,
    DropsCampaign,
    DropsProgressCriteria,
    DropsReward,
    DropsRewardGroup,
    DropsRewardGroupSelfEdge,
    DropsUnlockRequirement,
    GameDetails,
)


@pytest.fixture
def parser():
    return Parser()


def read_data(filename: str):
    file = pathlib.Path(filename)
    with file.open("r"):
        return json.loads(file.read_text())


test_parse_drop_channel_campaigns_progress_data = [
    (
        # The second campaign's reward group has `categories: null`
        "tests/classes/gql/test_data/drop-channel-campaigns-progress-01.json",
        DropChannelCampaignsProgressResponse(
            campaigns=[
                DropsCampaign(
                    id="01a14ae5-6252-72a0-82bc-7e8f272cc2c0",
                    name="Example Drop Campaign",
                    start_at=datetime.datetime.fromisoformat("2026-12-01T00:00:00Z"),
                    end_at=datetime.datetime.fromisoformat("2026-12-31T00:00:00Z"),
                    game=GameDetails(_id="123456", display_name="Example Game"),
                    reward_groups=[
                        DropsRewardGroup(
                            id="01a14ae5-8638-72ae-a726-892afe08f11f",
                            name="Example Reward Group",
                            track=None,
                            lane=None,
                            progress_criteria=DropsProgressCriteria(
                                requirement_type="MINUTES_WATCHED",
                                requirements=DropsUnlockRequirement(
                                    minutes_watched=60,
                                    subs=0,
                                    turbo_subs=0,
                                ),
                                repeatable_config=None,
                                categories=[
                                    GameDetails(
                                        _id="123456", display_name="Example Game"
                                    )
                                ],
                            ),
                            rewards=[
                                DropsReward(
                                    id="01a14aeb-4962-742c-adc1-9be8d562bc3e",
                                    name="Example Reward",
                                    is_account_connected=True,
                                    account_link_url=None,
                                )
                            ],
                            self_edge=DropsRewardGroupSelfEdge(
                                status="IN_PROGRESS",
                                current_minutes_watched=10,
                                current_subs=0,
                                grant_count=0,
                                current_window=None,
                            ),
                        )
                    ],
                ),
                DropsCampaign(
                    id="01a14ae1-5610-74ed-b8a4-9733e49067cb",
                    name="Example Drop Campaign Without Categories",
                    start_at=datetime.datetime.fromisoformat("2026-12-01T00:00:00Z"),
                    end_at=datetime.datetime.fromisoformat("2026-12-31T00:00:00Z"),
                    game=None,
                    reward_groups=[
                        DropsRewardGroup(
                            id="01a14ae1-c8b9-743d-829d-e57cfa2fdd1d",
                            name="Example Reward Group Without Categories",
                            track=None,
                            lane=None,
                            progress_criteria=DropsProgressCriteria(
                                requirement_type="MINUTES_WATCHED",
                                requirements=DropsUnlockRequirement(
                                    minutes_watched=120,
                                    subs=0,
                                    turbo_subs=0,
                                ),
                                repeatable_config=None,
                                categories=[],
                            ),
                            rewards=[
                                DropsReward(
                                    id="01a14ae1-f2c4-7a3b-9d1e-4c8b2a6f0e57",
                                    name="Example Reward Without Categories",
                                    is_account_connected=True,
                                    account_link_url=None,
                                )
                            ],
                            self_edge=DropsRewardGroupSelfEdge(
                                status="IN_PROGRESS",
                                current_minutes_watched=0,
                                current_subs=0,
                                grant_count=0,
                                current_window=None,
                            ),
                        )
                    ],
                ),
            ]
        ),
    ),
]


@pytest.mark.parametrize(
    "file,expected", test_parse_drop_channel_campaigns_progress_data
)
def test_parse_drop_channel_campaigns_progress(parser: Parser, file: str, expected):
    data = read_data(file)
    assert parser.parse_drop_channel_campaigns_progress(data) == expected
