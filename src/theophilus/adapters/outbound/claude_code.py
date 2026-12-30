"""The Provider port's adapter for Claude Code.

Claude Code runs as the provider's own program, installed as the
provider distributes it and never modified. There are three kinds of
run:

- A message: one run at a time per session, in the session's
  conversation, in the Workspace. It has the built-in tools in TOOLS,
  the Tool server, the modules that can be reached, the MCP server list
  and, while they are on, the account's connectors. The session context is
  appended to the system prompt. The agent may start subagents, and waits
  for them, so that one message is one turn and one reply.
- The first words, a submission with tools False: run as a message is,
  but with no tool, no MCP server and no connector.
- A memory prompt: one process per call, with no tools, no saved
  conversation, BACKGROUND_SYSTEM_PROMPT and an empty working directory.
  The answer is held to the given JSON Schema.

No run loads a settings source of Claude Code's own, keeps Claude
Code's memory or runs a hook. Message and first-words runs never
compact their conversation. A message's files are listed after its
words, a line each, for the agent to read with its own tools (listed);
what the agent is told of the time it was taken at, then of the things it
quotes, then of how replies before it were ended, and then of the modules
that cannot be reached, comes after both, in every run of it; and what a
submission opens a conversation with comes last, in the run that begins it
alone (followed).
A message Claude Code would read as a command is passed as text
(as_message). A run Claude Code answers itself all the same raises
Unavailable, and a model the API refuses raises ModelUnavailable.

A run ends by itself, or is ended by the first of four causes, the words of
ports/provider.py's Stop, which holds it. A message comes with its own, set
by the user's word or by the server's stop; and a watch over the run's
limits (run_limits.py), looked at once in LOOK_S seconds, gives the other
two. As a cause is recorded, whoever decides permission requests is told,
and only then is the run ended. It is sent SIGINT first where Claude Code
may be writing a reply that is worth keeping (GENTLY), and SIGTERM alone
otherwise. What it then left is told by its cause and never by its exit
code, which is 0 after SIGINT: no result, or one that was aborted, is a
message that was ended; a whole result is a whole reply, whatever was asked
meanwhile; and any other error is a failure, as it is with no cause
(_Outcome.ended). What was streamed of an ended message is its reply, with
what of it the agent is still to be told, since neither signal leaves the
whole truth in Claude Code's own conversation (_Left); and one that was ended
before a run of it had started says that it was. A run starts as its stream
begins, and not as its process does: a message that is stopped right after it
was sent finds Claude Code still starting, and the agent with nothing begun
(_Outcome.started). The first words and a memory prompt have a deadline alone,
and raise TimedOut.

What the stream gives is kept, and sent on. So every text of it is made one
that can be written as UTF-8 as it is taken in, in one place (_events), and a
character that comes in two pieces of a text is made one there.

The program is started, and ended, through a Runner, an interface of this
adapter's own: no process is known here. The composition root always uses
ChildProcessRunner (child_process.py), which starts the program as a child
process, on a Mac and in the container alike.

Every flag and event shape is Claude Code's own, from its CLI reference
and the Agent SDK reference at code.claude.com, as verified with Claude
Code 2.1.341, and what is of subagents, and of a run that is ended, with
2.1.357."""

import io
import json
import os
import re
import string
import threading
import time
import uuid
from collections.abc import (
    Callable,
    Collection,
    Iterable,
    Iterator,
    Mapping,
    Sequence,
)
from contextlib import contextmanager
from dataclasses import dataclass, field, replace
from datetime import datetime, timezone
from typing import Any, Protocol

from theophilus.claude_code_tools import (
    AGENT,
    BASH,
    EDIT,
    GLOB,
    GREP,
    NAMED_LIKE_A_CONNECTOR,
    NO_NAME,
    READ,
    TOOL_SEARCH,
    TOOL_SERVER,
    WEB_FETCH,
    WEB_SEARCH,
    WRITE,
    name_problem,
    tool_prefix,
)
from theophilus.modules import Look
from theophilus.ports.provider import (
    CONVERSATION,
    DONE,
    FAILED,
    MEMORY,
    SILENT,
    STOPPED,
    SUBAGENTS,
    TIMED_OUT,
    USER_STOPPED,
    WORKING,
    Answer,
    Attached,
    CallFailed,
    CutCall,
    Ending,
    ModelChoice,
    ModelUnavailable,
    Reply,
    Stop,
    Subagent,
    Submission,
    TimedOut,
    Unavailable,
    Usage,
)
from theophilus.run_limits import Limits, Watch

# Seconds between two looks at the watch over a run's limits.
LOOK_S = 1

# The causes at which a message's run is sent SIGINT first: those at which
# Claude Code may be in the middle of a reply, which it then keeps in its own
# conversation. A silent one is the least likely to answer a second signal,
# and an orderly stop ends every run in one way.
GENTLY = frozenset({USER_STOPPED, TIMED_OUT})

# How the result of a run that SIGINT ended shows: its subtype, and how its
# terminal_reason begins. "aborted_streaming" and "aborted_tools" are those
# seen (recordings/message-ended-*-sigint.json, Claude Code 2.1.357).
EXECUTION_ERROR = "error_during_execution"
ABORTED = "aborted"

# The outcomes that a message's run which was ended is told of with, in place
# of the class of a failure: the second where the message was called off
# before the agent had started.
ENDED = "Ended"
ENDED_BEFORE_START = "EndedBeforeStart"

# The fields of a call's input by which the agent is told which call it was,
# the first that holds any text: its command, its path or its title, which
# for a subagent is its description.
KNOWN_BY = ("command", "file_path", "path", "title", "description")

# Seconds added to a message's ceiling for the Tool server's entry in the
# run's MCP configuration. Without an entry timeout, Claude Code cuts a
# call that waits more than 60 seconds to begin its answer, a permission
# request waiting for the user among them. With one, it waits that long
# for the whole call (code.claude.com/docs/en/mcp, "Time limits on MCP
# tool calls"; verified with Claude Code 2.1.341).
ENTRY_MARGIN = 60

# Namespace of a session's conversation UUID, made from the session's ID,
# so the adapter keeps no record of its own.
CONVERSATIONS = uuid.UUID("5d0f3c2e-8a4b-5e61-9c7d-2f1b6a8e4c90")

# How a --resume that names no saved conversation shows. Claude Code
# exits with 1 and writes NO_CONVERSATION to standard error, as documented
# (code.claude.com/docs/en/errors, "No conversation found with the
# session ID"), and to the result's errors. The result's
# startup_failure_reason is RESUME_NOT_FOUND, which the documentation does
# not list: it rests on recordings/message-resume-not-found.json (Claude
# Code 2.1.341).
NO_CONVERSATION = "No conversation found with session ID"
RESUME_NOT_FOUND = "resume_target_not_found"

# Assistant-message error categories, and result HTTP statuses, that mean
# the call was refused before the Model took it
# (code.claude.com/docs/en/agent-sdk/typescript, SDKAssistantMessage and
# SDKResultMessage). An overloaded API counts too: "overloaded" is the
# API's 529, and when a 529 ends the turn the assistant message carries
# "server_error" while the result's api_error_status is 529.
REFUSED = frozenset({"authentication_failed", "oauth_org_not_allowed",
                     "account_on_hold", "billing_error", "rate_limit",
                     "overloaded", "model_not_found",
                     "cloud_credential_error"})
REFUSED_STATUSES = frozenset({401, 403, 429, 529})

# Joins two text blocks of the reply, in the stream and in the Reply.
BETWEEN_BLOCKS = "\n\n"

# --setting-sources with an empty value, as one argument: no run loads a
# settings source of Claude Code's own. So no settings file, hook,
# instruction file or rule applies from the provider's configuration
# directory, the working directory, or a folder above or below it. Nor
# are the account's plugins downloaded or loaded, which user settings
# enable and the claude.ai sign-in syncs
# (code.claude.com/docs/en/plugins/loading, "Sign-in requirements for
# terminal sync"). Verified with Claude Code 2.1.337: no hook,
# instruction file or rule of the Workspace or a folder above it ran or
# loaded, where the "project" source ran them all.
NO_SETTING_SOURCES = "--setting-sources="

# Settings of every run (code.claude.com/docs/en/settings-reference): no
# auto memory beside Mind Palace (autoMemoryEnabled); no hook, wherever
# one is configured (disableAllHooks); and, with the connectors off, none
# of the account's connectors fetched (disableClaudeAiConnectors).
NO_AUTO_MEMORY = {"autoMemoryEnabled": False}
NO_HOOKS = {"disableAllHooks": True}

# Message and first-words runs turn Claude Code's own compaction off
# (autoCompactEnabled). The context then grows until the memory is
# updated, by the user or at the start of a day, and the context bar
# measures the share of the Model's window. Verified with Claude Code
# 2.1.337: with it on, a run reported system/compact_boundary, trigger
# auto, near the window's end; with it off, the context stayed whole. A
# memory prompt is one prompt, and needs neither.
NO_AUTO_COMPACT = {"autoCompactEnabled": False}
NO_CONNECTORS = {"disableClaudeAiConnectors": True}

# A message's run while the account's connectors are on. Either of two
# things keeps them out (verified with Claude Code 2.1.337 under a
# claude.ai sign-in):
#
# - --strict-mcp-config, which skips every server but those of
#   --mcp-config (code.claude.com/docs/en/cli-reference);
# - a run that begins before they connect, since Claude Code connects
#   them in the background (code.claude.com/docs/en/agent-sdk/mcp,
#   "Connection timing").
#
# So such a run is started without --strict-mcp-config, and its startup
# waits for its servers. MCP_CONNECTION_NONBLOCKING "0" makes "startup
# wait for the whole connection batch", and MCP_CONNECT_TIMEOUT_MS is how
# long the batch is waited for before the tool list is taken (the same
# page, "Make startup wait for servers"; code.claude.com/docs/en/env-vars).
# Both go in the env block of the run's --settings, which Claude Code
# applies at startup, so that no Runner needs an environment of its own.
#
# CONNECT_BATCH_MS does not bound the wait. A connector still connecting
# when it passes is waited for again before the first turn, until it
# connects or its own MCP_TIMEOUT passes, 30 seconds by default: one run
# took 31.4 seconds to reach system/init. So a reply waits about 1.5
# seconds as a rule (1.2 to 2.0 seconds in eleven runs), and up to about
# 30 seconds per message while a connector does not answer. Turning the
# connectors off is the user's way out. A run whose system/init comes
# later than SLOW_START_S is logged with its servers' states. The adapter
# neither restarts a run nor lowers another timeout.
CONNECT_BATCH_MS = 5000
CONNECTORS_AWAITED = {"MCP_CONNECTION_NONBLOCKING": "0",
                      "MCP_CONNECT_TIMEOUT_MS": str(CONNECT_BATCH_MS)}
SLOW_START_S = 5

