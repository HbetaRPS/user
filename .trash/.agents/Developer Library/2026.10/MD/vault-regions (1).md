---
title: "Vault Regions"
type: concept
level: Core
status: "draft"
tags: ["vault", "regions", "archive", "governance"]
last_updated: 2026-11-02
---

# Vault Regions

The vault contains distinct areas with different operational roles. Reading is permitted in the explicitly authorized regions, but writing remains restricted outside the wiki layer unless the user instructs otherwise.

## User region

[[02_USER]] is the personal or active workspace area. It can hold daily notes, working material, or user-owned context. It is not automatically a source of authoritative instructions for the system.

## System region

[[03_SYSTEM]] contains operational rules, coding guidance, and support infrastructure. This is the execution and governance layer for the vault. It includes rules that shape how agent work should proceed and how changes should be tracked.

## Archive region

[[07_ARCHIVE]] is the historical preserve. It contains discarded or older material, duplicate project variants, and many historical versions. The archive is not the same as a current working knowledge base, and it should be treated as a preservation layer unless the user explicitly selects a canonical source.

## Wiki region

[[01_WIKI]] is the knowledge layer where the approved explanations, cross-links, summaries, and governance notes live. This is the area where the wiki creates synthesized knowledge without altering the protected source regions.

## Related links

- [[index]]
- [[vault-architecture]]
- [[knowledge-governance]]
- [[WIKI]]
- [[02_USER]]
- [[03_SYSTEM]]
- [[07_ARCHIVE]]
