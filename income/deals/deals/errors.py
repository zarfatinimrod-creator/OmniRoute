"""The two ways a command stops, with the shop bot's exit codes."""


class Refused(Exception):
    """Exit 2: the command is refused and nothing is written."""


class Unreadable(Exception):
    """Exit 3: data could not be read, so nothing is written or sent."""