# Variables blanked in the same env block, which outranks the inherited
# environment, so the process's environment brings nothing into a
# message's run that is not held to its own servers.
# CLAUDE_CODE_PLUGIN_DIRS would load a plugin folder as --plugin-dir does,
# even with no settings source. Claude Code's list has other variables
# that could bring in a plugin, a marketplace, an MCP server or a
# configuration file. Of those, none reached a run when planted, and the
# rest act only on what a settings source enables or on a flag no run
# passes.
ENVIRONMENT_SHUT = {"CLAUDE_CODE_PLUGIN_DIRS": ""}

# The env block of a message's run while the connectors are on.
CONNECTORS_ENV = {**CONNECTORS_AWAITED, **ENVIRONMENT_SHUT}

# Names of the files a run is given in the adapter's own folder:
#
# - its MCP servers, since --mcp-config takes a path as it takes a string
#   (code.claude.com/docs/en/cli-reference, "Load MCP servers from JSON
#   files or strings"; verified with Claude Code 2.1.337);
# - the session context, since --append-system-prompt-file appends from a
#   file in interactive and non-interactive modes alike (the same page,
#   "System prompt flags").
#
# Each is written whole, readable and writable by its
# owner only, under a fresh name, and removed when the run ends, however
# it ends. clear_run_files removes those a killed process left.
RUN_FILES = re.compile(r"(servers|context)-[0-9a-f]{32}\.(json|txt)")
CONTEXT_FILE_FLAG = "--append-system-prompt-file"

# Without --strict-mcp-config, NO_SETTING_SOURCES keeps out the servers
# of the configuration directory's .claude.json, of a .mcp.json in or
# above the working directory, and of a plugin enabled there or synced
# for the account. Planting one of each and reading the run's system/init
# verified it. ENVIRONMENT_SHUT keeps out what the environment names.

# Where a server named in a run's system/init came from, by the source
# Claude Code gives it, "where the server's definition came from"
# (code.claude.com/docs/en/agent-sdk/typescript, McpServerStatus and
# McpServerProvenance). A server of --mcp-config is "dynamic": the Tool
# server, a module, or a server of the MCP server list, each by its name. An
# account's connector is "claudeai", and anything else is "other". A name
# alone decides only when Claude Code gives no source, as releases before
# the field did not.
FROM_TOOL_SERVER = "tool_server"
FROM_MODULE = "module"
FROM_SERVER_LIST = "server_list"
FROM_ACCOUNT = "account"
FROM_OTHER = "other"
DYNAMIC = "dynamic"
CLAUDE_AI = "claudeai"

# The memory prompt's whole system prompt, in place of Claude Code's.
BACKGROUND_SYSTEM_PROMPT = "Answer the request exactly as it asks."

# Half of a surrogate pair, once JSON is read: the two halves of one are then
# the character they stand for. And the half that comes first.
HALF_PAIR = re.compile("[\ud800-\udfff]")
FIRST_HALF = re.compile("[\ud800-\udbff]")

# Longest single argument on Linux: 32 pages (MAX_ARG_STRLEN), its
# terminating null byte included (execve(2), "Limits on size of arguments
# and environment", and E2BIG). That is 131,072 bytes with the 4 KiB pages
# of the container's kernel.
ARGUMENT_LIMIT = 32 * 4096
CONTEXT_FLAG = "--append-system-prompt="

# The model Claude Code names on a message it makes up itself, such as its
# own answer to a command (recordings/message-slash-command.json).
SYNTHETIC = "<synthetic>"

# Put before a message Claude Code would read as a command, so that it
# hands the message to the Model as text (as_message). One space is the
# least of what was tried, and enough (recordings/message-slash-as-text.json).
COMMAND_MARK = " "

# The line of each file a message carries, after its words and
# BEFORE_FILES (listed): its path relative to the Workspace, which is the
# run's working directory; the name the user gave it, as quoted writes it;
# its media type; and its size in bytes. The path and the type are the
# server's own: uploads/<day>/<id>.<extension> and a type of file_types.
# The agent reads the file with its own tools, a Read inside the working
# directory asking nothing (recordings/message-read-file.json).
FILE_LINE = "File: {path} ({name}, {media_type}, {bytes} bytes)"
BEFORE_FILES = "\n\n"

# The built-in tools of a message's run, passed by --tools, which limits a
# run's built-in tools to those named and leaves MCP tools alone
# (code.claude.com/docs/en/cli-reference). They are the file, shell and
# web tools, by their names in code.claude.com/docs/en/tools-reference;
# ToolSearch, which loads an MCP tool whose description is deferred; and
# Agent, which starts subagents and asks no permission of its own, since
# each tool a subagent calls is held to the run's permissions as the
# agent's own is. A run's system/init lists Agent by its former name, Task.
# There is no tool that schedules, notifies or reaches another session. A
# memory prompt has none.
TOOLS = (READ, WRITE, EDIT, GLOB, GREP, BASH, WEB_SEARCH, WEB_FETCH,
         TOOL_SEARCH, AGENT)

# How a message's run may use subagents, in the env block of its --settings
# (code.claude.com/docs/en/env-vars):
#
# - CLAUDE_CODE_DISABLE_BACKGROUND_TASKS "1": the agent waits for the
#   subagents it starts, which still work side by side. Without it a -p run
#   starts them in the background: the reply's words end, the process stays
#   open for them, and each that ends begins another turn with a result of
#   its own (recordings/message-subagents-background.json). It turns
#   background shell commands off too, so a command that reaches its
#   timeout is stopped.
# - CLAUDE_CODE_FORK_SUBAGENT "0": the agent cannot start a fork, a subagent
#   that carries the whole conversation on. A fork runs on the
#   conversation's model whatever the user chose for the subagents
#   (SUBAGENT_MODEL). Verified with Claude Code 2.1.357: asked for one, a
#   run made it, and with "0" was answered "Agent type 'fork' not found".
# - CLAUDE_CODE_MAX_SUBAGENT_SPAWN_DEPTH "1": a subagent cannot start
#   another, since Claude Code withholds Agent from it
#   (code.claude.com/docs/en/sub-agents, "Let subagents spawn their own
#   subagents"; Claude Code 2.1.217 or later). The stream gives the calls of
#   a subagent the agent started, and of one started by a subagent only its
#   steps, so what that one did could not be logged. Verified with Claude
#   Code 2.1.357: asked to start another, a subagent did
#   (recordings/message-subagents.json), and with "1" had no tool to and did
#   the work itself (recordings/message-subagent-one-level.json).
SUBAGENTS_ENV = {"CLAUDE_CODE_DISABLE_BACKGROUND_TASKS": "1",
                 "CLAUDE_CODE_FORK_SUBAGENT": "0",
                 "CLAUDE_CODE_MAX_SUBAGENT_SPAWN_DEPTH": "1"}

# The agent reads a web page with its own WebFetch. Under a claude.ai
# sign-in, a run that has Agent loses WebFetch from its tools, and a
# subagent of Claude Code's own, web-fetch, is to read pages for it; this
# deny rule, in the run's --settings, turns that subagent off and gives
# WebFetch back (code.claude.com/docs/en/tools-reference, "Turn off the
# web-fetch subagent"). Verified with Claude Code 2.1.357: without the
# rule, a run asked to read a page fetched it with curl, for which the user
# is asked to allow curl; with it, the run called WebFetch, for which the
# user is asked to allow the page's host. Any other subagent may call
# WebFetch itself.
OWN_WEB_FETCH = {"permissions": {"deny": [f"{AGENT}(web-fetch)"]}}

# The events that tell of a run's tasks, and what tells a subagent from
# another task, such as a shell command a subagent runs in the background
# (code.claude.com/docs/en/agent-sdk/typescript, SDKTaskStartedMessage,
# SDKTaskProgressMessage, SDKTaskUpdatedMessage and
# SDKTaskNotificationMessage): its task_type is SUBAGENT_TASK, and it is not
# "ambient", a task of Claude Code's own. ENDS holds how a task ended, by
# each word for it that ends one: "killed" is task_updated's, "stopped"
# task_notification's, and the others are both's.
TASK_STARTED = "task_started"
TASK_PROGRESS = "task_progress"
TASK_UPDATED = "task_updated"
TASK_NOTIFICATION = "task_notification"
SUBAGENT_TASK = "local_agent"
ENDS = {"completed": DONE, "failed": FAILED, "killed": STOPPED,
        "stopped": STOPPED}

# What a result holds of the tokens of its run. Its usage counts the agent's
# own calls of the Model alone, and its modelUsage, by model, every call of
# the session, those of the runs before it among them
# (code.claude.com/docs/en/agent-sdk/cost-tracking). USED_SINCE, which the
# documentation does not list, holds by model, in modelUsage's own form,
# every call since the result before it or, in a run's first, since the run
# began: the agent's, its subagents' and Claude Code's own. That rests on
# the runs of one session in recordings/, message-slash-unmatched and the
# five that resume it, where each run's is what it added to modelUsage; on
# recordings/message-subagents-background.json, where the first of three
# results holds all and the others nothing; and on a run of Claude Code
# 2.1.357 that resumed one cut off with no result, whose tokens were in its
# modelUsage and not in this. TOTALS names each count as the log does.
USED_SINCE = "model_usage_since_last_result"
TOTALS = {"total_input_tokens": "inputTokens",
          "total_output_tokens": "outputTokens",
          "total_cache_read_tokens": "cacheReadInputTokens",
          "total_cache_write_tokens": "cacheCreationInputTokens"}

# What begins the line Claude Code writes to standard error when it stops
# background work it has waited for too long, and ends as if nothing were
# lost, with exit code 0 (code.claude.com/docs/en/headless, "Check whether
# claude -p stopped waiting for a subagent";
# recordings/message-subagents-stopped.json). No run waits for background
# work while SUBAGENTS_ENV holds.
WORK_STOPPED = "Background tasks still running"

# The provider's own rule that allows its shell tool: the bare tool name
# in --allowedTools, with no pattern, so that it matches every command
# (code.claude.com/docs/en/permissions). Claude Code then runs a shell
# command without a permission request, but still asks where its own
# checks hold back a command they can read. Verified with Claude Code
# 2.1.341, with the search tool and this rule allowed, these each asked:
#
# - a redirect, tee -a, cp or sed -i onto .zshrc, .bashrc, .gitconfig or
#   a file under ~/.claude, inside the working directory or outside it;
# - rm -rf of the working directory or its parent.
# The same act through
# another program did not ask: python3 -c wrote .zshrc, sh -c wrote
# .bashrc, and python3 -c removed the working directory. Output
# redirected to any other file outside the working directories ran
# unasked too. The checks read commands, not what they do.
SHELL_RULE = BASH

