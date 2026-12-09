import subprocess, sys, json, numpy as np
def load(p, m="0:a:0"):
    return np.frombuffer(subprocess.run(["ffmpeg","-v","error","-i",p,"-map",m,"-ac","1","-ar","8000","-f","f32le","-"],capture_output=True,check=True).stdout,dtype=np.float32)
ref=load(sys.argv[1]); mix=load(sys.argv[2]); tl=json.load(open(sys.argv[3]))
res=[]
for s in tl["segments"]:
    i0=int(s["startS"]*8000); i1=int(s["endS"]*8000); r=ref[i0:i1]
    lo=max(0,i0-800); w=mix[lo:i1+800]
    c=np.correlate(w,r,mode="valid"); k=int(np.argmax(c)); lag=(lo+k-i0)/8000
    res.append({"id":s["id"],"lag_ms":round(lag*1000,1)})
print(json.dumps({"max_abs_lag_ms":max(abs(x["lag_ms"]) for x in res),"segments":res}))
