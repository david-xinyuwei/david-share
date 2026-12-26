import cadquery as cq
import math

P = {
    # 图纸识别尺寸，单位 mm
    "D": 32,
    "h": 60,
    "d": 14,
    "o": 1.6,
    "J": 9.52,
    "L": 40,
    "H": 22,
    "l": 35,
    "A": 28,
    "k": 35,
    # 主视图估算顶台
    "U": 20,
    "a": 6,
    # 内部结构及制造假设
    "f": 4,
    "s": 8,
    "w": 0.8,
    "e": 2,
    "c": 0.3,
    "bodyFillet": 0.8,
    "coilFillet": 2.0,
    "endChamfer": 0.5,
    "seatLead": 1.2,
    "tubeStep": 0.2,
    "tubeStepLength": 0.9,
    "capDiameter": 22,
    "sealRadius": 9.0,
    "sealWidth": 2.0,
    "sealDepth": 1.6,
    "keyOffset": 4.5,
    "keyLength": 6.0,
    "keyWidth": 2.4,
    "keyDepth": 2.0,
    "keyClearance": 0.1,
    "toolOverrun": 1.0,
    # 密度，单位 g/cm³
    "rb": 8.50,
    "rc": 8.96,
    "rp": 1.40,
    "rs": 1.15,
}

DENSITY = P["rb"]
NAME = "电子膨胀阀阀体组件"

D, h, d, o = P["D"], P["h"], P["d"], P["o"]
J, L, H, l = P["J"], P["L"], P["H"], P["l"]
A, k, U, a = P["A"], P["k"], P["U"], P["a"]
f, s, w, e, c = P["f"], P["s"], P["w"], P["e"], P["c"]

R = D / 2
boreR = d / 2
throatR = o / 2
tubeR = J / 2
tubeInnerR = tubeR - w
tipR = tubeR - P["tubeStep"]
stepLength = P["tubeStepLength"]
capR = P["capDiameter"] / 2
capZ = h - f
seatZ = f + s
pad = P["toolOverrun"]
sealR = P["sealRadius"]
sealW = P["sealWidth"]
sealD = P["sealDepth"]

# 坐标定义：阀体底面 Z=0，侧管沿 +X，底管沿 -Z。
# 侧伸长度自阀体外圆切面计，底伸长度自阀体底面计。
assert tubeInnerR > 0
assert tipR > tubeInnerR
assert P["endChamfer"] < w
assert 0 < stepLength < min(e, f)
assert seatZ < H - tubeInnerR
assert H + tubeInnerR < capZ
assert throatR + P["seatLead"] < boreR
assert s > P["seatLead"] + c
assert boreR < sealR - sealW / 2
assert sealR + sealW / 2 < capR
assert capR < R
assert P["keyDepth"] < f
assert sealD < f
assert U < A


def turned(profile):
    # 子午截面坐标为半径和轴向高度，绕 Z 轴生成精确回转体。
    return (
        cq.Workplane("XZ")
        .polyline(profile)
        .close()
        .revolve(360, (0, 0), (0, 1))
    )


def finish_rim(wp, face_selector, size, rounded=False):
    # 仅对尚未加工的圆柱端面边缘执行局部圆角或倒角。
    for factor in (1.0, 0.5, 0.25):
        try:
            edge_set = wp.faces(face_selector).edges("%CIRCLE")
            if rounded:
                return edge_set.fillet(size * factor)
            return edge_set.chamfer(size * factor)
        except Exception:
            if factor == 0.25:
                raise


def tube_profile(insert, extension):
    # 管口内插段缩径，保留管端定位肩和完整外露管径。
    return [
        (tipR, -insert),
        (tipR, -insert + stepLength),
        (tubeR, -insert + stepLength),
        (tubeR, extension),
    ]


def copper_tube(insert, extension):
    # 局部 Z 轴指向管口外侧，负向为插入阀体的配合段。
    blank = turned(
        [(0, -insert)]
        + tube_profile(insert, extension)
        + [(0, extension)]
    )
    blank = finish_rim(blank, ">Z", P["endChamfer"])
    passage = cq.Solid.makeCylinder(
        tubeInnerR,
        insert + extension + 2 * pad,
        cq.Vector(0, 0, -insert - pad),
        cq.Vector(0, 0, 1),
    )
    return blank.cut(passage)


def side_position(wp):
    return (
        wp.rotate((0, 0, 0), (0, 1, 0), 90)
        .translate((R, 0, H))
    )


# ------------------------------------------------------------
# 1. 黄铜阀体外形：圆柱车削件，底端倒角，上口圆角。
# ------------------------------------------------------------
body = cq.Workplane("XY").circle(R).extrude(h)
body = finish_rim(body, "<Z", c)
body = finish_rim(body, ">Z", P["bodyFillet"], True)

# ------------------------------------------------------------
# 2. 轴向加工工具体。
# 从下至上依次为底管阶梯插孔、节流孔、锥形阀座、
# 主阀腔及上端盖安装沉台。底管插入整个下端壁厚度。
# ------------------------------------------------------------
bottomSocket = [
    (radius, -axial)
    for radius, axial in reversed(tube_profile(f, pad))
]

axialProfile = (
    [(0, -pad)]
    + bottomSocket
    + [
        (throatR + c, f),
        (throatR, f + c),
        (throatR, seatZ - P["seatLead"]),
        (throatR + P["seatLead"], seatZ),
        (boreR, seatZ),
        (boreR, capZ),
        (capR, capZ),
        (capR, h + pad),
        (0, h + pad),
    ]
)

axialTool = turned(axialProfile)

