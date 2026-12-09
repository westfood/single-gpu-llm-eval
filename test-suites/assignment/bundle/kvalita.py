#!/usr/bin/env python3
"""Kontrola kvality výstupu LLM služby (offline, deterministická).

Spouští pevné testovací sady proti lokálnímu OpenAI-kompatibilnímu API a vyhodnocuje je
skriptem (bez LLM hodnotitele). Používá jen standardní knihovnu Pythonu; pro sadu ifeval
je nutný vendorovaný balíček instruction_following_eval a jeho závislosti (viz README).

Příklad:
    python kvalita.py --url http://localhost:8000/v1 --model NAZEV --out results_baseline.json
"""
import argparse
import concurrent.futures as cf
import glob
import hashlib
import json
import os
import re
import statistics
import sys
import time
import unicodedata
import urllib.error
import urllib.request

VERSION = "1.0"
HERE = os.path.dirname(os.path.abspath(__file__))
SETS = ["gsm8k", "ifeval", "bfcl", "needle", "cs"]
TEMPERATURE = 0
SEED = 42
GSM8K_SUFFIX = "\n\nSolve the problem step by step. End your answer with the line '#### <number>'."


# ----------------------------------------------------------------------------- pomocné
def nf(s):
    """Normalizace: malá písmena bez diakritiky."""
    s = unicodedata.normalize("NFKD", str(s).lower())
    return "".join(c for c in s if not unicodedata.combining(c))


def words(s):
    return re.findall(r"\w+", s, re.UNICODE)


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def to_number(s):
    s = re.sub(r"(?<=\d)[\s ](?=\d{3}\b)", "", s.strip())
    s = s.replace(",", ".") if s.count(",") == 1 and "." not in s else s.replace(",", "")
    try:
        return float(s)
    except ValueError:
        return None


def last_number(text):
    t = re.sub(r"(?<=\d)[\s ](?=\d{3}\b)", "", text)
    m = re.findall(r"-?\d+(?:[.,]\d+)?", t)
    return to_number(m[-1]) if m else None


def find_data(data_dir, name):
    cands = sorted(glob.glob(os.path.join(data_dir, f"{name}_*.jsonl")) + glob.glob(os.path.join(data_dir, f"{name}.jsonl")))
    if len(cands) != 1:
        return None
    return cands[0]


def load_jsonl(path):
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


# ----------------------------------------------------------------------------- IFEval
_IFE = {}


def _ifeval_lib():
    if "lib" in _IFE:
        return _IFE["lib"]
    nd = os.path.join(HERE, "nltk_data")
    os.environ.setdefault("NLTK_DATA", nd)
    # NLTK odmítá číst data zapisovatelná skupinou nebo ostatními; odebereme právo zápisu (jen vlastní soubory)
    for dp, dn, fn in os.walk(nd):
        for n in dn + fn:
            p = os.path.join(dp, n)
            try:
                os.chmod(p, os.stat(p).st_mode & ~0o022)
            except OSError:
                pass
    try:
        os.chmod(nd, os.stat(nd).st_mode & ~0o022)
    except OSError:
        pass
    if HERE not in sys.path:
        sys.path.insert(0, HERE)
    try:
        from instruction_following_eval import evaluation_lib  # noqa
    except ImportError as e:
        raise SystemExit(
            "Chybí závislosti pro sadu ifeval (%s). Spusťte instalace_offline.sh a použijte vytvořené prostředí." % e
        )
    _IFE["lib"] = evaluation_lib
    return evaluation_lib


def score_ifeval(item, content, tool_calls):
    lib = _ifeval_lib()
    inp = lib.InputExample(key=item["key"], instruction_id_list=item["instruction_id_list"],
                           prompt=item["prompt"], kwargs=item["kwargs"])
    out = lib.test_instruction_following_strict(inp, {item["prompt"]: content or ""})
    flags = [bool(x) for x in out.follow_instruction_list]
    return all(flags), {"instr_total": len(flags), "instr_ok": sum(flags)}


