---
title: "Wiki Knowledge Workflow Map"
type: synthesis
status: "draft"
tags: ["map", "wiki", "knowledge-management", "workflow"]
last_updated: 2026-11-02
---

# Wiki Knowledge Workflow Map

## Emerging idea

The sources describe a compounding knowledge workflow: preserve originals, extract concepts, synthesize across sources, answer questions with traceable evidence, and revisit the wiki for conflicts or gaps. The vault contract adds explicit permission and human-review boundaries to that pattern.

## Source relationships

- [[06_CAPTURE/Clippings/Best Practices/How to Build an AI Second Brain with Claude and Obsidian]] describes immutable raw sources, an evolving wiki, and recurring ingest/query/lint operations.
- [[06_CAPTURE/Ideas/LLM_WIKI_INSTRUCTIONS]] separates extraction, source/entity/concept page generation, cross-concept synthesis, and MOC generation.
- [[WIKI]] formalizes ingest, query, synthesis, review, and lint, and requires drafts to remain distinct from approved knowledge.
- [[wiki-workflow]] summarizes the local operating cycle; [[knowledge-governance]] captures authority and approval.
- [[03_SYSTEM/Communication/BUBBLE COMMENTS]] applies source/derived separation to chat notes, but identifies itself as specification-only and says the full workflow is not bundled.

## Synthesis

The second-brain article contributes the accumulating-wiki pattern; the LLM prompt reference explains its page-generation stages; WIKI constrains how that pattern may operate in this vault. Bubble Comments shows the same separation principle in a different domain, but remains a design specification rather than a verified capability.

## Relationship status

- **Convergence:** preserve sources and make derived knowledge traceable.
- **Local constraint:** the wiki is not authorized to modify protected source areas or approve its own structural changes.
- **Implementation gap:** captured prompt guidance and a specification do not prove their corresponding plugin workflows are installed.

## Related Links

- [[index]]
- [[evidence-and-provenance-map]]
- [[knowledge-governance]]
- [[wiki-workflow]]
- [[ai-second-brain]]
- [[WIKI]]