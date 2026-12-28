"""The figures of how it works, that of a message in the readme and that of a
question in app.md, and the command that draws them:

    python3 docs/how_it_works.py

It writes the files of FIGURES beside this one, each for a light page and for
a dark one, and needs nothing but Python, 3.11 or later. figure.py holds how a
figure is drawn, and this file what each shows: its parts, each placed by the
one over it, and the steps between them in the order of their numbers. Each
carries the example of the readme's pictures: the message that of the header,
and the question the one that is answered from the dashboard.

A figure shows what the code of its release does, and nothing that is planned.
A part that comes, goes or changes its name is changed here, with the steps
under the figure on its page, and the command is run again."""

from collections.abc import Callable
from pathlib import Path

from figure import DARK, LIGHT, Figure, Theme

THEMES = {"": LIGHT, "-dark": DARK}

# What both figures show.
APP = "App"
CHAT_TURN = "Chat turn", "function"
DASHBOARD = "Dashboard", "set of panels"
CLAUDE_CODE = "Claude Code"
THEOPHILUS = "Theophilus"


def message(theme: Theme) -> Figure:
    """What happens when the user sends a message."""
    draw = Figure(theme, "How a message is answered", (
        "A message goes from the App through Theophilus to Claude Code and "
        "the model, and its reply comes back to the App and is recorded, in "
        "ten numbered steps."))
    draw.heading()

    app = draw.screen(58, 132, APP, "web page, on a computer or phone")
    draw.tile(theme.said, app, 16, 60, 168, 54, "Mum's gift?")
    draw.tile(theme.shown, app, 198, 60, 374, 54,
              "January: she misses painting.")
    draw.tile(theme.shown, app, 586, 60, 194, 54, "Fetch a page?")

    api = draw.box("server", 18, app.bottom + 134, 764, 60,
                   "API server", "HTTP server")
    turn = draw.box("code", 18, api.bottom + 62, 472, 118, *CHAT_TURN)
    draw.box("code", 504, turn.y, 240, 118, *DASHBOARD,
             kept="dashboard.json", aside=True)
    palace = draw.box("library", 64, turn.bottom + 140, 404, 150,
                      "Mind Palace", "library", "episodes, events, profiles",
                      kept="palace.db, encrypted")
    record = draw.box("record", 488, palace.y, 256, 150, "Conversation",
                      "encrypted record", kept="conversation.db")
    scheduler = draw.box("code", 64, palace.bottom + 88, 194, 118,
                         "Scheduler", "daily timer,", "worker")
    tools = draw.box("server", 274, scheduler.y, 238, 118,
                     "Tool server", "MCP server")
    guardrails = draw.box("code", 580, scheduler.y, 208, 118, "Guardrails",
                          "policy check", kept="settings.json")
    theophilus = draw.frame(api.y, scheduler.bottom, 570, THEOPHILUS,
                            "one process")

    agent = draw.box("agent", 2, theophilus.bottom + 104, 796, 118,
                     CLAUDE_CODE, "agent harness, in its own process",
                     kept="its sign-in, its own record")
    draw.box("agent", 574, agent.y + 15, 210, 88, "Subagents",
             "agents it starts", aside=True)
    model = draw.box("outside", 2, agent.bottom + 80, 224, 84, "Model",
                     "remote API")
    workspace = draw.box("folder", 242, model.y, 224, 84, "Workspace",
                         "folder", aside=True)
    beyond = draw.box("outside", 482, model.y, 316, 84, "MCP servers, web",
                      "tools and pages", aside=True)

    over, under = (app, theophilus), (theophilus, agent)
    draw.step(1, app, api, 58, "sends a message", between=over)
    draw.step(1, api, turn, 42)
    joined = draw.steps_on_all(turn, ((palace, 309), (record, 124)), (
        (3, 254, ("records", "the message")),
        (9, 456, ("records", "the reply"))))
    draw.step(2, turn, palace, 66, "builds", "the context",
              between=(turn, joined))
    draw.step(4, turn, agent, 14, "starts", "Claude Code", between=under)
    draw.step(5, agent, model, 58, "calls the model")
    draw.step(6, agent, tools, 296, "searches", "the memory", between=under,
              always=False)
    draw.step(6, tools, palace, 126, always=False)
    draw.step(7, agent, tools, 494, "asks", "permission", between=under,
              always=False)
    draw.step(7, tools, guardrails, 59, always=False)
    draw.step(7, guardrails, api, -26, between=(palace, guardrails),
              always=False)
    draw.step(7, api, app, -20, "asks the user", between=over, before=True,
              always=False)
    draw.step(8, api, app, 302, "streams the reply", between=over)
    draw.step(10, scheduler, palace, 46, "wraps up", "the session")
    draw.step(10, scheduler, agent, 170, between=under)
    draw.aside(agent, workspace, 288, "reads and writes files")
    draw.aside(agent, beyond, 588, "calls, if allowed")
    draw.key(model)
    return draw


