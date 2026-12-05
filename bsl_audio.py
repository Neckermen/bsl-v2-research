"""Experimental reversible PCM16 WAV codec; local trusted inputs only."""
import struct, hashlib, numpy as np
from bsl_v2 import zc, zd, transform
B=4096
H=struct.Struct('<4sQ32sIIIB'); S=struct.Struct('<BBBI')
def split(b):
 if b[:4]!=b'RIFF' or b[8:12]!=b'WAVE':raise ValueError('RIFF WAV only')
 p=12;c=None
 while p+8<=len(b):
  tag=b[p:p+4];n=struct.unpack_from('<I',b,p+4)[0];q=p+8
  if q+n>len(b):raise ValueError('chunk')
  if tag==b'fmt ':
   typ,c,rate,br,align,bits=struct.unpack_from('<HHIIHH',b,q)
   if typ!=1 or bits!=16 or c not in (1,2) or align!=2*c:raise ValueError('PCM16 mono/stereo only')
  if tag==b'data':
   if c is None or n%(2*c):raise ValueError('alignment')
   return b[:q],b[q:q+n],b[q+n:],c
  p=q+n+(n&1)
 raise ValueError('no data')
def zz(a):
 s=a.view('<i2').astype(np.int32);return ((s<<1)^(s>>15)).astype('<u2')
def unzz(a):
 s=a.astype(np.int32);return ((s>>1)^-(s&1)).astype('<u2')
def rice(a):
 v=a.astype(np.int64);n=len(v);costs=[int((v>>k).sum())+n*(k+1) for k in range(16)];k=min(range(16),key=costs.__getitem__);size=costs[k]
 if size>=n*16:return None
 ends=np.cumsum((v>>k)+k+1)-1;ones=ends-k;bits=np.zeros(size,dtype=np.uint8);bits[ones]=1
 if k:
  j=np.arange(k);bits[(ones[:,None]+1+j).ravel()]=((v[:,None]>>(k-1-j))&1).ravel()
 return k,np.packbits(bits).tobytes()
def unrice(b,n,k):
 bits=np.unpackbits(np.frombuffer(b,np.uint8));out=np.empty(n,dtype='<u2');p=0
 for i in range(n):
  q=0
  while p<len(bits) and bits[p]==0:q+=1;p+=1
  if p+k>=len(bits) or (q<<k)>65535:raise ValueError('rice invalid')
  p+=1;r=0
  for j in range(k):r=(r<<1)|int(bits[p]);p+=1
  out[i]=(q<<k)|r
 return out
def candidate(x):
 best=(0,0,0,x.tobytes());v=x.copy()
 for order in range(5):
  z=zz(v).tobytes()
  r=rice(zz(v))
  if r and len(r[1])<len(best[3]):best=(order,5,r[0],r[1])
  for method,t in [(1,v.tobytes()),(2,transform(z,('shuffle',2))),(3,transform(z,('bits',2))),(4,transform(v.tobytes(),('shuffle',2)))]:
   enc=zc(t,3)
   if len(enc)<len(best[3]):best=(order,method,0,enc)
  v=np.diff(v,prepend=np.zeros(1,dtype='<u2')).astype('<u2')
 return S.pack(*best[:3],len(best[3]))+best[3]
def stream_decode(blob,p,n):
 order,method,k,l=S.unpack_from(blob,p);p+=S.size;v=blob[p:p+l];p+=l
 if order>4 or method>5 or k>15 or l>n*2:raise ValueError('mode or size')
 if method==0:a=np.frombuffer(v,dtype='<u2')
 elif method==5:a=unzz(unrice(v,n,k))
 else:
  r=zd(v,n*2)
  if method in (2,3,4):r=transform(r,('bits' if method==3 else 'shuffle',2),True)
  a=np.frombuffer(r,dtype='<u2');a=unzz(a) if method in (2,3) else a
 for _ in range(order):a=np.cumsum(a,dtype=np.uint16)
 return a,p
def encode(b):
 pre,pcm,post,c=split(b);x=np.frombuffer(pcm,dtype='<u2').reshape(-1,c);out=bytearray(H.pack(b'BSA2',len(b),hashlib.sha256(b).digest(),len(pre),len(pcm),len(post),c)+pre+post)
 for i in range(0,len(x),B):
  a=x[i:i+B];best=b'\x00'+b''.join(candidate(a[:,j].copy()) for j in range(c))
  if c==2:
   alt=b'\x01'+candidate(a[:,0].copy())+candidate(a[:,1]-a[:,0])
   if len(alt)<len(best):best=alt
  out+=best
 return bytes(out)
def decode(blob):
 magic,n,h,pl,dl,sl,c=H.unpack_from(blob)
 if magic!=b'BSA2' or n>128*1024*1024 or c not in (1,2) or pl+dl+sl!=n or dl%(2*c):raise ValueError('header')
 p=H.size;pre=blob[p:p+pl];p+=pl;post=blob[p:p+sl];p+=sl;out=bytearray(pre)
 for i in range(0,dl//(2*c),B):
  sz=min(B,dl//(2*c)-i);mode=blob[p];p+=1;xs=[]
  if mode not in (0,1) or mode==1 and c!=2:raise ValueError('stereo mode')
  for j in range(c):a,p=stream_decode(blob,p,sz);xs.append(a)
  if mode==1:xs[1]=xs[1]+xs[0]
  out+=np.stack(xs,axis=1).astype('<u2').tobytes()
 out+=post
 if p!=len(blob) or len(out)!=n or hashlib.sha256(out).digest()!=h:raise ValueError('integrity')
 return bytes(out)
if __name__=='__main__':
 import argparse,pathlib
 p=argparse.ArgumentParser();p.add_argument('mode',choices=['encode','decode']);p.add_argument('input',type=pathlib.Path);p.add_argument('output',type=pathlib.Path);a=p.parse_args()
 if a.output.exists():p.error('output exists')
 a.output.write_bytes((encode if a.mode=='encode' else decode)(a.input.read_bytes()))