# 侧管安装孔与横向通道共轴，直接贯通主阀腔。
sideProfile = (
    [
        (0, -R),
        (tubeInnerR, -R),
        (tubeInnerR, -e),
    ]
    + tube_profile(e, pad)
    + [(0, pad)]
)

sideTool = side_position(turned(sideProfile))
cavityTool = axialTool.union(sideTool)
body = body.cut(cavityTool)

# ------------------------------------------------------------
# 3. 黄铜密封端盖。
# 假定上端壁为可装配的沉入式端盖，外端面与阀体齐平。
# 下端面加工环形密封槽，上端面加工两处腰形止转槽。
# ------------------------------------------------------------
cap = (
    cq.Workplane("XY", origin=(0, 0, capZ))
    .circle(capR)
    .extrude(f)
)
cap = finish_rim(cap, "<Z", c)

sealGrooveTool = (
    cq.Workplane("XY", origin=(0, 0, capZ - pad))
    .circle(sealR + sealW / 2)
    .circle(sealR - sealW / 2)
    .extrude(sealD + pad)
)
cap = cap.cut(sealGrooveTool)

keyPoints = [
    (-P["keyOffset"], 0),
    (P["keyOffset"], 0),
]

keySlotTool = (
    cq.Workplane("XY", origin=(0, 0, h - P["keyDepth"]))
    .pushPoints(keyPoints)
    .slot2D(P["keyLength"], P["keyWidth"], 90)
    .extrude(P["keyDepth"] + pad)
)
cap = cap.cut(keySlotTool)

# 密封圈按未考虑局部挤压变形的圆截面建立。
seal = cq.Solid.makeTorus(
    sealR,
    sealD / 2,
    cq.Vector(0, 0, capZ + sealD / 2),
    cq.Vector(0, 0, 1),
)

# ------------------------------------------------------------
# 4. 两根紫铜接管：具有真实管壁、贯通内孔及阶梯插接段。
# ------------------------------------------------------------
sideTube = side_position(copper_tube(e, L))

bottomTube = (
    copper_tube(f, l)
    .rotate((0, 0, 0), (0, 1, 0), 180)
)

# ------------------------------------------------------------
# 5. 实心工程塑料线圈座及顶台。
# 俯视图中心直径标注不另解释为顶面通孔。
# 外径、高度和顶台尺寸按主视图还原。
# ------------------------------------------------------------
coil = (
    cq.Workplane("XY", origin=(0, 0, h))
    .circle(A / 2)
    .extrude(k)
)
coil = finish_rim(coil, "<Z", c)
coil = finish_rim(coil, ">Z", P["coilFillet"], True)

topBoss = (
    cq.Workplane("XY", origin=(0, 0, h + k))
    .circle(U / 2)
    .extrude(a)
)
topBoss = finish_rim(topBoss, ">Z", P["endChamfer"])
coil = coil.union(topBoss)

# 线圈座底部止转键插入端盖腰形槽，保留装配间隙。
keyGap = P["keyClearance"]
keys = (
    cq.Workplane(
        "XY",
        origin=(0, 0, h - P["keyDepth"] + keyGap),
    )
    .pushPoints(keyPoints)
    .slot2D(
        P["keyLength"] - 2 * keyGap,
        P["keyWidth"] - 2 * keyGap,
        90,
    )
    .extrude(P["keyDepth"])
)
coil = coil.union(keys)

# ------------------------------------------------------------
# 6. 分件装配：各零件保留独立实体和材质，不重复计入体积。
# ------------------------------------------------------------
PARTS = {
    "黄铜阀体": body.val(),
    "密封端盖": cap.val(),
    "密封圈": seal,
    "侧向接管": sideTube.val(),
    "底部接管": bottomTube.val(),
    "线圈座及顶台": coil.val(),
}

MATERIALS = {
    "黄铜阀体": "brass",
    "密封端盖": "brass",
    "密封圈": "rubber",
    "侧向接管": "copper",
    "底部接管": "copper",
    "线圈座及顶台": "polymer",
}

DENSITIES = {
    "黄铜阀体": P["rb"],
    "密封端盖": P["rb"],
    "密封圈": P["rs"],
    "侧向接管": P["rc"],
    "底部接管": P["rc"],
    "线圈座及顶台": P["rp"],
}

result = cq.Compound.makeCompound(list(PARTS.values()))

# ------------------------------------------------------------
# 7. 图纸主要尺寸、推定结构及补充工程量。
# ------------------------------------------------------------
METRICS = [
    {
        "label": "主阀腔直段高度",
        "value": round(capZ - seatZ, 2),
        "unit": "mm",
        "note": (
            f"阀体Ø{D}×{h}，内孔Ø{d}；"
            f"上下端壁各按{f}，阀座厚按{s}"
        ),
    },
    {
        "label": "线圈座外径",
        "value": round(float(A), 2),
        "unit": "mm",
        "note": (
            f"座高{k}，按实心塑料建模；"
            f"顶台依据主视图估算为Ø{U}×{a}"
        ),
    },
    {
        "label": "接管内径",
        "value": round(J - 2 * w, 2),
        "unit": "mm",
        "note": (
            f"两根接管外径均为Ø{J}，"
            f"假设管壁厚{w}，侧管插深{e}，底管插深{f}"
        ),
    },
    {
        "label": "侧管轴线高度",
        "value": round(float(H), 2),
        "unit": "mm",
        "note": (
            f"以阀体底面为基准；"
            f"侧管自外圆伸出{L}，底管自底面伸出{l}"
        ),
    },
    {
        "label": "节流孔截面积",
        "value": round(math.pi * throatR ** 2, 3),
        "unit": "mm²",
        "note": (
            f"节流孔Ø{o}，按圆形最小截面计算；"
            f"锥形阀座及孔深为推定，未扣除阀针占用面积"
        ),
    },
]
