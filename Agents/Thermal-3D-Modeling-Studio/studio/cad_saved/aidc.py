import cadquery as cq
import math

P = {
    "L": 110, "W": 90, "t": 3, "c": 2, "Q": 1200,
    "l": 76, "h": 3, "f": 0.3, "s": 0.6, "n": 84, "b": 12,
    "d": 8, "j": 12, "a": 6, "u": 2.2, "m": 2.3,
    "R": 2, "g": 1,
    "baseMaterial": "铜",
    "kCu": 400, "rhoCu": 8.96, "priceCu": 75,
    "kAl": 200, "rhoAl": 2.70, "priceAl": 21,
    "kDC": 700, "rhoDC": 6.24, "priceDC": 3000,
    "diamondVolumePercent": 50,
    "rhoSteel": 7.90, "rhoRubber": 1.20,
    "mountHole": 4.5, "mountCounterDia": 8.0,
    "mountCounterDepth": 0.8, "lugOverlap": 4.0,
    "sealLand": 0.9, "sealDepth": 1.5,
    "edgeChamfer": 0.35,
    "portPilotDia": 10.0, "portFitClearance": 0.05,
    "portBodyDia": 11.0, "portFlangeDia": 14.0,
    "portFlangeHeight": 2.3, "portBeadDia": 12.4,
    "portBeadHeight": 2.0, "portBeadInset": 2.0,
    "portChamfer": 0.6, "portSealLand": 0.35,
    "screwsPerSide": 5, "screwEdgeOffset": 3.2,
    "screwDia": 2.5, "screwClearDia": 2.8,
    "screwCounterDia": 4.9, "screwCounterDepth": 0.8,
    "screwEngagement": 2.4, "screwTapDepth": 2.7,
    "screwHeadHeight": 1.6, "screwChamfer": 0.15,
    "hexAcrossFlats": 2.0, "hexDepth": 0.9,
    "labelLength": 34, "labelWidth": 12, "labelDepth": 0.3,
    "toolAllowance": 0.2
}

NAME = "1200瓦单相微通道液冷冷板"

BASE_OPTIONS = {
    "铜": (P["kCu"], P["rhoCu"], P["priceCu"], "copper"),
    "铝": (P["kAl"], P["rhoAl"], P["priceAl"], "aluminum"),
    "金刚石铜": (P["kDC"], P["rhoDC"], P["priceDC"], "aluminumCast")
}

selected = BASE_OPTIONS[P["baseMaterial"]]
DENSITY = selected[1]

L, W, t, c = P["L"], P["W"], P["t"], P["c"]
l, h, f, s = P["l"], P["h"], P["f"], P["s"]
n, b = int(P["n"]), P["b"]
R, a = P["R"], P["a"]
g, gd = P["g"], P["sealDepth"]
eps = P["toolAllowance"]

pitch = f + s
fin_span = (n - 1) * pitch + f
cavity_L = l + 2 * b
cavity_W = fin_span + 2 * s
deck_z = t + h
top_z = deck_z + c
port_x = (l + b) / 2
port_pts = [(-port_x, 0), (port_x, 0)]

assert n > 1
assert cavity_L < L and cavity_W < W
assert gd < h
assert P["portPilotDia"] < b
assert P["portPilotDia"] > P["d"]
assert P["screwTapDepth"] < h
assert P["screwEngagement"] < P["screwTapDepth"]
assert P["screwCounterDepth"] < c


def vertical_round(wp, radius):
    try:
        return wp.edges("|Z").fillet(radius)
    except Exception:
        return wp.edges("|Z").fillet(radius / 2)


def rounded_block(length, width, height, z0, radius):
    block = cq.Workplane("XY").box(length, width, height)
    block = vertical_round(block, radius)
    return block.translate((0, 0, z0 + height / 2))


def straight_chamfer(wp, face_selector, size):
    for amount in (size, size / 2):
        try:
            return wp.faces(face_selector).edges("not %CIRCLE").chamfer(amount)
        except Exception:
            continue
    return wp.faces(face_selector).edges("|X").chamfer(size / 4)


def circular_chamfer(wp, face_selector, size):
    try:
        return wp.faces(face_selector).edges("%CIRCLE").chamfer(size)
    except Exception:
        return wp.faces(face_selector).edges("%CIRCLE").chamfer(size / 2)