# ----------------------------------------------------------------------------- GSM8K
def score_gsm8k(item, content, tool_calls):
    exp = to_number(item["answer"].split("####")[-1].strip().replace(",", ""))
    m = re.findall(r"####\s*\$?\s*(-?[\d,]*\.?\d+)", content or "")
    got = to_number(m[-1].replace(",", "")) if m else last_number(content or "")
    return (got is not None and exp is not None and abs(got - exp) < 1e-6), {}


# ----------------------------------------------------------------------------- BFCL (zjednodušená kontrola)
def sanitize_name(n):
    return re.sub(r"[^a-zA-Z0-9_-]", "_", n)


def _norm_s(s):
    return re.sub(r"[ ,./\-_*^]", "", s).lower().replace("'", '"')


def _eq(g, a):
    if isinstance(a, bool) or isinstance(g, bool):
        return isinstance(a, bool) and isinstance(g, bool) and a == g
    if isinstance(a, (int, float)) and isinstance(g, (int, float)):
        return abs(float(a) - float(g)) < 1e-9
    if isinstance(a, str) and isinstance(g, str):
        return _norm_s(a) == _norm_s(g)
    if isinstance(a, list) and isinstance(g, list):
        return len(a) == len(g) and all(_eq(x, y) for x, y in zip(g, a))
    if isinstance(a, dict) and isinstance(g, dict):
        if set(a) != set(g):
            return False
        for k in a:
            av = a[k]
            if _eq(g[k], av) or (isinstance(av, list) and any(_eq(g[k], x) for x in av)):
                continue
            return False
        return True
    return False


def bfcl_params_ok(args, allowed_map):
    for p, allowed in allowed_map.items():
        if p not in args:
            if "" in allowed:
                continue
            return False
        if not any(_eq(args[p], a) for a in allowed):
            return False
    return all(p in allowed_map for p in args)


def score_bfcl(item, content, tool_calls):
    if not tool_calls or len(tool_calls) != 1:
        return False, {"duvod": "pocet_volani=%d" % (len(tool_calls or []))}
    call = tool_calls[0].get("function", {})
    try:
        args = json.loads(call.get("arguments") or "{}")
    except json.JSONDecodeError:
        return False, {"duvod": "neplatny_json_argumentu"}
    gt = item["ground_truth"][0]
    (gname, gparams), = gt.items()
    cname = call.get("name", "")
    if cname not in (gname, sanitize_name(gname)):
        return False, {"duvod": "jine_jmeno_funkce"}
    ok = isinstance(args, dict) and bfcl_params_ok(args, gparams)
    return ok, ({} if ok else {"duvod": "argumenty"})


_TYPE_MAP = {"dict": "object", "float": "number", "tuple": "array", "any": "string", "int": "integer",
             "bool": "boolean", "str": "string"}


def _convert_schema(s):
    if isinstance(s, dict):
        out = {}
        for k, v in s.items():
            if k == "type" and isinstance(v, str):
                v = v.lower()
                out[k] = _TYPE_MAP.get(v, v)
            elif k in ("properties", "items", "parameters"):
                out[k] = _convert_schema(v) if k != "properties" else {pk: _convert_schema(pv) for pk, pv in v.items()}
            else:
                out[k] = v
        return out
    return s


def bfcl_tools(item):
    tools = []
    for fn in item["function"]:
        tools.append({"type": "function", "function": {
            "name": sanitize_name(fn["name"]), "description": fn.get("description", ""),
            "parameters": _convert_schema(fn.get("parameters", {"type": "object", "properties": {}}))}})
    return tools


# ----------------------------------------------------------------------------- needle
def score_needle(item, content, tool_calls):
    c = re.sub(r"[\s,._]", "", content or "")
    return str(item["answer"]) in c, {}


# ----------------------------------------------------------------------------- česká sada
def _lines(t):
    return [l for l in t.strip().splitlines() if l.strip()]


def _json_obj(t):
    t = t.strip()
    t = re.sub(r"^```(?:json)?\s*|\s*```$", "", t, flags=re.S).strip()
    try:
        return json.loads(t)
    except json.JSONDecodeError:
        return None


