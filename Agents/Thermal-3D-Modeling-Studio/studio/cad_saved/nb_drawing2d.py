import cadquery as cq
import math

P = {
    "w": 62.0, "d": 58.0, "h": 7.0,
    "R": 6.0, "t": 0.8,
    "ow": 44.0, "oh": 5.2, "tol": 0.2,
    "x": 28.0, "z": 31.0,
    "di": 32.0, "od": 48.0, "hub": 15.0, "n": 41,
    "e": 9.0, "et": 1.2, "bore": 2.5,
    "hole1X": -4.5, "hole1Z": 49.0,
    "hole2X": -4.5, "hole2Z": 9.0,
    "hole3X": 46.0, "hole3Z": -4.5,
    "gap": 0.3, "web": 0.4,
    "root": 18.0, "bt": 0.35, "turn": 16.0,
    "ch": 0.2,
    "label": 11.0, "film": 0.06,
    "labelDepth": 0.3, "labelClearance": 0.1,
    "rs": 7.90, "rp": 1.40
}

NAME = "笔记本离心风扇"
DENSITY = P["rp"]

# 主视图以壳体左上角为尺寸基准，向右及向下为正。
# 实体坐标转换：X=x，Y=d-z，Z为轴向高度，底面Z=0。
# 侧视图从负Y方向观察，右侧A向图从正X方向观察。
W, D, H = P["w"], P["d"], P["h"]
T, R = P["t"], P["R"]
CX, CY = P["x"], D - P["z"]
N = int(P["n"])
gap, web = P["gap"], P["web"]
eps = P["tol"]
ch = P["ch"]

axis0 = (0, 0, 0)
axisZ = (0, 0, 1)

holes = [
    (P["hole1X"], D - P["hole1Z"]),
    (P["hole2X"], D - P["hole2Z"]),
    (P["hole3X"], D - P["hole3Z"])
]

ri = P["root"] / 2
ro = P["od"] / 2
rh = P["hub"] / 2
diskBottom = T + gap
bladeBottom = diskBottom + web
bladeTop = H - T - gap
bladeHeight = bladeTop - bladeBottom
innerHeight = H - 2 * T

assert 0 < T < R
assert bladeHeight > 0
assert 0 < rh < ri < ro
assert P["oh"] <= innerHeight
assert P["ow"] <= D - 2 * R
assert min(CX, W - CX, CY, D - CY) > ro + T
assert P["labelDepth"] > P["film"]
assert P["label"] / 2 + P["labelClearance"] < rh - ch


def soft_chamfer(part, face_selector, size, edge_selector="not %CIRCLE"):
    for amount in (size, size / 2, size / 4):
        try:
            return part.faces(face_selector).edges(edge_selector).chamfer(amount)
        except Exception:
            continue
    return part


def rounded_block(length, width, height, radius):
    block = cq.Workplane("XY").box(length, width, height)
    return block.edges("|Z").fillet(radius)


# 一、下壳：0.8毫米底板与等厚周壁一体成形。
# 外轮廓保持62×58及R6，内腔采用同心偏置圆角。
shellHeight = H - T
body = rounded_block(W, D, shellHeight, R)
body = body.translate((W / 2, D / 2, shellHeight / 2))

# 三个贴底安装耳，圆头宽9，厚1.2，真实直径2.5通孔。
# 耳根伸入壳体轮廓，随后统一切除内腔，避免侵入叶轮空间。
neck = P["e"] / 2 + T
ear = (
    cq.Workplane("XY")
    .slot2D(P["e"] + neck, P["e"])
    .extrude(P["et"])
)
ear = (
    ear.faces(">Z")
    .workplane()
    .pushPoints([(-neck / 2, 0)])
    .hole(P["bore"])
)
ear = ear.translate((neck / 2, 0, 0))

earSolids = []
for i, (hx, hy) in enumerate(holes):
    tab = ear if i < 2 else ear.rotate(axis0, axisZ, -90)
    earSolids.append(tab.translate((hx, hy, 0)).val())

body = body.union(cq.Compound.makeCompound(earSolids))
body = soft_chamfer(body, "<Z", ch)

# 内腔贯通至上盖配合面，保留底板和四周真实壁厚。
cavity = rounded_block(
    W - 2 * T,
    D - 2 * T,
    innerHeight + eps,
    R - T
)
cavity = cavity.translate((
    W / 2,
    D / 2,
    T + (innerHeight + eps) / 2
))

# A向出风口：按44×5.2净尺寸，假设在右侧壁居中。
# 开口上下各保留0.1毫米附加唇边。
outlet = (
    cq.Workplane("XY")
    .box(T + 2 * eps, P["ow"], P["oh"])
    .translate((W - T / 2, D / 2, H / 2))
)
airTool = cavity.union(outlet)
body = body.cut(airTool)

# 二、金属上盖：0.8毫米薄板、R6外形及真实轴向进风孔。
cover = rounded_block(W, D, T, R)
cover = soft_chamfer(cover, ">Z", ch)
cover = (
    cover.faces(">Z")
    .workplane()
    .pushPoints([(CX - W / 2, CY - D / 2)])
    .cskHole(P["di"], P["di"] + 2 * ch, 90)
)
cover = cover.translate((W / 2, D / 2, H - T / 2))

# 三、轮盘和轮毂：下方留0.3毫米轴向间隙。
# 轮盘外径48，厚0.4；轮毂外径15。
disk = (
    cq.Workplane("XY")
    .circle(ro)
    .extrude(web)
    .translate((CX, CY, diskBottom))
)

