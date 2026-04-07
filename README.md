# CTO Agent

A Claude Code skill for OneAdvanced CTOs and senior leaders. Connects to the CTO Jira board, hoovers up ticket commentary, and generates polished weekly progress narratives ready to share with the exec team.

---

## What it does

- **Weekly exec update** — pulls all tickets from the CTO board plus the AE board (Agentic SDLC stream), reads recent comments, and synthesises a structured narrative grouped by status
- **Board overview** — query open tickets, filter by status or assignee
- **Ticket detail** — look up a specific ticket and its comment history
- **Comment logging** — add progress notes to tickets with author attribution
- **Status transitions** — move tickets through the board (To Do → In Progress → Done)
- **Ticket creation** — create new CTO board tickets
- **Stale detection** — automatically flags tickets with no activity in 14+ days
- **Memory** — remembers your credentials and active focus areas across sessions, never asks twice

The weekly report always includes the **AE board (Agentic SDLC)** automatically — no extra steps needed.

---

## Installation

This is a [Claude Code](https://claude.ai/claude-code) skill. Install it into your local Claude skills directory:

```bash
git clone https://github.com/baverstockUX/cto-agent.git ~/.claude/skills/cto-agent
```

Then add the trigger to your `~/.claude/CLAUDE.md`:

```markdown
# cto-agent
- **cto-agent** (`~/.claude/skills/cto-agent/SKILL.md`) - CTO board assistant. Trigger: `/cto`
When the user types `/cto`, invoke the Skill tool with `skill: "cto-agent"` before doing anything else.
```

---

## Usage

Type `/cto` in Claude Code to start a session.

**On first run**, you'll be asked for:
- Your name and role
- Your Jira email address
- Your Jira API token (generate one at [id.atlassian.com/manage-profile/security/api-tokens](https://id.atlassian.com/manage-profile/security/api-tokens))

These are stored locally in `~/.claude/projects/memory/cto-agent/{firstname}.md` and reused automatically in every future session.

### Common commands

| What you say | What happens |
|---|---|
| `weekly update` | Pulls both boards, generates exec-ready narrative |
| `what's on the board?` | Lists all open CTO tickets |
| `what's happened on CTO-12?` | Ticket detail with full comment history |
| `add a note to CTO-12` | Logs a comment with your name and today's date |
| `move CTO-12 to done` | Transitions the ticket |
| `create a ticket for X` | Creates a new CTO board task |

### Weekly report format

```
Weekly Progress Update — w/e [Date]
OneAdvanced CTO Board

## Summary
[2–3 sentence overview]

## CTO Board — Progress This Week
### Completed
### In Progress
### Not Started / On Hold

## Agentic SDLC Stream (AE Board)
### Completed
### In Progress
### Notable

## Blockers & Decisions Needed
## Looking Ahead
```

---

## Boards

| Board | Project Key | URL |
|---|---|---|
| CTO Board | `CTO` | [advancedcsg.atlassian.net/jira/core/projects/CTO/board](https://advancedcsg.atlassian.net/jira/core/projects/CTO/board) |
| AE Board (Agentic SDLC) | `AE` | [advancedcsg.atlassian.net/jira/software/projects/AE/boards](https://advancedcsg.atlassian.net/jira/software/projects/AE/boards) |

---

## File structure

```
cto-agent/
├── SKILL.md                    # Claude Code skill definition
├── scripts/
│   └── jira_ops.py             # Jira API wrapper (query, comment, create, weekly-report)
└── references/
    └── memory-template.md      # Per-user memory file template
```

---

## Requirements

- [Claude Code](https://claude.ai/claude-code)
- Python 3 (stdlib only — no external dependencies)
- A Jira API token for `advancedcsg.atlassian.net`
