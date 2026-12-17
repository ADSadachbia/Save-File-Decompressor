#!/usr/bin/env python3
"""
Windows tool for unpacking, editing, and repacking Deathloop .dloop save files.

  python dloop_tool.py unpack  save.dloop  save.json
  python dloop_tool.py get     save.json   permaCodeColtTunnel
  python dloop_tool.py set     save.json   permaCodeColtTunnel 0 4 5 1
  python dloop_tool.py pack    save.json   save.dloop  new.dloop
  python dloop_tool.py verify  new.dloop

Requires an official Oodle DLL (oo2core_*.dll) from a game installation.
Place the DLL next to this script, or set the OODLE_DLL environment variable to its full path.
Always work on copies: never modify your original save.
"""
import sys, os, re, struct, hashlib, json, ctypes, glob

HERE = os.path.dirname(os.path.abspath(__file__))
HDR = 0x58  # payload starts at byte 88

def md5x(b):
    w = struct.unpack("<4I", hashlib.md5(b).digest())
    return w[0] ^ w[1] ^ w[2] ^ w[3]

def read_header(d):
    if d[4:8] != b"SAVE":
        sys.exit("This does not look like a Deathloop save (missing 'SAVE' at byte 4).")
    return struct.unpack("<I", d[0x54:0x58])[0]

def find_oodle_dll():
    env = os.environ.get("OODLE_DLL")
    if env and os.path.isfile(env):
        return env
    patterns = [
        os.path.join(HERE, "oo2core_*_win64.dll"),
        os.path.join(HERE, "oo2core_*_win32.dll"),
        os.path.join(HERE, "oo2core*.dll"),
    ]
    for pat in patterns:
        hits = sorted(glob.glob(pat))
        if hits:
            return hits[-1]
    # common game locations (best-effort)
    common = [
        r"C:\Program Files (x86)\Steam\steamapps\common\DEATHLOOP",
        r"C:\Program Files\Epic Games\Deathloop",
    ]
    for base in common:
        for pat in ("oo2core_*_win64.dll", "oo2core*.dll"):
            hits = glob.glob(os.path.join(base, "**", pat), recursive=True)
            if hits:
                return hits[-1]
    sys.exit(
        "Oodle DLL not found.\n"
        "Place oo2core_*_win64.dll next to this script, or set OODLE_DLL to its full path.\n"
        "You can copy it from your Deathloop (or another game) installation folder."
    )

_oodle = None
def get_oodle():
    global _oodle
    if _oodle is not None:
        return _oodle
    path = find_oodle_dll()
    dll = ctypes.CDLL(path)
    # int OodleLZ_Decompress(const void* compBuf, size_t compBufSize, void* rawBuf, size_t rawLen,
    #   int fuzzSafe, int checkCRC, int verbosity, void* decBufBase, size_t decBufSize,
    #   void* fpCallback, void* callbackUserData, void* decoderMemory, size_t decoderMemorySize, int threadPhase)
    fn = dll.OodleLZ_Decompress
    fn.argtypes = [
        ctypes.c_void_p, ctypes.c_size_t, ctypes.c_void_p, ctypes.c_size_t,
        ctypes.c_int, ctypes.c_int, ctypes.c_int,
        ctypes.c_void_p, ctypes.c_size_t,
        ctypes.c_void_p, ctypes.c_void_p,
        ctypes.c_void_p, ctypes.c_size_t, ctypes.c_int,
    ]
    fn.restype = ctypes.c_int
    _oodle = (fn, path)
    return _oodle

def decode(path, unpacked, out):
    fn, dll_path = get_oodle()
    data = open(path, "rb").read()
    comp = data[HDR:]
    outbuf = ctypes.create_string_buffer(unpacked)
    # Deathloop saves store the payload as a Kraken/Oodle stream starting at HDR.
    # Decompress the full expected output size in one call.
    n = fn(comp, len(comp), outbuf, unpacked, 1, 0, 0, None, 0, None, None, None, 0, 0)
    if n == unpacked:
        open(out, "wb").write(outbuf.raw[:unpacked])
        return f"status=ok unpacked={n} dll={os.path.basename(dll_path)}"
    # Some Oodle versions return the decompressed size; treat positive match as success.
    if n > 0 and n == unpacked:
        open(out, "wb").write(outbuf.raw[:n])
        return f"status=ok unpacked={n} dll={os.path.basename(dll_path)}"
    return f"status=error unpacked={n} expected={unpacked} dll={os.path.basename(dll_path)}"

