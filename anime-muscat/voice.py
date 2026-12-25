import json,subprocess,os
for i,v in enumerate(json.load(open('voice.json'))):
    subprocess.run(['edge-tts','--proxy',os.environ['HTTPS_PROXY'],'-v','ja-JP-KeitaNeural',f"--rate={v['rate']}",f"--pitch={v['pitch']}",'-t',v['ja'],'--write-media','/tmp/v.mp3'],check=True,stderr=subprocess.DEVNULL,stdout=subprocess.DEVNULL)
    f=f'voice/{i:02d}.wav'
    trim='silenceremove=start_periods=1:start_threshold=-45dB'
    subprocess.run(['ffmpeg','-v','error','-y','-i','/tmp/v.mp3','-af',f'{trim},areverse,{trim},areverse','-ar','48000','-ac','1',f],check=True)
    print(i,subprocess.check_output(['ffprobe','-v','error','-show_entries','format=duration','-of','csv=p=0',f]).decode().strip())
