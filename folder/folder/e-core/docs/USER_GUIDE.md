# EMRPS User Guide

**A step-by-step guide for preparing and sending messages with Excel and Outlook Classic.**

EMRPS sends one email for each selected Excel row. Before sending, review the preview carefully. When you confirm sending, real messages are sent through Outlook.

## 1. Get your message ready

EMRPS has two places to work on the same saved template:

- **Workbook & template** is the main screen. It contains the workbook and template controls.
- **Full-size Template editor** gives you more room to edit that same template.

You can use either editor to create, open, edit, or save a template. They are two views of the same template; you do not need to save two copies.

1. Open the **Workbook & template** tab or the **Full-size Template editor** tab.
2. Choose **New** for a blank template, or **Open** to select an existing `.emrps` file.
3. Enter the subject. You can include a field from Excel by putting its header in braces, for example `Hello {First Name}`.
4. Write the message in the visual editor. Use the formatting buttons for font, size, bold, color, highlight, and other available formatting. You can copy formatted text from Outlook or Word and paste it directly into the visual editor.
5. Add Outlook categories if needed. Separate category names with commas.
6. Choose **Save** or **Save As…**. Save the template somewhere you can find again.

A template holds the subject and message body. It does not choose which people receive the email.

## 2. Prepare your Excel merge workbook

A merge workbook is a regular Excel file (`.xlsx`). The **header** is the name at the top of a column. A **mergefield** is a header that you insert into your template inside braces, such as `{First Name}`. Each filled row represents one message.

1. In **Workbook & template**, choose **Create new merge** to save a new blank workbook, or choose **Select workbook** to use an existing one. EMRPS creates the workbook with the columns needed by the current template.
2. Open the workbook in Excel. The column names in the first row are called **headers**. Keep the recipient header names exactly as shown:
   - `TO:` — required. At least one email address must be present for every row you want to send.
   - `CC:` — optional.
   - `BCC:` — optional.
3. Put the message information below the headers, one record per row. If the template uses `{First Name}`, include a header named `First Name` and put each person's name under it. Header matching ignores capitalization.
4. You can add any additional headers you need and use them as mergefields in the template. For example, a column named `Case Number` can be used as `{Case Number}`.
5. `Subject:` is optional. If a row has a subject, EMRPS uses it for that row; if blank, the template's subject is used.
6. Save and close the workbook in Excel before selecting or refreshing it in EMRPS. The workbook is a regular Excel file you can edit normally.

Example: the `First Name` header matches `{First Name}` in your template. Each row below it supplies that person's value.

| TO: | CC: | BCC: | First Name | Case Number |
| --- | --- | --- | --- | --- |
| alex@example.com |  |  | Alex | 1001 |

In this example, the subject or body can say `Hello {First Name}` and `Your case is {Case Number}`. The first row supplies Alex and case 1001. The next nonblank row creates a separate email.

**Recipients:** If one message should go to several people, put their addresses in the same cell separated by semicolons, for example `alex@example.com; sam@example.com`. Use the same format for CC and BCC. EMRPS still creates one message for that Excel row.

## 3. Preview the messages

1. Select the merge workbook and worksheet in EMRPS.
2. Open **Full-size preview** for the larger preview screen. Select the workbook there if needed.
3. Choose which records to preview or send: one record, a row range, or all records. A range includes both its first and last record.
4. Choose **Prepare / refresh preview** after changing the template or workbook so the preview uses the latest information.
5. Use **Previous** and **Next** to inspect the selected records. Check TO, CC, BCC, subject, and message body for each one.
6. Review the pre-send table. It flags blank cells used by mergefields and address formatting concerns. A blank non-recipient mergefield is allowed but will appear blank in the message. A missing or blank `TO:` prevents that row from being sent.

The record number is the order of the nonblank records. The Excel row number tells you where to find it in the worksheet; the header is row 1, so the first record is usually Excel row 2.

## 4. Send through Outlook Classic

Before sending, make sure Outlook Classic is open and signed in.

1. If you need to attach a file, choose **Add files…** on the main tab and select the file. The attachment is included with each selected message. Use **Remove selected** if you added the wrong file.
2. Choose **Load Outlook accounts & folders**, then select the Outlook account to send from.
3. Select the folder next to **Save sent copies to:** where Outlook should save the sent copies.
4. If you are sending only some records, choose **One** or **Range** beside **Send to:** and enter the eligible record number(s). Choose **All** to include all nonblank records.
5. Review the preview and the pre-send warning examples. Correct any workbook or template issues that need fixing, then choose **Prepare / refresh preview** again.
6. Choose **Send selected messages…**. Review the row table, then click **Approve & continue**. Read the final **Confirm Outlook send** prompt. Only choose **Yes** when the recipient list and message are correct. EMRPS sends one individual email per selected eligible row through Outlook.

`TO:` is the only recipient field that must contain an address. CC and BCC can be blank. Messages with a blank TO or missing required recipient headers are blocked. Blank values in other mergefields are flagged for your review but do not, by themselves, stop sending.

## 5. Templates, logs, and Outlook copies

- Save your `.emrps` templates and `.xlsx` merge workbooks somewhere you can find them again.
- EMRPS remembers the most recently used Outlook account and sent-copy folder, and remembers up to five recent Outlook folders per account.
- EMRPS records an outbound log entry for each individual send attempt, plus a run summary. A send attempt recorded by EMRPS means Outlook accepted the send request; it does not guarantee the recipient received or read the message.
- Outlook's Sent Items or selected sent-copy folder is where you can inspect the message copy saved by Outlook.

## Quick checklist

Before confirming a send, check:

- The correct workbook, worksheet, and records are selected.
- Each selected row has the correct `TO:` address.
- Any CC and BCC addresses are correct.
- The subject and message body look right in the preview.
- The Outlook sending account and sent-copy folder are correct.

## Simple glossary

- **Template:** the reusable subject and message design.
- **Workbook:** the Excel file with recipient and message information.
- **Header:** the column name in the first row of Excel.
- **Mergefield:** a header name between braces in the subject or message, such as `{First Name}`.
- **Record:** one nonblank recipient row in Excel. One record creates one individual email.
