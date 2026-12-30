import datetime
import tempfile
import unittest
from pathlib import Path
from openpyxl import load_workbook
from excel_cells import sanitize_excel_cell, EXCEL_CELL_MAX_CHARS
import json
import importlib.util
from unittest.mock import patch
from template_catalog import install, SEED
from learning import Document, Page, ExtractionEngine
from engine_compare import LEGACY_FIELDS as FIELDS
from engine_compare import compare_field, export_comparison, load_v832_contract, native_output_contract, run_engines
from triangulator import Repository
from core12 import migrate12, models


class Release123Tests(unittest.TestCase):
    def test_v832_contract_and_independent_operational_sheets(self):
        source=Path(__file__).parent.parent/"legacy_reference"/"OCR_orden_y_mandamiento_basico_V8_3_2_BANCA_FRASE.py"
        spec=importlib.util.spec_from_file_location("v832_contract_source",source)
        original=importlib.util.module_from_spec(spec)
        spec.loader.exec_module(original)
        contract=load_v832_contract()
        self.assertEqual(contract["EXCEL_HEADERS"],original.EXCEL_HEADERS)
        self.assertEqual(contract["MASTER_HEADERS"],original.MASTER_HEADERS)
        self.assertEqual(contract["MANDATORY_ORDER_COLUMNS"],original.MANDATORY_ORDER_COLUMNS)
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            rows=[dict(original_id="doc-1",Filename="sample.pdf",Estado="ACEPTADO",
                       **{h:"" for h in original.EXCEL_HEADERS if h!="Filename"})]
            rows[0]["CASO CIVIL"]="HECI201500090"
            rows[0]["DEMANDADO"]="ROBERTO F. HUMPHREYS DONES"
            rows[0]["PATRONO"]="SI"
            master,accepted,failure=original.create_workbook(rows,root,"Contrato de prueba")
            wb=load_workbook(master)
            try:
                ws=wb["Resultados"]
                self.assertEqual([c.value for c in ws[1]],original.MASTER_HEADERS)
                self.assertEqual(ws.max_row,2)
            finally:
                wb.close()
            wb=load_workbook(accepted)
            try:
                self.assertEqual([c.value for c in wb["Resultados"][1]],original.EXCEL_HEADERS)
            finally:
                wb.close()

            native_fields=["DEMANDADO","CASO CIVIL","CUSTOM TEMPLATE FIELD"]
            run=dict(mode="COMPARE BOTH",documents=[dict(id="doc-1",path=str(root/"sample.pdf"))],
                     fields=native_fields,metrics={},native={"doc-1":{"result":{
                         "DEMANDADO":"ROBERTO F. HUMPHREYS DONES","CASO CIVIL":"HECI201500090",
                         "CUSTOM TEMPLATE FIELD":"VALOR NATIVO","Filename":"sample.pdf","Estado":"ACEPTADO",
                         "Intentos OCR":2,"Diagnóstico":""
                     }}},legacy={"doc-1":{"result":rows[0]}},
                     comparison=[])
            out=root/"comparison.xlsx"
            export_comparison(run,out)
            wb=load_workbook(out)
            try:
                self.assertIn("LEGACY 8.3.2",wb.sheetnames)
                self.assertIn("NATIVE FORMAT",wb.sheetnames)
                legacy_headers=[c.value for c in wb["LEGACY 8.3.2"][1]]
                native_headers=[c.value for c in wb["NATIVE FORMAT"][1]]
                self.assertEqual(legacy_headers,original.MASTER_HEADERS)
                self.assertEqual(native_headers,["PDF FILENAME",*native_fields])
                self.assertEqual(wb["LEGACY 8.3.2"].max_row,2)
                self.assertEqual(wb["NATIVE FORMAT"].max_row,2)
            finally:
                wb.close()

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
                profile=next(p for p in models(repo) if p["id"]==pid)
                self.assertEqual([f["name"] for f in profile["fields"]],list(FIELDS))
                self.assertTrue(all(f["rules"][0]["strategy"]=="TEMPLATE_RULE" for f in profile["fields"]))
                self.assertEqual(len(json.loads(SEED.read_text(encoding="utf-8"))["fields"]),18)
                effective=json.loads(profile["fields"][0]["rules"][0]["config_json"])
                self.assertEqual(effective["template_output"]["columns"],load_v832_contract()["MASTER_HEADERS"])
                self.assertEqual(effective["migration"]["migration_status"],"MIGRATED")
                self.assertIn(effective["migration"]["validation_status"],
                              {"PENDING","VALIDATED"})
                self.assertTrue(effective["ocr_config"]["recovery_plan"])
                def extract(text):
                    doc=Document(Path("sample.pdf"),[Page(1,text,"NATIVE")],{},"id")
                    return {r["field"]:r["value"] for r in ExtractionEngine().extract(doc,profile)}
                self.assertEqual(extract("TRIBUNAL DE PRIMERA INSTANCIA\nCASO CIVIL: EACI201502087\nORDEN")["Disponible"],"SI")
                self.assertEqual(extract("ORDEN")["Disponible"],"NO")
            finally: repo.close()

    def test_native_v1_exact_output_contract_and_independent_execution(self):
        with tempfile.TemporaryDirectory() as tmp:
            db=Path(tmp)/"db.sqlite3"; repo=Repository(db)
            try:
                migrate12(repo,db)
                pid=install(repo)
                profile=next(p for p in models(repo) if p["id"]==pid)
                expected=load_v832_contract()["MASTER_HEADERS"]
                contract=native_output_contract(profile)
                self.assertEqual(contract["columns"],expected)
                self.assertEqual(contract["max_cell_characters"],500)
                self.assertEqual(len(profile["fields"]),18)
                path=Path(tmp)/"sample.pdf"
                import fitz
                with fitz.open() as pdf:
                    pdf.new_page().insert_text((72,72),"Sample")
                    pdf.save(path)
                from learning import Document, Page
                text=("123456\n654321\nTRIBUNAL DE PRIMERA INSTANCIA\nCENTRO JUDICIAL DE SAN JUAN\n"
                      "CASO CIVIL: HECI201500090\nNUMERO DE CONTROL: ABCDE12345\n"
                      "ORDEN\nROBERTO F. HUMPHREYS DONES\nDemandado\n"
                      "SE ORDENA A LAS INSTITUCIONES BANCARIAS durante los proximos treinta 30 dias\n"
                      "DEPARTAMENTO DE HACIENDA\nAUTORIDAD DE ACUEDUCTOS Y ALCANTARILLADOS\n"
                      "LUMA ENERGY\nDEPARTAMENTO DEL TRABAJO Y RECURSOS HUMANOS\n"
                      "DEPARTAMENTO DE TRANSPORTACION Y OBRAS PUBLICAS\nCRIM\nPATRONO")
                document=Document(path,[Page(1,text,"NATIVE")],{},"sample")
                with patch("learning.DocumentReader.read",return_value=document), \
                     patch("engine_compare.subprocess.run",side_effect=AssertionError("LEGACY was invoked")):
                    run=run_engines([path],{},"NATIVE",profile)
                self.assertIsNone(run["native"][next(iter(run["native"]))].get("error"))
                output=Path(tmp)/"native.xlsx"
                export_comparison(run,output)
                wb=load_workbook(output,read_only=True)
                try:
                    ws=wb["Resultados"]
                    self.assertEqual([cell.value for cell in ws[1]],expected)
                    self.assertEqual(ws.max_column,22)
                    self.assertEqual(ws.cell(2,19).value,"sample.pdf")
                    self.assertIn("Estado",[cell.value for cell in ws[1]])
                    self.assertIn("Intentos OCR",[cell.value for cell in ws[1]])
                    self.assertEqual(ws.cell(2,11).value,"SI")
                finally:
                    wb.close()
                doc_id=next(iter(run["native"]))
                run["native"][doc_id]["result"]["DEMANDADO"]="á"*1200
                run_contract=run["options"][0]["profile"]["output_contract"]
                run_contract["max_cell_characters"]=250
                export_comparison(run,output)
                wb=load_workbook(output,read_only=True)
                try:
                    ws=wb["Resultados"]
                    self.assertEqual(len(ws.cell(2,8).value),250)
                    for row in ws:
                        for cell in row:
                            if isinstance(cell.value,str):
                                self.assertLessEqual(len(cell.value),500)
                finally:
                    wb.close()
                run_contract["max_cell_characters"]=500
                export_comparison(run,output)
                wb=load_workbook(output,read_only=True)
                try:
                    self.assertEqual(len(wb["Resultados"].cell(2,8).value),500)
                finally:
                    wb.close()
                self.assertTrue(Path(str(output)+".truncation.json").exists())
                fallback_run=dict(run)
                fallback_run["native"]={}
                fallback_run["comparison"]=[]
                fallback_run["option_results"]={"NATIVE":{doc_id:{"result":{},"metadata":{"ocr_attempts":0}}}}
                export_comparison(fallback_run,output)
                wb=load_workbook(output)
                try:
                    ws=wb["Resultados"]
                    self.assertEqual(ws.cell(2,1).value,"NO")
                    self.assertEqual(ws.cell(2,10).value,"NO DETECTADO")
                    self.assertEqual(ws.cell(2,21).value,0)
                    self.assertEqual(ws.cell(2,21).data_type,"n")
                    self.assertEqual(ws.cell(1,1).fill.fgColor.rgb[-6:],"1F4E78")
                    self.assertEqual(ws.freeze_panes,"A2")
                    self.assertIsNotNone(ws.auto_filter.ref)
                finally:
                    wb.close()
            finally:
                repo.close()

    def test_native_v832_ocr_recovery_follows_template_policy(self):
        with tempfile.TemporaryDirectory() as tmp:
            db=Path(tmp)/"db.sqlite3"; repo=Repository(db)
            try:
                migrate12(repo,db)
                pid=install(repo)
                profile=next(p for p in models(repo) if p["id"]==pid)
                path=Path(tmp)/"scanned.pdf"
                import fitz
                with fitz.open() as pdf:
                    pdf.new_page().insert_text((72,72),"short")
                    pdf.new_page().insert_text((72,72),"short")
                    pdf.save(path)
                full_text=("TRIBUNAL DE PRIMERA INSTANCIA\nCASO CIVIL: HECI201500090\nORDEN\n"
                    "UNA CUARTA PARTE DE CUALQUIER INGRESO\n"
                    "CENTRO DE RECAUDACIONES DE INGRESOS MUNICIPALES\n"
                    "SE ORDENA A LAS INSTITUCIONES BANCARIAS DURANTE LOS PROXIMOS TREINTA 30 DIAS\n"
                    "DEPARTAMENTO DE HACIENDA\nAUTORIDAD DE ACUEDUCTOS Y ALCANTARILLADOS\n"
                    "LUMA ENERGY\nDEPARTAMENTO DEL TRABAJO Y RECURSOS HUMANOS\n"
                    "DEPARTAMENTO DE TRANSPORTACION Y OBRAS PUBLICAS")
                calls=[]
                def recognize(image,config,options,output_data=False):
                    calls.append(options)
                    return (("First OCR has enough characters but no required fields. "*1)
                            if len(calls)<4 else full_text)
                from learning import DocumentReader
                with patch("ocr12.recognize",side_effect=recognize):
                    document=DocumentReader({}).read(path,profile=profile)
                self.assertEqual(len(calls),4)
                self.assertTrue(all("--psm 6" in options for options in calls))
                self.assertEqual(document.metadata["ocr_psms"],[6,6,6,6])
                extracted={row["field"]:row["value"] for row in ExtractionEngine().extract(document,profile)}
                self.assertEqual(extracted["CASO CIVIL"],"HECI201500090")
                self.assertEqual(extracted["Disponible"],"SI")
                for name in ("PATRONO","CRIM","BANCA","CONGELACION","HACIENDA",
                             "AAA","LUMA","TRABAJO","DTOP"):
                    self.assertTrue(extracted[name],name)
            finally:
                repo.close()

    def test_native_preserves_v832_bank_segment_and_defendant_cleanup(self):
        with tempfile.TemporaryDirectory() as tmp:
            db=Path(tmp)/"db.sqlite3"; repo=Repository(db)
            try:
                migrate12(repo,db)
                pid=install(repo)
                profile=next(p for p in models(repo) if p["id"]==pid)
                text=("TRIBUNAL DE PRIMERA INSTANCIA\nCASO CIVIL: HECI201500090\nORDEN\n"
                      "John Smith, Jr.\nDemandado\nPLAZO GENERAL DE 5 DIAS\n"
                      "SE ORDENA A LAS INSTITUCIONES BANCARIAS DURANTE LOS PROXIMOS "
                      "TREINTA 30 DIAS")
                document=Document(Path("sample.pdf"),[Page(1,text,"NATIVE")],{},"sample")
                extracted={row["field"]:row["value"]
                           for row in ExtractionEngine().extract(document,profile)}
                self.assertEqual(extracted["DEMANDADO"],"John Smith, Jr")
                self.assertEqual(extracted["DIAS"],"5")
                self.assertEqual(extracted["CONGELACION"],"30")
            finally:
                repo.close()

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
