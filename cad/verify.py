#!/usr/bin/env python3
"""Checks the exported STLs (probe coordinates assume the default 63.5 x 88.9 card, 64.0 x 89.0 pocket and Rev 2.1 frames): watertight, sizes, and point probes that prove mirroring, groove
depth/width and datum-pad positions. Needs numpy + trimesh. Run after `cmp.py build`.
  verify.py                      STLs without prefix, pattern = cad/pattern_data.scad (the placeholder)
  verify.py NAME [PROJECT_DIR]   projects/NAME/stls/NAME_*.stl and its manufacturing/pattern_data.scad (M1 projects; the
                                 default for NAME is ../projects/NAME when it exists)
  verify.py NAME [PATTERN_DIR]   old flat layout: stl/NAME_*.stl; pattern = PATTERN_DIR/pattern_data.scad, default
                                 ../patterns/NAME/ (build no longer copies the pattern into cad/)"""
import trimesh, numpy as np, re, json, glob, os, sys
_argv=[os.path.abspath(a) if i>1 else a for i,a in enumerate(sys.argv)]   # PATTERN_DIR is relative to where you ran it
os.chdir(os.path.dirname(os.path.abspath(__file__)))
_stl=os.environ.get('CLOISONNE_STL_DIR')   # optional: ABSOLUTE path of an STL folder to check instead of ../stl
# M1: a project folder (has project.json) holds its STLs in stls/ and its pattern in manufacturing/
_proj=None
if len(_argv)>2 and os.path.isfile(os.path.join(_argv[2],'project.json')): _proj=_argv[2]
elif len(_argv)>1 and os.path.isfile(os.path.join('..','projects',_argv[1],'project.json')): _proj=os.path.abspath(os.path.join('..','projects',_argv[1]))
STL=_stl if _stl else (os.path.join(_proj,'stls') if _proj else '../stl')
PRE = sys.argv[1]+'_' if len(sys.argv)>1 else ''   # optional pattern-name prefix, e.g.  verify.py demo
class M:
    def __init__(s,f):
        s.m=trimesh.load(f if os.path.isfile(f) else STL+'/'+f); t=s.m.triangles
        s.a,s.b,s.c=t[:,0],t[:,1],t[:,2]
    def contains(s,P):
        out=[]
        for p in np.atleast_2d(P):
            x,y,z=p[0]+1.234e-5,p[1]+2.345e-5,p[2]
            d=(s.b[:,1]-s.c[:,1])*(s.a[:,0]-s.c[:,0])+(s.c[:,0]-s.b[:,0])*(s.a[:,1]-s.c[:,1])
            ok=np.abs(d)>1e-12; dd=np.where(ok,d,1)
            u=((s.b[:,1]-s.c[:,1])*(x-s.c[:,0])+(s.c[:,0]-s.b[:,0])*(y-s.c[:,1]))/dd
            v=((s.c[:,1]-s.a[:,1])*(x-s.c[:,0])+(s.a[:,0]-s.c[:,0])*(y-s.c[:,1]))/dd
            w=1-u-v; hit=ok&(u>=0)&(v>=0)&(w>=0)
            zz=u*s.a[:,2]+v*s.b[:,2]+w*s.c[:,2]
            out.append(int((zz[hit]>z).sum())%2==1)
        return np.array(out)
bad=0
for f in sorted(glob.glob(STL+'/*.stl')):
    m=trimesh.load(f); ok=m.is_watertight and m.is_winding_consistent and m.volume>0
    bad+=not ok
    print('%-26s watertight=%s bodies=%d size=%s vol=%.1f cm3'%(os.path.basename(f),ok,m.body_count,m.extents.round(2).tolist(),m.volume/1000))
