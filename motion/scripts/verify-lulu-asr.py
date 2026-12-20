#!/usr/bin/env python3
"""ASR check: transcribe each props segment from the rendered MP4 and report CER vs the script (whisper-small int8, sherpa-onnx). Usage: verify-lulu-asr.py OUT.mp4 props.json report.json (WHISPER_PREFIX env sets the model path)."""
import json,subprocess,numpy as np,sherpa_onnx,unicodedata,re,sys
mp4,props=sys.argv[1],json.load(open(sys.argv[2])); import os; M=os.environ.get("WHISPER_PREFIX","models/sherpa-onnx-whisper-small/small-")
a=np.frombuffer(subprocess.run(["ffmpeg","-v","error","-i",mp4,"-ac","1","-ar","16000","-f","f32le","-"],capture_output=True,check=True).stdout,dtype=np.float32)
R=sherpa_onnx.OfflineRecognizer.from_whisper(encoder=M+"encoder.int8.onnx",decoder=M+"decoder.int8.onnx",tokens=M+"tokens.txt",language="pt",task="transcribe",num_threads=4)
L=lambda x:re.sub(r"[^a-z0-9]","","".join(c for c in unicodedata.normalize("NFKD",x.lower()) if not unicodedata.combining(c)))
def lev(x,y):
    p=list(range(len(y)+1))
    for i,c in enumerate(x,1):
        q=[i]
        for j,d in enumerate(y,1): q.append(min(p[j]+1,q[j-1]+1,p[j-1]+(c!=d)))
        p=q
    return p[-1]
out=[]
for s in props["segments"]:
    st=R.create_stream(); st.accept_waveform(16000,a[int((s["startS"]-0.05)*16000):int((s["endS"]+0.05)*16000)]); R.decode_stream(st)
    h=st.result.text.strip(); cer=lev(L(s["pt"]),L(h))/len(L(s["pt"])); out.append({"id":s["id"],"startS":s["startS"],"endS":s["endS"],"asr":h,"cer":round(cer,3)}); print(s["id"],round(cer,3),h)
json.dump({"model":"whisper-small int8 (sherpa-onnx)","segments":out,"maxCER":max(o["cer"] for o in out)},open(sys.argv[3],"w"),ensure_ascii=False,indent=1)
