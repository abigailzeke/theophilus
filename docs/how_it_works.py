"""The figures of how it works, that of a message in the readme and that of a
question in app.md, and the command that draws them:

    python3 docs/how_it_works.py

It writes the files of FIGURES beside this one, each for a light page and for
a dark one, and needs nothing but Python, 3.11 or later. figure.py holds how a
figure is drawn, and this file what each shows: its parts, each placed by the
one over it, and the steps between them in the order of their numbers. The two
carry one example.

A figure shows what the code of its release does, and nothing that is planned.
A part that comes, goes or changes its name is changed here, with the steps
under the figure on its page, and the command is run again."""

from collections.abc import Callable
from pathlib import Path

from figure import DARK, LIGHT, Figure, Theme

THEMES = {"": LIGHT, "-dark": DARK}

APP = "App", "web page, on a computer or phone"
API_SERVER = "API server", "HTTP server"
TOOL_SERVER = "Tool server", "MCP server"
CHAT_TURN = "Chat turn", "function"
DASHBOARD = "Dashboard", "set of panels"
CLAUDE_CODE = "Claude Code", "agent harness, in its own process"
THEOPHILUS = "Theophilus", "one process"


def message(theme: Theme) -> Figure:
    """What happens when the user sends a message."""
    draw = Figure(theme, "How a message is answered", (
        "A message goes from the App through Theophilus to Claude Code and "
        "the model, and its reply comes back to the App and is recorded, in "
        "ten numbered steps."))
    draw.heading()

    app = draw.screen(58, 132, *APP)
    draw.tile(theme.said, app, 16, 60, 256, 54, "Uffizi on Monday?")
    draw.tile(theme.shown, app, 286, 60, 282, 54, "Closed. Try Tuesday.")
    draw.tile(theme.shown, app, 582, 60, 198, 54, "Allow uffizi.it?")

    api = draw.box("server", 18, app.bottom + 134, 764, 60, *API_SERVER)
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
    tools = draw.box("server", 274, scheduler.y, 238, 118, *TOOL_SERVER)
    guardrails = draw.box("code", 580, scheduler.y, 208, 118, "Guardrails",
                          "policy check", kept="settings.json")
    theophilus = draw.frame(*THEOPHILUS, (api, scheduler), middle=570)

    agent = draw.box("agent", 2, theophilus.bottom + 104, 796, 118,
                     *CLAUDE_CODE, kept="its sign-in, its own record")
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
    """How a panel of the dashboard is filled, and how a question on it is
    answered."""
    draw = Figure(theme, "How a question waits on the dashboard", (
        "A question of the agent's waits in the work queue, is shown on the "
        "dashboard, and is answered by a message that quotes it, in eight "
        "numbered steps."))
    draw.heading()

    app = draw.screen(58, 312, *APP)
    asked = draw.tile(theme.shown, app, 16, 54, 376, 100, "Work queue",
                      "Book the 8:15 entry?", titled=True)
    for name, x, y, width in (
            ("Memory", 404, 54, 128), ("Context", 542, 54, 122),
            ("Usage", 674, 54, 106), ("Subagents", 404, 109, 176),
            ("Recent files", 590, 109, 190)):
        draw.tile(theme.shown, app, x, y, width, 45, name)
    typed = draw.tile(theme.shown, app, 16, 236, 764, 60,
                      "Book the 8:15 entry?", quoted=True)
    draw.tile(theme.said, app, 594, 244, 178, 44, "Yes, for two.")

    api = draw.box("server", 18, app.bottom + 134, 764, 60, *API_SERVER)
    dashboard = draw.box("code", 18, api.bottom + 62, 400, 118, *DASHBOARD,
                         kept="dashboard.json")
    turn = draw.box("code", 440, dashboard.y, 342, 118, *CHAT_TURN)
    others = draw.box("code", 18, dashboard.bottom + 124, 228, 118,
                      "Other panels", "read model", kept="in each source",
                      aside=True)
    queue = draw.box("record", 264, others.y, 352, 118, "Work queue",
                     "queue of questions", kept="work_queue.json")
    tools = draw.box("server", 264, queue.bottom + 78, 352, 60, *TOOL_SERVER)
    theophilus = draw.frame(*THEOPHILUS, (api, tools), middle=350)
    agent = draw.box("agent", 2, theophilus.bottom + 100, 796, 60,
                     *CLAUDE_CODE)

    over, under = (app, theophilus), (theophilus, agent)
    draw.step(1, agent, tools, 298, "adds", "a question", between=under,
              before=True)
    draw.step(1, tools, queue, 36)
    draw.step(2, app, api, 58, "loads the panels", between=over)
    draw.step(2, api, dashboard, 42)
    draw.step(3, dashboard, queue, 282, "reads", "the question")
    draw.step(4, asked, typed, 42, "quotes the question")
    draw.step(5, app, api, 684, "sends the answer", between=over, before=True)
    draw.step(5, api, turn, 668)
    draw.step(6, turn, queue, 100, "marks it", "answered")
    draw.step(7, turn, agent, -34, "starts", "Claude Code", between=under,
              before=True)
    draw.step(8, agent, tools, 430, "settles it", between=under)
    draw.step(8, tools, queue, 168)
    draw.aside(dashboard, others, 42, "reads", "the rest")
    draw.key(agent, needed=False)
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
