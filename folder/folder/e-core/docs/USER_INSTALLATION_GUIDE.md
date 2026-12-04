# EMRPS Installation Guide

**For Windows users who want to install and open EMRPS without using Python or command windows.**

> **Installer availability:** The installer has not been created yet. This guide describes the steps to use once you receive the official `EMRPS-Setup` installer. Do not try to install the development project folder. The app installer will be prepared after the EMRPS icon is added and the release is approved.

## Before you install

Make sure you have:

- A Windows computer.
- **Outlook Classic** installed and set up with the email account you plan to use. EMRPS does not send through the new Outlook app.
- The official EMRPS installer file from your organization, named something like `EMRPS-Setup-0.1.0-beta.1.exe`.

You do **not** need to install Python, open PowerShell, or type commands.

## Install EMRPS

1. Find the installer file you received. It is usually in your **Downloads** folder.
2. Double-click the file whose name begins with `EMRPS-Setup` and ends with `.exe`.
3. If Windows asks whether you want to allow the installer to make changes, check that the app name is EMRPS and that you received the file from a trusted source. Then choose **Yes** to continue.
4. Follow the installer screens. The suggested folder is fine for most users. Choose **Install**, wait for it to finish, then choose **Finish**.
5. Open **EMRPS** from the Windows Start menu. If you selected the desktop shortcut option during installation, you can double-click the EMRPS icon on your desktop instead.
6. If Outlook asks you to choose or confirm an email account, select the account you use for work.

## Your files and settings

EMRPS keeps your saved templates, merge workbooks, preferences, and sending logs separate from the application. Uninstalling EMRPS does not intentionally remove this data. To find the data folder, open File Explorer, click its address bar, type `%LOCALAPPDATA%\EMRPS`, and press Enter.

Keep a backup of any templates or workbooks you cannot easily replace. Before changing computers, copy your saved `.emrps` templates and `.xlsx` workbooks to a safe location.

## If something goes wrong

- **The installer will not open:** Make sure the download finished and the file ends in `.exe`. Ask your IT support person if your organization blocks application installs.
- **EMRPS cannot find Outlook or an account:** Open Outlook Classic, finish signing in, then close and reopen EMRPS.
- **You only have the new Outlook app:** Ask your IT support person to install or enable Outlook Classic. EMRPS requires Classic Outlook.
- **Windows says access is denied:** Contact your IT support person. Do not move program files or change Windows security settings yourself.
- **You need help:** Send your support person a screenshot of the message and tell them what you clicked immediately before it appeared.

---

The release installer link will be added here when the icon is supplied and the installer is approved and built.