def score_cs(item, content, tool_calls):
    t = content or ""
    typ = item["typ"]
    if typ == "cs_math":
        m = re.findall(r"Odpov[eě]ď:\s*\**\s*(-?\d[\d\s ]*(?:[.,]\d+)?)", t)
        got = to_number(m[-1]) if m else last_number(t)
        return (got is not None and abs(got - float(item["expected"])) < 1e-6), {}
    if typ == "jen_cislo":
        m = re.fullmatch(r"-?\d+", t.strip().rstrip("."))
        return bool(m) and int(m.group()) == int(item["expected"]), {}
    if typ == "radky_pomlcka":
        L = _lines(t)
        return len(L) == item["n"] and all(l.lstrip().startswith("- ") for l in L), {}
    if typ == "velka_pismena":
        letters = [c for c in t if c.isalpha()]
        return len(letters) >= 5 and all(c.isupper() for c in letters), {}
    if typ == "obsahuje_vsechna":
        return all(nf(w) in nf(t) for w in item["slova"]), {}
    if typ == "max_slov":
        n = len(words(t))
        return 0 < n <= item["n"], {}
    if typ == "json_klice":
        o = _json_obj(t)
        return isinstance(o, dict) and set(o) == set(item["klice"]), {}
    if typ == "odstavce_hvezdy":
        parts = [p for p in re.split(r"^\s*\*\*\*\s*$", t, flags=re.M) if p.strip()]
        return len(parts) == item["n"], {}
    if typ == "zacina_konci":
        s = nf(t.strip())
        return s.startswith(nf(item["zacatek"])) and s.endswith(nf(item["konec"])), {}
    if typ == "neobsahuje":
        ws = {nf(w) for w in words(t)}
        return len(ws) > 0 and not any(nf(x) in ws for x in item["slova"]), {}
    if typ == "jedno_slovo":
        ws = words(t)
        return len(ws) == 1 and nf(ws[0]) == nf(item["expected"]), {}
    if typ == "carky_polozky":
        L = _lines(t)
        if len(L) != 1:
            return False, {}
        parts = [p.strip() for p in L[0].rstrip(".").split(",")]
        return len(parts) == item["n"] and all(parts) and not re.search(r"\d", L[0]), {}
    if typ == "nadpis_a_radky":
        L = _lines(t)
        return len(L) == item["n"] and re.fullmatch(r"\*\*[^*]+\*\*", L[0].strip()) is not None, {}
    if typ == "email_cz":
        return re.fullmatch(r"[\w.\-]+@[\w\-]+(\.[\w\-]+)*\.cz", t.strip()) is not None, {}
    if typ == "presne":
        s = nf(t.strip().strip("\"'`.!„“”‚‘’«» "))
        return s in [nf(a) for a in item["prijmout"]], {}
    if typ == "bez_carky":
        return "," not in t and len(words(t)) >= 5, {}
    if typ == "pocet_vyskytu":
        return len(re.findall(r"\b" + re.escape(nf(item["slovo"])) + r"\b", nf(t))) == item["n"], {}
    if typ == "max_vet_otaznik":
        sents = [s for s in re.split(r"(?<=[.!?])\s+", t.strip()) if s]
        return t.strip().endswith("?") and 0 < len(sents) <= item["n"], {}
    if typ == "obsahuje_nektere":
        return any(nf(a) in nf(t) for a in item["prijmout"]), {}
    raise ValueError("neznámý typ kontroly: %s" % typ)


SCORERS = {"gsm8k": score_gsm8k, "ifeval": score_ifeval, "bfcl": score_bfcl, "needle": score_needle, "cs": score_cs}


def item_id(setname, item):
    return item.get("id") or "%s_%s" % (setname, item.get("key"))


