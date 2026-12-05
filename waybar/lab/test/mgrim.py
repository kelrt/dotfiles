#!/usr/bin/env python3
"""grim, seen in a mirror. The bar tests are written as if the bar were on the left edge; the bar
is on the right, so ./go runs them with MIRROR=1. vptr.py then mirrors the pointer, and this
stands in for grim: it takes the mirrored region and flips the picture back, so every x in the
tests (and rows.py, the slide and calendar checks) reads as if the bar were on the left.
Takes what the tests use: grim [-g "X,Y WxH"] [-t png|ppm] FILE|-
Kept fast on purpose (no image library): the tray test's timing is tight, and a slow screenshot
alone makes it flaky, even with the bar on the left."""
import json, struct, subprocess, sys, zlib

args, geometry, kind = sys.argv[1:], None, None
while args and args[0] in ("-g", "-t"):
    if args[0] == "-g":
        geometry = args[1]
    else:
        kind = args[1]
    args = args[2:]
out = args[0] if args else "-"
kind = kind or ("ppm" if out.endswith(".ppm") else "png")

real = ["/usr/bin/grim", "-t", "ppm"]
if geometry:
    outputs = json.loads(subprocess.run(["swaymsg", "-t", "get_outputs"], capture_output=True, text=True).stdout)
    width = max(o["rect"]["x"] + o["rect"]["width"] for o in outputs if o.get("active"))
    pos, size = geometry.split()
    x, y = map(int, pos.split(","))
    w, h = map(int, size.split("x"))
    real += ["-g", f"{width - x - w},{y} {w}x{h}"]
ppm = subprocess.run(real + ["-"], capture_output=True, check=True).stdout
magic, dims, depth, px = ppm.split(b"\n", 3)
w, h = map(int, dims.split())

# Each row reversed byte by byte gives the pixels mirrored but as BGR; put RGB back in order.
flipped = bytearray(len(px))
row = 3 * w
for top in range(0, h * row, row):
    r = px[top : top + row][::-1]
    line = bytearray(row)
    line[0::3], line[1::3], line[2::3] = r[2::3], r[1::3], r[0::3]
    flipped[top : top + row] = line

if kind == "ppm":
    data = b"P6\n%d %d\n255\n" % (w, h) + bytes(flipped)
else:
    raw = b"".join(b"\0" + bytes(flipped[t : t + row]) for t in range(0, h * row, row))
    chunk = lambda tag, body: struct.pack(">I", len(body)) + tag + body + struct.pack(">I", zlib.crc32(tag + body))
    data = (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(raw, 1)) + chunk(b"IEND", b""))
if out == "-":
    sys.stdout.buffer.write(data)
else:
    open(out, "wb").write(data)
