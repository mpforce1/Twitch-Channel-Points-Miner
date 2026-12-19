class PubsubTopic:
    def __init__(
        self, topic, user_id: int | None = None, channel_id: str | None = None
    ):
        self.topic = topic
        """The name of this topic"""
        self.user_id = user_id
        """The id of the user if required"""
        self.channel_id = channel_id
        """The id of the streamer channel if required"""
        self._str = PubsubTopic.as_str(self)
        """A cached string representing this topic"""

    def is_user_topic(self):
        return self.user_id is not None

    @staticmethod
    def as_str(value: "PubsubTopic"):
        match (value.user_id, value.channel_id):
            case (None, None):
                return value.topic
            case (user_id, None):
                return f"{value.topic}.{user_id}"
            case (None, channel_id):
                return f"{value.topic}.{channel_id}"
            case (user_id, channel_id):
                return f"{value.topic}.{user_id}.{channel_id}"
            case _:
                # Shouldn't normally be reachable
                raise ValueError(
                    f"Invalid state: user_id: {value.user_id}, channel_id: {value.channel_id}"
                )

    def __str__(self) -> str:
        return self._str
