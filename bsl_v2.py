"""Experimental codec. Requires NumPy and libzstd. Not for untrusted inputs."""
import ctypes as C,ctypes.util,hashlib,struct,time,json,pathlib,lzma,collections
import numpy as np
lib=C.CDLL(ctypes.util.find_library('zstd') or 'libzstd.so.1')
for name,args,ret in [('ZSTD_compressBound',[C.c_size_t],C.c_size_t),('ZSTD_compress',[C.c_void_p,C.c_size_t,C.c_void_p,C.c_size_t,C.c_int],C.c_size_t),('ZSTD_decompress',[C.c_void_p,C.c_size_t,C.c_void_p,C.c_size_t],C.c_size_t),('ZSTD_isError',[C.c_size_t],C.c_uint)]:
 f=getattr(lib,name);f.argtypes=args;f.restype=ret

def zc(b,level=3):
 out=C.create_string_buffer(lib.ZSTD_compressBound(len(b)));n=lib.ZSTD_compress(out,len(out),b,len(b),level)
 if lib.ZSTD_isError(n):raise ValueError('compress')
 return out.raw[:n]
def zd(b,n):
 out=C.create_string_buffer(n);r=lib.ZSTD_decompress(out,n,b,len(b))
 if lib.ZSTD_isError(r) or r!=n:raise ValueError('decompress')
 return out.raw[:n]
MODES=[('identity',1)]+[(k,w) for k in ('bits','shuffle','xor','worddelta','xorbits','deltashuffle') for w in (1,2,4,8) if not(k in ('shuffle','deltashuffle') and w==1)]+[('shuffle',4096)]
BLOCK=65536

def transform(b,mode,inverse=False):
 k,w=mode;a=np.frombuffer(b,dtype=np.uint8);m=len(a)//w*w;tail=b[m:];x=a[:m]
 if k=='identity' or not m:return b
 if k=='bits':
  y=np.unpackbits(x).reshape(w*8,-1).T if inverse else np.unpackbits(x).reshape(-1,w*8).T
  return np.packbits(y.reshape(-1)).tobytes()+tail
 if k=='shuffle':return (x.reshape(w,-1).T if inverse else x.reshape(-1,w).T).tobytes()+tail
 if k in ('worddelta','deltashuffle'):
  if inverse and k=='deltashuffle':x=x.reshape(w,-1).T.copy().reshape(-1)
  q=x.view(f'<u{w}')
  if inverse:y=np.cumsum(q,dtype=q.dtype)
  else:y=q.copy();y[1:]=q[1:]-q[:-1]
  if not inverse and k=='deltashuffle':return y.view(np.uint8).reshape(-1,w).T.tobytes()+tail
  return y.tobytes()+tail
 if k=='xorbits' and inverse:x=np.frombuffer(transform(x.tobytes(),('bits',w),True),dtype=np.uint8)
 q=x.reshape(-1,w);y=q.copy()
 if inverse:y=np.bitwise_xor.accumulate(q,axis=0)
 else:y[1:]=np.bitwise_xor(q[1:],q[:-1])
 if k=='xorbits' and not inverse:return transform(y.tobytes(),('bits',w))+tail
 return y.tobytes()+tail

def encode(data,adaptive=True):
 out=bytearray(b'BSL2'+struct.pack('<Q',len(data))+hashlib.sha256(data).digest());counts=collections.Counter();candidates=MODES if adaptive else MODES[:1]
 for pos in range(0,len(data),BLOCK):
  b=data[pos:pos+BLOCK];best=(255,b)
  for i,mode in enumerate(candidates):
   v=zc(transform(b,mode))
   if len(v)<len(best[1]):best=(i,v)
  i,v=best;out+=struct.pack('<BI',i,len(v))+v;counts[str(MODES[i]) if i!=255 else 'raw']+=1
 return bytes(out),dict(counts)
def decode(blob,limit=128*1024*1024):
 if len(blob)<44 or blob[:4]!=b'BSL2':raise ValueError('header')
 n,=struct.unpack_from('<Q',blob,4)
 if n>limit:raise ValueError('limit')
 out=bytearray();p=44
 while len(out)<n:
  if p+5>len(blob):raise ValueError('truncated')
  i,l=struct.unpack_from('<BI',blob,p);p+=5;size=min(BLOCK,n-len(out))
  if l>size or p+l>len(blob):raise ValueError('length')
  v=blob[p:p+l];p+=l
  if i==255:
   if l!=size:raise ValueError('raw length')
   out+=v
  else:
   if i>=len(MODES):raise ValueError('unknown mode')
   out+=transform(zd(v,size),MODES[i],True)
 if p!=len(blob) or hashlib.sha256(out).digest()!=blob[12:44]:raise ValueError('integrity')
 return bytes(out)
def timed(f,*a):
 t=time.perf_counter();r=f(*a);return r,(time.perf_counter()-t)*1000

def bench(paths,output):
 results=[]
 for label,path in paths:
  b=path.read_bytes();row={'sample':label,'source':str(path),'original':len(b),'sha256':hashlib.sha256(b).hexdigest(),'methods':{}}
  for name,enc,dec in [('Zstd3',lambda:zc(b,3),lambda v:zd(v,len(b))),('Zstd9',lambda:zc(b,9),lambda v:zd(v,len(b))),('XZ6',lambda:lzma.compress(b,preset=6),lzma.decompress),('Block-Zstd3',lambda:encode(b,False),decode),('BSL2',lambda:encode(b,True),decode)]:
   v,t=timed(enc);counts={}
   if isinstance(v,tuple):v,counts=v
   restored,d=timed(dec,v);assert restored==b
   row['methods'][name]={'bytes':len(v),'encode_ms':round(t,3),'decode_ms':round(d,3),'exact':True,'modes':counts}
  results.append(row);print(label,[(k,v['bytes']) for k,v in row['methods'].items()],flush=True);output.write_text(json.dumps({'block_size':BLOCK,'modes':MODES,'results':results},indent=2))

if __name__ == '__main__':
 import argparse
 parser=argparse.ArgumentParser(description='BSL v2 research prototype; trusted inputs only')
 sub=parser.add_subparsers(dest='command',required=True)
 for command in ('encode','decode'):
  q=sub.add_parser(command);q.add_argument('input',type=pathlib.Path);q.add_argument('output',type=pathlib.Path)
 q=sub.add_parser('benchmark');q.add_argument('files',type=pathlib.Path,nargs='+');q.add_argument('--output',type=pathlib.Path,default=pathlib.Path('benchmark.json'))
 a=parser.parse_args()
 if a.command=='benchmark':bench([(f.name,f) for f in a.files],a.output)
 else:
  if a.output.exists():parser.error('output already exists')
  b=a.input.read_bytes();a.output.write_bytes(encode(b)[0] if a.command=='encode' else decode(b))
