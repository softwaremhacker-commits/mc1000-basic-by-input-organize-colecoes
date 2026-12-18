#!/usr/bin/env python3
"""Sessao BASIC do MC-1000 em emulador Z80 generico, com ROM A vigente
(ou original), teclado em matriz via AY-3-8910, IRQ de 368 Hz (musica),
porta de video capturada e renderizacao de tela (texto 32x16, GR 128x64,
GR6/CG6 128x192) a partir da VRAM em $8000.

Mapa: RAM $0000-$3FFF (16 KiB), VRAM $8000-$97FF (6 KiB), ROM $C000-$FFFF.
Matriz do teclado (colunas x linhas), conforme EMU1000:
  col0 @ABCDEFG  col1 HIJKLMNO  col2 PQRSTUVW  col3 XYZ[\\]^_
  col4 01234567  col5 89:;,-./   ([=ENTER, \\=espaco, ]=DEL)
SHIFT = bit 6 do reg 15, CTRL = bit 7 (EAR em repouso alto).

Uso: ~/workspace/projects/mc1000-rom-analise/.venv/bin/python
Nao prova: carga de fita real no MAME4droid, cores exatas, som.
"""
import os, zipfile
import z80

HOME = os.path.expanduser('~')
ROM_A_ZIP = f'{HOME}/workspace/your_files/mc1000a-coluna-sem-usr.zip'
ROM_ORIG = f'{HOME}/workspace/projects/mc1000-rom-analise/rom/mc1000-16k.bin'

COL_CHARS = ["@ABCDEFG", "HIJKLMNO", "PQRSTUVW", "XYZ[\\]^_",
             "01234567", "89:;,-./"]
SHIFT_CHARS = ["`abcdefg", "hijklmno", "pqrstuvw", "xyz{|}~\x7f",
               " !\"#$%&'", "()*+<=>?"]

# paletas MC6847 (aproximadas): COLOR= (CSS=0) e COLOR2= (CSS=1)
PAL1 = [(0, 200, 0), (255, 235, 0), (0, 0, 255), (255, 0, 0)]
PAL2 = [(255, 240, 200), (0, 230, 255), (255, 0, 255), (255, 128, 0)]


def rom_a():
    z = zipfile.ZipFile(ROM_A_ZIP)
    return z.read('mc1000.ic17') + z.read('mc1000.ic12')


def rom_original():
    return open(ROM_ORIG, 'rb').read()


