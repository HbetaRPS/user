/*
========================================================================
GASPAR LINK VISUAL
VERSION: 1.0.0
AUTHOR: Hamilton R. Betancourt
AGENT: ChatGPT OpenAI
PLATFORM: Windows / Obsidian Desktop
========================================================================

PURPOSE:
Identify and visually distinguish:
- JUNCTION
- SYMLINK
- HARDLINK
- SHORTCUT
- STANDARD
- UNKNOWN

CSS is loaded from the plugin's own styles.css.
No external theme dependency.

========================================================================
*/

const {
    Plugin,
    ItemView,
    PluginSettingTab,
    Setting,
    setIcon,
    Notice
} = require("obsidian");

const fs = require("fs");
const path = require("path");
const os = require("os");
const { execFileSync } = require("child_process");

const VIEW_TYPE = "gaspar-link-visual-properties";

const LINK_TYPES = {
    JUNCTION: {
        label: "JUNCTION",
        icon: "folder",
        color: "#579BCB",
        description: "NTFS directory junction."
    },
    SYMLINK: {
        label: "SYMLINK",
        icon: "folder-symlink",
        color: "#35B8A8",
        description: "Windows symbolic link."
    },
    HARDLINK: {
        label: "HARDLINK",
        icon: "files",
        color: "#D69E36",
        description: "File sharing the same physical identity."
    },
    SHORTCUT: {
        label: "SHORTCUT",
        icon: "external-link",
        color: "#A98BD7",
        description: "Windows Shell Link (.lnk)."
    },
    STANDARD: {
        label: "STANDARD",
        icon: "file",
        color: "#9299A3",
        description: "Ordinary filesystem object."
    },
    UNKNOWN: {
        label: "UNKNOWN",
        icon: "circle-help",
        color: "#E07878",
        description: "Link type could not be confirmed."
    }
};

const DEFAULT_SETTINGS = {
    visualMode: "native",
    showBadges: true,
    showIcons: true,
    detectJunction: true,
    detectSymlink: true,
    detectHardlink: true,
    detectShortcut: true,
    scanOnStartup: true
};

/* =====================================================================
   FILESYSTEM DETECTOR
===================================================================== */

class LinkDetector {

    constructor(plugin) {
        this.plugin = plugin;
        this.records = new Map();
    }

    isWindows() {
        return os.platform() === "win32";
    }

    normalize(filePath) {
        return path.resolve(filePath).toLowerCase();
    }

    isShortcut(filePath) {
        if (path.extname(filePath).toLowerCase() !== ".lnk") {
            return false;
        }

        try {
            const fd = fs.openSync(filePath, "r");
            const buffer = Buffer.alloc(20);

            try {
                fs.readSync(fd, buffer, 0, 20, 0);
            } finally {
                fs.closeSync(fd);
            }

            const expected = Buffer.from([
                0x4C, 0x00, 0x00, 0x00,
                0x01, 0x14, 0x02, 0x00,
                0x00, 0x00, 0x00, 0x00,
                0xC0, 0x00, 0x00, 0x00,
                0x00, 0x00, 0x00, 0x46
            ]);

            return buffer.equals(expected);
        } catch {
            return false;
        }
    }

    getReparseType(filePath) {
        if (!this.isWindows()) return null;

        try {
            const output = execFileSync(
                "fsutil.exe",
                ["reparsepoint", "query", filePath],
                {
                    encoding: "utf8",
                    windowsHide: true,
                    timeout: 3000,
                    stdio: ["ignore", "pipe", "pipe"]
                }
            );

            const match = output.match(
                /Tag value:\s*0x([0-9a-f]+)/i
            );

            if (!match) return null;

            const tag = parseInt(match[1], 16);

            if (tag === 0xA0000003) return "JUNCTION";
            if (tag === 0xA000000C) return "SYMLINK";

            return "UNKNOWN";

        } catch {
            return null;
        }
    }

    getIdentity(stats) {
        if (
            typeof stats.dev !== "number" ||
            typeof stats.ino !== "number" ||
            stats.ino === 0
        ) {
            return null;
        }

        return `${stats.dev}:${stats.ino}`;
    }

