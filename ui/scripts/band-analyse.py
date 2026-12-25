# Floor-band check (phones): node scripts/band-capture.mjs 390 844 http://127.0.0.1:PORT OUTDIR && python3 scripts/band-analyse.py OUTDIR  (fails if the floor column dips and rises again by more than 6%; before the poster fix grow failed at 11.4%)
import sys,json,glob,os
from PIL import Image
d=sys.argv[1]; LO=float(sys.argv[2]) if len(sys.argv)>2 else 0.0; marks=dict(json.load(open(d+"/marks.json")))
W={"grow":(marks["grow"],marks["grow"]+4.6),"no":(marks["no"],marks["no"]+1.5),"yes":(marks["yes"],marks["yes"]+1.9),
   "shrink":(marks["shrink"],marks["shrink"]+1.5),"ugrow":(marks["shrink"]+1.5,marks["shrink"]+5.5),"usplit":(marks["usplit"],marks["usplit"]+4.0)}
F=[]
for f in sorted(glob.glob(d+"/0*.png")):
    t=float(os.path.basename(f)[5:-4]); im=Image.open(f).convert("L"); w,h=im.size
    F.append((t,[sum(im.getpixel((x,y)) for x in range(w))/w/255 for y in range(int(h*LO),h)]))
def med(v,k=41):
    h=k//2; return [sorted(v[max(0,i-h):i+h+1])[len(v[max(0,i-h):i+h+1])//2] for i in range(len(v))]
def dr(v):  # biggest dip that rises again: min(drop from earlier max, rise to later max)
    best=0
    for j in range(1,len(v)-1):
        best=max(best,min(max(v[:j])-v[j],max(v[j+1:])-v[j]))
    return best
bad=0
for n,(a,b) in W.items():
    fr=[(t,r) for t,r in F if a<=t<=b]
    sp=max((dr(med(r)),t) for t,r in fr)   # median over 41px: a 150px band stays, a helper or thread (under 20px) is ignored                       # along the floor column, within one frame
    tm=dr([sum(r)/len(r) for t,r in fr])                  # over time, column average (floor lights up then dims then lights)
    ok=sp[0]<=0.06 and tm<=0.06; bad+=not ok
    print(f"{'PASS' if ok else 'FAIL'} {n:7s} {len(fr):2d} frames  along-column dip {sp[0]*100:4.1f}% (at {sp[1]:.2f}s)  over-time dip {tm*100:4.1f}%")
print("FAILS:",bad)
