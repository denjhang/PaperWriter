"""Read ordered pen paths in the character records of a GFont ZIP."""
import struct
import sys
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'github-repos' / 'kdraw-gfont-tools'))
from hw2gfont import decode_gfont_char, encode_gfont_char as encode_entry, hw_to_gfont


def decode_entry(data):
    count = struct.unpack_from('>H', data, 4)[0]
    end = 6 + 4 * count
    n = struct.unpack_from('>I', data, end)[0]
    if 2 * n != count or len(data) < end + 4 + n:
        raise ValueError('Invalid coordinate or pen flag count')
    paths = []
    for point, flag in zip(decode_gfont_char(data), data[end + 4:end + 4 + n]):
        if not flag or not paths:
            paths.append([])
        paths[-1].append(point)
    return paths


def load_base(path):
    with zipfile.ZipFile(path) as z:
        return {int(k): decode_entry(z.read(k)) for k in z.namelist() if k.isdecimal()}
