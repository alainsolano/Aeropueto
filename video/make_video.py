#!/usr/bin/env python3
"""Genera el vídeo explicativo del programa de control de equipajes."""
import os, sys, re, math, wave, hashlib, subprocess
from multiprocessing import Pool
from PIL import Image, ImageDraw, ImageFont

W, H, FPS = 1920, 1080, 30
BASE = os.path.dirname(os.path.abspath(__file__))
SCR = os.path.dirname(BASE)
PIPER = SCR + '/venv/bin/piper'
MODEL = SCR + '/voz/es-carlfm-x-low.onnx'
AUD = BASE + '/audio'; os.makedirs(AUD, exist_ok=True)
OUT = BASE + '/parts'; os.makedirs(OUT, exist_ok=True)
DEMO = SCR + '/demo.tsv'
PRE, GAP, TAIL = 0.6, 0.55, 0.5
SR = 16000

BG = (13, 19, 33); PANEL = (24, 33, 52); PANEL2 = (36, 50, 78)
TXT = (226, 232, 240); MUTED = (140, 155, 180); DARK = (10, 14, 24)
ORANGE = (249, 115, 22); BLUE = (56, 189, 248); GREEN = (34, 197, 94)
RED = (239, 68, 68); YELLOW = (250, 204, 21); PURPLE = (192, 132, 252)
PINK = (244, 114, 182); TEAL = (45, 212, 191); GREY = (75, 88, 112)
SCOLS = [ORANGE, PINK, (96, 165, 250), (52, 211, 153), YELLOW, PURPLE, TEAL]

FD = '/usr/share/fonts/truetype/dejavu/'
_fc = {}
def F(sz, b=False, m=False):
    k = (sz, b, m)
    if k not in _fc:
        n = ('DejaVuSansMono-Bold.ttf' if b else 'DejaVuSansMono.ttf') if m else \
            ('DejaVuSans-Bold.ttf' if b else 'DejaVuSans.ttf')
        _fc[k] = ImageFont.truetype(FD + n, sz)
    return _fc[k]

def clamp(x, a=0.0, b=1.0): return max(a, min(b, x))
def ease(x): x = clamp(x); return x * x * (3 - 2 * x)
def lerp(a, b, t): return a + (b - a) * t
def mix(c, b, a): a = clamp(a); return tuple(int(b[i] + (c[i] - b[i]) * a) for i in range(3))
def tw(d, s, f): return d.textlength(s, font=f)
def text(d, xy, s, f, c, anchor='la'): d.text(xy, s, font=f, fill=c, anchor=anchor)
def rr(d, box, r, fill=None, outline=None, w=1):
    d.rounded_rectangle([int(v) for v in box], int(r), fill=fill, outline=outline, width=w)

def wrap(d, s, f, maxw):
    lines, cur = [], ''
    for wd in s.split():
        t = (cur + ' ' + wd).strip()
        if tw(d, t, f) <= maxw: cur = t
        else: lines.append(cur); cur = wd
    if cur: lines.append(cur)
    return lines

def arrow(d, p1, p2, c, w=5, head=20, prog=1.0):
    if prog <= 0: return
    x1, y1 = p1; x2, y2 = p2
    ex, ey = x1 + (x2 - x1) * prog, y1 + (y2 - y1) * prog
    ang = math.atan2(ey - y1, ex - x1)
    lx, ly = ex - math.cos(ang) * head * 0.8, ey - math.sin(ang) * head * 0.8
    d.line([(x1, y1), (lx, ly)], fill=c, width=w)
    d.polygon([(ex, ey), (ex - head * math.cos(ang - 0.45), ey - head * math.sin(ang - 0.45)),
               (ex - head * math.cos(ang + 0.45), ey - head * math.sin(ang + 0.45))], fill=c)

def poly(d, pts, c, w=5, prog=1.0, head=20):
    if prog <= 0: return
    L = [math.dist(pts[i], pts[i + 1]) for i in range(len(pts) - 1)]
    target = sum(L) * clamp(prog); out = [pts[0]]; acc = 0
    for i, l in enumerate(L):
        if acc + l >= target:
            f = (target - acc) / l if l else 0
            out.append((pts[i][0] + (pts[i + 1][0] - pts[i][0]) * f, pts[i][1] + (pts[i + 1][1] - pts[i][1]) * f))
            break
        out.append(pts[i + 1]); acc += l
    for i in range(len(out) - 2):
        d.line([out[i], out[i + 1]], fill=c, width=w)
        d.ellipse([out[i + 1][0] - w / 2, out[i + 1][1] - w / 2, out[i + 1][0] + w / 2, out[i + 1][1] + w / 2], fill=c)
    if len(out) >= 2:
        if head: arrow(d, out[-2], out[-1], c, w, head)
        else: d.line([out[-2], out[-1]], fill=c, width=w)

def zigzag(p1, p2, n=9, amp=16):
    (x1, y1), (x2, y2) = p1, p2
    pts = []
    for i in range(n + 1):
        t = i / n; off = 0 if i in (0, n) else (amp if i % 2 else -amp)
        pts.append((lerp(x1, x2, t), lerp(y1, y2, t) + off))
    return pts

def suitcase(d, cx, cy, s, col, label=None, a=1.0):
    if a <= 0: return
    c = mix(col, BG, a); w, h = s * 1.35, s
    hw = s * 0.45
    rr(d, [cx - hw / 2, cy - h / 2 - s * 0.24, cx + hw / 2, cy - h / 2 + 6], s * 0.1, outline=c, w=max(3, int(s * 0.08)))
    rr(d, [cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2], s * 0.16, fill=c)
    sc = mix(DARK, c, 0.3)
    for fx in (-0.3, 0.3):
        d.line([(cx + w * fx, cy - h / 2 + 3), (cx + w * fx, cy + h / 2 - 3)], fill=sc, width=max(2, int(s * 0.06)))
    if label is not None:
        text(d, (cx, cy + 1), str(label), F(max(10, int(s * 0.38)), True), mix(DARK, BG, a), 'mm')

def pbox(d, box, title, col, a=1.0, focus=False, sub=None, tsize=30, top=False):
    if a <= 0: return
    x1, y1, x2, y2 = box
    rr(d, box, 18, fill=mix(PANEL2 if focus else PANEL, BG, a), outline=mix(col, BG, a * (1 if focus else 0.5)), w=4 if focus else 3)
    if top or sub:
        text(d, ((x1 + x2) / 2, y1 + 34), title, F(tsize, True), mix(TXT, BG, a), 'mm')
    else:
        text(d, ((x1 + x2) / 2, (y1 + y2) / 2), title, F(tsize, True), mix(TXT, BG, a), 'mm')
    if sub:
        for i, l in enumerate(sub.split('\n')):
            text(d, ((x1 + x2) / 2, y1 + 72 + i * 30), l, F(22), mix(MUTED, BG, a), 'mm')

def sem_badge(d, x, y, name, val, a=1.0, flash=0.0, col=BLUE, w=320, h=60, fs=20):
    if a <= 0: return
    rr(d, [x, y, x + w, y + h], 14, fill=mix(mix(YELLOW, PANEL, flash * 0.55), BG, a), outline=mix(col, BG, a), w=3)
    text(d, (x + 16, y + h / 2), name, F(fs, m=True), mix(TXT, BG, a), 'lm')
    cx, cy, r = x + w - 32, y + h / 2, h / 2 - 8
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=mix(GREEN if val else GREY, BG, a))
    text(d, (cx, cy), str(val), F(int(r * 1.2), True), mix(DARK if val else TXT, BG, a), 'mm')

def tag(d, x, y, s, col, a=1.0, fs=22, anchor='l'):
    if a <= 0: return
    f = F(fs, True); w = tw(d, s, f) + 28; h = fs + 18
    if anchor == 'm': x -= w / 2
    rr(d, [x, y, x + w, y + h], h / 2, fill=mix(mix(col, BG, 0.18), BG, a), outline=mix(col, BG, a), w=2)
    text(d, (x + w / 2, y + h / 2), s, f, mix(col, BG, a), 'mm')

KW = set('while if else int void return const sizeof break char float bool static volatile struct typedef for define extern NULL true false'.split())
TOK = re.compile(r'(//.*$|"[^"]*"|\'[^\']*\'|\b\d+(?:\.\d+)?f?\b|\b[A-Za-z_]\w*\b|\s+|.)')
def code_line(d, x, y, line, f, a, bg):
    toks = [m.group(0) for m in TOK.finditer(line)]
    cx = x
    for i, t in enumerate(toks):
        if t.startswith('//'): c = MUTED
        elif t[0] in '"\'': c = GREEN
        elif t[0].isdigit(): c = ORANGE
        elif t in KW: c = PURPLE
        elif re.match(r'^[A-Za-z_]\w*$', t):
            nxt = ''.join(toks[i + 1:i + 3]).lstrip()
            c = BLUE if nxt.startswith('(') else (YELLOW if t.isupper() and len(t) > 1 else TXT)
        else: c = (200, 210, 225)
        if t.strip(): d.text((cx, y), t, font=f, fill=mix(c, bg, a))
        cx += tw(d, t, f)

def code_panel(d, x, y, w, lines, hl=(), size=22, a=1.0, title=None, hlcol=ORANGE, dim=True):
    if a <= 0: return 0
    f = F(size, m=True); lh = int(size * 1.55); top = 52 if title else 18
    h = top + lh * len(lines) + 18
    pb = mix(PANEL, BG, a)
    rr(d, [x, y, x + w, y + h], 16, fill=pb)
    if title:
        for i, cc in enumerate([RED, YELLOW, GREEN]):
            d.ellipse([x + 18 + i * 24, y + 18, x + 32 + i * 24, y + 32], fill=mix(cc, BG, a * 0.8))
        text(d, (x + 100, y + 14), title, F(20), mix(MUTED, BG, a))
    for i, l in enumerate(lines):
        ly = y + top + i * lh; al = a
        if i in hl:
            rr(d, [x + 8, ly - 4, x + w - 8, ly + lh - 6], 6, fill=mix(mix(hlcol, PANEL, 0.22), BG, a))
            d.rectangle([x + 8, ly - 4, x + 13, ly + lh - 6], fill=mix(hlcol, BG, a))
        elif dim and hl: al = a * 0.5
        code_line(d, x + 26, ly, l, f, al, pb)
    return h

