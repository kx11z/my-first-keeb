#!/usr/bin/env python3
"""Two-stage KiCad 10 RGB addition. Never overwrite input schematic/board in prepare."""
import argparse, pathlib, re, uuid, shutil, math
P=pathlib.Path
u=lambda: str(uuid.uuid4())
def q(s): return '"'+s.replace('"','\\"')+'"'
def blocks(s):
    # Direct children, with quoted strings and escaped characters respected.
    depth=0; start=0; quoted=False; esc=False
    for i,c in enumerate(s):
        if quoted:
            if esc: esc=False
            elif c=='\\': esc=True
            elif c=='"': quoted=False
        elif c=='"': quoted=True
        elif c=='(':
            if depth==1: start=i
            depth+=1
        elif c==')':
            depth-=1
            if depth==1: yield start,i+1,s[start:i+1]
    if depth or quoted: raise ValueError('Malformed S-expression')
def at(x,y): return f'{x:.4f} {y:.4f}'
def label(n,x,y): return f'(label {q(n)} (at {at(x,y)} 0) (effects (font (size 1 1)) (justify left bottom)) (uuid {u()}))'
def wire(x,y,X,Y): return f'(wire (pts (xy {at(x,y)}) (xy {at(X,Y)})) (stroke (width 0) (type default)) (uuid {u()}))'
def nc(x,y): return f'(no_connect (at {at(x,y)}) (uuid {u()}))'
# pin number, name, electrical type, side; 2.54 mm pitch.
parts={
 'RGB_LED':('LED_WS2812B:LED_WS2812B-2020',[]),
}
# Standard 5050 WS2812B pinout; verify exact purchased revision.
parts={
 'RGB_LED':('LED_SMD:LED_WS2812B_PLCC4_5.0x5.0mm_P3.2mm', [('1','VDD','power_in','L'),('4','DIN','input','L'),('3','GND','power_in','R'),('2','DOUT','output','R')]),
 'RGB_BUFFER':('Package_TO_SOT_SMD:SOT-23-5',[('1','OE_N','input','L'),('2','A','input','L'),('3','GND','power_in','L'),('5','VCC','power_in','R'),('4','Y','output','R')]),
 'RGB_R':('Resistor_SMD:R_0805_2012Metric',[('1','1','passive','L'),('2','2','passive','R')]),
 'RGB_C':('Capacitor_SMD:C_0805_2012Metric',[('1','1','passive','L'),('2','2','passive','R')]),
 'RGB_BULK':('Capacitor_THT:CP_Radial_D8.0mm_P3.50mm',[('1','+','passive','L'),('2','-','passive','R')])}
def pins(kind):
    counts={'L':0,'R':0}
    for num,name,typ,side in parts[kind][1]:
        y=2.54-counts[side]*2.54; counts[side]+=1
        yield num,name,typ,side,(-10.16 if side=='L' else 10.16),y

def lib(kind):
    fp=parts[kind][0]; pref={'RGB_LED':'D','RGB_BUFFER':'U','RGB_R':'R','RGB_C':'C','RGB_BULK':'C'}[kind]
    out=f'(symbol "Local:{kind}" (pin_names (offset 0.5)) (in_bom yes) (on_board yes) (property "Reference" "{pref}" (at 0 6.35 0) (effects (font (size 1 1)))) (property "Value" "{kind}" (at 0 -6.35 0) (effects (font (size 1 1)))) (property "Footprint" {q(fp)} (at 0 0 0) (effects (font (size 1 1)) (hide yes))) (symbol "{kind}_0_1" (rectangle (start -6.35 5.08) (end 6.35 -5.08) (stroke (width 0.254) (type default)) (fill (type background)))) (symbol "{kind}_1_1" '
    for num,name,typ,side,x,y in pins(kind):
        out+=f'(pin {typ} line (at {at(x,y)} {0 if side=="L" else 180}) (length 3.81) (name {q(name)} (effects (font (size 1 1)))) (number {q(num)} (effects (font (size 1 1)))))'
    return out+'))'
