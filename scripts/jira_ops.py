#!/usr/bin/env python3
"""
CTO Agent — Jira operations helper
Usage: JIRA_EMAIL=... JIRA_API_TOKEN=... python3 jira_ops.py <command> [options]

Commands:
  query          [--project KEY] [--assignee NAME] [--status STATUS] [--key TICKET]
  comments       --key TICKET [--days N]
  weekly-report  [--days N]
  comment        --key TICKET --text "update text" [--author "Name"]
  create         --summary TEXT [--description TEXT] [--project KEY]
  transitions    --key TICKET
  transition     --key TICKET --transition-id ID
"""

import os, sys, json, base64, urllib.request, urllib.parse, urllib.error
from datetime import date, datetime, timedelta, timezone

BASE    = "https://advancedcsg.atlassian.net/rest/api/3"
EMAIL   = os.environ.get("JIRA_EMAIL", "")
TOKEN   = os.environ.get("JIRA_API_TOKEN", "")
AUTH    = "Basic " + base64.b64encode(f"{EMAIL}:{TOKEN}".encode()).decode()
HEADERS = {"Authorization": AUTH, "Content-Type": "application/json", "Accept": "application/json"}

CTO_PROJECT = "CTO"
AE_PROJECT  = "AE"


def _request(method, path, body=None):
    url  = f"{BASE}/{path}"
    data = json.dumps(body).encode() if body else None
    req  = urllib.request.Request(url, data=data, method=method, headers=HEADERS)
    try:
        with urllib.request.urlopen(req) as r:
            raw = r.read()
            return json.loads(raw) if raw else {}
    except urllib.error.HTTPError as e:
        err = e.read().decode()
        print(f"ERROR {e.code}: {err}", file=sys.stderr)
        sys.exit(1)


def _adf(text):
    return {
        "type": "doc", "version": 1,
        "content": [{"type": "paragraph", "content": [{"type": "text", "text": text}]}]
    }


def _extract_text(adf_node):
    """Recursively extract plain text from an ADF node."""
    if not adf_node:
        return ""
    texts = []
    if isinstance(adf_node, dict):
        if adf_node.get("type") == "text":
            texts.append(adf_node.get("text", ""))
        for child in adf_node.get("content", []):
            texts.append(_extract_text(child))
    elif isinstance(adf_node, list):
        for item in adf_node:
            texts.append(_extract_text(item))
    return " ".join(t for t in texts if t).strip()


def _fetch_tickets(project, extra_jql=""):
    base_jql = f"project = {project}"
    if extra_jql:
        base_jql += f" AND {extra_jql}"
    jql    = urllib.parse.quote(base_jql + " ORDER BY updated DESC")
    fields = "summary,status,assignee,priority,description"
    url    = f"search/jql?jql={jql}&maxResults=200&fields={fields}"
    d      = _request("GET", url)
    return d.get("issues", [])


def _fetch_recent_comments(key, cutoff):
    result       = _request("GET", f"issue/{key}/comment?maxResults=100&orderBy=created")
    all_comments = result.get("comments", [])
    recent       = []
    for c in all_comments:
        created_str = c.get("created", "")
        try:
            created_dt = datetime.fromisoformat(created_str.replace("Z", "+00:00"))
        except Exception:
            created_dt = datetime.min.replace(tzinfo=timezone.utc)
        if created_dt >= cutoff:
            recent.append({
                "author": c.get("author", {}).get("displayName", "?"),
                "date":   created_str[:10],
                "text":   _extract_text(c.get("body"))
            })
    return recent, len(all_comments)


# ── Query ──────────────────────────────────────────────────────────────────────

def cmd_query(args):
    project = args[args.index("--project") + 1] if "--project" in args else CTO_PROJECT
    parts   = [f"project = {project}"]

    if "--assignee" in args:
        name = args[args.index("--assignee") + 1]
        parts.append(f'assignee = "{name}"')
    if "--status" in args:
        status = args[args.index("--status") + 1]
        if status == "open":
            parts.append('statusCategory != Done')
        else:
            parts.append(f'status = "{status}"')
    if "--key" in args:
        key   = args[args.index("--key") + 1]
        parts = [f"key = {key}"]

    jql    = urllib.parse.quote(" AND ".join(parts) + " ORDER BY updated DESC")
    fields = "summary,status,assignee,priority,description,comment"
    url    = f"search/jql?jql={jql}&maxResults=100&fields={fields}"
    d      = _request("GET", url)
    issues = d.get("issues", [])

    if not issues:
        print("No issues found.")
        return

    for i in issues:
        f      = i["fields"]
        status = f["status"]["name"]
        who    = (f.get("assignee") or {}).get("displayName", "Unassigned")
        print(f"{i['key']:10}  [{status:15}]  {f['summary'][:65]:65}  ({who})")

        if "--key" in args:
            desc = _extract_text(f.get("description"))
            if desc:
                print(f"  Description: {desc[:400]}")
            comments = f.get("comment", {}).get("comments", [])
            for c in comments[-10:]:
                author  = c.get("author", {}).get("displayName", "?")
                created = c.get("created", "")[:10]
                text    = _extract_text(c.get("body"))
                print(f"  [{created}] {author}: {text[:300]}")


