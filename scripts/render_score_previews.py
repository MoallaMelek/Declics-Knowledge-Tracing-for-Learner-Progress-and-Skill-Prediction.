"""Render a PNG preview of page 1 of each original Violin AR PDF score.

Run with an interpreter that provides pypdfium2 and Pillow (the isolated laboratory venv does not
need them). Example used during the finalisation:

    <codex runtime python> scripts/render_score_previews.py --data runtime/multimodal

The preview is a picture of the published PDF, for display only. It is NOT an optical music
recognition (OMR) output and no musical content is extracted from it.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.metadata
import json
from pathlib import Path


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def render(data_root: Path, scale: float = 2.0) -> dict:
    import pypdfium2 as pdfium

    dataset = json.loads((data_root / 'dataset.json').read_text(encoding='utf-8'))
    out = data_root / 'score-previews'
    out.mkdir(exist_ok=True)
    manifest = {
        'role': 'display preview of the published PDF; not an OMR output, no notes extracted',
        'renderer': f"pypdfium2 {importlib.metadata.version('pypdfium2')}",
        'page_index': 0,
        'scale': scale,
        'previews': {},
    }
    for fragment, reference in sorted(dataset['references'].items()):
        pdf_path = data_root / 'scores' / reference['file']
        source_sha = sha256(pdf_path)
        if source_sha != reference['sha256']:
            raise ValueError(f'{fragment}: PDF hash differs from the prepared dataset reference')
        document = pdfium.PdfDocument(str(pdf_path))
        try:
            page_count = len(document)
            image = document[0].render(scale=scale).to_pil()
        finally:
            document.close()
        png = out / f'{fragment}-page1.png'
        image.save(png, format='PNG', optimize=True)
        manifest['previews'][fragment] = {
            'file': png.name,
            'png_sha256': sha256(png),
            'width': image.width,
            'height': image.height,
            'source_pdf': reference['file'],
            'source_sha256': source_sha,
            'page_count': page_count,
        }
    (out / 'manifest.json').write_text(json.dumps(manifest, indent=2), encoding='utf-8')
    return manifest


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--data', default='runtime/multimodal')
    parser.add_argument('--scale', type=float, default=2.0)
    args = parser.parse_args()
    print(json.dumps(render(Path(args.data), args.scale), indent=2))
