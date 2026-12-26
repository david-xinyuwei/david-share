import cadquery as cq
import math

P = {
    "base":1100,"inch":26,"N":32,"bar":680,"disc":80,
    "bx":-115,"bz":-40,"sx":-245,"sz":370,
    "hx":340,"hz":400,"ax":300,"az":500,
    "seatR":17,"topR":20,"downR":25,"headR":27,
    "chainstayR":12,"seatstayR":10,"t":1.8,"rho":2.70,
    "tire":23,"tireWall":3.05,"blocks":72,"tread":3.4,
    "rimDepth":19,"rimWidth":27,"rimWall":1.7,
    "spoke":2,"rearOLD":142,"frontOLD":100,
    "dropY":78,"legY":65,"legR":21,"innerR":16,
    "seal":287,"crownT":31,"crownOffset":35,
    "bbR":26,"bbWidth":73,"discT":1.8,
    "rearDisc":52.5,"frontDisc":38.5,
    "cogs":8,"teeth":"11,13,15,17,20,24,28,32",
    "frontTeeth":34,"selected":3,"cogPitch":4.8,
    "crank":170,"crankAngle":32,"chainLine":52,
    "pitch":12.7,"chainWidth":6.5,"roller":3.55,
    "plate":0.85,"grip":124,"stem":80,"rise":38,
    "post":145,"saddleL":269,"saddleW":148,
    "pedalL":98,"pedalW":96,"pedalT":18,
    "extra":0.32,"steel":7.90,"rubber":1.13,
    "brakeRho":3.1,"seatRho":0.68,
    "paint":"#ed5a20","chain":"#c9a044"
}
DENSITY=P["rho"]
NAME="26 in Hardtail Mountain Bike"
pi=math.pi
sin,cos=math.sin,math.cos
rad,deg=math.radians,math.degrees
O=(0,0,0)
X,Y,Z=(1,0,0),(0,1,0),(0,0,1)
V=cq.Vector
WP=cq.Workplane
sg=(-1,1)

def go(a,b,t):
    return tuple(a[i]+b[i]*t for i in range(3))

def sub(a,b):
    return go(a,b,-1)

def dot(a,b):
    return sum(x*y for x,y in zip(a,b))

def norm(a):
    return math.sqrt(dot(a,a))

def unit(a):
    return go(O,a,1/norm(a))

def at(a,y):
    return (a[0],y,a[2])

def C(items):
    return cq.Compound.makeCompound(list(items))

def W(s):
    return WP("XY").newObject([s])

def cut(s,tools):
    return W(s).cut(C(tools)).val()

def rot(s,a):
    return s.rotate(O,Y,a)

def lat(p,a=360):
    return WP("XY").polyline(p).close().revolve(a,(0,0),(0,1)).val()

def rod(a,b,r,k=0,e=0):
    d=sub(b,a)
    l=norm(d)
    u=unit(d)
    if not k and not e:
        return cq.Solid.makeCylinder(r,l,V(*a),V(*u))
    if e:
        p=[(k,0),(r-e,0),(r,e),(r,l-e),(r-e,l),(k,l)]
    else:
        p=[(k,0),(r,0),(r,l),(k,l)]
    s=lat(p)
    axis=(u[2],0,-u[0])
    if norm(axis)>1e-8:
        s=s.rotate(O,axis,deg(math.acos(max(-1,min(1,u[1])))))
    elif u[1]<0:
        s=s.rotate(O,X,180)
    return s.translate(a)

def yy(p,a,b,*args):
    return rod(at(p,a),at(p,b),*args)

def cham(w,f,c):
    for q in (c,c/2,c/4):
        try:
            return w.faces(f).edges("not %CIRCLE").chamfer(q)
        except Exception:
            continue
    return w

def fil(w,sel,r):
    for q in (r,r/2,r/4):
        try:
            return w.edges(sel).fillet(q)
        except Exception:
            continue
    return w

