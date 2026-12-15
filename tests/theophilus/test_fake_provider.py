"""The fake provider streams a reply as the port says the provider does:
in pieces that, joined, are the Reply's text."""

from fakes import FakeProvider
from theophilus.ports.provider import Reply, Submission

SUBMISSION = Submission("s-1", "# The profile of Lark", "Hi.")


def test_the_fake_provider_streams_its_reply_in_pieces():
    reply = Reply("  Good morning,\n\nAna. ", 1200, 200_000)
    pieces = []
    provider = FakeProvider(replies=[reply])
    assert provider.submit(SUBMISSION, pieces.append) == reply
    assert pieces == ["  ", "Good ", "morning,\n\n", "Ana. "]
    assert "".join(pieces) == reply.text


def test_the_fake_provider_streams_nothing_without_a_taker():
    provider = FakeProvider(replies=[Reply("Hello.")])
    assert provider.submit(SUBMISSION) == Reply("Hello.")
    assert provider.submissions == [SUBMISSION]
