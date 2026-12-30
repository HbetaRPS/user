# GASPAR PROGRAM AGENT RULES
Version: 1.0

## Purpose

These rules define how an AI agent or developer must create new programs that are compatible with the Gaspar infrastructure.

Core principle:

PROGRAM
  -> GASPAR JSON CONTRACT
  -> RESOURCE ID / BRIDGE
  -> PHYSICAL RESOURCE

The program owns its business logic.
Gaspar owns system conventions.
Bridge owns physical resource resolution.

---

## 1. Official Gaspar structure

Do not invent a parallel top-level architecture.

Gaspar currently uses:

Gaspar/
├── config-jsons/
│   ├── other system-jsons/
│   ├── system-jsons/
│   ├── event-jsons/
│   ├── state-jsons/
│   └── memory-jsons/
├── dev notes/
├── py scripts/
│   ├── Active Code/
│   ├── Experimental Code/
│   ├── Legacy Code/
│   └── utility code/
│       ├── master utility code/
│       └── alternative utility code/
├── system logs/
│   ├── <program name>/
│   └── temp files/
│       ├── undo files/
│       └── process temp files/
└── excels/
    ├── system/
    └── user ui/

Do NOT create:
- common-schema/
- bridge-jsons/
- arbitrary new top-level Gaspar categories

The common language is a contract used by the JSONs, not a new folder.

---

## 2. Portability is mandatory

Never hardcode a Gaspar absolute path.

Forbidden:
- C:\Users\...\Gaspar\...
- C:/.../Gaspar/...
- any username-specific Gaspar path

The program must discover Gaspar dynamically, preferably from Path(__file__).resolve() and parent traversal or another Gaspar-approved discovery mechanism.

The program must continue working if the entire Gaspar folder is moved.

Do not confuse:
- Gaspar root
- program directory
- user Working Path
- external resource path

The user's Working Path is NOT the Gaspar root.

---

## 3. Program identity

Every program needs a unique, stable program ID.

Example:

    program.id = "case_inventory"
    program.name = "Case Inventory"

The ID must not depend on:
- drive letter
- username
- physical path
- current Working Path

The ID must remain stable when Gaspar moves.

---

## 4. JSON contract

Every program configuration JSON must identify itself.

Minimum conceptual envelope:

{
  "gaspar": {
    "schema_version": "1.0",
    "json_type": "system"
  },
  "identity": {
    "id": "...",
    "name": "..."
  }
}

Official JSON categories:

- other_system
- system
- event
- state
- memory

Meaning:

other_system
    Gaspar/core/controller configuration.

system
    Configuration for a program or subsystem.

event
    Events produced or consumed by systems.

state
    Current observable state.

memory
    Persistent information that must survive executions.

Do not invent a private JSON language for a new program.

---

## 5. Configuration, state, event and memory must remain separate

CONFIG answers:
    "How should this program operate?"

STATE answers:
    "What is the program's condition right now?"

EVENT answers:
    "What happened?"

MEMORY answers:
    "What persistent information must be remembered?"

Do not put event history into state.
Do not use memory as a temporary state cache.
Do not put configuration values into event records.

Every important piece of information must have one clear owner.

---

## 6. Resources and physical paths

A program must NOT own physical paths to managed resources.

Bad:

    EXCEL_PATH = Path(r"C:\Users\...\Ponchador.xlsx")

Good:

    resource_id = "ponchador_memory"

The program knows WHAT resource it needs.

Bridge knows WHERE that resource currently exists.

---

## 7. Resource declaration

Programs declare resources in their system JSON.

Example:

{
  "resources": {
    "output": {
      "type": "excel",
      "resource_id": "case_inventory_output"
    }
  }
}

For a new resource, the program may declare the resource characteristics and allow Gaspar's resource-registration process to establish the resource ID.

Do not create a second resource registry inside the program.

---

## 8. Resource IDs

A resource_id identifies a logical resource, NOT its physical path.

Good:
- ponchador_memory
- case_filing_numbers
- notification_master
- case_inventory_output

Bad:
- C_users_hamilton_Ponchador_xlsx
- D_drive_excel
- file_12345
- C:\...\file.xlsx

Resource IDs must remain valid if the physical resource moves.