    classify(filePath, stats, hardlinkGroups) {

        if (
            this.plugin.settings.detectShortcut &&
            this.isShortcut(filePath)
        ) {
            return "SHORTCUT";
        }

        if (stats.isSymbolicLink()) {

            const type = this.getReparseType(filePath);

            if (type === "JUNCTION" &&
                this.plugin.settings.detectJunction) {
                return "JUNCTION";
            }

            if (type === "SYMLINK" &&
                this.plugin.settings.detectSymlink) {
                return "SYMLINK";
            }

            return "UNKNOWN";
        }

        if (
            stats.isFile() &&
            this.plugin.settings.detectHardlink
        ) {
            const identity = this.getIdentity(stats);

            if (stats.nlink > 1 && identity) {
                return "HARDLINK";
            }
        }

        return "STANDARD";
    }

    scan() {

        this.records.clear();

        const basePath = this.plugin.app.vault.adapter.basePath;

        if (!basePath || !fs.existsSync(basePath)) {
            throw new Error("Vault filesystem path unavailable.");
        }

        const files = [];
        const hardlinkGroups = new Map();

        const walk = (directory) => {

            let entries;

            try {
                entries = fs.readdirSync(directory, {
                    withFileTypes: true
                });
            } catch {
                return;
            }

            for (const entry of entries) {

                const fullPath = path.join(directory, entry.name);

                let stats;

                try {
                    stats = fs.lstatSync(fullPath);
                } catch {
                    continue;
                }

                if (stats.isSymbolicLink()) {
                    files.push({ fullPath, stats });
                    continue;
                }

                files.push({ fullPath, stats });

                if (stats.isDirectory()) {
                    walk(fullPath);
                }

                if (stats.isFile() && stats.nlink > 1) {

                    const identity = this.getIdentity(stats);

                    if (identity) {

                        if (!hardlinkGroups.has(identity)) {
                            hardlinkGroups.set(identity, []);
                        }

                        hardlinkGroups.get(identity).push(fullPath);
                    }
                }
            }
        };

        walk(basePath);

        for (const item of files) {

            const type = this.classify(
                item.fullPath,
                item.stats,
                hardlinkGroups
            );

            const relative = path.relative(
                basePath,
                item.fullPath
            ).split(path.sep).join("/");

            const identity = this.getIdentity(item.stats);

            const record = {
                path: relative,
                type,
                target: null,
                identity,
                linkCount: item.stats.nlink || 1,
                isDirectory: item.stats.isDirectory(),
                size: item.stats.size
            };

            if (
                type === "SYMLINK" ||
                type === "JUNCTION"
            ) {
                try {
                    record.target = fs.readlinkSync(
                        item.fullPath
                    );
                } catch {
                    record.target = "Unavailable";
                }
            }

            if (type === "SHORTCUT") {
                record.target = "Windows Shortcut";
            }

            if (type === "HARDLINK" && identity) {
                record.relatedPaths =
                    hardlinkGroups.get(identity) || [];
            }

            this.records.set(relative, record);
        }

        return this.records;
    }

    getRecord(relativePath) {
        return this.records.get(relativePath);
    }
}

/* =====================================================================
   PROPERTIES PANEL
===================================================================== */

class LinkPropertiesView extends ItemView {

    constructor(leaf, plugin) {
        super(leaf);
        this.plugin = plugin;
    }

    getViewType() {
        return VIEW_TYPE;
    }

    getDisplayText() {
        return "GASPAR LINK PROPERTIES";
    }

    getIcon() {
        return "network";
    }

    async onOpen() {
        this.renderEmpty();
    }

    renderEmpty() {

        const root = this.containerEl.children[1];
        root.empty();
        root.addClass("glv-properties");

        root.createEl("h3", {
            text: "GASPAR LINK VISUAL"
        });

        root.createEl("p", {
            text: "Select a detected filesystem object to inspect its properties."
        });
    }

