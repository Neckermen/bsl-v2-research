import hashlib
import io
import unittest
import numpy as np
import bsl3
import bsl_v2 as v2

class TestBSL3(unittest.TestCase):
    def test_transforms(self):
        rng = np.random.default_rng(72)
        for n in (0,1,7,8,31,4095,4096,8193):
            b = rng.bytes(n)
            for i in range(len(bsl3.MODES)):
                self.assertEqual(bsl3.transform(bsl3.transform(b,i),i,True),b)

    def test_round_trip(self):
        rng = np.random.default_rng(73)
        for n in (0,1,17,65535,65536,65537,bsl3.BLOCK-1,bsl3.BLOCK,bsl3.BLOCK+3):
            for b in (rng.bytes(n), (b'abc123'*((n+5)//6))[:n]):
                self.assertEqual(bsl3.decode(bsl3.encode(b)),b)

    def test_modular_overflow(self):
        b = np.array([0,65535,0,65535,1,65534],dtype='<u2').tobytes()+b'x'
        for mode in (('delta2',2),('delta3',2)):
            i = bsl3.MODES.index(mode)
            self.assertEqual(bsl3.transform(bsl3.transform(b,i),i,True),b)

    def test_polynomial(self):
        x = np.arange(131072,dtype=np.uint64)
        b = (x*x+3*x+1).astype('<u8').tobytes()
        p = bsl3.encode(b)
        self.assertEqual(bsl3.decode(p),b)
        self.assertLess(len(p),len(v2.encode(b)[0]))

    def test_nested(self):
        b = b'abcd'*32768
        p = bsl3.nested(b,3,4)
        self.assertEqual(v2.decode(p),b)

    def test_corruption_and_limits(self):
        b = b'abcdef'*1000
        p = bsl3.encode(b)
        for bad in (p[:1],p[:-1],p+b'x',p[:-1]+bytes([p[-1]^1]),p[:12]+bytes([253])+p[13:]):
            with self.assertRaises(ValueError): bsl3.decode(bad)
        with self.assertRaises(ValueError): bsl3.decode(p,limit=len(b)-1)

    def test_stream_size(self):
        for n in (2,4):
            with self.assertRaises(ValueError): bsl3.encode_stream(io.BytesIO(b'abc'),io.BytesIO(),n)

    def test_short_read(self):
        class Short(io.BytesIO):
            def read(self,n=-1):return super().read(min(n,13))
        b=b'abcdef'*10000
        out=io.BytesIO()
        bsl3.encode_stream(Short(b),out,len(b))
        restored=io.BytesIO()
        bsl3.decode_stream(Short(out.getvalue()),restored)
        self.assertEqual(restored.getvalue(),b)

if __name__=='__main__':unittest.main()
