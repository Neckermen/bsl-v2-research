import unittest
import numpy as np
from bsl_v2 import MODES, BLOCK, transform, encode, decode

class TestRoundTrip(unittest.TestCase):
    def test_transforms(self):
        rng = np.random.default_rng(17)
        for n in (0, 1, 3, 7, 16, 257, 4096, BLOCK-1, BLOCK, BLOCK+7):
            b = rng.integers(0, 256, n, dtype=np.uint8).tobytes()
            for mode in MODES:
                self.assertEqual(transform(transform(b,mode),mode,True), b, (mode,n))
    def test_codec(self):
        rng = np.random.default_rng(42)
        for b in (b'', b'a', b'A'*BLOCK, bytes(range(256))*300, rng.integers(0,256,BLOCK+3,dtype=np.uint8).tobytes()):
            self.assertEqual(decode(encode(b)[0]),b)
    def test_corruption(self):
        blob=bytearray(encode(b'abc'*1000)[0]);blob[12]^=1
        with self.assertRaises(ValueError):decode(bytes(blob))
    def test_unknown_mode(self):
        blob=bytearray(encode(b'a'*1000)[0]);blob[44]=254
        with self.assertRaises(ValueError):decode(bytes(blob))
if __name__=='__main__':unittest.main()