def header(d, num, chap, title, a=1.0):
    text(d, (90, 58), f'{num:02d} · {chap.upper()}', F(26, True), mix(ORANGE, BG, a))
    text(d, (90, 96), title, F(48, True), mix(TXT, BG, a))

def subtitle(d, s):
    f = F(32); lines = wrap(d, s, f, 1660); lh = 44
    h = lh * len(lines) + 30; y0 = H - 34 - h
    rr(d, [110, y0, W - 110, y0 + h], 18, fill=(7, 10, 19))
    for i, l in enumerate(lines):
        text(d, (W / 2, y0 + 15 + i * lh + lh / 2), l, f, TXT, 'mm')

def parse(s):
    return (re.sub(r'\{([^|}]*)\|([^}]*)\}', r'\1', s), re.sub(r'\{([^|}]*)\|([^}]*)\}', r'\2', s))

class Ctx:
    def __init__(s, k, t, starts, durs):
        s.k, s.t, s.starts, s.durs = k, t, starts, durs
        s.st = starts[k] + t; s.dur = durs[k]; s.p = clamp(t / max(0.1, durs[k] - 0.3))
    def at(s, k0, delay=0.0, d=0.6):
        return ease((s.st - (s.starts[k0] + delay)) / d) if k0 < len(s.starts) else 0.0
    def prog(s, k0, a=0.0, b=None):
        """Progreso lineal 0..1 dentro del segmento k0 entre a y (dur-b) segundos."""
        if s.k < k0: return 0.0
        if s.k > k0: return 1.0
        end = s.durs[k0] - (0.4 if b is None else b)
        return clamp((s.t - a) / max(0.1, end - a))

# ---------------------------------------------------------------- escenas
SCENES = []
def scene(num, chap, title, segs):
    def deco(fn):
        SCENES.append(dict(num=num, chap=chap, title=title, segs=segs, draw=fn)); return fn
    return deco

# 0 · Portada
@scene(0, '', '', [
    "En este vídeo vamos a ver, paso a paso, cómo funciona nuestro programa de control de equipajes de un aeropuerto.",
    "Veremos qué hace cada proceso y cada hilo, y cómo se comunican y se sincronizan con los mecanismos {POSIX|pósix}.",
])
def s_portada(d, c):
    a = c.at(0, 0, 0.8)
    text(d, (W / 2, 250), 'MAD · BCN · LON · PAR · BIO', F(28, True), mix(ORANGE, BG, a), 'mm')
    text(d, (W / 2, 360), 'Control de equipajes', F(88, True), mix(TXT, BG, a), 'mm')
    text(d, (W / 2, 465), 'de un aeropuerto', F(88, True), mix(TXT, BG, a), 'mm')
    a2 = c.at(0, 0.5, 0.8)
    text(d, (W / 2, 560), 'Cómo funciona el programa, paso a paso', F(38), mix(BLUE, BG, a2), 'mm')
    text(d, (W / 2, 620), 'Sistemas Operativos · Práctica grupal · Modelo A', F(26), mix(MUTED, BG, a2), 'mm')
    text(d, (W / 2, 662), 'Jon Aranjuelo · Alain Solano · Alex Segura · Jon Xue Urcelay', F(24), mix(MUTED, BG, a2), 'mm')
    d.line([(160, 820), (W - 160, 820)], fill=mix(GREY, BG, a2), width=4)
    for i in range(5):
        x = 160 + ((c.st * 150 + i * 360) % (W - 320))
        suitcase(d, x, 785, 46, SCOLS[i], a=a2 * clamp(min(x - 160, W - 160 - x) / 80))

# 1 · La idea
ST1 = [(300, 'Facturación', 'el pasajero entrega\nla maleta', ORANGE), (740, 'Escaneo', 'se revisa\nel contenido', BLUE),
       (1180, 'Clasificación', 'según el vuelo\nde destino', BLUE), (1620, 'Carga', 'la maleta sube\nal avión ✈', BLUE)]
@scene(1, 'La idea', 'El viaje de una maleta', [
    "La idea es simular el viaje de una maleta, desde que el pasajero la entrega en el mostrador hasta que la cargan en el avión.",
    "La maleta pasa por cuatro etapas: facturación, escaneo, clasificación según el vuelo de destino, y carga.",
    "La facturación la hace un proceso. Las otras tres etapas las hacen tres hilos, dentro de otro proceso distinto.",
    "Cuando la maleta ya está en el avión, se avisa al mostrador para que informe al pasajero.",
])
def s_idea(d, c):
    k = c.k
    hi = -1
    if k == 1: hi = min(3, int(c.t / max(0.5, (c.dur - 0.6) / 4)))
    for i, (x, n, desc, col) in enumerate(ST1):
        a = c.at(0, 0.15 * i)
        foc = (hi == i)
        rr(d, [x - 170, 330, x + 170, 540], 20, fill=mix(PANEL2 if foc else PANEL, BG, a), outline=mix(YELLOW if foc else col, BG, a * (1 if foc else 0.6)), w=4 if foc else 3)
        d.ellipse([x - 26, 348, x + 26, 400], fill=mix(col, BG, a))
        text(d, (x, 374), str(i + 1), F(28, True), mix(DARK, BG, a), 'mm')
        text(d, (x, 432), n, F(32, True), mix(TXT, BG, a), 'mm')
        for j, l in enumerate(desc.split('\n')):
            text(d, (x, 478 + j * 30), l, F(22), mix(MUTED, BG, a), 'mm')
    d.line([(120, 625), (1800, 625)], fill=mix(GREY, BG, c.at(0)), width=6)
    if k == 0: x = lerp(300, 1620, ease(c.prog(0, 0.5, 0.6)))
    elif k == 1: x = ST1[max(0, hi)][0]
    else: x = 1620
    suitcase(d, x, 592, 44, ORANGE, '#7', c.at(0))
    a2 = c.at(2, 0.2)
    if a2 > 0:
        d.line([(140, 690), (140, 710), (460, 710), (460, 690)], fill=mix(ORANGE, BG, a2), width=4)
        text(d, (300, 750), 'Proceso Facturación', F(28, True), mix(ORANGE, BG, a2), 'mm')
        a3 = c.at(2, 1.2)
        d.line([(580, 690), (580, 710), (1780, 710), (1780, 690)], fill=mix(BLUE, BG, a3), width=4)
        text(d, (1180, 750), 'Proceso Clasificación · 3 hilos', F(28, True), mix(BLUE, BG, a3), 'mm')
    a4 = c.prog(3, 0.2, 1.0) if k >= 3 else 0
    if a4 > 0:
        poly(d, [(1620, 325), (1620, 250), (300, 250), (300, 322)], ORANGE, 5, a4)
        text(d, (960, 222), 'confirmación: «su maleta ya está en el avión»', F(26, True), mix(ORANGE, BG, c.at(3, 1.0)), 'mm')

