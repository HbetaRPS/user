
/* =============================================================================
   SCRIPT NAME: main.js
   SCRIPT VERSION: v1.0.0
   PROJECT: GASPAR OS
   COMPONENT: CALENDAR ALARM ENGINE

   PURPOSE:
   Monitor existing Obsidian Calendar Event notes and display an alarm popup
   when the Windows system clock matches the event date and startTime.

   SOURCE:
   - Events/

   FRONTMATTER:
   - title
   - date
   - startTime
   - allDay
   - completed

   RULES:
   - No database.
   - No persistent event registry.
   - No advance notifications.
   - No missed-event recovery.
   - No modification of event notes.
   - One popup per matching clock minute.

   ============================================================================= */

const {
    Plugin,
    Modal,
    Setting
} = require("obsidian");

const DEFAULT_SETTINGS = {
    eventsFolder: "Events"
};


// =============================================================================
// -- ALARM POPUP
// =============================================================================

class GasparAlarmModal extends Modal {

    constructor(app, events) {
        super(app);

        this.events = events;
    }

    onOpen() {

        const { contentEl } = this;

        contentEl.empty();
        contentEl.addClass("gaspar-alarm-modal");

        contentEl.createEl("div", {
            cls: "gaspar-alarm-header",
            text: "GASPAR CALENDAR ALARM"
        });

        contentEl.createEl("h2", {
            text: "Scheduled Event"
        });

        contentEl.createEl("p", {
            cls: "gaspar-alarm-description",
            text: "The system clock matches the following calendar event."
        });

        const eventContainer = contentEl.createDiv({
            cls: "gaspar-alarm-events"
        });

        for (const event of this.events) {

            const card = eventContainer.createDiv({
                cls: "gaspar-alarm-event"
            });

            card.createEl("h3", {
                text: event.title
            });

            card.createEl("div", {
                cls: "gaspar-alarm-time",
                text: `${event.date} · ${event.startTime}`
            });

            const openButton = card.createEl("button", {
                text: "Open Original Note",
                cls: "mod-cta gaspar-alarm-open"
            });

            openButton.addEventListener("click", async () => {

                const leaf = this.app.workspace.getLeaf(false);

                await leaf.openFile(event.file);

                this.close();
            });
        }

        const footer = contentEl.createDiv({
            cls: "gaspar-alarm-footer"
        });

        const dismissButton = footer.createEl("button", {
            text: "Dismiss"
        });

        dismissButton.addEventListener("click", () => {
            this.close();
        });
    }

    onClose() {
        this.contentEl.empty();
    }
}


// =============================================================================
// -- MAIN PLUGIN
// =============================================================================