A single resource may be shared by multiple programs.

Example:

    Program A -> case_filing_numbers
    Program B -> case_filing_numbers
    Program C -> case_filing_numbers

Do not create duplicate resource IDs for the same logical resource without a documented reason.

---

## 9. Bridge responsibilities

Bridge is the authority for managed resource resolution.

Bridge may:
- register resources
- resolve resources
- validate resources
- detect missing resources
- repair resource links when safe
- ask the user when automatic repair is ambiguous
- create approved new resources when configured to do so

Programs must not duplicate Bridge logic.

If Bridge is responsible for finding an Excel, do not build another custom "find my Excel" mechanism inside the program.

---

## 10. Automatic resource registration

When creating a new program:

1. Define the logical resource needed.
2. Declare it in the program configuration.
3. Let the Gaspar Bridge registration process create or validate the resource ID.
4. Let Bridge Registry store the logical resource and current physical resolution.
5. Let Bridge Manager resolve the physical resource at runtime.

Do not hardcode the physical location into the program.

A resource ID should remain stable after registration.

Moving the resource must not require changing the program.

---

## 11. Existing vs. new resources

Existing resource:

    case_filing_numbers

means:

    "Connect me to an existing managed resource."

New resource:

    case_inventory_output

means:

    "I need a resource for my output."

If a resource does not exist, Bridge may:
- create it if creation is explicitly allowed and its schema is known
- ask the user to select an existing resource
- ask the user whether to create a new resource

Never silently select an ambiguous resource.

---

## 12. Excel rules

Excel is a RESOURCE, not a configuration mechanism.

System-memory Excel files belong under:

    excels/system/

User-action/UI Excel files belong under:

    excels/user ui/

The program must declare the logical purpose of its Excel resource.

If an Excel requires a specific schema, the program must define or declare the required schema so the resource can be validated.

---

## 13. Logging

If a program produces operational logs, give it its own folder:

    system logs/<program name>/

Do not dump different programs' logs into one mixed folder.

Temporary process files go under:

    system logs/temp files/process temp files/

Undo files go under:

    system logs/temp files/undo files/

Programs must create their required log directories automatically.

---

## 14. MASTER compatibility

MASTER is the controller.

A child program must not become a second MASTER.

Programs should expose clear operations appropriate to their function, such as:

    status
    start
    stop
    run
    check

MASTER should be able to control a program without knowing its internal business logic.

Do not put business rules from a child program into MASTER.

---

## 15. Single responsibility

Every program must have one clearly defined primary responsibility.

Examples:

Ponchador:
    time tracking, Windows/session events, time inference

Index Updater:
    observation and indexing

JSON Updater:
    controlled reconciliation of explicitly managed JSON fields

Bridge Manager:
    resource registration, resolution and repair

Do not silently turn one program into another program's controller.

---

## 16. JSON Updater safety

A program must NEVER assume JSON Updater can modify arbitrary JSON.

Managed JSONs and managed fields must be explicitly declared.

Recommended ownership classes:

    IMMUTABLE
    USER_OWNED
    SYSTEM_MANAGED
    RECONCILIABLE

Do not automatically overwrite USER_OWNED or IMMUTABLE fields.

---

## 17. State safety

State JSON represents current state.

Do not use state as an unbounded history log.

Historical information belongs in events or memory, depending on its purpose.

---

## 18. Event safety

Events describe something that occurred or an event that must be processed.

Examples:

    resource_missing
    resource_repaired
    user_login
    windows_lock
    program_started

Do not use event records as configuration.

Do not silently rewrite historical events.

---

## 19. Memory safety

Memory contains persistent information that should survive restarts.

Examples:
- known resource associations
- persistent identifiers
- approved repair history
- durable program knowledge

Do not use memory as a dumping ground.

---

## 20. Error handling

A compatible program must fail safely.

At minimum:
- validate required JSON configuration at startup
- report missing configuration clearly
- report missing resources clearly
- never silently substitute unrelated files
- never silently select an ambiguous resource
- log important failures
- preserve user data
- require explicit confirmation for destructive or irreversible operations when appropriate

---

## 21. Unknown JSON fields

Do not delete or rewrite unrelated JSON fields merely because the program does not understand them.