def prepare(a):
    s=a.schematic.read_text(); root=list(blocks(s)); rootid=next(re.search(r'"([^"]+)"',t)[1] for _,_,t in root if t.startswith('(uuid ')); project=a.output.name
    if a.output.exists(): raise SystemExit('Output directory already exists; choose another.')
    # Existing uploaded schematic A1 is unrotated at 450.85,201.93. Fail if changed.
    pico=next(t for _,_,t in root if '(property "Reference" "A1"' in t and t.startswith('(symbol'))
    if not re.search(r'\(at\s+450\.85\s+201\.93\s+0\)',pico): raise SystemExit('Unexpected Pico position; inspect schematic first.')
    endpoints=[(473.71,201.93,'RGB_GPIO'),(450.85,163.83,'RGB_5V')]
    edits=[]; additions=[]
    for x,y,n in endpoints:
        hits=[]
        for i,j,t in root:
            if t.startswith('(no_connect'):
                m=re.search(r'\(at\s+([\d.]+)\s+([\d.]+)\)',t)
                if m and abs(float(m[1])-x)<.001 and abs(float(m[2])-y)<.001: hits.append((i,j,''))
        if len(hits)!=1: raise SystemExit(f'Expected unused pin marker at {x},{y}; found {len(hits)}')
        edits+=hits
        X,Y=(x+5.08,y) if n=='RGB_GPIO' else (x,y-5.08)
        additions.extend([wire(x,y,X,Y),label(n,X,Y)])
    def add(kind,ref,val,x,y,nets):
        x,y=round(x/1.27)*1.27,round(y/1.27)*1.27
        fp=parts[kind][0]; ident=u()
        props=''.join(f'(property {q(k)} {q(v)} (at {at(x,y+dy)} 0) (effects (font (size 1 1)) {"(hide yes)" if k=="Footprint" else ""}))' for k,v,dy in [('Reference',ref,-7.62),('Value',val,-5.8),('Footprint',fp,0)])
        additions.append(f'(symbol (lib_id "Local:{kind}") (at {at(x,y)} 0) (unit 1) (in_bom yes) (on_board yes) (dnp no) (uuid {ident}) {props} '+''.join(f'(pin {q(n)} (uuid {u()}))' for n,*_ in pins(kind))+f'(instances (project {q(project)} (path "/{rootid}" (reference {q(ref)}) (unit 1)))))')
        for num,_,_,side,dx,dy in pins(kind):
            X,Y=x+dx,y-dy; net=nets.get(num)
            if net is None: additions.append(nc(X,Y)); continue
            Z=X+(-5.08 if side=='L' else 5.08); additions.extend([wire(X,Y,Z,Y),label(net,Z,Y)])
    # Separate schematic region below original drawing; enlarge sheet to A0.
    for i in range(12):
        x=55+(i%6)*78.74; y=480+(i//6)*55.88
        add('RGB_LED',f'D{201+i}','WS2812B',x,y,{'1':'RGB_5V','3':'GND','4':f'RGB_DATA_{i}','2':f'RGB_DATA_{i+1}' if i<11 else None})
        add('RGB_C',f'C{201+i}','100nF',x,y+22.86,{'1':'RGB_5V','2':'GND'})
    add('RGB_BUFFER','U2','74AHCT1G125',55,445,{'1':'GND','2':'RGB_GPIO','3':'GND','5':'RGB_5V','4':'RGB_BUF'})
    add('RGB_R','R4','330R',135,445,{'1':'RGB_BUF','2':'RGB_DATA_0'})
    add('RGB_C','C213','100nF',215,445,{'1':'RGB_5V','2':'GND'})
    add('RGB_BULK','C214','100uF 10V',295,445,{'1':'RGB_5V','2':'GND'})
    add('RGB_R','R5','100k',375,445,{'1':'RGB_GPIO','2':'GND'})
    i,j,t=next(z for z in root if z[2].startswith('(lib_symbols'))
    edits.append((j-1,j-1,'\n'+'\n'.join(lib(k) for k in parts)+'\n'))
    for i,j,v in sorted(edits,reverse=True): s=s[:i]+v+s[j:]
    s=re.sub(r'\(paper "A2"\)','(paper "A0")',s,count=1)
    s=s.rstrip()[:-1]+'\n'+'\n'.join(additions)+'\n)\n'
    list(blocks(s)); a.output.mkdir(); base=a.output/project
    base.with_suffix('.kicad_sch').write_text(s); shutil.copyfile(a.board,base.with_suffix('.kicad_pcb'))
    if a.project: shutil.copyfile(a.project,base.with_suffix('.kicad_pro'))
    (a.output/'Local.kicad_sym').write_text('(kicad_symbol_lib (version 20231120) (generator kicad_symbol_editor)\n'+'\n'.join(lib(k).replace('"Local:'+k+'"','"'+k+'"',1) for k in parts)+'\n)\n')
    (a.output/'sym-lib-table').write_text('(sym_lib_table (version 7) (lib (name "Local") (type "KiCad") (uri "${KIPRJMOD}/Local.kicad_sym") (options "") (descr "RGB symbols")))\n')
    print('Created',base.with_suffix('.kicad_sch')); print('Open schematic, run ERC, then F8 Update PCB. Save and close before running place.')
def place(a):
    import pcbnew as p
    b=p.LoadBoard(str(a.board)); fs={f.GetReference():f for f in b.GetFootprints()}
    refs=[f'D{i}' for i in range(201,213)]+[f'C{i}' for i in range(201,215)]+['U2','R4','R5']
    if any(r not in fs for r in refs): raise SystemExit('Run Update PCB from Schematic first; missing '+str([r for r in refs if r not in fs]))
    if len(b.GetTracks()) or len(b.Zones()): raise SystemExit('Only use unrouted board.')
    rect=[d for d in b.GetDrawings() if d.GetLayer()==p.Edge_Cuts and d.GetShape()==p.SHAPE_T_RECT][0]
    x0,x1=sorted([p.ToMM(rect.GetStart().x),p.ToMM(rect.GetEnd().x)]); y0,y1=sorted([p.ToMM(rect.GetStart().y),p.ToMM(rect.GetEnd().y)])
    def pt(x,y): return p.VECTOR2I(p.FromMM(x),p.FromMM(y))
    # Draft locations, not a clearance guarantee. Keep existing footprints untouched.
    coords=[(x0+35+i*(x1-x0-70)/5,y0+4) for i in range(6)]+[(x1-35-i*(x1-x0-70)/5,y1-4) for i in range(6)]
    def move(r,x,y,back=True):
        f=fs[r]; f.SetPosition(pt(x,y));
        if back and f.GetLayer()==p.F_Cu: f.Flip(f.GetPosition(),False)
    for i,(x,y) in enumerate(coords):
        move(f'D{201+i}',x,y); move(f'C{201+i}',x+5,y)
    for r,dx,dy in [('U2',15,8),('R4',20,8),('R5',15,12),('C213',20,12),('C214',27,9)]: move(r,x0+dx,y0+dy,r!='C214')
    if a.output.exists(): raise SystemExit('Output already exists')
    p.SaveBoard(str(a.output),b); print('Draft saved:',a.output); print('Run DRC; move any colliding components. No routing or power protection added.')
if __name__=='__main__':
    ap=argparse.ArgumentParser(); sub=ap.add_subparsers(dest='mode',required=True)
    z=sub.add_parser('prepare'); z.add_argument('schematic',type=P); z.add_argument('board',type=P); z.add_argument('output',type=P); z.add_argument('--project',type=P)
    z=sub.add_parser('place'); z.add_argument('board',type=P); z.add_argument('output',type=P)
    a=ap.parse_args(); (prepare if a.mode=='prepare' else place)(a)