# ── Comments ───────────────────────────────────────────────────────────────────

def cmd_comments(args):
    key    = args[args.index("--key") + 1]
    days   = int(args[args.index("--days") + 1]) if "--days" in args else 9999
    cutoff = datetime.now(timezone.utc) - timedelta(days=days)
    recent, _ = _fetch_recent_comments(key, cutoff)
    print(json.dumps(recent, indent=2))


# ── Weekly Report ──────────────────────────────────────────────────────────────

def cmd_weekly_report(args):
    days   = int(args[args.index("--days") + 1]) if "--days" in args else 7
    cutoff = datetime.now(timezone.utc) - timedelta(days=days)

    report = {
        "report_date":  str(date.today()),
        "days_window":  days,
        "cto_tickets":  [],
        "ae_tickets":   []
    }

    # Fetch CTO board tickets
    for i in _fetch_tickets(CTO_PROJECT):
        f      = i["fields"]
        recent, total = _fetch_recent_comments(i["key"], cutoff)
        report["cto_tickets"].append({
            "key":             i["key"],
            "summary":         f["summary"],
            "status":          f["status"]["name"],
            "assignee":        (f.get("assignee") or {}).get("displayName", "Unassigned"),
            "recent_comments": recent,
            "total_comments":  total
        })

    # Fetch AE board tickets (Agentic SDLC stream)
    for i in _fetch_tickets(AE_PROJECT):
        f      = i["fields"]
        recent, total = _fetch_recent_comments(i["key"], cutoff)
        report["ae_tickets"].append({
            "key":             i["key"],
            "summary":         f["summary"],
            "status":          f["status"]["name"],
            "assignee":        (f.get("assignee") or {}).get("displayName", "Unassigned"),
            "recent_comments": recent,
            "total_comments":  total
        })

    print(json.dumps(report, indent=2))


# ── Comment ────────────────────────────────────────────────────────────────────

def cmd_comment(args):
    key    = args[args.index("--key") + 1]
    text   = args[args.index("--text") + 1]
    author = args[args.index("--author") + 1] if "--author" in args else "CTO Agent"
    body   = {"body": _adf(f"[{author} — {date.today()}]\n\n{text}")}
    result = _request("POST", f"issue/{key}/comment", body)
    print(f"Comment added to {key}: {result.get('id')}")


# ── Create ─────────────────────────────────────────────────────────────────────

def cmd_create(args):
    project = args[args.index("--project") + 1] if "--project" in args else CTO_PROJECT
    summary = args[args.index("--summary") + 1]
    desc    = args[args.index("--description") + 1] if "--description" in args else ""

    fields = {
        "project":   {"key": project},
        "summary":   summary,
        "issuetype": {"name": "Task"},
    }
    if desc:
        fields["description"] = _adf(desc)

    result = _request("POST", "issue", {"fields": fields})
    key    = result.get("key", "?")
    print(f"Created: {key}  —  https://advancedcsg.atlassian.net/browse/{key}")


# ── Transitions ────────────────────────────────────────────────────────────────

def cmd_transitions(args):
    key    = args[args.index("--key") + 1]
    result = _request("GET", f"issue/{key}/transitions")
    for t in result.get("transitions", []):
        print(f"  {t['id']:>4}  {t['name']}")


def cmd_transition(args):
    key  = args[args.index("--key") + 1]
    t_id = args[args.index("--transition-id") + 1]
    _request("POST", f"issue/{key}/transitions", {"transition": {"id": t_id}})
    print(f"Transitioned {key} via transition {t_id}")


# ── Dispatch ───────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(0)

    cmd  = sys.argv[1]
    args = sys.argv[2:]

    if   cmd == "query":          cmd_query(args)
    elif cmd == "comments":       cmd_comments(args)
    elif cmd == "weekly-report":  cmd_weekly_report(args)
    elif cmd == "comment":        cmd_comment(args)
    elif cmd == "create":         cmd_create(args)
    elif cmd == "transitions":    cmd_transitions(args)
    elif cmd == "transition":     cmd_transition(args)
    else:
        print(f"Unknown command: {cmd}", file=sys.stderr)
        sys.exit(1)
