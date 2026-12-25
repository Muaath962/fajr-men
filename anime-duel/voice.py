import json,subprocess,os,time
from concurrent.futures import ThreadPoolExecutor
V={'i':('ja-JP-KeitaNeural','-10Hz'),'p':('en-US-AndrewMultilingualNeural','-18Hz')}
R=['+4%','-2%','+2%','-4%','+4%','+6%','-8%']
def go(a):
    i,v=a;n,p=V[v['who']];m=f'/tmp/v{i}.mp3'
    for k in range(6):
        r=subprocess.run(['edge-tts','--proxy',os.environ['HTTPS_PROXY'],'-v',n,'--rate='+R[i],'--pitch='+p,'-t',v['ja'],'--write-media',m],capture_output=True)
        if r.returncode==0:break
        time.sleep(1+k)
    else:raise SystemExit(r.stderr.decode()[-300:])
    t='silenceremove=start_periods=1:start_threshold=-45dB';f=f'voice/{i:02d}.wav'
    subprocess.run(['ffmpeg','-v','error','-y','-i',m,'-af',f'{t},areverse,{t},areverse','-ar','48000','-ac','1',f],check=True)
    return i,subprocess.check_output(['ffprobe','-v','error','-show_entries','format=duration','-of','csv=p=0',f]).decode().strip()
with ThreadPoolExecutor(2) as e:print(*e.map(go,enumerate(json.load(open('voice.json')))),sep='\n')