# The models a role may be given. "Default" comes first, and leaves the
# model to the deployment or to Claude Code. Then come the four aliases
# of the alias table in code.claude.com/docs/en/model-config ("Model
# aliases"), in its order. --model takes an alias (claude --help, Claude
# Code 2.1.337), and an alias follows the newest version Claude Code
# knows, so the list does not go stale with a release. Left out of the
# table: "default", which "Default" stands for; "best", the same model as
# opus; "sonnet[1m]" and "opus[1m]", which have no effect where the alias
# already has a native 1M window, as on the Anthropic API; and
# "opusplan", which changes model only in plan mode, which no run uses.
CHOICES = (ModelChoice(None, "Default"), ModelChoice("fable", "Fable"),
           ModelChoice("sonnet", "Sonnet"), ModelChoice("opus", "Opus"),
           ModelChoice("haiku", "Haiku"))

# --model for "Default" when the deployment names no model: the alias
# that "reverts to the runtime default for your account" (model-config,
# "Model aliases"). It is passed to every run of the conversation and of
# the memory, new or resumed, because a session resumed without --model
# "keeps the model it was saved on" ("Which model a resumed session
# uses"). Verified with Claude Code 2.1.341: without --model a resumed
# conversation stayed on Haiku, and with --model default it moved to the
# account's default. So "Default" means the same in every run, and the
# adapter keeps no record of what a session last ran on.
RUNTIME_DEFAULT = "default"

# The subagents' model, set in the env block of the run's --settings,
# which Claude Code applies at startup (settings-reference, "When Claude
# Code applies env values"). CLAUDE_CODE_SUBAGENT_MODEL alone does not
# move the built-in Explore and Plan subagents, a model Claude passes as
# it starts one, or a subagent's own model field. With
# CLAUDE_CODE_SUBAGENT_MODEL_FORCE "1", Claude Code applies the one model
# "to every subagent, teammate, and workflow agent". Two are excepted, and
# run on the conversation's model: a fork, which SUBAGENTS_ENV keeps the
# agent from starting, and a skill that runs in a subagent, which no run
# has, since none has the Skill tool (code.claude.com/docs/en/sub-agents,
# "Choose a model" and "Run every subagent on one model"; Claude Code
# 2.1.257 or later).
SUBAGENT_MODEL = "CLAUDE_CODE_SUBAGENT_MODEL"
SUBAGENT_MODEL_FORCE = "CLAUDE_CODE_SUBAGENT_MODEL_FORCE"

# The assistant-message error category for a model the API refused: "the
# selected model doesn't exist or isn't available to your account or
# deployment" (code.claude.com/docs/en/agent-sdk/typescript,
# SDKAssistantMessage).
MODEL_REFUSED = "model_not_found"

# The account's usage, from the rate_limit_event a run prints. Its
# rate_limit_info.unifiedWindows holds each window by its key; the week's,
# WEEK, holds utilization, the share spent, and resetsAt, when the window
# starts again, in seconds since 1970. Only the week's is read, as a window
# WEEK_SECONDS long. The shape rests on a run of Claude Code 2.1.346, kept
# with made-up numbers in recordings/message-usage.json; the runs of
# 2.1.341 gave "status" alone, and report nothing.
RATE_LIMIT_EVENT = "rate_limit_event"
WEEK = "seven_day"
WEEK_SECONDS = 7 * 24 * 60 * 60

# The bounds of a reading: the share spent, from 0 to 1, each end
# included; and the reset, one a week's window can have: after the moment
# the event is read, and at most WEEK_SECONDS and CLOCK_SKEW_SECONDS after
# it, since a fresh week's reset is a whole week on by the account's clock,
# which this machine's may be behind. A value out of its bounds, or not a
# number, reports nothing, and the reading before it stands. What Claude
# Code gives over the limit is unproved: a share above 1 would report
# nothing.
SHARE_BOUNDS = (0, 1)
CLOCK_SKEW_SECONDS = 5 * 60


@dataclass(frozen=True)
class Activity:
    """One thing a message's run did, as Claude Code's stream told it.

    kind is "run_started", "conversation_started", "model_call",
    "tool_called", "tool_returned", "run_ended", "server_skipped" or
    "slow_to_start". A call carries the tool's full name, the call's ID,
    and its input as the Model wrote it, which the receiver keeps only in
    part. A result carries the tool's name, the call's ID, whether it was
    an error, and the permission decision's source as a word, when the
    stream gave one. subagent is the ID of the subagent whose call or result
    it is, the one its Subagent has, empty where Claude Code gave none, or
    None for the agent's own. The other kinds carry facts: each a number, a
    word or a flag. No text, thinking or tool result is ever in one, and no
    word of a subagent's.

    "run_started" is told once for each run. "run_ended" counts the whole
    run, over every result Claude Code gives of it: its turns, its tokens,
    its permission denials and the time it worked; with how many subagents
    it started and how many of them failed, and "unfinished" when it ended
    with work it had begun not done. The tokens are the run's total, under
    the names of TOTALS: the agent's, its subagents' and Claude Code's own.
    Where Claude Code gives no such count for the whole run (USED_SINCE),
    they are the agent's own, under the names a "model_call" has. A run that
    gave no result has neither. Its "cause" is what ended it, where it was
    ended, with the seconds of the limit that was reached, "timed_out_after"
    or "silent_after", and with how many calls were cut off, "cut"; its
    "outcome" is then ENDED, or ENDED_BEFORE_START where the message was
    called off (Ending.called_off), whether or not a run of it was begun;
    and its "reason" is the runner's word for why something of the run may be
    at work still, where that is so."""
    kind: str
    tool: str | None = None
    call: str | None = None
    input: Mapping[str, Any] | None = None
    error: bool | None = None
    source: str | None = None
    subagent: str | None = None
    facts: Mapping[str, int | str | bool | None] = field(default_factory=dict)


class Run(Protocol):
    """One run of the provider's program."""

    def output(self) -> Iterator[str]:
        """Each line of its standard output, without its line ending, as it
        comes, until the program closes it or has ended. Every line the
        program wrote before its end is given, and nobody else who holds
        the output is waited for."""
        ...

    def wait(self) -> int:
        """Wait for the program to end, and return its own exit code: 128
        plus the signal's number when a signal ended it. Raises
        ChildProcessError, whose text is a word for why, where the runner
        cannot tell that all of the run has ended."""
        ...

    def errors(self) -> str:
        """Its standard error, once it has ended, by the rule of its
        output."""
        ...

    def stop(self, gently: bool = False) -> None:
        """Have the run ended, if it has not ended, and return at once: wait
        says when it has. gently has the program sent SIGINT first, alone,
        so that Claude Code keeps what it was writing; without it, the run
        is sent SIGTERM. A second time does nothing, whichever it asks."""
        ...


class Runner(Protocol):
    """Starts the provider's program."""

    def start(self, args: Sequence[str], input: str,
              cwd: str | None) -> Run:
        """Start the program with args, in cwd, or where the Runner chooses
        when None, and write input to its standard input, then close it.
        Raises OSError when the program cannot be started, with the error's
        own number where it, or cwd, is not there."""
        ...


