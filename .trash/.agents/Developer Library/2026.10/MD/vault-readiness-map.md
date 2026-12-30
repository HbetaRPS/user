---
title: "Vault Readiness and Documentation Gaps Map"
type: synthesis
status: "draft"
tags: ["map", "vault", "readiness", "documentation-gaps"]
last_updated: 2026-11-02
---

# Vault Readiness and Documentation Gaps Map

## Emerging idea

The bootstrap documents consistently distinguish a reusable design from a tested installation, but their navigation has drifted as the vault structure changed. The result is a gap between documented intent, actual file locations, and verified runtime behavior.

## Source relationships

- [[README]] calls the vault an experimental bootstrap and says the plugin and theme require hands-on Obsidian testing; it points to `WIKI/HOME.md`.
- [[FIRST LAUNCH]] points to `WIKI/HOME.md` and asks users to test agent access in a disposable directory.
- [[01_WIKI/HOME]] and [[01_WIKI/ARCHITECTURE]] describe older `WIKI/`, `01 LOCAL AGENT/`, and `04 CODING SKILLS/` paths that do not match all current locations.
- [[BOOTSTRAP STATUS]] says the full Chat View/Merge source was unavailable and that the bundled plugin is experimental and untested in-app.
- [[03_SYSTEM/Communication/BUBBLE COMMENTS]] independently specifies a workflow but states the full renderer, composer, sidecar UI, and chat merge integration are not bundled.
- [[07_ARCHIVE/00_INDEX]] warns that archive material does not certify current project status.

## Synthesis

Three statuses must stay separate: a documented design, a file present in the vault, and a behavior tested in the running application. The setup and plugin notes explicitly show that file presence or detailed specifications do not establish tested capability. Separately, old wiki paths create broken onboarding references.

## Relationship status

- **Documented gap:** onboarding and wiki navigation contain paths that do not match current placement.
- **Unverified capability:** theme and plugin rendering/activation need hands-on testing according to the sources.
- **Boundary:** this map identifies the issue; it does not edit the source documentation or assert that the environment was tested.

## Related Links

- [[index]]
- [[excel-and-document-automation-map]]
- [[wiki-knowledge-workflow-map]]
- [[vault-architecture]]
- [[vault-regions]]
- [[BOOTSTRAP STATUS]]