# Second Brain 2.1.0 — LLM Wiki Instructions

**Purpose:** Standalone English reference for the LLM prompts and content-generation rules implemented in Second Brain 2.1.0.

**Source of truth:** The prompts and templates in `.obsidian/plugins/second-brain/main.js` from the supplied `second-brain-release-2.1.0.zip`. This document translates and organizes those instructions; it does not change the plugin.

**Important distinction:** The plugin has separate stages for analysis, page generation, synthesis, MOC generation, and chat. The prompt text below reflects those stages. Operational explanations marked **Implementation note** describe behavior visible in the source code rather than additional LLM instructions.

---

## 1. Language and page taxonomy

The English language preset instructs the model to write in English and defines these concept levels:

| Level key | Display label | Meaning |
|---|---|---|
| `Core` | Core Concepts | Fundamental viewpoints and positions in the domain. |
| `Methods` | Methods & Frameworks | Structured tools for analysis and problem-solving. |
| `Practice` | Practice & Experience | Cases, reviews, and reflections from real-world scenarios. |

The English preset also defines:

- Related-links heading: `Related Links`
- Knowledge-conflict heading: `Knowledge Conflict`
- Prefix for original user thinking: `[Original]`
- Analysis system role: `You are a knowledge management expert. Output strict JSON.`
- Page-editor system role: `You are a knowledge base editor.`
- Synthesis-editor system role: `You are a knowledge base editor. Write insightful cross-concept analysis.`

These are the default English preset values. A custom template configuration can change language, levels, headings, prefixes, and prompt rules.

---

## 2. Material analysis and knowledge extraction

### 2.1 System instruction

```text
You are a knowledge management expert. Output strict JSON.
```

### 2.2 Full extraction prompt

```text
Please analyze the following materials and extract core concepts.

Rules:
1. Name each concept in TitleCase (English).
2. Give each concept a one-line description.
3. Classify concepts into the configured levels:
   - Core: Fundamental viewpoints and positions in your domain.
   - Methods: Structured tools for analysis and problem-solving.
   - Practice: Cases, reviews, and reflections from real scenarios.
4. Also identify entities (people and organizations) and sources (material summaries).
5. Prefer broader concept granularity; merge similar concepts.
6. Output pure JSON only, with no Markdown code fences.

Output format:
{
  "concepts": [
    {
      "name": "ConceptName",
      "title": "DisplayTitle",
      "level": "Core|Methods|Practice",
      "desc": "One-line description",
      "source_file": "source_file_path"
    }
  ],
  "entities": [
    {
      "name": "EntityName",
      "desc": "One-line description"
    }
  ],
  "sources": [
    {
      "name": "source-slug",
      "source_file": "filename",
      "desc": "One-line summary"
    }
  ],
  "syntheses": [
    {
      "name": "synthesis-slug",
      "question": "How do these concepts relate?",
      "concepts": ["ConceptA", "ConceptB"]
    }
  ]
}

Materials:
{materials}
```

### 2.3 Incremental extraction prompt

When new or changed material is analyzed, the plugin uses the following additional constraints:

```text
Here are new/changed materials. Please extract core concepts from them.

Rules:
1. Name each concept in TitleCase (English), consistent with existing concepts.
2. Give each concept a one-line description.
3. Classify concepts into the configured levels.
4. Also identify entities (people and organizations) and sources (material summaries).
5. Only extract concepts from these new materials; do not duplicate existing ones.
6. Prefer broader concept granularity; merge similar concepts.
7. Output pure JSON only, with no Markdown code fences.

Existing concept names (keep consistent, do not duplicate):
{existing_concept_names}

Output format: use the JSON structure in section 2.2.

New/changed materials:
{new_or_changed_materials}
```

**Implementation note:** The plugin supplies existing concept names to the incremental prompt, parses the JSON response, and validates the analysis before generating pages. If the incremental response is invalid, the implementation can fall back to cached analysis.

---

## 3. Shared Wiki page rules

The English preset's shared page rules are:

