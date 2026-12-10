#!/usr/bin/env python3
"""
Ordner-Struktur: dieses Skript + die zwei v-Isu3nbJczgg*.webp in den Website-Ordner
legen (dort, wo index.html, img/ und video/ liegen). Dann:

    python3 fix_site.py          # Ton raus + HTML-Fixes + neues Titelbild
    python3 fix_site.py --crop   # zusätzlich eingebrannte schwarze Ränder wegschneiden

Braucht ffmpeg. Originale werden nach video_original/ und index.html.bak gesichert.
"""
import re, shutil, subprocess, sys
from pathlib import Path

root = Path(__file__).resolve().parent
apply_crop = '--crop' in sys.argv

# ---------- 1) index.html patchen ----------
p = root / 'index.html'
if not p.exists():
    sys.exit('index.html nicht gefunden - Skript in den Website-Ordner legen.')
html = p.read_text(encoding='utf-8')
if not (root / 'index.html.bak').exists():
    shutil.copy2(p, root / 'index.html.bak')


def patch(old, new, label):
    global html
    if new in html:
        print(f'  schon erledigt: {label}')
    elif old in html:
        html = html.replace(old, new, 1)
        print(f'  ok: {label}')
    else:
        sys.exit(f'FEHLER: Stelle nicht gefunden: {label}')


def patch_re(pattern, new, label):
    global html
    html2, n = re.subn(pattern, lambda m: new, html, count=1, flags=re.S)
    if n:
        html = html2
        print(f'  ok: {label}')
    else:
        print(f'  uebersprungen (schon erledigt?): {label}')


print('HTML:')
# Video füllt die Box komplett (keine schwarzen Balken, gleiche Logik wie das Titelbild)
patch('.yt iframe,.yt video{position:absolute;inset:0;width:100%;height:100%;border:0;z-index:3;background:#000}',
      '.yt iframe,.yt video{position:absolute;inset:0;width:100%;height:100%;border:0;z-index:3;background:#000}\n'
      '.yt video{object-fit:cover}',
      'object-fit:cover fuer Videos')
# Hero in 16:9 statt 21:9, damit das Bild nicht oben/unten abgeschnitten wird
patch('.reel-stage .yt{aspect-ratio:21/9;min-height:260px;width:100%}',
      '.reel-stage .yt{aspect-ratio:16/9;width:100%}',
      'Hero-Video 16:9')
# YouTube-Fallback raus (dort liefe der Originalton weiter), Videos immer lokal und stumm
patch_re(r"function ytFrame\(w\)\{.*?\n\}\n", '', 'YouTube-Fallback entfernt')
patch_re(r"document\.querySelectorAll\('\.yt'\)\.forEach\(w=>\{\n  const b=.*?\n\}\);\n\n// 3\.",
         """document.querySelectorAll('.yt').forEach(w=>{
  const b=w.querySelector('button');
  w._btn=b;
  b.addEventListener('click',()=>{
    document.querySelectorAll('.yt video').forEach(v=>v.pause());
    const v=document.createElement('video');
    v.src=w.dataset.src;
    v.poster=w.querySelector('img').currentSrc;
    v.controls=true;v.playsInline=true;v.muted=true;v.preload='metadata';
    v.setAttribute('aria-label',w.dataset.t);
    b.replaceWith(v);
    v.play().catch(()=>{});
  });
});

// 3.""", 'Video-Player lokal und stumm')
patch_re(r"<h3>Videos</h3>\s*<p>.*?</p>",
         "<h3>Videos</h3>\n      <p>Die Videos werden direkt von dieser Website abgespielt, es werden dafür keine Daten an Dritte übermittelt.</p>",
         'Datenschutz-Absatz zu Videos')
p.write_text(html, encoding='utf-8')

# ---------- 2) Titelbild ----------
print('Titelbild:')
(root / 'img').mkdir(exist_ok=True)
for name in ('v-Isu3nbJczgg.webp', 'v-Isu3nbJczgg-700.webp'):
    src = root / name
    if src.exists():
        shutil.copy2(src, root / 'img' / name)
        print(f'  kopiert: img/{name}')
    else:
        print(f'  fehlt neben dem Skript: {name}')

# ---------- 3) Videos: Ton raus (+ optional Ränder) ----------
print('Videos:')
orig = root / 'video_original'
orig.mkdir(exist_ok=True)
for v in sorted((root / 'video').glob('*.mp4')):
    backup = orig / v.name
    if not backup.exists():
        shutil.copy2(v, backup)
    probe = subprocess.run(
        ['ffmpeg', '-hide_banner', '-ss', '1', '-i', str(backup), '-t', '10',
         '-vf', 'cropdetect=limit=16:round=2', '-an', '-f', 'null', '-'],
        capture_output=True, text=True).stderr
    size = re.search(r'Video:.*?, (\d{2,5})x(\d{2,5})', probe)
    crops = re.findall(r'crop=(\d+):(\d+):(\d+):(\d+)', probe)
    W, H = (int(size.group(1)), int(size.group(2))) if size else (0, 0)
    cw, ch, cx, cy = map(int, crops[-1]) if crops else (W, H, 0, 0)
    bars = size and (W - cw > 8 or H - ch > 8)
    tmp = v.with_name(v.stem + '.tmp.mp4')
    if apply_crop and bars:
        cmd = ['ffmpeg', '-y', '-i', str(backup), '-vf', f'crop={cw}:{ch}:{cx}:{cy}',
               '-c:v', 'libx264', '-crf', '17', '-preset', 'slow', '-pix_fmt', 'yuv420p',
               '-an', '-movflags', '+faststart', str(tmp)]
        note = f'Ränder weggeschnitten ({W}x{H} -> {cw}x{ch})'
    else:
        cmd = ['ffmpeg', '-y', '-i', str(backup), '-c:v', 'copy', '-an',
               '-movflags', '+faststart', str(tmp)]
        note = 'Ton entfernt'
        if bars:
            note += f' | ACHTUNG: eingebrannte Ränder erkannt ({W}x{H}, Inhalt {cw}x{ch}), mit --crop entfernen'
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode:
        print(f'  FEHLER bei {v.name}:\n{r.stderr[-400:]}')
        tmp.unlink(missing_ok=True)
        continue
    tmp.replace(v)
    print(f'  {v.name}: {note}')
print('Fertig. Danach hart neu laden (Strg+Shift+R) und committen.')