# 1. 导热基板：底面为完整的芯片接触面，材料可独立切换。
# 基板不设置贯穿安装孔，安装载荷由外围框架承担。
base = rounded_block(L, W, t, 0, R)

# 2. 微通道翅片：84片真实独立实体，不做数量等效缩减。
# 翅片沿X方向布置，节距0.9，净流道宽0.6。
# 两侧各保留一个完整净距，翅片底部与基板顶面贴合。
fin_blank = cq.Solid.makeBox(
    l, f, h,
    cq.Vector(-l / 2, -f / 2, t)
)
fin_y = [(i - (n - 1) / 2) * pitch for i in range(n)]
fin_shapes = [
    fin_blank.translate((0, y, 0))
    for y in fin_y
]
fins = cq.Compound.makeCompound(fin_shapes)

# 3. 集流围框：两端各12毫米集流空间，中央为微通道区。
# 安装耳与围框一体加工，底部与导热基板贴合。
frame_blank = (
    cq.Workplane("XY")
    .box(L, W, h)
    .translate((0, 0, t + h / 2))
)

lug_x = L / 2 - 2 * a
lug_y = W / 2 + a
overlap = P["lugOverlap"]

lug_pts = [
    (sx * lug_x, sy * lug_y)
    for sx in (-1, 1)
    for sy in (-1, 1)
]

lug_blank_pts = [
    (sx * lug_x, sy * (lug_y - overlap / 2))
    for sx in (-1, 1)
    for sy in (-1, 1)
]

lug_blanks = (
    cq.Workplane("XY")
    .pushPoints(lug_blank_pts)
    .rect(2 * a, 2 * a + overlap)
    .extrude(h)
    .translate((0, 0, t))
)

frame = frame_blank.union(lug_blanks)
frame = vertical_round(frame, R)

# 标准M4安装通孔及沉台。
mount_d = max(P["mountHole"], 2 * P["u"])
frame = (
    frame.faces(">Z").workplane()
    .pushPoints(lug_pts)
    .cboreHole(
        mount_d,
        P["mountCounterDia"],
        P["mountCounterDepth"]
    )
)

# 一次切出贯通的集流腔和翅片容纳腔。
cavity_tool = rounded_block(
    cavity_L, cavity_W,
    h + 2 * eps, t - eps, R
)
frame = frame.cut(cavity_tool)

# 4. 上盖密封槽：闭合的圆角矩形环形槽。
# 密封垫采用装配压缩后的矩形截面，复用槽形实体。
land = P["sealLand"]
seal_inner_L = cavity_L + 2 * land
seal_inner_W = cavity_W + 2 * land
seal_outer_L = seal_inner_L + 2 * g
seal_outer_W = seal_inner_W + 2 * g

assert seal_outer_L < L and seal_outer_W < W

seal_outer = rounded_block(
    seal_outer_L, seal_outer_W,
    gd, deck_z - gd, R + land + g
)
seal_inner = rounded_block(
    seal_inner_L, seal_inner_W,
    gd + 2 * eps, deck_z - gd - eps, R + land
)
frame_seal = seal_outer.cut(seal_inner)
frame = frame.cut(frame_seal)

# 5. 盖板紧固孔：两条长边各布置5个盲孔。
# 内螺纹以公称直径圆柱孔表示。
screw_count = int(P["screwsPerSide"])
screw_x_limit = L / 2 - a
screw_y = W / 2 - P["screwEdgeOffset"]

screw_pts = [
    (
        -screw_x_limit + 2 * screw_x_limit * i / (screw_count - 1),
        sy * screw_y
    )
    for sy in (-1, 1)
    for i in range(screw_count)
]

assert screw_y - P["screwClearDia"] / 2 > seal_outer_W / 2
assert screw_y + P["screwCounterDia"] / 2 < W / 2

frame = (
    frame.faces(">Z").workplane()
    .pushPoints(screw_pts)
    .hole(P["screwDia"], P["screwTapDepth"])
)

# 6. 上盖：2毫米厚，双接口通孔、沉孔阵列和铭牌凹区。
lid = rounded_block(L, W, c, deck_z, R)
lid = straight_chamfer(lid, ">Z", P["edgeChamfer"])

