
/* ================================================================
   GASPAR OS | CUSTOM NEW TAB BUTTONS
   FILE: main.js
   VERSION: 1.0.0
   AUTHOR: Hamilton R. Betancourt
   AGENT: ChatGPT OpenAI

   IMPLEMENTATION:
   - Native Obsidian Plugin API
   - Controlled New Tab DOM integration
   - Configurable file creation engine
   - Persistent settings
   - Multi-leaf detection
   ================================================================ */

const {
    Plugin,
    PluginSettingTab,
    Setting,
    Modal,
    Notice,
    setIcon,
    normalizePath,
    TFile,
    TFolder
} = require("obsidian");

// ================================================================
// -- CONSTANTS --
// ================================================================

const PLUGIN_NAME = "CUSTOM NEW TAB BUTTONS";
const PLUGIN_VERSION = "1.0.0";

const DEFAULT_BUTTONS = [
    {
        id: "memo",
        name: "New Memo",
        folder: "Memo",
        icon: "file-text",
        enabled: true
    },
    {
        id: "capture",
        name: "New Capture",
        folder: "Notas Hamilton/06_CAPTURE",
        icon: "inbox",
        enabled: true
    },
    {
        id: "project",
        name: "New Project",
        folder: "Projects",
        icon: "folder",
        enabled: true
    }
];

const DEFAULT_SETTINGS = {
    buttons: DEFAULT_BUTTONS.map(button => ({ ...button })),
    debug: false
};

// ================================================================
// -- UTILITIES --
// ================================================================

function generateId() {
    if (
        typeof crypto !== "undefined" &&
        typeof crypto.randomUUID === "function"
    ) {
        return crypto.randomUUID();
    }

    return (
        Date.now().toString(36) +
        Math.random().toString(36).slice(2, 12)
    );
}

function normalizeFolder(folder) {
    return normalizePath(
        String(folder || "")
            .trim()
            .replace(/\\/g, "/")
            .replace(/^\/+|\/+$/g, "")
    );
}

function validateButton(button) {
    if (!button || typeof button !== "object") {
        return false;
    }

    if (
        typeof button.id !== "string" ||
        !button.id.trim()
    ) {
        return false;
    }

    if (
        typeof button.name !== "string" ||
        !button.name.trim()
    ) {
        return false;
    }

    if (
        typeof button.folder !== "string" ||
        !button.folder.trim()
    ) {
        return false;
    }

    if (button.folder.includes("\0")) {
        return false;
    }

    const folder = normalizeFolder(button.folder);

    if (
        folder === ".." ||
        folder.startsWith("../") ||
        folder.includes("/../") ||
        folder.includes("//")
    ) {
        return false;
    }

    return typeof button.enabled === "boolean";
}

function sanitizeButton(button) {
    return {
        id: String(button.id),
        name: String(button.name).trim(),
        folder: normalizeFolder(button.folder),
        icon: typeof button.icon === "string"
            ? button.icon.trim()
            : "file-text",
        enabled: button.enabled !== false
    };
}

// ================================================================
// -- LOGGER --
// ================================================================

class CNTBLogger {

    constructor(plugin) {
        this.plugin = plugin;
    }

    log(component, message, data) {
        if (!this.plugin.settings.debug) return;

        console.debug(
            `[${PLUGIN_NAME}][${component}] ${message}`,
            data || ""
        );
    }

    warn(component, message, error) {
        console.warn(
            `[${PLUGIN_NAME}][${component}] ${message}`,
            error || ""
        );
    }

    error(component, message, error) {
        console.error(
            `[${PLUGIN_NAME}][${component}] ${message}`,
            error || ""
        );
    }
}

// ================================================================
// -- SETTINGS VALIDATION --
// ================================================================

function validateSettings(raw) {
    if (!raw || typeof raw !== "object") {
        return {
            buttons: DEFAULT_BUTTONS.map(item => ({ ...item })),
            debug: false
        };
    }

    const source = Array.isArray(raw.buttons)
        ? raw.buttons
        : DEFAULT_BUTTONS;

    const ids = new Set();
    const buttons = [];

    for (const item of source) {
        if (!validateButton(item)) continue;

        if (ids.has(item.id)) continue;

        ids.add(item.id);
        buttons.push(sanitizeButton(item));
    }

    return {
        buttons,
        debug: raw.debug === true
    };
}

// ================================================================
// -- FILENAME SERVICE --
// ================================================================

class CNTBFilenameService {

    constructor(app) {
        this.app = app;
    }

