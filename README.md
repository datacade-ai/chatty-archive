# Datacade · Chatty

Chatty was the AI engine behind Datacade's customer support platform. It handled incoming conversations, called tools and prepared summaries and follow-ups.

## Follow a conversation

- The [main agent](src/agent/base/impl/main_agent_impl.py) coordinates a response to an incoming message.
- The [tool agent](src/agent/base/impl/tool_agent_impl.py) prepares tool calls and collects results.
- The [summarizer](src/agent/summarize.py) condenses the conversation, and the [follow-up agent](src/agent/follow_up_agent.py) handles subsequent contact.

## Related code

[Support workspace](https://github.com/datacade-ai/chatagent-frontend-archive)

## About this archive

This is a source archive of a retired Datacade service. It contains selected application code for review. Configuration, supporting files and integrations have been omitted or redacted, so the archive cannot run on its own.

The export preserves the dates and merge structure of the original main branch. It uses contributor aliases and replaces commit messages with file summaries. Some commits have empty diffs because the files they changed were excluded. Commit IDs have changed.