PAT='pattern_data.scad'
if _proj: PAT=os.path.join(_proj,'manufacturing','pattern_data.scad')
elif len(_argv)>2: PAT=_argv[2] if _argv[2].lower().endswith('.scad') else os.path.join(_argv[2],'pattern_data.scad')
elif len(_argv)>1 and os.path.isfile(os.path.join('..','patterns',_argv[1],'pattern_data.scad')): PAT=os.path.join('..','patterns',_argv[1],'pattern_data.scad')
print('pattern file:',os.path.abspath(PAT))
src=open(PAT).read()
wires=json.loads(re.search(r'wires = (\[.*?\n\]);',src,re.S).group(1))
fr=json.loads(re.search(r'frame_rects = (\[.*?\]);',src).group(1))
pts=[p for w in wires for p in w]
for x,y,w,h,r in fr:
    for t in np.linspace(0.2,0.8,7): pts+=[[x+w*t,y],[x+w*t,y+h],[x,y+h*t],[x+w,y+h*t]]
CW=float(re.search(r'pat_card_w = ([\d.]+)',src).group(1))
pts=np.array(pts); n=len(pts); mx=pts.copy(); mx[:,0]=CW-mx[:,0]
CH=float(re.search(r'pat_card_h = ([\d.]+)',src).group(1))
PERI=[f for f in fr if f[0]<1 and f[1]<1 and CW-f[0]-f[2]<1 and CH-f[1]-f[3]<1]   # perimeter loop(s): centre line within 1 mm of the card edge
_keep=np.ones(n,bool); _k=sum(len(w) for w in wires)
for f in fr:
    if f in PERI: _keep[_k:_k+28]=False
    _k+=28
smx=mx[_keep]; ns=len(smx)   # stamp sample points: the perimeter loop gets no ridge (Rev 2.1)
jig,pin,stamp,tray=M(PRE+'wire_set_jig.stl'),M(PRE+'pin_jig.stl'),M(PRE+'transfer_stamp.stl'),M('registration_tray.stl')
z=lambda a,h: np.column_stack([a,np.full(len(a),h)])
def exp(label,got,want):
    global bad; ok=(got==want); bad+=not ok
    print('  [%s] %s: %s (expected %s)'%('ok' if ok else 'FAIL',label,got,want))
print('pattern sample points:',n)
exp('jig groove open at MIRRORED pattern points (z=2.0)',int((~jig.contains(z(mx,2.0))).sum()),n)
print('  info: jig open at UN-mirrored points, z=1.70 = below the relief floor (must be far below %d; frame points are symmetric): %d'%(n,(~jig.contains(z(pts,1.70))).sum()))
exp('jig solid just below groove bottom (z=1.60)',int(jig.contains(z(mx,1.60)).sum()),n)
exp('jig open just above groove bottom (z=1.70)',int((~jig.contains(z(mx,1.70))).sum()),n)
exp('pin jig engraved at FRONT-view points (z=3.8)',int((~pin.contains(z(pts,3.8))).sum()),n)
_u=int(pin.contains(z(pts,3.55)).sum()); bad+=(_u<n-12); print('  [%s] pin jig solid under engraving (z=3.55): %d of %d (a few sample points fall in pin holes)'%('ok' if _u>=n-12 else 'FAIL',_u,n))
print('  info: pin jig engraved at mirrored points: %d'%(~pin.contains(z(mx,3.8))).sum())
exp('stamp ridge solid at MIRRORED points, perimeter loop excluded (z=2.5)',int(stamp.contains(z(smx,2.5)).sum()),ns)
exp('stamp nothing above ridge top (z=2.85)',int(stamp.contains(z(smx,2.85)).sum()),0)
print('  info: stamp solid at un-mirrored points: %d'%stamp.contains(z(pts,2.5)).sum())
MID=[f for f in fr if f not in PERI][0] if [f for f in fr if f not in PERI] else fr[0]   # a frame line away from the edge
def width(m,zz,xc=None):
    xc=CW-MID[0] if xc is None else xc
    xs=np.arange(xc-1.0,xc+1.0,0.005); q=np.column_stack([xs,np.full(len(xs),30.0),np.full(len(xs),zz)])
    e=xs[~m.contains(q)]; return round(e.max()-e.min()+0.005,2), round((e.max()+e.min())/2,2)
