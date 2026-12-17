#!/usr/bin/env python3
"""
Herramienta para abrir, editar y volver a empaquetar guardados .dloop de Deathloop.

  python3 dloop_tool.py unpack  save.dloop  save.json        # descomprime a un JSON editable
  python3 dloop_tool.py get     save.json   permaCodeColtTunnel
  python3 dloop_tool.py set     save.json   permaCodeColtTunnel 0 4 5 1     # edita un campo con números
  python3 dloop_tool.py pack    save.json   save.dloop  nuevo.dloop         # empaqueta usando save.dloop de base
  python3 dloop_tool.py verify  nuevo.dloop                                  # comprueba que es válido

Requiere haber ejecutado antes ./build_decoder.sh (crea el programa 'kdec').
Trabaja siempre sobre copias: no modifica el .dloop original.
"""
import sys, os, re, struct, hashlib, subprocess, json

HERE = os.path.dirname(os.path.abspath(__file__))
KDEC = os.path.join(HERE, "kdec")
HDR = 0x58                       # el contenido empieza en el byte 88

def md5x(b):                     # checksum de los 4 primeros bytes: XOR de las 4 palabras del MD5
    w = struct.unpack("<4I", hashlib.md5(b).digest()); return w[0] ^ w[1] ^ w[2] ^ w[3]

def read_header(d):
    if d[4:8] != b"SAVE": sys.exit("No parece un guardado de Deathloop (falta 'SAVE' en el byte 4).")
    return struct.unpack("<I", d[0x54:0x58])[0]      # tamaño descomprimido

def decode(path, unpacked, out):
    if not os.path.exists(KDEC): sys.exit("Falta 'kdec'. Ejecuta primero ./build_decoder.sh")
    r = subprocess.run([KDEC, path, str(HDR), str(unpacked), out], capture_output=True, text=True)
    return r.stdout.strip()

def cmd_unpack(src, dst):
    d = open(src, "rb").read(); un = read_header(d)
    print("checksum de cabecera:", "correcto" if d[:4] == struct.pack("<I", md5x(d[4:])) else "INCORRECTO")
    print("ID en cabecera:", d[12:44].rstrip(b"\0").decode(errors="replace"))
    res = decode(src, un, dst); print(res)
    if "status=ok" not in res: sys.exit("No se pudo descomprimir (archivo dañado o incompleto).")
    j = json.loads(open(dst, "rb").read().decode("utf-8"))
    print("fecha interna:", j.get("date"), "| escrito en", dst)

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
    if not sp: sys.exit("No encontré ese campo.")
    for s, e in sp: print(re.sub(r"\s+", " ", t[s:e]))
    print(f"({len(sp)} aparición(es))")

TOK = re.compile(r"-?\d+(?:\.\d+)?|true|false")
def cmd_set(path, key, values):
    t = open(path, "rb").read().decode("utf-8"); sp = spans(t, key)
    if len(sp) != 1: sys.exit(f"El campo aparece {len(sp)} veces; edítalo a mano en el JSON.")
    s, e = sp[0]; old = t[s:e]; toks = TOK.findall(old)
    if len(toks) != len(values): sys.exit(f"Ese campo tiene {len(toks)} valores y diste {len(values)}.")
    it = iter(values); new = TOK.sub(lambda m: next(it), old)
    open(path, "wb").write((t[:s] + new + t[e:]).encode("utf-8"))
    print(key, ":", toks, "->", values)

def cmd_pack(js_path, base, dst):
    js = open(js_path, "rb").read()
    json.loads(js.decode("utf-8"))                       # el JSON debe seguir siendo válido
    d = open(base, "rb").read(); read_header(d)
    hdr = bytearray(d[:HDR]); hdr[0x54:0x58] = struct.pack("<I", len(js)); buf = bytearray(hdr)
    for n, i in enumerate(range(0, len(js), 0x40000)):   # bloques de 256 KB sin comprimir
        buf += bytes([0xCC if n == 0 else 0x4C, 0x06]) + js[i:i + 0x40000]
    buf[0:4] = struct.pack("<I", md5x(bytes(buf[4:])))
    open(dst, "wb").write(buf); print("escrito", dst, "(", len(buf), "bytes )")
    cmd_verify(dst)

def cmd_verify(path):
    d = open(path, "rb").read(); un = read_header(d)
    print("checksum:", "correcto" if d[:4] == struct.pack("<I", md5x(d[4:])) else "INCORRECTO")
    tmp = path + ".tmp.json"; res = decode(path, un, tmp); print(res)
    if os.path.exists(tmp):
        try: print("fecha interna:", json.loads(open(tmp, "rb").read().decode())["date"])
        finally: os.remove(tmp)

if __name__ == "__main__":
    a = sys.argv[1:]
    if len(a) >= 3 and a[0] == "unpack": cmd_unpack(a[1], a[2])
    elif len(a) == 3 and a[0] == "get": cmd_get(a[1], a[2])
    elif len(a) >= 4 and a[0] == "set": cmd_set(a[1], a[2], a[3:])
    elif len(a) == 4 and a[0] == "pack": cmd_pack(a[1], a[2], a[3])
    elif len(a) == 2 and a[0] == "verify": cmd_verify(a[1])
    else: print(__doc__)