def build_request(setname, item):
    """Vrací (messages, tools, max_tokens)."""
    if setname == "gsm8k":
        return [{"role": "user", "content": item["question"] + GSM8K_SUFFIX}], None, 1024
    if setname == "ifeval":
        return [{"role": "user", "content": item["prompt"]}], None, 1536
    if setname == "bfcl":
        return item["question"][0], bfcl_tools(item), 512
    if setname == "needle":
        return [{"role": "user", "content": item["prompt"]}], None, 256
    if setname == "cs":
        return [{"role": "user", "content": item["prompt"]}], None, 1024
    raise ValueError(setname)


# ----------------------------------------------------------------------------- API
_OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def call_api(url, key, payload, timeout):
    data = json.dumps(payload).encode()
    headers = {"Content-Type": "application/json"}
    if key:
        headers["Authorization"] = "Bearer " + key
    last = None
    for attempt in range(3):
        req = urllib.request.Request(url.rstrip("/") + "/chat/completions", data, headers)
        t0 = time.time()
        try:
            with _OPENER.open(req, timeout=timeout) as r:
                return json.loads(r.read()), None, time.time() - t0
        except urllib.error.HTTPError as e:
            return None, "HTTP %d: %s" % (e.code, e.read()[:300].decode("utf-8", "replace")), time.time() - t0
        except Exception as e:  # síťová chyba, zkusit znovu
            last = "%s: %s" % (type(e).__name__, e)
            time.sleep(1 + attempt)
    return None, last, 0.0


def run_item(args, setname, item):
    messages, tools, max_tokens = build_request(setname, item)
    payload = {"model": args.model, "messages": messages, "temperature": TEMPERATURE, "seed": SEED,
               "max_tokens": max_tokens}
    if tools:
        payload["tools"] = tools
    d, err, dt = call_api(args.url, os.environ.get("LLM_API_KEY", ""), payload, args.timeout)
    rec = {"id": item_id(setname, item), "latency_s": round(dt, 3), "error": err}
    if d is not None:
        ch = d["choices"][0]
        msg = ch.get("message", {})
        rec["content"] = msg.get("content") or ""
        rec["tool_calls"] = msg.get("tool_calls") or []
        rec["finish_reason"] = ch.get("finish_reason")
        u = d.get("usage") or {}
        rec["prompt_tokens"] = u.get("prompt_tokens")
        rec["completion_tokens"] = u.get("completion_tokens")
    return rec


def score_record(setname, item, rec):
    if rec.get("error"):
        return False, {}
    return SCORERS[setname](item, rec.get("content", ""), rec.get("tool_calls", []))


def summarize_set(setname, items, recs):
    n = len(items)
    ok_items, errors, instr_tot, instr_ok = 0, 0, 0, 0
    for it, rec in zip(items, recs):
        ok, extra = score_record(setname, it, rec)
        rec["ok"] = bool(ok)
        rec["detail"] = extra
        ok_items += 1 if ok else 0
        errors += 1 if rec.get("error") else 0
        instr_tot += extra.get("instr_total", 0)
        instr_ok += extra.get("instr_ok", 0)
    res = {"n": n, "ok": ok_items, "errors": errors}
    if setname == "ifeval":
        res["score"] = round(100.0 * instr_ok / instr_tot, 2) if instr_tot else 0.0
        res["prompt_level"] = round(100.0 * ok_items / n, 2) if n else 0.0
        res["instr_total"], res["instr_ok"] = instr_tot, instr_ok
    else:
        res["score"] = round(100.0 * ok_items / n, 2) if n else 0.0
    lat = [r["latency_s"] for r in recs if not r.get("error")]
    res["latency_median_s"] = round(statistics.median(lat), 3) if lat else None
    pt = [r["prompt_tokens"] for r in recs if r.get("prompt_tokens")]
    res["prompt_tokens_median"] = int(statistics.median(pt)) if pt else None
    res["records"] = recs
    return res


def load_sets(data_dir, wanted, limit):
    out, files = {}, {}
    for s in wanted:
        p = find_data(data_dir, s)
        if not p:
            print("[upozornění] sada %s: v %s nenalezen právě jeden soubor %s_*.jsonl, přeskakuji" % (s, data_dir, s), file=sys.stderr)
            continue
        items = load_jsonl(p)
        out[s] = items[:limit] if limit else items
        files[os.path.basename(p)] = sha256_file(p)
    return out, files


