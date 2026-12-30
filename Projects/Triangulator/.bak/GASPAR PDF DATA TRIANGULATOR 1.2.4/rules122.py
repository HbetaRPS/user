"""Shared normalization and typed rule matching. All spans refer to source offsets."""
import csv
import difflib
import re
import unicodedata
from pathlib import Path

TYPES = ("NEAR_EXACT_VALUE", "VARIABLE", "NORMALIZED_TEXT_WHITELIST")
VARIABLE = ("ANCHOR","REGEX","CONTEXT","POSITION","SPATIAL","MULTI_EXAMPLE","COMBINED")
TYPED = ("NEAR_EXACT_VALUE","NORMALIZED_TEXT_WHITELIST")
WORD = re.compile(r"[^\W_]+(?:[\u0300-\u036f]+[^\W_]*)*", re.UNICODE)
OCR_PAIRS = {"0":"o","1":"l","rn":"m"}


def normalize(value, config=None):
    config = config or {}
    text = unicodedata.normalize("NFKD", str(value or "")).casefold()
    text = "".join(c for c in text if not unicodedata.combining(c))
    mode = config.get("punctuation","SPACE")
    if mode not in ("SPACE","KEEP","REMOVE"):
        raise ValueError("Normalización de puntuación inválida.")
    if mode == "KEEP":
        text = "".join(c if c.isalnum() or c.isspace() else f" {c} " for c in text)
    else:
        text = "".join(c if c.isalnum() or c.isspace() else (" " if mode=="SPACE" else "") for c in text)
    return " ".join(text.split())


def ocr_normalize(text):
    for source, target in OCR_PAIRS.items():
        text = text.replace(source,target)
    return text


def entry(original, normalization=None, canonical=None):
    result = {"original_value":original, "normalized_value":normalize(original,normalization)}
    if canonical is not None:
        result["canonical_value"] = canonical
    return result


def validate(strategy, config):
    if strategy == "NEAR_EXACT_VALUE":
        if not normalize(config.get("expected_text",""),config.get("normalization")):
            raise ValueError("EXPECTED TEXT es obligatorio.")
        if config.get("normalization_level","STANDARD") not in ("STANDARD","EXTENDED"):
            raise ValueError("Nivel de normalización inválido.")
    elif strategy == "NORMALIZED_TEXT_WHITELIST":
        if config.get("strategy","PHRASE_SPANS") not in (*VARIABLE,"PHRASE_SPANS"):
            raise ValueError("Estrategia de extracción inválida.")
        if config.get("match_mode","EXACT_NORMALIZED") not in ("EXACT_NORMALIZED","CONTROLLED_FUZZY"):
            raise ValueError("Modo de comparación inválido.")
        entries = config.get("entries",[])
        if not entries or any(not normalize(e.get("original_value",""),config.get("normalization")) for e in entries):
            raise ValueError("Añade al menos una entrada válida a la lista.")
        keys=[normalize(e["original_value"],config.get("normalization")) for e in entries]
        if len(set(keys))!=len(keys):
            raise ValueError("Hay entradas duplicadas después de normalizar.")
        if config.get("normalization_level","STANDARD") not in ("STANDARD","EXTENDED"):
            raise ValueError("Nivel de normalización inválido.")
        sub=config.get("strategy_config",{})
        base=config.get("strategy","PHRASE_SPANS")
        if base in ("ANCHOR","CONTEXT") and not sub.get("anchor","").strip():
            raise ValueError("Indica el ancla de extracción.")
        if base=="REGEX":
            re.compile(sub["pattern"])
        if not .85 <= float(config.get("fuzzy_threshold",.95)) <= 1:
            raise ValueError("El umbral controlado debe estar entre 0.85 y 1.")
        if config.get("multiple_match_policy","AMBIGUOUS") not in ("AMBIGUOUS","FIRST","ALL"):
            raise ValueError("Política de coincidencias inválida.")
    if config.get("scope","DOCUMENT") not in ("DOCUMENT","FIRST_PAGE","PAGE"):
        raise ValueError("Alcance de búsqueda inválido.")
    if config.get("scope") == "PAGE" and int(config.get("page",1)) < 1:
        raise ValueError("Página inválida.")
    if not 0 <= float(config.get("minimum_confidence",1)) <= 1:
        raise ValueError("Confianza mínima inválida.")
    normalize("",config.get("normalization"))