def box(x,y,z,p,r=0,c=0):
    w=WP("XY").box(x,y,z)
    if r:
        w=fil(w,"|Z",r)
    if c:
        w=cham(cham(w,">Z",c),"<Z",c)
    return w.translate(p).val()

def slot(l,w,t,x=0,y=0):
    return WP("XZ").slot2D(l,w).extrude(t).translate((x,y+t/2,0)).val()

def polar(p,r,a):
    return (p[0]+r*cos(a),0,p[2]+r*sin(a))

def window(r,R,a):
    w=W(lat([(r,-3),(R,-3),(R,3),(r,3)],a))
    return fil(w,"|Y",3).val()

def hose(points,r):
    q=[rod(a,b,r) for a,b in zip(points,points[1:])]
    return W(C(q[::2])).union(C(q[1::2])).val()

B=(P["bx"],0,P["bz"])
S=(P["sx"],0,P["sz"])
H=(P["hx"],0,P["hz"])
A=(P["ax"],0,P["az"])
R=(-P["base"]/2,0,0)
F=(P["base"]/2,0,0)
su=unit(sub(S,B))
hu=unit(sub(A,H))
hv=(hu[2],0,-hu[0])
ha=deg(math.atan2(hu[0],hu[2]))
T=go(S,su,-38)
t=P["t"]
bb=P["bbWidth"]/2
dy=P["dropY"]
dh=dy-P["rearOLD"]/2

# Hollow Welded Frame and Axle Bores
f0=[rod(B,S,P["seatR"]),rod(H,A,P["headR"],0,.7)]
bores=[rod(go(B,su,20),go(S,su,2),P["seatR"]-t),
       rod(go(H,hu,-2),go(A,hu,2),P["headR"]-t),
       yy(B,-bb-1,bb+1,18)]
cs,ss=[],[]
for s in sg:
    y=s*dy
    f0.append(yy(R,y-dh,y+dh,19,0,.6))
    bores.append(yy(R,y-dh-1,y+dh+1,6.1))
    for a,r,g in [(at(B,s*24),P["chainstayR"],cs),
                  (at(T,s*13),P["seatstayR"],ss)]:
        b=at(R,y)
        b=go(b,unit(sub(a,b)),12)
        g.append(rod(a,b,r,r-t))
fr=W(C(f0)).union(yy(B,-bb,bb,P["bbR"],0,.8))
fr=fr.union(C([
    rod(T,go(A,hu,-27),P["topR"],P["topR"]-t),
    rod(B,go(H,hu,25),P["downR"],P["downR"]-t)]))
fr=fr.union(C(cs)).union(C(ss)).cut(C(bores))
frameItems=[fr.val(),rod(go(S,su,-14),S,20.5,17.05,.5)]
for s in sg:
    frameItems.append(yy(B,s*(bb-10),s*bb,17.95,11.05,.4))
    frameItems.append(yy(B,s*bb,s*44.5,21,11.05,.6))
frame=C(frameItems)

# The local fork axis aligns with the head tube axis.
fz=dot(sub(H,F),hu)
fx=dot(sub(H,F),hv)
ct=P["crownT"]
cz=fz-P["crownOffset"]
ly=P["legY"]
lr=P["legR"]
ir=P["innerR"]
seal=P["seal"]

def fork(s):
    return rot(s,ha).translate(F)

leg=W(rod((0,0,13),(0,0,seal),lr,0,.7))
leg=leg.union(yy(O,-15,15,19,0,.7))
leg=leg.union(rod((0,0,262),(0,0,seal),23,0,.6))
leg=leg.union(box(24,22,22,(30,0,270),3))
leg=leg.cut(C([yy(O,-16,16,6.1),rod((0,0,27),(0,0,seal+1),17)])).val()
lo,up=[],[]
for s in sg:
    y=s*ly
    lo.append(leg.translate((0,y,0)))
    lo.append(rod((0,y,seal),(0,y,seal+4),20.8,ir+.05,.4))
    up.append(rod((0,y,221),(0,y,cz+ct/2),ir,14.5,.3))
    lo.append(rod((0,y,cz+ct/2),(0,y,cz+ct/2+5),17,0,.7))
    lo.append(rod((0,y,cz+ct/2+5),(0,y,cz+ct/2+9),11,3,.5))
