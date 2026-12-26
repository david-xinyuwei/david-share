import cadquery as cq
import math

P = {
    "l": 260.0,
    "w": 160.0,
    "h": 60.0,
    "d": 16.0,
    "s": 36.0,
    "end": 10.0,
    "x": 56.0,
    "corner": 7.0,
    "edgeChamfer": 0.6,
    "valveD": 60.0,
    "valveH": 70.0,
    "valveCoreKg": 0.22,
    "valveWetH": 18.0,
    "valvePitch": 17.0,
    "valveBore": 12.0,
    "pumpD": 70.0,
    "pumpH": 90.0,
    "pumpCoreKg": 0.42,
    "pumpWetH": 25.0,
    "pumpOutletOffset": 8.0,
    "t": 3.0,
    "out": 40.0,
    "coreGap": 2.0,
    "capRound": 2.0,
    "capHoleD": 4.5,
    "capCounterD": 7.5,
    "capCounterDepth": 1.6,
    "capHoleDepth": 8.0,
    "capHoleInset": 9.0,
    "chL": 120.0,
    "chW": 80.0,
    "chH": 60.0,
    "chN": 20,
    "chPlateT": 0.5,
    "chEndT": 3.0,
    "chCorner": 5.0,
    "chInset": 2.0,
    "chRimT": 0.8,
    "chCollarT": 1.0,
    "chPortX": 44.0,
    "chPortY": 23.0,
    "chCounterD": 19.0,
    "chCounterDepth": 1.0,
    "qSeatR": 15.0,
    "qSeatL": 16.0,
    "qNoseR": 12.0,
    "qNoseL": 22.0,
    "qGripL": 11.0,
    "qGripW": 4.0,
    "qGripDepth": 1.8,
    "qInsert": 4.0,
    "port": 24.0,
    "stem": 13.0,
    "cord": 1.2,
    "sealWidth": 2.2,
    "sealDepth": 1.8,
    "insert": 3.0,
    "socketClearance": 0.05,
    "valveSeatR": 7.5,
    "waterSeatR": 10.0,
    "branchD": 13.0,
    "branchZ": 47.0,
    "branchFloor": 40.0,
    "bypassInset": 24.0,
    "earProjection": 12.0,
    "earH": 14.0,
    "earCounterDepth": 6.0,
    "earOverlap": 4.0,
    "earW": 24.0,
    "earInset": 24.0,
    "earHoleD": 6.6,
    "earCounterD": 11.0,
    "tagL": 52.0,
    "tagW": 18.0,
    "tagH": 1.0,
    "tagDepth": 0.3,
    "plugW": 30.0,
    "plugH": 14.0,
    "plugL": 18.0,
    "plugWall": 2.5,
    "plugOverlap": 7.0,
    "plugTopInset": 16.0,
    "slotL": 66.0,
    "slotW": 6.0,
    "slotDepth": 2.5,
    "rhoPolymer": 1.40,
    "rhoAluminum": 2.70,
    "rhoSteel": 7.90,
    "explode": 0.0,
    "explodeLift": 5.0,
    "explodeValve": 105.0,
    "explodePump": 125.0,
    "explodeChiller": 95.0,
    "explodeQuick": 85.0
}

NAME = "新能源车热管理集成模块"
DENSITY = P["rhoPolymer"]

L, W, H = P["l"], P["w"], P["h"]
D, S, X = P["d"], P["s"], P["x"]
T = P["t"]
C = P["edgeChamfer"]
Z0 = H / 2
ZB = P["branchZ"]
ZF = P["branchFloor"]
INS = P["insert"]
CLR = P["socketClearance"]
SEAL_W = P["sealWidth"]
SEAL_D = P["sealDepth"]
HX_L, HX_W, HX_H = P["chL"], P["chW"], P["chH"]
HX_Y = -W / 2 + HX_W / 2
HX_N = int(P["chN"])
HX_T = P["chPlateT"]
HX_END = P["chEndT"]
HX_PITCH = (HX_H - 2 * HX_END) / HX_N
HX_GAP = HX_PITCH - HX_T
HPX, HPY = P["chPortX"], P["chPortY"]

assert HX_GAP > 0
assert P["branchFloor"] > Z0 + D / 2
assert ZB + P["branchD"] / 2 < H - INS
assert P["valvePitch"] > 2 * P["valveSeatR"]
assert 0.0 <= P["explode"] <= 1.0

