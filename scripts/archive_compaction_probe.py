"""Measure reversible text compaction on saved synthetic histories, using only the CPU tokenizer."""
import argparse
import json
import re
import statistics
import time
from pathlib import Path

HEADER = 'Řádky @ mají sloupce DDThh:mm:ss,host,služba,zpráva. Datum 2026-11-DD, čas UTC, level INFO. Zprávy: A=request completed status=200 duration=<n>ms; B=connection pool size=<n>; C=batch <n> processed in <m> ms; D=checkpoint written seq=<n>; E=heartbeat ok queue=<n>.\n'
LINE = re.compile(r'2026-11-(\d{2}T\d{2}:\d{2}:\d{2})Z host-(\d+) svc=(\w+) level=INFO msg="([^"]*)"')
FORMS = {'A': ('request completed status=200 duration=', 'ms'), 'B': ('connection pool size=', ''),
         'C': ('batch ', ' processed in ', ' ms'), 'D': ('checkpoint written seq=', ''), 'E': ('heartbeat ok queue=', '')}

def compact(text):
    rows = []
    for line in text.split('\n'):
        if line.startswith(('@','!')):
            rows.append('!' + line)
            continue
        match = LINE.fullmatch(line)
        if match:
            when, host, service, msg = match.groups()
            for code, parts in FORMS.items():
                values = re.fullmatch(r'([0-9]+)'.join(map(re.escape, parts)), msg)
                if values:
                    rows.append('@' + ','.join((when, host, service, code, *values.groups())))
                    break
            else:
                rows.append(line)
        else:
            rows.append(line)
    return HEADER + '\n'.join(rows)

def expand(text):
    rows = []
    for line in text.removeprefix(HEADER).split('\n'):
        if line.startswith('@'):
            when,host,service,code,*values = line[1:].split(',')
            parts = FORMS[code]
            msg = ''.join(a+b for a,b in zip(parts, values)) + parts[-1]
            line = f'2026-11-{when}Z host-{host} svc={service} level=INFO msg="{msg}"'
        elif line.startswith('!'):
            line = line[1:]
        rows.append(line)
    return '\n'.join(rows)

def main():
    from tokenizers import Tokenizer
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('tokenizer',type=Path)
    parser.add_argument('histories',type=Path)
    args=parser.parse_args()
    tokenizer=Tokenizer.from_file(str(args.tokenizer))
    for tier in (4096,8192,16000,26000):
        data=json.loads((args.histories/f'histories-{tier}.json').read_text())
        rows=[]
        for history in data:
            text=history[1]['content']
            start=time.perf_counter()
            representation=compact(text)
            elapsed=time.perf_counter()-start
            if expand(representation)!=text:
                raise ValueError('Round-trip failed')
            before,after=[len(tokenizer.encode(x,add_special_tokens=False).ids) for x in (text,representation)]
            rows.append((before,after,elapsed))
        print(json.dumps(dict(context=tier,histories=len(rows),source_tokens=sum(r[0] for r in rows),
                              compressed_tokens=sum(r[1] for r in rows),median_cpu_ms=1000*statistics.median(r[2] for r in rows),
                              exact_roundtrips=len(rows))),flush=True)
if __name__=='__main__':main()
