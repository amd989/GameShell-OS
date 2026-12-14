#!/usr/bin/python3
"""Tiny games that do nothing but save: each writes "GS" and how often it was started into its save memory.
save_games.py <folder>   makes one for each system, in the folders of the games part. Made by hand, free to use."""
import struct, sys
from pathlib import Path

out = Path(sys.argv[1])


def put(path, data):
    (out / path).parent.mkdir(parents=True, exist_ok=True)
    (out / path).write_bytes(bytes(data))


# NES: a battery at $6000. SEI; LDA #'G'; STA $6000; LDA #'S'; STA $6001; INC $6002; loop
code = bytes.fromhex("78a9478d0060a9538d0160ee0260") + b"\x4c\x0e\x80"
prg = bytearray(0x4000); prg[:len(code)] = code; prg[0x3FFA:] = struct.pack("<3H", 0x8000, 0x8000, 0x8000)
put("NESTOPIA/savetest.nes", b"NES\x1a\x01\x01\x02\x00" + bytes(8) + prg + bytes(0x2000))
# Super Nintendo: 8 KB at $70:0000. SEI; LDA #..; STA $700000 ...
code = bytes.fromhex("78a9478f000070a9538f010070af0200701a8f02007080fe")
rom = bytearray(0x8000); rom[:len(code)] = code
rom[0x7FC0:0x7FDC] = b"GAMESHELL SAVETEST   " + bytes([0x20, 0x02, 0x05, 0x03, 0x01, 0, 0]); rom[0x7FFC:0x7FFE] = b"\x00\x80"
rom[0x7FDC:0x7FE0] = struct.pack("<HH", 0xFFFF, 0); s = sum(rom) & 0xFFFF; rom[0x7FDC:0x7FE0] = struct.pack("<HH", s ^ 0xFFFF, s)
for d in ("SFC9X", "PocketSNES"):
    put(d + "/savetest.sfc", rom)
# Game Boy: MBC1 with a battery. LD A,$0A; LD ($0000),A; LD A,'G'; LD ($A000),A ...
logo = bytes.fromhex("CEED6666CC0D000B03730083000C000D0008111F8889000EDCCC6EE6DDDDD999BBBB67636E0EECCCDDDC999FBBB9333E")
code = bytes.fromhex("3e0aea00003e47ea00a03e53ea01a0fa02a03cea02a018fe")
rom = bytearray(0x8000); rom[0x100:0x104] = b"\x00\xc3\x50\x01"; rom[0x104:0x134] = logo; rom[0x134:0x13C] = b"SAVETEST"
rom[0x147:0x14A] = bytes([3, 0, 2]); rom[0x150:0x150 + len(code)] = code
rom[0x14D] = -sum(b + 1 for b in rom[0x134:0x14D]) & 0xFF
put("MGBA/savetest.gb", rom)
# Game Boy Advance: 32 KB at $0E000000, found by the word SRAM_V. mov r0,#0x0E000000; mov r1,#'G'; strb r1,[r0] ...
code = struct.pack("<9I", 0xE3A0040E, 0xE3A01047, 0xE5C01000, 0xE3A01053, 0xE5C01001, 0xE5D01002, 0xE2811001, 0xE5C01002, 0xEAFFFFFE)
rom = bytearray(0x10000); rom[0:4] = struct.pack("<I", 0xEA00002E); rom[0xA0:0xAC] = b"SAVETEST\0\0\0\0"; rom[0xAC:0xB2] = b"GSST01"; rom[0xB2] = 0x96
rom[0xBD] = -(0x19 + sum(rom[0xA0:0xBD])) & 0xFF; rom[0xC0:0xC0 + len(code)] = code; rom[0x200:0x20C] = b"SRAM_V113\0\0\0"
put("MGBA/savetest.gba", rom)
# Mega Drive: odd bytes at $200001. move.b #1,$A130F1; move.b #'G',$200001; move.b #'S',$200003; addq.b #1,$200005; bra
code = bytes.fromhex("46fc2700" "13fc000100a130f1" "13fc004700200001" "13fc005300200003" "523900200005" "60fe")
rom = bytearray(0x20000); rom[0:8] = struct.pack(">II", 0xFFFE00, 0x200); rom[8:0x100] = struct.pack(">I", 0x200) * 62
rom[0x100:0x110] = b"SEGA MEGA DRIVE "; rom[0x150:0x158] = b"SAVETEST"; rom[0x1A0:0x1B0] = struct.pack(">4I", 0, len(rom) - 1, 0xFF0000, 0xFFFFFF)
rom[0x1B0:0x1BC] = b"RA\xf8\x20" + struct.pack(">II", 0x200001, 0x203FFF); rom[0x1F0:0x1F3] = b"JUE"; rom[0x200:0x200 + len(code)] = code
put("PicoDrive/savetest.gen", rom)
# Game Gear: memory at $8000 after writing 8 to $FFFC. DI; LD A,8; LD ($FFFC),A; LD A,'G'; LD ($8000),A ...
code = bytes.fromhex("f33e0832fcff3e473200803e533201803a02803c32028018fe")
rom = bytearray(0x20000); rom[:len(code)] = code; rom[0x7FF0:0x8000] = b"TMR SEGA" + bytes(7) + b"\x6c"
put("GGEAR/savetest.gg", rom)