# 2 · Arquitectura
@scene(2, 'Arquitectura', 'Tres procesos, tres hilos y cuatro mecanismos', [
    "Este es el esquema completo. Hay tres procesos: el padre y sus dos hijos.",
    "El padre crea a los hijos con {fork|fork}, y después se queda esperando a que terminen.",
    "Facturación envía cada maleta a Clasificación por una cola de mensajes con diez huecos.",
    "Dentro de Clasificación, tres hilos procesan cada maleta en orden, encadenados con dos semáforos.",
    "Y en sentido contrario: el hilo de carga deja el número de la maleta en memoria compartida, y avisa a Facturación con la señal {SIGUSR1|sig, u, ese, erre, uno}.",
    "Las flechas naranjas son comunicación entre procesos. Las azules, sincronización entre hilos.",
])
def s_arq(d, c):
    k = c.k; a0 = c.at(0)
    pbox(d, (760, 175, 1160, 275), 'Proceso padre', PURPLE, a0, k in (0, 1), sub='crea · lanza · espera · limpia', tsize=28)
    pbox(d, (110, 340, 540, 560), 'Facturación', ORANGE, c.at(0, 0.2), k == 0, sub='crea una maleta\ncada 3–7 s')
    pbox(d, (1120, 320, 1820, 860), 'Clasificación', BLUE, c.at(0, 0.4), k == 0, top=True)
    a1 = c.at(1, 0.2)
    if k >= 1:
        p = c.prog(1, 0.2, 1.2)
        arrow(d, (860, 275), (330, 336), mix(PURPLE, BG, a1), 4, 18, p)
        arrow(d, (1060, 275), (1470, 316), mix(PURPLE, BG, a1), 4, 18, p)
        text(d, (560, 290), 'fork()', F(24, True, True), mix(PURPLE, BG, a1), 'mm')
        text(d, (1300, 280), 'fork()', F(24, True, True), mix(PURPLE, BG, a1), 'mm')
    a2 = c.at(2)
    if a2 > 0:
        foc = k == 2
        text(d, (790, 372), 'Cola de mensajes · máx. 10', F(22, True), mix(YELLOW if foc else TXT, BG, a2), 'mm')
        for i in range(10):
            sx = 585 + i * 41
            rr(d, [sx, 400, sx + 36, 470], 8, fill=mix(PANEL, BG, a2), outline=mix(ORANGE if foc else GREY, BG, a2), w=2)
        arrow(d, (540, 435), (580, 435), mix(ORANGE, BG, a2), 5, 16)
        arrow(d, (1000, 435), (1116, 435), mix(ORANGE, BG, a2), 5, 16)
        text(d, (640, 500), 'mq_send', F(20, m=True), mix(MUTED, BG, a2), 'mm')
        text(d, (1050, 500), 'mq_receive', F(20, m=True), mix(MUTED, BG, a2), 'mm')
        if foc:
            x = lerp(470, 1180, (c.t * 0.28) % 1.0)
            suitcase(d, x, 435, 28, SCOLS[int(c.t * 0.28) % 6], a=a2)
    a3 = c.at(3)
    if a3 > 0:
        foc = k == 3
        for i, (y, n) in enumerate([(400, 'Hilo escaneo'), (560, 'Hilo clasificación'), (720, 'Hilo carga')]):
            pbox(d, (1150, y, 1450, y + 80), n, BLUE, c.at(3, 0.25 * i), foc, tsize=24)
        arrow(d, (1300, 480), (1300, 556), mix(BLUE, BG, a3), 5, 16)
        arrow(d, (1300, 640), (1300, 716), mix(BLUE, BG, a3), 5, 16)
        sem_badge(d, 1480, 490, 'sem_clasificacion', 0, c.at(3, 0.5), w=315, h=56, fs=18)
        sem_badge(d, 1480, 650, 'sem_carga', 0, c.at(3, 0.7), w=315, h=56, fs=18)
    a4 = c.at(4)
    if a4 > 0:
        foc = k == 4
        pbox(d, (640, 585, 960, 680), 'Memoria compartida', ORANGE, a4, foc, sub='int · id de la maleta', tsize=24)
        sem_badge(d, 660, 692, 'sem_shm', 1, a4, col=ORANGE, w=280, h=52, fs=18)
        p = c.prog(4, 0.3, 2.0) if k == 4 else 1
        arrow(d, (1148, 745), (966, 650), mix(ORANGE, BG, a4), 5, 18, clamp(p * 3))
        arrow(d, (636, 615), (546, 535), mix(ORANGE, BG, a4), 5, 18, clamp(p * 3 - 2))
        poly(d, [(1148, 790), (1100, 840), (330, 840), (330, 566)], mix(ORANGE, BG, a4), 5, clamp(p * 3 - 1))
        text(d, (720, 815), 'SIGUSR1 · kill()', F(24, True, True), mix(ORANGE, BG, a4 * clamp(p * 3 - 1)), 'mm')
        text(d, (1085, 712), 'escribe', F(20), mix(MUTED, BG, a4), 'mm')
        text(d, (560, 610), 'lee', F(20), mix(MUTED, BG, a4), 'mm')
    a5 = c.at(5)
    if a5 > 0:
        d.line([(110, 205), (170, 205)], fill=mix(ORANGE, BG, a5), width=6)
        text(d, (185, 205), 'comunicación entre procesos', F(24), mix(TXT, BG, a5), 'lm')
        d.line([(110, 250), (170, 250)], fill=mix(BLUE, BG, a5), width=6)
        text(d, (185, 250), 'sincronización entre hilos', F(24), mix(TXT, BG, a5), 'lm')

# 3 · Organización del código
FILES = [('main.c', 'Proceso padre: crea recursos, lanza, espera y limpia', PURPLE),
         ('Facturacion.c / .h', 'Hijo 1: factura maletas y recibe confirmaciones', ORANGE),
         ('Clasificacion.c / .h', 'Hijo 2: recibe maletas y lanza los 3 hilos', BLUE),
         ('Comun.h', 'Includes, nombres de recursos y variables globales', YELLOW),
         ('Maleta.c / .h', 'La estructura Maleta y cómo se crea', GREEN)]
COMUN = ['#define QUEUE_NAME "/cola_equipajes"', '#define SHM_NAME   "/shm_equipajes"', '#define SEM_NAME   "/sem_shm_equipajes"',
         '#define MAX_MSG    10', '', 'extern pid_t pid_facturacion;', 'extern mqd_t mq;', 'extern int *maleta_embarcada_shm;',
         'extern sem_t *sem_shm;', 'extern volatile sig_atomic_t continuar;']
STRUCT = ['typedef struct {', '    int   id;', '    char  destino[32];', '    float peso;', '    char  contenido[64];', '    bool  escaneado;', '} Maleta;']
CREAR = ['Maleta crear_maleta(int id, const char* destino,', '        float peso, const char* contenido, bool escaneado) {',
         '    Maleta m;', '    m.id = id;', '    strncpy(m.destino, destino, sizeof(m.destino) - 1);', "    m.destino[sizeof(m.destino) - 1] = '\\0';",
         '    m.peso = peso;', '    strncpy(m.contenido, contenido, sizeof(m.contenido) - 1);', "    m.contenido[sizeof(m.contenido) - 1] = '\\0';",
         '    m.escaneado = escaneado;', '    return m;', '}']
@scene(3, 'Organización del código', 'Un módulo por responsabilidad', [
    "El código está dividido en módulos, uno por responsabilidad.",
    "{main.c|main punto ce} es el proceso padre. {Facturacion.c|Facturación punto ce} y {Clasificacion.c|Clasificación punto ce} son los dos procesos hijos.",
    "{Comun.h|Común punto hache} reúne los includes, los nombres de los recursos y las variables globales que usan todos los módulos.",
    "Ojo: después de {fork|fork}, cada proceso tiene su propia copia de esas variables. Lo único compartido de verdad son los recursos {POSIX|pósix}, como la memoria compartida.",
    "{Maleta.h|Maleta punto hache} define la estructura que viaja por el sistema: identificador, destino, peso, contenido, y si ya está escaneada.",
    "Y {crear_maleta|crear maleta} rellena esa estructura, copiando las cadenas con un límite para no desbordar los arrays.",
])
def s_mod(d, c):
    k = c.k
    focus = {1: {0, 1, 2}, 2: {3}, 3: {3}, 4: {4}, 5: {4}}.get(k, set())
    for i, (n, desc, col) in enumerate(FILES):
        a = c.at(0, 0.25 * i); y = 185 + i * 100
        foc = i in focus
        rr(d, [90, y, 790, y + 84], 16, fill=mix(PANEL2 if foc else PANEL, BG, a), outline=mix(col, BG, a * (1 if foc else 0.35)), w=4 if foc else 2)
        d.rectangle([90, y + 14, 96, y + 70], fill=mix(col, BG, a))
        text(d, (120, y + 24), n, F(26, True, True), mix(col, BG, a), 'lm')
        text(d, (120, y + 60), desc, F(21), mix(TXT if foc else MUTED, BG, a), 'lm')
    if k in (2, 3):
        hl = {0, 1, 2, 3} if k == 2 else {5, 6, 7, 8, 9}
        code_panel(d, 850, 185, 990, COMUN, hl, 22, c.at(2), 'Comun.h', YELLOW if k == 2 else RED)
        if k == 3:
            a = c.at(3, 0.6)
            rr(d, [850, 650, 1840, 790], 16, fill=mix((48, 20, 24), BG, a), outline=mix(RED, BG, a), w=3)
            text(d, (880, 690), 'Tras fork(), cada proceso tiene SU copia de las globales.', F(25, True), mix(TXT, BG, a), 'lm')
            text(d, (880, 745), 'Compartido de verdad: la cola, la memoria (mmap) y el semáforo.', F(23), mix(MUTED, BG, a), 'lm')
    if k == 4:
        code_panel(d, 850, 185, 620, STRUCT, set(range(1, 6)), 24, c.at(4), 'Maleta.h', GREEN)
        a = c.at(4, 0.6)
        suitcase(d, 1650, 330, 120, GREEN, '#3', a)
        for j, l in enumerate(['id = 3', 'destino = "BCN"', 'peso = 17.0', 'contenido = "Ropa"', 'escaneado = false']):
            text(d, (1650, 460 + j * 34), l, F(20, m=True), mix(TXT, BG, c.at(4, 0.9 + 0.25 * j)), 'mm')
    if k == 5:
        code_panel(d, 850, 185, 990, CREAR, {4, 5, 7, 8}, 20, c.at(5), 'Maleta.c', GREEN)

# 4 · Proceso padre
MAIN = ['sigaction(SIGINT, &sa_int, NULL);', 'mq_unlink(QUEUE_NAME); shm_unlink(SHM_NAME); sem_unlink(SEM_NAME);',
        'attr.mq_maxmsg  = MAX_MSG;               // 10', 'attr.mq_msgsize = sizeof(Maleta);',
        'mq = mq_open(QUEUE_NAME, O_CREAT | O_RDWR, 0666, &attr);', 'shm_fd = shm_open(SHM_NAME, O_CREAT | O_RDWR, 0666);',
        'ftruncate(shm_fd, sizeof(int));', 'maleta_embarcada_shm = mmap(NULL, sizeof(int),',
        '        PROT_READ | PROT_WRITE, MAP_SHARED, shm_fd, 0);', 'sem_shm = sem_open(SEM_NAME, O_CREAT, 0666, 1);',
        'pid_facturacion = fork();      // hijo 1', '    ... hijo: ejecutarFacturacion();',
        'pid_clasificacion = fork();    // hijo 2', '    ... hijo: ejecutarClasificacion();',
        'while (wait(NULL) > 0 || errno == EINTR);', 'sem_unlink(...); shm_unlink(...); mq_unlink(...);']
