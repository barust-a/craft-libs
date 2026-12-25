import gzip
d = bytearray(open("good.ac3", "rb").read()); n = 768
def damaged(frames):
    out = bytearray(d)
    for k in frames: out[k * n + 100] ^= 0x55; out[k * n + 400] ^= 0xAA
    return out
open("damaged-first.ac3", "wb").write(damaged([0])); open("damaged-middle.ac3", "wb").write(damaged(range(20, 24)))
s = gzip.open("corpus/corpus/premiere/27/transitions__cross-dissolve--10.prproj").read().decode()
gzip.open("german-cross-dissolve.prproj", "wb").write(s.encode())
gzip.open("german-dip-to-black.prproj", "wb").write(s.replace("Weiche Blende (Vorgängerversion)", "Schwarzblende").replace("AE.ADBE Cross Dissolve New", "AE.ADBE Dip To Black").encode())