class ClaudeCodeProvider:
    """The Provider port, with Claude Code behind it.

    runner: starts Claude Code.
    tool_server: the Tool server's URL. With None, the agent has no tool of
        Theophilus's.
    permission_tool: the name of the Tool server's tool that answers
        permission requests. It needs tool_server, and its name is
        reserved. With None, Claude Code itself denies a call that needs
        approval, as a -p run with nothing to answer it does
        (code.claude.com/docs/en/headless, "Auto-approve tools").
    unasked: the names of the Tool server's tools that a message's run
        allows unasked, by --allowedTools, each under its full name,
        mcp__theophilus__<name>, which matches that one tool
        (code.claude.com/docs/en/permissions, "MCP"). Never the whole
        server, since the permission tool is served from it too. With
        none, nothing is allowed unasked.
    mcp_servers: returns the MCP server list, read before each message.
        Each entry holds its server's name under "name", and the rest as
        Claude Code's MCP configuration takes a server. An entry whose
        name name_problem refuses is left out: the run goes on, and
        on_activity is told why.
    modules: looks for the modules, the services installed with
        Theophilus, and returns the Look. It is called once before each
        message's run, as the MCP server list is read, and never for a
        message that was stopped by then, for the first words or for a
        memory prompt. Each that was reached is a server of
        the run, under its ID, with its key, which so stands in the run's
        servers alone. What the look tells of those that were missed follows
        the message, in every process of its run.
    reserved: the IDs of all the modules, which name_problem keeps for them.
    connectors: whether the account's connectors are available to the
        agent, True or False, or a function returning it. It is read once
        before each message's run, and only True turns them on. The first
        words and memory prompts always run without them. What it raises
        is raised, and nothing starts. With them on, the run is started
        without --strict-mcp-config, its startup waits for them, and
        CONNECTORS_ENV shuts out what the environment could bring in.
    on_tools: given each message's run's tool list, the tools' full names,
        from its system/init event.
    on_servers: given the MCP servers each message's run names in its
        system/init event, as a tuple in Claude Code's order. Each is a
        dict of "name"; "status" and "source" as Claude Code gives them,
        None when not a string; and "from": FROM_TOOL_SERVER, FROM_MODULE,
        FROM_SERVER_LIST, FROM_ACCOUNT or FROM_OTHER.
    every_shell_command: returns the setting that allows every shell
        command. It is read once before each message's run, never for a
        memory prompt. When it returns True, the run allows SHELL_RULE
        unasked; anything else starts the run without it. What it raises
        is raised, and nothing starts.
    on_activity: given an Activity for each thing a message's run does,
        never a memory prompt's, on the caller's thread. It also hears of
        a skipped server, and of a run whose system/init event comes more
        than SLOW_START_S seconds after its start.
    model: the deployment's model. With None, Claude Code chooses.
    chosen_models: returns the user's choice for each role, by role, None
        or missing for "Default". It is read once as each run starts,
        never in the middle of one. What it raises is raised, and nothing
        starts. A conversation run (submit) or memory run (background)
        gets its role's choice, else model, else RUNTIME_DEFAULT. A
        message's run gives the subagents the user's choice for them, and
        nothing when there is none, so Claude Code chooses theirs as it
        would without Theophilus.
    on_model: told the model each role ran on, once the run has ended.
        The conversation's and the memory's come from the run's
        system/init event, unless the run raised ModelUnavailable. The
        subagents' comes from the first message, naming its model, of the
        last subagent the run started.
    on_subagents: given the session's ID and the Subagents of its message's
        run, all of them in the order they started, each time anything of
        them changes, on the caller's thread. A run that starts none gives
        none. One still working when its run ends, however it ends, is
        given as STOPPED, since Claude Code then tells no end of it. Each
        time is what now gives as its event is read.
    on_usage: given the account's Usage of its week each time a run's
        stream carries it, as the event comes: in a message's run, the
        first words' and a memory prompt's alike, and so in a run then
        refused for its rate limit, before the refusal is raised. A
        rate_limit_event reports one when it holds the week's window
        (WEEK) with its share and its reset each a number within its
        bounds: SHARE_BOUNDS, and a reset after the moment now gives and
        at most WEEK_SECONDS and CLOCK_SKEW_SECONDS after it. That moment
        is the time the usage is of. Any other event reports nothing.
    max_turns: limits a run's turns. With None, Claude Code decides.
    limits: the Limits of a message's run, over every process it takes. With
        a ceiling, the Tool server's entry gets a timeout ENTRY_MARGIN
        seconds longer, in milliseconds.
    timeout: seconds after which the first words' run or a memory prompt's
        is stopped, or None for no limit: one Model call with no tool needs
        no other.
    waits: returns whether a permission request waits for the user, which
        holds a message's silence.
    on_ending: called as a message's run is about to be ended, once its
        cause is recorded, and before anything is sent to it.
    workspace, empty_directory: the working directory of a message's run
        and of a memory prompt. With None, the runner decides.
    run_files: a folder of the adapter's own. A run's servers and session
        context are written there, each a file only its owner can read,
        passed by its path and removed as the run ends. With None, they
        are passed as arguments.
    clock: a monotonic clock, in seconds, that a run's start and its limits
        are measured by.
    now: the time, as an aware datetime, that a usage is of and its reset
        is held to, as its event is read, and that a subagent starts and
        ends at.

    What on_servers, on_activity, on_model, on_subagents or on_usage raises
    is dropped, and the run goes on; so is what on_ending raises, and the run
    is ended all the same. A run whose model Claude Code refused raises
    ModelUnavailable, which names the model. A session's messages run one at
    a time: a second submit for a session waits until the first has ended,
    and two sessions never wait for each other. An argument longer
    than Linux takes is refused before anything starts."""

    # Claude Code reports the account's usage, through on_usage.
    reports_usage = True

    def __init__(self, runner: Runner, *, tool_server: str | None = None,
                 permission_tool: str | None = None,
                 unasked: Sequence[str] = (),
                 mcp_servers: Callable[[], Iterable[Mapping[str, Any]]] =
                 tuple,
                 modules: Callable[[], Look] = Look,
                 reserved: Collection[str] = (),
                 connectors: bool | Callable[[], bool] = True,
                 on_tools: Callable[[tuple[str, ...]], None] | None = None,
                 on_servers: Callable[[tuple[dict[str, str | None], ...]],
                                      None] | None = None,
                 every_shell_command: Callable[[], bool] | None = None,
                 on_activity: Callable[[Activity], None] | None = None,
                 model: str | None = None,
                 chosen_models: Callable[[], Mapping[str, str | None]] |
                 None = None,
                 on_model: Callable[[str, str], None] | None = None,
                 on_subagents: Callable[[str, tuple[Subagent, ...]], None] |
                 None = None,
                 on_usage: Callable[[Usage], None] | None = None,
                 max_turns: int | None = None,
                 limits: Limits = Limits(),
                 timeout: float | None = None,
                 waits: Callable[[], bool] = lambda: False,
                 on_ending: Callable[[], None] = lambda: None,
                 workspace: str | None = None,
                 empty_directory: str | None = None,
                 run_files: str | None = None,
                 clock: Callable[[], float] = time.monotonic,
                 now: Callable[[], datetime] =
                 lambda: datetime.now(timezone.utc)) -> None:
        if permission_tool is not None and tool_server is None:
            raise ValueError("a permission tool is served by the Tool "
                             "server, so it needs the Tool server's address")
        self.runner = runner
        self.tool_server = tool_server
        self.permission_tool = permission_tool
        self.unasked = tuple(unasked)
        self.mcp_servers = mcp_servers
        self.modules = modules
        self.reserved = tuple(reserved)
        self.connectors = connectors
        self.on_tools = on_tools
        self.on_servers = on_servers
        self.every_shell_command = every_shell_command
        self.on_activity = on_activity
        self.model = model
        self.chosen_models = chosen_models
        self.on_model = on_model
        self.on_subagents = on_subagents
        self.on_usage = on_usage
        self.max_turns = max_turns
        self.limits = limits
        self.timeout = timeout
        self.waits = waits
        self.on_ending = on_ending
        self.workspace = workspace
        self.empty_directory = empty_directory
        self.run_files = run_files
        self.clock = clock
        self.now = now
        # For each session with a submit running or waiting: its lock, and
        # how many submits hold it or wait for it.
        self._sessions: dict[str, list] = {}
        self._sessions_guard = threading.Lock()

    def models(self) -> tuple[ModelChoice, ...]:
        return CHOICES

    def submit(self, submission: Submission,
               on_text: Callable[[str], None] | None = None) -> Reply:
        with self._one_at_a_time(submission.session), \
                _RunFiles(self.run_files) as files:
            chosen = self._chosen()
            model = chosen.get(CONVERSATION) or self.model or \
                RUNTIME_DEFAULT
            if submission.tools:
                servers = self._servers(submission.stop)
                args = self._message_args(submission, model,
                                          chosen.get(SUBAGENTS),
                                          servers.config, files)
            else:
                servers = _Servers()
                args = self._words_args(submission, model, files)
            conversation = str(uuid.uuid5(CONVERSATIONS, submission.session))
            subagents = _Subagents(submission.session, self.on_subagents,
                                   self.now)
            left = _Left(lambda: submission.stop.cause is not None)
            stream = _Stream(on_text, left,
                             self.on_tools if submission.tools else None,
                             self.on_activity,
                             self.on_servers if submission.tools else None,
                             servers.came_from,
                             clock=self.clock if submission.tools else None,
                             subagents=subagents)
            for name, reason in servers.skipped:
                stream.skipped(name, reason)
            text = followed(
                listed(submission.text, submission.attachments),
                submission.taken, submission.quoting, submission.endings,
                servers.told)
            bounds = _Bounds(
                submission.stop, Watch(self.limits, self.clock, self.waits),
                GENTLY, self.on_ending) \
                if submission.tools else self._deadline()
            try:
                outcome = self._run([*args, "--resume", conversation],
                                    as_message(text), self.workspace, bounds,
                                    stream)
                if outcome.no_conversation():
                    outcome = self._run([*args, "--session-id",
                                         conversation],
                                        as_message(followed(
                                            text, submission.opening)),
                                        self.workspace, bounds, stream,
                                        anew=True)
            finally:
                subagents.run_ended()
            ended = outcome.ended() if submission.tools else None
            result = outcome.result() or {}
            if ended is None:
                try:
                    result = outcome.checked(model)
                except (Unavailable, CallFailed) as error:
                    self._ran(outcome, CONVERSATION, error)
                    stream.ended(outcome, error)
                    raise
            ending = None if ended is None else left.ending(
                ended.cause, saved=bool(result), started=outcome.started)
            self._ran(outcome, CONVERSATION, None)
            stream.ended(outcome, None, ending)
            numbers = outcome.context(result)
            if ending is None:
                return Reply(outcome.text(), *numbers)
            return Reply(left.text, *numbers, ended=ending)

    def background(self, prompt: str, schema: dict[str, Any]) -> Answer:
        try:
            chosen = self._chosen()
        except Exception as error:
            # A choice that cannot be read is a call never made: the
            # memory's task is released with no attempt counted, and tried
            # again after the Worker's wait.
            raise Unavailable("the model chosen for the memory could not be "
                              "read", reason="settings_unreadable") \
                from error
        model = chosen.get(MEMORY) or self.model or RUNTIME_DEFAULT
        args = [*self._common_args(model), "--tools", "",
                "--no-session-persistence",
                "--settings", json.dumps({**NO_AUTO_MEMORY, **NO_HOOKS,
                                          **NO_CONNECTORS}),
                "--system-prompt", BACKGROUND_SYSTEM_PROMPT,
                f"--json-schema={json.dumps(schema)}"]
        outcome = self._run(args, as_message(prompt), self.empty_directory,
                            self._deadline())
        try:
            result = outcome.checked(model)
        except (Unavailable, CallFailed) as error:
            self._ran(outcome, MEMORY, error)
            raise
        self._ran(outcome, MEMORY, None)
        if "structured_output" in result:
            text = json.dumps(result["structured_output"], ensure_ascii=False,
                              separators=(",", ":"))
        else:
            text = result.get("result") or ""
        return Answer(text, result.get("usage"))

    @contextmanager
    def _one_at_a_time(self, session):
        with self._sessions_guard:
            held = self._sessions.setdefault(session, [threading.Lock(), 0])
            held[1] += 1
        try:
            with held[0]:
                yield
        finally:
            with self._sessions_guard:
                held[1] -= 1
                if not held[1]:
                    del self._sessions[session]

    def _chosen(self):
        """Read the user's model choice for each role, once for the run
        about to start. Returns {} when there is nothing to read them by."""
        if self.chosen_models is None:
            return {}
        chosen = self.chosen_models()
        return {role: name for role, name in dict(chosen).items()
                if isinstance(name, str) and name}

    def _ran(self, outcome, role, error):
        """Tell on_model the model each role of the run ran on.

        The role's own model comes from the run's system/init event, unless
        it was refused. The subagents' comes from the first message, naming
        a model, of the last subagent the run started. What on_model raises
        is dropped."""
        if self.on_model is None:
            return
        ran = []
        init = outcome.first("system", "init") or {}
        if isinstance(init.get("model"), str) and init["model"] and \
                not isinstance(error, ModelUnavailable):
            ran.append((role, init["model"]))
        if role == CONVERSATION:
            subagent = outcome.subagent_model()
            if subagent is not None:
                ran.append((SUBAGENTS, subagent))
        for each, model in ran:
            try:
                self.on_model(each, model)
            except Exception:
                pass

    def _connectors(self):
        """Whether the account's connectors are on for the message's run
        about to start, read once as it starts."""
        on = self.connectors() if callable(self.connectors) \
            else self.connectors
        return on is True

    def _common_args(self, model, strict=True):
        """Return the arguments every run begins with.

        strict adds --strict-mcp-config, which holds the run to the servers
        of its --mcp-config and keeps out every other, the account's
        connectors among them."""
        args = ["-p", "--output-format", "stream-json", "--verbose",
                NO_SETTING_SOURCES,
                *(["--strict-mcp-config"] if strict else []),
                "--disable-slash-commands", "--model", model]
        if self.max_turns is not None:
            args += ["--max-turns", str(self.max_turns)]
        return args

    def _servers(self, stop):
        """Return the _Servers of a message's run that is about to start: the
        MCP server list, read once, each module that the look at them
        reached, and the Tool server when there is one. Where stop has ended
        the message by now no run of it starts, and no module is looked
        for."""
        servers, came_from, skipped = {}, {}, []
        for entry in self.mcp_servers():
            server = dict(entry)
            name = server.pop("name", None)
            reason = name_problem(name, self.reserved)
            if reason is not None:
                skipped.append((name, reason))
                continue
            servers[name], came_from[name] = server, FROM_SERVER_LIST
        look = self.modules() if stop.cause is None else Look()
        for id, reached in look.reached.items():
            servers[id], came_from[id] = {
                "type": "http", "url": reached.address,
                "headers": {"Authorization": f"Bearer {reached.key}"},
                "alwaysLoad": True}, FROM_MODULE
        if self.tool_server is not None:
            # "alwaysLoad" puts the Tool server's tools in the Model's
            # context from the start. Otherwise Claude Code defers every MCP
            # tool behind ToolSearch, and the agent spends one more Model
            # call loading the search tool before its first search
            # (code.claude.com/docs/en/mcp, "Exempt a server from
            # deferral"). Startup then waits for this server's tools, as the
            # first turn waits for every server of --mcp-config, until it
            # connects or times out. A module gets it too, and no server of
            # the user's.
            entry = {"type": "http", "url": self.tool_server,
                     "alwaysLoad": True}
            if self.limits.ceiling is not None:
                entry["timeout"] = round(
                    (self.limits.ceiling + ENTRY_MARGIN) * 1000)
            servers[TOOL_SERVER] = entry
            came_from[TOOL_SERVER] = FROM_TOOL_SERVER
        return _Servers(servers, came_from, tuple(skipped), look.told)

    def _message_args(self, submission, model, subagents, servers,
                      files=None):
        """Return the arguments of a message's run, with servers by
        --mcp-config.

        With the connectors on, the run is not held to those servers, and
        waits for the connectors at its start, with CONNECTORS_ENV. Given
        files, the servers and the session context are passed as files."""
        connectors = self._connectors()
        config = json.dumps({"mcpServers": servers})
        args = [*self._common_args(model, strict=not connectors),
                "--include-partial-messages",
                "--tools", ",".join(TOOLS),
                "--permission-mode", "default",
                "--mcp-config",
                config if files is None else files.write("servers", config)]
        unasked = []
        if self.tool_server is not None:
            unasked += [tool_prefix(TOOL_SERVER) + name
                        for name in self.unasked]
        # Read once, as the run starts: the run keeps what it read.
        if self.every_shell_command is not None and \
                self.every_shell_command() is True:
            unasked.append(SHELL_RULE)
        if unasked:
            args += ["--allowedTools", *unasked]
        if self.permission_tool is not None:
            args += ["--permission-prompt-tool",
                     tool_prefix(TOOL_SERVER) + self.permission_tool]
        # The env block: how the run may use subagents; the wait for the
        # connectors while they are on; and the subagents' model, which every
        # subagent the run starts runs on, when the user chose one.
        env = {**SUBAGENTS_ENV, **(CONNECTORS_ENV if connectors else {})}
        if subagents is not None:
            env.update({SUBAGENT_MODEL: subagents, SUBAGENT_MODEL_FORCE: "1"})
        args += ["--settings", json.dumps(
            {**NO_AUTO_MEMORY, **NO_HOOKS, **NO_AUTO_COMPACT,
             **({} if connectors else NO_CONNECTORS), **OWN_WEB_FETCH,
             "env": env})]
        return args + _context_args(submission.context, files)

    def _words_args(self, submission, model, files=None):
        """Return the arguments of a run with no tools, for a submission
        whose tools is False.

        It has no built-in tool (--tools with an empty value), no MCP
        server (--strict-mcp-config with no --mcp-config) and none of the
        account's connectors. So it has no permission tool, nothing allowed
        unasked, and no read of every_shell_command. Otherwise it is a
        message's run: in the Workspace, in the session's conversation,
        with the session context appended, by a file when files are given,
        so that the session's next message continues it."""
        args = [*self._common_args(model), "--include-partial-messages",
                "--tools", "", "--permission-mode", "default",
                "--settings", json.dumps({**NO_AUTO_MEMORY, **NO_HOOKS,
                                          **NO_AUTO_COMPACT,
                                          **NO_CONNECTORS})]
        return args + _context_args(submission.context, files)

    def _deadline(self):
        """The bounds of the first words, or of a memory prompt: a time limit
        alone, and SIGTERM alone, since neither has a reply to keep."""
        return _Bounds(Stop(), Watch(Limits(ceiling=self.timeout),
                                     self.clock))

    def _run(self, args, input, cwd, bounds, on_event=None, anew=False):
        """Run Claude Code once, within bounds, and return its _Outcome: one
        of no run, where there was a cause to end it before it could start.
        anew is whether it begins the conversation, since none was found."""
        _measured(args)
        if bounds.stop.cause is not None:
            return _Outcome([], [], None, "", None, bounds.end(False))
        if isinstance(on_event, _Stream):
            on_event.run_began(anew)
        try:
            run = self.runner.start(args, input, cwd)
        except OSError as error:
            raise Unavailable(f"Claude Code could not be started: "
                              f"{error.strerror or error}",
                              reason="not_started") from error
        ender = _Ender(run, bounds)
        events, others = [], []
        try:
            for event in _events(_heard(run.output(), bounds.watch), others):
                if _read_later(event, events):
                    events.append(event)
                self._report_usage(event)
                if on_event is not None:
                    on_event(event)
            code, left = _ended(run)
        except BaseException:
            run.stop()
            _ended(run)
            raise
        finally:
            end = ender.over()
        return _Outcome(events, others, code, run.errors(), left, end)

    def _report_usage(self, event):
        """Hand on_usage the account's usage an event carries, if it carries
        one."""
        if self.on_usage is None:
            return
        usage = _usage_of(event, self.now)
        if usage is None:
            return
        try:
            self.on_usage(usage)
        except Exception:
            # A reading never stops a run.
            pass