@scene(4, 'Proceso padre', 'Prepara, lanza, espera y limpia', [
    "Empecemos por el proceso padre. Primero instala el manejador de {SIGINT|sig int}, que veremos al final, y borra los restos de ejecuciones anteriores.",
    "Después crea la cola de mensajes con {mq_open|eme cu open}: como máximo diez mensajes, cada uno del tamaño de una maleta.",
    "Luego crea la memoria compartida: {shm_open|ese hache eme open} crea el objeto, {ftruncate|efe trúncate} le da el tamaño de un entero, y {mmap|eme map} lo proyecta en la memoria del proceso.",
    "Por último crea un semáforo con nombre, que empieza valiendo uno, y que protegerá esa memoria compartida.",
    "Todo esto se crea antes de los {fork|fork}, para que los dos hijos lo hereden ya abierto.",
    "El primer {fork|fork} crea Facturación, y su {PID|pid} queda guardado. El segundo crea Clasificación, que hereda ese {PID|pid} ya rellenado.",
    "Después, el padre se queda en un bucle de {wait|güeit}. Si una señal interrumpe la espera, {errno|érrno} vale {EINTR|e, int}, y el bucle vuelve a esperar.",
    "Cuando los dos hijos han terminado, borra del sistema la cola, la memoria compartida y el semáforo. No queda nada abierto.",
])
def s_padre(d, c):
    k = c.k
    hl = [{0, 1}, {2, 3, 4}, {5, 6, 7, 8}, {9}, set(range(4, 10)), {10, 11, 12, 13}, {14}, {15}][k]
    code_panel(d, 80, 175, 1060, MAIN, hl, 21, c.at(0), 'main.c (simplificado)')
    dead = c.at(7, 0.8) if k >= 7 else 0
    res = [(1, 'Cola de mensajes', '/dev/mqueue/cola_equipajes', '10 × sizeof(Maleta)'),
           (2, 'Memoria compartida', '/dev/shm/shm_equipajes', 'un int · mmap MAP_SHARED'),
           (3, 'Semáforo con nombre', '/dev/shm/sem.sem_shm_equipajes', 'valor inicial 1')]
    for i, (ks, n, path, desc) in enumerate(res):
        a = c.at(ks, 0.4); y = 180 + i * 128
        if a <= 0: continue
        foc = k == ks or k == 4
        col = mix(RED, ORANGE, dead)
        rr(d, [1180, y, 1840, y + 112], 16, fill=mix(PANEL2 if foc else PANEL, BG, a), outline=mix(col, BG, a * (1 if foc or dead else 0.5)), w=3)
        text(d, (1205, y + 28), n, F(26, True), mix(TXT, BG, a * (1 - 0.6 * dead)), 'lm')
        text(d, (1205, y + 64), path, F(19, m=True), mix(YELLOW, BG, a * (1 - 0.6 * dead)), 'lm')
        text(d, (1205, y + 92), desc, F(19), mix(MUTED, BG, a * (1 - 0.6 * dead)), 'lm')
        if dead > 0:
            d.line([(1190, y + 56), (lerp(1190, 1830, dead), y + 56)], fill=RED, width=5)
    if dead > 0: tag(d, 1510, 140, 'unlink → borrado', RED, dead, 20, 'm')
    a = c.at(5, 0.3)
    if a > 0:
        pbox(d, (1360, 590, 1660, 660), 'Padre', PURPLE, a, k == 6, tsize=24)
        arrow(d, (1450, 660), (1300, 750), mix(PURPLE, BG, a), 4, 16, c.at(5, 0.8, 1.0))
        arrow(d, (1570, 660), (1720, 750), mix(PURPLE, BG, a), 4, 16, c.at(5, 2.5, 1.0))
        pbox(d, (1180, 752, 1420, 822), 'Facturación', ORANGE, c.at(5, 1.4), tsize=22)
        pbox(d, (1600, 752, 1840, 822), 'Clasificación', BLUE, c.at(5, 3.1), tsize=22)
        text(d, (1300, 845), 'pid_facturacion', F(18, m=True), mix(YELLOW, BG, c.at(5, 1.6)), 'mm')
        text(d, (1720, 845), 'hereda pid_facturacion', F(18, m=True), mix(YELLOW, BG, c.at(5, 3.4)), 'mm')
    if k == 6:
        aa = 0.6 + 0.4 * math.sin(c.t * 4)
        tag(d, 1510, 545, 'wait() … esperando a los hijos', PURPLE, aa, 20, 'm')

# 5 · Facturación
FACT = ['sigaction(SIGUSR1, &sa_usr1, NULL);    // SA_RESTART', 'while (continuar) {', '    sleep(tiempo_aleatorio(3, 7));',
        '    if (!continuar) break;', '    Maleta m = crear_maleta(num_maleta,', '        destinos[rand() % 5],            // MAD, BCN...',
        '        10.0f + (rand() % 140) / 10.0f,  // 10–23,9 kg', '        contenidos[rand() % 4], false);',
        '    mq_send(mq, (const char *)&m, sizeof(Maleta), 0);', '    num_maleta++;', '}']
QX, QY, QS, QG = 1050, 580, 70, 8
def qslot(i): return QX + (9 - i) * (QS + QG) + QS / 2
@scene(5, 'Facturación → Clasificación', 'La cola de mensajes es la cinta', [
    "El proceso de Facturación instala primero el manejador de la señal {SIGUSR1|sig, u, ese, erre, uno}, por la que recibirá las confirmaciones.",
    "Después entra en un bucle: espera entre tres y siete segundos, como si llegara un pasajero nuevo.",
    "Crea una maleta con datos aleatorios: un destino entre cinco aeropuertos, un peso entre diez y veinticuatro kilos, y un contenido.",
    "Y la envía con {mq_send|eme cu send}. El mensaje es la estructura Maleta completa, copiada dentro de la cola.",
    "La cola no se abre en modo no bloqueante. Así que, si se llenan los diez huecos, {mq_send|eme cu send} se bloquea: el pasajero espera en el mostrador, sin gastar {CPU|ce pe u}.",
    "En cuanto Clasificación saca una maleta de la cola, queda un hueco libre, y Facturación continúa.",
])
def s_fact(d, c):
    k = c.k
    hl = [{0}, {1, 2, 3}, {4, 5, 6, 7}, {8, 9}, {8}, {8}][k]
    code_panel(d, 80, 175, 900, FACT, hl, 20, c.at(0), 'Facturacion.c')
    a = c.at(0, 0.3)
    pbox(d, (1040, 180, 1440, 330), 'Mostrador', ORANGE, a, sub='proceso Facturación')
    if k == 0: tag(d, 1040, 360, 'SIGUSR1 → confirmarDatos()  ·  SA_RESTART', ORANGE, c.at(0, 0.8), 20)
    if k == 1:
        p = (c.t * 0.35) % 1.0
        text(d, (1040, 375), 'sleep(5)  — esperando a un pasajero…', F(22, m=True), MUTED, 'lm')
        rr(d, [1040, 410, 1840, 432], 11, fill=PANEL)
        rr(d, [1040, 410, 1040 + 800 * p, 432], 11, fill=ORANGE)
    if k == 2:
        aa = c.at(2, 0.3)
        rr(d, [1480, 180, 1840, 420], 16, fill=mix(PANEL, BG, aa), outline=mix(GREEN, BG, aa), w=3)
        for j, l in enumerate(['Maleta #3', 'destino   BCN', 'peso      17.0 kg', 'contenido Ropa', 'escaneado false']):
            text(d, (1505, 215 + j * 42), l, F(22 if j else 26, j == 0, True), mix(GREEN if j == 0 else TXT, BG, c.at(2, 0.5 + 0.35 * j)), 'lm')
        suitcase(d, 1240, 395, 50, SCOLS[3], '#3', aa)
    aq = c.at(0, 0.6)
    text(d, (QX, QY - 40), 'Cola /cola_equipajes · 10 huecos', F(22, True), mix(TXT, BG, aq), 'lm')
    for i in range(10):
        x = qslot(i)
        rr(d, [x - QS / 2, QY, x + QS / 2, QY + 84], 10, fill=mix(PANEL, BG, aq), outline=mix(GREY, BG, aq), w=2)
    text(d, (1840, QY + 120), 'salida → Clasificación (mq_receive)', F(20), mix(MUTED, BG, aq), 'rm')
    n = 3
    if k <= 2:
        for i in range(n): suitcase(d, qslot(i), QY + 46, 34, SCOLS[i], i, aq)
    elif k == 3:
        for i in range(3): suitcase(d, qslot(i), QY + 46, 34, SCOLS[i], i)
        p = ease(c.prog(3, 0.6, 1.2))
        suitcase(d, lerp(1240, qslot(3), p), lerp(300, QY + 46, p), lerp(50, 34, p), SCOLS[3], 3)
    elif k == 4:
        m = 4 + int(clamp(c.prog(4, 0.3, 3.0)) * 6.999)
        for i in range(min(10, m)): suitcase(d, qslot(i), QY + 46, 34, SCOLS[i % 7], i)
        if m >= 10:
            bl = c.at(4, c.durs[4] - 3.0, 0.4)
            suitcase(d, 1240, 295, 50, SCOLS[3], 10, bl)
            tag(d, 1240, 380, 'BLOQUEADO en mq_send()', RED, bl * (0.75 + 0.25 * math.sin(c.t * 6)), 22, 'm')
    elif k == 5:
        p = c.prog(5, 0.2, 0.6)
        p1, p2, p3 = ease(p / 0.35), ease((p - 0.35) / 0.3), ease((p - 0.65) / 0.35)
        suitcase(d, lerp(qslot(0), 1960, p1), QY + 46, 34, SCOLS[0], 0, 1 - p1 * 0.3)
        for i in range(1, 10): suitcase(d, lerp(qslot(i), qslot(i - 1), p2), QY + 46, 34, SCOLS[i % 7], i)
        suitcase(d, lerp(1240, qslot(9), p3), lerp(295, QY + 46, p3), lerp(50, 34, p3), SCOLS[3], 10)
        if p3 < 0.2: tag(d, 1240, 380, 'BLOQUEADO en mq_send()', RED, 1 - p3 * 5, 22, 'm')
        tag(d, 1240, 380, 'mq_send() continúa ✓', GREEN, ease((p - 0.7) / 0.2), 22, 'm')

