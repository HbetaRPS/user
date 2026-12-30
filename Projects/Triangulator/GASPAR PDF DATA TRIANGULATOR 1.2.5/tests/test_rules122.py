import csv
import json
import tempfile
import unittest
from pathlib import Path

from learning import Document, Page, ExtractionEngine, RuleStore, query
from rules122 import (discover_candidates, entry, export_entries, import_entries, normalize,
                      record_review, validate, whitelist_match)
from triangulator import Repository
from core12 import migrate12


def document(text):
    return Document(Path("sample.pdf"),[Page(1,text,"NATIVE")],{},"fixture")


def field(strategy,config,cardinality="SINGLE",examples=()):
    return {"name":"VALUE","id":1,"rules":[{"id":"r","version":1,"strategy":strategy,
            "config_json":json.dumps(config)}],"anchors":[],"examples":[{"value":v} for v in examples],
            "cardinality":cardinality,"validation_pattern":""}


def extract(text,strategy,config,**kwargs):
    return ExtractionEngine().extract_field(document(text),field(strategy,config,**kwargs))


class Rules122Tests(unittest.TestCase):
    def test_near_exact_normalization_and_offsets(self):
        cfg={"expected_text":"TRIBUNAL GENERAL DE JUSTICIA","normalization_level":"STANDARD",
             "minimum_confidence":1}
        for text in ("TRIBUNAL GENERAL DE JUSTICIA","tribunal general de justicia",
                     "TRIBUNAL  GENÉRAL\nDE, JUSTICIA"):
            r=extract(text,"NEAR_EXACT_VALUE",cfg)
            self.assertEqual(r["status"],"EXTRACTED")
            c=r["candidates"][0]
            self.assertEqual(text[c["start"]:c["end"]],c["original_value"])
        self.assertEqual(extract("TRIBUNAL GENERAL DE JUSTICIAS","NEAR_EXACT_VALUE",cfg)["status"],"NOT_FOUND")
        self.assertEqual(extract("TRIBUNAL GENERAL DE JUSTICIA\nTRIBUNAL GENERAL DE JUSTICIA",
                                 "NEAR_EXACT_VALUE",cfg)["candidate_count"],1)

    def test_ocr_is_explicit_and_bounded(self):
        cfg={"expected_text":"TRIBUNAL GENERAL","normalization_level":"STANDARD","minimum_confidence":.95}
        self.assertEqual(extract("TRIBUNAL GENERAL","NEAR_EXACT_VALUE",cfg)["status"],"EXTRACTED")
        self.assertEqual(extract("TRIBUNAL GENERA1","NEAR_EXACT_VALUE",cfg)["status"],"NOT_FOUND")
        cfg.update(normalization_level="EXTENDED",ocr_tolerance=True)
        self.assertEqual(extract("TRIBUNAL GENERA1","NEAR_EXACT_VALUE",cfg)["status"],"EXTRACTED")
        self.assertEqual(extract("TRIBUNAL PENAL","NEAR_EXACT_VALUE",cfg)["status"],"NOT_FOUND")

    def test_whitelist_whole_candidate_and_canonical(self):
        cfg={"strategy":"ANCHOR","strategy_config":{"anchor":"LABEL:","span_words":4},
             "entries":[entry("TRIBUNAL DE PRIMERA INSTANCIA",canonical="FIRST COURT")]}
        r=extract("LABEL: TRIBUNAL DE PRIMERA INSTANCIA","NORMALIZED_TEXT_WHITELIST",cfg)
        self.assertEqual(r["status"],"EXTRACTED")
        self.assertEqual(r["value"],"TRIBUNAL DE PRIMERA INSTANCIA")
        cfg["use_canonical"]=True
        self.assertEqual(extract("LABEL: TRIBUNAL DE PRIMERA INSTANCIA","NORMALIZED_TEXT_WHITELIST",cfg)["value"],"FIRST COURT")
        cfg["strategy_config"]["span_words"]=5
        r=extract("LABEL: TRIBUNAL DE PRIMERA INSTANCIA ESPECIAL","NORMALIZED_TEXT_WHITELIST",cfg)
        self.assertEqual(r["status"],"WHITELIST_MISMATCH")
        self.assertIsNone(r["value"])
        self.assertIn("ESPECIAL",r["candidates"][0]["original_value"])
        self.assertEqual(r["candidates"][0]["match_reason"],"WHITELIST_MISMATCH")

    def test_fuzzy_ambiguity_and_policies(self):
        cfg={"strategy":"PHRASE_SPANS","entries":[entry("ALPHA COURT"),entry("BETA COURT")]}
        r=extract("ALPHA COURT\nBETA COURT","NORMALIZED_TEXT_WHITELIST",cfg)
        self.assertEqual(r["status"],"AMBIGUOUS")
        cfg["multiple_match_policy"]="ALL"
        self.assertEqual(set(extract("ALPHA COURT\nBETA COURT","NORMALIZED_TEXT_WHITELIST",cfg)["value"]),
                         {"ALPHA COURT","BETA COURT"})
        cfg["multiple_match_policy"]="FIRST"
        self.assertEqual(extract("ALPHA COURT\nBETA COURT","NORMALIZED_TEXT_WHITELIST",cfg)["status"],"EXTRACTED")
        cfg={"entries":[entry("TRIBUNAL GENERAL")],"match_mode":"CONTROLLED_FUZZY","fuzzy_threshold":.9}
        self.assertTrue(whitelist_match("TRIBUNAL GENERA1",cfg)["accepted"])
        cfg["match_mode"]="EXACT_NORMALIZED"
        self.assertFalse(whitelist_match("TRIBUNAL GENERA1",cfg)["accepted"])
        with self.assertRaises(ValueError):
            validate("NORMALIZED_TEXT_WHITELIST",{"entries":[]})

    def test_phrase_extraction_precedes_whitelist_filter(self):
        cfg={"strategy":"PHRASE_SPANS","entries":[entry("ALPHA COURT")]}
        r=extract("ALPHA COURT SPECIAL\nOTHER COURT","NORMALIZED_TEXT_WHITELIST",cfg)
        self.assertEqual(r["status"],"WHITELIST_MISMATCH")
        self.assertIsNone(r["value"])
        self.assertEqual({c["original_value"] for c in r["candidates"]},
                         {"ALPHA COURT SPECIAL","OTHER COURT"})
        r=extract("ALPHA\nCOURT","NORMALIZED_TEXT_WHITELIST",
                  dict(cfg,strategy_config={"phrase_words":2}))
        self.assertEqual(r["value"],"ALPHA\nCOURT")

    def test_normalization_csv_and_reviews(self):
        self.assertEqual(normalize("  ÁRBOL,\n  CENTRAL "), "arbol central")
        self.assertNotEqual(normalize("A-B",{"punctuation":"KEEP"}),normalize("A B",{"punctuation":"KEEP"}))
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"entries.csv"
            export_entries(p,[entry("Árbol, Central",canonical="Tree")])
            self.assertEqual(import_entries(p)[0]["original_value"],"Árbol, Central")
            db=Path(tmp)/"db.sqlite3"
            repo=Repository(db)
            try:
                migrate12(repo,db)
                pid=repo.create_profile("P")
                repo.save_field(pid,"VALUE","","",[])
                fid=repo.get_fields(pid)[0]["id"]
                groups=discover_candidates([document("LABEL: ALPHA COURT\nLABEL: ALPHA COURT")],
                    field("ANCHOR",{}),"ANCHOR",{"anchor":"LABEL","span_words":2})
                self.assertEqual(groups[0]["occurrences"],2)
                record_review(repo,fid,groups[0],"REJECTED")
                self.assertEqual(query(repo,"SELECT decision FROM candidate_reviews122")[0]["decision"],"REJECTED")
                rid=RuleStore(repo).save(fid,"NEAR_EXACT_VALUE",{"expected_text":"ALPHA COURT"})
                self.assertEqual(query(repo,"SELECT rule_type FROM rule_definitions122 WHERE rule_id=?",(rid,))[0]["rule_type"],
                                 "NEAR_EXACT_VALUE")
            finally:
                repo.close()

    def test_variable_examples_do_not_generalize_words(self):
        r=extract("ESTADO DE LA SALA CAGUAS BAYAMON","MULTI_EXAMPLE",{},
                  examples=("CAGUAS","BAYAMON"))
        self.assertEqual({c["value"] for c in r["candidates"]},{"CAGUAS","BAYAMON"})
        self.assertEqual(r["status"],"AMBIGUOUS")
        r=extract("ID ABC123 ID ABC456 OTHER","MULTI_EXAMPLE",{},examples=("ABC111","ABC222"))
        self.assertEqual({c["value"] for c in r["candidates"]},{"ABC123","ABC456"})

    def test_active_whitelist_guards_legacy_candidates(self):
        f=field("REGEX",{"pattern":r"[A-Z ]+"})
        cfg={"strategy":"PHRASE_SPANS","entries":[entry("ALPHA COURT")]}
        f["rules"].append({"id":"w","version":1,"strategy":"NORMALIZED_TEXT_WHITELIST","config_json":json.dumps(cfg)})
        r=ExtractionEngine().extract_field(document("OTHER COURT"),f)
        self.assertEqual(r["status"],"WHITELIST_MISMATCH")
        self.assertIsNone(r["value"])

    def test_test_csv_regression_contexts(self):
        path=Path(__file__).parent/"fixtures/TEST.csv"
        with path.open(encoding="utf-8-sig",newline="") as stream:
            rows=[r for r in csv.DictReader(stream) if r["FIELD_NAME"]=="TRIBUNAL"]
        self.assertEqual(len(rows),792)
        self.assertTrue(all(r["STATUS"]=="AMBIGUOUS" for r in rows))
        cfg={"strategy":"PHRASE_SPANS","entries":[entry(v) for v in
             ("TRIBUNAL GENERAL DE JUSTICIA","TRIBUNAL DE PRIMERA INSTANCIA","TRIBUNAL DE APELACIONES")]}
        values=set()
        for text in {r["MATCHED_TEXT"] for r in rows}:
            result=extract(text,"NORMALIZED_TEXT_WHITELIST",cfg)
            values.update(normalize(c["original_value"]) for c in result["candidates"] if c["valid"])
        self.assertIn("tribunal de primera instancia",values)
        self.assertTrue(values <= {normalize(e["original_value"]) for e in cfg["entries"]})
        self.assertLess(len(values),len(rows))


if __name__=="__main__":
    unittest.main()