def _heard(lines, watch):
    """Each of a run's lines, as it comes. Any line at all, before it is read,
    says that Claude Code is alive."""
    for line in lines:
        watch.heard()
        yield line


def _ended(run):
    """Wait for run to end, and return its exit code and None; or, where not
    all of it may have ended, None and the runner's word for why."""
    try:
        return run.wait(), None
    except ChildProcessError as error:
        return None, str(error)


@dataclass(frozen=True)
class _End:
    """How a run was ended: by which cause, whether it was sent SIGINT
    first, and the seconds of the limit that was reached, None for a cause
    that is no limit's."""
    cause: str
    gently: bool
    seconds: float | None

    def after(self, cause):
        """The seconds of the limit whose reaching is cause, where that is
        what ended the run, and else None."""
        return self.seconds if self.cause == cause else None


@dataclass(frozen=True)
class _Bounds:
    """What may end the runs of one message, of the first words or of a
    memory prompt before they end by themselves.

    stop holds the cause, whoever sets it, and watch says when a limit is
    reached. gently is the causes at which a run is sent SIGINT first, and
    told is called before it is ended."""
    stop: Stop
    watch: Watch
    gently: frozenset[str] = frozenset()
    told: Callable[[], None] = lambda: None

    def end(self, gently):
        """The end that the cause makes, or None while there is none."""
        cause = self.stop.cause
        return None if cause is None else \
            _End(cause, gently, self.watch.limits.of(cause))


class _Ender:
    """Ends one run once there is a cause, on a thread of its own, until the
    run is over. It wakes as the Stop is set, and looks at the watch each
    LOOK_S seconds."""

    def __init__(self, run, bounds):
        self._run = run
        self._bounds = bounds
        # Held while the run is ended, so that whoever is told of it is told
        # while it is this run that ends, and never the next.
        self._lock = threading.Lock()
        self._over = False
        self._gently = False
        threading.Thread(target=self._look, name="run-limits",
                         daemon=True).start()

    def over(self):
        """Take it that the run is over, end nothing from now on, and return
        its _End, or None where there was no cause."""
        with self._lock:
            self._over = True
            return self._bounds.end(self._gently)

    def _look(self):
        stop, watch = self._bounds.stop, self._bounds.watch
        while (cause := stop.wait(LOOK_S)) is None and not self._over:
            if (due := watch.due()) is not None:
                stop.set(due)
        with self._lock:
            if self._over:
                return
            try:
                self._bounds.told()
            except Exception:
                # What cannot be told keeps no run from its end.
                pass
            self._gently = cause in self._bounds.gently
            self._run.stop(self._gently)


def _context_args(context, files):
    """Return the arguments that append the session context to the system
    prompt: none for no context; a file when files are given; else one
    argument."""
    if not context:
        return []
    if files is None:
        return [f"{CONTEXT_FLAG}{context}"]
    return [CONTEXT_FILE_FLAG, files.write("context", context)]


@dataclass(frozen=True)
class _Servers:
    """The servers of one message's run.

    config: each as --mcp-config takes it, by its name. came_from: where each
    of these came from, by its name. skipped: each of the MCP server list
    that was left out, by its name, with name_problem's reason. told: what the
    agent is told of the modules that are missing."""
    config: Mapping[str, Any] = field(default_factory=dict, repr=False)
    came_from: Mapping[str, str] = field(default_factory=dict)
    skipped: tuple[tuple[Any, str], ...] = ()
    told: str = ""


class _RunFiles:
    """The files one run is given, in folder.

    Each is written whole by write, readable and writable by its owner
    only, and all are removed as the run ends, however it ends. With no
    folder, nothing is written, and the adapter passes their text as
    arguments."""

    SUFFIX = {"servers": "json", "context": "txt"}

    def __init__(self, folder):
        self.folder = folder
        self.written = []

    def __enter__(self):
        return None if self.folder is None else self

    def __exit__(self, *raised):
        for path in self.written:
            try:
                os.unlink(path)
            except FileNotFoundError:
                pass
        self.written.clear()
        return False

    def write(self, kind, text):
        """Write text to a new file of kind, and return its path.

        Raises Unavailable, so that nothing starts, when the file cannot
        be written."""
        path = os.path.join(self.folder,
                            f"{kind}-{uuid.uuid4().hex}.{self.SUFFIX[kind]}")
        try:
            descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL |
                                 os.O_NOFOLLOW | os.O_CLOEXEC, 0o600)
        except OSError as error:
            raise Unavailable(f"Claude Code could not be given its {kind}: "
                              f"{error.strerror or error}",
                              reason="not_started") from error
        self.written.append(path)
        try:
            with os.fdopen(descriptor, "w", encoding="utf-8") as file:
                os.fchmod(file.fileno(), 0o600)
                file.write(text)
        except OSError as error:
            raise Unavailable(f"Claude Code could not be given its {kind}: "
                              f"{error.strerror or error}",
                              reason="not_started") from error
        return path


def clear_run_files(folder: str) -> int:
    """Remove from folder the run files a killed process left behind.

    Only files whose names match RUN_FILES are removed, and no folder.
    Returns how many were removed; a missing folder has none."""
    removed = 0
    try:
        entries = list(os.scandir(folder))
    except FileNotFoundError:
        return 0
    for entry in entries:
        if RUN_FILES.fullmatch(entry.name) and \
                not entry.is_dir(follow_symlinks=False):
            try:
                os.unlink(entry.path)
                removed += 1
            except FileNotFoundError:
                pass
    return removed


