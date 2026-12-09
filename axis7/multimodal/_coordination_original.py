# Exact inference definitions extracted from the colleague notebook; CPU wrapper globals only.
import math
from math import gcd
import numpy as np
import soundfile as sf
from scipy.signal import resample_poly
import librosa
import torch
from torch import nn
SR_M,HOP,N_MELS=16000,160,64
CTX_MS,FR_MS,WIN_4=600,10.,4.
H,PADF,NF=60,85,401
GW,D_G,G_LAYERS,G_HEADS=60,64,3,4
DEV_F='cpu'
_W1,_W2=torch.hann_window(1024),torch.hann_window(2048)
_MEL=torch.tensor(librosa.filters.mel(sr=SR_M,n_fft=1024,n_mels=N_MELS,fmin=60,fmax=7500),dtype=torch.float32)
_CHF=torch.tensor(librosa.filters.chroma(sr=SR_M,n_fft=2048,tuning=0.,n_chroma=12),dtype=torch.float32)
# Original cell 38: fit_len
def fit_len(a, n=NF):
    a = a[..., :n]; return np.pad(a, [(0, 0)] * (a.ndim - 1) + [(0, n - a.shape[-1])])

# Original cell 38: load16k
def load16k(path):                                   # lecture + rééchantillonnage à 16 kHz (CPU : rapide) puis envoi sur le GPU
    y, sr = sf.read(path, dtype="float32", always_2d=True); y = y.mean(axis=1)
    if int(sr) != SR_M: g = gcd(int(sr), SR_M); y = resample_poly(y, SR_M // g, int(sr) // g).astype(np.float32)
    return torch.from_numpy(y).to(DEV_F)

# Original cell 38: feat_audio
@torch.inference_mode()
def feat_audio(path):
    y = load16k(path)
    S = torch.stft(y, 1024, HOP, 1024, _W1, center=True, pad_mode="constant", return_complex=True).abs() ** 2
    L = 10.0 * torch.log10(_MEL @ S + 1e-10); L = torch.clamp(L, min=L.max() - 80.0); L = (L - L.mean()) / (torch.std(L, correction=0) + 1e-6)
    fl = torch.diff(L, dim=1, prepend=L[:, :1]).clamp(min=0).mean(dim=0); fl = fl / (torch.quantile(fl, 0.95) + 1e-6)
    return fit_len(L.cpu().numpy()).astype(np.float32), fit_len(fl[None].cpu().numpy()).astype(np.float32)

# Original cell 38: feat_chroma
@torch.inference_mode()
def feat_chroma(path):                               # remplace la version CPU de la cellule « partition »
    y = load16k(path); S = torch.stft(y, 2048, HOP, 2048, _W2, center=True, pad_mode="constant", return_complex=True).abs() ** 2
    C = _CHF @ S; C = C / C.amax(dim=0, keepdim=True).clamp(min=1e-10)
    return fit_len(C.cpu().numpy()).astype(np.float32)

# Original cell 51: build_etype
def build_etype(midi, nmask):
    """Types d'arêtes entre notes : 0 suivante, 1 précédente, 2 +2, 3 −2, 4 même hauteur (classe de hauteur), 5 soi-même ; -1 = pas d'arête."""
    B, N = midi.shape; ar = torch.arange(N, device=midi.device); d = ar[None, :] - ar[:, None]
    et = torch.full((N, N), -1, dtype=torch.long, device=midi.device)
    et[d == 1], et[d == -1], et[d == 2], et[d == -2], et[d == 0] = 0, 1, 2, 3, 5
    et = et[None].repeat(B, 1, 1); pc = midi % 12; known = midi < 128
    same = (pc[:, :, None] == pc[:, None, :]) & known[:, :, None] & known[:, None, :] & (d.abs() > 2)[None]
    et = torch.where(same, torch.full_like(et, 4), et)
    ok = nmask[:, :, None] & nmask[:, None, :]; eye = (d == 0)[None].expand(B, N, N)
    return torch.where(ok | eye, et, torch.full_like(et, -1))

# Original cell 52: RGATLayer
class RGATLayer(nn.Module):
    """Attention sur graphe relationnel : le poids de chaque voisin dépend du TYPE d'arête (suivante, précédente, même hauteur…)."""
    def __init__(self, d=D_G, heads=G_HEADS, n_types=6, p=0.1):
        super().__init__(); self.h, self.dk = heads, d // heads
        self.q, self.k, self.v, self.o = nn.Linear(d, d), nn.Linear(d, d), nn.Linear(d, d), nn.Linear(d, d)
        self.eb, self.ev = nn.Embedding(n_types, heads), nn.Embedding(n_types, d)
        self.n1, self.n2 = nn.LayerNorm(d), nn.LayerNorm(d); self.dp = nn.Dropout(p)
        self.ff = nn.Sequential(nn.Linear(d, 2 * d), nn.GELU(), nn.Dropout(p), nn.Linear(2 * d, d))
    def forward(self, h, et):                                    # h (B,N,d) ; et (B,N,N)
        B, N, d = h.shape; H_, dk = self.h, self.dk; e = et.clamp(min=0); has = et >= 0
        q = self.q(h).view(B, N, H_, dk).transpose(1, 2); k = self.k(h).view(B, N, H_, dk).transpose(1, 2); v = self.v(h).view(B, N, H_, dk).transpose(1, 2)
        s = (q @ k.transpose(-1, -2)) / math.sqrt(dk) + self.eb(e).permute(0, 3, 1, 2).to(q.dtype)          # (B,H,N,N)
        a = torch.softmax(s.float().masked_fill(~has[:, None], -1e9), dim=-1).to(v.dtype)
        ev = self.ev(e).view(B, N, N, H_, dk).to(v.dtype)                                                     # valeur du message selon le type d'arête
        m = a @ v + torch.einsum("bhij,bijhd->bhid", a, ev)
        h = self.n1(h + self.dp(self.o(m.transpose(1, 2).reshape(B, N, d))))
        return self.n2(h + self.dp(self.ff(h)))

# Original cell 52: PointerAttn
class PointerAttn(nn.Module):
    """Chaque note « interroge » l'audio autour de son instant attendu et pointe vers SON attaque (attention sur ±GW images)."""
    def __init__(self, d=D_G, W=GW):
        super().__init__(); self.W = W; self.k, self.v = nn.Linear(d, d), nn.Linear(d, d)
        self.pe = nn.Embedding(2 * W + 1, d); self.gamma = nn.Parameter(torch.tensor(1.0))
        self.register_buffer("off", torch.arange(-W, W + 1)); self.register_buffer("offu", torch.arange(-W, W + 1).float() * FR_MS / 100.0)   # unités de 100 ms
    def forward(self, q, Henc, onset_logit, e_pad):              # q (B,N,d) ; Henc (B,L,d) ; onset_logit (B,L) ; e_pad (B,N)
        B, N, d = q.shape; L = Henc.shape[1]; idx = e_pad[:, :, None] + self.off[None, None, :]
        valid = (idx >= 0) & (idx < L); idx = idx.clamp(0, L - 1); bi = torch.arange(B, device=q.device)[:, None, None]
        Hl = Henc[bi, idx] + self.pe.weight[None, None].to(Henc.dtype); ol = onset_logit[bi, idx].float()
        s = (self.k(Hl) * q[:, :, None, :]).sum(-1).float() / math.sqrt(d) + self.gamma * ol
        a = torch.softmax(s.masked_fill(~valid, -1e9), dim=-1)
        return (a[..., None].to(Hl.dtype) * self.v(Hl)).sum(2), (a * self.offu[None, None]).sum(-1)       # contexte audio du nœud, position pointée (×100 ms)

# Original cell 52: DeclicGraphNet
class DeclicGraphNet(nn.Module):
    """Réseau « graphe-partition à pointeur », entièrement entraîné de zéro :
       1) encodeur audio : convolutions dilatées résiduelles (+ tête de courbe d'attaques) ;
       2) un nœud par note de la partition, requête = hauteur + rythme local ;
       3) attention-pointeur : chaque nœud lit l'audio autour de son instant attendu ;
       4) attention sur graphe relationnel (suivante / précédente / même hauteur) : les notes s'accordent entre elles ;
       5) sortie = position pointée + correction apprise = écart de la note."""
    def __init__(self, c_in, d=D_G, layers=G_LAYERS, dil=(1, 2, 4, 8, 16, 32, 1, 2), p=0.2):
        super().__init__()
        self.inp = nn.Sequential(nn.Conv1d(c_in, d, 5, padding=2), nn.BatchNorm1d(d), nn.GELU())
        self.blocks = nn.ModuleList([nn.Sequential(nn.Conv1d(d, d, 3, padding=k, dilation=k), nn.BatchNorm1d(d), nn.GELU(), nn.Dropout(p)) for k in dil])
        self.onset = nn.Conv1d(d, 1, 1)
        self.mid, self.pcE = nn.Embedding(130, d // 2), nn.Embedding(13, d // 2)
        self.tmlp = nn.Sequential(nn.Linear(4, d), nn.GELU(), nn.Linear(d, d)); self.qp = nn.Linear(2 * d, d)
        self.ptr = PointerAttn(d); self.fuse = nn.Linear(2 * d + 1, d)
        self.layers = nn.ModuleList([RGATLayer(d, p=0.1) for _ in range(layers)]); self.head = nn.Linear(d, 1)
    def forward(self, x, e_ms, midi, nmask):                     # x (B,C,L) ; e_ms, midi, nmask (B,N)
        B, N = midi.shape; h = self.inp(x)
        for b in self.blocks: h = h + b(h)
        on = self.onset(h).squeeze(1); Henc = h.transpose(1, 2)                                              # (B,L), (B,L,d)
        e_pad = torch.round(e_ms / FR_MS).long() + PADF
        d_next = torch.cat([e_ms[:, 1:] - e_ms[:, :-1], e_ms.new_full((B, 1), 500.)], 1); nv = torch.cat([nmask[:, 1:], torch.zeros_like(nmask[:, :1])], 1)
        d_prev = torch.cat([e_ms.new_full((B, 1), 500.), e_ms[:, 1:] - e_ms[:, :-1]], 1); pv = torch.cat([torch.zeros_like(nmask[:, :1]), nmask[:, :-1]], 1) & nmask
        gn = torch.where(nv, d_next, torch.full_like(d_next, 500.)); gp = torch.where(pv, d_prev, torch.full_like(d_prev, 500.))
        tf = torch.stack([gp.clamp(0, 1500) / 500, gn.clamp(0, 1500) / 500, e_ms / 4000, nmask.float()], -1)
        pc = torch.where(midi < 128, midi % 12, torch.full_like(midi, 12))
        q = self.qp(torch.cat([torch.cat([self.mid(midi), self.pcE(pc)], -1), self.tmlp(tf)], -1))          # requête de chaque note
        v, p = self.ptr(q, Henc, on.detach(), e_pad)
        s = self.fuse(torch.cat([v, q, p[..., None].to(v.dtype)], -1)); et = build_etype(midi, nmask)
        for L_ in self.layers: s = L_(s, et)
        return on, p + self.head(s).squeeze(-1).float(), p                                                   # courbe d'attaques, écart final, écart pointé (×100 ms)
