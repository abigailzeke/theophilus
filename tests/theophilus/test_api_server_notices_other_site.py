"""The stream of notices, on the server's side, against a page of another
site."""

from test_api_server_notices import Listening, World
from theophilus.notices import STREAMS, NoticeBoard

# What Chrome sends for <img src="http://127.0.0.1:8642/api/notices"> on a
# page of any other site: no Origin, since it is a no-cors GET, and the
# Host is the server's own.
CROSS_SITE = {"Sec-Fetch-Site": "cross-site", "Sec-Fetch-Mode": "no-cors",
              "Sec-Fetch-Dest": "image"}
SAME_ORIGIN = {"Sec-Fetch-Site": "same-origin", "Sec-Fetch-Mode": "cors",
               "Sec-Fetch-Dest": "empty"}


def test_a_page_of_another_site_cannot_close_the_apps_stream(tmp_path):
    world = World(tmp_path, board=NoticeBoard(first=0))
    try:
        app = Listening(world, headers=SAME_ORIGIN)
        assert app.head()[0] == 200
        app.events(1)
        hostile = [Listening(world, headers=CROSS_SITE)
                   for _ in range(STREAMS)]
        statuses = [each.head()[0] for each in hostile]
        # Refused, as a write from that page would be; on 88cc585 each is
        # 200, and the sixteenth closes the App's stream as "replaced".
        assert statuses == [403] * STREAMS
        assert not app.ends(timeout=2)
        for each in hostile:
            each.close()
        app.close()
    finally:
        world.stop()
