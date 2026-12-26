import cadquery as cq
import math

P = {
    "scheme": 1,
    "D": 34.0, "L": 110.0,
    "t1": 3.0, "t2": 2.2, "t3": 2.0,
    "d": 12.7, "w": 1.0, "h": 32.0, "p": 22.0,
    "portInsert": 5.0,
    "c": 3.0, "k": 0.5, "n": 80.0,
    "v": 14.0, "u": 45.0, "y": 16.0, "z": -22.0, "e": 12.0,
    "capillaryInsert": 3.0,
    "a": 39.0, "j": 3.0, "rod": 2.0, "piston": 7.0,
    "pistonClearance": 0.2,
    "seatLength": 62.0, "seatWidth": 16.0, "seatThickness": 3.0,
    "blockLength": 38.0, "blockWidth": 16.0, "blockHeight": 12.5,
    "slidePosition": -1,
    "passageWidth": 11.8, "passageDepth": 5.3,
    "coil": 25.0, "post": 16.0,
    "earX": 7.0, "earY": 8.0, "earZ": 8.0,
    "earOffset": 16.0, "earEngagement": 1.5,
    "mountHole": 4.5,
    "plugX": 14.0, "plugY": 6.0, "plugZ": 10.0,
    "ringLip": 0.25, "ringRadius": 0.85,
    "bevel": 0.45, "gap": 12.0,
    "cornerRadius": 2.0, "slideRadius": 2.5,
    "pilotChamfer": 0.6,
    "saddleLength": 30.0, "saddleWidth": 11.0,
    "saddleInset": 2.0, "saddleOverlap": 3.0,
    "pilotChamberLength": 26.0, "pilotChamberRadius": 2.0,
    "pilotBoreRadius": 3.5, "pilotBoreFloor": 5.0,
    "postRadius": 5.4, "postShoulder": 7.3,
    "postCapHeight": 1.6, "postBaseGap": 1.0,
    "coilFlange": 1.5, "coilCoreRadius": 6.5,
    "coilOuterInset": 0.5,
    "armatureClearance": 0.05,
    "bridgeWidth": 5.0, "bridgeInset": 0.35,
    "bridgeExtension": 1.5,
    "labelDepth": 0.3, "socketDiameter": 2.4,
    "socketDepth": 4.0, "socketPitch": 6.0,
    "cu": 8.96, "ss": 7.90, "brass": 8.50,
    "polymer": 1.40, "rubber": 1.15,
    "pc": 75000, "ps": 20000,
}

# 方案 1：现状铜筒；方案 2：薄壁铜筒；方案 3：薄壁不锈钢筒。
scheme = int(P["scheme"])
thicknesses = (P["t1"], P["t2"], P["t3"])
assert scheme in (1, 2, 3)
t = thicknesses[scheme - 1]
DENSITY = P["ss"] if scheme == 3 else P["cu"]

R = P["D"] / 2
B = P["L"] / 2
Ri = R - t
pr = P["d"] / 2
pi_r = pr - P["w"]
cr = P["c"] / 2
ci = cr - P["k"]
pitch = P["p"]
port_x = (-pitch, 0.0, pitch)
port_z = R - P["portInsert"]
bevel = P["bevel"]
lip = P["ringLip"]
seal_r = P["ringRadius"]
py = -P["z"]
pz = P["y"]
pv = P["v"] / 2
pu = P["u"] / 2
span = math.hypot(py, pz)
tilt = math.degrees(math.atan2(pz, py))
origin = (0, 0, 0)
axis_x = (1, 0, 0)
axis_y = (0, 1, 0)
axis_z = (0, 0, 1)

assert Ri > pr and pi_r > 0 and ci > 0
assert P["portInsert"] > t
assert P["p"] > P["d"]
assert P["slidePosition"] in (-1, 1)