class Sim:
    def __init__(self, rom=None):
        self.rom = rom if rom is not None else rom_a()
        m = self.m = z80.Z80Machine()

        def rd(addr):
            addr &= 0xFFFF
            if addr >= 0xC000:
                return self.rom[addr - 0xC000]
            if addr < 0x4000 or 0x8000 <= addr < 0x9800:
                return m.memory[addr]
            return 0xFF

        def wr(addr, val):
            addr &= 0xFFFF
            val &= 0xFF
            if addr < 0x4000 or 0x8000 <= addr < 0x9800:
                m.memory[addr] = val

        self.rd, self.wr = rd, wr
        m.set_read_callback(rd)
        m.set_write_callback(wr)
        for a, b in [(0x4000, 0x8000), (0x9800, 0xC000), (0xC000, 0x10000)]:
            m.mark_addrs(a, b, m.READ_MARK | m.WRITE_MARK)
        self.ay_sel = 0
        self.ay_regs = [0] * 16
        self.video = 0
        self.video_writes = []
        self.keys = [0] * 8          # bits por linha (colunas)
        self.shift = False
        self.ctrl = False
        m.set_output_callback(self._out)
        m.set_input_callback(self._in)
        m.pc = 0xC000                # reset
        self.run(2.0)                # boot ate o OK

    # ---------- hardware ----------
    def _out(self, port, val):
        port &= 0xFF
        val &= 0xFF
        if port == 0x80:
            self.video = val
            self.video_writes.append(val)
        elif port == 0x20:
            self.ay_sel = val & 0x0F
        elif port == 0x60:
            self.ay_regs[self.ay_sel] = val

    def _in(self, port):
        port &= 0xFF
        if port == 0x40:
            if self.ay_sel == 15:
                v = 0xFF
                sel = self.ay_regs[14]
                for row in range(8):
                    if not (sel >> row) & 1:
                        v &= ~self.keys[row]
                if self.shift:
                    v &= ~0x40
                if self.ctrl:
                    v &= ~0x80
                return v & 0xFF
            return self.ay_regs[self.ay_sel]
        return 0xFF

    def run(self, sec):
        frames = max(1, int(sec * 368))
        for _ in range(frames):
            self.m.ticks_to_stop = 3579545 // 368
            self.m.run()
            self.m.on_handle_active_int()

    # ---------- teclado ----------
    def _key_pos(self, ch):
        if ch in '\r\n':
            ch = '['
        elif ch == ' ':
            ch = '\\'
        elif ch in '\x7f\x08':
            ch = ']'
        elif 'a' <= ch <= 'z':
            ch = ch.upper()
        for c in range(6):
            for r in range(8):
                if COL_CHARS[c][r] == ch:
                    return r, c, False
        for c in range(6):
            for r in range(8):
                if SHIFT_CHARS[c][r] == ch and ch != ' ':
                    return r, c, True
        raise ValueError('sem tecla para %r' % ch)

    def press(self, ch, hold=0.05, release=0.15):
        r, c, sh = self._key_pos(ch)
        self.shift = sh
        self.keys[r] |= (1 << c)
        self.run(hold)
        self.keys[r] &= ~(1 << c)
        self.shift = False
        self.run(release)

    def type_text(self, s, hold=0.05, release=0.15):
        for ch in s:
            self.press(ch, hold, release)

    # ---------- programa BASIC ----------
    def w16(self, a, v):
        self.wr(a, v & 0xFF)
        self.wr(a + 1, (v >> 8) & 0xFF)

    def tokenize(self, text):
        """Tokeniza uma linha (sem numero) com o tokenizador da ROM (D9EE)."""
        m = self.m
        src = 0x3000  # fora do programa injetado em $03D5 (ate ~11 KB)
        for i, ch in enumerate(text.encode()):
            self.wr(src + i, ch)
        self.wr(src + len(text), 0)
        saved = (m.pc, m.sp, m.hl)
        m.sp = 0x3F00
        self.w16(m.sp, 0)
        self.wr(0, 0x76)             # HALT sentinela (RAM baixa)
        m.pc = 0xD9EE
        m.hl = src
        m.set_breakpoint(0)
        for _ in range(200):
            m.ticks_to_stop = 100_000
            m.run()
            if m.pc == 0:
                break
        m.clear_breakpoint(0)
        assert m.pc == 0, hex(m.pc)
        out = bytearray()
        a = 0x0200
        while self.rd(a) != 0:
            out.append(self.rd(a))
            a += 1
        m.pc, m.sp, m.hl = saved
        return bytes(out)

    def load_basic(self, src):
        """Injeta programa BASIC (texto com numeros de linha) em $03D5,
        como se tivesse vindo da fita. Retorna tamanho tokenizado."""
        lines = []
        for ln in src.strip().splitlines():
            ln = ln.strip()
            if not ln:
                continue
            num, _, text = ln.partition(' ')
            lines.append((int(num), text))
        prog = 0x03D5
        addr = prog
        self.w16(0x0349, prog)
        for num, text in lines:
            tok = self.tokenize(text)
            link = addr + 2 + 2 + len(tok) + 1
            self.w16(addr, link)
            self.w16(addr + 2, num)
            for i, b in enumerate(tok):
                self.wr(addr + 4 + i, b)
            self.wr(addr + 4 + len(tok), 0)
            addr = link
        self.w16(addr, 0)
        addr += 2
        self.w16(0x03B7, addr)       # VARTAB
        self.w16(0x03B9, addr)
        self.w16(0x03BB, addr)
        self.wr(prog - 1, 0)
        self.w16(0x03BD, prog - 1)
        return addr - prog

    def var(self, name):
        """Le variavel numerica BASIC da tabela (para testes)."""
        import math
        vt = self.rd(0x03B7) | self.rd(0x03B8) << 8
        key = (name[1] if len(name) > 1 else '\0') + name[0]
        for i in range(200):
            a = vt + i * 6
            n = bytes([self.rd(a), self.rd(a + 1)])
            if n == b'\0\0':
                break
            if n == key.encode():
                b = [self.rd(a + 2 + j) for j in range(4)]
                if b[3] == 0:
                    return 0.0
                mant = ((b[2] & 0x7F) << 16) | (b[1] << 8) | b[0]
                v = (0.5 + mant / 2**24) * 2 ** (b[3] - 128)
                return -v if b[2] & 0x80 else v
        return None

    # ---------- tela ----------
    def screen_text(self):
        rows = []
        for r in range(16):
            row = bytes(self.rd(0x8000 + r * 32 + i) for i in range(32))
            rows.append(''.join(chr(b & 0x7F) if 32 <= (b & 0x7F) < 127
                                else '.' for b in row))
        return '\n'.join(rows)

    def render_png(self, path, mode='text', scale=3):
        from PIL import Image, ImageDraw, ImageFont
        if mode == 'text':
            cw, chh = 16, 24
            img = Image.new('RGB', (32 * cw, 16 * chh), (0, 160, 0))
            d = ImageDraw.Draw(img)
            try:
                font = ImageFont.truetype(
                    '/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf',
                    20)
            except OSError:
                font = ImageFont.load_default()
            for r in range(16):
                for i in range(32):
                    b = self.rd(0x8000 + r * 32 + i)
                    inv = b & 0x80
                    c = b & 0x7F
                    ch = chr(c) if 32 <= c < 127 else ' '
                    if inv:
                        d.rectangle([i * cw, r * chh, (i + 1) * cw - 1,
                                     (r + 1) * chh - 1], fill=(0, 0, 0))
                        d.text((i * cw + 2, r * chh + 2), ch,
                               fill=(0, 220, 0), font=font)
                    else:
                        d.text((i * cw + 2, r * chh + 2), ch,
                               fill=(0, 0, 0), font=font)
            img.save(path)
            return path
        h = 64 if mode == 'gr' else 192
        pal = PAL2 if (self.video & 0x02) else PAL1  # CSS = bit 1 da porta $80 (COLOR2/HGR2)
        img = Image.new('RGB', (128, h))
        px = img.load()
        for y in range(h):
            for x in range(128):
                b = self.rd(0x8000 + y * 32 + (x >> 2))
                px[x, y] = pal[(b >> (6 - 2 * (x & 3))) & 3]
        img = img.resize((128 * scale, h * scale), Image.NEAREST)
        img.save(path)
        return path
