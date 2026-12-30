---
title: "Excel and Document Automation Map"
type: synthesis
status: "draft"
tags: ["map", "excel", "automation", "email", "documents"]
last_updated: 2026-11-02
---

# Excel and Document Automation Map

## Emerging idea

Excel appears across several project families as an input, work ledger, or report boundary. The recurring design concern is preserving the workbook's role and data while producing a traceable output. These are related requirements across distinct projects, not evidence of one integrated application.

## Source relationships

- [[07_ARCHIVE/x-archivo-x/Organizate/Mail Merge Studio]] proposes project workbooks, append-only batch imports, timestamped reports, pre-write backups, and validation; data mappings and implementation choices remain open.
- [[07_ARCHIVE/x-archivo-x/Organizate/idea]] proposes a Word/PDF mail-merge workflow driven by a `CASO ID` column.
- [[07_ARCHIVE/x-archivo-x/Organizate/sIGNALK FLOW]] describes a GASPAR Mail Merge flow from Excel through a Word template to Word/PDF outputs and a report. This is a documented desired flow, not proof of execution.
- [[07_ARCHIVE/Flagships/EMRPS/docs/README]] describes a Windows application for individual Outlook Classic mail merges from Excel, with templates, logs, packaging, and separate runtime data.
- [[07_ARCHIVE/Shredder/xxxxxxxxxxxxxxxxxxxedenxxxxxxxxxxxxxxxxxxxxxx/Notificaciones - Email Feeder/Classifier/README]] describes workbook classification and worker stages. It explicitly states that its GUI/orchestrator does not invoke Downloader or Sender.

## Synthesis

The projects share a data-integrity problem: inputs must map to the right records and outputs must remain attributable to their batch or source. Their goals differ: accumulating a project workbook, generating Word/PDF documents, sending Outlook messages, and classifying email workbooks are separate workflows.

## Relationship status

- **Convergence:** workbook preservation, schema mapping, traceability, and output validation recur in multiple designs.
- **Contrast:** outputs and execution boundaries differ across Mail Merge Studio, GASPAR, EMRPS, and Classifier.
- **Not established:** no reviewed source proves these tools share code, feed one another, or are currently deployed together.
- **Historical/proposed:** Mail Merge Studio and GASPAR descriptions are design artifacts; EMRPS and Classifier claims are limited to what their archived READMEs state.

For a narrower comparison of Mail Merge Studio and EMRPS, see [[archive-project-synthesis]].

## Related Links

- [[index]]
- [[ocr-pipeline-map]]
- [[reliability-and-human-gates-map]]
- [[vault-readiness-map]]
- [[archive-project-synthesis]]