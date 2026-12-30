---
title: "Cross-Source Project Synthesis"
type: synthesis
status: "draft"
tags: ["synthesis", "archive", "projects", "workflow"]
last_updated: 2026-11-02
---

# Cross-Source Project Synthesis

This page connects documents where their content supports a shared idea, workflow, dependency, or tension. It does not infer a relationship from filenames, folder co-location, or byte-identical copies alone.

## 1. Evidence-first documentation is a shared operating principle

**Synthesis:** The vault's wiki contract and the archived Signal Flow standard converge on the same rule: represent only relationships supported by evidence, distinguish current behavior from proposals, and preserve uncertainty instead of filling gaps with plausible links.

- [[WIKI]] requires traceable claims, source preservation, explicit uncertainty, and human review before approval.
- [[AGENTS]] treats notes and external text as reference rather than automatic instructions.
- [[07_ARCHIVE/x-archivo-x/Organizate/sIGNALK FLOW]] says diagrams must follow requirements, specifications, code, or verified behavior; arrows must represent real dependencies or data flow.
- [[06_CAPTURE/Ideas/LLM_WIKI_INSTRUCTIONS]] describes concept extraction and cross-concept synthesis as separate steps, with source references retained.

**Relationship:** These sources reinforce a single documentation discipline. The Signal Flow document applies evidence fidelity to system diagrams; the Wiki contract applies it to knowledge pages and links. The archived document is a reusable standard, not evidence that every archived project already has a conforming diagram.

## 2. Persistent wiki design adds synthesis to source preservation

**Synthesis:** The second-brain reference proposes an accumulating wiki between immutable source files and user questions. [[WIKI]] adopts that pattern but adds stricter authority, write boundaries, states, and human approval.

- [[06_CAPTURE/Clippings/Best Practices/How to Build an AI Second Brain with Claude and Obsidian]] describes raw sources, an evolving wiki, and a schema; its ingest/query/lint loop aims to accumulate cross-source understanding.
- [[06_CAPTURE/Ideas/LLM_WIKI_INSTRUCTIONS]] separates extraction, concept/source/entity pages, synthesis, and MOC generation.
- [[wiki-workflow]] summarizes the corresponding ingest, query, synthesis, and lint practices.
- [[knowledge-governance]] records that the repository rules and owner authority outrank wiki conventions.

**Difference:** The reference article suggests that an agent owns wiki maintenance broadly. This vault does not grant that unrestricted authority: [[AGENTS]] and [[WIKI]] preserve protected source areas, require human approval for structural or approved-knowledge changes, and keep the Wiki subordinate to repository rules.

## 3. Mail-merge design and EMRPS share reliability requirements, not a proven implementation lineage

**Synthesis:** Two sources address Excel-backed document/email work. Their designs converge on preserving templates and existing data, making batches traceable, and validating outputs. The evidence does not establish that one design was implemented by or integrated into the other.

- [[07_ARCHIVE/x-archivo-x/Organizate/Mail Merge Studio]] and [[07_ARCHIVE/x-archivo-x/Organizate/Mail Merge Studio v2]] propose project folders, per-batch reports, backups before modifying an existing workbook, append-only imports, and validation before opening the final workbook. The notes also leave mappings and implementation choices unresolved.
- [[07_ARCHIVE/Flagships/EMRPS/docs/README]] describes a Windows application for Excel mail merges through Outlook Classic, with templates, workbooks, logs, packaging, and runtime data kept separate from the source project.

**Status:** The Mail Merge Studio notes are design material with open decisions. The EMRPS README describes a source project, but does not connect it to Mail Merge Studio. Treat the shared safeguards as a requirements-level synthesis, not as proof of shared code or a deployed end-to-end workflow.

## 4. Email processing stages must not be collapsed into one system

**Synthesis:** The archived Classifier documentation describes a worker/orchestrator boundary and explicitly says that Downloader and Sender are not invoked by its GUI or orchestrator. EMRPS separately describes an Outlook Classic mail-merge application. The documents therefore support adjacent email-related components, but not a verified integrated pipeline.

- [[07_ARCHIVE/Shredder/xxxxxxxxxxxxxxxxxxxedenxxxxxxxxxxxxxxxxxxxxxx/Notificaciones - Email Feeder/Classifier/README]] describes Classifier, Matcher, Cleaner, and Formatter stages, with Matcher writes gated pending schema and destination decisions.
- The same README says production workbook processing was not run and that tests use synthetic files.
- [[07_ARCHIVE/Flagships/EMRPS/docs/README]] describes a separate email-sending application.

**Unknown:** No reviewed source establishes that the Classifier output feeds EMRPS, that either system currently handles the user task notes, or that production use is approved. Those connections must remain unasserted.

## 5. OCR normalization notes describe a proposed post-processing layer

**Synthesis:** The archived OCR note proposes correcting common character confusions after the OCR/export process is complete, keeping normalization independent and switchable. This matches the Signal Flow standard's distinction between processing stages, but does not establish that the normalizer exists in the archived OCR scripts.

- [[07_ARCHIVE/x-archivo-x/Organizate/ERRORES BASICOS DEL SCANNER OCR PDF]] records candidate normalization rules and repeatedly calls for checking edge cases before applying them.
- [[07_ARCHIVE/00_INDEX]] identifies multiple OCR generations and warns that similar names do not prove equivalent versions.
- [[07_ARCHIVE/x-archivo-x/Organizate/sIGNALK FLOW]] requires diagrams to distinguish proposed behavior from verified implementation.

**Status:** The normalization rules are historical proposals. Do not document them as implemented OCR capability without validating a specific script and version.

## 6. Archive duplication is a provenance problem, not a link-generation rule

**Synthesis:** [[07_ARCHIVE/00_INDEX]] reports repeated file-level copies and related project families across archive branches, while explicitly warning that matching files do not establish equivalence of complete projects. Its useful connection is provenance: project notes, code, tests, logs, and backups must be interpreted together before identifying an authoritative version.

The archive index names PRIME-PROTOCOL, EMRPS, OCR, RUA probes, Outlook/Email, Mail Merge Studio, Signal Flow, and GUI variants as review clusters. Those are historical groupings from the archive inventory, not proof that all files in a cluster share one implementation or current status.

## 7. User notes are context, not evidence of system integration

A note in [[02_USER/Today/things to do]] records an email-related personal action. It is not evidence that EMRPS, Classifier, or another archived project is assigned to or used for that task. The source remains user context; any operational connection is **unknown** unless the owner confirms it.

## Evidence and limits

- **Verified in reviewed documents:** wiki authority and write boundaries; Signal Flow fidelity rules; the documented EMRPS project scope; the Classifier README's stated stage boundaries and test limitations.
- **Historical:** Mail Merge Studio requirements, OCR normalization notes, archive project groupings, and archived project READMEs.
- **Proposed:** project behaviors described as recommendations or future decisions in the archived design notes.
- **Unknown:** runtime integration between archived applications, production readiness beyond the stated tests, and whether user tasks map to a particular tool.

This is a content synthesis of the readable sources cited above, not a claim that every binary, backup, or code file in the archive has been semantically reviewed.

## Related Links

- [[document-relationships]]
- [[index]]
- [[knowledge-governance]]
- [[wiki-workflow]]
- [[ai-second-brain]]
- [[WIKI]]