#!/usr/bin/env python3
"""Add ten provisional M2 mounting holes to the inspected RGB keyboard board."""
import argparse, pathlib, pcbnew as p
ap=argparse.ArgumentParser(); ap.add_argument('board',type=pathlib.Path); ap.add_argument('output',type=pathlib.Path); ap.add_argument('--library',type=pathlib.Path,default=pathlib.Path('/Applications/KiCad/KiCad.app/Contents/SharedSupport/footprints/MountingHole.pretty')); a=ap.parse_args()
if a.output.exists() or a.board.resolve()==a.output.resolve(): raise SystemExit('Choose a new output file.')
b=p.LoadBoard(str(a.board)); fs=list(b.GetFootprints()); refs={f.GetReference() for f in fs}
if len(fs)!=252 or not {'D201','D212','U2','SW84'}.issubset(refs): raise SystemExit('Unexpected board revision.')
if len(b.GetTracks()) or len(b.Zones()): raise SystemExit('Expected unrouted board.')
rect=[d for d in b.GetDrawings() if d.GetLayer()==p.Edge_Cuts]
if len(rect)!=1 or rect[0].GetShape()!=p.SHAPE_T_RECT: raise SystemExit('Unexpected outline.')
r=rect[0]; coords=sorted([p.ToMM(r.GetStart().x),p.ToMM(r.GetEnd().x)])+sorted([p.ToMM(r.GetStart().y),p.ToMM(r.GetEnd().y)])
if any(abs(x-y)>0.01 for x,y in zip(coords,[82.18125,532.18125,176.8375,313.8375])): raise SystemExit('Unexpected outline coordinates.')
if not a.library.is_dir(): raise SystemExit('MountingHole.pretty not found; pass --library with its path.')
points=[(87,205),(207,182),(292,182),(377,182),(447,182),(87,270),(137,309),(302,309),(377,309),(527,309)]
for i,(x,y) in enumerate(points,1):
 f=p.FootprintLoad(str(a.library),'MountingHole_2.2mm_M2')
 if f is None: raise SystemExit('Could not load mounting hole footprint.')
 f.SetReference('H'+str(i)); f.SetPosition(p.VECTOR2I(p.FromMM(x),p.FromMM(y))); b.Add(f)
p.SaveBoard(str(a.output),b)
print('Saved',a.output,'with 10 provisional M2 holes. Inspect both sides and run DRC before routing.')