    async getUniquePath(folder) {

        const base = normalizeFolder(folder);

        for (let index = 0; index < 1000000; index++) {

            const filename = index === 0
                ? "Untitled.md"
                : `Untitled ${index}.md`;

            const path = base
                ? `${base}/${filename}`
                : filename;

            const existing = this.app.vault.getAbstractFileByPath(path);

            if (!existing) {
                return path;
            }
        }

        throw new Error(
            "Unable to generate a unique filename."
        );
    }
}

// ================================================================
// -- FILE CREATION SERVICE --
// ================================================================

class CNTBFileCreationService {

    constructor(plugin) {
        this.plugin = plugin;
        this.app = plugin.app;
        this.filenameService = new CNTBFilenameService(this.app);
    }

    async ensureFolder(folderPath) {

        const normalized = normalizeFolder(folderPath);

        if (!normalized) {
            throw new Error("Destination folder cannot be empty.");
        }

        const segments = normalized.split("/");
        let current = "";

        for (const segment of segments) {

            if (!segment || segment === "." || segment === "..") {
                throw new Error("Invalid destination folder.");
            }

            current = current
                ? `${current}/${segment}`
                : segment;

            const existing = this.app.vault.getAbstractFileByPath(current);

            if (existing) {
                if (!(existing instanceof TFolder)) {
                    throw new Error(
                        `A file already occupies this folder path: ${current}`
                    );
                }

                continue;
            }

            try {
                await this.app.vault.createFolder(current);
            } catch (error) {

                // Another operation may have created this folder.
                const recovered =
                    this.app.vault.getAbstractFileByPath(current);

                if (!(recovered instanceof TFolder)) {
                    throw error;
                }
            }
        }

        return normalized;
    }

    async createFile(button) {

        if (!validateButton(button)) {
            throw new Error("Invalid button configuration.");
        }

        const folder = await this.ensureFolder(button.folder);

        // Retry collisions caused by simultaneous creation.
        for (let attempt = 0; attempt < 20; attempt++) {

            const path = await this.filenameService.getUniquePath(folder);

            try {

                const file = await this.app.vault.create(path, "");

                this.plugin.logger.log(
                    "FILE",
                    "File created successfully",
                    path
                );

                return file;

            } catch (error) {

                const recovered =
                    this.app.vault.getAbstractFileByPath(path);

                // The path was occupied by another creation.
                if (recovered) {
                    continue;
                }

                throw error;
            }
        }

        throw new Error(
            "Could not create a unique file after multiple attempts."
        );
    }
}

// ================================================================
// -- FILE OPENING SERVICE --
// ================================================================

class CNTBFileOpeningService {

    constructor(plugin) {
        this.plugin = plugin;
        this.app = plugin.app;
    }

    async open(file) {

        if (!(file instanceof TFile)) {
            throw new Error("Invalid Markdown file.");
        }

        // Create a new tab without replacing the current editor.
        const leaf = this.app.workspace.getLeaf("tab");

        await leaf.openFile(file);

        const editor = leaf.view.editor;

        if (editor) {
            editor.setCursor({
                line: 0,
                ch: 0
            });

            editor.focus();
        }

        this.plugin.logger.log(
            "WORKSPACE",
            "File opened",
            file.path
        );
    }
}

// ================================================================
// -- DOM UTILITIES --
// ================================================================

function findNewTabTarget(leaf) {

    if (!leaf || !leaf.view) return null;

    if (leaf.view.getViewType() !== "empty") {
        return null;
    }

    const root = leaf.containerEl;

    if (!root) return null;

    // Prefer the native empty-state content container.
    // Never replace or clear native controls.
    return (
        root.querySelector(".empty-state-content") ||
        root.querySelector(".empty-state")
    );
}

// ================================================================
// -- BUTTON RENDERER --
// ================================================================

class CNTBButtonRenderer {

    constructor(plugin) {
        this.plugin = plugin;
    }

    render(button) {

        const element = document.createElement("button");

        element.type = "button";
        element.className = "cntb-button";
        element.setAttribute("aria-label", button.name);
        element.setAttribute("title", button.name);

        const icon = document.createElement("span");
        icon.className = "cntb-icon";

        const label = document.createElement("span");
        label.className = "cntb-label";
        label.textContent = button.name;

        try {
            setIcon(
                icon,
                button.icon || "file-text"
            );
        } catch (error) {
            setIcon(icon, "file-text");
        }

        element.appendChild(icon);
        element.appendChild(label);

        element.addEventListener("click", async () => {

            if (element.disabled) return;

            element.disabled = true;

            try {

                const file =
                    await this.plugin.fileCreation.createFile(button);

                await this.plugin.fileOpening.open(file);

                new Notice(`Created: ${file.basename}`);

            } catch (error) {

                this.plugin.logger.error(
                    "BUTTON",
                    `Failed: ${button.name}`,
                    error
                );

                new Notice(
                    `Could not create file: ${error.message}`
                );

            } finally {
                element.disabled = false;
            }
        });

        return element;
    }