def read_as_command(text: str) -> bool:
    """Whether Claude Code would read text as a command.

    True when text begins with "/", with nothing before it, and the word
    right after it is a name: one that neither starts with punctuation nor
    is a path (code.claude.com/docs/en/errors, "Unknown command"). Runs
    showed a path, punctuation, and a line feed before the "/" each handed
    to the Model as written (recordings/message-slash-path.json,
    message-slash-punctuation.json and message-line-feed-slash.json)."""
    if not text.startswith("/"):
        return False
    word = re.match(r"\S*", text[1:]).group(0)
    return bool(word) and word[0] not in string.punctuation and \
        "/" not in word


def as_message(text: str) -> str:
    """Return the text to hand Claude Code for a message.

    Claude Code answers its own commands without the Model, even with
    --disable-slash-commands. So text it would read as a command gets
    COMMAND_MARK before it, and any other text is passed as written."""
    return COMMAND_MARK + text if read_as_command(text) else text


def listed(text: str, attachments: Sequence[Attached]) -> str:
    """Return a message's text with its files listed after it: the text,
    BEFORE_FILES, then one FILE_LINE for each file, in its order. A message
    of files alone, whose text is empty, is its lines alone, with nothing
    before them; a message with no file is its text as it is."""
    lines = "\n".join(
        FILE_LINE.format(path=file.path, name=quoted(file.name),
                         media_type=file.media_type, bytes=file.bytes)
        for file in attachments)
    if not lines:
        return text
    return f"{text}{BEFORE_FILES}{lines}" if text else lines


def followed(text: str, *told: str) -> str:
    """Return the text of a message, its files listed, with each thing that
    the agent is told by Theophilus after it, after a blank line; those that
    are empty are left out."""
    return "\n\n".join([text, *(each for each in told if each)])


def quoted(name: str) -> str:
    """Return a file's name as its line writes it: a JSON string, in double
    quotes, whose quote, backslash and every character str.isprintable
    refuses (a line break of any kind, a control, a format character) are
    written as JSON writes them in ASCII, such as \\n, \\" or \\u2028.

    So the name is one stretch of printable characters that starts no
    line, ends at its last quote whatever it holds, and passes for no
    other file's line; json.loads gives the name back."""
    return '"' + "".join(
        json.dumps(character)[1:-1]
        if character in '"\\' or not character.isprintable() else character
        for character in name) + '"'


def _measured(args):
    """Raise Unavailable when an argument, in UTF-8 bytes with its
    terminating null byte, is longer than ARGUMENT_LIMIT."""
    for number, arg in enumerate(args):
        size = len(arg.encode("utf-8")) + 1
        if size <= ARGUMENT_LIMIT:
            continue
        if arg.startswith(CONTEXT_FLAG):
            what = "the session context"
        else:
            what = f"the argument {arg.partition('=')[0][:40]!r}" \
                if arg.startswith("--") else \
                f"the value of {args[number - 1]!r}"
        raise Unavailable(
            f"{what} takes {size:,} bytes as an argument, and Linux takes "
            f"at most {ARGUMENT_LIMIT:,} bytes in one: nothing was started",
            reason="too_long")


def _events(lines, others):
    """Each event that the lines of Claude Code's output are, as they come.
    Any other line is added to others.

    Whatever is kept of an event is sent on: to the App, to the memory, and
    to Claude Code again. So each half of a surrogate pair in it, which JSON
    can escape and nothing can write as UTF-8, is made U+FFFD here, where
    every text of the stream is taken in. But the agent's text comes in
    pieces, and a character may come in two of them. So the half that ends a
    piece is held, and begins the piece after it; and where the text ends, or
    the output, with none after it, that half is a piece of its own."""
    half = ""
    for line in lines:
        try:
            event = json.loads(line)
        except ValueError:
            event = None
        if not isinstance(event, dict):
            others.append(line)
            continue
        inner = {} if event.get("parent_tool_use_id") else _carried(event)
        piece = _piece(inner)
        if piece is not None:
            # JSON reads the two halves of a character as that character.
            text = json.loads(json.dumps(half + piece["text"]))
            half = text[-1:] if FIRST_HALF.fullmatch(text[-1:]) else ""
            piece["text"] = text.removesuffix(half)
        elif half and inner.get("type") == "content_block_stop":
            yield _alone(half)
            half = ""
        yield _fit(event)
    if half:
        yield _alone(half)


def _fit(event):
    """event, with each half of a surrogate pair in it made U+FFFD."""
    return json.loads(HALF_PAIR.sub(
        "\ufffd", json.dumps(event, ensure_ascii=False)))


def _alone(half):
    """The event of a piece of the agent's text that is a half alone."""
    return _fit({"type": "stream_event", "event": {
        "type": "content_block_delta",
        "delta": {"type": "text_delta", "text": half}}})


def _carried(event):
    """The event of the API's that a stream event carries, or {} where what
    it carries is none."""
    carried = event.get("event")
    return carried if isinstance(carried, dict) else {}


def _piece(inner):
    """What an event of the API's that gives a piece of a text gives it by,
    with its text, or None for any other."""
    delta = inner.get("delta")
    return delta if inner.get("type") == "content_block_delta" and \
        isinstance(delta, dict) and delta.get("type") == "text_delta" and \
        isinstance(delta.get("text"), str) else None


def _usage_of(event, now):
    """The account's Usage of its week that an event carries: from a
    rate_limit_event that holds the week's window, with its share and its
    reset each a number within its bounds; now gives the moment the usage
    is of, which the reset is held to. None for any other event, and for any
    event of any shape it raises nothing."""
    if event.get("type") != RATE_LIMIT_EVENT:
        return None
    info = event.get("rate_limit_info")
    windows = info.get("unifiedWindows") if isinstance(info, dict) else None
    week = windows.get(WEEK) if isinstance(windows, dict) else None
    if not isinstance(week, dict):
        return None
    share, reset = week.get("utilization"), week.get("resetsAt")
    if not (_real(share) and SHARE_BOUNDS[0] <= share <= SHARE_BOUNDS[1]):
        return None
    read_at = now().astimezone(timezone.utc)
    moment = read_at.timestamp()
    last = moment + WEEK_SECONDS + CLOCK_SKEW_SECONDS
    if not (_real(reset) and moment < reset <= last):
        return None
    return Usage(WEEK_SECONDS, float(share),
                 datetime.fromtimestamp(reset, timezone.utc), read_at)


def _real(value):
    """Whether value is a number: an int or a float, and no bool. NaN and
    the infinities are numbers here, and no bound holds them."""
    return isinstance(value, (int, float)) and not isinstance(value, bool)


class _Left:
    """What a message leaves where its run is ended: the text that was
    streamed, what of it Claude Code's own conversation may lack, and the
    calls that were cut off. ending says whether the run is being ended.

    Claude Code saves a text in its conversation as the message that holds it
    ends, and not as the text does; and, where it was sent SIGINT, what it was
    writing too, before it gives its result. So after a result nothing is
    missing there, and with none, whatever it was sent, the text of a message
    that had not ended may be (recordings/message-ended-*.json, Claude Code
    2.1.357).

    A call was cut where the end had begun before its result came: with no
    result, or with an error, which Claude Code then gives for it whatever
    became of it. One that waited for a permission is no different in the
    stream."""

    def __init__(self, ending):
        self._ending = ending
        self._said = io.StringIO()
        # Where in it the last message that ended did.
        self._saved = 0
        # Each call made whose result has not come, by its ID.
        self._open = {}

    def said(self, piece):
        self._said.write(piece)

    def message_ended(self):
        self._saved = self._said.tell()

    def called(self, ident, tool, given):
        self._open[ident] = CutCall(tool or "", _known_by(given))

    def returned(self, ident, error):
        if not (error and self._ending()):
            self._open.pop(ident, None)

    @property
    def text(self):
        return self._said.getvalue()

    @property
    def cut(self):
        return tuple(self._open.values())

    def ending(self, cause, saved, started):
        """The Ending of a run that cause ended, where saved is whether it
        gave a result, and started whether it had started."""
        missing = "" if saved else self.text[self._saved:]
        return Ending(cause, missing.removeprefix(BETWEEN_BLOCKS), self.cut,
                      started)


def _known_by(given):
    """What the agent knows a call by, of its input (KNOWN_BY), or None."""
    fields = given if isinstance(given, dict) else {}
    return next((value for value in map(fields.get, KNOWN_BY)
                 if isinstance(value, str) and value.strip()), None)