arch=WP("XY").polyline([(24,58),(42,58),(42,76),(24,76)]).close()
lo.append(arch.revolve(180,(0,0),(1,0)).translate((0,0,281)).val())
outline=[(fx-24,-19),(-22,-86),(21,-86),(21,-47),
         (fx+23,-12),(fx+23,12),(21,47),(21,86),(-22,86),(fx-24,19)]
cw=WP("XY").polyline(outline).close().extrude(ct)
cw=cham(cham(fil(cw,"|Z",5),">Z",.8),"<Z",.8)
tools=[rod((fx,0,-1),(fx,0,ct+1),14.25)]
for s in sg:
    tools.append(rod((0,s*ly,-1),(0,s*ly,ct+1),ir+.05))
    tools.append(WP("XY").slot2D(23,9,52*s).extrude(ct+2)
                 .translate((-28,40*s,-1)).val())
lo.append(cw.cut(C(tools)).translate((0,0,cz-ct/2)).val())
low=[fork(C(lo))]
steer=go(A,hu,P["rise"]+20)
upper=[fork(C(up)),rod(go(H,hu,-P["crownOffset"]-ct/2),steer,14.2,12.7,.4)]
for a,b,r in [(-19.5,0,25.8),(0,8,25.1)]:
    low.append(rod(go(H,hu,a),go(H,hu,b),r,14.25,.5))
for a,b,r in [(-8,0,25.1),(0,6,26),(6,18,20.5)]:
    low.append(rod(go(A,hu,a),go(A,hu,b),r,14.25,.5))

# Hollow Casing and Staggered Tread
wr=P["inch"]*25.4/2
tr=P["tire"]
m=wr-tr-P["tread"]
ro=m-tr+1.5
ri=ro-P["rimDepth"]
rh=P["rimWidth"]/2
rw=P["rimWall"]
env=cq.Solid.makeTorus(m,tr,V(*O),V(*Y))
air=cq.Solid.makeTorus(m,tr-P["tireWall"],V(*O),V(*Y))
rub=W(env).cut(air).cut(yy(O,-30,30,ro)).val()
kn=[lat([(wr-6,-5.5),(wr-.7,-5.5),(wr,-4.8),
         (wr,4.8),(wr-.7,5.5),(wr-6,5.5)],2.1)]
for s in sg:
    p=[(m+14,s*8),(m+24.5,s*8),(m+19,s*17),(m+14,s*17)]
    kn.append(rot(lat(p,2.1),2.5))
knob=cut(C(kn),[env])
tire=C([rub]+[rot(knob,360*i/P["blocks"]) for i in range(P["blocks"])])
tires=C([tire.translate(R),tire.translate(F)])

# Double-Wall Rims and Hollow Hubs
rim=lat([(ri,-7),(ri+11,-rh),(ro-.8,-rh),(ro,1-rh),
         (ro,rh-1),(ro-.8,rh),(ri+11,rh),(ri,7)])
void=lat([(ri+rw,-6),(ri+11.5,rw-rh),(ro-rw,rw-rh),
          (ro-rw,rh-rw),(ri+11.5,rh-rw),(ri+rw,6)])
rim=cut(rim,[void])
wheels=[]
metals=[]
brakes=[]
ends=[]
dt=P["discT"]
disc=yy(O,-dt/2,dt/2,P["disc"],18.05,.3)
win=window(31.5,62,44)
holes=[]
for i in range(6):
    holes.append(rot(win,60*i+8))
    holes.append(yy(polar(O,24,i*pi/3),-2,2,2.75))
for i in range(30):
    holes.append(yy(polar(O,69+5*(i%2),i*pi/15+.05),-2,2,3))
disc=cut(disc,holes)

