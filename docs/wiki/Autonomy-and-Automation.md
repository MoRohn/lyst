# Autonomy and automation

Lyst works ahead, watches what moved and reacts to events, always inside limits a person set. **Levels never widen
permissions**: every check and action runs as a real member through the Guard, and consequential actions (sending,
publishing, editing data, definitions or deliverables, deploying a capability) go through approvals at every level.

## Autonomy levels

| Level | Name | What may run before anyone asks |
|---|---|---|
| 0 | **Off** | Nothing. Open items are withdrawn and background tasks they started are cancelled |
| 1 | **Suggest** (default) | Items are listed from metadata; nothing executes |
| 2 | **Prepare** | Bounded read-only checks |
| 3 | **Investigate** | Read-only background investigations |
| 4 | **Automate** | An approved, already-configured connection may refresh a stale input before an approved run |

Each workspace has **daily budgets**. Only workspace admins change the level and budgets, and the change is audited
([src/lyst/anticipate](https://github.com/MoRohn/lyst/tree/main/src/lyst/anticipate)).

## Working ahead

Before a scheduled run, Lyst checks **as its owner** that the data is new, connections are healthy and definitions
are unchanged, and warns once before anything breaks. It also foresees expiring credentials, failing connections and
schema changes that would break approved metrics, drafting a fix for approval. Prepared work is an explicit object
with its reasons, score, validity and what would invalidate it, and Lyst stays quiet when nothing is worth a
person's attention.

## Watching what moved

**Monitors** watch an approved metric, or one segment of it ("Watch operating margin in EMEA"). They detect a robust
z-score shift in the latest complete period, an actual outside the forecast interval, and data-quality problems in
the period; a material shift submits a deep investigation as the monitor's owner. An **early warning** needs two kinds
of evidence to agree. Findings are ranked, deduplicated and sent to the inbox and, with redacted text, to a webhook.

A question that asks to watch or repeat ("Send me the KPI brief every Monday") is answered now and **requests** an
approval-gated monitor or schedule. Monitors and schedules start only after an admin approves; editors can pause a
recurring question at any time, and resuming needs approval again.

## Schedules that behave

Calendar schedules hold local time and IANA time zones correctly across daylight-saving changes, run **one catch-up**
after downtime with the missed count, skip or queue on overlap, and never double a run even with concurrent ticks.
The owner gets an inbox notice when a scheduled run finishes or fails.

## Events and rules

Every change becomes **one durable event** in the workspace's stream: derived from the audit log and tasks, or staged
in the same transaction as the change (transactional outbox). Durable consumers process each event at least once,
deduplicated by id, with backoff and dead letters. Events never carry answer text or data rows.

**Event rules** turn events into **activities**: notify, investigate, retry or propose a repair. Each rule is typed and
versioned, with condition trees, correlation windows, suppression, a business calendar, a **ceiling**, a **daily cap**
and a **dry run**. Activation is approval-gated, and the owner's permission is re-checked at execution
([src/lyst/events.py](https://github.com/MoRohn/lyst/blob/main/src/lyst/events.py)).

<table><tr>
<td width="50%"><img src="../images/work.png" alt="Brain, Work: needs you, activity filters and recurring"><br><b>Brain › Work</b>: needs you, activity and recurring runs</td>
<td width="50%"><img src="../images/event-rules.png" alt="Event rules, each with its ceiling and risk, two on and one waiting for approval"><br><b>Event rules</b>: each with a ceiling, risk and approval</td>
</tr></table>

## Approvals that explain themselves

Each approval states the action, why, what it affects, how to undo it and its risk. Shared definitions and contracts
change only when an admin **other than the proposer** approves, and the proposer of a capability cannot approve it.
Approvals can also be answered from an AI SDK client or the activity board; all go through the same server check.

## Every task runs under a contract

The harness around each task decides what it sees, what it may touch and when it must stop:

- A frozen, **hashed contract** (goal, inputs, output, constraints, done-when), checked on stored records at the end.
- A **cost budget** and a **retry cap** on every task.
- An immutable **receipt** per run: context sources, data-policy and rule versions, model route, tools, checks,
  retries, cost and the rollback point.
- **Failure classes** that propose a permanent harness rule for an admin to approve, with its effect measured after.

Requests can also become a **project spec** whose requirements are met only by linked evidence
([src/lyst/harness.py](https://github.com/MoRohn/lyst/blob/main/src/lyst/harness.py)).

## Durable and fair

Tasks are leased, checkpointed per step and resumed after a crash without re-running finished steps. People's
questions go ahead of background work, one worker is held back from background work, workspaces are served fairly,
and installation admins can set **quotas** per workspace (running and queued tasks, monthly model spend and tokens,
task time). A supervisor watches for stalled steps, missed deadlines, stale approvals and overdue schedules
([docs/OPERATIONS.md](https://github.com/MoRohn/lyst/blob/main/docs/OPERATIONS.md)).

**Next:** [Models](Models.md)