class _Stream:
    """Hands a run's stream events to the callbacks.

    on_text gets each text delta of the main conversation, with
    BETWEEN_BLOCKS before each text block after the first; and left, which
    is a _Left, the same, each message's end, and each call and result, the
    subagents' too. A run's start is
    the first system/init event of its main conversation: Claude Code
    prints another each time background work sets the agent to work again,
    which starts nothing. From the start, on_tools gets the run's tool
    list, and on_servers the MCP servers it names, each with where it came
    from, by given, which says so of each of the run's --mcp-config servers.
    on_activity gets what the main conversation does: the run's start, each
    prompt sent to the Model (once per message_delta), each tool call (once
    per ID), and each result; and each call and result of a subagent, which is
    all that is read of one here. No text block, thinking or tool result's
    content is read for it. Given clock, a start that comes more than
    SLOW_START_S seconds after the program's is reported to on_activity, with
    its servers' states. subagents is given every event, before anything else
    is. What on_activity and on_servers raise is dropped."""

    def __init__(self, on_text, left, on_tools=None, on_activity=None,
                 on_servers=None, given=None, clock=None,
                 subagents=None):
        self.on_text = on_text
        self.left = left
        self.on_tools = on_tools
        self.on_activity = on_activity
        self.on_servers = on_servers
        self.given = given or {}
        self.clock = clock
        self.subagents = subagents
        self.began = None
        self.started = False
        self.streamed = False
        self.fresh = True
        self.resumed = True
        # The tool of each call made, by its ID.
        self.called = {}

    def run_began(self, anew=False):
        """Note that a run of Claude Code starts, and when; and report, where
        it is anew, that the conversation was not found and is begun by it."""
        if anew:
            self.resumed = False
            self._tell(Activity("conversation_started"))
        self.began = self.clock() if self.clock is not None else None
        self.started = False

    def skipped(self, name, reason=NAMED_LIKE_A_CONNECTOR):
        """Report a server of the MCP server list left out of the run for
        its name, with name_problem's reason."""
        self._tell(Activity("server_skipped", facts={
            "server": name, "reason": reason}))

    def ended(self, outcome, error, ending=None):
        """Report the run's end: how it ended, by its result, exit code
        and the kind of its failure, or by the Ending of its message, where
        that was ended; what ended it, where it was ended, the limit that
        was reached and how many calls were cut; or why something of it may
        be at work still, as its "reason"; what it took, over every turn's
        result; and its subagents, once they are told of its end."""
        if self.on_activity is None:
            return
        results = outcome.results()
        result = outcome.result() or {}
        states = self.subagents.states if self.subagents else []
        ended = outcome.ended()
        self._tell(Activity("run_ended", facts={
            "outcome": type(error).__name__ if error is not None else
            "ok" if ending is None else
            ENDED_BEFORE_START if ending.called_off else ENDED,
            "subtype": _text_of(result.get("subtype")),
            "turns": _total(results, "num_turns"),
            "terminal_reason": _text_of(result.get("terminal_reason")),
            "api_error_status": _number(result.get("api_error_status")),
            "denials": _denials(results),
            "exit_code": outcome.code,
            "reason": outcome.left,
            **({} if ended is None else {
                "cause": ended.cause,
                "timed_out_after": _whole(ended.after(TIMED_OUT)),
                "silent_after": _whole(ended.after(SILENT)),
                "cut": len(self.left.cut) or None}),
            "duration_ms": _total(results, "duration_ms"),
            "subagents": len(states) or None,
            "subagents_failed": states.count(FAILED) or None,
            "unfinished": True if outcome.work_stopped() or
            STOPPED in states else None,
            **_used(results)}))

    def __call__(self, event):
        if self.subagents is not None:
            self.subagents(event)
        if event.get("parent_tool_use_id"):
            if event.get("type") in ("assistant", "user"):
                self._activity(event)
            return
        if event.get("type") == "system" and event.get("subtype") == "init":
            if not self.started:
                self.started = True
                self._start(event)
            return
        self._activity(event)
        if event.get("type") != "stream_event":
            return
        inner = _carried(event)
        if inner.get("type") == "message_stop":
            self.left.message_ended()
            return
        if inner.get("type") == "content_block_start":
            self.fresh = True
            return
        piece = _piece(inner)
        if piece is None or not piece["text"]:
            return
        if self.fresh and self.streamed:
            self._say(BETWEEN_BLOCKS)
        self.fresh, self.streamed = False, True
        self._say(piece["text"])

    def _say(self, piece):
        """Hand on one piece of the reply's text."""
        self.left.said(piece)
        if self.on_text is not None:
            self.on_text(piece)

    def _start(self, init):
        """Hand on what a run's start tells: its tools, its servers, how
        long it took when that is long, and that it started."""
        tools, servers = init.get("tools"), init.get("mcp_servers")
        if self.on_tools is not None and isinstance(tools, list):
            self.on_tools(tuple(tool for tool in tools
                                if isinstance(tool, str)))
        if self.on_servers is not None:
            self._servers(servers)
        if self.began is not None:
            self._slow(init)
        self._tell(Activity("run_started", facts={
            "model": _text_of(init.get("model")),
            "resumed": self.resumed,
            "tools": len(tools) if isinstance(tools, list) else None,
            "servers": _named_states(servers),
            "version": _text_of(init.get("claude_code_version"))}))

    def _slow(self, init):
        """Report how long the run's system/init event took, when that is
        more than SLOW_START_S, with each server's name and state."""
        try:
            took = self.clock() - self.began
            if took <= SLOW_START_S:
                return
            self._tell(Activity("slow_to_start", facts={
                "waited_ms": round(took * 1000),
                "servers": _named_states(init.get("mcp_servers"))}))
        except Exception:
            pass

    def _servers(self, named):
        """Hand on_servers each server with a name that a system/init event
        named, in Claude Code's order; none when it named none or gave no
        list."""
        try:
            servers = tuple(
                {"name": server["name"],
                 "status": _text_of(server.get("status")),
                 "source": _text_of(server.get("source")),
                 "from": _came_from(server["name"],
                                    _text_of(server.get("source")),
                                    self.given)}
                for server in (named if isinstance(named, list) else [])
                if isinstance(server, dict) and
                name_problem(server.get("name")) != NO_NAME)
            self.on_servers(servers)
        except Exception:
            # What the App is told never stops a run.
            pass

    def _activity(self, event):
        """Report to on_activity one event of the main conversation, or one
        message of a subagent's; and to left each call and result."""
        try:
            kind = event.get("type")
            subagent = _subagent_of(event)
            if kind == "stream_event":
                inner = _carried(event)
                if inner.get("type") == "message_delta":
                    usage = inner.get("usage") \
                        if isinstance(inner.get("usage"), dict) else {}
                    delta = inner.get("delta") \
                        if isinstance(inner.get("delta"), dict) else {}
                    self._tell(Activity("model_call", facts={
                        **_usage(usage),
                        "stop_reason": _text_of(delta.get("stop_reason"))}))
            elif kind == "assistant":
                for block in (event.get("message") or {}).get("content") \
                        or []:
                    if not isinstance(block, dict) or \
                            block.get("type") != "tool_use":
                        continue
                    ident = block.get("id")
                    if not isinstance(ident, str) or ident in self.called:
                        continue
                    name = block.get("name")
                    self.called[ident] = name if isinstance(name, str) \
                        else None
                    given = block.get("input")
                    self.left.called(ident, self.called[ident], given)
                    self._tell(Activity(
                        "tool_called", tool=self.called[ident], call=ident,
                        input=given if isinstance(given, dict) else None,
                        subagent=subagent))
            elif kind == "user":
                meta = event.get("tool_result_meta")
                for block in (event.get("message") or {}).get("content") \
                        or []:
                    if not isinstance(block, dict) or \
                            block.get("type") != "tool_result":
                        continue
                    ident = _text_of(block.get("tool_use_id"))
                    error = block.get("is_error") is True
                    self.left.returned(ident, error)
                    self._tell(Activity(
                        "tool_returned",
                        tool=self.called.get(ident), call=ident,
                        error=error,
                        source=_source(meta, ident), subagent=subagent))
        except Exception:
            pass

    def _tell(self, activity):
        if self.on_activity is None:
            return
        try:
            self.on_activity(activity)
        except Exception:
            # A log never stops a run.
            pass


class _Subagents:
    """The subagents of one message's run, read from its task events.

    tell is given the session and the subagents, all of them in the order
    they started, each time anything of them changes, and what it raises is
    dropped. now gives the time one starts and ends at: Claude Code
    documents no start of its own. Only a task that is a subagent is one
    (SUBAGENT_TASK), and any other task's events change nothing. No event of
    any shape raises."""

    def __init__(self, session, tell, now):
        self.session = session
        self.tell = tell
        self.now = now
        # Each subagent, by its ID.
        self.held = {}

    @property
    def states(self):
        """The state of each the run has started."""
        return [each.state for each in self.held.values()]

    def __call__(self, event):
        if event.get("type") != "system":
            return
        kind, ident = event.get("subtype"), event.get("task_id")
        if not isinstance(ident, str) or not ident:
            return
        if kind == TASK_STARTED:
            self._started(ident, event)
        elif ident in self.held:
            if kind == TASK_PROGRESS:
                self._progress(self.held[ident], event)
            elif kind == TASK_UPDATED:
                patch = event.get("patch")
                self._ended(self.held[ident], patch.get("status")
                            if isinstance(patch, dict) else None)
            elif kind == TASK_NOTIFICATION:
                self._ended(self.held[ident], event.get("status"))

    def run_ended(self):
        """Stop whatever still works: the run has ended, and Claude Code
        tells no end of a subagent that its own end cut off
        (recordings/message-subagent-cut.json)."""
        working = [each for each in self.held.values()
                   if each.state == WORKING]
        if working:
            at = self.now()
            self._hold(*(replace(each, state=STOPPED, ended_at=at)
                         for each in working))

    def _started(self, ident, event):
        if event.get("task_type") != SUBAGENT_TASK or \
                event.get("ambient") is True:
            return
        parent = event.get("parent_task_id")
        self._hold(Subagent(
            ident, _text_of(event.get("description")) or "", None, WORKING,
            self.now(),
            # "Treat an ID you don't recognize as no parent"
            # (SDKTaskStartedMessage).
            parent=parent if isinstance(parent, str) and
            parent in self.held else None))

    def _progress(self, subagent, event):
        # A call Claude Code has no words for, ToolSearch's among them, is
        # told as the subagent's title again, which says no step.
        step = event.get("description")
        if subagent.state == WORKING and isinstance(step, str) and step and \
                step not in (subagent.title, subagent.step):
            self._hold(replace(subagent, step=step))

    def _ended(self, subagent, status):
        # Both task_updated and task_notification tell one end: the first
        # stands.
        state = ENDS.get(status) if isinstance(status, str) else None
        if state is not None and subagent.state == WORKING:
            self._hold(replace(subagent, state=state, ended_at=self.now()))

    def _hold(self, *changed):
        """Keep each subagent changed, and tell of them all."""
        self.held.update({each.id: each for each in changed})
        if self.tell is None:
            return
        try:
            self.tell(self.session, tuple(self.held.values()))
        except Exception:
            # What the App is told never stops a run.
            pass


def _text_of(value):
    return value if isinstance(value, str) else None


def _subagent_of(event):
    """The ID of the subagent a message is of, or None for the agent's own.

    A subagent's message names the call that started it, as its
    parent_tool_use_id, and the subagent, as its agent_id, which equals the
    task_id of its task events (code.claude.com/docs/en/agent-sdk/typescript,
    SDKAssistantMessage). Claude Code before 2.1.292 gives no agent_id: the
    call then stands for the subagent. Where neither is text the ID is
    empty, so that nothing a subagent does is taken for the agent's."""
    parent = event.get("parent_tool_use_id")
    if not parent:
        return None
    return _text_of(event.get("agent_id")) or _text_of(parent) or ""


def _named_states(servers):
    """Each server an init event names, as name:status, joined by commas;
    None when it names none."""
    named = [f"{server.get('name')}:{server.get('status')}"
             for server in (servers if isinstance(servers, list) else [])
             if isinstance(server, dict)]
    return ",".join(named) or None


def _came_from(name, source, given):
    """Return where a server a run named came from (see FROM_TOOL_SERVER).

    source is the source Claude Code gave it, and given where each of the
    run's --mcp-config servers came from, by its name. The name alone decides
    only when Claude Code gave no source."""
    if source == CLAUDE_AI:
        return FROM_ACCOUNT
    if source not in (DYNAMIC, None) or name not in given:
        return FROM_OTHER
    return given[name]


def _number(value):
    return value if isinstance(value, int) and \
        not isinstance(value, bool) else None


def _whole(seconds):
    return None if seconds is None else int(seconds)


def _usage(usage):
    """The token counts of a usage, by the log's names."""
    return {"input_tokens": _number(usage.get("input_tokens")),
            "output_tokens": _number(usage.get("output_tokens")),
            "cache_read_tokens": _number(
                usage.get("cache_read_input_tokens")),
            "cache_write_tokens": _number(
                usage.get("cache_creation_input_tokens"))}


def _total(counted, name):
    """The sum of the number name over what counted holds, a run's results
    among them, each of which counts only what came since the one before it;
    None when none gives one."""
    numbers = [number for number in (_number(each.get(name))
                                     for each in counted)
               if number is not None]
    return sum(numbers) if numbers else None