# 6 · Clasificación: recepción e hilos
CLAS = ['sem_init(&sem_clasificacion, 0, 0);', 'sem_init(&sem_carga, 0, 0);', 'while (continuar) {',
        '  mq_receive(mq, (char *)&maleta_recibida, sizeof(Maleta), NULL);', '  pthread_create(&th_escaneo, NULL, escanear,   &maleta_recibida);',
        '  pthread_create(&th_clasif,  NULL, clasificar, &maleta_recibida);', '  pthread_create(&th_carga,   NULL, cargar,     &maleta_recibida);',
        '  pthread_join(th_escaneo, NULL);', '  pthread_join(th_clasif,  NULL);', '  pthread_join(th_carga,   NULL);', '}']
@scene(6, 'Clasificación', 'Una maleta, tres hilos', [
    "Pasamos a Clasificación. Al empezar, inicializa dos semáforos sin nombre, los dos valiendo cero.",
    "En cada vuelta del bucle saca una maleta de la cola con {mq_receive|eme cu receive}. Si la cola está vacía, se queda bloqueado hasta que llegue una.",
    "Por cada maleta crea los tres hilos a la vez con {pthread_create|pe zred creit}, y a los tres les pasa un puntero a la misma maleta.",
    "Luego espera a los tres con {pthread_join|pe zred yoin}. Así no recibe la siguiente maleta hasta terminar la actual, y nadie pisa sus datos.",
])
def s_clas(d, c):
    k = c.k
    hl = [{0, 1}, {3}, {4, 5, 6}, {7, 8, 9}][k]
    code_panel(d, 70, 175, 1010, CLAS, hl, 19, c.at(0), 'Clasificacion.c')
    sem_badge(d, 80, 640, 'sem_clasificacion', 0, c.at(0, 0.6), flash=0.5 if k == 0 else 0, w=440, h=64, fs=21)
    sem_badge(d, 560, 640, 'sem_carga', 0, c.at(0, 0.9), flash=0.5 if k == 0 else 0, w=440, h=64, fs=21)
    if k == 0: text(d, (80, 740), 'sem_init(&s, 0, 0):  0 = solo entre hilos  ·  valor inicial 0', F(20, m=True), mix(MUTED, BG, c.at(0, 1.2)), 'lm')
    aq = c.at(0, 0.3)
    text(d, (1120, 192), 'cola', F(20, True), mix(MUTED, BG, aq), 'lm')
    for i in range(8):
        x = 1180 + i * 56
        rr(d, [x, 180, x + 48, 228], 8, fill=mix(PANEL, BG, aq), outline=mix(GREY, BG, aq), w=2)
        if i >= 4: suitcase(d, x + 24, 206, 22, SCOLS[i % 7], a=aq)
    pr = ease(c.prog(1, 0.5, 1.5)) if k >= 1 else 0
    pbox(d, (1300, 320, 1700, 400), 'maleta_recibida', BLUE, c.at(0, 0.5), k == 1, tsize=22)
    if 0 < pr < 1: suitcase(d, lerp(1600, 1500, pr), lerp(206, 360, pr), lerp(22, 30, pr), SCOLS[3])
    if k >= 1 and pr >= 1: suitcase(d, 1660, 360, 26, SCOLS[3], '#3')
    if k >= 2:
        for i, (x, n) in enumerate([(1225, 'escanear()'), (1475, 'clasificar()'), (1725, 'cargar()')]):
            a = c.at(2, 0.8)
            arrow(d, (1500, 400), (x, 516), mix(BLUE, BG, a), 4, 16)
            pbox(d, (x - 115, 520, x + 115, 600), n, BLUE, a, k == 2, tsize=22)
        text(d, (1500, 455), '&maleta_recibida', F(18, m=True), mix(YELLOW, BG, c.at(2, 1.2)), 'mm')
    if k >= 3:
        a = c.at(3, 0.4)
        for x in (1225, 1475, 1725): arrow(d, (x, 600), (1500, 696), mix(GREEN, BG, a), 4, 16)
        pbox(d, (1320, 700, 1680, 770), 'pthread_join × 3', GREEN, a, True, tsize=22)
        text(d, (1500, 810), '→ siguiente maleta', F(22, True), mix(GREEN, BG, c.at(3, 1.4)), 'mm')

# 7 · Semáforos
SEMC = ['void* escanear(void* arg) {', '    ... escaneo (1–3 s) ...', '    sem_post(&sem_clasificacion);', '}',
        'void* clasificar(void* arg) {', '    sem_wait(&sem_clasificacion);', '    ... clasificación (2–4 s) ...',
        '    sem_post(&sem_carga);', '}', 'void* cargar(void* arg) {', '    sem_wait(&sem_carga);', '    ... carga (1–3 s) ...', '}']
LX0, LX1, UMAX = 350, 1230, 7.4
def ux(u): return LX0 + (LX1 - LX0) * u / UMAX
@scene(7, 'Hilos en orden', 'Dos semáforos marcan el turno', [
    "Esta es la parte clave. Los tres hilos arrancan a la vez, pero tienen que trabajar en orden.",
    "El hilo de escaneo empieza directamente: tarda entre uno y tres segundos, y marca la maleta como escaneada.",
    "Mientras tanto, clasificación y carga están bloqueados en {sem_wait|sem güeit}, porque sus semáforos valen cero.",
    "Al terminar, escaneo hace {sem_post|sem post} sobre el semáforo de clasificación. Pasa a valer uno, y el hilo de clasificación se despierta.",
    "Clasificación trabaja entre dos y cuatro segundos, y hace {sem_post|sem post} sobre el semáforo de carga, que despierta al último hilo.",
    "Carga trabaja entre uno y tres segundos más, y la maleta queda en el avión.",
    "¿Por qué dos semáforos y no uno? Con uno solo, clasificación y carga esperarían el mismo semáforo, y podría despertarse cualquiera de los dos.",
    "Con dos semáforos, cada etapa espera exclusivamente a la anterior, y el orden está garantizado.",
    "Son semáforos sin nombre porque los tres hilos viven en el mismo proceso, y comparten su memoria.",
])
def s_sem(d, c):
    k = c.k
    U = [lambda: 0, lambda: lerp(0, 2, c.prog(1, 0.4, 0.8)), lambda: 2.0, lambda: lerp(2, 3, c.prog(3, 0.8, 0.5)),
         lambda: lerp(3, 5.25, c.prog(4, 0.3, 0.6)), lambda: lerp(5.25, 7.2, c.prog(5, 0.3, 0.6))]
    u = U[k]() if k < 6 else 7.2
    lanes = [('Escaneo', 0, 2), ('Clasificación', 2, 5), ('Carga', 5, 7)]
    a0 = c.at(0)
    for i, (n, s, e) in enumerate(lanes):
        y = 200 + i * 145
        rr(d, [90, y, 330, y + 100], 14, fill=mix(PANEL, BG, a0), outline=mix(BLUE, BG, a0 * 0.6), w=2)
        text(d, (210, y + 50), n, F(26, True), mix(TXT, BG, a0), 'mm')
        rr(d, [LX0, y, LX1, y + 100], 10, fill=mix((18, 25, 40), BG, a0))
        wend = min(u, s)
        if s > 0 and wend > 0:
            rr(d, [ux(0), y + 18, ux(wend), y + 82], 8, fill=mix((60, 40, 48), BG, a0), outline=mix(RED, BG, a0 * 0.7), w=2)
            for hx in range(int(ux(0)) + 10, int(ux(wend)) - 6, 22):
                d.line([(hx, y + 80), (hx + 16, y + 20)], fill=mix((95, 55, 65), BG, a0), width=2)
            if ux(wend) - ux(0) > 240:
                pulse = 0.75 + 0.25 * math.sin(c.st * 5) if k == 2 else 1
                text(d, ((ux(0) + ux(wend)) / 2, y + 50), 'bloqueado · sem_wait', F(22, True), mix(RED, BG, pulse), 'mm')
        if u > s:
            re_ = min(u, e)
            rr(d, [ux(s), y + 18, ux(re_), y + 82], 8, fill=BLUE)
            if ux(re_) - ux(s) > 140: text(d, ((ux(s) + ux(re_)) / 2, y + 50), 'trabajando', F(22, True), DARK, 'mm')
        if u >= e: text(d, (ux(e) + 26, y + 50), '✓', F(36, True), GREEN, 'mm')
    if u >= 2: arrow(d, (ux(2), 200 + 82), (ux(2), 345 + 16), YELLOW, 4, 14)
    if u >= 5: arrow(d, (ux(5), 345 + 82), (ux(5), 490 + 16), YELLOW, 4, 14)
    if u >= 2: text(d, (ux(2) + 10, 320), 'sem_post', F(17, True, True), YELLOW, 'lm')
    if u >= 5: text(d, (ux(5) + 10, 465), 'sem_post', F(17, True, True), YELLOW, 'lm')
    if 0 < u < 7.3 and k < 6: d.line([(ux(u), 190), (ux(u), 600)], fill=(200, 210, 230), width=2)
    f1 = clamp(1 - abs(u - 2.1) / 0.3); f2 = clamp(1 - abs(u - 5.1) / 0.3)
    sem_badge(d, 1280, 190, 'sem_clasificacion', 1 if 2 <= u < 2.25 else 0, c.at(0, 0.4), f1, w=560, h=68, fs=22)
    sem_badge(d, 1280, 275, 'sem_carga', 1 if 5 <= u < 5.25 else 0, c.at(0, 0.6), f2, w=560, h=68, fs=22)
    hl = [set(), {1, 2}, {5, 10}, {2, 5}, {6, 7}, {10, 11}, set(), set(), set()][k]
    code_panel(d, 1280, 370, 560, SEMC, hl, 17, c.at(0, 0.8), None, BLUE)
    if k >= 6:
        a = c.at(6, 0.2)
        rr(d, [90, 640, 880, 875], 16, fill=mix((40, 22, 28), BG, a), outline=mix(RED, BG, a), w=3)
        text(d, (115, 668), 'Un solo semáforo', F(24, True), mix(RED, BG, a), 'lm')
        sem_badge(d, 380, 700, 'sem', 0, a, w=170, h=56)
        pbox(d, (115, 790, 335, 850), 'clasificar', BLUE, a, tsize=20)
        pbox(d, (630, 790, 850, 850), 'cargar', BLUE, a, tsize=20)
        arrow(d, (225, 790), (400, 760), mix(BLUE, BG, a), 3, 14); arrow(d, (740, 790), (530, 760), mix(BLUE, BG, a), 3, 14)
        text(d, (690, 730), '¿quién primero?', F(22, True), mix(RED, BG, a), 'mm')
    if k >= 7:
        a = c.at(7, 0.2)
        rr(d, [920, 640, 1840, 875], 16, fill=mix((18, 40, 30), BG, a), outline=mix(GREEN, BG, a), w=3)
        text(d, (945, 668), 'Dos semáforos: cada etapa espera a la anterior ✓', F(24, True), mix(GREEN, BG, a), 'lm')
        for j, (n, s) in enumerate([('escanear', None), ('clasificar', 'sem_clasificacion'), ('cargar', 'sem_carga')]):
            x = 1010 + j * 300
            pbox(d, (x - 85, 780, x + 85, 840), n, BLUE, a, tsize=20)
            if j < 2:
                arrow(d, (x + 88, 810), (x + 212, 810), mix(YELLOW, BG, a), 4, 14)
                text(d, (x + 150, 745), ['sem_clasificacion', 'sem_carga'][j], F(15, m=True), mix(YELLOW, BG, a), 'mm')
    if k == 8:
        a = c.at(8, 0.2)
        rr(d, [90, 640, 1840, 875], 16, fill=mix(PANEL, BG, a), outline=mix(BLUE, BG, a), w=3)
        text(d, (130, 700), 'sem_init(&sem_clasificacion, 0, 0);', F(30, True, True), mix(BLUE, BG, a), 'lm')
        text(d, (130, 770), '2º argumento 0 → compartido solo entre los hilos de este proceso (sin nombre)', F(24), mix(TXT, BG, c.at(8, 0.8)), 'lm')
        text(d, (130, 820), '3º argumento 0 → valor inicial: el primer sem_wait se bloquea', F(24), mix(TXT, BG, c.at(8, 1.6)), 'lm')