def cylinder_x(x0, length, radius, y=0.0, z=0.0):
    return (cq.Workplane("YZ", origin=(x0, y, z))
            .circle(radius).extrude(length))


def cylinder_z(z0, length, radius, x=0.0, y=0.0):
    return (cq.Workplane("XY", origin=(x, y, z0))
            .circle(radius).extrude(length))


def turn_x(profile):
    return (cq.Workplane("XZ").polyline(profile).close()
            .revolve(360, (0, 0), (1, 0)))


def turn_z(profile):
    return (cq.Workplane("XZ").polyline(profile).close()
            .revolve(360, (0, 0), (0, 1)))


def rounded(wp, selector, radius):
    for f in (1.0, 0.5):
        try:
            return wp.edges(selector).fillet(radius * f)
        except Exception:
            continue
    return wp.edges(selector).fillet(radius * 0.25)


def edge_chamfer(wp, face, size, circular=False):
    sel = "%CIRCLE" if circular else "not %CIRCLE"
    for f in (1.0, 0.5, 0.25):
        try:
            return wp.faces(face).edges(sel).chamfer(size * f)
        except Exception:
            continue
    return wp


# 主阀筒体：水平轴线沿 X，保留真实内孔及四个径向接管孔。
barrel_envelope = cylinder_x(-B, 2 * B, R)
barrel_outer = edge_chamfer(barrel_envelope, "<X", bevel, True)
barrel_outer = edge_chamfer(barrel_outer, ">X", bevel, True)
inner_tool = cylinder_x(-B - 1.0, 2 * B + 2.0, Ri)
unported_shell = barrel_outer.cut(inner_tool)

radial_tools = [
    cq.Solid.makeCylinder(
        pr, R + 1.0 - pr,
        cq.Vector(0, 0, pr), cq.Vector(0, 0, 1)
    )
]
for x in port_x:
    radial_tools.append(
        cq.Solid.makeCylinder(
            pr, R + 1.0 - pr,
            cq.Vector(x, 0, -pr), cq.Vector(0, 0, -1)
        )
    )
barrel = unported_shell.cut(cq.Compound.makeCompound(radial_tools))

# 两端封盖：嵌入筒体，中心通孔接入毛细管。
cap_right = cylinder_x(B - P["j"], P["j"], Ri)
cap_right = edge_chamfer(cap_right, ">X", bevel, True)
cap_right = cap_right.cut(
    cylinder_x(B - P["j"] - 1.0, P["j"] + 2.0, cr)
)
cap_left = cap_right.rotate(origin, axis_y, 180)
caps = cq.Compound.makeCompound([cap_left.val(), cap_right.val()])

# D、E、S、C 接管：等长下料，真实贯通内孔，管口倒角。
# 钎焊凸环底面按主阀外圆柱面修形，不侵入筒体。
port_outer = cylinder_z(port_z, P["h"], pr)
port_outer = edge_chamfer(port_outer, ">Z", bevel, True)
port_bore = cylinder_z(port_z - 1.0, P["h"] + 2.0, pi_r)
port_tube = port_outer.cut(port_bore)

collar = turn_z([
    (pr - lip, port_z),
    (pr + seal_r, port_z),
    (pr + seal_r, R + lip),
    (pr + lip, R + seal_r),
    (pr - lip, R + seal_r),
])
collar = collar.cut(barrel_envelope)
port_d = port_tube.union(collar)
down_port = port_d.rotate(origin, axis_x, 180)
lower_ports = [down_port.translate((x, 0, 0)) for x in port_x]
ports = cq.Compound.makeCompound(
    [port_d.val()] + [obj.val() for obj in lower_ports]
)

# 固定阀座：三孔分别与 E、S、C 管内径对齐。
# 底面与接管端面齐平，外缘按对应方案的阀体内径修形。
seat_t = P["seatThickness"]
seat_top = -port_z + seat_t
seat = (cq.Workplane("XY")
        .box(P["seatLength"], P["seatWidth"], seat_t)
        .translate((0, 0, -port_z + seat_t / 2)))
