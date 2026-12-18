#!/usr/bin/env python3
"""bas2tape.py -- programa BASIC em texto -> fita MC-1000 (.cas + .wav).

Tokeniza como a ROM MC-1000A vigente (96 tokens originais $80-$DF,
inalterados, mais os 8 novos $E0-$E7: CIRCLE BEEP NOBEEP GR6 COLOR2
HGR2 CLEAR2 TSAVE) e monta o bloco de fita que o comando LOAD le:

    CAS = nome completado com espacos ate 5 chars + 0Dh
        (a ROM compara 5 bytes: nome curto sem espacos nao casa)
        + endereco inicial (LE) + endereco final (LE)
        + programa tokenizado em $03D5 (linhas ligadas, fim 00 00)
        + 0FFh (byte extra que o SAVE grava e o LOAD nao consome)

O WAV e o mesmo bloco modulado como nas fitas dos jogos (z88dk
appmake mc.c): silencio, lider de 4096 bits 1 + 256 bits 0, e cada
byte como bit de inicio 1, 8 bits LSB-primeiro e bit de paridade
(uns dos dados + paridade = impar). Bit = um ciclo quadrado: '1' curto, '0' longo.
Padrao velocidade normal (meias-ondas de 16/31 amostras a 44100 Hz):
no EMU1000 com a ROM A, o WAV rapido (14/27, --fast, o formato das
fitas de jogos) falhou em alguns programas por erro de paridade/
calibracao marginal, enquanto o normal carregou em todos os testes,
nas duas ROMs. --fast gera o rapido, ~13% mais curto.

Uso:
    python3 bas2tape.py programa.bas --name INPUT
    python3 bas2tape.py programa.bas --name INPUT --out pasta/input
    python3 bas2tape.py programa.bas --name ""     # nome em branco: LOAD + RUN
    python3 bas2tape.py --decode-wav input.wav     # confere: WAV -> CAS

No MC-1000 (ROM A ou original): monte o .wav no cassete, rebobine,
digite LOAD INPUT, de Play, espere o OK, depois LIST / RUN.
Sem nome (--name ""): digite so LOAD, de Play e depois RUN, como
nas fitas BASIC dos jogos. Nao ha autorun: testado nas duas ROMs.
"""
import argparse
import struct
import sys
import wave

PROG_ADDR = 0x03D5  # TXTTAB: onde o LOAD poe o programa BASIC

# Tabela de palavras-chave da ROM ($D591), tokens $80-$DF, na ordem.
KEYWORDS = (
    "END FOR NEXT DATA EXIT INPUT DIM READ LET GOTO RUN IF RESTORE "
    "GOSUB RETURN REM STOP OUT ON HOME WAIT DEF POKE PRINT PR# SOUND "
    "GR HGR COLOR TEXT PLOT TRO UNPLOT SET CALL DRAW UNDRAW TEMPO "
    "WIDTH CONT LIST CLEAR LOAD SAVE NEW TLOAD COLUMN AUTO FAST SLOW "
    "EDIT INVERSE NORMAL DEBUG TAB( TO FN SPC( THEN NOT STEP VTAB( "
    "+ - * / ^ AND OR > = < SGN INT ABS USR FRE INP POS SQR RND LOG "
    "EXP COS SIN TAN ATN PEEK LEN STR$ VAL ASC CHR$ LEFT$ RIGHT$ MID$"
).split()
assert len(KEYWORDS) == 96, len(KEYWORDS)
# Comandos novos da ROM A, tokens $E0-$E7.
KEYWORDS_A = "CIRCLE BEEP NOBEEP GR6 COLOR2 HGR2 CLEAR2 TSAVE".split()

TOKENS = {w: 0x80 + i for i, w in enumerate(KEYWORDS)}
TOKENS.update({w: 0xE0 + i for i, w in enumerate(KEYWORDS_A)})
# Maior primeiro: COLOR2 antes de COLOR, INPUT antes de INP, etc.
WORDS_BY_LEN = sorted(TOKENS, key=len, reverse=True)

TOK_REM = TOKENS["REM"]
TOK_DATA = TOKENS["DATA"]
TOK_LOAD = TOKENS["LOAD"]
TOK_SAVE = TOKENS["SAVE"]