# Caliper Slots, Pads and Bolts
cal=box(46,26,40,(0,0,83),5,.7)
cal=cut(cal,[box(50,5.6,24,(0,0,70.5))]+
        [yy((s*10.5,0,92.5),-15,15,2.75) for s in sg])
calSet=[cal]
for s in sg:
    p=(s*10.5,0,92.5)
    calSet.extend([box(29,1.6,13,(0,s*2,72.8),.5),
                   yy(p,-13,13,2.5),yy(p,13,16,4.4,1.7,.3)])

for c,e,l,h,d,ang,da,pr in [
    (R,P["rearOLD"]/2,-21,36,P["rearDisc"],10,33.48,10),
    (F,P["frontOLD"]/2,-32,28,P["frontDisc"],-62,40.2,21)]:
    profile=[(6.1,-e),(10.5,-e),(10.5,6-e),(16,6-e),
             (16,l-4),(14,l-4)]
    for y in (l,h):
        profile.extend([(14,y-2.5),(25,y-2.5),(26,y-1.5),
                        (26,y+1.5),(25,y+2.5),(14,y+2.5)])
    profile.extend([(14,d-5.9),(29,d-5.9),(29.5,d-5.4),
                    (29.5,d-.9),(18,d-.9),(18,d+.9),
                    (10.5,d+.9),(10.5,e),(6.1,e)])
    wheels.extend([rim.translate(c),lat(profile).translate(c)])
    for i in range(P["N"]):
        s=1 if i%2 else -1
        q=1 if (i//2)%2 else -1
        a=2*pi*i/P["N"]
        p0=at(polar(c,26,a+q*pi/4),(l if s<0 else h)+q)
        p1=at(polar(c,ri,a),2.25*s)
        p2=go(p1,unit(sub(p0,p1)),10.5)
        metals.extend([rod(p0,p2,P["spoke"]/2),rod(p2,p1,1.75)])
    y0,y1=(-93,85) if c==R else (-80,80)
    metals.extend([yy(c,y0,y1,6,4.1,.3),
                   yy(c,y0-3,y0,9.5,4.1,.4),
                   yy(c,y1,y1+3,9.5,4.1,.4),
                   disc.translate(at(c,d))])
    for i in range(6):
        p=polar(c,24,i*pi/3)
        metals.extend([yy(p,d-.9,d+.9,2.5),yy(p,d+.9,d+3.7,4.3,1.7,.3)])
    a=rad(da)
    x0=(75*sin(a)-pr)/cos(a)
    x1=(94*sin(a)-pr)/cos(a)
    mt=WP("XZ").polyline([(23,75),(x0,75),(x1,94),(23,94)]).close()
    mt=mt.extrude(18).translate((0,26,0)).val()
    bolt=(30,0,85)
    mt=cut(mt,[yy(bolt,7,27,3.3)])
    ca=C(calSet+[mt,yy(bolt,8,26,3),yy(bolt,26,29.5,5.3,2,.4)])
    brakes.append(rot(ca,ang).translate(at(c,d)))
    ends.append(at(polar(c,103,rad(90-ang)),d+6))

# Cranks, BB and Openwork Pedals
drive=[]
gears=[yy(B,-73.5,73.5,11,7,.4)]
cr=P["crank"]
arm=cham(cham(W(slot(cr+32,32,17,cr/2)),">Y",.8),"<Y",.8).val()
arm=cut(arm,[yy(O,-10,10,11.05),yy((cr,0,0),-10,10,7.05),
             slot(119,16,5.2,cr/2,-6),slot(119,16,5.2,cr/2,6)])
pl,pw,pt=P["pedalL"],P["pedalW"],P["pedalT"]
ped=box(pl,pw,pt,O,6,.8)
tools=[yy(O,-pw/2-1,pw/2+1,7.05)]
for s in sg:
    tools.append(WP("XY").slot2D(77,28,90).extrude(pt+2)
                 .translate((24.5*s,0,-pt/2-1)).val())
ped=cut(ped,tools)
studs=[rod((x,y,s*pt/2),(x,y,s*(pt/2+2.4)),2)
       for x in (-43,43) for y in (-34,0,34) for s in sg]
ped=C([ped]+studs)
for s in sg:
    a=P["crankAngle"]+(180 if s>0 else 0)
    p=polar(B,cr,-rad(a))
    drive.extend([rot(arm,a).translate(at(B,65*s)),
                  ped.translate(at(p,s*(78.5+pw/2))),
                  yy(p,73.5*s,78.5*s,10,7.05,.4),
                  yy(B,44.5*s,56.5*s,15,11.05,.4)])
    gears.append(yy(p,56.5*s,(78.5+pw)*s,7,3,.3))

# 1x Chainring and 8-Speed Cassette
pitch=P["pitch"]
cy=-P["chainLine"]
teeth=[int(x) for x in P["teeth"].split(",")]
rr=P["roller"]

def radius(n):
    return pitch/(2*sin(pi/n))

rf=radius(P["frontTeeth"])
rear=radius(teeth[P["selected"]-1])
jr=radius(10)
rt=rf-rr
ring=yy(O,-1.4,1.4,rt,15.05,.35)
win=window(24,52,50)
tools=[]
for i in range(5):
    p=polar(O,43,2*pi*i/5)
    tools.extend([rot(win,72*i+11),yy(p,-2,2,3.3)])
    p=go(B,p,1)
    gears.extend([yy(p,cy-1.4,cy+1.4,3),yy(p,cy-3.2,cy-1.4,4.3,1.8,.2)])
for i in range(P["frontTeeth"]):
    p=polar(O,rt+.8,2*pi*i/P["frontTeeth"])
    tools.append(yy(p,-2,2,2.25))
gears.append(cut(ring,tools).translate(at(B,cy)))
ys=[cy+(i-P["selected"]+1)*P["cogPitch"] for i in range(P["cogs"])]
cass=[yy(R,y-.925,y+.925,radius(n)-rr,16.05,.25)
      for y,n in zip(ys,teeth)]
tools=[yy(polar(R,32,i*pi/4+.2),ys[4]-1.2,ys[-1]+1.2,3.8)
       for i in range(8)]
gears.append(cut(C(cass),tools))
for a,b in zip(ys,ys[1:]):
    gears.append(yy(R,a+.925,b-.925,18,16.05,.2))
gears.extend([yy(R,-64,ys[0]-.925,18,16.05,.2),
              yy(R,ys[-1]+.925,-25,19,16.05,.2)])

# Rear Mech and Tension Pulley
G=(R[0]-9,0,-59)
J=(R[0]+2,0,-148)
pulley=yy(O,-1.4,1.4,jr-rr,4.05,.25)
pulley=cut(pulley,[yy(polar(O,10.3,i*2*pi/5),-2,2,2.7) for i in range(5)])
for p in (G,J):
    gears.append(pulley.translate(at(p,cy)))
    drive.append(yy(p,cy-6.6,cy+6.6,4))
    for s in sg:
        drive.append(yy(p,cy+s*1.4,cy+s*4,6,4.05,.2))

def strap(a,b,w,t,y,r1,r2):
    d=sub(b,a)
    l=norm(d)
    g=slot(l+w,w,t,l/2)
    g=cut(g,[yy(O,-t,t,r1),yy((l,0,0),-t,t,r2)])
    return rot(g,deg(math.atan2(-d[2],d[0]))).translate(at(a,y))

for s in sg:
    drive.append(strap(G,J,18,2.6,cy+5.3*s,4.05,4.05))
drive.extend([strap(R,G,24,8,-89,6.1,4.05),
              yy(G,-85,cy-6.6,12,4.05,.6),yy(G,-93,cy-6.6,4)])

# Signed common tangents to the pitch circles form a closed chain path.
cir=[(B,rf),(R,rear),(G,-jr),(J,jr)]
angles=[]
for i,(c,r) in enumerate(cir):
    q,k=cir[(i+1)%4]
    d=sub(q,c)
    angles.append(math.atan2(d[2],d[0])+math.asin((r-k)/norm(d))-pi/2)
path=[]
for i,(c,r) in enumerate(cir):
    a=angles[i-1]
    b=angles[i]
    sweep=(b-a)%(2*pi if r>0 else -2*pi)
    path.append((abs(r*sweep),c,r,a,sweep))
    q,k=cir[(i+1)%4]
    p0,p1=polar(c,r,b),polar(q,k,b)
    path.append((norm(sub(p1,p0)),p0,0,p1,0))
cl=sum(x[0] for x in path)
count=2*round(cl/(2*pitch))
step=cl/count

def chainPoint(v):
    for l,c,r,a,s in path:
        if v<=l:
            return polar(c,r,a+s*v/l) if r else go(c,sub(a,c),v/l)
        v-=l
    return polar(B,rf,angles[-1])

pts=[chainPoint(i*step) for i in range(count)]
th=P["plate"]
span=P["chainWidth"]-4*th
plate=slot(step+7.8,7.8,th)
links=[]
for i,p in enumerate(pts):
    q=pts[(i+1)%count]
    d=sub(q,p)
    mid=go(p,d,.5)
    g=rot(plate,deg(math.atan2(-d[2],d[0])))
    off=span/2+th/2+(i%2)*th
    links.extend([g.translate(at(mid,cy-off)),g.translate(at(mid,cy+off)),
                  yy(p,cy-span/2,cy+span/2,rr)])
chain=C(links)

# Hollow Tapered Bar, Stem, Grips
cock=[]
soft=[]
sc=go(A,hu,P["rise"])
bc=go(sc,hv,P["stem"])
bh=P["bar"]/2
bar=[(9.1,-bh),(10.5,-bh),(11.1,.6-bh),(11.1,-145),
     (15.9,-75),(15.9,75),(11.1,145),(11.1,bh-.6),
     (10.5,bh),(9.1,bh),(9.1,145),(13.9,75),
     (13.9,-75),(9.1,-145)]
cock.append(lat(bar).translate(bc))
st=box(125,42,40,(41.5,0,0),5,.7)
tools=[rod((0,0,-21),(0,0,21),14.25),
       yy((P["stem"],0,0),-22,22,15.95),
       WP("XY").slot2D(29,17).extrude(42).translate((39,0,-21)).val()]
for s in sg:
    tools.append(rod((100.5,s*12,-21),(100.5,s*12,21),2.25))
cock.extend([rot(cut(st,tools),ha).translate(sc),
             rod(steer,go(steer,hu,4),18,3.3,.5)])
gl=P["grip"]
gp=[(11.15,0),(16,0),(17.2,1.2),(17.2,4),(16.1,5)]
for i in range(12):
    a=7+9*i
    gp.extend([(16.1,a),(15.2,a+.8),(15.2,a+2.3),(16.1,a+3.1)])
gp.extend([(16.1,gl-5),(17,gl-4),(17,gl-1),(16,gl),(11.15,gl)])
starts=[]
for s in sg:
    grip=lat(gp)
    if s<0:
        grip=grip.rotate(O,X,180)
    soft.extend([grip.translate(at(bc,s*(bh-gl))),
                 yy(bc,s*bh,s*(bh+3),15.8,3,.4)])
    y=195*s
    brakes.append(yy(bc,y-8,y+8,17,11.15,.5))
    p=go(at(bc,y),X,32)
    master=box(32,20,21,go(p,Z,-5),4,.6)
    brakes.append(cut(master,[yy(bc,y-12,y+12,17.05)]))
    x,z=bc[0],bc[2]
    brakes.append(hose([(x+45,y,z-9),(x+63,238*s,z-18),
                        (x+54,295*s,z-20)],4.8))
    starts.append((x+32,185*s,z-5))
brakes.append(hose([starts[0],(475,-90,462),(435,47,442),
                    (278,34,480),(-215,44,343),(-393,73,188),
                    (-482,86,124),ends[0]],2.25))
brakes.append(hose([starts[1],(491,123,502),(487,98,351),
                    (451,95,220),(442,91,95),ends[1]],2.25))

# Seat Tube, Saddle Rails and Slot
pe=go(S,su,P["post"])
cock.append(rod(go(S,su,-85),pe,15.1,13.1,.4))
head=box(44,56,22,go(pe,Z,6.5),5,.7)
cock.append(cut(head,[rod(go(pe,su,-30),pe,15.15)]))
x,z=pe[0],pe[2]+22
for s in sg:
    cock.append(rod((x-85,19*s,z),(x+81,19*s,z),4.5,2,.3))
outline=[(-132,-37),(-106,-68),(-58,-74),(-23,-65),
         (34,-30),(117,-21),(137,-12),(137,12),(117,21),
         (34,30),(-23,65),(-58,74),(-106,68),(-132,37)]
outline=[(a*P["saddleL"]/269,b*P["saddleW"]/148) for a,b in outline]
seat=WP("XY").polyline(outline).close().extrude(32)
seat=fil(seat,"|Z",10)
seat=cham(cham(seat,">Z",5),"<Z",3)
relief=WP("XY").slot2D(108,17).extrude(34).translate((-10,0,-1)).val()
soft.append(seat.cut(relief).translate((x,0,z+4.5)).val())

PARTS={
    "Aluminum Alloy Frame":frame,
    "Fork Lowers and Crown":C(low),
    "Fork Stanchions and Steerer":C(upper),
    "Off-Road Tires":tires,
    "Rims and Hubs":C(wheels),
    "Spokes, Axles and Rotors":C(metals),
    "Brake Calipers and Hoses":C(brakes),
    "Cranks, Pedals and Rear Mech":C(drive),
    "Chainring, Cassette and Spindle":C(gears),
    "Drive Chain":chain,
    "Flat Bar, Stem and Seat Tube":C(cock),
    "Saddle and Grips":C(soft)
}
MATERIALS={
    "Aluminum Alloy Frame":"anodized",
    "Fork Lowers and Crown":"aluminumCast",
    "Fork Stanchions and Steerer":"steel",
    "Off-Road Tires":"rubber",
    "Rims and Hubs":"anodized",
    "Spokes, Axles and Rotors":"steel",
    "Brake Calipers and Hoses":"steelDark",
    "Cranks, Pedals and Rear Mech":"anodized",
    "Chainring, Cassette and Spindle":"steelDark",
    "Drive Chain":"brass",
    "Flat Bar, Stem and Seat Tube":"anodized",
    "Saddle and Grips":"polymer"
}
DENSITIES={
    "Fork Stanchions and Steerer":P["steel"],
    "Off-Road Tires":P["rubber"],
    "Spokes, Axles and Rotors":P["steel"],
    "Brake Calipers and Hoses":P["brakeRho"],
    "Chainring, Cassette and Spindle":P["steel"],
    "Drive Chain":P["steel"],
    "Saddle and Grips":P["seatRho"]
}
result=C(PARTS.values())
METRICS=[
    {"label":"Wheel Center Spacing","value":round(norm(sub(F,R)),2),"unit":"mm","note":"Distance between front and rear wheel centers"},
    {"label":"Head Tube Angle","value":round(90+ha,2),"unit":"°","note":"Acute angle relative to the horizontal plane"},
    {"label":"Chain Pitch Line Length","value":round(cl,2),"unit":"mm","note":"Includes the chainring, cassette and both rear mech pulleys"},
    {"label":"Chain Link Count","value":round(float(count),2),"unit":"links","note":"Rounded to the nearest even number using the nominal pitch"},
    {"label":"Gear Ratio Range","value":round(100*max(teeth)/min(teeth),2),"unit":"%","note":"1x Chainring, 8-Speed Cassette"}
]
