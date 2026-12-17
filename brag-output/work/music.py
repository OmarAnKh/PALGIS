"""20 s soundtrack: 120 BPM, A minor (Am-F-C-G), effects on the same grid and in key."""
import numpy as np, wave

SR = 48000; DUR = 24.0; BPM = 120; BEAT = 60 / BPM; S16 = BEAT / 4
N = int(SR * DUR)
L = np.zeros(N); R = np.zeros(N)
rng = np.random.default_rng(7)
mid = lambda m: 440 * 2 ** ((m - 69) / 12)

def add(sig, t, gain=1.0, pan=0.0):
    i = int(round(t * SR))
    if i >= N: return
    sig = sig[:N - i] * gain
    L[i:i + len(sig)] += sig * np.cos((pan + 1) * np.pi / 4)
    R[i:i + len(sig)] += sig * np.sin((pan + 1) * np.pi / 4)

def env(n, a=0.005, d=0.3, s=0.0, rel=None):
    t = np.arange(n) / SR
    e = np.minimum(1, t / max(a, 1e-4)) * (s + (1 - s) * np.exp(-t / d))
    if rel: e *= np.clip((n / SR - t) / rel, 0, 1)
    return e

def lp(x, cutoff):
    # one-pole low pass (cutoff may be an array)
    a = np.exp(-2 * np.pi * np.asarray(cutoff) / SR) * np.ones(len(x))
    y = np.zeros_like(x); p = 0.0
    for i in range(len(x)):
        p = (1 - a[i]) * x[i] + a[i] * p; y[i] = p
    return y

def saw(f, n):
    t = np.arange(n) / SR; out = np.zeros(n)
    for k in range(1, 16):
        if f * k > 12000: break
        out += np.sin(2 * np.pi * f * k * t) / k
    return out * 0.6

def tri(f, n, ph=0):
    t = np.arange(n) / SR
    return 2 / np.pi * np.arcsin(np.sin(2 * np.pi * f * t + ph))

chords = [[57, 60, 64], [53, 57, 60], [48, 52, 55, 60], [55, 59, 62]]   # Am F C G
roots = [45, 41, 36, 43]
bar_chord = lambda b: b % 4

# ---- pad (whole piece, swells in, warm)
for b in range(12):
    t0 = b * 2.0; n = int(SR * 2.25)
    sig = np.zeros(n)
    for m in chords[bar_chord(b)]:
        for det in (-0.07, 0.07):
            sig += saw(mid(m + 12) * (1 + det / 100), n)
    tt = np.arange(n) / SR
    sig = lp(sig, 900 + 700 * (b >= 1) + 300 * np.sin(np.pi * tt / 2.25))
    e = np.minimum(1, tt / 0.25) * np.clip((2.25 - tt) / 0.3, 0, 1)
    g = 0.045 if b == 0 else 0.06
    if b >= 11: g = 0.07
    add(sig * e, t0, g, -0.3); add(sig * e, t0 + 0.011, g, 0.3)