# 8 · Señal + memoria compartida
CARGAR = ['sem_wait(sem_shm);', '*maleta_embarcada_shm = m->id;', 'sem_post(sem_shm);', 'kill(pid_facturacion, SIGUSR1);']
CONF = ['sem_wait(sem_shm);', 'int id_embarcada = *maleta_embarcada_shm;', 'sem_post(sem_shm);', 'printf("... maleta #%d ... cargada ...", id);']
@scene(8, 'Clasificación → Facturación', 'Una señal avisa, la memoria compartida informa', [
    "Ahora, la comunicación en sentido contrario: de Clasificación hacia Facturación. Se hace en tres pasos.",
    "Paso uno: el hilo de carga escribe el número de la maleta en la memoria compartida. Antes hace {sem_wait|sem güeit} sobre el semáforo con nombre, y después {sem_post|sem post}.",
    "Paso dos: envía la señal {SIGUSR1|sig, u, ese, erre, uno} a Facturación con {kill|kil}, usando el {PID|pid} que heredó del padre.",
    "Paso tres: en Facturación salta el manejador {confirmarDatos|confirmar datos}, que lee el número de la memoria compartida, e informa al pasajero.",
    "Hacen falta las dos cosas, porque una señal solo avisa de que algo ha pasado: no lleva datos. El número viaja por la memoria compartida.",
    "Y aquí el semáforo tiene nombre porque lo usan dos procesos distintos, y tiene que existir en el sistema para los dos.",
])
def s_sig(d, c):
    k = c.k; a0 = c.at(0)
    pbox(d, (90, 280, 560, 470), 'Clasificación', BLUE, a0, k == 1, sub='hilo de carga\ncarga la maleta #3')
    pbox(d, (1360, 280, 1830, 470), 'Facturación', ORANGE, a0, k == 3, sub='manejador\nconfirmarDatos()')
    p1 = c.prog(1, 0.5, 1.0)
    val = 3 if (k > 1 or (k == 1 and p1 > 0.5)) else 2
    taken = k == 1 and 0.2 < p1 < 0.8 or (k == 3 and 0.2 < c.prog(3, 0.5, 1.0) < 0.6)
    pbox(d, (760, 300, 1160, 440), 'Memoria compartida', ORANGE, a0, k in (1, 3, 4), top=True, tsize=24)
    rr(d, [880, 360, 1040, 425], 10, fill=mix(DARK, BG, a0), outline=mix(YELLOW, BG, a0), w=2)
    text(d, (960, 393), f'id = {val}', F(28, True, True), mix(YELLOW, BG, a0), 'mm')
    sem_badge(d, 810, 455, 'sem_shm', 0 if taken else 1, a0, flash=0.6 if (taken or k == 5) else 0, col=ORANGE, w=300, h=54)
    for i, (x, y) in enumerate([(650, 400), (1320, 212), (1260, 400)]):
        aa = c.at(0, 0.5 + 0.3 * i)
        d.ellipse([x - 22, y - 22, x + 22, y + 22], fill=mix(ORANGE, BG, aa))
        text(d, (x, y), str(i + 1), F(24, True), mix(DARK, BG, aa), 'mm')
    if k >= 1: arrow(d, (562, 375), (756, 375), ORANGE, 5, 18, ease(c.prog(1, 0.3, 2.0) * 1.5))
    if k >= 2:
        p = c.prog(2, 0.3, 1.5)
        poly(d, zigzag((560, 250), (1358, 250), 14, 14), YELLOW, 5, ease(p))
        text(d, (960, 175 + 30), '', F(10), YELLOW)
        text(d, (580, 205), 'SIGUSR1 · kill(pid_facturacion, SIGUSR1)', F(21, True, True), mix(YELLOW, BG, c.at(2, 0.5)), 'lm')
    if k >= 3:
        arrow(d, (1162, 375), (1356, 375), ORANGE, 5, 18, ease(c.prog(3, 0.4, 2.0) * 1.6))
        aa = c.at(3, 1.6)
        rr(d, [1300, 490, 1840, 545], 12, fill=mix((40, 30, 10), BG, aa), outline=mix(YELLOW, BG, aa), w=2)
        text(d, (1570, 517), '«La maleta #3 ha sido cargada en el avión»', F(20, True), mix(YELLOW, BG, aa), 'mm')
    hl1 = {0: set(), 1: {0, 1, 2}, 2: {3}}.get(k, set())
    hl2 = {3: {0, 1, 2, 3}}.get(k, set())
    if k == 5: hl1, hl2 = {0, 2}, {0, 2}
    code_panel(d, 90, 590, 840, CARGAR, hl1, 21, c.at(0, 0.4), 'Clasificacion.c · cargar()')
    code_panel(d, 990, 590, 850, CONF, hl2, 21, c.at(0, 0.6), 'Facturacion.c · confirmarDatos()')
    if k == 4:
        tag(d, 90, 515, 'señal = solo el aviso, sin datos', YELLOW, c.at(4, 0.3), 22)
        tag(d, 520, 515, 'memoria compartida = el id', ORANGE, c.at(4, 1.5), 22)
    if k == 5:
        tag(d, 880, 520, 'sem_open("/sem_shm_equipajes") · visible para los 2 procesos', ORANGE, c.at(5, 0.4), 20, 'm')

# 9 · SA_RESTART
@scene(9, 'Un detalle importante', 'SIGUSR1 se instala con SA_RESTART', [
    "Un detalle importante: el manejador de {SIGUSR1|sig, u, ese, erre, uno} se instala con la opción {SA_RESTART|ese a restart}.",
    "Si la confirmación llega mientras Facturación está bloqueada en {mq_send|eme cu send}, al acabar el manejador la llamada se reanuda sola.",
    "Sin esa opción, {mq_send|eme cu send} devolvería el error {EINTR|e, int}, y el código lo interpretaría como una orden de terminar.",
    "En cambio, {sleep|slip} nunca se reanuda: si la señal llega durante la espera, la siguiente maleta se factura un poco antes.",
])
def s_restart(d, c):
    k = c.k
    code_panel(d, 90, 170, 900, ['sa_usr1.sa_handler = confirmarDatos;', 'sa_usr1.sa_flags   = SA_RESTART;'], {1}, 24, c.at(0))
    rows = [(1, 345, 'Con SA_RESTART (nuestro código)', 'mq_send()', 'mq_send() se reanuda ✓  → sigue facturando', GREEN),
            (2, 525, 'Sin SA_RESTART', 'mq_send()', 'mq_send = -1, errno = EINTR → break → Facturación termina ✗', RED),
            (3, 705, 'sleep() con o sin SA_RESTART', 'sleep(6)', 'sleep() vuelve antes → la siguiente maleta llega antes', YELLOW)]
    for ks, y, lab, call, res, col in rows:
        if k < ks: continue
        p = c.prog(ks, 0.3, 1.0)
        text(d, (90, y), lab, F(26, True), col, 'lm')
        ty = y + 30
        b1 = ease(p / 0.35)
        rr(d, [90, ty, lerp(90, 700, b1), ty + 70], 10, fill=(60, 68, 88))
        if b1 > 0.6: text(d, (395, ty + 35), f'bloqueado en {call}', F(22, True), TXT, 'mm')
        if p > 0.35:
            poly(d, zigzag((700, ty - 30), (700, ty + 70), 6, 10), YELLOW, 4, ease((p - 0.35) / 0.1), 12)
            text(d, (720, ty - 18), 'SIGUSR1', F(18, True, True), YELLOW, 'lm')
        b2 = ease((p - 0.45) / 0.15)
        if b2 > 0:
            rr(d, [706, ty, lerp(706, 960, b2), ty + 70], 10, fill=ORANGE)
            if b2 > 0.8: text(d, (833, ty + 35), 'confirmarDatos()', F(19, True, True), DARK, 'mm')
        b3 = ease((p - 0.62) / 0.3)
        if b3 > 0:
            rr(d, [966, ty, lerp(966, 1840, b3), ty + 70], 10, fill=mix(col, BG, 0.25), outline=col, w=3)
            if b3 > 0.7: text(d, (990, ty + 35), res, F(22, True), col, 'lm')