VALVE_XY = (-X, S)
PUMP_XY = (X, S)

COOLANT_LOCAL = [(-HPX, HPY), (HPX, -HPY)]
REFRIGERANT_LOCAL = [(-HPX, -HPY), (HPX, HPY)]
COOLANT_GLOBAL = [(a, b + HX_Y) for a, b in COOLANT_LOCAL]

VP = P["valvePitch"]
VALVE_PORTS = [
    (-X, S),
    (-X + VP, S),
    (-X - VP, S),
    (-X, S - VP),
    (-X, S + VP)
]


def compound(shapes):
    return cq.Compound.makeCompound(shapes)


def cylinder_z(radius, z1, z2, x=0.0, y=0.0):
    return cq.Solid.makeCylinder(
        radius, z2 - z1,
        cq.Vector(x, y, z1),
        cq.Vector(0, 0, 1)
    )


def cylinder_between(radius, a, b):
    dx = b[0] - a[0]
    dy = b[1] - a[1]
    dz = b[2] - a[2]
    length = math.sqrt(dx * dx + dy * dy + dz * dz)
    return cq.Solid.makeCylinder(
        radius, length,
        cq.Vector(a[0], a[1], a[2]),
        cq.Vector(dx / length, dy / length, dz / length)
    )


def round_block(length, width, height, radius, z=0.0):
    return (
        cq.Workplane("XY")
        .box(length, width, height)
        .edges("|Z").fillet(radius)
        .translate((0, 0, z + height / 2))
    )


def soft_chamfer(wp, selector, size):
    for factor in (1.0, 0.5, 0.25):
        try:
            return (
                wp.faces(selector)
                .edges("not %CIRCLE")
                .chamfer(size * factor)
            )
        except Exception:
            continue
    return wp


def annulus(ro, ri, z1, z2, x=0.0, y=0.0):
    return (
        cq.Workplane("XY")
        .circle(ro).circle(ri)
        .extrude(z2 - z1)
        .translate((x, y, z1))
        .val()
    )


def turned_blank(profile):
    points = [(0, profile[0][1])] + profile + [(0, profile[-1][1])]
    return (
        cq.Workplane("XZ")
        .polyline(points).close()
        .revolve(360, (0, 0), (0, 1))
    )


def spigot(radius, x, y):
    return (
        turned_blank([
            (radius - C, -INS),
            (radius, -INS + C),
            (radius, 0.3)
        ])
        .translate((x, y, 0))
        .val()
    )


def slot_tool(length, width, depth, x, y, z, angle=0):
    return (
        cq.Workplane("XY")
        .slot2D(length, width, angle)
        .extrude(depth)
        .translate((x, y, z))
        .val()
    )


# ============================================================
# 一、工程塑料歧管：安装耳、双主水路及内部支路
# ============================================================

manifold = round_block(L, W, H, min(P["corner"], 6.0))
manifold = soft_chamfer(manifold, ">Z", C)

ear_length = 2 * P["earProjection"] + P["earOverlap"]
ear_cx = L / 2 - P["earInset"]
ear_cy = W / 2 + P["earProjection"] - P["earOverlap"] / 2

ear_seed = round_block(P["earW"], ear_length, P["earH"], 3.5)
ear_seed = soft_chamfer(ear_seed, ">Z", C)
ear_seed = (
    ear_seed.faces(">Z").workplane()
    .pushPoints([(0, P["earOverlap"] / 2)])
    .cboreHole(
        P["earHoleD"],
        P["earCounterD"],
        P["earCounterDepth"]
    )
)

ears = []
for sx in (-1, 1):
    for sy in (-1, 1):
        ear = ear_seed.val()
        if sy < 0:
            ear = ear.rotate((0, 0, 0), (0, 0, 1), 180)
        ears.append(ear.translate((sx * ear_cx, sy * ear_cy, 0)))

manifold = manifold.union(compound(ears))

# 两条直径16毫米的纵向盲孔。
main_tools = []
for yy in (-S, S):
    main_tools.append(
        cylinder_between(
            D / 2,
            (-L / 2 - 1, yy, Z0),
            (L / 2 - P["end"], yy, Z0)
        )
    )

manifold = manifold.cut(compound(main_tools))

# 五通阀的五个独立底孔、泵吸入口及板换进出孔。
vertical_tools = []
for i, (xx, yy) in enumerate(VALVE_PORTS):
    lower = Z0 if i == 0 else ZF
    vertical_tools.append(
        cylinder_z(P["valveBore"] / 2, lower, H + 1, xx, yy)
    )

