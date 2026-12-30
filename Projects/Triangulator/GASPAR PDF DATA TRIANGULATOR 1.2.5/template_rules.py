"""Generic, declarative template rule interpreter. No document-specific code."""
import re
import unicodedata

KINDS={"regex","condition","field","header_numbers","near_label","lexicon","segment_regex","fragmented_case"}


def dependencies(config):
    found=set(config.get("depends_on",[]))
    def visit(obj):
        if isinstance(obj,dict):
            for key,value in obj.items():
                if key in ("field","exclude_field") and isinstance(value,str): found.add(value)
                elif isinstance(value,(dict,list)): visit(value)
        elif isinstance(obj,list):
            for value in obj: visit(value)
    visit(config.get("steps",[]))
    return found


class TextView:
    def __init__(self,source,mode="FOLD_UPPER",flatten=False):
        self.source=source
        chars=[]; self.positions=[]
        for i,char in enumerate(source):
            text=char if mode=="NONE" else "".join(c for c in unicodedata.normalize("NFKD",char)
                if not unicodedata.combining(c)).upper()
            for c in text:
                if (mode!="NONE" or flatten) and c in " \t\r\n" and (flatten or c in " \t"):
                    c=" "
                    if chars and chars[-1]==" ": continue
                chars.append(c); self.positions.append(i)
        self.text="".join(chars)

    def span(self,a,b):
        if a<0 or b<=a or b>len(self.positions): return None
        return self.positions[a],self.positions[b-1]+1


def condition(expr,text,context):
    if not expr: return True
    if "all" in expr: return all(condition(x,text,context) for x in expr["all"])
    if "any" in expr: return any(condition(x,text,context) for x in expr["any"])
    if "not" in expr: return not condition(expr["not"],text,context)
    if "regex" in expr: return bool(re.search(expr["regex"],text,re.I|re.M))
    if "field" in expr:
        value=context.get(expr["field"])
        if "equals" in expr: return str(value or "").casefold()==str(expr["equals"]).casefold()
        if expr.get("numeric"): return str(value or "").isdigit()
        return bool(value) if expr.get("nonempty",True) else not value
    raise ValueError("Condición desconocida")


def validate(config):
    if config.get("normalization","FOLD_UPPER") not in ("FOLD_UPPER","NONE"):
        raise ValueError("Normalización inválida")
    if not isinstance(config.get("steps"),list) or not config["steps"]:
        raise ValueError("La regla requiere pasos")
    required={"regex":("patterns",),"condition":("when","value"),"field":("field",),
              "header_numbers":("pattern","stop","index"),"near_label":("label","fallback","cut","pattern"),
              "lexicon":("values","marker"),"segment_regex":("start","stop","patterns"),
              "fragmented_case":("prefix_patterns","complete_patterns")}
    for step in config["steps"]:
        if not isinstance(step,dict) or step.get("kind") not in required:
            raise ValueError("Tipo de paso inválido")
        if any(k not in step for k in required[step["kind"]]):
            raise ValueError("Configuración incompleta: "+step["kind"])
    def check(obj):
        if isinstance(obj,dict):
            if "kind" in obj and obj["kind"] not in KINDS: raise ValueError("Paso desconocido: "+obj["kind"])
            for key in ("regex","pattern","label","fallback","cut","marker","stop"):
                if isinstance(obj.get(key),str) and obj[key]: re.compile(obj[key],re.I|re.M)
            if isinstance(obj.get("strip_suffix"),str) and obj["strip_suffix"]:
                re.compile(obj["strip_suffix"],re.I|re.M)
            for key in ("patterns","start","prefix_patterns","complete_patterns"):
                for pat in obj.get(key,[]): re.compile(pat,re.I|re.M)
            for v in obj.values():
                if isinstance(v,(dict,list)): check(v)
        elif isinstance(obj,list):
            for v in obj: check(v)
    check(config)


def transform(value,mode):
    if mode=="COMPACT": return re.sub(r"\s+","",value).replace("–","-")
    if mode=="TITLE": return value.title()
    if mode=="SOURCE": return value
    if mode=="SOURCE_CLEAN": return re.sub(r"[ \t\r\n]+"," ",value).strip(" \t\r\n:;,-")
    return value.strip()


