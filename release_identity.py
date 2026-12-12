"""Single source of runtime identity, including maintenance revision."""
import json, re
from pathlib import Path
ROOT=Path(__file__).resolve().parent

def identity(version, build=0):
    if not isinstance(version,str) or not re.fullmatch(r'(0|[1-9][0-9]{0,5})\.(0|[1-9][0-9]{0,5})\.(0|[1-9][0-9]{0,5})',version):
        raise ValueError('Invalid version')
    if type(build) is not int or not 0<=build<=999999:
        raise ValueError('Invalid build')
    return (*map(int,version.split('.')),build)

def folder(version,build):
    identity(version,build)
    return f'{version}-b{build}' if build else version

META=json.loads((ROOT/'version.json').read_text('utf-8'))
VERSION= META['version']
BUILD= META['build']
IDENTITY=identity(VERSION,BUILD)