vertical_tools.append(cylinder_z(D / 2, ZF, H + 1, X, S))

for xx, yy in COOLANT_GLOBAL:
    vertical_tools.append(cylinder_z(D / 2, ZF, H + 1, xx, yy))

bypass_x = -L / 2 + P["bypassInset"]
vertical_tools.append(
    cylinder_between(
        P["branchD"] / 2,
        (bypass_x, S, Z0),
        (bypass_x, S + VP + 1, Z0)
    )
)

manifold = manifold.cut(compound(vertical_tools))

# 上层独立支路：阀至泵、阀至回水、阀至板换、
# 旁通支路以及板换返回主水路的斜孔。
branch_paths = [
    ((-X + VP, S, ZB), (X, S, ZB)),
    ((-X - VP, S, ZB), (-X - VP, -S, Z0)),
    (
        (-X, S - VP, ZB),
        (COOLANT_GLOBAL[0][0], COOLANT_GLOBAL[0][1], ZB)
    ),
    ((-X, S + VP, ZB), (bypass_x, S + VP, Z0)),
    (
        (COOLANT_GLOBAL[1][0], COOLANT_GLOBAL[1][1], ZB),
        (COOLANT_GLOBAL[1][0], -S, Z0)
    )
]

branch_tools = [
    cylinder_between(P["branchD"] / 2, a, b)
    for a, b in branch_paths
]
manifold = manifold.cut(compound(branch_tools))

# 精确插接座及环形密封槽。
interface_tools = []
for xx, yy in VALVE_PORTS:
    interface_tools.append(
        cylinder_z(
            P["valveSeatR"] + CLR,
            H - INS - CLR, H + 1, xx, yy
        )
    )

for xx, yy in [PUMP_XY] + COOLANT_GLOBAL:
    interface_tools.append(
        cylinder_z(
            P["waterSeatR"] + CLR,
            H - INS - CLR, H + 1, xx, yy
        )
    )

valve_seal_r = P["valveD"] / 2 - 1.4
pump_seal_r = P["pumpD"] / 2 - 2.0

interface_tools.append(
    annulus(
        valve_seal_r, valve_seal_r - SEAL_W,
        H - SEAL_D, H + 0.5, -X, S
    )
)
interface_tools.append(
    annulus(
        pump_seal_r, pump_seal_r - SEAL_W,
        H - SEAL_D, H + 0.5, X, S
    )
)

hx_seal_r = P["waterSeatR"] + 3.5
for xx, yy in COOLANT_GLOBAL:
    interface_tools.append(
        annulus(
            hx_seal_r, hx_seal_r - SEAL_W,
            H - SEAL_D, H + 0.5, xx, yy
        )
    )

for yy in (-S, S):
    interface_tools.append(
        cylinder_between(
            P["stem"] + CLR,
            (-L / 2 - 1, yy, Z0),
            (-L / 2 + P["qInsert"] + CLR, yy, Z0)
        )
    )

manifold = manifold.cut(compound(interface_tools))

# 前侧减重槽及右侧上表面加强筋间的凹槽。
relief_tools = []
for xx in (-82.0, 0.0, 82.0):
    for zz in (H / 3, 2 * H / 3):
        relief_tools.append(
            cq.Workplane("XZ")
            .slot2D(P["slotL"], P["slotW"])
            .extrude(P["slotDepth"] + 1)
            .translate((xx, -W / 2 + P["slotDepth"], zz))
            .val()
        )

for xx in (88.0, 102.0, 116.0):
    relief_tools.append(
        slot_tool(
            48.0, 5.0, 2.5,
            xx, -S, H - 1.5, 90
        )
    )

manifold = manifold.cut(compound(relief_tools))

# 一体成型的铭牌座，保留浅凹标识面。
tag = round_block(P["tagW"], P["tagL"], P["tagH"] + 0.2, 2.5)
tag = (
    tag.faces(">Z").workplane()
    .rect(P["tagW"] - 4, P["tagL"] - 4)
    .cutBlind(-P["tagDepth"])
)
tag = tag.translate((-L / 2 + 33, -S, H - 0.2))
manifold = manifold.union(tag)


# ============================================================
# 二、电子水阀与电子水泵：真实湿腔、干腔和等质量机芯
# ============================================================