    renderRecord(record) {

        const root = this.containerEl.children[1];
        root.empty();
        root.addClass("glv-properties");

        const info = LINK_TYPES[record.type];

        const heading = root.createDiv({
            cls: "glv-property-heading"
        });

        const icon = heading.createSpan({
            cls: "glv-large-icon"
        });

        setIcon(icon, info.icon);

        heading.createDiv({
            text: record.path,
            cls: "glv-property-title"
        });

        const badge = root.createDiv({
            text: info.label,
            cls: "glv-badge glv-" +
                record.type.toLowerCase()
        });

        root.createEl("p", {
            text: info.description,
            cls: "glv-description"
        });

        const table = root.createEl("table", {
            cls: "glv-property-table"
        });

        const addRow = (name, value) => {

            const row = table.createEl("tr");

            row.createEl("td", { text: name });

            row.createEl("td", {
                text: String(value ?? "Unavailable")
            });
        };

        addRow("TYPE", record.type);
        addRow(
            "OBJECT",
            record.isDirectory ? "DIRECTORY" : "FILE"
        );
        addRow("TARGET", record.target);
        addRow("FILE ID", record.identity);
        addRow("LINK COUNT", record.linkCount);
        addRow("SIZE", record.size);

        if (record.relatedPaths) {

            root.createEl("h4", {
                text: "SHARED FILE REFERENCES"
            });

            const list = root.createEl("ul");

            for (const related of record.relatedPaths) {
                list.createEl("li", {
                    text: path.basename(related)
                });
            }
        }
    }
}

/* =====================================================================
   FILE EXPLORER VISUALIZATION
===================================================================== */

class ExplorerVisualizer {

    constructor(plugin) {
        this.plugin = plugin;
        this.observer = null;
    }

    start() {

        const explorer =
            this.plugin.app.workspace.containerEl;

        this.observer = new MutationObserver(() => {
            this.refresh();
        });

        this.observer.observe(explorer, {
            childList: true,
            subtree: true
        });

        this.plugin.register(() => {
            this.observer.disconnect();
        });

        this.refresh();
    }

    refresh() {

        const container =
            this.plugin.app.workspace.containerEl;

        const nodes = container.querySelectorAll(
            ".nav-file-title[data-path], .nav-folder-title[data-path]"
        );

        for (const node of nodes) {

            const relative = node.getAttribute("data-path");

            if (!relative) continue;

            const record =
                this.plugin.detector.getRecord(relative);

            if (!record) continue;

            const info = LINK_TYPES[record.type];

            node.classList.add("glv-item");
            node.classList.remove(
                "glv-junction",
                "glv-symlink",
                "glv-hardlink",
                "glv-shortcut",
                "glv-unknown",
                "glv-standard"
            );

            node.classList.add(
                "glv-" + record.type.toLowerCase()
            );

            node.style.setProperty(
                "--glv-color",
                info.color
            );

            let badge = node.querySelector(".glv-badge");

            if (!this.plugin.settings.showBadges) {
                if (badge) badge.remove();
                continue;
            }

            if (!badge) {
                badge = node.createSpan({
                    cls: "glv-badge"
                });
            }

            badge.textContent = info.label;
            badge.title = info.description;

            if (!this.plugin.settings.showIcons) {
                badge.classList.add("glv-text-only");
            } else {
                badge.classList.remove("glv-text-only");
            }

            if (this.plugin.settings.showIcons) {
                badge.dataset.icon = info.icon;
            }
        }
    }

    stop() {
        if (this.observer) {
            this.observer.disconnect();
        }
    }
}

/* =====================================================================
   SETTINGS
===================================================================== */

class LinkVisualSettings extends PluginSettingTab {

    constructor(app, plugin) {
        super(app, plugin);
        this.plugin = plugin;
    }

    display() {

        const { containerEl } = this;

        containerEl.empty();

        containerEl.createEl("h2", {
            text: "GASPAR LINK VISUAL"
        });

        new Setting(containerEl)
            .setName("Visual mode")
            .setDesc("Choose the plugin appearance.")
            .addDropdown(dropdown => dropdown
                .addOptions({
                    native: "GASPAR Native",
                    adaptive: "Theme Adaptive",
                    legacy: "Legacy Compatible"
                })
                .setValue(this.plugin.settings.visualMode)
                .onChange(async value => {
                    this.plugin.settings.visualMode = value;
                    await this.plugin.saveSettings();
                    this.plugin.applyStyles();
                })
            );

        const toggles = [
            ["showBadges", "Show type labels"],
            ["showIcons", "Show type icons"],
            ["detectJunction", "Detect Junctions"],
            ["detectSymlink", "Detect Symlinks"],
            ["detectHardlink", "Detect Hard Links"],
            ["detectShortcut", "Detect Windows Shortcuts"],
            ["scanOnStartup", "Scan on startup"]
        ];

        for (const [key, label] of toggles) {

            new Setting(containerEl)
                .setName(label)
                .addToggle(toggle => toggle
                    .setValue(this.plugin.settings[key])
                    .onChange(async value => {
                        this.plugin.settings[key] = value;
                        await this.plugin.saveSettings();
                        this.plugin.scanVault();
                    })
                );
        }

        new Setting(containerEl)
            .setName("Scan Vault")
            .setDesc("Inspect filesystem objects again.")
            .addButton(button => button
                .setButtonText("SCAN NOW")
                .setCta()
                .onClick(() => this.plugin.scanVault())
            );
    }
}

