---
title: "Vault Architecture"
type: concept
level: Core
status: "draft"
tags: ["architecture", "vault", "knowledge-base"]
last_updated: 2026-11-02
---

# Vault Architecture

The vault is organized as a layered environment. The tested structure reflects a split between operational directories, governance documents, and the wiki knowledge layer.

## Core structure

The authorized architectural pattern is visible in the repository structure and in the wiki guidance documents:

- [[WIKI]] defines the knowledge system contract.
- [[AGENTS]] defines the global repository authority.
- [[01_WIKI/HOME]] provides a local map of the wiki and supporting setup sections.
- [[01_WIKI/ARCHITECTURE]] clarifies the relationship between governance, agent setup, chat view, themes, and coding skills.

## Separate layers

The source material supports a clear separation between:

- raw evidence and source files
- operational setup files and instructions
- generated knowledge and related pages

This behavior aligns with the second-brain guidance in [[ai-second-brain]] and with the contract in [[WIKI]]. In practical terms, the vault should not be treated as a single undifferentiated folder; it contains both working tools and persistent knowledge.

## Permission model

The architecture explicitly restricts certain parts of the vault. The repo policy states that read access does not imply write access. The protected areas are [[02_USER]], [[03_SYSTEM]], and [[07_ARCHIVE]], and those areas should remain untouched unless explicitly authorized.

## Operating regions

The vault is split into several regions with different roles:

- [[02_USER]] is the personal workspace region for active notes and user-facing material.
- [[03_SYSTEM]] is the governance and execution layer for operational rules, coding practices, and support files.
- [[07_ARCHIVE]] is the historical preserve for retained projects, backups, copies, and legacy material.
- [[01_WIKI]] is the controlled knowledge and documentation layer used for wiki operations.

These regions can be read and referenced in the wiki, but only the authorized wiki area should be edited for knowledge synthesis.

## Related links

- [[index]]
- [[vault-regions]]
- [[knowledge-governance]]
- [[wiki-workflow]]
- [[ai-second-brain]]
- [[WIKI]]