hub = cq.Workplane("XY").circle(rh).extrude(bladeHeight)
hub = soft_chamfer(hub, ">Z", ch, "%CIRCLE")
hub = hub.translate((CX, CY, bladeBottom))

# 轮毂顶面加工浅圆形铭牌凹区，膜片实际坐落于凹区底面。
seatRadius = P["label"] / 2 + P["labelClearance"]
seatBottom = bladeTop - P["labelDepth"]
seatTool = (
    cq.Workplane("XY")
    .circle(seatRadius)
    .extrude(P["labelDepth"] + eps)
    .translate((CX, CY, seatBottom))
)
hub = hub.cut(seatTool)
rotorBase = disk.union(hub)

label = (
    cq.Workplane("XY")
    .circle(P["label"] / 2)
    .extrude(P["film"])
    .translate((CX, CY, seatBottom))
)

# 四、41片前弯叶片。
# 假定叶根中心线从半径9处沿径向出发，
# 叶尖中心线位于半径24处，沿正转方向前移16度。
# 通过指定两端点及叶根切向求出真实圆弧半径。
# 用矩形截面旋转生成等厚圆弧叶片，非折线拟合。
phase = math.radians(P["turn"])
tipX = ro * math.cos(phase)
tipY = ro * math.sin(phase)
dx = tipX - ri
dy = tipY
curveRadius = (dx * dx + dy * dy) / (2 * dy)
arcRadians = 2 * math.atan2(dy, dx)
arcDegrees = math.degrees(arcRadians)
halfBlade = P["bt"] / 2

assert curveRadius > halfBlade
assert 2 * math.pi * ri / N > P["bt"]

# 两端先延长，再以同轴圆柱裁切，确保叶根及叶尖包络精确。
extension = P["bt"] + eps
extraAngle = math.degrees(extension / curveRadius)
profile = [
    (curveRadius - halfBlade, bladeBottom),
    (curveRadius + halfBlade, bladeBottom),
    (curveRadius + halfBlade, bladeTop),
    (curveRadius - halfBlade, bladeTop)
]

bladeBlank = (
    cq.Workplane("XZ")
    .polyline(profile)
    .close()
    .revolve(arcDegrees + 2 * extraAngle, (0, 0), (0, 1))
    .rotate(axis0, axisZ, -90 - extraAngle)
    .translate((ri, curveRadius, 0))
)

trimHeight = bladeHeight + 2 * eps
rootTrim = cq.Solid.makeCylinder(
    ri,
    trimHeight,
    cq.Vector(0, 0, bladeBottom - eps)
)
rootTrim = rootTrim.rotate(axis0, axisZ, 90)

tipTrim = (
    cq.Workplane("XY")
    .circle(ro + 2 * extension)
    .circle(ro)
    .extrude(trimHeight)
    .translate((0, 0, bladeBottom - eps))
)

trimTools = cq.Compound.makeCompound([rootTrim, tipTrim.val()])
bladeMaster = bladeBlank.cut(trimTools).val()

# 完整保留41片，不逐片布尔合并。
# 每片底面与轮盘上表面精确贴合，无体积重叠。
bladeSolids = [
    bladeMaster.rotate(axis0, axisZ, i * 360.0 / N)
    .translate((CX, CY, 0))
    for i in range(N)
]
blades = cq.Compound.makeCompound(bladeSolids)

# 五、装配与材料。
# 下壳、安装耳及叶轮假设为工程塑料，上盖假设为不锈钢。
# 未建模电机、轴承、线束和蜗舌，不计入实体质量。
PARTS = {
    "下壳及安装耳": body.val(),
    "进风上盖": cover.val(),
    "轮盘及轮毂": rotorBase.val(),
    "前弯叶片组": blades,
    "轮毂铭牌": label.val()
}

MATERIALS = {
    "下壳及安装耳": "polymer",
    "进风上盖": "steel",
    "轮盘及轮毂": "polymer",
    "前弯叶片组": "polymer",
    "轮毂铭牌": "polymerLight"
}

DENSITIES = {
    "下壳及安装耳": P["rp"],
    "进风上盖": P["rs"],
    "轮盘及轮毂": P["rp"],
    "前弯叶片组": P["rp"],
    "轮毂铭牌": P["rp"]
}

result = cq.Compound.makeCompound(list(PARTS.values()))

METRICS = [
    {
        "label": "进风孔径",
        "value": round(P["di"], 2),
        "unit": "mm",
        "note": f"主视图，孔心距壳体左边{P['x']:g}、上边{P['z']:g}毫米"
    },
    {
        "label": "出风口净面积",
        "value": round(P["ow"] * P["oh"], 2),
        "unit": "mm²",
        "note": f"右侧A向，净宽{P['ow']:g}、净高{P['oh']:g}毫米，假设居中"
    },
    {
        "label": "叶轮外径",
        "value": round(P["od"], 2),
        "unit": "mm",
        "note": f"{N}片前弯叶片，轮毂直径{P['hub']:g}、估计叶根直径{P['root']:g}毫米"
    },
    {
        "label": "叶片轴向高度",
        "value": round(bladeHeight, 2),
        "unit": "mm",
        "note": f"上下板各厚{T:g}，轮盘厚{web:g}，上下间隙各{gap:g}毫米，均按假设计算"
    },
    {
        "label": "安装耳孔径",
        "value": round(P["bore"], 2),
        "unit": "mm",
        "note": f"共{len(holes)}处通孔，耳宽{P['e']:g}、厚{P['et']:g}毫米，孔心按原图参数定位"
    }
]