def _used(results):
    """The token counts of a run, over its results: all that it used, by the
    names of TOTALS, or what the agent itself used, by the names of _usage,
    unless every result holds USED_SINCE and a model in it gives a
    number."""
    since = [result.get(USED_SINCE) for result in results]
    if all(isinstance(each, dict) for each in since):
        models = [model for each in since for model in each.values()
                  if isinstance(model, dict)]
        used = {name: _total(models, key) for name, key in TOTALS.items()}
        if any(count is not None for count in used.values()):
            return used
    counted = [_usage(result["usage"]) for result in results
               if isinstance(result.get("usage"), dict)] or [_usage({})]
    return {name: _total(counted, name) for name in counted[0]}


def _denials(results):
    """How many calls a run's results say were denied permission, each once
    by its ID; None when none gives a list."""
    lists = [result["permission_denials"] for result in results
             if isinstance(result.get("permission_denials"), list)]
    if not lists:
        return None
    return len({str(denial.get("tool_use_id")) for denials in lists
                for denial in denials if isinstance(denial, dict)})


def _source(meta, ident):
    """The source of a tool result's permission decision, from the stream's
    tool_result_meta. The documentation does not list that member, so it
    is read only when present, and only as a word."""
    if not isinstance(meta, list):
        return None
    for item in meta:
        if isinstance(item, dict) and item.get("id") == ident:
            decision = item.get("permission_decision")
            if isinstance(decision, dict):
                return _text_of(decision.get("source"))
    return None


# The events of the stream that are read once a run has ended: how many
# tokens its last Model call took, and by which model.
CALL_EVENTS = ("message_start", "message_delta")


def _read_later(event, kept):
    """Whether an event is read once its run has ended, by _Outcome, and so
    is kept until then; kept is those kept before it.

    That is the run's start, which is its first system/init event; each
    message of the agent's or of a subagent's; each result; and CALL_EVENTS.
    Every other is read as it comes and let go, the pieces of text and the
    tool results among them, which are most of what a long run gives."""
    kind = event.get("type")
    if kind == "stream_event":
        return _carried(event).get("type") in CALL_EVENTS
    if kind == "system":
        return event.get("subtype") == "init" and \
            not any(each.get("type") == "system" for each in kept)
    return kind in ("assistant", "result")


@dataclass
class _Outcome:
    """One run's record: its events, those that _read_later has kept, the
    output lines that were not events, its exit code and its standard error.
    Where something of it may be at work still, left is the runner's word for
    why, and its exit code None. end is how it was ended, or None for one
    that nothing ended; whether that is how it ended is what ended() says. A
    run that was ended before it could start has nothing but its end."""
    events: list[dict]
    others: list[str]
    code: int | None
    errors: str
    left: str | None
    end: _End | None

    @property
    def started(self):
        """Whether the run started, which is whether its stream began, by its
        system/init event. One that was ended before it had may have had a
        process, and the agent had begun nothing by it."""
        return self.first("system", "init") is not None

    def first(self, kind, subtype=None):
        for event in self.events:
            if event.get("type") == kind and \
                    (subtype is None or event.get("subtype") == subtype):
                return event
        return None

    def results(self):
        """The run's results. A run gives one for its message, and another
        each time background work that ends sets the agent to work again."""
        return [event for event in self.events
                if event.get("type") == "result"]

    def result(self):
        """The result that tells how the run ended, or None: its last. But
        one that was aborted tells nothing of a run that had given a whole
        one: the last before it that was not aborted does."""
        results = self.results()
        if any(map(_succeeded, results)):
            results = [each for each in results if not _aborted(each)]
        return results[-1] if results else None

    def usage(self):
        """The usage its result gives, or None."""
        return (self.result() or {}).get("usage")

    def ended(self):
        """How the run was ended, where that is how it ended, or None.

        It is where the run gave no result, or one that was aborted. A run
        that gave a whole result is whole, and one that gave any other error
        failed by itself, whatever was to end it."""
        result = self.result()
        return self.end if result is None or _aborted(result) else None

    def work_stopped(self):
        """Whether Claude Code stopped background work of the run's, and
        ended the run all the same (WORK_STOPPED)."""
        return any(line.startswith(WORK_STOPPED)
                   for line in self.errors.splitlines())

    def main(self, kind):
        return [event for event in self.events if event.get("type") == kind
                and not event.get("parent_tool_use_id")]

    def subagent_model(self):
        """The model of the last subagent the run started, or None.

        It is the model named by the first of that subagent's assistant
        messages that names one: those whose parent_tool_use_id is the call
        that started it (code.claude.com/docs/en/headless, "Follow subagent
        messages"), and whose message, a BetaMessage, names its model."""
        first = {}
        for event in self.events:
            parent = event.get("parent_tool_use_id")
            if event.get("type") != "assistant" or \
                    not isinstance(parent, str) or not parent or \
                    parent in first:
                continue
            model = (event.get("message") or {}).get("model")
            if isinstance(model, str) and model and model != SYNTHETIC:
                first[parent] = model
        return list(first.values())[-1] if first else None

    def no_conversation(self):
        """Whether --resume named no saved conversation."""
        result = self.result() or {}
        if result.get("startup_failure_reason") == RESUME_NOT_FOUND:
            return True
        if result and not result.get("is_error"):
            return False
        said = [self.errors, *self.others, *(result.get("errors") or [])]
        return any(NO_CONVERSATION in text for text in said
                   if isinstance(text, str))

    def checked(self, model=None):
        """Return the run's result, or raise Unavailable or CallFailed, a
        TimedOut when the run was ended at its limit.

        Once something was to end the run, neither its exit code nor what of
        it may be at work still says anything of its result.

        Raises ModelUnavailable when the API refused the run's model. It
        names model, the name the run was given, or the model the run's
        system/init event names when it was given none or RUNTIME_DEFAULT.
        """
        result, ended = self.result(), self.ended()
        if ended is not None:
            raise TimedOut(f"Claude Code was stopped after "
                           f"{ended.seconds:g} seconds", self.usage(),
                           exit_code=self.code,
                           timed_out_after=ended.seconds)
        if self.left is not None and self.end is None:
            raise CallFailed("Claude Code's run may not have ended",
                             self.usage(), reason=self.left)
        if result is None:
            if not self.started:
                raise Unavailable(f"Claude Code ended with exit code "
                                  f"{self.code} before it started: "
                                  f"{_last_line(self.errors, *self.others)}",
                                  reason="ended_before_start",
                                  exit_code=self.code)
            raise CallFailed(f"Claude Code ended with exit code {self.code} "
                             f"and no result", reason="no_result",
                             exit_code=self.code)
        refused = [event["error"] for event in self.main("assistant")
                   if event.get("error") in REFUSED]
        status = result.get("api_error_status")
        if result.get("startup_failure_reason"):
            raise Unavailable(f"Claude Code refused to start: "
                              f"{result['startup_failure_reason']}",
                              reason="refused_to_start", exit_code=self.code)
        if MODEL_REFUSED in refused:
            init = self.first("system", "init") or {}
            named = init.get("model") if model in (None, RUNTIME_DEFAULT) \
                else model
            raise ModelUnavailable(
                named if isinstance(named, str) and named else None,
                exit_code=self.code)
        if refused or status in REFUSED_STATUSES:
            raise Unavailable(f"the call was refused: "
                              f"{refused[-1] if refused else status}",
                              reason="refused", exit_code=self.code)
        if self.answered_itself(result):
            raise Unavailable("Claude Code answered the message itself, and "
                              "the Model was not called",
                              reason="answered_itself", exit_code=self.code)
        if not _succeeded(result) or \
                (self.code != 0 and self.end is None):
            raise CallFailed(_failure(result, self), result.get("usage"),
                             reason="failed", exit_code=self.code)
        return result

    def answered_itself(self, result):
        """Whether Claude Code answered on its own account, without the
        Model.

        That is a result with no turn that is no error (num_turns, in
        SDKResultMessage), or an assistant message carrying
        local_command_outcome. The documentation does not list that member;
        recordings/message-slash-command.json (Claude Code 2.1.341) shows it
        beside a synthetic message."""
        return (result.get("num_turns") == 0 and
                not result.get("is_error")) or \
            any("local_command_outcome" in event
                for event in self.main("assistant"))

    def text(self):
        """The agent's text: every text block of the main conversation's
        assistant messages, but those Claude Code makes up itself, whose
        model is SYNTHETIC."""
        blocks = [block.get("text") for event in self.main("assistant")
                  if (event.get("message") or {}).get("model") != SYNTHETIC
                  for block in (event.get("message") or {}).get("content")
                  or [] if isinstance(block, dict)
                  and block.get("type") == "text" and block.get("text")]
        return BETWEEN_BLOCKS.join(blocks)

    def context(self, result):
        """Return the conversation's tokens after the reply, and the
        context window's size.

        The tokens are those of the run's last Model call in the main
        conversation: its input, cached or not, and its output, as its
        message_delta reports them, or its assistant message when no delta
        came. The result's usage is no measure of them, since it adds up
        every call of the run. The window is the result's
        modelUsage.<model>.contextWindow, for the model of that last call,
        or of the run when the call named none."""
        usage, model = None, None
        for event in self.main("assistant"):
            usage = (event.get("message") or {}).get("usage") or usage
        for event in self.main("stream_event"):
            inner = _carried(event)
            if inner.get("type") == "message_start":
                model = (inner.get("message") or {}).get("model") or model
            elif inner.get("type") == "message_delta" and inner.get("usage"):
                usage = inner["usage"]
        held = None
        if usage:
            counts = [usage.get(key) or 0 for key in (
                "input_tokens", "cache_creation_input_tokens",
                "cache_read_input_tokens", "output_tokens")]
            if all(isinstance(count, int) for count in counts):
                held = sum(counts)
        models = result.get("modelUsage") or {}
        init = self.first("system", "init") or {}
        window = (models.get(model) or models.get(init.get("model")) or
                  {}).get("contextWindow")
        return held, window if isinstance(window, int) else None


def _succeeded(result):
    """Whether a result is of a whole reply, or a whole answer."""
    return not result.get("is_error") and result.get("subtype") == "success"


def _aborted(result):
    """Whether a result says that Claude Code was told to end before it had
    finished."""
    return result.get("subtype") == EXECUTION_ERROR and \
        (_text_of(result.get("terminal_reason")) or "").startswith(ABORTED)


def _failure(result, outcome):
    said = [f"Claude Code's call failed: {result.get('subtype')}"]
    for key in ("terminal_reason", "api_error_status"):
        if result.get(key) is not None:
            said.append(f"{key} {result[key]}")
    errors = [event["error"] for event in outcome.main("assistant")
              if event.get("error")]
    if errors:
        said.append(f"error {errors[-1]}")
    if outcome.code != 0:
        said.append(f"exit code {outcome.code}")
    for text in result.get("errors") or []:
        said.append(str(text)[:200])
    return ", ".join(said)


def _last_line(*texts):
    lines = [line.strip() for text in texts for line in text.splitlines()
             if line.strip()]
    return lines[-1][:200] if lines else "no output"
