"""Experimental BSA3: fixed-point recurrence and periodic prediction."""
import struct, hashlib, numpy as np
import bsl_audio as old
from bsl_audio import split, candidate, stream_decode, zz, unzz, rice, unrice, H, B
from bsl_v2 import zc, zd, transform
Q=12

def models(x):
    s=x.view('<i2').astype(np.int64); n=len(s)
    for k in (2,4,8,12,16):
        if n<=k+16: continue
        a=np.lib.stride_tricks.sliding_window_view(s,k+1)[:,:-1][:,::-1]
        q=np.rint(np.linalg.lstsq(a,s[k:],rcond=1e-6)[0]*(1<<Q)).astype(np.int64)
        if np.all(abs(q)<=32767): yield tuple(range(1,k+1)),tuple(map(int,q))
    if n>=128:
        z=s-s.mean(); f=np.fft.rfft(z,n=2*n); corr=np.fft.irfft(abs(f)**2,n=2*n)
        p=np.arange(16,min(n//3,1024)); p=p[(corr[p]>corr[p-1])&(corr[p]>=corr[p+1])]
        for lag in sorted(p,key=lambda i:corr[i],reverse=True)[:4]:
            l=int(lag); yield (l,),(4096,); yield (1,l,l+1),(4096,4096,-4096)

def choose(x):
    best=b'\x00'+candidate(x); s=x.view('<i2').astype(np.int64); n=len(s)
    for lags,coefs in models(x):
        p=np.zeros(n,dtype=np.int64)
        for l,c in zip(lags,coefs): p[l:]+=c*s[:-l]
        z=zz((s-(p>>Q)).astype('<u2'))
        meta=bytes([len(lags)])+b''.join(struct.pack('<Hh',l,c) for l,c in zip(lags,coefs))
        opts=[(0,0,zc(transform(z.tobytes(),('shuffle',2)))),(1,0,zc(transform(z.tobytes(),('bits',2))))]
        if (r:=rice(z)): opts.append((2,r[0],r[1]))
        for mode,k,payload in opts:
            v=b'\x01'+meta+struct.pack('<BBI',mode,k,len(payload))+payload
            if len(v)<len(best): best=v
    return best

def restore(blob,p,n):
    tag=blob[p]; p+=1
    if tag==0: return stream_decode(blob,p,n)
    if tag!=1: raise ValueError('tag')
    count=blob[p]; p+=1
    if not 1<=count<=16: raise ValueError('count')
    lc=[struct.unpack_from('<Hh',blob,p+4*i) for i in range(count)]; p+=4*count
    if any(not 1<=l<n for l,c in lc): raise ValueError('lag')
    mode,k,size=struct.unpack_from('<BBI',blob,p); p+=6
    if mode>2 or k>15 or size>2*n or p+size>len(blob): raise ValueError('payload')
    v=blob[p:p+size]; p+=size
    if mode==2: r=unzz(unrice(v,n,k)).view('<i2')
    else: r=unzz(np.frombuffer(transform(zd(v,n*2),('shuffle' if mode==0 else 'bits',2),True),dtype='<u2')).view('<i2')
    out=[0]*n
    for i in range(n):
        pred=sum(c*out[i-l] for l,c in lc if i>=l)>>Q
        out[i]=((int(r[i])+pred+32768)&65535)-32768
    return np.array(out,dtype='<i2').view('<u2'),p

def encode(b):
    pre,pcm,post,c=split(b); x=np.frombuffer(pcm,dtype='<u2').reshape(-1,c)
    out=bytearray(H.pack(b'BSA3',len(b),hashlib.sha256(b).digest(),len(pre),len(pcm),len(post),c)+pre+post)
    for i in range(0,len(x),B):
        a=x[i:i+B]; best=b'\x00'+b''.join(choose(a[:,j].copy()) for j in range(c))
        if c==2:
            alt=b'\x01'+choose(a[:,0].copy())+choose(a[:,1]-a[:,0])
            if len(alt)<len(best): best=alt
        out+=best
    return min(bytes(out),old.encode(b),key=len)

def decode(blob):
    if blob[:4]==b'BSA2': return old.decode(blob)
    magic,n,h,pl,dl,sl,c=H.unpack_from(blob)
    if magic!=b'BSA3' or n>128*1024*1024 or c not in (1,2) or pl+dl+sl!=n or dl%(2*c): raise ValueError('header')
    p=H.size; pre=blob[p:p+pl]; p+=pl; post=blob[p:p+sl]; p+=sl; out=bytearray(pre)
    for i in range(0,dl//(2*c),B):
        sz=min(B,dl//(2*c)-i); mode=blob[p]; p+=1; xs=[]
        if mode not in (0,1) or mode==1 and c!=2: raise ValueError('stereo mode')
        for j in range(c): a,p=restore(blob,p,sz); xs.append(a)
        if mode==1: xs[1]=xs[1]+xs[0]
        out+=np.stack(xs,axis=1).astype('<u2').tobytes()
    out+=post
    if p!=len(blob) or len(out)!=n or hashlib.sha256(out).digest()!=h: raise ValueError('integrity')
    return bytes(out)

if __name__=='__main__':
    import argparse,pathlib
    p=argparse.ArgumentParser(); p.add_argument('mode',choices=['encode','decode']); p.add_argument('input',type=pathlib.Path); p.add_argument('output',type=pathlib.Path); a=p.parse_args()
    if a.output.exists(): p.error('output exists')
    a.output.write_bytes((encode if a.mode=='encode' else decode)(a.input.read_bytes()))