def question(theme: Theme) -> Figure:
    """How a question of the agent's waits for the user, and how it is
    answered. Time runs down: each part has a lane, and the steps go from lane
    to lane, one under the other."""
    draw = Figure(theme, "How a question waits on the dashboard", (
        "A question of the agent's waits in the work queue, is shown on the "
        "dashboard, and is answered by a message that quotes it, in eight "
        "numbered steps."))
    draw.heading()

    sides = 234, 537
    agent = draw.box("agent", 2, 79, 219, 84, CLAUDE_CODE, "agent harness")
    app = draw.box("screen", 548, agent.y, 250, 84, APP, "web page")
    queue = draw.box("record", 248, agent.y + 38, 275, 84, "Work queue",
                     kept="work_queue.json")
    asks = draw.lane(agent, 28)
    waits = draw.lane(queue, 14, width=16)
    shows = draw.lane(app, -28)
    left, middle, right = asks.right + 12, waits.right + 14, sides[1] + 12

    added = queue.bottom + 58
    draw.across(1, asks, waits, added, "adds", "a question", at=left)
    dashboard = draw.box("code", 314, added + 50, 195, 84, *DASHBOARD)
    draw.across(2, shows, dashboard, dashboard.middle, "loads", "the panels",
                at=right)
    fills = draw.lane(dashboard, -14)
    read = dashboard.bottom + 68
    draw.across(3, fills, waits, read, "reads it", at=middle)

    asked = draw.tile(theme.shown, app, 0, read - 6 - app.y, 250, 118,
                      "Work queue", "Which night suits", "dinner with Nina?",
                      titled=True)
    draw.reply(fills, asked, "returns it")
    typed = draw.tile(theme.shown, app, 0, asked.bottom + 84 - app.y, 250,
                      118, "Which night suits", "dinner with Nina?",
                      "Thursday at 19:30", quoted=2)
    draw.step(4, asked, typed, 22, "quotes it")

    turn = draw.box("code", 334, typed.bottom + 60, 175, 84, *CHAT_TURN)
    draw.across(5, shows, turn, turn.middle, "sends", "the answer", at=right)
    draw.meanwhile(waits, (asked.y + typed.bottom) / 2, "waits for you",
                   at=middle)
    answers = draw.lane(turn, -14)
    marked = turn.bottom + 92
    draw.across(6, answers, waits, marked, "marks it", "answered", at=middle)
    started = marked + 100
    draw.across(7, answers, asks, started, "starts", "Claude Code", at=middle)
    settled = started + 76
    draw.across(8, asks, waits, settled, "settles it", at=left)

    draw.frame(queue.y, settled + 12, sum(sides) / 2, THEOPHILUS, sides=sides)
    return draw


FIGURES: dict[str, Callable[[Theme], Figure]] = {
    "how-it-works": message, "how-the-dashboard-works": question}


def main() -> None:
    """Write each figure in each theme."""
    for name, drawn in FIGURES.items():
        for ending, theme in THEMES.items():
            path = Path(__file__).with_name(f"{name}{ending}.svg")
            path.write_text(drawn(theme).svg(), encoding="utf-8")
            print(path.name)


if __name__ == "__main__":
    main()