    createGroup(buttons) {

        const container = document.createElement("div");
        container.className = "cntb-container";
        container.dataset.cntb = "true";

        const divider = document.createElement("div");
        divider.className = "cntb-divider";
        divider.setAttribute("role", "separator");

        const group = document.createElement("div");
        group.className = "cntb-buttons";

        for (const button of buttons) {
            group.appendChild(this.render(button));
        }

        container.appendChild(divider);
        container.appendChild(group);

        return container;
    }
}

// ================================================================
// -- TAB DETECTION SERVICE --
// ================================================================

class CNTBTabDetectionService {

    constructor(plugin) {

        this.plugin = plugin;
        this.app = plugin.app;

        this.observer = null;
        this.scheduled = false;
        this.injected = new WeakMap();

        this.handleLayoutChange =
            this.handleLayoutChange.bind(this);
    }

    start() {

        this.app.workspace.on(
            "layout-change",
            this.handleLayoutChange
        );

        const workspaceContainer =
            this.app.workspace.containerEl;

        if (workspaceContainer) {

            this.observer = new MutationObserver(() => {
                this.scheduleScan();
            });

            this.observer.observe(
                workspaceContainer,
                {
                    childList: true,
                    subtree: true
                }
            );
        }

        this.scheduleScan();

        this.plugin.logger.log(
            "DETECTION",
            "Detection service started"
        );
    }

    handleLayoutChange() {
        this.scheduleScan();
    }

    scheduleScan() {

        if (this.scheduled) return;

        this.scheduled = true;

        queueMicrotask(() => {
            this.scheduled = false;
            this.scan();
        });
    }

    scan() {

        const leaves =
            this.app.workspace.getLeavesOfType("empty");

        for (const leaf of leaves) {
            this.inject(leaf);
        }

        this.plugin.logger.log(
            "DETECTION",
            `Scanned ${leaves.length} empty views`
        );
    }

    inject(leaf) {

        const target = findNewTabTarget(leaf);

        if (!target) {
            return;
        }

        const current = target.querySelector(
            ':scope > [data-cntb="true"]'
        );

        const enabledButtons =
            this.plugin.settings.buttons.filter(
                button => button.enabled
            );

        if (!enabledButtons.length) {
            if (current) current.remove();
            return;
        }

        // Prevent duplicate injection.
        if (current) {

            const oldIds = current.dataset.buttonIds || "";

            const newIds = enabledButtons
                .map(button => button.id)
                .join("|");

            if (oldIds === newIds) return;

            current.remove();
        }

        const group =
            this.plugin.renderer.createGroup(enabledButtons);

        group.dataset.buttonIds = enabledButtons
            .map(button => button.id)
            .join("|");

        target.appendChild(group);

        this.plugin.logger.log(
            "INJECTION",
            "Custom buttons injected"
        );
    }

    refresh() {
        this.scheduleScan();
    }

    stop() {

        if (this.observer) {
            this.observer.disconnect();
            this.observer = null;
        }

        this.app.workspace.off(
            "layout-change",
            this.handleLayoutChange
        );

        this.plugin.logger.log(
            "DETECTION",
            "Detection service stopped"
        );
    }
}

// ================================================================
// -- BUTTON EDITOR MODAL --
// ================================================================

class CNTBButtonEditor extends Modal {

    constructor(app, plugin, existing, onSave) {

        super(app);

        this.plugin = plugin;
        this.existing = existing;
        this.onSave = onSave;

        this.values = existing
            ? { ...existing }
            : {
                id: generateId(),
                name: "",
                folder: "",
                icon: "file-text",
                enabled: true
            };
    }