def tokenize_line(text):
    """Tokeniza o texto de uma linha (sem o numero) como a ROM ($D9EE).

    Regras observadas na ROM A e na original (identicas, salvo os
    tokens novos): palavra-chave casa em qualquer posicao, mesmo
    colada (TOTAL -> TO+TAL, FORI=1TO10 funciona); letras de codigo
    viram maiusculas; dentro de aspas, depois de REM e depois de
    LOAD/SAVE o resto da linha e literal; depois de DATA e literal
    ate o ':' (fora de aspas). Espacos sao preservados.
    """
    out = bytearray()
    i, n = 0, len(text)
    state = "code"  # code | string | data | literal
    while i < n:
        ch = text[i]
        if state == "string":
            out.append(ord(ch))
            i += 1
            if ch == '"':
                state = "code"
            continue
        if state == "literal":  # REM, LOAD, SAVE: resto literal
            out.append(ord(ch))
            i += 1
            continue
        if state == "data":
            out.append(ord(ch))
            i += 1
            if ch == '"':
                # aspas dentro do DATA: ':' entre aspas nao encerra
                while i < n:
                    out.append(ord(text[i]))
                    i += 1
                    if text[i - 1] == '"':
                        break
            elif ch == ":":
                state = "code"
            continue
        # estado code
        if ch == '"':
            out.append(ord(ch))
            i += 1
            state = "string"
            continue
        matched = None
        upper = text[i:].upper()
        for word in WORDS_BY_LEN:
            if upper.startswith(word):
                matched = word
                break
        if matched is not None:
            tok = TOKENS[matched]
            out.append(tok)
            i += len(matched)
            if tok in (TOK_REM, TOK_LOAD, TOK_SAVE):
                state = "literal"
            elif tok == TOK_DATA:
                state = "data"
            continue
        out.append(ord(ch.upper()) if ch.isalpha() else ord(ch))
        i += 1
    return bytes(out)


def detokenize_line(data):
    """Inverso de tokenize_line, para conferir listagens."""
    rev = {v: k for k, v in TOKENS.items()}
    out = []
    state = "code"
    i = 0
    while i < len(data):
        b = data[i]
        i += 1
        if state == "string":
            out.append(chr(b))
            if b == 0x22:
                state = "code"
            continue
        if state == "literal":
            out.append(chr(b))
            continue
        if state == "data":
            out.append(chr(b))
            if b == 0x22:
                while i < len(data):
                    out.append(chr(data[i]))
                    i += 1
                    if data[i - 1] == 0x22:
                        break
            elif b == 0x3A:
                state = "code"
            continue
        if b in rev:
            out.append(rev[b])
            if b in (TOK_REM, TOK_LOAD, TOK_SAVE):
                state = "literal"
            elif b == TOK_DATA:
                state = "data"
        else:
            out.append(chr(b))
            if b == 0x22:
                state = "string"
    return "".join(out)


def parse_bas(source):
    """Le o .bas: linhas 'NUMERO texto'. Devolve [(numero, texto)]."""
    lines = []
    seen = set()
    for raw in source.splitlines():
        line = raw.rstrip("\r\n").rstrip()
        if not line.strip():
            continue
        stripped = line.lstrip()
        j = 0
        while j < len(stripped) and stripped[j].isdigit():
            j += 1
        if j == 0:
            raise ValueError(f"linha sem numero: {raw!r}")
        num = int(stripped[:j])
        text = stripped[j:]
        if text.startswith(" "):
            text = text[1:]
        if num in seen:
            raise ValueError(f"linha duplicada: {num}")
        if num > 65529:
            raise ValueError(f"numero de linha grande demais: {num}")
        seen.add(num)
        for ch in text:
            if not (32 <= ord(ch) < 127):
                raise ValueError(
                    f"caractere fora do conjunto do MC-1000 na linha {num}: {ch!r} "
                    "(sem acentos; use so ASCII imprimivel)")
        lines.append((num, text))
    if not lines:
        raise ValueError("programa vazio")
    lines.sort()
    return lines


def build_program(lines):
    """Imagem do programa em $03D5: [link][numero][tokens]00 ... 0000."""
    img = bytearray()
    addr = PROG_ADDR
    for num, text in lines:
        tok = tokenize_line(text)
        link = addr + 2 + 2 + len(tok) + 1
        img += struct.pack("<HH", link, num) + tok + b"\x00"
        addr = link
    img += b"\x00\x00"
    return bytes(img)


def build_cas(name, program, start=PROG_ADDR):
    """Bloco CAS: nome + 0Dh + inicio + fim + programa + 0FFh."""
    if name:
        if len(name) > 5 or not name.isalnum() or name.upper() != name:
            raise ValueError("nome de fita: 1 a 5 caracteres alfanumericos maiusculos")
        # A ROM completa o nome pedido com espacos ate 5 e compara
        # os 5 bytes; o SAVE grava o nome ja completado. Sem os
        # espacos, LOAD de nome com menos de 5 chars nunca casa.
        name_bytes = name.ljust(5).encode("ascii")
    else:
        name_bytes = b"     "  # LOAD sem nome casa com nome em branco
    end = start + len(program)
    return (name_bytes + b"\x0d" + struct.pack("<HH", start, end)
            + program + b"\xff")