seat = rounded(seat, "|Z", P["cornerRadius"])
seat = (seat.faces(">Z").workplane()
        .pushPoints([(x, 0) for x in port_x])
        .hole(2 * pi_r))
seat = seat.cut(unported_shell)

# 换向滑块：下部腰形流腔连通相邻两口，上部贯通孔配合活塞杆。
slide_x = P["slidePosition"] * pitch / 2
slide_h = P["blockHeight"]
slide = cq.Workplane("XY").box(
    P["blockLength"], P["blockWidth"], slide_h
)
slide = rounded(slide, "|Z", P["slideRadius"])
slide = edge_chamfer(slide, ">Z", bevel)
slide = (slide.faces("<Z").workplane()
         .slot2D(pitch + P["passageWidth"], P["passageWidth"])
         .cutBlind(-P["passageDepth"]))
slide = slide.translate((slide_x, 0, seat_top + slide_h / 2))
slide = slide.cut(cylinder_x(-B, 2 * B, P["rod"]))

assert seat_top + P["passageDepth"] < -P["rod"]
assert seat_top + slide_h > P["rod"]

# 双活塞、连杆及径向密封槽采用同一回转截面建模。
a = P["a"]
pw = P["piston"]
shaft_r = P["rod"]
piston_r = Ri - P["pistonClearance"]
groove_root = Ri - 2 * seal_r
groove_w = 2 * seal_r + lip
near = a - pw / 2
far = a + pw / 2

assert far < B - P["j"]
assert near > P["seatLength"] / 2
assert groove_root > shaft_r

piston_half = [
    (near, shaft_r),
    (near, piston_r - bevel),
    (near + bevel, piston_r),
    (a - groove_w / 2, piston_r),
    (a - groove_w / 2, groove_root),
    (a + groove_w / 2, groove_root),
    (a + groove_w / 2, piston_r),
    (far - bevel, piston_r),
    (far, piston_r - bevel),
    (far, 0),
]
piston_profile = [
    (-x, radius) for x, radius in reversed(piston_half)
] + piston_half
pistons = turn_x(piston_profile)

seals = cq.Compound.makeCompound([
    cq.Solid.makeTorus(
        Ri - seal_r, seal_r,
        cq.Vector(s * a, 0, 0), cq.Vector(1, 0, 0)
    )
    for s in (-1, 1)
])

# 毛细管：每根由两轴向直段、两段九十度圆弧和中间直段组成。
# 由给定的 80 mm 展开长度反求弯曲半径，端部均实际插接。
x_main = B - P["j"]
x_pilot = pu - P["capillaryInsert"]
x_peak = B + P["e"]
bend_r = (
    2 * x_peak - x_main - x_pilot + span - P["n"]
) / (4 - math.pi)
x_tangent = x_peak - bend_r
cross_length = span - 2 * bend_r

assert bend_r > cr
assert cross_length > 0
assert x_tangent >= B
assert x_tangent > x_main and x_tangent > x_pilot

cap_run_main = (
    cq.Workplane("YZ", origin=(x_main, 0, 0))
    .circle(cr).circle(ci).extrude(x_tangent - x_main)
)
cap_run_pilot = (
    cq.Workplane("YZ", origin=(x_pilot, span, 0))
    .circle(cr).circle(ci).extrude(x_tangent - x_pilot)
)

quarter_bend = (
    cq.Workplane("XZ")
    .pushPoints([(bend_r, 0)]).circle(cr)
    .pushPoints([(bend_r, 0)]).circle(ci)
    .revolve(90, (0, 0), (0, 1))
)
bend_low = (quarter_bend.rotate(origin, axis_z, -90)
            .translate((x_tangent, bend_r, 0)))