    onOpen() {

        const { contentEl } = this;

        contentEl.empty();
        contentEl.addClass("cntb-modal");

        contentEl.createEl("h2", {
            text: this.existing
                ? "Edit Custom Button"
                : "Add Custom Button"
        });

        new Setting(contentEl)
            .setName("Button Name")
            .setDesc("Text displayed on the New Tab button.")
            .addText(text => text
                .setPlaceholder("New Memo")
                .setValue(this.values.name)
                .onChange(value => {
                    this.values.name = value;
                })
            );

        new Setting(contentEl)
            .setName("Target Folder")
            .setDesc("Folder path relative to the active Vault.")
            .addText(text => text
                .setPlaceholder("Projects/Ideas")
                .setValue(this.values.folder)
                .onChange(value => {
                    this.values.folder = value;
                })
            );

        new Setting(contentEl)
            .setName("Icon")
            .setDesc("Obsidian Lucide icon identifier.")
            .addText(text => text
                .setPlaceholder("file-text")
                .setValue(this.values.icon)
                .onChange(value => {
                    this.values.icon = value;
                })
            );

        new Setting(contentEl)
            .setName("Enabled")
            .addToggle(toggle => toggle
                .setValue(this.values.enabled)
                .onChange(value => {
                    this.values.enabled = value;
                })
            );

        new Setting(contentEl)
            .addButton(button => button
                .setButtonText("Cancel")
                .onClick(() => this.close())
            )
            .addButton(button => button
                .setButtonText("Save")
                .setCta()
                .onClick(async () => {

                    const candidate = sanitizeButton(
                        this.values
                    );

                    if (!validateButton(candidate)) {
                        new Notice(
                            "Please enter a valid name and folder."
                        );
                        return;
                    }

                    if (
                        this.plugin.settings.buttons.some(
                            item =>
                                item.id !== candidate.id &&
                                item.id === candidate.id
                        )
                    ) {
                        new Notice("Duplicate button ID.");
                        return;
                    }

                    await this.onSave(candidate);

                    this.close();
                })
            );
    }

    onClose() {
        this.contentEl.empty();
    }
}

// ================================================================
// -- SETTINGS TAB --
// ================================================================

class CNTBSettingsTab extends PluginSettingTab {

    constructor(app, plugin) {
        super(app, plugin);
        this.plugin = plugin;
    }

    display() {

        const { containerEl } = this;

        containerEl.empty();

        containerEl.createEl("h2", {
            text: "Custom New Tab Buttons"
        });

        containerEl.createEl("p", {
            text: "Configure custom file creation buttons for your Obsidian Vault."
        });

        new Setting(containerEl)
            .setName("Debug Mode")
            .setDesc("Enable diagnostic logging in the developer console.")
            .addToggle(toggle => toggle
                .setValue(this.plugin.settings.debug)
                .onChange(async value => {
                    this.plugin.settings.debug = value;
                    await this.plugin.saveSettings();
                })
            );

        containerEl.createEl("h3", {
            text: "Configured Buttons"
        });

        const list = containerEl.createDiv({
            cls: "cntb-settings-list"
        });

        this.renderButtons(list);

        new Setting(containerEl)
            .setName("Add Button")
            .setDesc("Create a new custom file creation button.")
            .addButton(button => button
                .setButtonText("Add Button")
                .setCta()
                .onClick(() => {
                    new CNTBButtonEditor(
                        this.app,
                        this.plugin,
                        null,
                        async candidate => {
                            this.plugin.settings.buttons.push(
                                candidate
                            );

                            await this.plugin.saveSettings();
                            this.display();
                        }
                    ).open();
                })
            );

        new Setting(containerEl)
            .setName("Restore Defaults")
            .setDesc("Replace the current configuration with the original three example buttons.")
            .addButton(button => button
                .setButtonText("Restore Defaults")
                .onClick(() => {

                    const confirmed = window.confirm(
                        "Restore default buttons? Your current button configuration will be replaced."
                    );

                    if (!confirmed) return;

                    this.plugin.settings.buttons =
                        DEFAULT_BUTTONS.map(item => ({
                            ...item
                        }));

                    this.plugin.saveSettings();
                    this.display();
                })
            );

        new Setting(containerEl)
            .setName("Refresh New Tab")
            .setDesc("Refresh custom button groups in all detected New Tab views.")
            .addButton(button => button
                .setButtonText("Refresh")
                .onClick(() => {
                    this.plugin.detector.refresh();
                    new Notice("New Tab detection refreshed.");
                })
            );
    }