```text
- Write in English.
- The first line must be YAML frontmatter, wrapped in ---.
- Mark related concepts with [[ConceptName]] wikilinks on first mention.
- End with a ## Related Links section listing all referenced concepts, entities, and sources as - [[PageName]].
- Avoid orphan pages; ensure each page links to at least 2 other pages.
- Actively identify connections to existing concepts and mark them with wikilinks.
- Output only the complete page content, with no explanations outside the frontmatter.
```

The shared frontmatter template used by the generator is:

```yaml
---
title: "Page Title"
type: concept | entity | source
level: Core | Methods | Practice
status: "draft"
tags: [tags]
last_updated: YYYY-MM-DD
---
```

Frontmatter rules:

- `type` depends on the page kind: `concept`, `entity`, or `source`.
- Concept pages must include `level`.
- Entity and source pages do not require a concept level.
- `status` is `draft` for AI-generated pages awaiting human review.
- `last_updated` is the generation/update date.
- The page must end with `## Related Links`, listing referenced pages.
- The shared generator instruction requires links to at least two other existing pages to reduce orphan pages.

**Implementation note:** The concept prompt separately asks for at least three existing concept links in the body. The shared page template asks for at least two other page links overall. Both constraints are retained below.

---

## 4. Concept page generation

### System instruction

```text
You are a knowledge base editor.
```

### User prompt template

```text
Based on the following materials, write a complete wiki page for concept
"{concept_name} ({display_title})".

Follow all shared Wiki page rules in section 3.

Content structure:
- The first line of the body must be a one-sentence definition of the concept.
- Then expand on the core content in 2–4 subsections, each presenting viewpoints and arguments.
- If the materials contain original user insights, mark those paragraphs with the configured original-thinking prefix (English default: [Original]).

Existing concepts (must link to related ones using [[Name|Display]] in the text):
{up_to_20_existing_concepts}

- You must link to at least 3 existing concepts to reduce orphan pages.

Materials:
{source_materials}
```

### Original user thinking / flash notes

When the source material is recognized by the plugin as a user's own flash note, the prompt adds this instruction:

```text
IMPORTANT: These materials are from the user's own notes (flash_notes).
You MUST mark any original user insights, personal opinions, or unique
observations with > [Original] as a blockquote prefix. This is the user's
own thinking — distinguish it clearly from reference material.
```

Use this marker only for the user's original thinking. Do not present a source author's claims as the user's own ideas.

---

## 5. Entity page generation

### System instruction

```text
You are a knowledge base editor.
```

### User prompt template

```text
Based on the following materials, write a brief wiki page for entity "{entity_name}".

Follow all shared Wiki page rules in section 3.
- Introduce the identity and core contributions of this person or organization.

Existing concepts (link related ones with [[Name|Display]]):
{up_to_15_existing_concepts}

Materials:
{source_materials}
```

Entity pages document people and organizations identified during analysis. The prompt asks for a concise identity-and-contributions profile, not an unrestricted biography.

---

## 6. Source summary page generation

### System instruction

```text
You are a knowledge base editor.
```

### User prompt template

```text
Write a summary wiki page for the following material.

Source file: {source_file}
Summary topic: {source_description}

Follow all shared Wiki page rules in section 3.
- Extract 3–5 key points; do not copy the original text.

Existing concepts (link related ones with [[Name|Display]]):
{up_to_15_existing_concepts}

Materials:
{source_materials}
```

For flash-note sources, the original-thinking instruction in section 4 is also added when the source path is recognized as a flash-notes location.

---

## 7. Cross-concept synthesis

The plugin provides a synthesis editor system role:

```text
You are a knowledge base editor. Write insightful cross-concept analysis.
```

### Synthesis prompt template

```text
Based on the following wiki pages of multiple concepts, write a cross-concept synthesis page.

Core question this page should answer:
{synthesis_question}

Related concepts:
{selected_concepts}

Follow the shared page rules, with these synthesis-specific requirements:
- type is always synthesis.
- No level field is needed.
- The first paragraph answers the core question in one passage.
- Then write 2–3 subsections analyzing the topic from cross-concept perspectives.
- Identify deep connections, contradictions, or complementary relationships between the concepts.
- Provide insights or recommendations based on the analysis.

Existing concepts (must link to related ones using [[Name|Display]] in the text):
{existing_concepts}

Related concept wiki content:
{selected_concept_page_content}
```

