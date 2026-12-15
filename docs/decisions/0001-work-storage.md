# 0001. Store project handoffs separately

Status: Accepted
Date: 2026-12-16

## Context

Short-lived progress from multiple clients must stay out of personal recall.

## Decision

Keep a local SQLite work.sqlite3 in the runtime home, shared by authorized
apps. Update a bounded snapshot and append an attributed delta in one
transaction with an expected revision.

## Alternatives considered

- Personal facts require user evidence and personal visibility rules.
- Git commits cannot describe ongoing discussion or uncommitted changes reliably.

## Consequences

No personal schema migration. Work requires separate backup and retention.
A stale writer must reconcile, and the snapshot depends on the agent's report.