bend_high = quarter_bend.translate(
    (x_tangent, span - bend_r, 0)
)
cap_cross = (
    cq.Workplane("XZ", origin=(x_peak, span - bend_r, 0))
    .circle(cr).circle(ci).extrude(cross_length)
)

cap_flat = (cap_run_main.union(bend_low)
            .union(cap_cross).union(bend_high)
            .union(cap_run_pilot))
capillary_right = cap_flat.rotate(origin, axis_x, tilt)
capillary_left = (cap_flat.rotate(origin, axis_y, 180)
                  .rotate(origin, axis_x, tilt))
capillaries = cq.Compound.makeCompound([
    capillary_left.val(), capillary_right.val()
])

# 先导阀体：轴向阀腔、两端阶梯插孔及竖向衔铁盲腔。
pilot = cylinder_x(-pu, 2 * pu, pv, py, pz)
pilot = edge_chamfer(pilot, "<X", P["pilotChamfer"], True)
pilot = edge_chamfer(pilot, ">X", P["pilotChamfer"], True)

# 贴合主阀外圆的弧面承座。
saddle_start = R - P["saddleInset"]
saddle_end = span - pv + P["saddleOverlap"]
saddle = cq.Workplane("XY").box(
    P["saddleLength"],
    saddle_end - saddle_start,
    P["saddleWidth"]
)
saddle = rounded(saddle, "|Y", P["cornerRadius"])
saddle = (saddle.translate((0, (saddle_start + saddle_end) / 2, 0))
          .rotate(origin, axis_x, tilt))
saddle = saddle.cut(barrel_envelope)
pilot = pilot.union(saddle)

# 先导阀双安装耳，配标准 M4 通孔。
ear = cq.Workplane("XY").box(P["earX"], P["earY"], P["earZ"])
ear = rounded(ear, "|Z", P["cornerRadius"])
ear = ear.faces(">Z").workplane().hole(P["mountHole"])
ear_y = py + pv + P["earY"] / 2 - P["earEngagement"]
ears = cq.Compound.makeCompound([
    ear.translate((s * P["earOffset"], ear_y, pz)).val()
    for s in (-1, 1)
])
pilot = pilot.union(ears)

# 线圈安装柱与承托肩台。
coil_bottom = pz + pv + P["postBaseGap"]
coil_top = coil_bottom + P["post"]
post_r = P["postRadius"]
shoulder_r = P["postShoulder"]
post_top = coil_top + P["postCapHeight"]

post = turn_z([
    (0, pz),
    (post_r, pz),
    (post_r, coil_bottom - 2.3),
    (shoulder_r, coil_bottom - 2.3),
    (shoulder_r, coil_bottom - bevel),
    (shoulder_r - bevel, coil_bottom),
    (post_r, coil_bottom),
    (post_r, post_top - bevel),
    (post_r - bevel, post_top),
    (0, post_top),
]).translate((0, py, 0))
pilot = pilot.union(post)

chamber_half = P["pilotChamberLength"] / 2
chamber_r = P["pilotChamberRadius"]
pilot_tool_half = [
    (chamber_half, chamber_r),
    (chamber_half, ci),
    (x_pilot, ci),
    (x_pilot, cr),
    (pu + 1.0, cr),
    (pu + 1.0, 0),
]
pilot_axial_tool = turn_x(
    [(-x, radius) for x, radius in reversed(pilot_tool_half)]
    + pilot_tool_half
).translate((0, py, pz))

pilot_floor = pz - P["pilotBoreFloor"]
pilot_vertical_tool = cylinder_z(
    pilot_floor, coil_top - pilot_floor,
    P["pilotBoreRadius"], 0, py
)
pilot_tool = pilot_axial_tool.union(pilot_vertical_tool)
pilot = pilot.cut(pilot_tool)

