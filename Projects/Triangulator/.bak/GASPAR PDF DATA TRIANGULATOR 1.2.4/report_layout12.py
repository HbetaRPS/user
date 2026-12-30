"""Deterministic worksheet names and explicit field identities for Excel."""
import json
import re
import unicodedata


def normalize_header(name):
    return " ".join(unicodedata.normalize("NFKC", name).replace("_", " ").split()).casefold()


def sheet_names(profiles, reserved):
    used = {n.casefold() for n in reserved} | {"history"}
    result = {}
    for p in sorted(profiles, key=lambda p:p["id"]):
        base = re.sub(r"[\\/*?:\[\]]", "_", p["name"]).strip(" '") or "FORMAT"
        name = base[:31].rstrip(" '") or "FORMAT"
        n = 1
        while name.casefold() in used:
            n += 1
            suffix = f"~{n}"
            name = base[:31-len(suffix)].rstrip(" '") + suffix
        used.add(name.casefold())
        result[p["id"]] = name
    return result


class Layout:
    def __init__(self, profiles, mappings, reserved):
        self.profiles = {p["id"]:p for p in profiles}
        self.sheets = sheet_names(profiles, reserved)
        self.identities = {}
        labels = {}
        for p in sorted(profiles, key=lambda p:p["id"]):
            for f in p["fields"]:
                m = mappings.get(f["id"], {})
                key = m.get("identity_key", f"field:{f['id']}")
                label = " ".join(unicodedata.normalize("NFKC", m.get("display_name") or f["name"]).replace("_"," ").split())
                self.identities[f["id"]] = key
                labels.setdefault(key, label)
        used = {normalize_header(x) for x in ("FORMAT ID","FORMAT NAME","DOCUMENT ID","PDF FILENAME")}
        self.columns = []
        for key, label in labels.items():
            display = label
            if normalize_header(display) in used:
                display = f"{label} [{key}]"
            used.add(normalize_header(display))
            self.columns.append((key, display))

    def values(self, profile, extracted):
        fields = {f["name"]:f for f in profile["fields"]}
        values = {}
        by_id = {}
        for result in extracted:
            f = fields.get(result["field"])
            if not f:
                raise ValueError(f"Campo de extracción sin definición: {result['field']}")
            key = self.identities[f["id"]]
            if key in values:
                raise ValueError("Dos campos del mismo formato comparten identidad.")
            value = result.get("value")
            if value is None and result.get("candidates"):
                value = {"status":result["status"],"candidates":[
                    {"value":c["value"],"page":c["page"],"valid":c.get("valid",True)}
                    for c in result["candidates"]]}
            value = json.dumps(value, ensure_ascii=False) if isinstance(value, (list,dict)) else value
            values[key] = value
            by_id[f["id"]] = value
        return values, by_id
