"""Reproduce the audio comparison on supplied PCM16 WAV files."""
import argparse, hashlib, json, pathlib, subprocess, tempfile, time
import bsl_v2 as base, bsl_audio as first, bsl_audio_final as final

def main():
    p=argparse.ArgumentParser()
    p.add_argument("files",nargs="+",type=pathlib.Path)
    p.add_argument("--output",type=pathlib.Path,default=pathlib.Path("audio_benchmark.json"))
    args=p.parse_args()
    rows=[]
    for path in args.files:
        raw=path.read_bytes()
        row={"name":path.name,"original":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
        for name,enc,dec in [("bsl_v2",lambda x:base.encode(x)[0],base.decode),("bsa2",first.encode,first.decode),("bsa3",final.encode,final.decode)]:
            t=time.perf_counter(); blob=enc(raw); en=time.perf_counter()-t
            t=time.perf_counter(); restored=dec(blob); de=time.perf_counter()-t
            if restored!=raw: raise ValueError(name+" mismatch")
            row[name]={"bytes":len(blob),"encode_s":en,"decode_s":de,"exact":True}
        with tempfile.TemporaryDirectory() as tmp:
            f=pathlib.Path(tmp)/"out.flac"; w=pathlib.Path(tmp)/"out.wav"
            try:
                t=time.perf_counter()
                subprocess.run(["flac","-8","--no-padding","--keep-foreign-metadata","-f","-o",str(f),str(path.resolve())],check=True,capture_output=True)
                en=time.perf_counter()-t; t=time.perf_counter()
                subprocess.run(["flac","-d","--keep-foreign-metadata","-f","-o",str(w),str(f)],check=True,capture_output=True)
                row["flac8"]={"bytes":f.stat().st_size,"encode_s":en,"decode_s":time.perf_counter()-t,"exact":w.read_bytes()==raw}
            except (OSError,subprocess.CalledProcessError) as e: row["flac8"]={"error":str(e)}
        rows.append(row)
        print(json.dumps(row),flush=True)
        args.output.write_text(json.dumps(rows,indent=2)+"\n")
if __name__=="__main__": main()
