#!/usr/bin/env bash
# Gera vídeos de teste (padrão de barras + tom) e legendas em media/demo, só com ffmpeg. Sem conteúdo protegido.
set -e
D="$(dirname "$0")/../media/demo"; mkdir -p "$D/hls"
gen() { # largura altura saída
  ffmpeg -y -loglevel error -f lavfi -i "testsrc2=size=$1x$2:rate=24:duration=24" -f lavfi -i "sine=frequency=440:duration=24" \
    -vf "drawtext=text='REMEMBER  teste %{pts\:hms}':fontcolor=white:fontsize=$(( $2 / 14 )):x=(w-tw)/2:y=h-th-20:box=1:boxcolor=black@0.5" \
    -c:v libx264 -preset veryfast -crf 30 -pix_fmt yuv420p -c:a aac -b:a 64k -movflags +faststart "$3" 2>/dev/null || \
  ffmpeg -y -loglevel error -f lavfi -i "testsrc2=size=$1x$2:rate=24:duration=24" -f lavfi -i "sine=frequency=440:duration=24" \
    -c:v libx264 -preset veryfast -crf 30 -pix_fmt yuv420p -c:a aac -b:a 64k -movflags +faststart "$3"
}
gen 854 480 "$D/ep1_480p.mp4"; gen 1280 720 "$D/ep1_720p.mp4"
printf 'WEBVTT\n\n00:00:01.000 --> 00:00:05.000\nLegenda de teste em português.\n\n00:00:06.000 --> 00:00:12.000\nEste vídeo é um padrão de teste gerado localmente.\n' > "$D/ep1_pt-BR.vtt"
printf 'WEBVTT\n\n00:00:01.000 --> 00:00:05.000\nTest subtitle in English.\n\n00:00:06.000 --> 00:00:12.000\nThis video is a locally generated test pattern.\n' > "$D/ep1_en.vtt"
ffmpeg -y -loglevel error -i "$D/ep1_480p.mp4" -c copy -hls_time 4 -hls_playlist_type vod -hls_segment_filename "$D/hls/ep2_%03d.ts" "$D/hls/ep2.m3u8"
echo "mídia de demonstração gerada em $D"