When updating JSON:
- preserve unknown fields
- modify only owned/authorized fields
- preserve formatting where practical
- use backups when required by the current Gaspar configuration-management contract

---

## 22. Versioning

Every Gaspar JSON must carry a schema version.

Example:

    "schema_version": "1.0"

Do not silently change the meaning of an existing field.

Breaking changes require a schema version change and migration strategy where appropriate.

---

## 23. Discovery and configuration

A program must use Gaspar's established configuration structure.

Do not create hidden configuration directories.

Do not store operational JSONs beside arbitrary source files unless explicitly required by the Gaspar architecture.

---

## 24. Dev notes

Documentation belongs under:

    dev notes/

with:

    system notes/
    user notes/
    agent notes/

Do not use dev notes for operational logs, state, memory or configuration.

---

## 25. Active / Experimental / Legacy

Official modes are:

    Active Code
    Experimental Code
    Legacy Code

Do not invent additional execution modes.

Experimental code must not silently replace active production code.

Legacy code must not be treated as active unless explicitly selected.

---

## 26. Self-check before delivery

Before declaring a Gaspar program complete:

[ ] Unique stable program ID
[ ] Dynamic Gaspar discovery
[ ] No hardcoded Gaspar absolute paths
[ ] Working Path separated from Gaspar root
[ ] System JSON exists
[ ] JSON identifies schema version and type
[ ] Config / State / Event / Memory are separated
[ ] Managed resources use resource IDs
[ ] Physical resource resolution is delegated to Bridge
[ ] No private resource registry
[ ] Excel resources are classified correctly
[ ] Own log folder if logs are produced
[ ] Temporary files use approved temp locations
[ ] Program survives moving the Gaspar folder
[ ] No arbitrary JSON modification
[ ] User-owned fields are protected
[ ] Missing resources fail safely
[ ] Ambiguous resources are not silently selected
[ ] Unknown JSON fields are preserved
[ ] Program is compatible with MASTER
[ ] Program has one clear primary responsibility

If any critical item is NO, the program is not ready for Active Code.

---

## 27. Golden rule for AI agents

When asked to create a new Gaspar program, follow this order:

1. What does the program do?
2. What configuration does it need?
3. What state does it have?
4. What events does it produce or consume?
5. What memory must survive?
6. What external resources does it need?
7. Which resource IDs represent those resources?
8. Can Bridge resolve those resources without a physical path in the program?
9. What JSON files must be created or updated?
10. What log folder is required?
11. Does the program remain portable if Gaspar moves?

Only after these questions are answered should implementation begin.

---

## 28. Final architectural rule

Gaspar separates responsibilities:

MASTER
    = control

PROGRAM
    = business logic

SYSTEM JSON
    = configuration

STATE JSON
    = current condition

EVENT JSON
    = occurrences

MEMORY JSON
    = persistent knowledge

BRIDGE
    = resource identity and physical resolution

INDEX UPDATER
    = observation/indexing

JSON UPDATER
    = controlled reconciliation

SYSTEM LOG
    = operational history

A new program must fit this model instead of creating a parallel model.

END OF GASPAR PROGRAM AGENT RULES

---

# ADDENDUM — RULES 29 TO 34 (added in release 0.2)

Release 0.1 declared rules that no code enforced. These additions exist because
each one corresponds to a defect found in 0.1 itself.

---

## 29. A declared rule must be enforced or marked unimplemented

0.1 declared ownership classes nothing read, allowed_resource_roots nothing
checked, required_sheets nothing validated, and auto_repair with no repair logic.

If a configuration key describes behaviour:
- implement it, or
- set it to its inactive value and say why in a comment.

Never leave a setting that looks active but does nothing. A reader cannot tell
the difference between an enforced guarantee and an aspiration.

Run `gaspar_validate.py` before declaring work complete.

---

## 30. Observation must not observe its own output

A program that inventories the tree must exclude the locations it writes to.

0.1 counted its own backup folders, so every run produced a change, which caused
a write, which created a backup, which changed the count again.

Test: run the observe/reconcile cycle twice. The second run must report zero
changes. If it does not, something is observing its own output.

