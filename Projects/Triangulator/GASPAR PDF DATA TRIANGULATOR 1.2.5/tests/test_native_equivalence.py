import tempfile
import unittest
from pathlib import Path

from core12 import migrate12, models
from engine_compare import compare_field, comparison_values, run_engines
from template_catalog import install
from triangulator import Repository


class NativeV832EquivalenceTests(unittest.TestCase):
    def test_available_heci_cases_match_on_raw_field_values(self):
        base=Path.home()/("Documents/Database/Departamento/Archivo/Ordenes y Mandamientos"
                          "/ORDEN/2026/Ordenes en links que no abrian")
        paths=[]
        for name in ("HECI201500090","HECI201500154","HECI201500323","HECI201500386",
                     "HECI201500668","HECI201500674"):
            matches=list(base.glob(name+"*.pdf"))
            if matches:
                paths.append(matches[0])
        if not paths:
            self.skipTest("No HECI PDFs disponibles en las rutas conocidas.")
        with tempfile.TemporaryDirectory() as tmp:
            db=Path(tmp)/"db.sqlite3"
            repo=Repository(db)
            try:
                migrate12(repo,db)
                pid=install(repo)
                profile=next(p for p in models(repo) if p["id"]==pid)
                run=run_engines(paths,{},"COMPARE BOTH",profile)
                rows={(row["document_id"],row["field"]):row for row in run["comparison"]}
                self.assertEqual(len(rows),len(run["documents"])*len(run["fields"]))
                self.assertFalse([row for row in rows.values()
                                  if row["status"] not in ("MATCH","BOTH_EMPTY")])
                for item in run["documents"]:
                    native=comparison_values(run["native"][item["id"]])
                    legacy=comparison_values(run["legacy"][item["id"]])
                    for field in run["fields"]:
                        row=rows[(item["id"],field)]
                        self.assertEqual(row["status"],compare_field(native.get(field,""),legacy.get(field,"")),
                                         f"{Path(item['path']).name}: {field}")
            finally:
                repo.close()