port_socket_d = (
    P["portPilotDia"] + 2 * P["portFitClearance"]
)

lid = (
    lid.faces(">Z").workplane()
    .pushPoints(port_pts)
    .hole(port_socket_d)
)

lid = (
    lid.faces(">Z").workplane()
    .pushPoints(screw_pts)
    .cboreHole(
        P["screwClearDia"],
        P["screwCounterDia"],
        P["screwCounterDepth"]
    )
)

lid = (
    lid.faces(">Z").workplane()
    .rect(P["labelLength"], P["labelWidth"])
    .cutBlind(-P["labelDepth"])
)

# 7. 接头：车削回转外形，含插入段、法兰、接管段和防脱凸环。
# 局部坐标Z=0为上盖外表面，插入段深度等于上盖厚度。
pilot_r = P["portPilotDia"] / 2
body_r = P["portBodyDia"] / 2
flange_r = P["portFlangeDia"] / 2
bead_r = P["portBeadDia"] / 2
flange_h = P["portFlangeHeight"]
j = P["j"]
bead_top = j - P["portBeadInset"]
bead_bottom = bead_top - P["portBeadHeight"]
bead_chamfer = min(P["portChamfer"] / 2, (bead_r - body_r) / 2)

port_profile = [
    (0, -c),
    (pilot_r, -c),
    (pilot_r, 0),
    (flange_r, 0),
    (flange_r, flange_h),
    (body_r, flange_h),
    (body_r, bead_bottom),
    (bead_r, bead_bottom),
    (bead_r, bead_top - bead_chamfer),
    (bead_r - bead_chamfer, bead_top),
    (body_r, bead_top),
    (body_r, j),
    (0, j)
]

port_blank = (
    cq.Workplane("XZ")
    .polyline(port_profile)
    .close()
    .revolve(360, (0, 0), (0, 1))
)

port_blank = circular_chamfer(
    port_blank, ">Z", P["portChamfer"]
)

# 真实φ8贯通内孔，下端直接通入集流腔。
port_bore = cq.Solid.makeCylinder(
    P["d"] / 2,
    j + c + 2 * eps,
    cq.Vector(0, 0, -c - eps),
    cq.Vector(0, 0, 1)
)
port_blank = port_blank.cut(port_bore)

# 法兰底面密封槽及密封垫。
port_seal_ri = pilot_r + P["portSealLand"]
port_seal_ro = port_seal_ri + g

assert port_seal_ro < flange_r
assert gd < flange_h

port_seal_local = (
    cq.Workplane("XY")
    .circle(port_seal_ro)
    .circle(port_seal_ri)
    .extrude(gd)
)

port_blank = port_blank.cut(port_seal_local)

inlet = port_blank.translate((-port_x, 0, top_z))
outlet = port_blank.translate((port_x, 0, top_z))

port_seals = cq.Compound.makeCompound([
    port_seal_local.val().translate((x, y, top_z))
    for x, y in port_pts
])

# 8. 内六角紧固件：头部坐在盖板沉孔底面。
# 仅加工一次原型，再平移形成复合体，避免重复布尔操作。
shaft_r = P["screwDia"] / 2
head_r = P["m"]
head_h = P["screwHeadHeight"]
shaft_length = (
    c - P["screwCounterDepth"] + P["screwEngagement"]
)
screw_seat_z = top_z - P["screwCounterDepth"]
sc = P["screwChamfer"]

assert 2 * head_r < P["screwCounterDia"]
assert P["hexDepth"] < head_h

screw_profile = [
    (0, -shaft_length),
    (shaft_r - sc, -shaft_length),
    (shaft_r, -shaft_length + sc),
    (shaft_r, 0),
    (head_r, 0),
    (head_r, head_h),
    (0, head_h)
]

screw_blank = (
    cq.Workplane("XZ")
    .polyline(screw_profile)
    .close()
    .revolve(360, (0, 0), (0, 1))
)

screw_blank = circular_chamfer(screw_blank, ">Z", sc)

hex_diameter = (
    P["hexAcrossFlats"] / math.cos(math.pi / 6)
)

screw_blank = (
    screw_blank.faces(">Z").workplane()
    .polygon(6, hex_diameter)
    .cutBlind(-P["hexDepth"])
)