def evaluate(config,source,context):
    """Return (value, source offsets, reason). Steps are tried in configured order."""
    mode=config.get("normalization","FOLD_UPPER")
    view=TextView(source,mode)
    flat=TextView(source,mode,True)
    for step in config["steps"]:
        if not condition(step.get("when"),view.text,context): continue
        kind=step["kind"]; match=None; span=None; value=None
        if kind=="condition":
            if condition(step.get("when"),view.text,context): value=step.get("value","")
        elif kind=="field":
            value=context.get(step["field"])
        elif kind=="regex":
            v=flat if step.get("flatten") else view
            text=v.text
            if step.get("lines"): text="\n".join(text.splitlines()[:int(step["lines"])])
            for pattern in step["patterns"]:
                match=re.search(pattern,text,re.I|re.M)
                if match: break
            if match:
                group=step.get("group",0)
                span=v.span(*match.span(group))
                value=step.get("value",match.group(group))
        elif kind=="header_numbers":
            lines=[m for m in re.finditer(r"[^\r\n]+",view.text) if m.group().strip()]
            stop=next((i for i,m in enumerate(lines[:step.get("header_lines",35)])
                       if any(s in m.group() for s in step["stop"])),None)
            excluded=re.sub(r"\D","",str(context.get(step.get("exclude_field"),"") or ""))
            found=[]; seen=set()
            candidates=lines[:stop] if stop is not None else lines[:step.get("search_lines",8)]
            for line_index,line in enumerate(candidates):
                if line_index>=step.get("candidate_lines",8): continue
                val=line.group().strip()
                if not re.fullmatch(step["pattern"],val) or val in seen: continue
                if excluded and (val in excluded or excluded in val): continue
                seen.add(val); found.append((val,view.span(line.start()+line.group().find(val),
                                                         line.start()+line.group().find(val)+len(val))))
            if len(found)>step["index"]: value,span=found[step["index"]]
        elif kind=="lexicon":
            lines=[m for m in re.finditer(r"[^\r\n]+",view.text) if m.group().strip()]
            scopes=[m for m in lines[:step.get("lines",40)] if re.search(step["marker"],m.group(),re.I)]
            scopes+=lines[:step.get("fallback_lines",25)]
            for line in scopes:
                for word in sorted(step["values"],key=len,reverse=True):
                    m=re.search(re.escape(word),line.group(),re.I)
                    if m:
                        value=m.group(); span=view.span(line.start()+m.start(),line.start()+m.end()); break
                if value: break
        elif kind=="near_label":
            lines=[m for m in re.finditer(r"[^\r\n]+",view.text)]
            def clean(line):
                raw=re.split(step["cut"],line.group(),maxsplit=1,flags=re.I)[0].strip(" \t:;,-.|")
                if step.get("strip_suffix"):
                    raw=re.sub(step["strip_suffix"],"",raw,flags=re.I).strip(" \t:;,-.|")
                if any(x in raw for x in step.get("excluded",[])): return None
                if not step.get("min_words",1)<=len(raw.split())<=step.get("max_words",100): return None
                if not re.fullmatch(step["pattern"],raw,re.I): return None
                if re.search(r"\d",raw): return None
                if not re.search(r"[A-ZÁÉÍÓÚÜÑ][A-ZÁÉÍÓÚÜÑ]+",raw,re.I): return None
                words=[word for word in re.findall(r"[A-ZÁÉÍÓÚÜÑ]+(?:[.'-][A-ZÁÉÍÓÚÜÑ]*)?",raw,re.I)
                       if word.strip(".'-")]
                if len(words)<2: return None
                start=line.start()+line.group().find(raw)
                return raw,view.span(start,start+len(raw))
            order=[]
            for i,line in enumerate(lines):
                if re.search(step["label"],line.group(),re.I):
                    order.extend([i,*range(i-1,max(-1,i-step.get("before",5)-1),-1),
                                  *range(i+1,min(len(lines),i+step.get("after",3)+1))])
            for i,line in enumerate(lines):
                if re.fullmatch(step["fallback"],line.group().strip(),re.I):
                    order.extend(range(i+1,min(len(lines),i+step.get("fallback_after",4)+1)))
            for i in order:
                result=clean(lines[i])
                if result: value,span=result; break
        elif kind=="fragmented_case":
            complete=[]
            for pattern in step["complete_patterns"]:
                complete.extend(re.finditer(pattern,view.text,re.I|re.M))
            for match in complete:
                group=match.group(step.get("group",1))
                candidate=transform(re.sub(r"\s+","",group).replace("–","-"),"COMPACT")
                if re.search(r"\d{4}",candidate):
                    span=view.span(*match.span(step.get("group",1)))
                    value=candidate
                    break
            if value is None:
                label_matches=[]
                for pattern in step["prefix_patterns"]:
                    label_matches.extend(re.finditer(pattern,view.text,re.I|re.M))
                for match in label_matches:
                    prefix=transform(re.sub(r"\s+","",match.group(step.get("prefix_group",1))).replace("–","-"),"COMPACT")
                    if not re.search(r"\d{4}",prefix):
                        continue
                    neighborhood=view.text[max(0,match.start()-80):match.end()+200]
                    for pattern in step["complete_patterns"]:
                        nearby=re.search(pattern,neighborhood,re.I|re.M)
                        if nearby:
                            candidate=transform(re.sub(r"\s+","",nearby.group(step.get("group",1))).replace("–","-"),"COMPACT")
                            if candidate.startswith(prefix[:4]) and re.search(r"\d{4}",candidate):
                                start=max(0,match.start()-80)+nearby.start(step.get("group",1))
                                end=max(0,match.start()-80)+nearby.end(step.get("group",1))
                                span=view.span(start,end)
                                value=candidate
                                break
                    if value is not None:
                        break
        elif kind=="segment_regex":
            start=next((m for p in step["start"] if (m:=re.search(p,flat.text,re.I))),None)
            if start:
                offset=start.start(); tail=flat.text[offset:offset+step.get("max_chars",1800)]
                stop=re.search(step["stop"],tail[step.get("skip",0):],re.I)
                if stop: tail=tail[:step.get("skip",0)+stop.start()]
                for p in step["patterns"]:
                    m=re.search(p,tail,re.I)
                    if m:
                        group=step.get("group",0); value=m.group(group)
                        span=flat.span(offset+m.start(group),offset+m.end(group)); break
                if value is None:
                    for word,num in step.get("word_values",{}).items():
                        m=re.search(r"\b"+re.escape(word)+r"\s+DIAS?\b",tail,re.I)
                        if m: value=str(num); span=flat.span(offset+m.start(),offset+m.end()); break
        if value is not None and str(value)!="":
            if step.get("transform")=="SOURCE" and span:
                value=source[span[0]:span[1]]
            elif step.get("transform")=="SOURCE_CLEAN" and span:
                value=transform(source[span[0]:span[1]],"SOURCE_CLEAN")
            return transform(str(value),step.get("transform","")),span,kind
    return config.get("default",""),None,"default"
