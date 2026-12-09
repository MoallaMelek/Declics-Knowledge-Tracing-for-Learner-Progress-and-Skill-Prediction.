"""Copy only exact, whitelisted original inference definitions. Never execute notebook cells."""
from pathlib import Path
import argparse, ast, hashlib, json


def extract(notebook, output):
    notebook, output = Path(notebook), Path(output)
    nb = json.loads(notebook.read_text(encoding='utf-8'))
    wanted = {'fit_len', 'load16k', 'feat_audio', 'feat_chroma', 'build_etype',
              'RGATLayer', 'PointerAttn', 'DeclicGraphNet'}
    definitions = []
    found = set()
    for i, cell in enumerate(nb['cells']):
        if cell['cell_type'] != 'code' or i < 34:
            continue
        source = ''.join(cell['source'])
        try:
            tree = ast.parse(source)
        except SyntaxError:
            continue
        for node in tree.body:
            if isinstance(node, (ast.ClassDef, ast.FunctionDef)) and node.name in wanted:
                begin = min([node.lineno, *(d.lineno for d in getattr(node, 'decorator_list', []))])
                exact = '\n'.join(source.splitlines()[begin-1:node.end_lineno])
                definitions.append((i, node.name, exact))
                found.add(node.name)
    if found != wanted:
        raise ValueError(f'Native inference definitions missing: {wanted-found}')
    header = '''# Exact inference definitions extracted from the colleague notebook; CPU wrapper globals only.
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
'''
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(header+'\n\n'.join(f'# Original cell {i}: {name}\n{code}' for i, name, code in definitions)+'\n', encoding='utf-8')
    manifest = {'notebook_sha256': hashlib.sha256(notebook.read_bytes()).hexdigest(),
                'definitions': [{'cell': i, 'name': n, 'sha256': hashlib.sha256(s.encode()).hexdigest()} for i,n,s in definitions],
                'native_source_modified': False, 'training_code_executed': False,
                'wrapper_environment': 'CPU; exact numeric settings from cells 34/38/51; no random model inference'}
    output.with_suffix('.provenance.json').write_text(json.dumps(manifest, indent=2))
    return manifest


if __name__ == '__main__':
    p=argparse.ArgumentParser();p.add_argument('notebook');p.add_argument('output')
    a=p.parse_args();print(json.dumps(extract(a.notebook,a.output),indent=2))
