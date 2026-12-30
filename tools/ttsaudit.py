#!/usr/bin/env python3
"""Voice-file audit for Little Scholars / Quiz Arena.

Every English sentence the player can read aloud must exist as tts/<hash>.mp3, because some
school tablets have no built-in voice.  This script lists every spoken text of every quiz,
reports the missing ones and (with --make) records them with piper and rebuilds tts/index.json.

Usage:
  1. dump the quizzes:  select path, data from docs where path like 'quiz/%'   (save result to a file)
  2. python3 tools/ttsaudit.py DUMP_FILE            -> report only (exit code 1 if something is missing)
     python3 tools/ttsaudit.py DUMP_FILE --make     -> record the missing files, rebuild tts/index.json
Voice model (en_US lessac medium) is downloaded to /tmp/en on demand.
Arabic texts are skipped here (see tools for ar_JO kareem voice).
"""
import json, re, sys, os, subprocess, wave, urllib.request
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TTS = os.path.join(ROOT, 'tts')
AR = re.compile(r'[\u0600-\u06FF]')

def clean(t):
    t = '' if t is None else str(t)
    t = re.sub(r'_{2,}', ' blank ', t); t = re.sub(r'<[^>]+>', ' ', t)
    t = t.replace('\u201c', '"').replace('\u201d', '"')
    return re.sub(r'\s+', ' ', t).strip()

def hsh(t):
    s = t.encode('utf-8')
    def f(h, p):
        for b in s:
            h ^= b; h = (h * p) & 0xFFFFFFFF
        return h
    return '%08x%08x' % (f(0x811c9dc5, 16777619), f(0x9747b28c, 0x85ebca6b))

def opt_say(t):  # same rule as qOptSay in the app
    t = str(t)
    if t.startswith('[['): return ''
    if '|' in t: return t.split('|')[1]
    return t if re.search(r'[A-Za-z0-9\u0600-\u06FF]', t) else ''

def texts_of(doc):
    out = set()
    def add(x):
        if x is None: return
        c = clean(x)
        if c: out.add(c)
    def words(x):
        for w in re.findall(r"[A-Za-z][A-Za-z'’-]*", clean(x)): out.add(w)
    for s in doc.get('sect') or []:
        add(s.get('t')); words(s.get('t'))
        for p in re.split(r'\n+', str(s.get('s') or '')):
            if p.strip(): add(p.strip()); words(p)
        if s.get('w'): add(s['w']); words(s['w'])
    for key in ('title',):
        add(doc.get(key))
    for i, q in enumerate(doc.get('q') or []):
        n = i + 1; ty = q.get('type') or 'mc'; L = 'ABCDEF'
        opts = q.get('o') or []
        add(q.get('t')); words(q.get('t'))
        add('Question %d.' % n)
        for t in opts:
            s = opt_say(t)
            if s: add(s); words(s)
        if ty == 'multi':
            add('Choose %s answers.' % q.get('n')); [add(L[k] + '. ' + opt_say(t)) for k, t in enumerate(opts)]
        elif ty == 'pick':
            add('Tap the right words.'); [add(w) for w in q.get('words') or []]
        elif ty == 'match':
            add('Match each one. Choose from:')
            for l, r in q.get('pairs') or []: add(l); add(r); words(l); words(r)
        elif ty == 'order':
            add('Put these in order.'); [add(t) for t in q.get('items') or []]
            for t in q.get('items') or []: words(t)
        else:
            for k, t in enumerate(opts):
                s = opt_say(t)
                if s: add(L[k] + '. ' + s)
        for k in ('hint', 'why'):
            if q.get(k): add(q[k]); words(q[k])
        if q.get('ans') and ty in ('gap', 'open'): add(q['ans']); words(q['ans'])
    return {t for t in out if not AR.search(t)}

def need_file(c, have):
    if hsh(c) in have: return None
    if not re.search(r'\s', c) and hsh(c.lower()) in have: return None
    return hsh(c)

def load_dump(p):
    raw = open(p).read()
    try: raw = json.loads(raw)['result']
    except Exception: pass
    a = raw.index('[{'); b = raw.rindex('}]') + 2
    return json.loads(raw[a:b])

def make(missing):
    from piper import PiperVoice
    os.makedirs('/tmp/en', exist_ok=True)
    m = '/tmp/en/en_US-lessac-medium.onnx'
    base = 'https://huggingface.co/rhasspy/piper-voices/resolve/main/en/en_US/lessac/medium/en_US-lessac-medium.onnx'
    for f, u in ((m, base), (m + '.json', base + '.json')):
        if not os.path.exists(f): urllib.request.urlretrieve(u, f)
    v = PiperVoice.load(m)
    for k, (h, c) in enumerate(sorted(missing.items())):
        if os.path.exists(os.path.join(TTS, h + '.mp3')): continue
        wav = '/tmp/en/_t.wav'
        with wave.open(wav, 'wb') as w: v.synthesize_wav(c, w)
        subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', wav, '-ac', '1', '-ar', '22050', '-b:a', '32k', os.path.join(TTS, h + '.mp3')], check=True)
        if k % 50 == 0: print('recorded', k, '/', len(missing), flush=True)

if __name__ == '__main__':
    have = set(json.load(open(os.path.join(TTS, 'index.json'))))
    rows = load_dump(sys.argv[1]); missing = {}; per = {}
    for r in rows:
        mm = 0
        for c in texts_of(r['data']):
            h = need_file(c, have)
            if h: missing[h] = c; mm += 1
        per[r['path']] = mm
    for p, n in per.items():
        if n: print('%-48s missing %d' % (p, n))
    print('TOTAL missing:', len(missing))
    if '--make' in sys.argv and missing:
        try: make(missing)
        finally: pass
        names = sorted(f[:-4] for f in os.listdir(TTS) if f.endswith('.mp3'))
        json.dump(names, open(os.path.join(TTS, 'index.json'), 'w'))
        print('index.json now lists', len(names))
    sys.exit(1 if missing and '--make' not in sys.argv else 0)