print('  jig groove (frame line front x=%.3f -> jig x=%.3f): width,centre @z=2.0:'%(MID[0],CW-MID[0]),width(jig,2.0),' @z=2.35 (glue relief):',width(jig,2.35))
def probe(m,name,p,want): exp(name+' '+str(p), 'solid' if m.contains([p])[0] else 'empty', want)
def jp(name,p,want): probe(jig,name+' [front %s]'%str(p),(round(CW-p[0],3),p[1],p[2]),want)   # p in FRONT-VIEW coords; the jig is mirrored (x' = CW - x)
print('WIRE-SET JIG datum (Rev 2.1: card %.1f x %.1f, pocket 64.0 x 89.0; pads at front x=0 / y=0 = jig RIGHT and BOTTOM walls;'%(CW,CH))
print('  GLUE UNDERCUT: no pads and walls >= 0.4 from the blank edge up to z 3.85 = 1.2 above the glued face):')
jp('pad 1 face',(-0.05,17.6,4.2),'solid'); jp('card side of pad 1',(0.05,17.6,4.2),'empty'); jp('pad 2 face',(-0.05,70.4,4.2),'solid')
jp('pad 1 UNDERCUT near the floor',(-0.05,17.6,3.0),'empty'); jp('pad 2 undercut',(-0.05,70.4,3.0),'empty'); jp('wall behind the undercut',(-0.45,17.6,3.0),'solid')
jp('pad 1 full again at z 3.9',(-0.05,17.6,3.9),'solid'); jp('pad underside is a 45-degree step (half way)',(-0.3,17.6,3.6),'solid')
jp('datum wall relieved between pads',(-0.3,25,4.2),'empty'); jp('datum wall',(-0.5,25,4.2),'solid')
jp('bottom pad face',(31.5,-0.05,4.2),'solid'); jp('card side',(31.5,0.05,4.2),'empty'); jp('bottom pad undercut',(31.5,-0.05,3.0),'empty')
jp('corner region near datum corner (must not locate)',(0.1,3.0,4.2),'empty'); jp('datum corner relief',(-0.3,-0.3,4.2),'empty')
jp('right FREE wall clearance (0.5)',(63.9,30,4.0),'empty'); jp('right free wall',(64.1,30,4.0),'solid')
jp('top FREE wall clearance (0.1)',(50,88.95,4.1),'empty'); jp('top free wall',(50,89.05,4.1),'solid')
jp('top free wall undercut near the floor (0.4 from the blank)',(50,89.25,3.0),'empty'); jp('top wall behind the undercut',(50,89.45,3.0),'solid')
jp('thumb gap opposite pad 1',(66.5,17.6,3.5),'empty'); jp('thumb gap opposite bottom pad',(31.5,91,3.5),'empty')
print('WIRE-SET JIG Rev 2.1 perimeter groove (outer wire ON the blank edge: centre line 0.14 inside, groove -0.125..0.405):')
jp('perimeter groove open',(0.14,30,1.70),'empty'); jp('solid under it',(0.14,30,1.60),'solid')
jp('outer guide = wall base ledge at floor height (datum side)',(-0.26,30,2.35),'solid'); jp('nothing above the ledge',(-0.26,30,2.45),'empty')
jp('outer guide on the free side',(CW+0.30,30,2.35),'solid'); jp('outer guide across a thumb gap (gap floor)',(CW+0.30,17.6,2.35),'solid')
jp('outer guide across the finger notch',(CW+0.30,44,2.35),'solid'); jp('outer guide, top free side',(20,CH+0.26,2.35),'solid')
if PERI:
    x,y,w,h,r=PERI[0]; P=[]
    def _ln(a,b,nrm):
        k=max(1,int(np.hypot(b[0]-a[0],b[1]-a[1])//2))
        for j in range(k+1): P.append(((a[0]+(b[0]-a[0])*j/k,a[1]+(b[1]-a[1])*j/k),nrm))
    def _arc(c,a0):
        for j in (1,2):
            t=np.radians(a0+30*j); P.append(((c[0]+r*np.cos(t),c[1]+r*np.sin(t)),(np.cos(t),np.sin(t))))
    _ln((x+r,y),(x+w-r,y),(0,-1)); _arc((x+w-r,y+r),-90); _ln((x+w,y+r),(x+w,y+h-r),(1,0)); _arc((x+w-r,y+h-r),0)
    _ln((x+w-r,y+h),(x+r,y+h),(0,1)); _arc((x+r,y+h-r),90); _ln((x,y+h-r),(x,y+r),(-1,0)); _arc((x+r,y+r),180)
    gw0=width(jig,2.0)[0]; mk=lambda d,zz: np.array([[CW-(q[0]+nn[0]*d),q[1]+nn[1]*d,zz] for q,nn in P])
    exp('perimeter groove open every <= 2 mm all the way round (z=1.70)',int((~jig.contains(mk(0,1.70))).sum()),len(P))
    exp('solid under the perimeter groove all round (z=1.60)',int(jig.contains(mk(0,1.60)).sum()),len(P))
    for d in (0.1,0.45,0.86): exp('OUTER guide solid %.2f beyond the groove edge all round (z=2.2)'%d,int(jig.contains(mk(gw0/2+d,2.2)).sum()),len(P))
    for d in (0.1,0.45,0.86): exp('INNER guide solid %.2f inside the groove edge all round (z=2.2)'%d,int(jig.contains(mk(-gw0/2-d,2.2)).sum()),len(P))
    exp('nothing within 0.35 of the blank edge at glue height all round (z=2.55, 0.05..0.35 outside the edge)',
        int(sum(jig.contains(mk(0.14+d,2.55)).sum() for d in (0.05,0.2,0.35))),0)
else: print('  (pattern has no perimeter loop: nothing to probe)')
print('WIRE-SET JIG Rev 2 floor relief (floor 0.60 lower = z 1.80, except 1.2 mm curbs at z 2.40; default frames assumed):')
jp('relieved floor',(43,20,1.75),'solid'); jp('above relieved floor',(43,20,1.85),'empty'); jp('relief open up to the top',(43,20,2.35),'empty')
jp('curb top between perimeter and middle frame grooves',(1.6,30,2.35),'solid'); jp('above curb',(1.6,30,2.45),'empty')
jp('curb, 1.0 inside the middle frame groove',(MID[0]+0.265+1.0,30,2.35),'solid'); jp('relief, 1.4 inside the middle frame groove',(MID[0]+0.265+1.4,30,2.35),'empty')
jp('solid under the relief (z=1.0)',(43,20,1.0),'solid'); jp('groove goes below the relief floor',(MID[0],30,1.70),'empty')
jp('FREE right wall top',(66.5,30,4.60),'solid'); jp('above free wall',(66.5,30,4.70),'empty')
jp('free top wall top',(50,91,4.60),'solid'); jp('above free top wall',(50,91,4.70),'empty')
print('WIRE-SET JIG hinge fence (datum walls 4.0 higher = z 8.65, pads extended):')
jp('long fence top',(-3,30,8.60),'solid'); jp('above long fence',(-3,30,8.70),'empty')
jp('bottom fence top',(40,-3,8.60),'solid'); jp('above bottom fence',(40,-3,8.70),'empty')
jp('pad 1 extended up',(-0.05,17.6,7.5),'solid'); jp('card side of tall pad',(0.05,17.6,7.5),'empty')
jp('pad 2 extended up',(-0.05,70.4,7.5),'solid'); jp('bottom pad extended up',(31.5,-0.05,7.5),'solid')
jp('fence relieved between pads',(-0.3,25,7.5),'empty'); jp('fence lead-in at top',(-0.5,25,8.5),'empty')
jp('lifting notch through fence',(-3,44,6.0),'empty'); jp('fence stops at card top (free corner low)',(-3,91,6.0),'empty')
jp('fence stops at card right (free corner low)',(66,-3,6.0),'empty')
print('WIRE-SET JIG Rev 2 band notches (5 x 1.2 in the outside of both long walls, y = 30 and 58; outer faces front x=69.0 and x=-5.4):')
for yb in (30,58):
    jp('free-wall notch y=%d'%yb,(68.5,yb,1.0),'empty'); jp('wall behind it',(67.5,yb,1.0),'solid')
    jp('fence-wall notch y=%d'%yb,(-5.0,yb,1.0),'empty'); jp('notch runs up the fence',(-5.0,yb,8.0),'empty'); jp('fence behind it',(-3.9,yb,8.0),'solid')
jp('no sliver left between notch and finger notch',(68.5,32.8,1.0),'empty'); jp('wall beside the notch',(68.5,26.6,1.0),'solid')
jp('outer wall face away from the notches',(-5.0,20,1.0),'solid')
# ---- kink reliefs: same rule as config.scad kink_reliefs() (slot_w + 0.5 at turns > 30 deg; both legs >= 1.5; none on closed loops < 4 mm; land >= 0.45 kept, own wire included) ----
def _turn(a,b,c):
    u=np.subtract(b,a); v=np.subtract(c,b); return np.degrees(np.arccos(np.clip(u@v/(np.linalg.norm(u)*np.linalg.norm(v)),-1,1)))
def _pd(p,w):
    w=np.array(w,float); a,b=w[:-1],w[1:]; d=b-a; l2=(d*d).sum(1); t=np.clip(((p-a)*d).sum(1)/np.where(l2>0,l2,1),0,1)
    return np.linalg.norm(p-a-t[:,None]*d,axis=1).min()
def kinks(SW,KD=None,LAND=0.45,ANG=30,LEG=1.5,LOOP=4.0):
    KD=SW+0.5 if KD is None else KD; out=[]; fps=[[[x,y],[x+w,y],[x+w,y+h],[x,y+h],[x,y]] for x,y,w,h,r in fr]
    for i,w in enumerate(wires):
        m=len(w); closed=m>=4 and w[0]==w[-1]; W=np.array(w,float)
        cand=[(k,k-1,k) for k in range(1,m-1) if _turn(w[k-1],w[k],w[k+1])>ANG]      # (vertex, segment before, segment after)
        if closed and _turn(w[-2],w[0],w[1])>ANG: cand.append((0,m-2,0))
        small=closed and max(W[:,0].max()-W[:,0].min(),W[:,1].max()-W[:,1].min())<LOOP
        for k,sa,sb in cand:
            q=W[k]; legs=min(np.linalg.norm(W[sa+1]-W[sa]),np.linalg.norm(W[sb+1]-W[sb]))
            if small or legs<LEG: out.append((q,0.0)); continue
            own=[_pd(q,[w[t],w[t+1]]) for t in range(m-1) if t not in (sa,sb)]
            ds=[_pd(q,o) for j,o in enumerate(wires) if j!=i]+[_pd(q,f) for f in fps]
            dn=min(own+[d for d in ds if d>SW]+[1e9]); r=min(KD/2,dn-SW/2-LAND)
            out.append((q,r if r>SW/2+0.05 else 0.0))
    return out
gw=width(jig,2.0)[0]; KR=kinks(gw); full=[(q,r) for q,r in KR if r>=(gw+0.5)/2-1e-6]
print('WIRE-SET JIG Rev 2 kink reliefs: %d kinks > 30 deg, %d relieved (%d full size d=%.2f), %d not relieved (short leg / small loop / land)'%(len(KR),sum(1 for q,r in KR if r>0),len(full),gw+0.5,sum(1 for q,r in KR if r==0)))
if full:
    ring=np.array([[CW-q[0]+(r-0.07)*np.cos(a),q[1]+(r-0.07)*np.sin(a)] for q,r in full for a in np.arange(12)*np.pi/6])
    exp('kink relief open all round every full-size relief (ring r-0.07, z=2.0, mirrored)',int((~jig.contains(z(ring,2.0))).sum()),len(ring))
    exp('kink relief is groove depth: ring solid below the groove bottom (z=1.60)',int(jig.contains(z(ring,1.60)).sum()),len(ring))
    q,r=full[0]; print('  first relief: front-view vertex (%.2f, %.2f) -> jig (%.2f, %.2f), r=%.3f'%(q[0],q[1],CW-q[0],q[1],r))
else: print('  (pattern has no full-size kink relief: nothing to probe)')
# ---- variants: use ../stl/ if the build made them, else export here with OpenSCAD into cad/_cadtest/ ----
import shutil, subprocess
def variant(name,scad,defines,pattern=None):
    f=STL+'/'+name+'.stl'
    if os.path.isfile(f): return M(f)
    exe=os.environ.get('OPENSCAD') or shutil.which('openscad') or shutil.which('openscad.com') or shutil.which('openscad.exe')
    if not exe: return None
    os.makedirs('_cadtest',exist_ok=True); here=os.path.abspath('.').replace(os.sep,'/')
    wrap=os.path.join('_cadtest','verify_'+name+'.scad'); out=os.path.join('_cadtest','verify_'+name+'.stl')
    with open(wrap,'w') as fh:
        fh.write('include <%s/%s>\n'%(here,scad))
        if pattern: fh.write('include <%s>\n'%os.path.abspath(pattern).replace(os.sep,'/'))
        for k,v in defines.items(): fh.write('%s = %s;\n'%(k,v))
    r=subprocess.run([exe,'-o',out,wrap],capture_output=True,text=True)
    if r.returncode or not os.path.isfile(out): print('  export of %s failed: %s'%(name,r.stderr[-300:])); return None
    return M(out)
skipped=0
print('FRONT-VIEW JIG (mirror_pattern=false; pattern and pads NOT mirrored):')
front=variant(PRE+'wire_set_jig_front','wire_set_jig.scad',{'mirror_pattern':'false'},PAT)
if front is None: skipped+=1; print('  SKIPPED: no '+PRE+'wire_set_jig_front.stl in ../stl and OpenSCAD not found')
else:
    exp('front jig groove open at UN-mirrored pattern points (z=2.0)',int((~front.contains(z(pts,2.0))).sum()),n)
    exp('front jig groove open at UN-mirrored points below the relief floor (z=1.70)',int((~front.contains(z(pts,1.70))).sum()),n)
    print('  info: front jig open at mirrored points, z=1.70 (must be far below %d; frame points are symmetric): %d'%(n,(~front.contains(z(mx,1.70))).sum()))
    probe(front,'left pad 1 face',(-0.05,17.6,4.2),'solid'); probe(front,'card side of pad',(0.05,17.6,4.2),'empty'); probe(front,'pad 1 undercut near the floor',(-0.05,17.6,3.0),'empty'); probe(front,'left pad 2 extended up the fence',(-0.05,70.4,7.5),'solid')
    probe(front,'bottom pad face',(31.5,-0.05,4.2),'solid'); probe(front,'right FREE wall clearance',(63.9,30,4.0),'empty'); probe(front,'right wall',(64.1,30,4.0),'solid')
    probe(front,'left fence top',(-3,30,8.60),'solid'); probe(front,'right free wall is low',(66,30,6.0),'empty')
    exp('front jig same size as the mirrored jig',front.m.extents.round(2).tolist(),jig.m.extents.round(2).tolist())
    exp('front jig same volume as the mirrored jig (0.1 cm3; label differs)',bool(abs(front.m.volume-jig.m.volume)<100),True)
print('REGISTRATION TRAY unchanged at tray_fence_h=0 (Rev 1: 78.4 x 103.4 x 4.4, 21.6 cm3):')
exp('tray bounding box',tray.m.extents.round(2).tolist(),[78.4,103.4,4.4])
exp('tray volume cm3 (2 decimals)',round(tray.m.volume/1000,2),21.61)
print('TALL-FENCE TRAY (tray_fence_h=7.5: datum walls to z 11.9, 5 thick; pads at blank height and again from 5.5 above the floor, relieved between):')
tall=variant('registration_tray_tall','registration_tray.scad',{'tray_fence_h':'7.5'})
if tall is None: skipped+=1; print('  SKIPPED: no registration_tray_tall.stl in ../stl and OpenSCAD not found')
else:
    exp('tall tray bounding box',tall.m.extents.round(2).tolist(),[78.4,103.4,11.9])
    probe(tall,'left pad 1 extended up',(-0.05,17.6,10.0),'solid'); probe(tall,'card side',(0.05,17.6,10.0),'empty'); probe(tall,'left pad 2 extended up',(-0.05,70.4,10.0),'solid')
    probe(tall,'bottom pad extended up',(31.5,-0.05,10.0),'solid'); probe(tall,'fence relieved between pads',(-0.3,30,10.0),'empty')
    probe(tall,'fence top',(-3,30,11.85),'solid'); probe(tall,'above fence',(-3,30,11.95),'empty'); probe(tall,'fence is 5 thick (inside)',(-5.3,30,10.0),'solid'); probe(tall,'fence is 5 thick (outside)',(-5.5,30,10.0),'empty')
    probe(tall,'lifting notch through fence',(-3,44,6.0),'empty'); probe(tall,'free right wall stays low',(64.5,5,5.0),'empty'); probe(tall,'no moat under the fence',(-4.4,30,3.9),'solid')
    probe(tall,'low pad 1 (blank height)',(-0.05,17.6,3.5),'solid'); probe(tall,'fence relieved at glue / wire / foam height',(-0.05,17.6,6.0),'empty'); probe(tall,'fence wall behind it',(-0.45,17.6,6.0),'solid'); probe(tall,'upper pad starts by z 7.9',(-0.05,17.6,8.0),'solid')
    probe(tall,'pocket floor unchanged',(10,10,2.35),'solid'); probe(tall,'above floor',(10,10,2.45),'empty'); probe(tall,'right FREE clearance unchanged',(63.9,30,3.5),'empty')
print('REGISTRATION TRAY datum (pads on LEFT wall x=0 and BOTTOM wall y=0):')
probe(tray,'left pad 1 face',(-0.05,17.6,3.5),'solid'); probe(tray,'card side',(0.05,17.6,3.5),'empty'); probe(tray,'left pad 2',(-0.05,70.4,3.5),'solid')
probe(tray,'bottom pad',(31.5,-0.05,3.5),'solid'); probe(tray,'right FREE clearance',(63.9,30,3.5),'empty'); probe(tray,'right wall',(64.1,30,3.5),'solid')
probe(tray,'floor',(10,10,2.35),'solid'); probe(tray,'above floor',(10,10,2.45),'empty'); probe(tray,'rim top',(-1.5,30,4.35),'solid')
probe(tray,'moat',(-4.4,30,3.9),'empty'); probe(tray,'moat floor',(-4.4,30,3.3),'solid'); probe(tray,'push-out hole',(31.5,44,1),'empty')
print('TRANSFER STAMP fence, stamp coords (fence on RIGHT x=%.1f and BOTTOM y=0; no ridge for the perimeter loop):'%CW)
probe(stamp,'right pad',(CW+0.05,17.6,3.5),'solid'); probe(stamp,'card side',(CW-0.05,17.6,3.5),'empty'); probe(stamp,'no ridge on the perimeter line',(CW-0.14,30,2.5),'empty'); probe(stamp,'bottom pad',(31.5,-0.05,3.5),'solid')
probe(stamp,'left side open',(-0.5,30,3.0),'empty'); probe(stamp,'top side open',(30,CH-0.5,3.0),'empty'); probe(stamp,'fence top',(CW+2,30,4.15),'solid')
print('RESULT:', ('ALL OK' if not bad else '%d FAILURES'%bad)+(' (%d variant checks SKIPPED)'%skipped if skipped else '')); sys.exit(1 if bad else 0)