fasteners = cq.Compound.makeCompound([
    screw_blank.val().translate((x, y, screw_seat_z))
    for x, y in screw_pts
])

# 9. 多材质装配体，各零件均使用对应的原始实体。
# 翅片与基板、上盖共面接触，流体空间不填充实体。
PARTS = {
    "导热基板": base.val(),
    "微通道翅片": fins,
    "集流围框": frame.val(),
    "周边密封垫": frame_seal.val(),
    "上盖板": lid.val(),
    "进口接头": inlet.val(),
    "出口接头": outlet.val(),
    "接口密封垫": port_seals,
    "内六角螺钉": fasteners
}

MATERIALS = {
    "导热基板": selected[3],
    "微通道翅片": "copper",
    "集流围框": "copper",
    "周边密封垫": "rubber",
    "上盖板": "anodized",
    "进口接头": "steel",
    "出口接头": "steel",
    "接口密封垫": "rubber",
    "内六角螺钉": "steelDark"
}

DENSITIES = {
    "导热基板": selected[1],
    "微通道翅片": P["rhoCu"],
    "集流围框": P["rhoCu"],
    "周边密封垫": P["rhoRubber"],
    "上盖板": P["rhoAl"],
    "进口接头": P["rhoSteel"],
    "出口接头": P["rhoSteel"],
    "接口密封垫": P["rhoRubber"],
    "内六角螺钉": P["rhoSteel"]
}

result = cq.Compound.makeCompound(list(PARTS.values()))

# 10. 三种基板材料对比。
# 仅替换导热基板，翅片、围框、上盖和接头保持不变。
# 基板面积扣除四角圆角，基板质量由净几何体积计算。
# 一维稳态导热：R=t/(k*A)，温差=Q*R。
# 假设全部基板底面热流均匀，不含扩散、接触和对流热阻。
# 原料费用采用假定每千克价格，不含加工、损耗及装配费用。
base_area_mm2 = L * W - (4 - math.pi) * R * R
base_area_m2 = base_area_mm2 * 1e-6
base_volume_cm3 = base_area_mm2 * t / 1000
thickness_m = t / 1000
Q = P["Q"]

comparison = {}
METRICS = []

for material_name, properties in BASE_OPTIONS.items():
    conductivity, density, price, preset = properties
    mass_g = base_volume_cm3 * density
    resistance = thickness_m / (conductivity * base_area_m2)
    delta_t = Q * resistance
    cost = mass_g * price / 1000

    comparison[material_name] = {
        "mass": mass_g,
        "resistance": resistance,
        "deltaT": delta_t,
        "cost": cost
    }

    material_note = (
        f"导热系数{conductivity:g} W/(m·K)，"
        f"基板{mass_g:.2f} g，"
        f"{Q:g} W时温差{delta_t:.3f} K；"
        f"按{price:g}元/kg计，净原料费{cost:.2f}元"
    )

    if material_name == "金刚石铜":
        material_note += (
            f"；假设金刚石体积分数"
            f"{P['diamondVolumePercent']:g}%"
        )

    METRICS.append({
        "label": material_name + "基板热阻",
        "value": round(resistance * 1000, 3),
        "unit": "mK/W",
        "note": material_note
    })

cu = comparison["铜"]
al = comparison["铝"]
dc = comparison["金刚石铜"]

METRICS.append({
    "label": "铝替铜原料节省",
    "value": round(cu["cost"] - al["cost"], 2),
    "unit": "元/块",
    "note": (
        f"整板减重{cu['mass'] - al['mass']:.2f} g，"
        f"基板温差增加{al['deltaT'] - cu['deltaT']:.3f} K；"
        f"基板原料费降低"
        f"{100 * (1 - al['cost'] / cu['cost']):.2f}%"
    )
})

METRICS.append({
    "label": "金刚石铜原料增费",
    "value": round(dc["cost"] - cu["cost"], 2),
    "unit": "元/块",
    "note": (
        f"相对铜整板减重{cu['mass'] - dc['mass']:.2f} g，"
        f"基板温差降低{cu['deltaT'] - dc['deltaT']:.3f} K；"
        f"净原料费为铜的{dc['cost'] / cu['cost']:.2f}倍，"
        "未计加工费用及其他热阻"
    )
})