# 10 · Ctrl+C
HANDLER = ['volatile sig_atomic_t continuar = 1;', '', 'void manejador_sigint(int sig) {', '    continuar = 0;', '}', '',
           'sa_int.sa_handler = manejador_sigint;', 'sa_int.sa_flags = 0;     // sin SA_RESTART', 'sigaction(SIGINT, &sa_int, NULL);']
@scene(10, 'Cierre con Ctrl+C', 'Nada se queda abierto en el sistema', [
    "Para terminar el programa se pulsa {Ctrl+C|control ce}. La señal {SIGINT|sig int} llega a los tres procesos a la vez, porque están en el mismo grupo del terminal.",
    "Los tres heredaron el mismo manejador, que solo pone la variable continuar a cero. Es de un tipo atómico, seguro para modificar dentro de un manejador.",
    "{SIGINT|sig int} se instala sin {SA_RESTART|ese a restart} a propósito: así, las llamadas bloqueadas, como {sleep|slip}, {mq_send|eme cu send} o {mq_receive|eme cu receive}, se interrumpen, y los bucles terminan.",
    "Si Clasificación estaba en mitad de una maleta, la termina: {pthread_join|pe zred yoin} no se interrumpe, y el bucle comprueba continuar antes de recibir la siguiente.",
    "Cada hijo cierra lo suyo: el semáforo, la proyección de memoria, el descriptor y la cola.",
    "Y el padre, cuando los dos hijos han terminado, borra los tres recursos del sistema. Si listamos {/dev/mqueue|de, e, uve, eme cu} y {/dev/shm|de, e, uve, ese hache eme}, no queda nada.",
])
def s_ctrlc(d, c):
    k = c.k; a0 = c.at(0)
    rr(d, [110, 330, 370, 430], 18, fill=mix(PANEL2, BG, a0), outline=mix(TXT, BG, a0), w=3)
    text(d, (240, 380), 'Ctrl + C', F(40, True), mix(TXT, BG, a0), 'mm')
    procs = [('Padre', 'wait()', PURPLE), ('Facturación', 'sleep() / mq_send()', ORANGE), ('Clasificación', 'mq_receive()', BLUE)]
    for i, (n, call, col) in enumerate(procs):
        y = 185 + i * 140
        a = c.at(0, 0.6 + 0.2 * i)
        arrow(d, (372, 380), (636, y + 55), mix(RED, BG, a), 4, 16, ease(c.prog(0, 0.6, 2.0) * 1.3))
        rr(d, [640, y, 1140, y + 110], 16, fill=mix(PANEL, BG, a), outline=mix(col, BG, a), w=3)
        text(d, (665, y + 32), n, F(26, True), mix(TXT, BG, a), 'lm')
        flip = c.at(1, 1.0 + 0.3 * i) if k >= 1 else 0
        v = '0' if flip > 0.5 else '1'
        text(d, (1120, y + 32), f'continuar = {v}', F(20, True, True), mix(RED if v == '0' else GREEN, BG, a), 'rm')
        ex = c.at(2, 1.5 + 0.5 * i) if k >= 2 else 0
        if ex < 0.5: text(d, (665, y + 78), f'bloqueado en {call}', F(21), mix(MUTED, BG, a), 'lm')
        else: text(d, (665, y + 78), '→ EINTR · sale del bucle ✓', F(21, True), mix(GREEN, BG, ex), 'lm')
    text(d, (505, 300), 'SIGINT', F(22, True, True), mix(RED, BG, c.at(0, 1.5)), 'mm')
    hl = {0: set(), 1: {0, 2, 3, 4}, 2: {7, 8}}.get(k, set())
    code_panel(d, 1200, 185, 640, HANDLER, hl, 20, c.at(0, 0.8), 'main.c')
    by = 640
    if k == 3:
        a = c.at(3, 0.2)
        rr(d, [90, by, 1840, 870], 16, fill=mix(PANEL, BG, a), outline=mix(BLUE, BG, a), w=3)
        text(d, (130, by + 50), 'Clasificación termina la maleta en curso', F(28, True), mix(BLUE, BG, a), 'lm')
        text(d, (130, by + 110), '• pthread_join() no se interrumpe → los 3 hilos acaban la maleta actual', F(24), mix(TXT, BG, c.at(3, 0.8)), 'lm')
        text(d, (130, by + 160), '• después, while (continuar) es falso → no recibe más maletas', F(24), mix(TXT, BG, c.at(3, 1.6)), 'lm')
    if k == 4:
        for j, (n, items, col) in enumerate([('Facturación', 'sem_close · munmap · close · mq_close', ORANGE),
                                              ('Clasificación', 'sem_destroy ×2 · sem_close · munmap · close · mq_close', BLUE)]):
            a = c.at(4, 0.2 + 0.6 * j); y = by + j * 115
            rr(d, [90, y, 1840, y + 100], 16, fill=mix(PANEL, BG, a), outline=mix(col, BG, a), w=3)
            text(d, (130, y + 50), n, F(28, True), mix(col, BG, a), 'lm')
            text(d, (470, y + 50), items, F(24, m=True), mix(TXT, BG, a), 'lm')
    if k == 5:
        a = c.at(5, 0.2)
        rr(d, [90, by, 820, 870], 16, fill=mix(PANEL, BG, a), outline=mix(PURPLE, BG, a), w=3)
        text(d, (130, by + 45), 'Padre (tras los wait)', F(26, True), mix(PURPLE, BG, a), 'lm')
        for j, s in enumerate(['sem_unlink(SEM_NAME);', 'shm_unlink(SHM_NAME);', 'mq_unlink(QUEUE_NAME);']):
            text(d, (130, by + 100 + j * 40), s, F(22, m=True), mix(TXT, BG, c.at(5, 0.5 + 0.3 * j)), 'lm')
        a2 = c.at(5, 1.5)
        rr(d, [860, by, 1840, 870], 16, fill=mix((5, 8, 14), BG, a2), outline=mix(GREY, BG, a2), w=2)
        cmd = '$ ls /dev/mqueue /dev/shm | grep equipajes'
        n = int(len(cmd) * c.prog(5, 1.8, 3.0))
        text(d, (890, by + 50), cmd[:n], F(22, m=True), mix(GREEN, BG, a2), 'lm')
        if n >= len(cmd): text(d, (890, by + 100), '(sin resultados)', F(22, m=True), mix(MUTED, BG, c.at(5, c.durs[5] - 2.8)), 'lm')

# 11 · Ejecución real
def load_demo():
    rows = []
    for l in open(DEMO, encoding='utf-8'):
        ts, _, s = l.rstrip('\n').partition('\t'); rows.append([float(ts), s])
    t0 = rows[0][0]
    for r in rows: r[0] -= t0
    for i, r in enumerate(rows):
        if 'Finalizando' in r[1]:
            rows.insert(i, [r[0] - 0.05, '^C']); break
    return rows
DEMOROWS = load_demo()
def line_col(s):
    if s.startswith('^C'): return RED
    if 'Confirmación' in s: return YELLOW
    if s.startswith('[Proceso Padre]'): return PURPLE
    if s.startswith('[Proceso Facturación]'): return ORANGE
    if s.startswith('[Proceso Clasificación]'): return (147, 197, 253)
    if s.startswith('[Hilo Escaneo]'): return TEAL
    if s.startswith('[Hilo Clasificación]'): return BLUE
    if s.startswith('[Hilo Carga]'): return GREEN
    return TXT
@scene(11, 'Demostración', 'Una ejecución real del programa', [
    "Veamos ahora una ejecución real del programa, grabada en el terminal.",
    "Fíjate en que cada maleta pasa siempre por escaneo, clasificación y carga, en ese orden.",
    "Mientras tanto, Facturación sigue facturando maletas nuevas: la cola hace de intermediaria entre los dos procesos.",
    "Y cuando el hilo de carga termina, Facturación recibe la confirmación: la maleta ha sido cargada en el avión.",
    "Al pulsar {Ctrl+C|control ce}, los tres procesos escriben su mensaje de fin, y el padre destruye los recursos.",
    "Un detalle: la maleta tres se cargó cuando Facturación ya había terminado, así que su confirmación se pierde. Y las maletas que quedaban en la cola, tampoco se procesan.",
])
def s_demo(d, c):
    k = c.k
    span = DEMOROWS[-1][0] + 0.5
    window = c.starts[5] - 1.0
    rt = clamp(c.st / window) * span
    speed = span / window
    rr(d, [80, 165, 1840, 875], 16, fill=(5, 8, 14), outline=GREY, w=2)
    for i, cc in enumerate([RED, YELLOW, GREEN]):
        d.ellipse([100 + i * 24, 183, 114 + i * 24, 197], fill=cc)
    text(d, (190, 180), '$ ./aeropuerto', F(20, m=True), MUTED)
    shown = [r for r in DEMOROWS if r[0] <= rt]
    f = F(19, m=True); lh = 27; maxl = 23
    vis = shown[-maxl:]
    for i, (ts, s) in enumerate(vis):
        y = 222 + i * lh
        mark = k == 5 and ('Facturación] Finalizando' in s or 'Maleta #3 cargada' in s)
        if mark: rr(d, [92, y - 3, 1828, y + lh - 3], 6, fill=(70, 55, 10), outline=YELLOW, w=2)
        if s.strip(): text(d, (100, y), s[:150], f, line_col(s))
    if k == 5:
        tag(d, 1400, 112, 'confirmación de la #3 perdida · #4–#8 sin procesar', YELLOW, c.at(5, 0.4), 20, 'm')

