---
title: "AI Second Brain"
type: concept
level: Practice
status: "draft"
tags: ["ai", "second-brain", "wiki", "workflow"]
last_updated: 2026-11-02
---

# AI Second Brain

The practical source in the vault describes a persistent AI wiki that compounds over time. Instead of treating documents as one-off retrieval material, the system turns them into a maintained knowledge base with links, summaries, and cross-references.

## Core pattern

The reference defines three core layers:

- raw sources that remain immutable
- a wiki that the AI maintains
- a schema or contract that governs how the system behaves

This pattern is consistent with the vault’s own repo rules. The main difference is that the repo enforces safety and permission boundaries before the knowledge layer is allowed to operate freely.

## Ingest, query, lint

The workflow is built around three recurring operations:

1. ingest new content into the raw layer
2. query the knowledge base with generated links and synthesis
3. run periodic lint checks for contradictions, stale claims, or orphan pages

The system is effective because it reduces the human burden of bookkeeping. The AI can update summaries, track links, and flag issues that would otherwise be forgotten.

## The role of the contract

The second-brain model also explains why a single contract is important. Without a governing document, an AI agent can drift into ad hoc behavior, duplicate pages, or reinterpret evidence incorrectly. The contract in [[WIKI]] stabilizes that process and keeps the system aligned with the repository’s authority model.

## Related links

- [[index]]
- [[vault-architecture]]
- [[knowledge-governance]]
- [[wiki-workflow]]
- [[WIKI]]