# 先导动衔铁，保留上下轴向行程间隙及中部缩径。
arm_r = P["pilotBoreRadius"] - P["armatureClearance"]
arm_low = pilot_floor + 0.7
arm_high = coil_top - 1.0
armature = turn_z([
    (0, arm_low),
    (arm_r - bevel, arm_low),
    (arm_r, arm_low + bevel),
    (arm_r, pz + 2.3),
    (shaft_r, pz + 2.3),
    (shaft_r, pz + 5.8),
    (arm_r, pz + 5.8),
    (arm_r, arm_high - bevel),
    (arm_r - bevel, arm_high),
    (0, arm_high),
]).translate((0, py, 0))

# 线圈骨架：上下挡边及绝缘套筒一体回转成形。
coil_r = P["coil"] / 2
core_r = P["coilCoreRadius"]
flange = P["coilFlange"]
winding_r = coil_r - P["coilOuterInset"]
coil_mid = (coil_bottom + coil_top) / 2

assert post_r < core_r < winding_r
assert 2 * flange < P["post"]

bobbin = turn_z([
    (post_r, coil_bottom),
    (coil_r - bevel, coil_bottom),
    (coil_r, coil_bottom + bevel),
    (coil_r, coil_bottom + flange),
    (core_r, coil_bottom + flange),
    (core_r, coil_top - flange),
    (coil_r, coil_top - flange),
    (coil_r, coil_top - bevel),
    (coil_r - bevel, coil_top),
    (post_r, coil_top),
]).translate((0, py, 0))

# 绕组采用等效环形包络，不逐匝生成漆包线。
winding = (
    cq.Workplane("XY", origin=(0, py, coil_bottom + flange))
    .circle(winding_r).circle(core_r)
    .extrude(P["post"] - 2 * flange)
)

# 电气接头：圆角壳体、浅标识凹区与两个插针盲孔。
plug = cq.Workplane("XY").box(P["plugX"], P["plugY"], P["plugZ"])
plug = rounded(plug, "|Y", P["cornerRadius"])
plug = (plug.faces(">Y").workplane(centerOption="CenterOfMass")
        .rect(P["plugX"] - 4.0, P["plugZ"] - 4.0)
        .cutBlind(-P["labelDepth"]))

socket_tools = cq.Compound.makeCompound([
    cq.Solid.makeCylinder(
        P["socketDiameter"] / 2,
        P["socketDepth"] + 0.5,
        cq.Vector(s * P["socketPitch"] / 2, P["plugY"] / 2 + 0.5, 0),
        cq.Vector(0, -1, 0)
    )
    for s in (-1, 1)
])
plug = plug.cut(socket_tools)
plug = plug.translate((0, py + coil_r + P["plugY"] / 2, coil_mid))

bridge_start = coil_r - P["bridgeInset"]
bridge_end = coil_r + P["bridgeExtension"]
bridge = (cq.Workplane("XY")
          .box(P["bridgeWidth"], bridge_end - bridge_start,
               P["post"] - 1.6)
          .translate((0, py + (bridge_start + bridge_end) / 2, coil_mid)))
bobbin = bobbin.union(bridge).union(plug)

# 分件复合体，保留各材料边界，便于剖切及单独隐藏。
PARTS = {
    "主阀筒体": barrel.val(),
    "两端封盖": caps,
    "四口铜接管": ports,
    "双毛细管": capillaries,
    "三孔阀座": seat.val(),
    "换向滑块": slide.val(),
    "双活塞连杆": pistons.val(),
    "活塞密封圈": seals,
    "先导阀体": pilot.val(),
    "先导衔铁": armature.val(),
    "电磁绕组": winding.val(),
    "线架及插头": bobbin.val(),
}

MATERIALS = {
    "主阀筒体": "steel" if scheme == 3 else "copper",
    "两端封盖": "copper",
    "四口铜接管": "copper",
    "双毛细管": "copper",
    "三孔阀座": "brass",
    "换向滑块": "polymerLight",
    "双活塞连杆": "steel",
    "活塞密封圈": "rubber",
    "先导阀体": "brass",
    "先导衔铁": "steelDark",
    "电磁绕组": "copperWire",
    "线架及插头": "polymer",
}