# 12 · Limitaciones
LIM = [('Maletas en la cola al pulsar Ctrl+C', 'No se procesan, y la última confirmación puede perderse.', 'Vaciar la cola antes de cerrar.', None),
       ('printf y sem_wait en confirmarDatos', 'No son async-signal-safe: no deberían usarse en un manejador.', 'El manejador solo activa un flag; el bucle hace el trabajo.', None),
       ('sem_wait puede devolver EINTR', 'Una señal podría saltarse el orden en el último instante.', None, 'while (sem_wait(&s) == -1 && errno == EINTR);'),
       ('rand() en varios hilos', 'rand() no es seguro entre hilos.', 'Usar rand_r() con una semilla por hilo.', None)]
@scene(12, 'Limitaciones', 'Qué se podría mejorar', [
    "Para terminar, cuatro limitaciones del programa que conviene conocer, y cómo se podrían mejorar.",
    "Primera: si se pulsa {Ctrl+C|control ce} con maletas en la cola, esas maletas no se procesan. Se podría vaciar la cola antes de cerrar.",
    "Segunda: el manejador {confirmarDatos|confirmar datos} usa {printf|print efe} y {sem_wait|sem güeit}, que no son seguras dentro de una señal. Lo correcto sería activar una variable, y hacer el trabajo en el bucle.",
    "Tercera: {sem_wait|sem güeit} puede devolver {EINTR|e, int} si llega una señal. Para que el orden sea robusto, habría que reintentarlo en un bucle.",
    "Y cuarta: {rand|rand} no es seguro entre hilos. La alternativa es {rand_r|rand erre}, con una semilla propia para cada hilo.",
])
def s_lim(d, c):
    for i, (t, prob, mej, code) in enumerate(LIM):
        a = c.at(i + 1, 0.1) if i + 1 < len(c.starts) else 0
        if a <= 0: continue
        x = 90 + (i % 2) * 885; y = 175 + (i // 2) * 345
        foc = c.k == i + 1
        rr(d, [x, y, x + 860, y + 325], 18, fill=mix(PANEL2 if foc else PANEL, BG, a), outline=mix(YELLOW if foc else GREY, BG, a), w=3)
        d.ellipse([x + 24, y + 24, x + 70, y + 70], fill=mix(ORANGE, BG, a))
        text(d, (x + 47, y + 47), str(i + 1), F(26, True), mix(DARK, BG, a), 'mm')
        text(d, (x + 90, y + 47), t, F(27, True), mix(TXT, BG, a), 'lm')
        for j, l in enumerate(wrap(d, prob, F(23), 790)):
            text(d, (x + 30, y + 110 + j * 34), l, F(23), mix(MUTED, BG, a), 'lm')
        text(d, (x + 30, y + 200), 'Mejora:', F(23, True), mix(GREEN, BG, a), 'lm')
        if mej:
            for j, l in enumerate(wrap(d, mej, F(23), 680)):
                text(d, (x + 140, y + 200 + j * 34), l, F(23), mix(TXT, BG, a), 'lm')
        if code: text(d, (x + 30, y + 255), code, F(21, True, True), mix(BLUE, BG, a), 'lm')

# 13 · Resumen
@scene(13, 'Resumen', 'Lo que hay que recordar', [
    "En resumen: entre hilos del mismo proceso bastan semáforos sin nombre.",
    "Entre procesos hacen falta recursos con nombre: la cola de mensajes, la memoria compartida y el semáforo, junto con las señales.",
    "Las señales interrumpen las llamadas bloqueantes, así que hay que tratar {EINTR|e, int}. Y todo lo que se crea, se libera al terminar.",
    "Gracias por ver el vídeo.",
])
def s_fin(d, c):
    items = [('Entre hilos', 'semáforos sin nombre (sem_init)', BLUE),
             ('Entre procesos', 'cola, memoria compartida y semáforo con nombre + señales', ORANGE),
             ('Señales', 'interrumpen llamadas bloqueantes → tratar EINTR · liberar todo', RED)]
    for i, (t, s, col) in enumerate(items):
        a = c.at(i, 0.1); y = 210 + i * 150
        if c.k == 3: a *= 0.35
        rr(d, [160, y, 1760, y + 120], 18, fill=mix(PANEL, BG, a), outline=mix(col, BG, a), w=3)
        d.rectangle([160, y + 20, 168, y + 100], fill=mix(col, BG, a))
        text(d, (200, y + 60), t, F(32, True), mix(col, BG, a), 'lm')
        text(d, (520, y + 60), s, F(27), mix(TXT, BG, a), 'lm')
    if c.k == 3:
        a = c.at(3, 0.2)
        text(d, (W / 2, 450), '¡Gracias!', F(110, True), mix(TXT, BG, a), 'mm')
        text(d, (W / 2, 560), 'Control de equipajes · Sistemas Operativos · Modelo A', F(30), mix(MUTED, BG, a), 'mm')

# ---------------------------------------------------------------- audio
def wav_for(say):
    h = hashlib.md5(say.encode()).hexdigest()[:12]
    p = f'{AUD}/{h}.wav'
    if not os.path.exists(p):
        subprocess.run([PIPER, '-m', MODEL, '-f', p, '--length_scale', '1.05'], input=say.encode(), check=True,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    with wave.open(p) as w: return p, w.getnframes() / w.getframerate()

def plan():
    for sc in SCENES:
        durs, wavs, disp = [], [], []
        for i, s in enumerate(sc['segs']):
            ds, say = parse(s)
            p, L = wav_for(say)
            dur = (PRE if i == 0 else 0) + L + GAP + (TAIL if i == len(sc['segs']) - 1 else 0)
            durs.append(dur); wavs.append(p); disp.append(ds)
        starts = [sum(durs[:i]) for i in range(len(durs))]
        sc.update(durs=durs, wavs=wavs, disp=disp, starts=starts, total=sum(durs))

def frame(sc, t, gt=None, total=None):
    k = 0
    while k + 1 < len(sc['starts']) and t >= sc['starts'][k + 1]: k += 1
    c = Ctx(k, t - sc['starts'][k], sc['starts'], sc['durs'])
    img = Image.new('RGB', (W, H), BG); d = ImageDraw.Draw(img)
    if sc['num'] > 0: header(d, sc['num'], sc['chap'], sc['title'], clamp(t / 0.5))
    sc['draw'](d, c)
    subtitle(d, sc['disp'][k])
    if gt is not None:
        d.rectangle([0, H - 6, int(W * gt / total), H], fill=ORANGE)
    a = min(clamp(t / 0.35), clamp((sc['total'] - t) / 0.3))
    if a < 1: img = Image.blend(Image.new('RGB', (W, H), BG), img, a)
    return img

def render_scene(idx):
    plan()
    sc = SCENES[idx]; total = sum(s['total'] for s in SCENES); off = sum(s['total'] for s in SCENES[:idx])
    out = f'{OUT}/scene{idx:02d}.mp4'
    n = int(round(sc['total'] * FPS))
    p = subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(FPS),
                          '-i', '-', '-c:v', 'libx264', '-preset', 'medium', '-crf', '20', '-pix_fmt', 'yuv420p', out], stdin=subprocess.PIPE)
    for f in range(n):
        t = f / FPS
        p.stdin.write(frame(sc, t, off + t, total).tobytes())
    p.stdin.close(); p.wait()
    return out, n

def build_audio():
    total = sum(s['total'] for s in SCENES)
    buf = bytearray(int(round(total * FPS)) * SR // FPS * 2 + SR * 4)
    off = 0.0
    for sc in SCENES:
        for i, (p, st) in enumerate(zip(sc['wavs'], sc['starts'])):
            with wave.open(p) as w: data = w.readframes(w.getnframes())
            pos = int((off + st + (PRE if i == 0 else 0)) * SR) * 2
            buf[pos:pos + len(data)] = data
        off += round(sc['total'] * FPS) / FPS
    with wave.open(BASE + '/narracion.wav', 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes(bytes(buf))

if __name__ == '__main__':
    plan()
    if len(sys.argv) > 1 and sys.argv[1] == 'preview':
        os.makedirs(BASE + '/prev', exist_ok=True)
        sel = [int(x) for x in sys.argv[2].split(',')] if len(sys.argv) > 2 else range(len(SCENES))
        for i in sel:
            sc = SCENES[i]
            for k, (st, du) in enumerate(zip(sc['starts'], sc['durs'])):
                frame(sc, st + du * 0.8).save(f'{BASE}/prev/s{i:02d}_{k}.png')
        print('ok'); sys.exit()
    tot = sum(s['total'] for s in SCENES)
    print(f'escenas: {len(SCENES)}  duración: {tot/60:.1f} min', flush=True)
    with Pool(4) as pool:
        res = pool.map(render_scene, range(len(SCENES)))
    build_audio()
    with open(BASE + '/list.txt', 'w') as f:
        for o, _ in res: f.write(f"file '{o}'\n")
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'concat', '-safe', '0', '-i', BASE + '/list.txt', '-i', BASE + '/narracion.wav',
                    '-c:v', 'copy', '-c:a', 'aac', '-b:a', '128k', '-ar', '44100', '-shortest', '-movflags', '+faststart', BASE + '/video_equipajes.mp4'], check=True)
    print('hecho', flush=True)