module.exports = class GasparCalendarAlarm extends Plugin {

    async onload() {

        console.log(
            "GASPAR Calendar Alarm v1.0.0 loaded."
        );

        await this.loadSettings();

        this.lastCheckedMinute = null;

        this.addSettingTab(
            new GasparAlarmSettings(this.app, this)
        );

        this.addCommand({
            id: "test-calendar-alarm",
            name: "Test calendar alarm",
            callback: () => {

                new GasparAlarmModal(this.app, [{
                    title: "GASPAR Alarm Test",
                    date: this.getLocalDate(),
                    startTime: this.getLocalTime(),
                    file: this.getTestFile()
                }]).open();

            }
        });

        // -- Clock monitor

        this.clockInterval = window.setInterval(
            () => this.checkCalendarEvents(),
            1000
        );

        // Check immediately when the plugin loads.
        this.checkCalendarEvents();
    }


    onunload() {

        if (this.clockInterval) {
            window.clearInterval(this.clockInterval);
        }

        console.log(
            "GASPAR Calendar Alarm unloaded."
        );
    }


    // =========================================================================
    // -- SETTINGS
    // =========================================================================

    async loadSettings() {

        this.settings = Object.assign(
            {},
            DEFAULT_SETTINGS,
            await this.loadData()
        );
    }


    async saveSettings() {

        await this.saveData(this.settings);
    }


    // =========================================================================
    // -- SYSTEM CLOCK
    // =========================================================================

    getLocalDate() {

        const now = new Date();

        const year = now.getFullYear();

        const month = String(
            now.getMonth() + 1
        ).padStart(2, "0");

        const day = String(
            now.getDate()
        ).padStart(2, "0");

        return `${year}-${month}-${day}`;
    }


    getLocalTime() {

        const now = new Date();

        const hours = String(
            now.getHours()
        ).padStart(2, "0");

        const minutes = String(
            now.getMinutes()
        ).padStart(2, "0");

        return `${hours}:${minutes}`;
    }


    // =========================================================================
    // -- FRONTMATTER NORMALIZATION
    // =========================================================================

    normalizeDate(value) {

        if (!value) return null;

        if (value instanceof Date && !isNaN(value)) {

            const year = value.getFullYear();

            const month = String(
                value.getMonth() + 1
            ).padStart(2, "0");

            const day = String(
                value.getDate()
            ).padStart(2, "0");

            return `${year}-${month}-${day}`;
        }

        const text = String(value).trim();

        const match = text.match(
            /^(\d{4})-(\d{2})-(\d{2})$/
        );

        if (!match) return null;

        return text;
    }


    normalizeTime(value) {

        if (!value) return null;

        const text = String(value).trim();

        const match = text.match(
            /^([01]\d|2[0-3]):([0-5]\d)$/
        );

        if (!match) return null;

        return text;
    }


    isTrue(value) {

        return (
            value === true ||
            String(value).toLowerCase() === "true"
        );
    }


    // =========================================================================
    // -- EVENT SCANNER
    // =========================================================================

    getMatchingEvents() {

        const today = this.getLocalDate();

        const currentTime = this.getLocalTime();

        const folder = this.settings.eventsFolder
            .replace(/\\/g, "/")
            .replace(/^\/+|\/+$/g, "");

        const files = this.app.vault.getMarkdownFiles();

        const matches = [];

        for (const file of files) {

            // -- Restrict scanning to Events/

            if (
                !file.path.startsWith(folder + "/")
            ) {
                continue;
            }

            const cache =
                this.app.metadataCache.getFileCache(file);

            if (!cache || !cache.frontmatter) {
                continue;
            }

            const fm = cache.frontmatter;

            // -- Ignore completed and all-day events

            if (this.isTrue(fm.completed)) {
                continue;
            }

            if (this.isTrue(fm.allDay)) {
                continue;
            }

            const eventDate = this.normalizeDate(fm.date);

            const eventTime = this.normalizeTime(fm.startTime);

            // -- Exact clock matching

            if (
                eventDate !== today ||
                eventTime !== currentTime
            ) {
                continue;
            }

            matches.push({
                title: fm.title
                    ? String(fm.title)
                    : file.basename,

                date: eventDate,

                startTime: eventTime,

                file: file
            });
        }

        return matches;
    }


    // =========================================================================
    // -- CLOCK MONITOR
    // =========================================================================

    checkCalendarEvents() {

        const now = new Date();

        const today = this.getLocalDate();

        const currentTime = this.getLocalTime();

        const minuteKey = `${today}_${currentTime}`;

        // -- Temporary clock-minute guard.
        // -- No event IDs or persistent tracking.

        if (
            this.lastCheckedMinute === minuteKey
        ) {
            return;
        }

        this.lastCheckedMinute = minuteKey;

        const matches = this.getMatchingEvents();

        if (!matches.length) {
            return;
        }

        console.log(
            `GASPAR ALARM: ${matches.length} event(s) matched ${minuteKey}`
        );

        new GasparAlarmModal(
            this.app,
            matches
        ).open();
    }


    // =========================================================================
    // -- TEST SUPPORT
    // =========================================================================

    getTestFile() {

        const files = this.app.vault.getMarkdownFiles();

        return files[0];
    }

};


// =============================================================================
// -- SETTINGS TAB
// =============================================================================

class GasparAlarmSettings extends require("obsidian").PluginSettingTab {

    constructor(app, plugin) {

        super(app, plugin);

        this.plugin = plugin;
    }

    display() {

        const { containerEl } = this;

        containerEl.empty();

        containerEl.createEl("h2", {
            text: "GASPAR Calendar Alarm"
        });

        containerEl.createEl("p", {
            text: "Configure the folder containing your existing Calendar Event notes."
        });

        new Setting(containerEl)
            .setName("Events folder")
            .setDesc("Vault-relative path to your existing calendar notes.")
            .addText(text => text
                .setPlaceholder("Events")
                .setValue(this.plugin.settings.eventsFolder)
                .onChange(async value => {

                    this.plugin.settings.eventsFolder =
                        value.trim() || "Events";

                    await this.plugin.saveSettings();

                }));

        new Setting(containerEl)
            .setName("Test alarm")
            .setDesc("Display a test popup.")
            .addButton(button => button
                .setButtonText("Test Popup")
                .onClick(() => {

                    const file =
                        this.plugin.getTestFile();

                    if (!file) return;

                    new GasparAlarmModal(
                        this.app,
                        [{
                            title: "GASPAR Alarm Test",
                            date: this.plugin.getLocalDate(),
                            startTime: this.plugin.getLocalTime(),
                            file
                        }]
                    ).open();

                }));
    }
}