DENSITIES = {
    "主阀筒体": DENSITY,
    "两端封盖": P["cu"],
    "四口铜接管": P["cu"],
    "双毛细管": P["cu"],
    "三孔阀座": P["brass"],
    "换向滑块": P["polymer"],
    "双活塞连杆": P["ss"],
    "活塞密封圈": P["rubber"],
    "先导阀体": P["brass"],
    "先导衔铁": P["ss"],
    "电磁绕组": P["cu"],
    "线架及插头": P["polymer"],
}

result = cq.Compound.makeCompound(list(PARTS.values()))
scheme_names = ("现状铜筒", "减薄铜筒", "不锈钢筒")
NAME = "四通换向阀·" + scheme_names[scheme - 1]

# 三方案统一按开孔前管坯计算材料采购量。
# 此口径独立于完整装配体的实体净体积与质量。
# 不计端盖、焊料、阀内件、先导阀及电磁附件。
def tube_stock_volume(outer_diameter, wall, length):
    return math.pi * wall * (outer_diameter - wall) * length


port_stock = 4 * tube_stock_volume(P["d"], P["w"], P["h"])
capillary_stock = 2 * tube_stock_volume(P["c"], P["k"], P["n"])
common_copper_g = (port_stock + capillary_stock) * P["cu"] / 1000.0

comparison = []
for idx, wall in enumerate(thicknesses):
    barrel_stock = tube_stock_volume(P["D"], wall, P["L"])
    copper_g = common_copper_g
    stainless_g = 0.0
    if idx == 2:
        stainless_g = barrel_stock * P["ss"] / 1000.0
    else:
        copper_g += barrel_stock * P["cu"] / 1000.0
    copper_cost = copper_g * P["pc"] / 1000000.0
    stainless_cost = stainless_g * P["ps"] / 1000000.0
    total_cost = copper_cost + stainless_cost
    comparison.append((
        copper_g, stainless_g, copper_cost, stainless_cost, total_cost
    ))

base_cost = comparison[0][4]
base_copper = comparison[0][0]
metric_labels = (
    "① 铜壁3.0管材费",
    "② 铜壁2.2管材费",
    "③ 钢壁2.0管材费",
)

METRICS = []
for idx, row in enumerate(comparison):
    copper_g, stainless_g, copper_cost, stainless_cost, total_cost = row
    saved = base_cost - total_cost
    copper_reduction = base_copper - copper_g
    note = (
        f"铜{copper_g:.2f}克（{copper_cost:.2f}元），"
        f"不锈钢{stainless_g:.2f}克（{stainless_cost:.2f}元）"
    )
    if idx == 0:
        note += "；按开孔前管坯计，作为对比基准"
    else:
        note += (
            f"；减铜{copper_reduction:.2f}克，"
            f"节省{saved:.2f}元（{100 * saved / base_cost:.2f}%）"
        )
    METRICS.append({
        "label": metric_labels[idx],
        "value": round(total_cost, 2),
        "unit": "元/台",
        "note": note,
    })

METRICS.append({
    "label": "共用铜管用量",
    "value": round(common_copper_g, 2),
    "unit": "g",
    "note": (
        f"四根接管及两根毛细管，三方案共用，"
        f"合计{common_copper_g * P['pc'] / 1000000.0:.2f}元"
    ),
})

developed_length = (
    x_tangent - x_main + x_tangent - x_pilot
    + cross_length + math.pi * bend_r
)
METRICS.append({
    "label": "单根毛细管展开长",
    "value": round(developed_length, 2),
    "unit": "mm",
    "note": (
        f"中心线弯曲半径{bend_r:.2f}毫米，"
        f"两段直角圆弧，管内径{2 * ci:.2f}毫米"
    ),
})