def make_drive(diameter, height, core_kg, wet_top, is_pump):
    radius = diameter / 2
    inner_r = radius - T
    core_r = inner_r - P["coreGap"]
    bolt_n = 6 if is_pump else 5
    bolt_circle_r = radius - P["capHoleInset"]

    # 等效机芯与铝壳使用相同密度，以净实体体积匹配假设机芯质量。
    # 补偿端盖安装盲孔进入机芯部分所扣除的体积。
    bolt_intrusion = max(0.0, P["capHoleDepth"] - T)
    bolt_removed = (
        bolt_n * math.pi * (P["capHoleD"] / 2) ** 2 * bolt_intrusion
    )
    core_volume = core_kg * 1000000 / P["rhoAluminum"]
    core_h = (core_volume + bolt_removed) / (math.pi * core_r ** 2)
    core_bottom = height - T - core_h
    dry_bottom = wet_top + T

    assert core_bottom > dry_bottom
    assert bolt_circle_r + P["capHoleD"] / 2 < core_r

    lower_groove = wet_top + T + 0.5
    upper_groove = height - 7.5
    groove_depth = 1.4
    groove_width = 2.2

    # 回转外轮廓包含底端倒角、两道环形收口及圆角端盖。
    shell_profile = [
        (radius - C, 0),
        (radius, C),
        (radius, lower_groove - 0.4),
        (radius - groove_depth, lower_groove),
        (radius - groove_depth, lower_groove + groove_width),
        (radius, lower_groove + groove_width + 0.4),
        (radius, upper_groove - 0.4),
        (radius - groove_depth, upper_groove),
        (radius - groove_depth, upper_groove + groove_width),
        (radius, upper_groove + groove_width + 0.4),
        (radius, height)
    ]

    body = turned_blank(shell_profile)
    body = body.faces(">Z").edges().fillet(P["capRound"])

    if is_pump:
        local_ports = [(0.0, 0.0)]
        pin_r = P["waterSeatR"]
        bore_r = D / 2
    else:
        local_ports = [
            (0.0, 0.0),
            (VP, 0.0),
            (-VP, 0.0),
            (0.0, -VP),
            (0.0, VP)
        ]
        pin_r = P["valveSeatR"]
        bore_r = P["valveBore"] / 2

    pins = [spigot(pin_r, a, b) for a, b in local_ports]
    body = body.union(compound(pins))

    # 一体式电气插座外壳，轴向布置在机壳上部。
    plug_z = height - P["plugTopInset"]
    plug_length = P["plugL"] + P["plugOverlap"]
    plug_center = radius + (P["plugL"] - P["plugOverlap"]) / 2

    plug = (
        cq.Workplane("XY")
        .box(plug_length, P["plugW"], P["plugH"])
        .edges("|X").fillet(2.5)
    )
    plug = soft_chamfer(plug, ">X", C)
    plug = plug.translate((plug_center, 0, plug_z))
    body = body.union(plug)

    if is_pump:
        # 偏心径向出水口，带加强根部、卡环和端面倒角。
        noz_r = P["port"] / 2
        nozzle_end = radius + P["out"]
        nozzle_z = (wet_top + T) / 2

        nozzle_profile = [
            (noz_r, radius - 10),
            (noz_r, radius + 4),
            (noz_r - 1, radius + 5),
            (noz_r - 1, nozzle_end - 13),
            (noz_r, nozzle_end - 12),
            (noz_r + P["cord"], nozzle_end - 11),
            (noz_r + P["cord"], nozzle_end - 8),
            (noz_r, nozzle_end - 7),
            (noz_r, nozzle_end - C),
            (noz_r - C, nozzle_end)
        ]

        nozzle = (
            turned_blank(nozzle_profile)
            .rotate((0, 0, 0), (0, 1, 0), 90)
            .translate((0, P["pumpOutletOffset"], nozzle_z))
        )
        body = body.union(nozzle)

    # 湿腔与电机干腔由三毫米实体隔板分隔。
    wet_cavity = cylinder_z(inner_r, T, wet_top)

    dry_cavity = (
        cq.Workplane("XZ")
        .polyline([
            (0, dry_bottom),
            (inner_r, dry_bottom),
            (inner_r, height - T),
            (core_r, height - T),
            (core_r, core_bottom),
            (0, core_bottom)
        ])
        .close()
        .revolve(360, (0, 0), (0, 1))
        .val()
    )

    pw = P["plugWall"]
    mouth_start = radius + pw
    mouth_end = radius + P["plugL"] + 1

    mouth = (
        cq.Workplane("XY")
        .box(
            mouth_end - mouth_start,
            P["plugW"] - 2 * pw,
            P["plugH"] - 2 * pw
        )
        .edges("|X").fillet(2.0)
        .translate(((mouth_start + mouth_end) / 2, 0, plug_z))
        .val()
    )

    body = body.cut(compound([wet_cavity, dry_cavity, mouth]))

    # 真正打通所有湿腔接口。
    inlet_bores = [
        cylinder_z(bore_r, -INS - 1, T + 1, a, b)
        for a, b in local_ports
    ]
    body = body.cut(compound(inlet_bores))

    if is_pump:
        outlet_bore = cylinder_between(
            D / 2,
            (0, P["pumpOutletOffset"], nozzle_z),
            (radius + P["out"] + 1, P["pumpOutletOffset"], nozzle_z)
        )
        body = body.cut(outlet_bore)

    # 插座内的三条端子舌片，根部嵌入插座后壁。
    terminal_length = P["plugL"] - pw - 3.0
    terminal_shapes = []
    for yy in (-7.0, 0.0, 7.0):
        terminal_shapes.append(
            cq.Solid.makeBox(
                terminal_length, 2.2, 1.2,
                cq.Vector(mouth_start - 0.4, yy - 1.1, plug_z - 0.6)
            )
        )
    body = body.union(compound(terminal_shapes))

    # 阀盖五孔、泵盖六孔，均为真实盲沉孔。
    bolt_points = [
        (
            bolt_circle_r * math.cos(2 * math.pi * i / bolt_n),
            bolt_circle_r * math.sin(2 * math.pi * i / bolt_n)
        )
        for i in range(bolt_n)
    ]
    body = (
        body.faces(">Z").workplane()
        .pushPoints(bolt_points)
        .cboreHole(
            P["capHoleD"],
            P["capCounterD"],
            P["capCounterDepth"],
            P["capHoleDepth"]
        )
    )

    # 端盖腰形工艺槽和中央铭牌浅凹区。
    cover_tools = [
        slot_tool(20.0, 3.6, 1.4, 0, yy, height - 0.8)
        for yy in (-10.0, 10.0)
    ]
    cover_tools.append(
        cq.Solid.makeBox(
            24.0, 9.0, P["tagDepth"] + 0.5,
            cq.Vector(-12.0, -4.5, height - P["tagDepth"])
        )
    )
    body = body.cut(compound(cover_tools))

    return body