def in_scope(page, config):
    scope = config.get("scope","DOCUMENT")
    return scope == "DOCUMENT" or page.number == (1 if scope=="FIRST_PAGE" else int(config.get("page",1)))


def windows(text, target, normalization):
    """Yield complete token spans, including original whitespace and punctuation."""
    token_pattern = re.compile(WORD.pattern+r"|[^\w\s]",re.UNICODE) if (normalization or {}).get("punctuation")=="KEEP" else WORD
    words = list(token_pattern.finditer(text))
    n = len(normalize(target,normalization).split())
    if not n or n > 64:
        return
    lengths = [n]
    if (normalization or {}).get("punctuation") == "REMOVE":
        lengths = range(max(1,n-1),min(64,n+2)+1)
    for i in range(len(words)):
        for size in lengths:
            if i+size <= len(words):
                start,end = words[i].start(),words[i+size-1].end()
                yield text[start:end],start,end


def phrase_spans(text, word_count=4):
    """Extract source phrases independently of the whitelist.

    Keep whole multiword lines. For OCR that puts one word on each line,
    form bounded spans of the configured length.
    """
    count=max(2,min(64,int(word_count)))
    run=[]
    def run_spans(items):
        for i in range(len(items)-count+1):
            start,end=items[i][0],items[i+count-1][1]
            yield text[start:end],start,end
    for line in re.finditer(r"[^\r\n]+|\r?\n",text):
        value=line.group()
        words=list(WORD.finditer(value))
        if len(words)==1 and value.strip()==words[0].group():
            run.append((line.start()+words[0].start(),line.start()+words[0].end()))
        elif value in ("\n","\r\n"):
            continue
        else:
            yield from run_spans(run)
            run=[]
            if len(words)>=2:
                start=line.start()+len(value)-len(value.lstrip())
                end=line.end()-(len(value)-len(value.rstrip()))
                yield text[start:end],start,end
    yield from run_spans(run)


def similarity(value, target, normalization=None, fuzzy=False, ocr=False):
    a,b = normalize(value,normalization),normalize(target,normalization)
    if a == b:
        return 1.0
    if ocr and ocr_normalize(a) == ocr_normalize(b):
        return .95
    if fuzzy and len(a)>=6 and len(b)>=6 and len(a.split())==len(b.split()):
        return difflib.SequenceMatcher(None,a,b,autojunk=False).ratio()
    return 0.0


def whitelist_match(value, config):
    entries = config.get("entries",[])
    norm_cfg = config.get("normalization",{})
    fuzzy = config.get("match_mode","EXACT_NORMALIZED") == "CONTROLLED_FUZZY"
    threshold = float(config.get("fuzzy_threshold",.95)) if fuzzy else 1.0
    ocr = fuzzy and config.get("normalization_level")=="EXTENDED" and config.get("ocr_tolerance",False)
    ranked = sorted(((similarity(value,e["original_value"],norm_cfg,True,ocr),e) for e in entries),
                    key=lambda x:(-x[0],x[1]["original_value"]))
    if not ranked:
        return {"accepted":False,"confidence":0,"reason":"EMPTY_WHITELIST","entry":None}
    score,best = ranked[0]
    accepted = score>=threshold if fuzzy else normalize(value,norm_cfg)==normalize(best["original_value"],norm_cfg)
    tied = [e for s,e in ranked if s>=threshold and abs(s-score)<.02] if accepted else []
    if score == 1:
        tied = [e for s,e in ranked if s == 1]
    distinct = {normalize(e["original_value"],norm_cfg) for e in tied}
    ambiguous = len(distinct)>1
    return {"accepted":accepted and not ambiguous,"confidence":score,"entry":best,
            "ambiguous":ambiguous,"reason":"AMBIGUOUS_WHITELIST" if ambiguous else
            "AUTHORIZED" if accepted else "WHITELIST_MISMATCH"}


