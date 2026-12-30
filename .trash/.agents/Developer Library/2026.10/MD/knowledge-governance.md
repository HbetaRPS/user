---
title: "Knowledge Governance"
type: concept
level: Core
status: "draft"
tags: ["governance", "authority", "permissions"]
last_updated: 2026-11-02
---

# Knowledge Governance

Knowledge governance is the framework that keeps the vault coherent, safe, and auditable. The source material is explicit: repository authority comes before any agent-specific interpretation.

## Authority hierarchy

The governance files establish this order:

1. platform and environment security rules
2. explicit user instructions
3. [[AGENTS]]
4. the relevant folder authority document
5. [[WIKI]]
6. agent-specific operational guidance

This means the wiki contract is normative, but it is not above the repo rules. The contract must support the repository instead of overriding it.

## Protected areas

The strongest safety rule in the reviewed material is that writing is not inherited from reading. The protected directories include [[02_USER]], [[03_SYSTEM]], and [[07_ARCHIVE]]. These areas are considered read-only unless the owner explicitly authorizes changes.

## Change control

The governance model requires human approval for structural changes, contract changes, and any modification that alters the state of approved knowledge. This is essential for preserving continuity and avoiding agent-driven drift.

## Related links

- [[index]]
- [[vault-architecture]]
- [[wiki-workflow]]
- [[WIKI]]
- [[AGENTS]]
