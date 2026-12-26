import cadquery as cq
import math
# 2D 图纸 / 照片 → 3D（笔记本）—— 轨 B 参考脚本：2026-12-13 线上「生成 STEP」由 GPT-6.2 按示例图纸 NBFAN-DEMO-01 写出（任务 d8223140b7d8），
# 即演示文稿 2D 图纸页那一次的脚本；除这两行注释外与原输出逐字相同。

P = {
    "w":62, "d":58, "h":7, "r":6, "wall":0.8, "cx":28, "cy":31,
    "inlet":32, "rotor":48, "hub":15, "count":41, "outW":44, "outH":5.2,
    "ear":9, "earH":1.2, "hole":2.5, "ear1X":-4.5, "ear1Y":49,
    "ear2X":-4.5, "ear2Y":9, "ear3X":46, "ear3Y":-4.5,
    "lid":0.45, "disk":0.45, "gap":0.25, "bladeH":4.65, "bladeT":0.38,
    "innerR":9, "sweep":0.23, "tol":0.2, "arcAngle":42, "bridge":1.0,
    "edgeBreak":0.12, "density":1.40
}
NAME = "笔记本离心风扇"
DENSITY = P["density"]
w,d,h,t = P["w"],P["d"],P["h"],P["wall"]
cx,cy = P["cx"],P["cy"]
top = h-P["lid"]

def rounded(width, depth, height, radius, z):
    return (cq.Workplane("XY").box(width,depth,height).edges("|Z").fillet(radius)
            .translate((w/2,d/2,z+height/2)))

body = rounded(w,d,top,P["r"],0)
body = body.cut(rounded(w-2*t,d-2*t,top,P["r"]-t,t))
vent = cq.Workplane("XY").box(4*t,P["outW"],P["outH"]).translate((w,d/2,h/2))
body = body.cut(vent)

ears = [(P["ear1X"],P["ear1Y"]), (P["ear2X"],P["ear2Y"]),
        (P["ear3X"],P["ear3Y"])]
er = P["ear"]/2
eh = P["earH"]
for x,y in ears:
    pad = cq.Workplane("XY").circle(er).extrude(eh).translate((x,y,0))
    reach = er + min(t,P["bridge"])
    if x < 0:
        tab = cq.Workplane("XY").box(reach,2*er,eh).translate((x+reach/2,y,eh/2))
    else:
        tab = cq.Workplane("XY").box(2*er,reach,eh).translate((x,y+reach/2,eh/2))
    body = body.union(pad.union(tab))
body = body.cut(cq.Workplane("XY").pushPoints(ears).circle(P["hole"]/2).extrude(eh+1))

lid = rounded(w,d,P["lid"],P["r"],top)
inlet = (cq.Workplane("XY").circle(P["inlet"]/2).extrude(h+1)
         .translate((cx,cy,0)))
lid = lid.cut(inlet)
# 进风唇口微倒角；按半径选择，避开外轮廓圆角。
lip = cq.selectors.RadiusNthSelector(-1)
lid = lid.faces(">Z").edges("%CIRCLE").edges(lip).chamfer(P["edgeBreak"])

diskZ = t + P["gap"]
bladeZ = diskZ + P["disk"]
def round_part(radius,height,z):
    return cq.Workplane("XY").circle(radius).extrude(height).translate((cx,cy,z))
disk = round_part(P["rotor"]/2,P["disk"],diskZ)
hub = round_part(P["hub"]/2,P["bladeH"],bladeZ)
hub = hub.faces(">Z").edges().chamfer(P["edgeBreak"])

# 以根部与尖部为弦端点，按假设的圆心角求曲率中心。
ri = P["innerR"]
ro = (P["rotor"]-P["bladeT"])/2
ax,ay = ri,0
bx,by = ro*math.cos(P["sweep"]),ro*math.sin(P["sweep"])
dx,dy = bx-ax,by-ay
angle = math.radians(P["arcAngle"])
k = 0.5/math.tan(angle/2)
ox,oy = (ax+bx)/2-dy*k,(ay+by)/2+dx*k
radius = math.hypot(ax-ox,ay-oy)
a0 = math.degrees(math.atan2(ay-oy,ax-ox))
half = P["bladeT"]/2
profile = [(radius-half,0),(radius+half,0),
           (radius+half,P["bladeH"]),(radius-half,P["bladeH"])]
blade = (cq.Workplane("XZ").polyline(profile).close()
         .revolve(P["arcAngle"],(0,0),(0,1))
         .rotate((0,0,0),(0,0,1),a0).translate((ox,oy,bladeZ)))
blades = cq.Compound.makeCompound([
    blade.rotate((0,0,0),(0,0,1),360*i/P["count"]).translate((cx,cy,0)).val()
    for i in range(P["count"])
])
PARTS = {"带耳底壳":body.val(), "进风上盖":lid.val(), "叶轮底盘":disk.val(),
         "轮毂":hub.val(), "弧形叶片组":blades}
MATERIALS = {name:"polymer" for name in PARTS}
result = cq.Compound.makeCompound(list(PARTS.values()))
METRICS = [
    {"label":"进风孔径","value":round(P["inlet"],2),"unit":"mm","note":"圆心距左边28、下边31"},
    {"label":"叶轮外径","value":round(P["rotor"],2),"unit":"mm","note":"轮毂直径15，底盘与进风孔同轴"},
    {"label":"壳壁厚度","value":round(t,2),"unit":"mm","note":"底壁与侧壁同厚；三耳孔径2.5"},
    {"label":"叶顶间隙","value":round(top-bladeZ-P["bladeH"],2),"unit":"mm","note":"由假设的盖厚、盘厚、底隙及叶高推算"},
    {"label":"未注公差","value":round(P["tol"],2),"unit":"mm","note":"按双向等值公差理解，实体采用名义尺寸"}
]
