"""Read-only, consistent SQLite snapshots rendered to atomic Excel reports."""
import json
import os
import re
import sqlite3
import tempfile
from contextlib import closing, suppress
from pathlib import Path

from excel_cells import sanitize_excel_cell, write_diagnostics
from learning import dump
from core12 import batch_document_id
from report_layout12 import Layout

SHEETS = ("DOCUMENT CLASSIFICATION", "FORMAT COMPARISON", "EXTRACTION RESULTS", "REVIEW REQUIRED")
STATUS_COLUMNS = ["DOCUMENT_ID", "BATCH_ID", "BATCH_STATUS", "REPORT_SCOPE", "PROCESSING_STATUS", "BATCH_ERROR"]


def snapshot_connection(repo):
    with repo.lock:
        path = repo.connection.execute("PRAGMA database_list").fetchone()["file"]
    if not path:
        raise ValueError("La exportación requiere una base SQLite guardada en disco.")
    db = sqlite3.connect(Path(path).resolve().as_uri() + "?mode=ro", uri=True, timeout=10)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA query_only=ON")
    db.execute("BEGIN")
    return db


def export_run(repo, rid, destination, progress=None):
    from openpyxl import Workbook, load_workbook
    from openpyxl.cell import WriteOnlyCell
    from openpyxl.styles import Font, PatternFill
    from openpyxl.formatting.rule import CellIsRule
    from openpyxl.utils import get_column_letter

    destination = Path(destination).resolve()
    if destination.suffix.lower() != ".xlsx":
        raise ValueError("El destino debe ser un archivo .xlsx.")
    with repo.lock:
        database = repo.connection.execute("PRAGMA database_list").fetchone()["file"]
    if database and destination == Path(database).resolve():
        raise ValueError("El informe no puede reemplazar la base de datos.")
    # Do not create missing output directories silently.
    fd, temporary = tempfile.mkstemp(suffix=".xlsx", prefix="gaspar_", dir=destination.parent)
    os.close(fd)
    wb = None
    try:
        with closing(snapshot_connection(repo)) as db:
            run = db.execute("""SELECT e.status,d.config_json FROM extraction_runs e
                JOIN run_details d ON d.run_id=e.id WHERE e.id=?""", (rid,)).fetchone()
            if not run:
                raise ValueError("No se encontró el lote solicitado.")
            n = db.execute("""SELECT COUNT(*) FROM batch_index b WHERE b.run_id=?
                AND EXISTS(SELECT 1 FROM extraction_results r
                WHERE r.run_id=b.run_id AND r.document_id=b.document_id)""", (rid,)).fetchone()[0]
            if not n:
                raise ValueError("No hay resultados guardados para exportar en este lote.")
            status = {"COMPLETE": "COMPLETED", "FAILED": "ERROR"}.get(run["status"], run["status"])
            scope = "COMPLETE" if status == "COMPLETED" else "PARTIAL"
            config = json.loads(run["config_json"])
            profiles = config["profiles"]
            batch_error = config.get("last_error", {}).get("message") if status == "ERROR" else None
            field_names = list(dict.fromkeys(f["name"] for p in profiles for f in p["fields"]))
            heads = [
                ["DOCUMENT","SOURCE_PATH","PAGE_COUNT","BEST_FORMAT","COMPATIBILITY_SCORE","SECOND_FORMAT",
                 "SECOND_SCORE","SCORE_DIFFERENCE","CLASSIFICATION","EXTRACTION_STATUS","REVIEW_REQUIRED","PROCESSING_ERROR"],
                ["DOCUMENT","FORMAT","TOTAL_SCORE","SEMANTIC_SCORE","FIELD_SCORE","ANCHOR_SCORE","CONTEXT_SCORE",
                 "PATTERN_SCORE","SPATIAL_SCORE","STRUCTURE_SCORE","VALIDATION_SCORE","SUPPORTING_EVIDENCE",
                 "MISSING_EVIDENCE","EVIDENCE_REFERENCE"],
                ["DOCUMENT","SOURCE_PATH","FORMAT","FORMAT_VERSION","CLASSIFICATION",*field_names,
                 "FIELD_STATUSES","EVIDENCE_REFERENCE","REVIEW_DECISION","CONFIRMED_FORMAT","FORMAT_PUBLISHED"],
                ["DOCUMENT","SOURCE_PATH","CLASSIFICATION","BEST_FORMAT","COMPATIBILITY_SCORE","SECOND_FORMAT",
                 "REVIEW_REASON","EXTRACTION_STATUS","PROCESSING_ERROR","EVIDENCE_REFERENCE"]]
            heads = [h + STATUS_COLUMNS for h in heads]
            if any(len(h) > 16384 for h in heads):
                raise ValueError("Demasiados campos para Excel.")
            rows_sql = """WITH paths AS (
                SELECT path,ordinal FROM run_files WHERE run_id=?
                UNION ALL SELECT b.path,1000000000+b.ordinal FROM batch_index b WHERE b.run_id=?
                AND NOT EXISTS(SELECT 1 FROM run_files f WHERE f.run_id=b.run_id AND f.path=b.path))
                SELECT p.path,b.document_id,
                (SELECT r.result_json FROM extraction_results r WHERE r.run_id=?
                 AND r.document_id=b.document_id ORDER BY r.rowid DESC LIMIT 1) AS result_json
                FROM paths p LEFT JOIN batch_index b ON b.run_id=? AND b.path=p.path
                ORDER BY p.ordinal,p.path"""
            args = (rid,rid,rid,rid)
            by_profile = {p["id"]:p for p in profiles}
            def review_for(did):
                row = db.execute("""SELECT decision,profile_id,note FROM review_feedback
                    WHERE run_id=? AND document_id=? ORDER BY created_at DESC,rowid DESC LIMIT 1""",
                    (rid,did)).fetchone()
                return dict(row) if row else {}
            def format_for(item, review):
                if review.get("decision") == "CONFIRM" and review.get("profile_id") in by_profile:
                    return by_profile[review["profile_id"]]
                cl = item["classification"]
                best = cl.get("best") or {}
                return by_profile.get(best.get("id")) if cl["status"] == "MATCH" else None
            represented = set()
            for row in db.execute(rows_sql,args):
                if row["result_json"]:
                    p = format_for(json.loads(row["result_json"]), review_for(row["document_id"]))
                    if p:
                        represented.add(p["id"])
            mappings = {r["field_id"]:dict(r) for r in db.execute("SELECT * FROM field_identity_map")}
            layout = Layout([p for p in profiles if p["id"] in represented], mappings, (*SHEETS,"MASTER"))
            truncations = []
            wb = Workbook(write_only=True)
            sheets = [wb.create_sheet(name) for name in SHEETS]
            sheets.append(wb.create_sheet("MASTER"))
            format_indexes = {}
            heads.append(["FORMAT ID","FORMAT NAME","DOCUMENT ID","PDF FILENAME",
                          *(label for _,label in layout.columns)])
            for p in sorted(layout.profiles.values(),key=lambda p:p["id"]):
                format_indexes[p["id"]] = len(sheets)
                sheets.append(wb.create_sheet(layout.sheets[p["id"]]))
                heads.append(["FORMAT ID","FORMAT NAME","DOCUMENT ID","PDF FILENAME","SOURCE PATH",
                              "FORMAT VERSION","EXTRACTION STATUS","REVIEW REQUIRED","BATCH STATUS","REPORT SCOPE",
                              *(f["name"] for f in p["fields"])])
            if any(len(h)>16384 for h in heads):
                raise ValueError("El informe supera el límite de columnas de Excel.")
            heads = [[sanitize_excel_cell(h,truncations,worksheet=ws.title,field=h)
                      for h in head] for ws,head in zip(sheets,heads)]
            counts = [1] * len(sheets)
            for ws, head in zip(sheets, heads):
                ws.freeze_panes = "A2"
                cells = []
                for i, h in enumerate(head, 1):
                    ws.column_dimensions[get_column_letter(i)].width = min(45, max(18, len(h)+3))
                    cell = WriteOnlyCell(ws, value=sanitize_excel_cell(h,truncations,worksheet=ws.title,field=h))
                    cell.font = Font(bold=True, color="FFFFFF")
                    cell.fill = PatternFill("solid", fgColor="245A81")
                    cells.append(cell)
                ws.append(cells)

            def append(i, values, metadata=(), strict=False):
                if counts[i] >= 1048576:
                    raise ValueError("El informe supera el límite de filas de Excel.")
                ws = sheets[i]
                cells = []
                for col, value in enumerate(list(values) + list(metadata)):
                    value = sanitize_excel_cell(value,truncations,document=metadata[0] if metadata else None,
                                                worksheet=ws.title,field=heads[i][col] if col<len(heads[i]) else col+1)
                    if isinstance(value,str):
                        cell = WriteOnlyCell(ws,value=value)
                        cell.data_type = "s"
                        cells.append(cell)
                    else:
                        cells.append(value)
                ws.append(cells)
                counts[i] += 1

            # Include the manifest and any legacy results not present in it.
            rows = db.execute(rows_sql,args)
            total = db.execute("SELECT COUNT(*) FROM run_files WHERE run_id=?", (rid,)).fetchone()[0]
            total = max(total, n)
            for index, row in enumerate(rows, 1):
                item = json.loads(row["result_json"]) if row["result_json"] else None
                did = row["document_id"] or batch_document_id(rid, row["path"])
                processing = ("FAILED" if item.get("processing") == "ERROR" else "COMPLETED") if item else (
                    "CANCELLED" if status == "CANCELLED" else "PENDING")
                meta = [did, rid, status, scope, processing, batch_error]
                if not item:
                    name = Path(row["path"]).name
                    append(0, [name,row["path"],None,None,None,None,None,None,"NOT_PROCESSED","NOT_RUN",True,None], meta)
                    append(2, [name,row["path"],None,None,"NOT_PROCESSED",*([None]*len(field_names)),
                               None,None,None,None,None], meta)
                    append(3, [name,row["path"],"NOT_PROCESSED",None,None,None,"NOT_PROCESSED",
                               "NOT_RUN",None,None], meta)
                else:
                    cl = item["classification"]
                    b, s = cl["best"] or {}, cl["second"] or {}
                    ref = rid + "/" + did
                    review = review_for(did)
                    payload = json.loads(review["note"]) if review.get("decision") == "CONFIRM" else {}
                    selected = next((p for p in profiles if p["id"] == (review.get("profile_id") or payload.get("profile_id"))), None)
                    extracted = item["extraction"]
                    fmt = b if cl["status"] == "MATCH" else {}
                    if review.get("decision") == "CONFIRM" and selected:
                        extracted = payload.get("extraction", [])
                        fmt = selected
                    assigned = format_for(item,review)
                    if assigned:
                        values_by_key, values_by_id = layout.values(assigned,extracted)
                        append(4,[assigned["id"],assigned["name"],did,item["name"],
                                  *(values_by_key.get(key) for key,_ in layout.columns)],strict=True)
                        append(format_indexes[assigned["id"]],[assigned["id"],assigned["name"],did,item["name"],
                               item["path"],assigned["version"],item["extraction_status"],item["review_required"],
                               status,scope,*(values_by_id.get(f["id"]) for f in assigned["fields"])],strict=True)
                    elif any(f.get("value") is not None for f in extracted):
                        raise ValueError("Hay valores extraídos sin un formato asignado para MASTER.")
                    error = "; ".join(item["page_errors"])
                    append(0, [item["name"],item["path"],item["pages"],b.get("name"),b.get("score"),s.get("name"),
                               s.get("score"),cl["gap"],cl["status"],item["extraction_status"],item["review_required"],error], meta)
                    for candidate in cl["candidates"]:
                        scores = candidate["scores"]
                        append(1, [item["name"],candidate["name"],candidate["score"],*(scores.get(k) for k in
                                   ("semantic","field","anchor","context","pattern","spatial","structure","validation")),
                                   dump(candidate["evidence"]),", ".join(candidate["missing"]),ref], meta)
                    values = {f["field"]:f["value"] for f in extracted}
                    statuses = {f["field"]:f["status"] for f in extracted}
                    append(2, [item["name"],item["path"],fmt.get("name"),fmt.get("version"),cl["status"],
                               *(dump(values[n]) if isinstance(values.get(n),list) else values.get(n) for n in field_names),
                               dump(statuses),ref,review.get("decision"),selected["name"] if selected else None,
                               bool(fmt and fmt.get("published_version")==fmt.get("version"))], meta)
                    if item["review_required"]:
                        reason = cl["reason"] or ("DUPLICATE_DOCUMENT" if item.get("duplicate_of") else
                            "DOCUMENT_DIAGNOSTICS" if item["page_errors"] else
                            "FORMAT_NOT_PUBLISHED" if not item.get("format_published",True) else "FIELD_EXTRACTION_REVIEW")
                        append(3, [item["name"],item["path"],cl["status"],b.get("name"),b.get("score"),s.get("name"),
                                   reason,item["extraction_status"],error,ref], meta)
                if progress:
                    progress(index, total)
            for ws, head, count in zip(sheets, heads, counts):
                ws.auto_filter.ref = f"A1:{get_column_letter(len(head))}{count}"
            for classification, color in (("MATCH","D9EAD3"),("REVIEW","FFF2CC"),
                                          ("UNKNOWN","FCE5CD"),("ERROR","F4CCCC")):
                sheets[0].conditional_formatting.add(f"I2:I{counts[0]}", CellIsRule(
                    operator="equal", formula=[f'"{classification}"'], fill=PatternFill("solid",fgColor=color)))
        wb.save(temporary)
        check = load_workbook(temporary, read_only=True, data_only=True)
        try:
            if check.sheetnames != [s.title for s in sheets]:
                raise ValueError("Las hojas exportadas no coinciden.")
            for ws, count, head in zip(check.worksheets, counts, heads):
                rows = ws.iter_rows(values_only=True)
                if list(next(rows)) != head or 1 + sum(1 for _ in rows) != count:
                    raise ValueError("La verificación del archivo Excel falló.")
        finally:
            check.close()
        os.replace(temporary, destination)
        write_diagnostics(destination,truncations)
        return counts
    finally:
        if wb is not None:
            # Write-only worksheets use temporary XML files. Clean them up
            # even if generation stopped before Workbook.save completed.
            for sheet in wb.worksheets:
                with suppress(Exception):
                    if not sheet.closed:
                        sheet.close()
                    writer = sheet._writer
                    if writer and os.path.exists(writer.out):
                        writer.cleanup()
            wb.close()
        if os.path.exists(temporary):
            os.unlink(temporary)