def cmd_unpack(src, dst):
    d = open(src, "rb").read(); un = read_header(d)
    print("header checksum:", "ok" if d[:4] == struct.pack("<I", md5x(d[4:])) else "MISMATCH")
    print("header ID:", d[12:44].rstrip(b"\0").decode(errors="replace"))
    res = decode(src, un, dst); print(res)
    if "status=ok" not in res:
        sys.exit("Failed to decompress (corrupt or incomplete file, or incompatible Oodle DLL).")
    j = json.loads(open(dst, "rb").read().decode("utf-8"))
    print("internal date:", j.get("date"), "| written to", dst)

def match_close(t, i):
    depth = 0; instr = False; esc = False
    for k in range(i, len(t)):
        c = t[k]
        if instr:
            if esc: esc = False
            elif c == "\\": esc = True
            elif c == '"': instr = False
            continue
        if c == '"': instr = True
        elif c in "[{": depth += 1
        elif c in "]}":
            depth -= 1
            if depth == 0: return k

def spans(t, key):
    out = []
    for m in re.finditer(r'"%s"\s*:\s*' % re.escape(key), t):
        s = m.end()
        if t[s] in "[{": e = match_close(t, s) + 1
        else: e = s + re.match(r'-?\d+(?:\.\d+)?|true|false|"[^"]*"', t[s:]).end()
        out.append((s, e))
    return out

def cmd_get(path, key):
    t = open(path, "rb").read().decode("utf-8")
    sp = spans(t, key)
    if not sp: sys.exit("Field not found.")
    for s, e in sp: print(re.sub(r"\s+", " ", t[s:e]))
    print(f"({len(sp)} occurrence(s))")

TOK = re.compile(r"-?\d+(?:\.\d+)?|true|false")
def cmd_set(path, key, values):
    t = open(path, "rb").read().decode("utf-8"); sp = spans(t, key)
    if len(sp) != 1: sys.exit(f"Field appears {len(sp)} times; edit the JSON manually.")
    s, e = sp[0]; old = t[s:e]; toks = TOK.findall(old)
    if len(toks) != len(values): sys.exit(f"Field has {len(toks)} values but you provided {len(values)}.")
    it = iter(values); new = TOK.sub(lambda m: next(it), old)
    open(path, "wb").write((t[:s] + new + t[e:]).encode("utf-8"))
    print(key, ":", toks, "->", values)

def cmd_pack(js_path, base, dst):
    js = open(js_path, "rb").read()
    json.loads(js.decode("utf-8"))
    d = open(base, "rb").read(); read_header(d)
    hdr = bytearray(d[:HDR]); hdr[0x54:0x58] = struct.pack("<I", len(js)); buf = bytearray(hdr)
    for n, i in enumerate(range(0, len(js), 0x40000)):
        buf += bytes([0xCC if n == 0 else 0x4C, 0x06]) + js[i:i + 0x40000]
    buf[0:4] = struct.pack("<I", md5x(bytes(buf[4:])))
    open(dst, "wb").write(buf); print("written", dst, "(", len(buf), "bytes )")
    cmd_verify(dst)

def cmd_verify(path):
    d = open(path, "rb").read(); un = read_header(d)
    print("checksum:", "ok" if d[:4] == struct.pack("<I", md5x(d[4:])) else "MISMATCH")
    tmp = path + ".tmp.json"; res = decode(path, un, tmp); print(res)
    if os.path.exists(tmp):
        try: print("internal date:", json.loads(open(tmp, "rb").read().decode())["date"])
        finally: os.remove(tmp)

if __name__ == "__main__":
    a = sys.argv[1:]
    if len(a) >= 3 and a[0] == "unpack": cmd_unpack(a[1], a[2])
    elif len(a) == 3 and a[0] == "get": cmd_get(a[1], a[2])
    elif len(a) >= 4 and a[0] == "set": cmd_set(a[1], a[2], a[3:])
    elif len(a) == 4 and a[0] == "pack": cmd_pack(a[1], a[2], a[3])
    elif len(a) == 2 and a[0] == "verify": cmd_verify(a[1])
    else: print(__doc__)
