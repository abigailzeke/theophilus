"""The figures of the readme's part How it works, and the command that draws
them:

    python3 docs/how_it_works.py

It writes the files of FIGURES beside this one, each for a light page and for
a dark one, and needs nothing but Python. figure.py holds how a figure is
drawn, and this file what each shows: its parts, where each stands, and the
steps between them in the order of their numbers.

A figure shows what the code of its release does, and nothing that is planned.
A part that comes, goes or changes its name is changed here, with the steps in
the readme beside the figure, and the command is run again."""

from collections.abc import Callable
from pathlib import Path

from figure import DARK, LIGHT, Figure, Theme

THEMES = {"": LIGHT, "-dark": DARK}


def message(theme: Theme) -> Figure:
    """What happens when the user sends a message."""
    draw = Figure(theme, 1470, "How a message is answered", (
        "The App, a web page, sends a message to the API server, which hands "
        "it to the Chat turn. The Chat turn builds the context from Mind "
        "Palace, records the message in Mind Palace and in the conversation's "
        "record, and starts Claude Code, which calls the model. When needed, "
        "Claude Code searches the memory through the Tool server, and asks "
        "permission through it: Guardrails decides, and may ask the user in "
        "the App. The API server streams the reply to the App, and the Chat "
        "turn records it as it did the message. Once a day the Scheduler "
        "wraps up the session in Mind Palace, by tasks that Claude Code runs. "
        "Outside this journey are the Dashboard, the subagents that Claude "
        "Code can start, and the Workspace, the folder in which it reads and "
        "writes files."))
    draw.heading()

    draw.screen(58, 132, "App", "web page, on a computer or phone")
    draw.tile(theme.said, 18, 118, 254, 54, "Uffizi on Monday?")
    draw.tile(theme.shown, 286, 118, 282, 54, "Closed. Try Tuesday.")
    draw.tile(theme.shown, 582, 118, 200, 54, "Allow uffizi.it?")

    draw.frame(286, 752, "Theophilus", "one process", 556)
    draw.box("server", 18, 324, 456, 84, "API server", "HTTP server")
    draw.box("code", 494, 324, 242, 118, "Dashboard", "read model",
             kept="dashboard.json", aside=True)
    draw.box("code", 18, 470, 718, 60, "Chat turn", "function")
    draw.box("library", 64, 662, 404, 150, "Mind Palace", "library",
             "episodes, events, profiles", kept="palace.db, encrypted")
    draw.box("record", 488, 662, 248, 150, "Conversation",
             "encrypted record", kept="conversation.db")
    draw.box("server", 64, 900, 198, 118, "Scheduler", "timer, worker")
    draw.box("server", 280, 900, 238, 118, "Tool server", "MCP server")
    draw.box("code", 584, 900, 204, 118, "Guardrails", "policy check",
             kept="settings.json")

    draw.box("agent", 2, 1142, 796, 118, "Claude Code",
             "agent, in its own process",
             kept="its sign-in to the Claude plan")
    draw.box("agent", 574, 1157, 210, 88, "Subagents", "agents it starts",
             aside=True)
    draw.box("outside", 2, 1340, 330, 60, "Model", "remote API")
    draw.box("folder", 420, 1340, 378, 60, "Workspace", "folder", aside=True)

    draw.step(1, [(60, 190), (60, 324)], 236, "sends a message")
    draw.step(1, [(60, 408), (60, 470)], 432)
    draw.step(2, [(110, 530), (110, 662)], 576, "builds", "the context")
    draw.step(3, [(330, 530), (330, 662)], 576, "records", "the message")
    draw.step(4, [(32, 530), (32, 1142)], 1086, "starts", "Claude Code")
    draw.step(5, [(60, 1260), (60, 1340)], 1294, "calls the model")
    draw.step(6, [(302, 1142), (302, 1018)], 1086, "searches", "the memory",
              always=False)
    draw.step(6, [(400, 900), (400, 812)], 862, always=False)
    draw.step(7, [(500, 1142), (500, 1018)], 1086, "asks", "permission",
              always=False)
    draw.step(7, [(518, 959), (584, 959)], 544, always=False)
    draw.step(7, [(762, 900), (762, 190)], 236, "asks the user", before=True,
              always=False)
    draw.step(8, [(350, 324), (350, 190)], 236, "streams the reply")
    draw.step(9, [(560, 530), (560, 662)], 576, "records", "the reply")
    draw.joined([(330, 628), (560, 628)])
    draw.step(10, [(110, 900), (110, 812)], 862, "wraps up", "the session")
    draw.step(10, [(236, 1018), (236, 1142)], 1086)
    draw.aside([(446, 1260), (446, 1340)], (466, 1303),
               "reads and writes files")
    draw.key(1444)
    return draw


FIGURES: dict[str, Callable[[Theme], Figure]] = {"how-it-works": message}


def main() -> None:
    """Write each figure in each theme."""
    for name, drawn in FIGURES.items():
        for ending, theme in THEMES.items():
            path = Path(__file__).with_name(f"{name}{ending}.svg")
            path.write_text(drawn(theme).svg(), encoding="utf-8")
            print(path.name)


if __name__ == "__main__":
    main()
