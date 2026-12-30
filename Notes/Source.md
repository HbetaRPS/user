Source





All programas

System and Output files should land in 
"$/cache/program name/files.extension"

Output files are selectable where they must land

i.e 
Cache
Next To Source Code
User Folder Selection

Output files should always have timestamp

All programs should have a settings tab that control custom basic file naming, as in "HP Scan"
![[Pasted image 20261222084612.png]]

This way, each program can have customizable naming settings


All programs should always export to cache the next files
Error_log_timstamp.txt

and

Error_log_timestamp.json

If program depends on memory, it will utilize, sqlite database 

if program has configurable settings, should utilize config.json, or config.toml for session memory purposes

If program depends on "templates" as is emrps, i can utilize it.s own, custom file extension, user will declare this extension, if user request program to save templates and does not provide extension, utilize .rps-program-name extension as default


All programs should be CLI and GUI compatible, all CLI functions should have a comparable GUI function. 


All programs should follow Swift GUI design best practices, utilize proper spacing, it must have, proper, simplistic design. Apple Design. 

If customtkinter used as GUI, following hex must be used.

def grid_colors():

    if ctk.get_appearance_mode() == "Dark":

        return {
            "even": "#202B38",
            "odd": "#263342",
            "selected": "#254B70",
            "text": "#E6EDF4",
            "muted": "#A5B3C0",
        }

    return {
        "even": "#FFFFFF",
        "odd": "#F3F6FA",
        "selected": "#DCEBFA",
        "text": "#263746",
        "muted": "#718292",
    }


FONT_FAMILY = "Segoe UI"

TITLE_FONT = ctk.CTkFont(
    family=FONT_FAMILY,
    size=11,
    weight="bold"
)

SECTION_FONT = ctk.CTkFont(
    family=FONT_FAMILY,
    size=12,
    weight="bold"
)

BODY_FONT = ctk.CTkFont(
    family=FONT_FAMILY,
    size=11
)

SMALL_FONT = ctk.CTkFont(
    family=FONT_FAMILY,
    size=10
)

BUTTON_FONT = ctk.CTkFont(
    family=FONT_FAMILY,
    size=13,
    weight="bold"
)

def refresh_grid_appearance():

    colors = grid_colors()

    for index, row_frame in enumerate(grid_row_frames):

        if selection_active and selection_start is not None:

            low = min(selection_start, selection_end)
            high = max(selection_start, selection_end)

            if low <= index <= high:
                background = colors["selected"]
            else:
                background = (
                    colors["odd"]
                    if index % 2
                    else colors["even"]
                )

        else:

            background = (
                colors["odd"]
                if index % 2
                else colors["even"]
            )

        row_frame.configure(
            fg_color=background
        )

        grid_row_labels[index].configure(
            text_color=colors["muted"]
        )
main_frame = ctk.CTkFrame(
    root,
    fg_color="transparent"
)

main_frame.pack(
    fill="both",
    expand=True,
    padx=14,
    pady=9
)

main_frame.grid_columnconfigure(0, weight=1)
main_frame.grid_rowconfigure(3, weight=1)
header = ctk.CTkFrame(
    main_frame,
    fg_color="transparent",
    height=22
)

header.grid(
    row=0,
    column=0,
    sticky="ew",
    pady=(0, 6)
)

header.grid_columnconfigure(0, weight=1)

ctk.CTkLabel(
    header,
    text="FILE-VLOOKUP",
    font=TITLE_FONT,
    anchor="w"
).grid(
    row=0,
    column=0,
    sticky="w"
)

ctk.CTkLabel(
    header,
    text=f"GASPAR OS  |  {SCRIPT_VERSION}",
    font=SMALL_FONT,
    text_color=("gray45", "gray65")
).grid(
    row=0,
    column=1,
    sticky="e",
    padx=(8, 12)
)

appearance_menu = ctk.CTkOptionMenu(
    header,
    variable=appearance_mode_var,
    values=["System", "Light", "Dark"],
    command=on_appearance_mode_changed,
    width=105,
    height=25,
    font=SMALL_FONT
)

appearance_menu.grid(
    row=0,
    column=2,
    sticky="e"
)

# =============================================================================
# -- SCROLLABLE GRID
# =============================================================================

grid_scroll = ctk.CTkScrollableFrame(
    grid_panel,
    corner_radius=6,
    fg_color=("gray96", "gray14"),
    scrollbar_button_color=("gray70", "gray35"),
    scrollbar_button_hover_color=("gray55", "gray50")
)

grid_scroll.grid(
    row=1,
    column=0,
    sticky="nsew",
    padx=10,
    pady=(0, 7)
)

grid_scroll.grid_columnconfigure(1, weight=1)


# =============================================================================
# -- MAIN ACTION BUTTON
# =============================================================================

run_button = ctk.CTkButton(
    main_frame,
    text="BUSCAR Y GENERAR PDF",
    command=process_pdfs,
    height=43,
    corner_radius=8,
    font=BUTTON_FONT,
    fg_color="#245A81",
    hover_color="#193F5C",
    text_color="#FFFFFF"
)

run_button.grid(
    row=4,
    column=0,
    sticky="ew",
    pady=(0, 5)
)

# =============================================================================
# -- STATUS BAR
# =============================================================================

status_frame = ctk.CTkFrame(
    main_frame,
    fg_color="transparent",
    height=18
)

status_frame.grid(
    row=5,
    column=0,
    sticky="ew"
)

status_frame.grid_columnconfigure(
    1,
    weight=1
)

ctk.CTkLabel(
    status_frame,
    text="●",
    text_color="#269B68",
    font=SMALL_FONT
).grid(
    row=0,
    column=0,
    padx=(2, 5)
)

ctk.CTkLabel(
    status_frame,
    textvariable=status_var,
    font=SMALL_FONT,
    text_color=("gray45", "gray65"),
    anchor="w"
).grid(
    row=0,
    column=1,
    sticky="ew"
)

ctk.CTkLabel(
    status_frame,
    text=SCRIPT_NAME,
    font=SMALL_FONT,
    text_color=("gray55", "gray55")
).grid(
    row=0,
    column=2,
    sticky="e"
)


Los programas deben tener un tab, que muestren el terminal y el proceso del mismo. 



Los programas se dividen en 3 categorias

Background Process
- Programas OCR, programas de recoleccion de datos, email lookup, dtop bot, gpt controller, rua database, 
  
Data Management
file vlookup, emrps, extensiones

Sistema resa
Notas coop