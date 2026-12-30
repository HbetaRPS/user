import datetime
import tempfile
import unittest
from pathlib import Path
from openpyxl import load_workbook
from excel_cells import sanitize_excel_cell, EXCEL_CELL_MAX_CHARS
from orden_format import FIELDS, definitions, evaluate, install
from engine_compare import compare_field, export_comparison
from triangulator import Repository
from core12 import migrate12, models


class Release123Tests(unittest.TestCase):
    def test_cell_limits(self):
        for n in (0,1,499,500,501,1000,10000):
            value=("áñ界"*n)[:n]
            log=[]
            result=sanitize_excel_cell(value,log,document="id",worksheet="S",field="F")
            self.assertEqual(len(result),min(n,EXCEL_CELL_MAX_CHARS))
            self.assertEqual(result,value if n<=500 else value[:497]+"...")
            self.assertEqual(bool(log),n>500)
        for value in (12,False,datetime.date(2026,1,1),None):
            self.assertEqual(sanitize_excel_cell(value),value)

    def test_install_and_dependencies(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"db.sqlite3"; repo=Repository(p)
            try:
                migrate12(repo,p)
                pid=install(repo)
                self.assertEqual(install(repo),pid)
                self.assertEqual([f["name"] for f in next(p for p in models(repo) if p["id"]==pid)["fields"]],list(FIELDS))
                self.assertEqual(len({d["field_id"] for d in definitions()}),18)
                result=evaluate("TRIBUNAL DE PRIMERA INSTANCIA\nCASO CIVIL: EACI201502087\nORDEN")
                self.assertEqual(result["Disponible"],"SI")
                self.assertEqual(evaluate("ORDEN")["Disponible"],"NO")
            finally: repo.close()

    def test_comparison_export_preserves_source(self):
        self.assertEqual(compare_field("CAGUAS","Caguas"),"MATCH")
        self.assertEqual(compare_field("EDWIN PEREIRA","EDWIN PEREIRA PEREZ"),"DIFFERENT")
        value="á"*10000
        run=dict(documents=[dict(id="id",path="sample.pdf")],metrics={"error":value},
                 native={"id":{"result":{FIELDS[0]:value}}},legacy={},
                 comparison=[dict(document_id="id",pdf="sample.pdf",field=FIELDS[0],native=value,legacy="",status="NATIVE_ONLY")])
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"out.xlsx"; export_comparison(run,p)
            wb=load_workbook(p)
            try:
                for ws in wb:
                    for row in ws:
                        for c in row:
                            if isinstance(c.value,str): self.assertLessEqual(len(c.value),500)
                self.assertEqual(len(run["native"]["id"]["result"][FIELDS[0]]),10000)
                self.assertTrue(Path(str(p)+".truncation.json").exists())
            finally: wb.close()
