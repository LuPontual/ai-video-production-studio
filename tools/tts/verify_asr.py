import os
"""Verify final MP4: per-segment ASR vs script (PT word accuracy), speech onsets vs subtitle starts."""
import json, subprocess, sys, re, unicodedata, numpy as np, sherpa_onnx
mp4, tl = sys.argv[1], json.load(open(sys.argv[2]))
M=os.environ.get("WHISPER_PREFIX","models/sherpa-onnx-whisper-small/small-")
rec = sherpa_onnx.OfflineRecognizer.from_whisper(encoder=M+"encoder.int8.onnx", decoder=M+"decoder.int8.onnx", tokens=M+"tokens.txt", language="pt", task="transcribe", num_threads=4)
raw = subprocess.run(["ffmpeg","-v","error","-i",mp4,"-map","0:a:0","-ac","1","-ar","16000","-f","f32le","-"],capture_output=True,check=True).stdout
a = np.frombuffer(raw,dtype=np.float32)
def norm(s): s=unicodedata.normalize("NFKD",s.lower()); s="".join(c for c in s if not unicodedata.combining(c)); return re.findall(r"[a-z0-9]+",s)
def wer(r,h):
    d=[[0]*(len(h)+1) for _ in r+[0]]
    for i in range(len(r)+1): d[i][0]=i
    for j in range(len(h)+1): d[0][j]=j
    for i in range(1,len(r)+1):
        for j in range(1,len(h)+1): d[i][j]=min(d[i-1][j]+1,d[i][j-1]+1,d[i-1][j-1]+(r[i-1]!=h[j-1]))
    return d[len(r)][len(h)]
# onset detection: 10 ms RMS envelope, the narration is the dominant source (bed at -13 dB)
hop=160; env=np.array([np.sqrt(np.mean(a[i:i+hop]**2)) for i in range(0,len(a)-hop,hop)])
edb=20*np.log10(env+1e-9); thr=np.percentile(edb,95)-28
rows=[]; E=N=0
for s in tl["segments"]:
    i0=int(max(0,s["startS"]-0.15)*16000); i1=int((s["endS"]+0.15)*16000)
    st=rec.create_stream(); st.accept_waveform(16000,a[i0:i1]); rec.decode_stream(st); hyp=st.result.text.strip()
    r=norm(s["pt"]); h=norm(hyp); e=wer(r,h); E+=e; N+=len(r)
    k0=int((s["startS"]-0.25)/0.01); k1=int((s["startS"]+0.3)/0.01)
    on=next((k for k in range(max(0,k0),k1) if edb[k]>thr), None)
    rows.append({"id":s["id"],"sub_start":s["startS"],"speech_onset":None if on is None else round(on*0.01,2),"offset_ms":None if on is None else round((on*0.01-s["startS"])*1000),"script":s["pt"],"asr":hyp,"word_errors":e,"words":len(r)})
out={"file":mp4,"segments":rows,"word_accuracy_pct":round(100*(1-E/N),1),"total_words":N}
print(json.dumps(out,ensure_ascii=False,indent=1))
