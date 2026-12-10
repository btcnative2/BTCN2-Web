"""Create GitHub Pages publishing folder; never copy Python, keys, cache or wallet files."""
from pathlib import Path
import shutil,sys
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT));import updater
out=ROOT/'docs';out.mkdir(exist_ok=True)
for name in updater.ASSETS:shutil.copyfile(ROOT/'public'/name,out/name)
(out/'.nojekyll').touch();print('Publish docs/ on GitHub Pages, after configuring public/gateways.json')
