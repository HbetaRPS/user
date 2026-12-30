"""Native, versioned document strategies for ORDEN Y MANDAMIENTO."""
import json
import uuid
from pathlib import Path
import orden_native_rules as r

FORMAT = "ORDEN Y MANDAMIENTO"
FIELDS = ("Disponible","NUMERO SUPERIOR 1","NUMERO SUPERIOR 2","NUMERO CONTROL","DIAS",
          "TIPO DOCUMENTO","CASO CIVIL","DEMANDADO","MUNICIPIO","PATRONO","CRIM","BANCA",
          "CONGELACION","HACIENDA","AAA","LUMA","TRABAJO","DTOP")
STRATEGIES = ("DEPENDENT","HEADER_NUMBERS","HEADER_NUMBERS","CONTROL","DAYS","TITLE",
              "CIVIL","DEBTOR","MUNICIPALITY","ENTITIES","ENTITIES","ENTITIES",
              "ENTITIES_DAYS","ENTITIES","ENTITIES","ENTITIES","ENTITIES","ENTITIES")
DEPENDENCIES = {"Disponible": ["CASO CIVIL","validate_tribunal"],
                "NUMERO SUPERIOR 1":["CASO CIVIL"],"NUMERO SUPERIOR 2":["CASO CIVIL"],
                "CONGELACION":["BANCA","DIAS"]}


def stable_field_id(name):
    return str(uuid.uuid5(uuid.NAMESPACE_URL, "gaspar:orden-y-mandamiento:"+name))


def definitions():
    return [dict(field_id=stable_field_id(name),field_name=name,rule_type="VARIABLE",
                 strategy=strategy,dependencies=DEPENDENCIES.get(name,[]))
            for name,strategy in zip(FIELDS,STRATEGIES)]


def evaluate(text):
    """Evaluate ordered native strategies against the native reader's text."""
    values = {}
    values["CASO CIVIL"] = r.extract_civil_case(text)
    values["TIPO DOCUMENTO"] = r.extract_document_type(text)
    values["NUMERO SUPERIOR 1"],values["NUMERO SUPERIOR 2"] = r.extract_superior_numbers(text)
    values["NUMERO CONTROL"] = r.extract_control_number(text)
    values["DIAS"] = r.extract_days(text)
    values["DEMANDADO"] = r.extract_debtor(text)
    values["MUNICIPIO"] = r.extract_municipality(text)
    values.update(r.extract_ordered_entities(text))
    if values.get("BANCA")=="SI" and not str(values.get("CONGELACION","")).strip() and str(values["DIAS"]).strip().isdigit():
        values["CONGELACION"] = str(values["DIAS"]).strip()
    values["Disponible"] = "SI" if values["CASO CIVIL"] and r.validate_tribunal(text) else "NO"
    return {f:values.get(f,"") for f in FIELDS}


def install(repo):
    from learning import RuleStore
    with repo.lock:
        existing=repo.connection.execute("SELECT id FROM profiles WHERE name=?",(FORMAT,)).fetchone()
    if existing:
        return existing[0]
    pid=repo.create_profile(FORMAT,"Native V8.3.2-BANCA-FRASE conversion 1.2.3")
    for definition in definitions():
        name=definition["field_name"]
        repo.save_field(pid,name,"","",[])
        fid=next(f["id"] for f in repo.get_fields(pid) if f["name"]==name)
        RuleStore(repo).save(fid,"ORDEN_NATIVE",definition)
    return pid


def native_result(path, config):
    return evaluate(native_text(path,config))


def native_text(path,config):
    """Run the native staged recovery pipeline with the configured OCR executable."""
    import pytesseract
    from ocr12 import detect, OCR_LOCK
    from orden_native_pipeline import native_collect
    info=detect(config)
    if not info["selected"]:
        raise RuntimeError("Tesseract no está disponible para la recuperación OCR.")
    with OCR_LOCK:
        previous=pytesseract.pytesseract.tesseract_cmd
        try:
            pytesseract.pytesseract.tesseract_cmd=info["path"]
            return native_collect(path,info["selected"])
        finally:
            pytesseract.pytesseract.tesseract_cmd=previous