def typed_matches(page, field, strategy, config, engine):
    if not in_scope(page,config):
        return
    normal = config.get("normalization",{})
    if strategy == "NEAR_EXACT_VALUE":
        expected = config["expected_text"]
        extended = config.get("normalization_level","STANDARD")=="EXTENDED" and config.get("ocr_tolerance",False)
        for value,start,end in windows(page.text,expected,normal):
            score = similarity(value,expected,normal,ocr=extended)
            if score and score >= float(config.get("minimum_confidence",1 if not extended else .95)):
                yield value,start,end,{"rule_type":"NEAR_EXACT_VALUE","expected_value":expected,
                    "normalized_value":normalize(value,normal),"match_confidence":score,"accepted":True,
                    "match_reason":"EXPECTED_TEXT"}
        return
    base = config.get("strategy","PHRASE_SPANS")
    if base == "PHRASE_SPANS":
        for value,start,end in phrase_spans(page.text,config.get("strategy_config",{}).get("phrase_words",4)):
            match = whitelist_match(value,config)
            yield value,start,end,{"rule_type":"NORMALIZED_TEXT_WHITELIST",
                "normalized_value":normalize(value,normal),"match_confidence":match["confidence"],
                "accepted":match["accepted"],"match_ambiguous":match.get("ambiguous",False),
                "whitelist_match":match["entry"],"match_reason":match["reason"]}
    else:
        for value,start,end in engine._matches(page,field,base,config.get("strategy_config",{})):
            match = whitelist_match(value,config)
            yield value,start,end,{"rule_type":"NORMALIZED_TEXT_WHITELIST",
                "normalized_value":normalize(value,normal),"match_confidence":match["confidence"],
                "accepted":match["accepted"],"match_ambiguous":match.get("ambiguous",False),
                "whitelist_match":match["entry"],"match_reason":match["reason"]}


def import_entries(path, normalization=None):
    with Path(path).open(encoding="utf-8-sig",newline="") as stream:
        reader = csv.DictReader(stream)
        if not reader.fieldnames:
            raise ValueError("CSV vacío.")
        key = next((k for k in reader.fieldnames if k.upper() in ("ORIGINAL_VALUE","VALUE","TEXT")),reader.fieldnames[0])
        return [entry(row[key],normalization,row.get("CANONICAL_VALUE") or None)
                for row in reader if row.get(key,"").strip()]


def export_entries(path, entries):
    with Path(path).open("w",encoding="utf-8-sig",newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(("ORIGINAL_VALUE","NORMALIZED_VALUE","CANONICAL_VALUE"))
        writer.writerows((e["original_value"],e["normalized_value"],e.get("canonical_value","")) for e in entries)


def discover_candidates(documents, field, strategy, config, normalization=None):
    """Group source spans for review without authorizing or changing rules."""
    from learning import ExtractionEngine
    groups = {}
    engine = ExtractionEngine()
    for doc in documents:
        for page in doc.pages:
            for value,start,end in engine._matches(page,field,strategy,config):
                key = normalize(value,normalization)
                if not key:
                    continue
                group = groups.setdefault(key,{"original_value":value,"normalized_value":key,
                                               "occurrences":0,"evidence":[]})
                group["occurrences"] += 1
                group["evidence"].append({"pdf":str(doc.path),"page":page.number,"start":start,"end":end,
                    "context":page.text[max(0,start-70):end+70]})
    return sorted(groups.values(),key=lambda g:(-g["occurrences"],g["normalized_value"]))


def record_review(repo, field_id, candidate, decision):
    from learning import dump, now, write
    if decision not in ("REJECTED","ADDED","EDITED"):
        raise ValueError("Decisión inválida.")
    write(repo,"INSERT INTO candidate_reviews122(field_id,original_value,normalized_value,decision,evidence_json,created_at) VALUES(?,?,?,?,?,?)",
          (field_id,candidate["original_value"],candidate["normalized_value"],decision,dump(candidate["evidence"]),now()))
