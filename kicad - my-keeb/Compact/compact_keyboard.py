#!/usr/bin/env python3
"""Run with KiCad's pcbnew-enabled Python. Creates a separate PCB, never overwrites input."""
import argparse
from pathlib import Path
import pcbnew as p

ap=argparse.ArgumentParser(description=__doc__)
ap.add_argument('board', type=Path)
ap.add_argument('--output', type=Path)
a=ap.parse_args()
src=a.board.resolve(); dst=(a.output or src.with_name(src.stem+'-compact.kicad_pcb')).resolve()
if dst==src or dst.exists(): raise SystemExit('Choose a new output filename.')
b=p.LoadBoard(str(src)); fps={f.GetReference():f for f in b.GetFootprints()}
if len(b.GetTracks()) or len(b.Zones()): raise SystemExit('Use the unrouted board; moving routed footprints is unsafe.')
keys=[f for f in fps.values() if 'SW_MX_HS' in str(f.GetFPID().GetLibItemName())]
if len(keys)!=104: raise SystemExit(f'Expected 104 hot-swap footprints, found {len(keys)}')
for ref in ('A1','U1','SW1','R1','R2','R3','C1'):
    if ref not in fps: raise SystemExit('Missing '+ref)
rects=[d for d in b.GetDrawings() if d.GetLayer()==p.Edge_Cuts]
if len(rects)!=1 or rects[0].GetShape()!=p.SHAPE_T_RECT: raise SystemExit('Expected a single rectangular Edge.Cuts outline.')
mm=p.FromMM
def pt(x,y): return p.VECTOR2I(mm(x),mm(y))
def xy(f): return (p.ToMM(f.GetPosition().x),p.ToMM(f.GetPosition().y))
# Coordinates relative to the existing Esc center, not the drawing-sheet origin.
x0=min(xy(f)[0] for f in keys); y0=min(xy(f)[1] for f in keys)
# Expected current ANSI layout; preserve all key, diode and stabilizer centers.
if not (415 < max(xy(f)[0] for f in keys)-x0 < 430): raise SystemExit('Unexpected key layout width.')
def move(ref,x,y,angle):
    f=fps[ref]; f.SetOrientationDegrees(angle); f.SetPosition(pt(x0+x,y0+y))
# USB exits right side, Pico occupies the unused function-row space above numpad.
move('A1',431.5,-8,270)
# Expander in empty navigation cluster, between Delete row and Up arrow.
move('U1',294,69,90)
move('C1',292,74,0)
move('R1',310,74,0)
move('R2',322,74,0)
move('R3',334,74,0)
# Encoder occupies the gap between Pause and the Pico.
move('SW1',356.5,0,0)
# Move hot-swap sockets to back using KiCad's native flip (keeps nets and UUIDs).
for f in keys:
    if f.GetLayer()==p.F_Cu: f.Flip(f.GetPosition(),False)
# Compact top edge: 15 mm above Esc; retain original left/right/bottom edges.
r=rects[0]; start=r.GetStart(); end=r.GetEnd()
left=min(start.x,end.x); right=max(start.x,end.x); bottom=max(start.y,end.y)
r.SetStart(p.VECTOR2I(left,mm(y0-15))); r.SetEnd(p.VECTOR2I(right,bottom))
p.SaveBoard(str(dst),b)
print('Saved:',dst)
print('Inspect both sides, USB access, socket/diode and stabilizer clearances, then run DRC.')
print('Optional OLED/RGB/buzzer and mounting holes are not added by this placement-only script.')