valve = make_drive(
    P["valveD"],
    P["valveH"],
    P["valveCoreKg"],
    P["valveWetH"],
    False
)

# 五个端口采用中心加四向对称布置，旋转后仍与歧管孔位吻合。
valve = (
    valve.rotate((0, 0, 0), (0, 0, 1), 180)
    .translate((-X, S, H))
)

pump = make_drive(
    P["pumpD"],
    P["pumpH"],
    P["pumpCoreKg"],
    P["pumpWetH"],
    True
)
pump = pump.translate((X, S, H))


# ============================================================
# 三、二十层不锈钢板式换热器
# ============================================================

# 下端板的冷却液接口直接插入歧管。
hx_bottom = round_block(HX_L, HX_W, HX_END, P["chCorner"])
hx_bottom = soft_chamfer(hx_bottom, "<Z", C)

hx_pins = [
    spigot(P["waterSeatR"], a, b)
    for a, b in COOLANT_LOCAL
]
hx_bottom = hx_bottom.union(compound(hx_pins))

hx_lower_bores = [
    cylinder_z(D / 2, -INS - 1, HX_END + 1, a, b)
    for a, b in COOLANT_LOCAL
]
hx_bottom = hx_bottom.cut(compound(hx_lower_bores))

# 每片均保留四个真实贯通孔。
hx_sheet = round_block(HX_L, HX_W, HX_T, P["chCorner"])
hx_sheet = (
    hx_sheet.faces(">Z").workplane()
    .pushPoints(COOLANT_LOCAL + REFRIGERANT_LOCAL)
    .hole(D)
)

# 板间周边封框，外缘内缩形成可辨识的板片层次。
rim_l = HX_L - 2 * P["chInset"]
rim_w = HX_W - 2 * P["chInset"]
rim_t = P["chRimT"]
rim_r = P["chCorner"] - 1.0