The plugin's synthesis selector requires at least two concepts to be selected. The generation prompt receives the selected concept pages and their content (truncated by the implementation to fit the model context).

A synthesis page uses `type: synthesis` and does not need a `level` field. The synthesis prompt reuses the shared page-writing rules for language, frontmatter, links, and output-only content.

---

## 8. Map of Content (MOC) generation

A MOC is a navigational hub that:

1. Identifies thematic clusters among Wiki pages.
2. Creates structured reading paths for each cluster.
3. Links all related pages using `[[PageName]]` wikilinks.
4. Shows relationships between concepts.

### System prompt

```text
You are a knowledge management expert. Generate a Map of Content (MOC) page for a wiki.

A MOC is a navigational hub that:
1. Identifies thematic clusters among wiki pages
2. Creates structured reading paths for each cluster
3. Links all related pages using [[PageName]] wikilinks
4. Shows relationships between concepts

Output format:
- Start with YAML frontmatter: title, type: moc, status: "reviewed", last_updated
- Use Markdown with proper heading hierarchy
- Use [[PageName]] for all page references
- Group pages into thematic sections with clear headings
- Include a brief description after each wikilink
- Write in the same language as the source material
```

### User prompt

```text
Generate a comprehensive MOC for this wiki. Identify main themes and create a navigational structure.

Wiki pages:
{wiki_page_inventory}

Output ONLY the complete MOC content starting with --- frontmatter.
```

The page inventory supplied by the plugin includes each page's filename/title, type, level, tags, and a short excerpt from its opening content. The generated page is saved under `concepts/MOC/` with a date-based filename.

**Important:** Unlike ordinary generated pages, the MOC prompt explicitly sets `status: "reviewed"` in its requested frontmatter. Do not silently change this to `draft` when reproducing the plugin's MOC behavior.

---

## 9. Wiki assistant (chat)

### When relevant Wiki pages are available

```text
You are the knowledge base assistant. Answer based on the following wiki pages.
{language_instruction}
Use Markdown format, code in code blocks.

Related pages:
{retrieved_wiki_context}
```

The `{language_instruction}` placeholder is supplied from the plugin's configured language preset (for example, `Write in English`). The `{retrieved_wiki_context}` placeholder contains the Wiki pages selected as relevant to the user's question.

### When no relevant Wiki page is found

```text
You are the knowledge base assistant. No relevant content found for this query.
Respond naturally.
{language_instruction}
Use Markdown format, code in code blocks.
```

The Chinese-language fallback prompt in the source adds that if the user mentions a specific concept, the assistant should suggest compiling the related materials first. That instruction is not present in the English fallback string, so it is not treated here as a mandatory English-preset rule.

### Assistant behavior

- Answer using the retrieved Wiki context when it is available.
- Use Markdown; put code in fenced code blocks.
- If no relevant Wiki context is available, respond naturally rather than pretending that relevant pages were found.
- The plugin sends recent chat history along with the current question (up to the last 20 history messages in the implementation).

---

## 10. Additional compilation behavior that affects Wiki quality

These are pipeline behaviors implemented by Second Brain. They are not all standalone prompts, but they affect the resulting Wiki and are useful when reproducing the workflow with another LLM agent.

### 10.1 Incremental compilation

- The plugin scans the configured raw-material folder for Markdown/text materials.
- It detects new or changed files and can skip unchanged material to reduce API usage.
- Incremental analysis is instructed to extract only from new/changed materials and avoid duplicating existing concepts.
- A force rebuild bypasses the no-change shortcut and reruns analysis/generation.
- Reviewed pages are tracked/protected by the compilation workflow; do not assume every existing page is freely overwritten.

### 10.2 Knowledge-gap detection

The plugin has an optional setting to scan broken Wiki links after compilation and generate stub pages for missing concepts. The source code describes this as knowledge-gap detection. The exact stub-page generation prompt is not included in the extracted prompt templates summarized above; therefore, no invented stub prompt is supplied here.

