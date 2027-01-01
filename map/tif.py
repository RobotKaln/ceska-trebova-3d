import struct, numpy as np
def read_tif(path):
    b=open(path,"rb").read()
    off=struct.unpack("<I",b[4:8])[0]; n=struct.unpack("<H",b[off:off+2])[0]; tags={}
    for i in range(n):
        t,ty,cnt,val=struct.unpack("<HHII",b[off+2+12*i:off+14+12*i]); tags[t]=(ty,cnt,val)
    W,H=tags[256][2],tags[257][2]
    def arr(t):
        ty,cnt,val=tags[t]
        if cnt==1: return [val]
        return list(struct.unpack(f"<{cnt}I",b[val:val+4*cnt]))
    Z=np.zeros((H,W),np.float32)
    if 322 in tags:
        tw,th=tags[322][2],tags[323][2]; tpr=(W+tw-1)//tw
        for k,o in enumerate(arr(324)):
            tr,tc=divmod(k,tpr)
            tile=np.frombuffer(b[o:o+tw*th*4],"<f4").reshape(th,tw)
            h=min(th,H-tr*th); w=min(tw,W-tc*tw)
            Z[tr*th:tr*th+h, tc*tw:tc*tw+w]=tile[:h,:w]
    else:
        rps=tags[278][2]; raw=b"".join(b[o:o+W*4*rps] for o in arr(273))
        Z=np.frombuffer(raw[:W*H*4],"<f4").reshape(H,W).copy()
    return Z