rim_outer = round_block(rim_l, rim_w, HX_GAP, rim_r, HX_T)
rim_inner = round_block(
    rim_l - 2 * rim_t,
    rim_w - 2 * rim_t,
    HX_GAP + 0.4,
    rim_r - rim_t,
    HX_T - 0.2
)
hx_rim = rim_outer.cut(rim_inner)

# 奇偶流层交替封闭另一介质的两条集管。
def make_plate_cell(isolated_ports):
    collars = [
        annulus(
            D / 2 + P["chCollarT"],
            D / 2,
            HX_T, HX_PITCH, a, b
        )
        for a, b in isolated_ports
    ]
    joining_shapes = [hx_rim.val()] + collars
    return hx_sheet.union(compound(joining_shapes)).val()


coolant_cell = make_plate_cell(REFRIGERANT_LOCAL)
refrigerant_cell = make_plate_cell(COOLANT_LOCAL)

hx_layers = []
for i in range(HX_N):
    seed = coolant_cell if i % 2 == 0 else refrigerant_cell
    hx_layers.append(
        seed.translate((0, 0, HX_END + i * HX_PITCH))
    )

# 上端板：另一介质的两个沉口与密封槽。
hx_top = round_block(
    HX_L, HX_W, HX_END, P["chCorner"], HX_H - HX_END
)
hx_top = soft_chamfer(hx_top, ">Z", C)
hx_top = (
    hx_top.faces(">Z").workplane()
    .pushPoints(REFRIGERANT_LOCAL)
    .cboreHole(D, P["chCounterD"], P["chCounterDepth"])
)

hx_face_tools = []
for xx, yy in REFRIGERANT_LOCAL:
    hx_face_tools.append(
        annulus(
            hx_seal_r,
            hx_seal_r - SEAL_W,
            HX_H - SEAL_D,
            HX_H + 0.5,
            xx, yy
        )
    )

for yy in (-HPY, HPY):
    hx_face_tools.append(
        slot_tool(52.0, 4.0, 1.3, 0, yy, HX_H - 0.7)
    )

hx_face_tools.append(
    cq.Solid.makeBox(
        P["tagL"],
        P["tagW"],
        P["tagDepth"] + 0.5,
        cq.Vector(
            -P["tagL"] / 2,
            -P["tagW"] / 2,
            HX_H - P["tagDepth"]
        )
    )
)

hx_top = hx_top.cut(compound(hx_face_tools))

# 相邻板片、封框与端板共面贴合，复用两种单元避免逐层布尔合并。
chiller = compound(
    [hx_bottom.val()] + hx_layers + [hx_top.val()]
).translate((0, HX_Y, H))


# ============================================================
# 四、两个工程塑料快插接头
# ============================================================

def make_quick_connector():
    seat_r = P["qSeatR"]
    seat_l = P["qSeatL"]
    nose_r = P["qNoseR"]
    tip = seat_l + P["qNoseL"]
    insert = P["qInsert"]
    bead = P["cord"]

    # 旋转截面包括插入段、止挡肩、锁止凸缘和密封圈槽。
    profile = [
        (P["stem"] - C, -insert),
        (P["stem"], -insert + C),
        (P["stem"], 0),
        (seat_r - C, 0),
        (seat_r, C),
        (seat_r, seat_l - C),
        (seat_r - C, seat_l),
        (nose_r, seat_l),
        (nose_r, seat_l + 3),
        (nose_r + bead, seat_l + 4),
        (nose_r + bead, seat_l + 6.5),
        (nose_r, seat_l + 7.5),
        (nose_r, tip - 8.0),
        (nose_r - 1.5, tip - 8.0),
        (nose_r - 1.5, tip - 8.0 + SEAL_W),
        (nose_r, tip - 8.0 + SEAL_W),
        (nose_r, tip - C),
        (nose_r - C, tip)
    ]

    connector = turned_blank(profile)
    connector = connector.cut(
        cylinder_z(D / 2, -insert - 1, tip + 1)
    )

    # 四向卡扣窗口，保留足够的径向实体壁厚。
    grip = (
        cq.Workplane("YZ")
        .slot2D(P["qGripL"], P["qGripW"])
        .extrude(P["qGripDepth"] + 1.5)
        .translate((seat_r - P["qGripDepth"], 0, seat_l / 2))
        .val()
    )

    grips = [
        grip.rotate((0, 0, 0), (0, 0, 1), angle)
        for angle in (0, 90, 180, 270)
    ]
    connector = connector.cut(compound(grips))

    return connector.rotate((0, 0, 0), (0, 1, 0), -90).val()