    renderButtons(list) {

        const buttons = this.plugin.settings.buttons;

        if (!buttons.length) {
            list.createEl("p", {
                text: "No custom buttons configured."
            });
            return;
        }

        buttons.forEach((item, index) => {

            const row = list.createDiv({
                cls: "cntb-settings-item"
            });

            const info = row.createDiv({
                cls: "cntb-settings-info"
            });

            info.createEl("div", {
                cls: "cntb-settings-name",
                text: item.name
            });

            info.createEl("div", {
                cls: "cntb-settings-folder",
                text: item.folder
            });

            const actions = row.createDiv({
                cls: "cntb-settings-actions"
            });

            const up = actions.createEl("button", {
                text: "↑",
                attr: {
                    "aria-label": `Move ${item.name} up`,
                    "title": "Move up"
                }
            });

            up.disabled = index === 0;

            up.addEventListener("click", async () => {
                if (index === 0) return;

                [buttons[index - 1], buttons[index]] =
                    [buttons[index], buttons[index - 1]];

                await this.plugin.saveSettings();
                this.display();
            });

            const down = actions.createEl("button", {
                text: "↓",
                attr: {
                    "aria-label": `Move ${item.name} down`,
                    "title": "Move down"
                }
            });

            down.disabled = index === buttons.length - 1;

            down.addEventListener("click", async () => {
                if (index >= buttons.length - 1) return;

                [buttons[index], buttons[index + 1]] =
                    [buttons[index + 1], buttons[index]];

                await this.plugin.saveSettings();
                this.display();
            });

            const edit = actions.createEl("button", {
                text: "Edit",
                attr: {
                    "aria-label": `Edit ${item.name}`
                }
            });

            edit.addEventListener("click", () => {

                new CNTBButtonEditor(
                    this.app,
                    this.plugin,
                    item,
                    async candidate => {

                        const position = buttons.findIndex(
                            button => button.id === item.id
                        );

                        if (position !== -1) {
                            buttons[position] = candidate;
                        }

                        await this.plugin.saveSettings();
                        this.display();
                    }
                ).open();
            });

            const remove = actions.createEl("button", {
                text: "Delete",
                attr: {
                    "aria-label": `Delete ${item.name}`
                }
            });

            remove.addEventListener("click", async () => {

                const confirmed = window.confirm(
                    `Delete button "${item.name}"? Existing files and folders will not be deleted.`
                );

                if (!confirmed) return;

                this.plugin.settings.buttons =
                    buttons.filter(
                        button => button.id !== item.id
                    );

                await this.plugin.saveSettings();
                this.display();
            });
        });
    }
}

// ================================================================
// -- MAIN PLUGIN --
// ================================================================

class CustomNewTabButtonsPlugin extends Plugin {

    async onload() {

        this.logger = new CNTBLogger(this);

        this.settings = validateSettings(
            await this.loadData()
        );

        this.fileCreation =
            new CNTBFileCreationService(this);

        this.fileOpening =
            new CNTBFileOpeningService(this);

        this.renderer =
            new CNTBButtonRenderer(this);

        this.detector =
            new CNTBTabDetectionService(this);

        this.addSettingTab(
            new CNTBSettingsTab(this.app, this)
        );

        this.registerCommands();

        this.detector.start();

        this.logger.log(
            "MAIN",
            `Initialized version ${PLUGIN_VERSION}`
        );

        console.info(
            `[${PLUGIN_NAME}] Initialized v${PLUGIN_VERSION}`
        );
    }

    registerCommands() {

        this.addCommand({
            id: "open-custom-button-settings",
            name: "Open Custom New Tab Buttons settings",
            callback: () => {
                this.app.setting.open();
                this.app.setting.openTabById(
                    this.manifest.id
                );
            }
        });

        this.addCommand({
            id: "refresh-custom-new-tab-buttons",
            name: "Refresh Custom New Tab Buttons",
            callback: () => {
                this.detector.refresh();
                new Notice("Custom buttons refreshed.");
            }
        });

        this.addCommand({
            id: "create-file-from-custom-button",
            name: "Create file using a custom button",
            callback: async () => {

                const enabled = this.settings.buttons.filter(
                    button => button.enabled
                );

                if (!enabled.length) {
                    new Notice("No enabled custom buttons.");
                    return;
                }

                const button = enabled[0];

                try {
                    const file =
                        await this.fileCreation.createFile(button);

                    await this.fileOpening.open(file);

                    new Notice(`Created: ${file.basename}`);

                } catch (error) {
                    this.logger.error(
                        "COMMAND",
                        "File creation failed",
                        error
                    );

                    new Notice(error.message);
                }
            }
        });
    }

    async saveSettings() {

        this.settings = validateSettings(this.settings);

        await this.saveData(this.settings);

        if (this.detector) {
            this.detector.refresh();
        }

        this.logger.log(
            "SETTINGS",
            "Configuration saved"
        );
    }

    onunload() {

        if (this.detector) {
            this.detector.stop();
        }

        console.info(
            `[${PLUGIN_NAME}] Unloaded v${PLUGIN_VERSION}`
        );
    }
}

// ================================================================
// -- MODULE EXPORT --
// ================================================================

module.exports = CustomNewTabButtonsPlugin;
module.exports.default = CustomNewTabButtonsPlugin;
