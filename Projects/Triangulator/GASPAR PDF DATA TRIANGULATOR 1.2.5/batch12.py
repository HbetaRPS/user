"""Cooperative batch execution. Only document boundaries honor control requests."""
import json
import threading

from core12 import (Matcher, begin_run, commit_document, finish_run, production_models,
                    process_document, resume_models)
from learning import DocumentReader, dump, now, query


class BatchControl:
    def __init__(self):
        self.condition = threading.Condition()
        self.pause_requested = False
        self.cancel_requested = False
        self.state = "RUNNING"

    def pause(self):
        with self.condition:
            if self.state == "RUNNING" and not self.cancel_requested:
                self.pause_requested = True

    def resume(self):
        with self.condition:
            self.pause_requested = False
            self.condition.notify_all()

    def cancel(self):
        with self.condition:
            self.cancel_requested = True
            self.pause_requested = False
            self.condition.notify_all()

    def boundary(self, repo, rid, notify):
        with self.condition:
            while self.pause_requested and not self.cancel_requested:
                if self.state != "PAUSED":
                    finish_run(repo, rid, "PAUSED")
                    self.state = "PAUSED"
                    notify("state", rid, self.state)
                self.condition.wait()
            if self.cancel_requested:
                return False
            if self.state == "PAUSED":
                finish_run(repo, rid, "RUNNING")
                self.state = "RUNNING"
                notify("state", rid, self.state)
            return True

    def finish(self, repo, rid, status, notify):
        with self.condition:
            if self.cancel_requested and status == "COMPLETED":
                status = "CANCELLED"
            finish_run(repo, rid, status)
            self.state = status
            notify("state", rid, status)
            return status


def batch_counts(repo, rid):
    row = query(repo, """SELECT COUNT(*) AS n,
        COALESCE(SUM(CASE WHEN json_extract(r.result_json,'$.processing')='ERROR' THEN 1 ELSE 0 END),0) AS failed
        FROM batch_index b JOIN extraction_results r
        ON r.run_id=b.run_id AND r.document_id=b.document_id WHERE b.run_id=?""", (rid,))[0]
    total = query(repo, "SELECT total FROM run_details WHERE run_id=?", (rid,))
    return row["n"] - row["failed"], row["failed"], max(0, (total[0]["total"] if total else 0) - row["n"])


def run_batch(repo, root, paths, config, reader_config, control, notify, resume_id=None,
              processor=process_document):
    rid = resume_id
    try:
        if rid:
            profiles = resume_models(repo, rid)
            finish_run(repo, rid, "RUNNING")
        else:
            profiles = production_models(repo)
            rid = begin_run(repo, root, paths, profiles, config)
        matcher = Matcher(profiles, config.get("matching", {}))
        reader = DocumentReader(reader_config)
        notify("started", rid, len(paths))
        done = {r["path"] for r in query(repo, "SELECT path FROM batch_index WHERE run_id=?", (rid,))}
        notify("counts", rid, *batch_counts(repo, rid))
        for path in paths:
            if str(path) in done:
                continue
            if not control.boundary(repo, rid, notify):
                break
            notify("current", str(path))
            # A document is read and committed as a unit. UI cancellation never
            # interrupts the reader halfway through a PDF.
            item, doc = processor(path, root, reader, matcher, threading.Event())
            commit_document(repo, rid, item, doc)
            notify("progress", rid, item["processing"] == "ERROR", str(path))
            del item, doc
        status = control.finish(repo, rid, "COMPLETED", notify)
        return {"run_id": rid, "status": status}
    except Exception as exc:
        if rid:
            with repo.lock, repo.connection:
                row = repo.connection.execute("SELECT config_json FROM run_details WHERE run_id=?", (rid,)).fetchone()
                if row:
                    saved = json.loads(row[0])
                    saved["last_error"] = {"message": str(exc), "time": now()}
                    repo.connection.execute("UPDATE run_details SET config_json=? WHERE run_id=?", (dump(saved), rid))
            control.finish(repo, rid, "ERROR", notify)
        raise
