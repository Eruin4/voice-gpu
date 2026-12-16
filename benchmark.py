"""Measure real Korean TTS -> STT latency and device-wide GPU peaks."""
import importlib.util
import json
from pathlib import Path
import re
import subprocess
import threading
import time
import wave

ROOT=Path('/home/eruin/project/voice-gpu')
spec=importlib.util.spec_from_file_location('speech_client',ROOT/'client.py')
client=importlib.util.module_from_spec(spec);spec.loader.exec_module(client)
out=ROOT/'validation';out.mkdir(mode=0o700,exist_ok=True)
stopping=threading.Event();samples=[]


def monitor():
    while not stopping.is_set():
        raw=subprocess.check_output(['nvidia-smi','--query-gpu=memory.used,power.draw,temperature.gpu,power.limit',
            '--format=csv,noheader,nounits'],text=True)
        values=list(map(float,raw.strip().split(',')))
        samples.append(values)
        stopping.wait(0.1)


def normalized(text):return re.sub(r'[^가-힣a-z0-9]','',text.lower())


def cer(expected,actual):
    a,b=normalized(expected),normalized(actual)
    row=list(range(len(b)+1))
    for i,x in enumerate(a,1):
        new=[i]
        for j,y in enumerate(b,1):new.append(min(new[-1]+1,row[j]+1,row[j-1]+(x!=y)))
        row=new
    return round(row[-1]/max(1,len(a)),4)


report={'before':json.loads(client.request('/health')),'cases':[]}
thread=threading.Thread(target=monitor,daemon=True);thread.start()
try:
    for i,text in enumerate([
        '안녕하세요. 음성 인식과 음성 합성이 모두 준비되었습니다.',
        '내일 오후 세 시에 도서관에서 공부할 예정입니다.',
        '오늘 할 일을 확인하고 다음 일정도 알려 주세요.',
    ],1):
        begin=time.monotonic();audio=client.synthesize(text);tts=time.monotonic()-begin
        path=out/f'korean-{i}.wav';path.write_bytes(audio)
        with wave.open(str(path)) as wav:duration=wav.getnframes()/wav.getframerate()
        begin=time.monotonic();transcript=client.transcribe_file(path,language='ko');stt=time.monotonic()-begin
        case={'text':text,'recognized':transcript['text'],'audio_seconds':round(duration,3),
              'tts_seconds':round(tts,3),'stt_seconds':round(stt,3),'tts_rtf':round(tts/duration,3),
              'character_error_rate':cer(text,transcript['text'])}
        report['cases'].append(case);print(json.dumps(case,ensure_ascii=False),flush=True)
    silence=out/'silence.wav'
    with wave.open(str(silence),'wb') as wav:
        wav.setnchannels(1);wav.setsampwidth(2);wav.setframerate(16000);wav.writeframes(b'\0'*32000)
    report['silence_text']=client.transcribe_file(silence)['text']
    if report['silence_text']:raise RuntimeError('STT hallucinated on silence')
finally:
    stopping.set();thread.join(3)
report['after']=json.loads(client.request('/health'))
report['peak_gpu_memory_mib']=max(s[0] for s in samples)
report['peak_sampled_power_w']=max(s[1] for s in samples)
report['peak_temperature_c']=max(s[2] for s in samples)
report['configured_power_limits_w']=sorted(set(s[3] for s in samples))
(out/'benchmark.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
print(json.dumps({k:v for k,v in report.items() if k not in ('cases','before','after')},ensure_ascii=False))