def cas_to_wav_samples(cas, fast=True):
    """Modula o bloco CAS em amostras 8 bits, 44100 Hz, mono."""
    half1, half0 = (14, 27) if fast else (16, 31)
    samples = bytearray(b"\x80" * 0x5000)  # silencio inicial

    def bit(b):
        half = half1 if b else half0
        samples.extend(b"\x20" * half)
        samples.extend(b"\xe0" * half)

    for _ in range(4096):
        bit(1)
    for _ in range(256):
        bit(0)
    for byte in cas:
        bit(1)  # inicio
        ones = 1
        for k in range(8):  # LSB primeiro
            b = (byte >> k) & 1
            ones += b
            bit(b)
        bit(ones & 1)  # paridade: total de uns impar
    samples.extend(b"\x80" * 0x1500)  # silencio final
    return bytes(samples)


def write_wav(path, samples):
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(1)
        w.setframerate(44100)
        w.writeframes(samples)


def decode_wav(path):
    """Decodifica um WAV de fita de volta ao bloco CAS (conferencia)."""
    with wave.open(path, "rb") as w:
        rate = w.getframerate()
        width = w.getsampwidth()
        chans = w.getnchannels()
        raw = w.readframes(w.getnframes())
    if width == 1:
        vals = [b - 128 for b in raw[::chans]]
    elif width == 2:
        vals = [struct.unpack_from("<h", raw, i)[0]
                for i in range(0, len(raw) - 1, 2 * chans)]
    else:
        raise ValueError(f"largura de amostra nao suportada: {width}")
    # meias-ondas: intervalos entre cruzamentos de zero
    halves = []
    prev = vals[0] > 0
    last = 0
    for i, v in enumerate(vals):
        cur = v > 0
        if cur != prev:
            halves.append((i - last) * 44100.0 / rate)
            last = i
            prev = cur
    # Cada meia-onda ja diz o bit: curta (~14-16) = 1, longa (~27-31) = 0.
    # Descarta silencio/ruido e toma uma meia-onda por bit (a primeira
    # valida e a segunda metade do primeiro bit do lider).
    valid = [h for h in halves if 8 <= h <= 60]
    bits = [1 if h < 21.5 else 0 for h in valid[::2]]
    # pula o lider (4096 uns + 256 zeros, aproximadamente)
    pos = 0
    while pos < len(bits) and bits[pos] == 1:
        pos += 1
    while pos < len(bits) and bits[pos] == 0:
        pos += 1
    out = bytearray()
    while pos + 10 <= len(bits):
        frame = bits[pos:pos + 10]
        pos += 10
        if frame[0] != 1:
            raise ValueError("bit de inicio nao e 1; fita desalinhada")
        byte = sum(frame[1 + k] << k for k in range(8))
        ones = bin(byte).count("1") + frame[9]  # dados+paridade: impar
        if ones % 2 == 0:
            raise ValueError(f"erro de paridade no byte {len(out)}")
        out.append(byte)
    return bytes(out)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("bas", nargs="?", help="programa .bas (texto, linhas numeradas)")
    ap.add_argument("--name", default="INPUT",
                    help="nome na fita, 1-5 chars (padrao INPUT; '' = nome em branco)")
    ap.add_argument("--out", help="prefixo de saida (padrao: nome do .bas)")
    ap.add_argument("--fast", action="store_true",
                    help="WAV rapido (14/27) em vez do normal (16/31); "
                         "marginal na ROM A no EMU1000, ver relatorio")
    ap.add_argument("--decode-wav", metavar="WAV",
                    help="decodifica um WAV de fita e imprime o bloco CAS em hex")
    args = ap.parse_args(argv)

    if args.decode_wav:
        cas = decode_wav(args.decode_wav)
        print(f"{len(cas)} bytes: {cas.hex(' ')}")
        return 0
    if not args.bas:
        ap.error("informe o arquivo .bas")

    with open(args.bas, "r", encoding="utf-8") as f:
        lines = parse_bas(f.read())
    program = build_program(lines)
    cas = build_cas(args.name, program)
    prefix = args.out or args.bas.rsplit(".", 1)[0]
    cas_path, wav_path = prefix + ".cas", prefix + ".wav"
    with open(cas_path, "wb") as f:
        f.write(cas)
    samples = cas_to_wav_samples(cas, fast=args.fast)
    write_wav(wav_path, samples)

    new_used = sorted({w for w in KEYWORDS_A
                       if any(TOKENS[w] in tokenize_line(t) for _, t in lines)})
    print(f"{len(lines)} linhas, programa {len(program)} bytes em "
          f"${PROG_ADDR:04X}-${PROG_ADDR + len(program) - 1:04X}")
    print(f"nome na fita: {args.name!r}")
    if new_used:
        print("comandos exclusivos da ROM A: " + ", ".join(new_used))
    print(f"{cas_path} ({len(cas)} bytes)")
    print(f"{wav_path} ({len(samples)} amostras, {len(samples)/44100:.1f} s, "
          f"{'fast' if args.fast else 'normal'})")
    if args.name:
        print(f"carregar: LOAD {args.name}  (Play)  depois LIST / RUN")
    else:
        print("carregar: LOAD  (Play)  depois LIST / RUN")
    return 0


if __name__ == "__main__":
    sys.exit(main())