A value that changes on every run by nature (a timestamp) must not by itself
trigger a write. Mark it volatile.

---

## 31. Configuration is not state, including in key names

Do not add a state block to a config document. Rule 5 already says this, but 0.1
violated it by accident because set_nested created the block silently.

Also avoid naming a config key `state`, `events` or `memory` when it holds only a
pointer. Use `state_document`, `events_document`, `memory_document`. A reader
scanning for state/config mixing should not have to open the file to tell.

---

## 32. Paths must be validated, not merely declared relative

Rejecting absolute paths is not sufficient. `../../../etc/passwd` is relative.

A managed path must be:
- rejected if absolute or drive-qualified
- rejected if it contains parent traversal
- re-verified after resolution to be inside the Gaspar root, so symlinks are
  caught
- checked against the allowed roots for its resource class

Normalize separators on load. Configuration authored on Windows must resolve on
POSIX.

---

## 33. Shared state requires atomic and locked writes

Any JSON that more than one program reads or writes must be:
- written atomically (temp file, then replace), so an interrupted run cannot
  leave a truncated document
- lock-guarded across the whole read-modify-write cycle, so a concurrent program
  cannot overwrite a change it never saw

Use gaspar_common rather than reimplementing this. 0.1 had three programs doing
plain read/write with no locking and two different indentation conventions.

Append-only logs must be capped. 0.1's event logs grew without bound.

---

## 34. Business logic belongs in structured data, not prose

0.1 stored Ponchador's automatic rules as English sentences such as
"previous MASTER OUT 1 = second MASTER IN minus 30 minutes". Runtime code can
only duplicate that logic or parse prose unsafely, and the two copies drift.

Express a rule as data a program can execute: explicit condition objects, an
operation name, named operands. Keep prose in a comment field beside it, never as
the machine-readable value.

---

## Self-check additions

Add to the rule 26 checklist:

[ ] Every declared setting is enforced, or explicitly inactive with a reason
[ ] gaspar_validate.py reports zero errors
[ ] Observe/reconcile cycle converges (second run reports no changes)
[ ] Config documents carry no state block and no state-named pointer keys
[ ] Managed paths reject traversal and are re-verified inside the Gaspar root
[ ] Shared JSON writes are atomic and lock-guarded
[ ] Append-only logs are capped
[ ] Machine-readable rules are structured data, not sentences
[ ] No duplicate keys in any JSON document

END OF ADDENDUM

---

## ADDENDUM II (0.4)

### Rule 35 — A shortcut must never become a boundary

A named shortcut to a location (a mode, a preset, a favourite) may change where
the user starts. It must never change what the user can reach. If selecting
ACTIVE makes 'utility code' unreachable, the shortcut has silently become a
filesystem boundary, and the user reads that as "the program cannot see my
files".

Enforcement:
- Browsers are rooted at the declared discovery root, not at a shortcut target.
- The root stays at the bottom of the navigation stack, so BACK returns to it.
- There is always an explicit way back to the root (ROOT) and a way to see
  everything at once (ALL).

### Rule 36 — An empty container must look empty, not broken

A listing that prints '(empty)' inside an unexpected folder is indistinguishable
from a failure to read the disk. Show the count of what is inside each container
so the user can tell "nothing here" from "nothing works".

### Rule 37 — Status messages must name their subject

Never report a status without naming what the status belongs to. 'MISSING' is
not a message; 'the punch workbook is missing, place it at <path>' is. When a
program and one of its resources can each be missing, the message must make
clear which one is, and state the action that fixes it.

One owner per message: the component that owns the resource owns the wording,
and every other component asks it rather than formatting its own variant.

### Rule 38 — Generated artefacts never live in source folders

Caches, compiled files, temp files, backups and logs belong under the declared
log/temp tree, never beside the source they were generated from. Interpreter
cache redirection must be established BEFORE the first project import, and
exported to the environment so child processes inherit it. The destination must
be inside a path excluded from any indexing or observation, or it will feed back
into the system's own state.

### Self-check additions

[ ] Every folder under the discovery root is reachable from the default view
[ ] Containers report how much they hold
[ ] Every status string names its subject and the corrective action
[ ] No generated artefact is written into a source folder

END OF ADDENDUM II