/* =====================================================================
   MAIN PLUGIN
===================================================================== */

module.exports = class GasparLinkVisual extends Plugin {

    async onload() {

        this.settings = Object.assign(
            {},
            DEFAULT_SETTINGS,
            await this.loadData()
        );

        this.detector = new LinkDetector(this);

        this.injectStyles();

        this.addSettingTab(
            new LinkVisualSettings(this.app, this)
        );

        this.addCommand({
            id: "scan-filesystem-links",
            name: "Scan filesystem links",
            callback: () => this.scanVault()
        });

        this.addCommand({
            id: "show-link-properties",
            name: "Show link properties",
            callback: () => this.showProperties()
        });

        this.addRibbonIcon(
            "network",
            "GASPAR LINK VISUAL",
            () => this.showProperties()
        );

        this.addStatusBarItem().setText(
            "GASPAR LINK VISUAL"
        );

        this.registerView(
            VIEW_TYPE,
            leaf => new LinkPropertiesView(leaf, this)
        );

        this.app.workspace.onLayoutReady(() => {

            if (this.settings.scanOnStartup) {
                this.scanVault();
            }

            this.visualizer = new ExplorerVisualizer(this);
            this.visualizer.start();
        });
    }

    async saveSettings() {
        await this.saveData(this.settings);
    }

    scanVault() {

        try {

            if (os.platform() !== "win32") {
                new Notice(
                    "GASPAR LINK VISUAL: Windows is required for full detection."
                );
                return;
            }

            this.detector.scan();

            if (this.visualizer) {
                this.visualizer.refresh();
            }

            const counts = {};

            for (const record of this.detector.records.values()) {
                counts[record.type] =
                    (counts[record.type] || 0) + 1;
            }

            const summary = Object.entries(counts)
                .map(([type, count]) => `${type}: ${count}`)
                .join(" | ");

            new Notice(
                `GASPAR LINK VISUAL: Scan complete. ${summary}`
            );

        } catch (error) {

            console.error(
                "GASPAR LINK VISUAL:",
                error
            );

            new Notice(
                `GASPAR LINK VISUAL ERROR: ${error.message}`
            );
        }
    }

    async showProperties() {

        let leaf = this.app.workspace.getLeavesOfType(
            VIEW_TYPE
        )[0];

        if (!leaf) {
            leaf = this.app.workspace.getRightLeaf(false);

            await leaf.setViewState({
                type: VIEW_TYPE,
                active: true
            });
        }

        this.app.workspace.revealLeaf(leaf);

        const view = leaf.view;

        const activeFile =
            this.app.workspace.getActiveFile();

        if (!activeFile) {
            view.renderEmpty();
            return;
        }

        const record =
            this.detector.getRecord(activeFile.path);

        if (record) {
            view.renderRecord(record);
        } else {
            view.renderEmpty();
        }
    }

    injectStyles() {

        const cssPath = path.join(
            this.manifest.dir,
            "styles.css"
        );

        try {
            const css = fs.readFileSync(cssPath, "utf8");

            const style = document.createElement("style");

            style.id = "gaspar-link-visual-styles";
            style.textContent = css;

            document.head.appendChild(style);

            this.register(() => style.remove());

        } catch (error) {

            console.error(
                "GASPAR LINK VISUAL: CSS loading failed.",
                error
            );

            new Notice(
                "GASPAR LINK VISUAL: styles.css could not be loaded."
            );
        }
    }

    applyStyles() {

        const style = document.getElementById(
            "gaspar-link-visual-styles"
        );

        if (style) {
            style.dataset.mode = this.settings.visualMode;
        }

        if (this.visualizer) {
            this.visualizer.refresh();
        }
    }

    async onunload() {

        this.app.workspace
            .getLeavesOfType(VIEW_TYPE)
            .forEach(leaf => leaf.detach());

        if (this.visualizer) {
            this.visualizer.stop();
        }

        const style = document.getElementById(
            "gaspar-link-visual-styles"
        );

        if (style) style.remove();
    }
};