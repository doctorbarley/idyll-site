"""Packs PNG frames into one .ico (PNG-compressed entries).
Usage: python3 -I pack-ico.py out.ico 16.png 32.png 48.png"""
import struct, sys
frames = [open(p, "rb").read() for p in sys.argv[2:]]
out = struct.pack("<HHH", 0, 1, len(frames))
offset = 6 + 16 * len(frames)
entries, data = b"", b""
for png in frames:
    w, h = struct.unpack(">II", png[16:24])
    entries += struct.pack("<BBBBHHII", w % 256, h % 256, 0, 0, 1, 32, len(png), offset + len(data))
    data += png
open(sys.argv[1], "wb").write(out + entries + data)
print(sys.argv[1], len(frames), "frames", len(out + entries + data), "bytes")