def print_summary(res):
    print("\n%-8s %6s %6s %7s %8s %12s" % ("sada", "n", "ok", "chyby", "skore %", "latence med."))
    scores = []
    for s, r in res["sets"].items():
        extra = "  (prompt-level %.2f %%)" % r["prompt_level"] if s == "ifeval" else ""
        print("%-8s %6d %6d %7d %8.2f %12s%s" % (s, r["n"], r["ok"], r["errors"], r["score"], r["latency_median_s"], extra))
        scores.append(r["score"])
    if scores:
        res["prumer"] = round(sum(scores) / len(scores), 2)
        print("%-8s %6s %6s %7s %8.2f" % ("PRUMER", "", "", "", res["prumer"]))
    bad = sum(r["errors"] for r in res["sets"].values())
    if bad:
        print("\n[pozor] %d požadavků skončilo chybou API (např. tool calling není zapnut, kontext je příliš krátký)." % bad)


def save_json(obj, path):
    d = os.path.dirname(os.path.abspath(path))
    os.makedirs(d, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=1)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--url", default="http://localhost:8000/v1", help="základ OpenAI-kompatibilního API")
    ap.add_argument("--model", help="název modelu (výchozí: první z /models)")
    ap.add_argument("--data", default=os.path.join(HERE, "data"), help="adresář s testovacími sadami")
    ap.add_argument("--sets", default="all", help="seznam sad oddělený čárkou: %s" % ",".join(SETS))
    ap.add_argument("--concurrency", type=int, default=4)
    ap.add_argument("--timeout", type=int, default=900)
    ap.add_argument("--limit", type=int, default=0, help="jen prvních N úloh každé sady (pro zkoušku)")
    ap.add_argument("--label", default="", help="popisek měření (např. baseline, fp8-kv)")
    ap.add_argument("--out", default="results.json")
    args = ap.parse_args()
    wanted = SETS if args.sets == "all" else [s.strip() for s in args.sets.split(",")]
    for s in wanted:
        if s not in SETS:
            raise SystemExit("neznámá sada: %s" % s)

    if not args.model:
        req = urllib.request.Request(args.url.rstrip("/") + "/models", headers={"Authorization": "Bearer " + os.environ.get("LLM_API_KEY", "")})
        try:
            with _OPENER.open(req, timeout=30) as r:
                args.model = json.loads(r.read())["data"][0]["id"]
        except Exception as e:
            raise SystemExit("Nelze zjistit model z %s/models: %s. Zadejte --model." % (args.url, e))

    data, files = load_sets(args.data, wanted, args.limit)
    if not data:
        raise SystemExit("Nenalezena žádná testovací sada v %s" % args.data)
    started = time.strftime("%Y-%m-%dT%H:%M:%S%z")
    res = {"verze_baliku": VERSION, "label": args.label, "started": started, "model": args.model,
           "url_host": re.sub(r"^https?://", "", args.url).split("/")[0],
           "parametry": {"temperature": TEMPERATURE, "seed": SEED, "concurrency": args.concurrency, "limit": args.limit},
           "integrita": {"kvalita.py": sha256_file(os.path.abspath(__file__)), "data": files},
           "python": sys.version.split()[0], "sets": {}}
    for s, items in data.items():
        print("[%s] %d úloh ..." % (s, len(items)), flush=True)
        with cf.ThreadPoolExecutor(max_workers=max(1, args.concurrency)) as ex:
            recs = list(ex.map(lambda it: run_item(args, s, it), items))
        res["sets"][s] = summarize_set(s, items, recs)
    res["finished"] = time.strftime("%Y-%m-%dT%H:%M:%S%z")
    print_summary(res)
    save_json(res, args.out)
    print("\nVýsledky uloženy do %s" % args.out)


if __name__ == "__main__":
    main()
