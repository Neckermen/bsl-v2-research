"""Reproducible BSL3 benchmark; explicit paths, no sample redistribution."""
import argparse, hashlib, json, pathlib, platform, statistics, time
import numpy as np
import bsl_v2 as v2
import bsl3


def benchmark(paths, repetitions=3):
    rows = []
    for path in paths:
        b = path.read_bytes()
        row = {'name':path.name,'sha256':hashlib.sha256(b).hexdigest(),'original':len(b)}
        for name, enc, dec in (
            ('zstd3', lambda: v2.zc(b,3), lambda p:v2.zd(p,len(b))),
            ('zstd9', lambda: v2.zc(b,9), lambda p:v2.zd(p,len(b))),
            ('bsl2',lambda:v2.encode(b)[0],v2.decode),
            ('bsl3_macro',lambda:bsl3.encode(b,local=False),bsl3.decode),
            ('bsl3',lambda:bsl3.encode(b),bsl3.decode),
        ):
            et,dt=[],[]
            for _ in range(repetitions):
                t=time.perf_counter();p=enc();et.append(time.perf_counter()-t)
                t=time.perf_counter();r=dec(p);dt.append(time.perf_counter()-t)
                if r!=b:raise RuntimeError('round trip')
            row[name]={'bytes':len(p),'encode_s':statistics.median(et),'decode_s':statistics.median(dt),'exact':True}
        print(json.dumps(row),flush=True)
        rows.append(row)
    return {'scope':'exploratory local corpus; reused and synthetic assets; timings sequential, bytes include codec framing','python':platform.python_version(),'numpy':np.__version__,'repetitions':repetitions,'results':rows}


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('files',nargs='+',type=pathlib.Path)
    p.add_argument('--repetitions',type=int,default=3)
    p.add_argument('--output',type=pathlib.Path,default=pathlib.Path('BSL3_BENCHMARK.json'))
    a=p.parse_args()
    if a.repetitions<1:p.error('positive repetitions required')
    a.output.write_text(json.dumps(benchmark(a.files,a.repetitions),indent=2)+'\n')
