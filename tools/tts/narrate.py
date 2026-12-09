"""Synthesize per-segment narration with Piper, assemble a 48 kHz timeline WAV, write timeline.json + SRTs."""
import json, subprocess, sys, os, wave
job, voice, outdir = sys.argv[1], sys.argv[2], sys.argv[3]
ls = float(sys.argv[4]) if len(sys.argv) > 4 else 1.0
S = json.load(open(os.path.join(job, "script.json")))
os.makedirs(outdir, exist_ok=True)
PIPER = os.environ.get("PIPER_BIN","tools/tts/.venv/bin/piper")
def dur(p): return float(subprocess.check_output(["ffprobe","-v","error","-show_entries","format=duration","-of","csv=p=0",p]).decode())
def trim(src, dst):
    # trim leading/trailing silence so cue times are the true speech onsets/offsets
    f="silenceremove=start_periods=1:start_threshold=-50dB:start_silence=0.02,areverse,silenceremove=start_periods=1:start_threshold=-50dB:start_silence=0.05,areverse"
    subprocess.run(["ffmpeg","-v","error","-y","-i",src,"-af",f,"-ar","48000","-ac","1",dst],check=True)
import unicodedata, re, numpy as np, sherpa_onnx
M=os.environ.get("WHISPER_PREFIX","models/sherpa-onnx-whisper-small/small-")
REC = sherpa_onnx.OfflineRecognizer.from_whisper(encoder=M+"encoder.int8.onnx", decoder=M+"decoder.int8.onnx", tokens=M+"tokens.txt", language="pt", task="transcribe", num_threads=4)
def letters(x):
    x=unicodedata.normalize("NFKD",x.lower()); x="".join(c for c in x if not unicodedata.combining(c)); return re.sub(r"[^a-z0-9]","",x)
def lev(a,b):
    prev=list(range(len(b)+1))
    for i,ca in enumerate(a,1):
        cur=[i]
        for j,cb in enumerate(b,1): cur.append(min(prev[j]+1,cur[j-1]+1,prev[j-1]+(ca!=cb)))
        prev=cur
    return prev[-1]
def asr(p):
    a=np.frombuffer(subprocess.run(["ffmpeg","-v","error","-i",p,"-ac","1","-ar","16000","-f","f32le","-"],capture_output=True,check=True).stdout,dtype=np.float32)
    st=REC.create_stream(); st.accept_waveform(16000,a); REC.decode_stream(st); return st.result.text.strip()
TAKES=int(os.environ.get("TAKES","6"))
t = S["leadInS"]; segs = []; parts = []
for s in S["segments"]:
    raw = os.path.join(outdir, f"{s['id']}.raw.wav"); w = os.path.join(outdir, f"{s['id']}.wav")
    best=None
    for k in range(TAKES):
        tk=os.path.join(outdir, f"{s['id']}.take{k}.wav")
        subprocess.run([PIPER,"-m",voice+".onnx","-c",voice+".onnx.json","--length-scale",str(ls),"-f",raw],input=s["tts"].encode(),check=True,capture_output=True)
        trim(raw, tk); hyp=asr(tk); ref=letters(s.get("asrRef", s["pt"])); cer=lev(ref,letters(hyp))/len(ref)
        if best is None or cer<best[0]: best=(cer,tk,hyp,k)
        if cer==0: break
    subprocess.run(["cp",best[1],w],check=True); d = dur(w)
    s = {**s, "take": best[3], "takeCER": round(best[0],3), "takeASR": best[2]}
    print(s["id"], best[3], round(best[0],3), best[2], file=sys.stderr)
    segs.append({**s, "startS": round(t,3), "endS": round(t+d,3)})
    parts.append((t, w)); t += d + s["gapAfterS"]
total = round(t + S["tailS"], 2)
# assemble with adelay
inputs=[]; flt=[]
for i,(st,w) in enumerate(parts):
    inputs += ["-i", w]; flt.append(f"[{i}]adelay={int(round(st*1000))}:all=1[a{i}]")
flt.append("".join(f"[a{i}]" for i in range(len(parts))) + f"amix=inputs={len(parts)}:normalize=0,apad,atrim=0:{total}[out]")
subprocess.run(["ffmpeg","-v","error","-y",*inputs,"-filter_complex",";".join(flt),"-map","[out]","-ar","48000","-ac","1",os.path.join(outdir,"narration.wav")],check=True)
json.dump({"durationS": total, "fps": 30, "voice": os.path.basename(voice), "lengthScale": ls, "segments": segs}, open(os.path.join(job,"timeline.json"),"w"), ensure_ascii=False, indent=1)
def ts(x):
    ms=int(round(x*1000)); h,ms=divmod(ms,3600000); m,ms=divmod(ms,60000); s,ms=divmod(ms,1000); return f"{h:02}:{m:02}:{s:02},{ms:03}"
for lang in ("en","pt"):
    with open(os.path.join(job,f"captions_{lang}.srt"),"w") as f:
        for i,s in enumerate(segs,1): f.write(f"{i}\n{ts(s['startS'])} --> {ts(s['endS'])}\n{s[lang]}\n\n")
print(json.dumps({"durationS": total, "n": len(segs)}))
