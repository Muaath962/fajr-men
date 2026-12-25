#!/bin/bash
# bash render.sh <مجلد مؤقت> : يصيّر 4 أجزاء بالتوازي ثم يركب الصوت
O=$1; export OMP_NUM_THREADS=1; N=(0 330 600 860 1152); P=()
for k in 0 1 2 3; do python3 engine.py $O d$k ${N[k]} ${N[k+1]} & P+=($!); done
for p in ${P[@]}; do wait $p || { echo FAIL; exit 1; }; done
for k in 0 1 2 3; do echo "file 'd$k.mp4'"; done > $O/d.txt
ffmpeg -v error -y -f concat -i $O/d.txt -i $O/b.wav -c:v libx264 -preset fast -crf 20 -maxrate 8M -bufsize 16M -pix_fmt yuv420p -af loudnorm=I=-14:TP=-1.5:LRA=11 -ar 48000 -c:a aac -b:a 192k -movflags +faststart muscat-duel-v2.mp4
ffprobe -v error -show_entries format=duration,size:stream=nb_frames -of default=nw=1 muscat-duel-v2.mp4