# ---- arp pluck (16ths) from start, brighter after reveal
arp_order = [0, 1, 2, 1, 2, 3, 2, 1]
for i in range(int(21.0 / S16)):
    t = i * S16; b = int(t // 2)
    ch = chords[bar_chord(b)]
    m = ch[arp_order[i % 8] % len(ch)] + 12
    n = int(SR * 0.22)
    s = (tri(mid(m), n) + 0.35 * tri(mid(m) * 2, n)) * env(n, 0.002, 0.07)
    g = 0.05 if t < 3.0 else 0.075
    if 2.0 <= t < 3.0: g = 0.05 + 0.03 * (t - 2.0)
    add(s, t, g, 0.35 if i % 2 else -0.35)

# ---- bass (from reveal): root on 8ths with octave bounce
for i in range(int(3.0 / (BEAT / 2)), int(21.0 / (BEAT / 2))):
    t = i * BEAT / 2; b = int(t // 2)
    f = mid(roots[bar_chord(b)] + (12 if i % 4 == 3 else 0))
    n = int(SR * 0.24)
    s = np.tanh(1.6 * (np.sin(2 * np.pi * f * np.arange(n) / SR) + 0.3 * tri(f * 2, n))) * env(n, 0.004, 0.16)
    add(s, t, 0.17)

# ---- drums
def kick(g=1.0):
    n = int(SR * 0.45); tt = np.arange(n) / SR
    f = 48 + 110 * np.exp(-tt / 0.035)
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-tt / 0.17) * g
def hat(n=int(SR * 0.06)):
    x = rng.standard_normal(n); x = lp(x - lp(x, 7000), 12000)
    return x * env(n, 0.001, 0.018)
def clap():
    n = int(SR * 0.22); x = rng.standard_normal(n); x = lp(x, 3500) - lp(x, 900)
    e = np.zeros(n); tt = np.arange(n) / SR
    for o in (0, 0.011, 0.022): e += (tt >= o) * np.exp(-np.maximum(tt - o, 0) / 0.05)
    return x * e * 0.5

for i in range(int(3.0 / BEAT), int(21.0 / BEAT)):
    t = i * BEAT
    add(kick(), t, 0.42)
    if i % 2 == 1: add(clap(), t, 0.22, 0.1)
    add(hat(), t + BEAT / 2, 0.085, 0.25)
    if 6.0 <= t < 21.0: add(hat(), t + BEAT * 0.75, 0.05, -0.25)
# outro: half-time kick, then let it ring
for t in (21.0, 22.0, 23.0): add(kick(), t, 0.32)

# ---- intro riser into the reveal (filtered noise + rising tone), ends exactly on 3.0
n = int(SR * 1.0); tt = np.arange(n) / SR
x = rng.standard_normal(n); x = lp(x, 400 + 5000 * (tt / 1.0) ** 2)
add(x * (tt / 1.0) ** 2, 2.0, 0.07)
# ---- impact on reveal (sub drop + chord stab in A minor)
n = int(SR * 1.4); tt = np.arange(n) / SR
add(np.sin(2 * np.pi * (55 + 40 * np.exp(-tt / 0.08)) * tt) * np.exp(-tt / 0.5), 3.0, 0.35)
stab = sum(saw(mid(m + 12), n) for m in [57, 60, 64, 69])
add(lp(stab, 2500) * env(n, 0.003, 0.35), 3.0, 0.05)

# ---- soft whooshes into each scene cut + tonal "tock" on the cut (in key)
for cut, note in ((6.0, 69), (11.0, 72), (14.0, 76), (17.0, 79), (21.0, 69)):
    n = int(SR * 0.5); tt = np.arange(n) / SR
    x = rng.standard_normal(n); x = lp(x, 600 + 3500 * (tt / 0.5) ** 2) - lp(x, 300)
    add(x * (tt / 0.5) ** 3, cut - 0.5, 0.05, 0.0)
    m = int(SR * 0.5)
    add((np.sin(2 * np.pi * mid(note) * np.arange(m) / SR) + 0.3 * np.sin(2 * np.pi * mid(note + 12) * np.arange(m) / SR)) * env(m, 0.002, 0.12), cut, 0.06)

# ---- typing ticks (6.5 - 7.6), 16th grid, quiet
for i in range(int(6.5 / S16), int(7.625 / S16)):
    n = int(SR * 0.03); x = rng.standard_normal(n); x = x - lp(x, 4000)
    add(x * env(n, 0.0005, 0.006), i * S16, 0.05, rng.uniform(-.3, .3))
# ---- send blip + pins: pentatonic marimba on 16ths (7.625 - 8.25)
pent = [69, 72, 74, 76, 79, 81]
for k, i in enumerate(range(int(7.625 / S16), int(8.25 / S16) + 1)):
    m = pent[k % len(pent)] + 12; n = int(SR * 0.25)
    s = np.sin(2 * np.pi * mid(m) * np.arange(n) / SR) * env(n, 0.001, 0.06)
    add(s, i * S16, 0.05, (-0.4, 0.4)[k % 2])
# ---- route draw: rising arpeggio (11.75 - 12.5) in C major-ish over Am bar
for k, i in enumerate(range(int(11.75 / S16), int(12.5 / S16) + 1)):
    m = [64, 67, 69, 72, 76, 79, 81][k % 7] + 12; n = int(SR * 0.25)
    s = (np.sin(2 * np.pi * mid(m) * np.arange(n) / SR) + .2 * tri(mid(m) * 2, n)) * env(n, 0.001, 0.07)
    add(s, i * S16, 0.045, (-0.3, 0.3)[k % 2])
# ---- tiles in rules scene: three soft plucks on 8ths (14.5, 14.75, 15.0)
for k, t in enumerate((14.5, 14.75, 15.0)):
    m = [69, 72, 76][k] + 12; n = int(SR * 0.4)
    add(np.sin(2 * np.pi * mid(m) * np.arange(n) / SR) * env(n, 0.002, 0.12), t, 0.05)
# ---- outro: final A-minor bell chord at 17.0 ringing out
n = int(SR * 3.0); tt = np.arange(n) / SR
bell = sum(np.sin(2 * np.pi * mid(m) * tt) * np.exp(-tt / 1.1) for m in (69, 72, 76, 81))
add(bell, 21.0, 0.035)
# ---- report scene: paper slide swish (17.0), button click on the beat (20.0), chime on the next 16th
n = int(SR * 0.012); x = rng.standard_normal(n); x = x - lp(x, 2500)
add(x * env(n, 0.0005, 0.003), 20.0, 0.12)
m = int(SR * 0.6)
for k, note in enumerate((76, 81)):
    add(np.sin(2 * np.pi * mid(note + 12) * np.arange(m) / SR) * env(m, 0.002, 0.18), 20.125 + k * S16, 0.05, (-0.2, 0.2)[k])

# ---- simple space: short stereo delay send
def delay(x, d, fb, g):
    y = x.copy(); k = int(d * SR)
    for _ in range(3):
        x = np.concatenate([np.zeros(k), x[:-k]]) * fb; y += x * g
    return y
L2 = delay(L, BEAT * 0.75, 0.45, 0.35); R2 = delay(R, BEAT * 0.5, 0.45, 0.35)
mix = np.stack([L2, R2], 1)
# gentle fade at the very end, soft clip, normalise
tt = np.arange(N) / SR
mix *= np.clip((DUR - tt) / 1.2, 0, 1)[:, None] ** 1.5
mix *= np.minimum(1, tt / 0.02)[:, None]
mix = np.tanh(mix * 1.4) / np.tanh(1.4)
mix *= 0.89 / np.max(np.abs(mix))
pcm = (mix * 32767).astype(np.int16)
with wave.open('music.wav', 'wb') as w:
    w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes(pcm.tobytes())
print('ok', pcm.shape)
