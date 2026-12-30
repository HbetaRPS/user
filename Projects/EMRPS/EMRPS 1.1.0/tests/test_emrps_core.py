import json
import shutil
import sys
import types
import uuid
import unittest
from pathlib import Path
from unittest.mock import patch

import openpyxl
from emrps.app import App, HTMLPreviewParser

from emrps.core import (
    MergeRow,
    OutlookSender,
    PendingSendError,
    Template,
    create_merge_workbook,
    fill_placeholders,
    load_workbook,
    merge_attachment,
    merge_attachments,
    render_message,
    select_rows,
    submit_message,
    validate_attachments,
    write_outbound_record,
)


class MockSender:
    def __init__(self):
        self.sent = []

    def send(self, account_name, message, attachments):
        self.sent.append((account_name, message, list(attachments)))
        return "SEND_ATTEMPTED"


class EmrpsCoreTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(__file__).resolve().parent / ("_testdata_" + uuid.uuid4().hex)
        self.root.mkdir()

    def tearDown(self):
        shutil.rmtree(self.root)

    def make_book(self, filename="records.xlsx", records=None):
        path = self.root / filename
        book = openpyxl.Workbook()
        sheet = book.active
        sheet.title = "Recipients"
        sheet.append(["TO:", "CC:", "BCC:", "First Name", "Message"])
        for record in (records if records is not None else [["person@example.com", "", "", "Casey", "Hello"]]):
            sheet.append(record)
        book.save(path)
        return path

    def test_attachment_mergefield_replacement_is_case_insensitive_and_blanks_are_empty(self):
        unresolved = set()
        rendered = fill_placeholders(
            "Coop={COOPERATIVA}; Case={Caso ID}; Empty={VACIO}",
            {"cooperativa": "Coop Norte", "CASO ID": "123", "vacio": ""},
            unresolved,
        )
        self.assertEqual(rendered, "Coop=Coop Norte; Case=123; Empty=")
        self.assertEqual(unresolved, set())

    def test_unknown_attachment_mergefield_is_reported(self):
        unresolved = set()
        rendered = fill_placeholders("Value={NOT_IN_WORKBOOK}", {"cooperativa": "Norte"}, unresolved)
        self.assertEqual(rendered, "Value={NOT_IN_WORKBOOK}")
        self.assertEqual(unresolved, {"NOT_IN_WORKBOOK"})

    def test_non_excel_attachments_pass_through_without_copying(self):
        source = self.root / "notice.pdf"
        source.write_bytes(b"pdf")
        row = MergeRow(1, 2, {"cooperativa": "Norte"})
        result = merge_attachments([source], row, self.root / "temporary")
        self.assertEqual(result, [source])
        self.assertTrue(source.exists())
        self.assertFalse((self.root / "temporary").exists())


    def test_excel_com_personalization_uses_copy_skips_formulas_and_saves(self):
        class Count:
            def __init__(self, value):
                self.Count = value

        class FakeCell:
            def __init__(self, value, formula=False):
                self.Value2 = value
                self.HasFormula = formula
                self.Address = "$A$1"

        class FakeRange:
            def __init__(self, cells):
                self.Rows = Count(1)
                self.Columns = Count(len(cells))
                self._cells = cells

            def Cells(self, row_index, column_index):
                return self._cells[column_index - 1]

        class FakeWorksheet:
            Name = "Report"

            def __init__(self, cells):
                self.UsedRange = FakeRange(cells)

        class FakeWorkbook:
            def __init__(self, cells):
                self.Worksheets = [FakeWorksheet(cells)]
                self.saved = False
                self.closed = False

            def Save(self):
                self.saved = True

            def Close(self, SaveChanges=False):
                self.closed = True

        class FakeExcel:
            def __init__(self, workbook):
                self.Workbooks = types.SimpleNamespace(
                    Open=lambda *args, **kwargs: workbook
                )
                self.quit = False

            def Quit(self):
                self.quit = True

        for suffix in (".xlsx", ".xlsm"):
            with self.subTest(suffix=suffix):
                source = self.root / ("source" + suffix)
                source.write_bytes(b"original workbook bytes")
                merge_cell = FakeCell("COOPERATIVA: {COOPERATIVA}")
                formula_cell = FakeCell("={COOPERATIVA}", formula=True)
                workbook = FakeWorkbook([merge_cell, formula_cell])
                excel = FakeExcel(workbook)
                pythoncom_stub = types.ModuleType("pythoncom")
                pythoncom_stub.CoInitialize = lambda: None
                pythoncom_stub.CoUninitialize = lambda: None
                client_stub = types.ModuleType("win32com.client")
                client_stub.DispatchEx = lambda _name: excel
                win32com_stub = types.ModuleType("win32com")
                win32com_stub.client = client_stub

                with patch.dict(sys.modules, {
                    "pythoncom": pythoncom_stub,
                    "win32com": win32com_stub,
                    "win32com.client": client_stub,
                }):
                    target = merge_attachment(
                        source,
                        MergeRow(1, 2, {"cooperativa": "COOP DEL NORTE"}),
                        self.root / ("temp" + suffix.replace(".", "_")),
                    )

                self.assertEqual(target.name, source.name)
                self.assertEqual(merge_cell.Value2, "COOPERATIVA: COOP DEL NORTE")
                self.assertEqual(formula_cell.Value2, "={COOPERATIVA}")
                self.assertTrue(workbook.saved)
                self.assertTrue(workbook.closed)
                self.assertTrue(excel.quit)
                self.assertEqual(source.read_bytes(), b"original workbook bytes")

    def test_template_saves_and_reopens(self):
        path = self.root / "templates" / "rush.emrps"
        expected = Template("Hi {First Name}", "<p>{Message}</p>")
        expected.save(path)
        self.assertEqual(Template.load(path), expected)
        saved = json.loads(path.read_text(encoding="utf-8"))
        self.assertNotIn("id", saved)
        self.assertEqual(saved["subject"], expected.subject)

    def test_create_new_merge_includes_email_and_template_fields(self):
        path = self.root / "new_merge.xlsx"
        headers = create_merge_workbook(path, Template("Hello {First Name}", "<p>{Message}</p><p>{First Name}</p>"))
        self.assertEqual(headers, ["TO:", "CC:", "BCC:", "First Name", "Message"])
        self.assertNotIn("TEMPLATE", headers)
        workbook = openpyxl.load_workbook(path, read_only=True, data_only=True)
        try:
            sheet = workbook["Merge"]
            self.assertEqual(list(next(sheet.iter_rows(values_only=True))), headers)
            self.assertEqual(sheet.max_row, 1)
        finally:
            workbook.close()

    def test_all_nonblank_rows_are_numbered_in_excel_order(self):
        path = self.make_book(records=[
            ["x@example.com", "", "", "X", "one"],
            ["a@example.com", "", "", "A", "two"],
            [None, None, None, None, None],
            ["c@example.com", "", "", "C", "three"],
        ])
        data = load_workbook(path, "Recipients")
        self.assertEqual([row.eligible_number for row in data.eligible_rows], [1, 2, 3])
        self.assertEqual([row.excel_row for row in data.eligible_rows], [2, 3, 5])

    def test_unknown_and_blank_mergefields_are_reported_and_not_replaced(self):
        row = MergeRow(1, 2, {"TO:": "person@example.com", "CC:": "", "BCC:": "", "First Name": ""})
        rendered = render_message(Template("Hello {First Name}", "<p>{Unknown}</p>"), row)
        self.assertTrue(any("Unknown mergefield {Unknown}" in error for error in rendered.errors))
        self.assertTrue(any("blank value" in warning for warning in rendered.warnings))
        self.assertIn("{Unknown}", rendered.html_body)
        self.assertEqual(rendered.subject, "Hello ")

    def test_merge_values_are_resolved_and_escaped(self):
        row = MergeRow(1, 2, {"Message": "ignored", "First Name": "A <B>", "BCC:": "", "TO:": "person@example.com", "CC:": ""})
        rendered = render_message(Template("Hello {First Name}", "<p>{First Name}</p>"), row)
        self.assertFalse(rendered.errors)
        self.assertEqual(rendered.subject, "Hello A <B>")
        self.assertEqual(rendered.html_body, "<p>A &lt;B&gt;</p>")

    def test_html_preview_keeps_common_formatting(self):
        parser = HTMLPreviewParser()
        parser.feed("<p>Hello <strong>world</strong></p>")
        self.assertIn(("world", ("bold",)), parser.parts)
        self.assertIn(("\n", ()), parser.parts)
        parser = HTMLPreviewParser()
        parser.feed('<span style="color:#123456;background-color:#abcdef">color</span>')
        self.assertIn(("color", ("fg_123456", "bg_abcdef")), parser.parts)
        parser = HTMLPreviewParser()
        parser.feed('<span style="font-family:Arial;font-size:18px">font</span>')
        self.assertIn(("font", ("ff_417269616c", "fs_14")), parser.parts)
        parser = HTMLPreviewParser()
        parser.feed('<html><head><style>.MsoBold { font-weight: bold; }</style></head><body><span class="MsoBold">Word bold</span></body></html>')
        self.assertIn(("Word bold", ("bold",)), parser.parts)
        parser = HTMLPreviewParser()
        parser.feed('<a href="mailto:person@example.com">person@example.com</a> plain text')
        self.assertIn(("person@example.com", ("link", "href_6d61696c746f3a706572736f6e406578616d706c652e636f6d")), parser.parts)
        self.assertIn((" plain text", ()), parser.parts)
        parser = HTMLPreviewParser(compact_blocks=True)
        parser.feed("<html><body><div><p>First</p><p>Second</p></div></body></html>")
        self.assertEqual("".join(text for text, _tags in parser.parts), "First\nSecond\n")
        fake_body = types.SimpleNamespace(
            body=types.SimpleNamespace(
                get=lambda *_args: "strong",
                tag_names=lambda _index: ("bold",),
            )
        )
        self.assertIn("<strong>strong</strong>", App._visual_to_html(fake_body))
        href = "mailto:person@example.com"
        linked_body = types.SimpleNamespace(
            body=types.SimpleNamespace(
                get=lambda *_args: "person@example.com",
                tag_names=lambda _index: ("link", "href_" + href.encode("utf-8").hex()),
            )
        )
        self.assertIn('<a href="mailto:person@example.com">person@example.com</a>', App._visual_to_html(linked_body))
        class FakeTextWidget:
            def tag_configure(self, *_args, **_kwargs):
                pass

            def tag_raise(self, *_args):
                pass

            def insert(self, *args):
                self.insert_args = args

        class FakeApp:
            _configure_format_tags = App._configure_format_tags
            _insert_formatted_text = App._insert_formatted_text

        fake_widget = FakeTextWidget()
        FakeApp()._insert_formatted_text(fake_widget, "end", "bold", ("bold",))
        self.assertEqual(fake_widget.insert_args[:2], ("end", "bold"))
        self.assertIsInstance(fake_widget.insert_args[2], tuple)
        self.assertIn("bold", fake_widget.insert_args[2])

    def test_outbound_log_appends_one_row_per_individual_message(self):
        path = self.root / "logs" / "outbound_emails.csv"
        first = {"timestamp": "t1", "eligible_record": 1, "excel_row": 2, "template": "t", "recipient": "TO: a@example.com", "outcome": "SEND_ATTEMPTED", "details": "returned", "outlook_folder": "Store\\EMRPS Ooutbound"}
        second = {**first, "timestamp": "t2", "eligible_record": 2, "excel_row": 3, "recipient": "TO: b@example.com"}
        write_outbound_record(path, first)
        write_outbound_record(path, second)
        with path.open(encoding="utf-8-sig", newline="") as handle:
            rows = list(__import__("csv").DictReader(handle))
        self.assertEqual(len(rows), 2)
        self.assertEqual([row["recipient"] for row in rows], ["TO: a@example.com", "TO: b@example.com"])
        self.assertEqual(rows[0]["outlook_folder"], "Store\\EMRPS Ooutbound")

    def test_outbound_log_upgrades_legacy_header_without_losing_rows(self):
        path = self.root / "logs" / "outbound_emails.csv"
        path.parent.mkdir(parents=True)
        path.write_text(
            "timestamp,eligible_record,excel_row,template,recipient,outcome,details,outlook_folder,subject\n"
            "old,1,2,legacy,TO: old@example.com,SEND_ATTEMPTED,ok,Sent Items,Old subject\n",
            encoding="utf-8-sig",
        )
        write_outbound_record(path, {
            "timestamp": "new",
            "eligible_record": 2,
            "excel_row": 3,
            "template": "new",
            "recipient": "TO: new@example.com",
            "outcome": "SEND_ATTEMPTED",
            "details": "ok",
            "outlook_account": "Account <mail@example.com>",
            "outlook_folder": "Sent Items",
            "subject": "New subject",
        })
        with path.open(encoding="utf-8-sig", newline="") as handle:
            reader = __import__("csv").DictReader(handle)
            rows = list(reader)
            self.assertIn("outlook_account", reader.fieldnames)
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0]["recipient"], "TO: old@example.com")
        self.assertEqual(rows[1]["outlook_account"], "Account <mail@example.com>")

    def test_one_range_and_all_selection_use_mock_sender(self):
        rows = [MergeRow(n, n + 1, {"TO:": f"person{n}@example.com", "CC:": "", "BCC:": ""}) for n in range(1, 15)]
        template = Template("Hi", "<p>Hello</p>")
        sender = MockSender()
        for row in select_rows(rows, "one", 3):
            sender.send("Test Account", render_message(template, row), [])
        self.assertEqual(len(sender.sent), 1)
        sender.sent.clear()
        for row in select_rows(rows, "range", 7, 14):
            sender.send("Test Account", render_message(template, row), [])
        self.assertEqual(len(sender.sent), 8)
        sender.sent.clear()
        for row in select_rows(rows, "all"):
            sender.send("Test Account", render_message(template, row), [])
        self.assertEqual(len(sender.sent), 14)
        self.assertTrue(all(item[1].errors == [] for item in sender.sent))

    def test_validation_blocks_mock_sender_and_uncertain_send_is_not_retried(self):
        sender = MockSender()
        row = MergeRow(1, 2, {"TO:": "person@example.com", "CC:": "", "BCC:": ""})
        invalid = render_message(Template("{Missing}", "<p>Hello</p>"), row)
        self.assertEqual(submit_message(sender, "Test Account", invalid, [] )[0], "BLOCKED_VALIDATION")
        self.assertEqual(sender.sent, [])

        class UncertainSender:
            def __init__(self):
                self.calls = 0

            def send(self, account_name, message, attachments):
                self.calls += 1
                raise PendingSendError("ambiguous send")

        # An ambiguous Outlook Send outcome is recorded and is never retried.
        uncertain = UncertainSender()
        valid = render_message(Template("Hello", "<p>Hello</p>"), row)
        self.assertEqual(submit_message(uncertain, "Test Account", valid, [])[0], "PENDING_RECONCILIATION")
        self.assertEqual(uncertain.calls, 1)

    def test_invalid_selections_are_rejected(self):
        rows = [MergeRow(n, n + 1, {}) for n in range(1, 4)]
        for mode, start, end in [("one", 0, None), ("one", -1, None), ("one", 4, None), ("range", 3, 2), ("range", 1, 4), ("range", 0, 2)]:
            with self.subTest(mode=mode, start=start, end=end):
                with self.assertRaises(ValueError):
                    select_rows(rows, mode, start, end)

    def test_blank_workbook_is_rejected_and_attachments_checked(self):
        blank = self.root / "blank.xlsx"
        openpyxl.Workbook().save(blank)
        with self.assertRaisesRegex(ValueError, "worksheet is blank"):
            load_workbook(blank, "Sheet")
        existing = self.root / "attachment.txt"
        second = self.root / "second-attachment.txt"
        existing.write_text("keep", encoding="utf-8")
        second.write_text("keep second", encoding="utf-8")
        self.assertEqual(validate_attachments([]), [])
        self.assertEqual(validate_attachments([existing]), [])
        self.assertEqual(validate_attachments([existing, second]), [])
        self.assertEqual(len(validate_attachments([self.root / "missing.txt"])), 1)
        self.assertEqual(existing.read_text(encoding="utf-8"), "keep")
        self.assertEqual(second.read_text(encoding="utf-8"), "keep second")

    def test_blank_or_invalid_recipient_is_blocked(self):
        template = Template("Hello", "<p>Hi</p>")
        blank = render_message(template, MergeRow(1, 2, {"TO:": "", "CC:": "", "BCC:": ""}))
        invalid = render_message(template, MergeRow(1, 2, {"TO:": "not-an-address", "CC:": "", "BCC:": ""}))
        self.assertTrue(any("TO:" in error and "at least one" in error for error in blank.errors))
        self.assertTrue(any("Invalid TO: recipient address" in error for error in invalid.errors))

    def test_to_cc_bcc_are_resolved_by_header_and_validated_independently(self):
        row = MergeRow(1, 2, {
            "BCC:": "hidden@example.com",
            "First Name": "Casey",
            "CC:": "copy@example.com; second-copy@example.com",
            "TO:": "primary@example.com",
        })
        message = render_message(Template("Hello {First Name}", "<p>{First Name}</p>"), row)
        self.assertEqual(message.to_recipients, ["primary@example.com"])
        self.assertEqual(message.cc_recipients, ["copy@example.com", "second-copy@example.com"])
        self.assertEqual(message.bcc_recipients, ["hidden@example.com"])
        self.assertFalse(message.errors)

    def test_outlook_sender_sets_to_cc_bcc_without_real_outlook(self):
        row = MergeRow(1, 2, {
            "TO:": "primary@example.com",
            "CC:": "copy@example.com",
            "BCC:": "hidden@example.com",
        })
        message = render_message(Template("Hello", "<p>Hi</p>"), row)

        class FakeAccount:
            DisplayName = "Test Account"
            SmtpAddress = "test@example.com"

        account = FakeAccount()

        class FakeSession:
            Accounts = [account]

        class FakeMail:
            def __init__(self):
                self.Attachments = types.SimpleNamespace(Add=lambda _path: None)
                self.send_calls = 0

            def Send(self):
                self.send_calls += 1

        mail = FakeMail()

        class FakeOutlook:
            Session = FakeSession()

            def CreateItem(self, _kind):
                return mail

        outlook = FakeOutlook()
        client = types.ModuleType("win32com.client")
        client.Dispatch = lambda _name: outlook
        win32com = types.ModuleType("win32com")
        win32com.client = client
        with patch.dict(sys.modules, {"win32com": win32com, "win32com.client": client}):
            selected_folder = types.SimpleNamespace(Name="EMRPS Ooutbound")
            outcome = OutlookSender().send("Test Account <test@example.com>", message, [], selected_folder)

        self.assertEqual(outcome, "SEND_ATTEMPTED")
        self.assertEqual(mail.To, "primary@example.com")
        self.assertEqual(mail.CC, "copy@example.com")
        self.assertEqual(mail.BCC, "hidden@example.com")
        self.assertIs(mail.SaveSentMessageFolder, selected_folder)
        self.assertEqual(mail.send_calls, 1)

    def test_missing_recipient_headers_are_blocked(self):
        row = MergeRow(1, 2, {"TO:": "primary@example.com"})
        message = render_message(Template("Hello", "<p>Hi</p>"), row)
        self.assertTrue(any("CC:" in error for error in message.errors))
        self.assertTrue(any("BCC:" in error for error in message.errors))


if __name__ == "__main__":
    unittest.main()