quick_seed = make_quick_connector()
quick_in = quick_seed.translate((-L / 2, S, Z0))
quick_out = quick_seed.translate((-L / 2, -S, Z0))


# ============================================================
# 五、六件装配、分向爆炸及材料数据
# ============================================================

ASSEMBLED_PARTS = {
    "歧管本体": manifold.val(),
    "五通电子水阀": valve.val(),
    "电子水泵": pump.val(),
    "板式换热器": chiller,
    "进水快插接头": quick_in,
    "回水快插接头": quick_out
}

MATERIALS = {
    "歧管本体": "polymer",
    "五通电子水阀": "aluminum",
    "电子水泵": "aluminum",
    "板式换热器": "steel",
    "进水快插接头": "polymerLight",
    "回水快插接头": "polymerLight"
}

DENSITIES = {
    "歧管本体": P["rhoPolymer"],
    "五通电子水阀": P["rhoAluminum"],
    "电子水泵": P["rhoAluminum"],
    "板式换热器": P["rhoSteel"],
    "进水快插接头": P["rhoPolymer"],
    "回水快插接头": P["rhoPolymer"]
}

# 爆炸状态的最终分件位移，单位为毫米。
EXPLODE_VECTORS = {
    "歧管本体": (0.0, 0.0, 0.0),
    "五通电子水阀": (-38.0, 35.0, P["explodeValve"]),
    "电子水泵": (45.0, 38.0, P["explodePump"]),
    "板式换热器": (0.0, -62.0, P["explodeChiller"]),
    "进水快插接头": (-P["explodeQuick"], 24.0, 12.0),
    "回水快插接头": (-P["explodeQuick"], -24.0, -12.0)
}

# 第一阶段沿接口法向拔出，第二阶段沿各自方向展开。
# 按钮可将参数设为0或1，也可在两者之间连续插值。
def exploded_parts(progress):
    f = max(0.0, min(1.0, progress))
    if f == 0.0:
        return dict(ASSEMBLED_PARTS)

    initial = min(1.0, f / 0.12)
    travel = max(0.0, (f - 0.12) / 0.88)
    positioned = {}

    for key, shape in ASSEMBLED_PARTS.items():
        if key == "歧管本体":
            positioned[key] = shape
            continue

        if key in ("进水快插接头", "回水快插接头"):
            release = (-P["qInsert"] - 1.0, 0.0, 0.0)
        else:
            release = (0.0, 0.0, P["explodeLift"])

        target = EXPLODE_VECTORS[key]
        displacement = tuple(
            initial * release[j] + travel * (target[j] - release[j])
            for j in range(3)
        )
        positioned[key] = shape.translate(displacement)

    return positioned


PARTS = exploded_parts(P["explode"])
result = cq.Compound.makeCompound(list(PARTS.values()))

# 各部件净实体体积结合对应密度，由服务器分别核算干重并求和。
main_length = 2 * (L - P["end"] - P["qInsert"])
branch_length = sum(
    math.sqrt(
        (b[0] - a[0]) ** 2 +
        (b[1] - a[1]) ** 2 +
        (b[2] - a[2]) ** 2
    )
    for a, b in branch_paths
)

METRICS = [
    {
        "label": "装配部件数量",
        "value": round(float(len(PARTS)), 2),
        "unit": "件",
        "note": "歧管、阀、泵、板换及两个独立快插接头"
    },
    {
        "label": "主水路等径段总长",
        "value": round(main_length, 2),
        "unit": "mm",
        "note": "两条直径16毫米的主水路，扣除插接座长度"
    },
    {
        "label": "连接支路中心线长",
        "value": round(branch_length, 2),
        "unit": "mm",
        "note": "五条内部连接支路，不含垂直接口孔"
    },
    {
        "label": "换热板片数量",
        "value": round(float(HX_N), 2),
        "unit": "片",
        "note": "不锈钢平板简化，冷热介质流层交替布置"
    },
    {
        "label": "板间净流道高度",
        "value": round(HX_GAP, 3),
        "unit": "mm",
        "note": "扣除上下端板及板片实体厚度后的均布间隙"
    }
]