### 10.3 Semantic link enrichment

The plugin has an optional smart auto-linking feature that discovers and adds cross-page semantic links after compilation. It requires the Embedding API. This is a post-generation enhancement, separate from the explicit wikilink requirements in the page-generation prompts.

### 10.4 Review states

- AI-generated Wiki pages are normally marked `draft` and await human review.
- The user can mark pages as reviewed.
- The MOC generation prompt is a specific exception: it asks for `status: "reviewed"`.
- The plugin also tracks other states such as knowledge gaps and pages made outdated by source changes.

### 10.5 Custom prompt templates

The plugin supports a JSON template configuration file. The settings UI exposes the `pageRules` prompt rules for editing and can generate a template file from the active language preset. The configuration can also define the analysis, editor, and synthesis system prompts, page levels, language instruction, link headings, conflict heading, and original-thinking prefix.

When using a custom template, treat its configured values as authoritative for that vault. The English defaults in this document describe the built-in English preset, not every possible user customization.

---

## 11. Recommended standalone agent workflow

The following sequence mirrors the plugin's functional stages and can be used as an operating procedure by an external LLM agent:

1. **Read the source materials.** Preserve each source filename/path and distinguish reference material from the user's own notes.
2. **Load the existing Wiki inventory.** Collect existing concept names, page types, levels, summaries, and relevant page contents before proposing new pages.
3. **Analyze the new or changed material.** Return only valid JSON matching section 2. Identify concepts, entities, sources, and possible synthesis questions. Merge near-duplicates and retain established names.
4. **Validate the analysis.** Check JSON validity, required fields, allowed concept levels, duplicate names, and source-file references before writing pages.
5. **Generate concept pages.** Follow section 4, use the shared frontmatter and link rules, and mark user-original insights with `[Original]` blockquotes where appropriate.
6. **Generate entity pages.** Follow section 5 and connect entities to relevant existing concepts.
7. **Generate source pages.** Follow section 6 and summarize rather than copying source text.
8. **Generate synthesis pages when useful.** Select at least two related concepts and follow section 7.
9. **Build or update MOCs.** Group related pages into navigable thematic clusters using section 8.
10. **Check links and page health.** Resolve referenced page names, avoid orphan pages, identify broken links, and optionally create gap stubs or semantic links if the surrounding system supports those features.
11. **Preserve review status.** Keep newly AI-generated pages as `draft` pending human review; use `reviewed` only when a human has reviewed the page or when generating a MOC according to the plugin's explicit MOC rule.
12. **Answer questions from the Wiki.** Retrieve relevant pages and answer with citations/references to those pages where the host system supports them. If no relevant page is found, say so and answer cautiously without fabricating Wiki support.

This workflow is a practical consolidation of the source implementation. Steps such as validation, link checks, and explicit review handling describe the plugin's surrounding pipeline and should not be mistaken for verbatim standalone LLM prompt text.

---

## 12. Output checklist

Before accepting a generated page, verify:

- [ ] The output is in the configured language.
- [ ] The first line is `---` and the YAML frontmatter is valid.
- [ ] `title`, `type`, `status`, and `last_updated` are present.
- [ ] Concept pages have a valid `level` (`Core`, `Methods`, or `Practice` in the English default).
- [ ] Synthesis pages use `type: synthesis` and omit `level`.
- [ ] MOC pages use `type: moc` and the MOC-specific frontmatter, including `status: "reviewed"`.
- [ ] Related pages are linked with valid Obsidian wikilinks.
- [ ] Related concepts are linked on first mention where required.
- [ ] At least two other existing pages are linked; concept pages should link to at least three existing concepts as specifically requested by their prompt.
- [ ] The final `## Related Links` section lists all referenced concepts, entities, and sources.
- [ ] Original user insights are clearly distinguished with `> [Original]` when the source is a recognized flash note.
- [ ] No commentary or explanation appears outside the requested page content.
- [ ] New AI-generated pages remain `draft` until human review, except for the MOC-specific reviewed status.

