// node render.js [t1,t2,...]  صور تجربة  |  node render.js  الفيديو كاملاً (4 عمليات متوازية)
const{chromium}=require('playwright'),fs=require('fs'),p=require('path'),{execFileSync,spawn}=require('child_process');
const J=f=>JSON.parse(fs.readFileSync(p.join(__dirname,f)));const TL=J('timeline.json'),VO=J('voice.json');
const VD=VO.map((_,i)=>+execFileSync('ffprobe',['-v','error','-show_entries','format=duration','-of','csv=p=0',p.join(__dirname,'voice',String(i).padStart(2,'0')+'.wav')]));
const out=process.env.OUT||'/tmp/anime-out';fs.mkdirSync(out,{recursive:true});const FPS=24;
const ts=process.argv[2]?process.argv[2].split(',').map(Number):null;
async function work(k,n,list){const b=await chromium.launch(),g=await b.newPage();g.on('pageerror',e=>console.log('ERR',e.stack));await g.goto('file://'+p.join(__dirname,'index.html'));await g.evaluate(([a,b,c])=>init(a,b,c),[TL,VO,VD]);
  const shot=async T=>Buffer.from((await g.evaluate(T=>{frame(T);return document.getElementById('c').toDataURL('image/jpeg',.95)},T)).split(',')[1],'base64');
  if(list){for(const[i,T]of list)fs.writeFileSync(p.join(out,`t${String(i).padStart(2,'0')}.jpg`),await shot(T))}
  else{const N=TL.dur*FPS,a=Math.round(N*k/n),z=Math.round(N*(k+1)/n);const f=spawn('ffmpeg',['-v','error','-y','-f','image2pipe','-c:v','mjpeg','-framerate',''+FPS,'-i','-','-c:v','libx264','-threads','1','-preset','veryfast','-crf','17','-pix_fmt','yuv420p',p.join(out,`part${k}.mp4`)],{stdio:['pipe',2,2]});for(let i=a;i<z;i++){const d=await shot(i/FPS);if(!f.stdin.write(d))await new Promise(r=>f.stdin.once('drain',r))}f.stdin.end();await new Promise(r=>f.on('close',r))}
  await b.close()}
(async()=>{const n=4,s=Date.now();if(ts){const L=ts.map((t,i)=>[i,t]);await Promise.all([0,1,2,3].map(k=>work(k,n,L.filter(([i])=>i%n==k))))}
 else{await Promise.all([...Array(n).keys()].map(k=>work(k,n)));fs.writeFileSync(p.join(out,'l.txt'),[...Array(n).keys()].map(k=>`file 'part${k}.mp4'`).join('\n'));execFileSync('ffmpeg',['-v','error','-y','-f','concat','-i',p.join(out,'l.txt'),'-c','copy',p.join(out,'video.mp4')])}console.log('sec',(Date.now()-s)/1000)})()
