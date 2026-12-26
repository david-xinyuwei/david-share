import cadquery as cq
import math

P = {
    "mode": 1,
    "n": 8,
    "kw": 150,
    "rho": 1020,
    "cp": 3900,
    "rw": 1000,
    "cw": 4180,
    "supply": 32,
    "dt": 10,
    "primaryDT": 12,
    "approach": 4,
    "dp": 250,
    "eta": 0.65,
    "seconds": 2,
    "normalWater": 18,
    "warmWater": 32,
    "normalOpening": 55,
    "leakOpening": 50,
    "warmOpening": 95,
    "leakRack": 5,
    "x": 1830,
    "pitch": 780,
    "cabW": 2200,
    "cabH": 2240,
    "cabD": 1510,
    "rackW": 700,
    "rackH": 2080,
    "rackD": 200,
    "trayW": 575,
    "trayH": 145,
    "trayD": 810,
    "plateW": 510,
    "plateH": 46,
    "plateD": 520,
    "main": 130,
    "branch": 50,
    "primary": 120,
    "mainWall": 6,
    "branchWall": 4,
    "primaryWall": 6,
    "mainY": -430,
    "supplyZ": 300,
    "returnZ": 1840,
    "rackFront": -625,
    "plateY": -280,
    "plateZ": 1030,
    "plateCover": 8,
    "channelDepth": 28,
    "channelCount": 8,
    "portOffset": 170,
    "portInsert": 4,
    "sealDepth": 2,
    "bendR": 135,
    "hxX": -630,
    "hxY": -160,
    "hxW": 690,
    "hxH": 1880,
    "hxPortOffset": 210,
    "hxFrontT": 44,
    "hxBackT": 36,
    "hxLayers": 24,
    "hxSheetT": 4,
    "hxGap": 18,
    "pumpX": 335,
    "pumpUpperZ": 900,
    "pumpRadius": 158,
    "riserLeft": -120,
    "riserRight": 900,
    "teeHalf": 135,
    "filterX": -140,
    "filterLength": 470,
    "tankX": 810,
    "tankR": 171,
    "valveOffset": 236,
    "primaryValveX": -1240,
    "primaryEndX": -1540,
    "sensorStart": 1035,
    "headerStart": 1460,
    "cabDeck": 60,
    "rackDeck": 50,
    "cornerR": 6,
    "chamfer": 0.8,
    "mountHole": 9,
    "mountBore": 16,
    "mountDepth": 9,
    "plateHole": 6.6,
    "plateBore": 11,
    "plateBoreDepth": 4,
    "aluminumDensity": 2.70,
    "copperDensity": 8.96,
    "steelDensity": 7.90,
    "frameDensity": 7.85,
    "brassDensity": 8.50,
    "polymerDensity": 1.40
}

DENSITY = P["aluminumDensity"]
NAME = "列级液冷分配单元与八柜冷却系统"

# 工况编号：1 正常，2 一号泵故障，3 五号柜隔离，4 温水冷却。
mode = int(P["mode"])
n = int(P["n"])
assert 1 <= mode <= 4
assert n >= 1
assert P["main"] > P["branch"]
assert P["plateH"] > P["plateCover"] + P["channelDepth"]

mode_name = {
    1: "正常运行",
    2: "一号泵故障切换",
    3: "五号柜漏液隔离",
    4: "温水冷却"
}[mode]

running_pump = 2 if mode == 2 else 1
isolated = int(P["leakRack"]) if mode == 3 else 0
active_count = n - (1 if 1 <= isolated <= n else 0)
water_in = P["warmWater"] if mode == 4 else P["normalWater"]
opening = P["warmOpening"] if mode == 4 else (
    P["leakOpening"] if mode == 3 else P["normalOpening"]
)

# 稳态集总热平衡；泵切换工况表示切换结束后的状态。
heat_kw = active_count * P["kw"]
secondary_in = max(P["supply"], water_in + P["approach"])
secondary_out = secondary_in + P["dt"]
water_out = water_in + P["primaryDT"]
mass_flow = heat_kw * 1000 / (P["cp"] * P["dt"])
volume_flow = mass_flow / P["rho"]
flow_m3h = volume_flow * 3600
primary_flow = heat_kw * 1000 * 3600 / (
    P["rw"] * P["cw"] * P["primaryDT"]
)
cold_approach = secondary_in - water_in
hot_approach = secondary_out - water_out
hydraulic_kw = P["dp"] * volume_flow
shaft_kw = hydraulic_kw / P["eta"]
hydraulic_ratio = 100 * hydraulic_kw / heat_kw if heat_kw else 0

O = (0, 0, 0)
X = (1, 0, 0)
Y = (0, 1, 0)
Z = (0, 0, 1)
F = (0, -1, 0)
DOWN = (0, 0, -1)

ym = P["mainY"]
zs = P["supplyZ"]
zr = P["returnZ"]
zc = (zs + zr) / 2
ri = P["main"] / 2
ro = ri + P["mainWall"]
bi = P["branch"] / 2
bo = bi + P["branchWall"]
pi = P["primary"] / 2
po = pi + P["primaryWall"]
bend = P["bendR"]
insert = P["portInsert"]
rack_xs = [P["x"] + i * P["pitch"] for i in range(n)]
header_end = rack_xs[-1] + P["rackW"] / 2 - 26

frame_parts = []
hx_parts = []
primary_parts = []
primary_valve_parts = []
pump1_parts = []
pump2_parts = []
service_parts = []
sensor_parts = []
supply_parts = []
return_parts = []
isolation_parts = []
coldplate_parts = []


def group(items):
    return cq.Compound.makeCompound(items)


def place(shape, point, axis="z"):
    if axis == "x":
        shape = shape.rotate(O, Y, 90)
    elif axis == "nx":
        shape = shape.rotate(O, Y, -90)
    elif axis == "f":
        shape = shape.rotate(O, X, 90)
    elif axis == "y":
        shape = shape.rotate(O, X, -90)
    elif axis == "down":
        shape = shape.rotate(O, Y, 180)
    return shape.translate(point)


def cyl(radius, length, point=O, direction=Z):
    return cq.Solid.makeCylinder(
        radius, length, cq.Vector(*point), cq.Vector(*direction)
    )


def box(w, d, h, x=0, y=0, z=0):
    return cq.Solid.makeBox(
        w, d, h, cq.Vector(x - w / 2, y - d / 2, z)
    )


def soft_fillet(wp, selector, radius):
    for r in (radius, radius / 2, radius / 4):
        try:
            return wp.edges(selector).fillet(r)
        except Exception:
            continue
    return wp


def soft_chamfer(wp, selector, size):
    for c in (size, size / 2, size / 4):
        try:
            return wp.faces(selector).edges("not %CIRCLE").chamfer(c)
        except Exception:
            continue
    return wp


def blank(w, d, h, radius=4, chamfer=0):
    wp = cq.Workplane("XY").box(w, d, h)
    if radius > 0:
        wp = soft_fillet(wp, "|Z", radius)
    if chamfer > 0:
        wp = soft_chamfer(wp, ">Z", chamfer)
    return wp.translate((0, 0, h / 2))


def spin(section):
    return (
        cq.Workplane("XZ")
        .polyline([(r, t) for t, r in section])
        .close()
        .revolve(360, (0, 0), (0, 1))
        .val()
    )


def turned(profile, bore=0):
    section = list(profile)
    section.append((profile[-1][0], bore))
    section.append((profile[0][0], bore))
    return spin(section)


def ring(length, outer, inner):
    return (
        cq.Workplane("XY")
        .circle(outer)
        .circle(inner)
        .extrude(length)
        .val()
    )


def tube_x(x0, x1, y, z, inner=ri, outer=ro):
    assert x1 > x0
    return place(ring(x1 - x0, outer, inner), (x0, y, z), "x")


def tube_z(z0, z1, x, y, inner=ri, outer=ro):
    assert z1 > z0
    return ring(z1 - z0, outer, inner).translate((x, y, z0))


def slot_solid(length, width, depth):
    return (
        cq.Workplane("XY")
        .slot2D(length, width)
        .extrude(depth)
        .val()
    )


def pipe_elbow_front(x, z, sign, inner, outer):
    elbow = (
        cq.Workplane("XZ")
        .circle(outer)
        .circle(inner)
        .revolve(90, (sign * bend, 0), (sign * bend, sign))
        .val()
    )
    return elbow.translate((x, ym + bend, z))


def pipe_elbow_up(x, z, sign):
    elbow = (
        cq.Workplane("XY")
        .circle(ro)
        .circle(ri)
        .revolve(90, (sign * bend, 0), (sign * bend, sign))
        .val()
    )
    return elbow.translate((x, ym, z - bend))


def deck(w, d, h, holes):
    wp = blank(w, d, h, P["cornerR"], P["chamfer"])
    return (
        wp.faces(">Z")
        .workplane()
        .pushPoints(holes)
        .cboreHole(P["mountHole"], P["mountBore"], P["mountDepth"])
        .val()
    )


# 01 柜体框架、背部电气腔及安装底座。
cw = P["cabW"]
ch = P["cabH"]
cd = P["cabD"]
deck_h = P["cabDeck"]

cab_holes = [
    (sx * (cw / 2 - 120), sy * (cd / 2 - 145))
    for sx in (-1, 1) for sy in (-1, 1)
]
frame_parts.append(deck(cw, cd, deck_h, cab_holes))
cab_roof = blank(cw, cd, deck_h, 6, 0.8).val()
frame_parts.append(cab_roof.translate((0, 0, ch - deck_h)))

post_height = ch - 2 * deck_h
post = (
    cq.Workplane("XY")
    .rect(65, 65)
    .rect(53, 53)
    .extrude(post_height)
    .val()
)
for sx in (-1, 1):
    for py in (-710, 620):
        frame_parts.append(
            post.translate((sx * (cw / 2 - 45), py, deck_h))
        )

back_w = cw - 36
back_d = 100
back = blank(back_w, back_d, post_height, 5, 0.5).val()
back_void = box(
    back_w - 24, back_d - 9, post_height - 24, 0, -5.5, 12
)
back = back.cut(back_void)
frame_parts.append(back.translate((0, cd / 2 - back_d / 2, deck_h)))

# 操作面板：浅铭牌凹区、分支状态灯及独立泵选择标志。
panel_w = cw - 350
panel_h = 140
panel_d = 90
panel = blank(panel_w, panel_h, panel_d, 6, 0.8).val()
panel_pocket = box(395, 80, 1.3, -560, 0, panel_d - 0.3)
panel = panel.cut(panel_pocket)
panel_z = ch - deck_h - panel_h / 2
panel_y = -640
frame_parts.append(place(panel, (0, panel_y, panel_z), "f"))

indicator = turned(
    [(0, 18), (4, 18), (4, 15), (9, 15), (10, 14)]
)
indicator_bar = box(21, 5, 3, 0, 0, 10)
for i in range(n):
    px = -135 + i * 112
    point = (px, panel_y - panel_d, panel_z)
    sensor_parts.append(place(indicator, point, "f"))
    bar_angle = 0 if i + 1 == isolated else 90
    bar_shape = indicator_bar.rotate(O, Z, bar_angle)
    sensor_parts.append(place(bar_shape, point, "f"))

# 02 板换：两种介质分别通过交替板间隙，非工作端口由隔套贯穿。
hx_x = P["hxX"]
hx_y = P["hxY"]
hx_w = P["hxW"]
hx_h = P["hxH"]
hx_ft = P["hxFrontT"]
hx_bt = P["hxBackT"]
hx_gap = P["hxGap"]
hx_sheet_t = P["hxSheetT"]
hx_layers = int(P["hxLayers"])
hx_dx = P["hxPortOffset"]
hx_dz = (zr - zs) / 2
hx_bottom = zc - hx_h / 2
hx_stack = hx_layers * (hx_gap + hx_sheet_t)
hx_back_y = hx_y + hx_ft + hx_stack
hx_total_d = hx_ft + hx_stack + hx_bt

hx_ports = [
    (-hx_dx, -hx_dz, pi, po),
    (-hx_dx, hx_dz, pi, po),
    (hx_dx, -hx_dz, ri, ro),
    (hx_dx, hx_dz, ri, ro)
]

hx_front = blank(hx_w, hx_h, hx_ft, 6, 1).val()
hx_front_tools = []
for px, pz, bore, outside in hx_ports:
    cutter = turned([
        (-1, bore),
        (hx_ft - insert, bore),
        (hx_ft - insert, outside + 0.08),
        (hx_ft + 1, outside + 0.08)
    ])
    hx_front_tools.append(cutter.translate((px, pz, 0)))

for sx in (-1, 1):
    for sz in (-1, 1):
        hx_front_tools.append(
            cyl(6.6, hx_ft + 2, (sx * 300, sz * 880, -1))
        )
hx_front = hx_front.cut(group(hx_front_tools))

hx_marks = [
    box(330, 92, 1.3, 0, 0, hx_ft - 0.3)
]
hx_slot = slot_solid(380, 18, 3)
for sign in (-1, 1):
    hx_marks.append(hx_slot.translate((0, sign * 115, hx_ft - 2)))
hx_front = hx_front.cut(group(hx_marks))
hx_parts.append(place(hx_front, (hx_x, hx_y + hx_ft, zc), "f"))

hx_back = blank(hx_w, hx_h, hx_bt, 6, 0.8).val()
hx_parts.append(
    place(hx_back, (hx_x, hx_back_y + hx_bt, zc), "f")
)

sheet = blank(hx_w - 12, hx_h - 12, hx_sheet_t, 5).val()
sheet_holes = [
    cyl(bore, hx_sheet_t + 2, (px, pz, -1))
    for px, pz, bore, outside in hx_ports
]
sheet = sheet.cut(group(sheet_holes))

spacer = (
    cq.Workplane("XY")
    .rect(hx_w - 30, hx_h - 30)
    .rect(hx_w - 70, hx_h - 70)
    .extrude(hx_gap)
    .val()
)
bypass_primary = ring(hx_gap, pi + 10, pi)
bypass_secondary = ring(hx_gap, ri + 10, ri)

for i in range(hx_layers):
    y0 = hx_y + hx_ft + i * (hx_sheet_t + hx_gap)
    hx_parts.append(place(sheet, (hx_x, y0 + hx_sheet_t, zc), "f"))
    gap_back = y0 + hx_sheet_t + hx_gap
    hx_parts.append(place(spacer, (hx_x, gap_back, zc), "f"))
    primary_bypass = i % 2 == 0
    bx = -hx_dx if primary_bypass else hx_dx
    bypass_shape = bypass_primary if primary_bypass else bypass_secondary
    for sz in (-1, 1):
        hx_parts.append(
            place(
                bypass_shape,
                (hx_x + bx, gap_back, zc + sz * hx_dz),
                "f"
            )
        )

# 板换承重滑座。
hx_foot_h = hx_bottom - deck_h
hx_foot = blank(78, hx_total_d - 12, hx_foot_h, 5, 0.6).val()
for sx in (-1, 1):
    frame_parts.append(
        hx_foot.translate((
            hx_x + sx * 280,
            hx_y + hx_total_d / 2,
            deck_h
        ))
    )

# 板换接口：真实通孔、凸缘、定位止口及端部倒角。
def hx_adapter(inner, outer):
    length = hx_y - (ym + bend) + insert
    return turned([
        (0, outer),
        (28, outer),
        (28, outer + 11),
        (38, outer + 11),
        (38, outer),
        (length - insert - 24, outer),
        (length - insert - 24, outer + 30),
        (length - insert - 23, outer + 31),
        (length - insert - 1, outer + 31),
        (length - insert, outer + 30),
        (length - insert, outer),
        (length - 0.8, outer),
        (length, outer - 0.8)
    ], inner)


primary_hx_x = hx_x - hx_dx
secondary_hx_x = hx_x + hx_dx
primary_adapter = hx_adapter(pi, po)
secondary_adapter = hx_adapter(ri, ro)

for z, secondary_group in ((zs, supply_parts), (zr, return_parts)):
    primary_parts.append(
        place(primary_adapter, (primary_hx_x, ym + bend, z), "y")
    )
    primary_parts.append(
        pipe_elbow_front(primary_hx_x, z, -1, pi, po)
    )
    secondary_group.append(
        place(secondary_adapter, (secondary_hx_x, ym + bend, z), "y")
    )
    secondary_group.append(
        pipe_elbow_front(secondary_hx_x, z, 1, ri, ro)
    )

# 共用电子阀模板：贯通阀腔、双侧法兰、蝶板、执行器与机械指示条。
def valve_fixed(radius):
    r = radius
    body = blank(3.6 * r, 3.4 * r, 3.2 * r, 5, 0.8).val()
    body = body.translate((0, 0, -1.6 * r))
    body = body.cut(cyl(r, 3.2 * r + 2, (0, 0, -1.6 * r - 1)))

    flange = turned([
        (0, 1.90 * r),
        (0.8, 1.90 * r + 0.8),
        (0.8 * r - 0.8, 1.90 * r + 0.8),
        (0.8 * r, 1.90 * r)
    ], r)

    lower = flange.translate((0, 0, -2.4 * r))
    upper = flange.translate((0, 0, 1.6 * r))

    stem = turned([
        (0, 0.58 * r),
        (0.18 * r, 0.58 * r),
        (0.18 * r, 0.33 * r),
        (0.65 * r, 0.33 * r)
    ])

    motor = blank(3.6 * r, 2.8 * r, 1.6 * r, 5, 0.8).val()
    dial = turned([
        (0, 0.82 * r),
        (0.12 * r, 0.82 * r),
        (0.2 * r, 0.74 * r)
    ])

    return group([
        body,
        lower,
        upper,
        place(stem, (0, -1.7 * r, 0), "f"),
        place(motor, (0, -2.35 * r, 0), "f"),
        place(dial, (0, -3.95 * r, 0), "f")
    ])


def valve_state(radius, percent):
    r = radius
    angle = 90 * percent / 100
    disk_r = r if percent == 0 else r * 0.992
    disk = cyl(disk_r, 0.14 * r, (0, 0, -0.07 * r))
    disk = disk.rotate(O, Y, angle)
    pointer = box(1.16 * r, 0.18 * r, 0.12 * r)
    pointer = pointer.rotate(O, Z, angle)
    pointer = place(pointer, (0, -4.15 * r, 0), "f")
    return group([disk, pointer])


branch_valve_body = valve_fixed(bi)
branch_valve_open = valve_state(bi, 100)
branch_valve_closed = valve_state(bi, 0)

# 03、04 一次侧设施水接口；供水比例阀随工况调整。
primary_x0 = P["primaryEndX"]
primary_x1 = primary_hx_x - bend
pvx = P["primaryValveX"]
pv_half = 2.4 * pi

primary_valve_parts.append(
    place(valve_fixed(pi), (pvx, ym, zs), "x")
)
primary_valve_parts.append(
    place(valve_state(pi, opening), (pvx, ym, zs), "x")
)

primary_parts.append(
    tube_x(primary_x0 + 70, pvx - pv_half, ym, zs, pi, po)
)
primary_parts.append(
    tube_x(pvx + pv_half, primary_x1, ym, zs, pi, po)
)
primary_parts.append(
    tube_x(primary_x0 + 70, primary_x1, ym, zr, pi, po)
)

facility_end = turned([
    (0, po - 0.8),
    (0.8, po),
    (20, po),
    (20, po + 4),
    (29, po + 4),
    (29, po),
    (40, po),
    (40, po + 27),
    (42, po + 29),
    (62, po + 29),
    (64, po + 27),
    (64, po),
    (70, po)
], pi)
for z in (zs, zr):
    primary_parts.append(place(facility_end, (primary_x0, ym, z), "x"))

# 05、06 二次侧双泵并联总管。
left_riser = P["riserLeft"]
right_riser = P["riserRight"]
tee_half = P["teeHalf"]
pump_x = P["pumpX"]
pump_upper_z = P["pumpUpperZ"]
secondary_x0 = secondary_hx_x + bend

# 真正连通的三通，内外轮廓分别融合后一次挖空。
tee_outer = (
    cq.Workplane("XY")
    .newObject([cyl(ro, 2 * tee_half, (-tee_half, 0, 0), X)])
    .union(cyl(ro, tee_half, O, Z))
)
tee_inner = (
    cq.Workplane("XY")
    .newObject([cyl(ri, 2 * tee_half + 2, (-tee_half - 1, 0, 0), X)])
    .union(cyl(ri, tee_half + 1, O, Z))
)
tee = tee_outer.cut(tee_inner).val()

for rx in (left_riser, right_riser):
    supply_parts.append(tee.translate((rx, ym, zs)))
    supply_parts.append(
        tube_z(zs + tee_half, pump_upper_z - bend, rx, ym)
    )

supply_parts.append(
    tube_x(secondary_x0, left_riser - tee_half, ym, zs)
)
supply_parts.append(pipe_elbow_up(left_riser, pump_upper_z, 1))
supply_parts.append(pipe_elbow_up(right_riser, pump_upper_z, -1))

riser_collar = ring(22, ro + 12, ro)
for rx in (left_riser, right_riser):
    for z0 in (zs + tee_half + 20, pump_upper_z - bend - 42):
        supply_parts.append(riser_collar.translate((rx, ym, z0)))

# 离心泵壳体：水平进出口与竖直蜗壳内腔相交。
pump_r = P["pumpRadius"]
pump_half_length = 225
pump_outer = (
    cq.Workplane("XY")
    .newObject([cyl(pump_r, 260, (0, 0, -130))])
    .union(cyl(ro + 5, 2 * pump_half_length,
               (-pump_half_length, 0, 0), X))
)
pump_inner = (
    cq.Workplane("XY")
    .newObject([cyl(pump_r - 31, 188, (0, 0, -94))])
    .union(cyl(ri, 2 * pump_half_length + 2,
               (-pump_half_length - 1, 0, 0), X))
)
pump_shell = pump_outer.cut(pump_inner).val()

pump_flange = turned([
    (0, 103),
    (1, 104),
    (21, 104),
    (22, 103)
], ro + 5)

pump_motor = turned([
    (130, 124),
    (135, 129),
    (151, 129),
    (156, 124),
    (156, 102),
    (175, 102),
    (175, 112),
    (294, 112),
    (294, 120),
    (306, 120),
    (316, 110),
    (325, 110)
])

motor_fin = ring(5, 125, 112)
drive = blank(218, 208, 80, 6, 0.8).val()
drive_recesses = [
    box(112, 1.3, 38, -26, -103.65, 21),
    box(24, 1.3, 38, 65, -103.65, 21)
]
drive = drive.cut(group(drive_recesses))
drive_dial = turned([(0, 14), (4, 14), (6, 12)])

impeller_hub = turned([
    (-55, 36),
    (-49, 42),
    (49, 42),
    (55, 36)
])
impeller_blade = box(65, 7, 34, 77, 0, -17)
impeller_blades = [
    impeller_blade.rotate(O, Z, k * 45) for k in range(8)
]
pump_rotor = group([impeller_hub] + impeller_blades)

# 泵端连接件和止回阀均有真实通道。
pump_inlet_length = pump_x - pump_half_length - (left_riser + tee_half)
pump_outlet_length = right_riser - tee_half - (pump_x + pump_half_length)
pump_inlet = turned([
    (0, ro),
    (pump_inlet_length - 24, ro),
    (pump_inlet_length - 24, 102),
    (pump_inlet_length - 23, 103),
    (pump_inlet_length - 1, 103),
    (pump_inlet_length, 102)
], ri)

check_body = turned([
    (0, 102),
    (1, 103),
    (22, 103),
    (23, 102),
    (23, ro),
    (49, ro),
    (49, 91),
    (59, 101),
    (129, 101),
    (139, 91),
    (139, ro),
    (pump_outlet_length, ro)
], ri)

for pump_id, pump_z, pump_items in (
    (1, zs, pump1_parts),
    (2, pump_upper_z, pump2_parts)
):
    pump_origin = (pump_x, ym, pump_z)
    pump_items.append(pump_shell.translate(pump_origin))
    pump_items.append(pump_rotor.translate(pump_origin))
    pump_items.append(pump_motor.translate(pump_origin))
    pump_items.append(
        place(pump_flange, (pump_x - pump_half_length, ym, pump_z), "x")
    )
    pump_items.append(
        place(pump_flange, (pump_x + pump_half_length - 22, ym, pump_z), "x")
    )
    for j in range(7):
        pump_items.append(
            motor_fin.translate((pump_x, ym, pump_z + 181 + j * 16))
        )

    pump_items.append(drive.translate((pump_x, ym, pump_z + 325)))
    dial_at = (pump_x + 65, ym - 104, pump_z + 365)
    pump_items.append(place(drive_dial, dial_at, "f"))
    drive_pointer = box(18, 4, 3, 0, 0, 6)
    if pump_id == running_pump:
        drive_pointer = drive_pointer.rotate(O, Z, 90)
    pump_items.append(place(drive_pointer, dial_at, "f"))

    supply_parts.append(
        place(pump_inlet, (left_riser + tee_half, ym, pump_z), "x")
    )
    outlet_at = (pump_x + pump_half_length, ym, pump_z)
    pump_items.append(place(check_body, outlet_at, "x"))

    check_radius = ri * 0.99 if pump_id == running_pump else ri
    check_disk = cyl(check_radius, 7, (0, 0, -3.5))
    if pump_id == running_pump:
        check_disk = check_disk.rotate(O, Y, 90)
    pump_items.append(
        place(
            check_disk,
            (pump_x + pump_half_length + 94, ym, pump_z),
            "x"
        )
    )

# 下泵承台与上泵支撑梁。
lower_foot = blank(216, 226, zs - 130 - deck_h, 5, 0.8).val()
frame_parts.append(lower_foot.translate((pump_x, ym, deck_h)))
upper_support = blank(204, 1180, 40, 5, 0.8).val()
frame_parts.append(
    upper_support.translate((pump_x, 65, pump_upper_z - 170))
)

# 07 回液过滤器：变截面滤壳与贯穿式多孔滤网。
filter_x = P["filterX"]
filter_l = P["filterLength"]
return_parts.append(tube_x(secondary_x0, filter_x, ym, zr))

filter_shell = spin([
    (0, ro),
    (24, ro),
    (24, 94),
    (42, 94),
    (42, 82),
    (86, 122),
    (112, 122),
    (112, 132),
    (130, 132),
    (130, 122),
    (filter_l - 95, 122),
    (filter_l - 53, 82),
    (filter_l - 53, 94),
    (filter_l - 30, 94),
    (filter_l - 30, ro),
    (filter_l, ro),
    (filter_l, ri),
    (filter_l - 58, ri),
    (filter_l - 104, 104),
    (97, 104),
    (51, ri),
    (0, ri)
])
filter_shell = place(filter_shell, (filter_x, ym, zr), "x")
drain_x = filter_x + 178
drain_hole = cyl(15.05, 60, (drain_x, ym - 88, zr), F)
filter_shell = filter_shell.cut(drain_hole)
service_parts.append(filter_shell)

drain_plug = turned([
    (0, 14.9),
    (6, 14.9),
    (6, 25),
    (16, 25),
    (16, 20),
    (35, 20),
    (36, 19)
])
service_parts.append(
    place(drain_plug, (drain_x, ym - 116, zr), "f")
)

screen_points = [(0, 0)]
for count, radius in ((6, 38), (12, 76)):
    for j in range(count):
        a = 2 * math.pi * j / count
        screen_points.append((radius * math.cos(a), radius * math.sin(a)))
screen = (
    cq.Workplane("XY")
    .circle(104)
    .pushPoints(screen_points)
    .circle(14)
    .extrude(5)
    .val()
)
service_parts.append(
    place(screen, (filter_x + 270, ym, zr), "x")
)

# 膨胀补液罐：空心压力容器、锥形封头、连接颈和底端补液口。
tank_x = P["tankX"]
tank_r = P["tankR"]
tank_feed = tube_x(
    filter_x + filter_l, P["sensorStart"], ym, zr
)
tank_feed = tank_feed.cut(
    cyl(31.05, 100, (tank_x, ym, zr), DOWN)
)
return_parts.append(tank_feed)

tank = spin([
    (54, 31),
    (92, 31),
    (92, 47),
    (108, 47),
    (108, 31),
    (150, 31),
    (169, 65),
    (198, 130),
    (220, tank_r - 10),
    (238, tank_r),
    (596, tank_r),
    (612, tank_r - 8),
    (636, 125),
    (662, 58),
    (674, 30),
    (697, 30),
    (697, 20),
    (669, 20),
    (654, 53),
    (628, 119),
    (605, tank_r - 15),
    (592, tank_r - 7),
    (242, tank_r - 7),
    (226, tank_r - 17),
    (205, 124),
    (176, 59),
    (156, 23),
    (54, 23)
])
service_parts.append(place(tank, (tank_x, ym, zr), "down"))

fill_cap = turned([
    (0, 30),
    (4, 30),
    (4, 37),
    (18, 37),
    (19, 36)
])
service_parts.append(
    place(fill_cap, (tank_x, ym, zr - 697), "down")
)

tank_band = ring(22, tank_r + 5, tank_r)
for offset in (295, 543):
    service_parts.append(
        place(tank_band, (tank_x, ym, zr - offset), "down")
    )

# 08 供回液各三个测点：温度、压力及流量。
sensor_xs = [1130, 1255, 1380]
sensor_start = P["sensorStart"]
header_start = P["headerStart"]
sensor_length = header_start - sensor_start

sensor_spool = place(ring(sensor_length, ro, ri), O, "x")
sensor_bores = [
    cyl(11.05, 50, (x - sensor_start, -45, 0), F)
    for x in sensor_xs
]
sensor_spool = sensor_spool.cut(group(sensor_bores))

gauge = turned([
    (58, 11),
    (76, 11),
    (76, 20),
    (88, 20),
    (88, 13),
    (111, 13),
    (111, 41),
    (115, 45),
    (143, 45),
    (145, 43)
])
gauge_face = turned([
    (145, 36),
    (148, 36),
    (149, 35)
])
gauge_pointer = box(40, 4, 3, 9, 0, 149)

for z, pipe_items in ((zs, supply_parts), (zr, return_parts)):
    pipe_items.append(sensor_spool.translate((sensor_start, ym, z)))
    temperature = secondary_in if z == zs else secondary_out
    angle_values = [
        135 - 270 * temperature / 80,
        135 - 270 * (P["dp"] if z == zs else 60) / 400,
        135 - 270 * flow_m3h / 160
    ]
    for j, gx in enumerate(sensor_xs):
        gauge_point = (gx, ym, z)
        sensor_parts.append(place(gauge, gauge_point, "f"))
        sensor_parts.append(place(gauge_face, gauge_point, "f"))
        pointer = gauge_pointer.rotate(O, Z, angle_values[j])
        sensor_parts.append(place(pointer, gauge_point, "f"))

# 09、10 供回液主管，各支路采用真正贯穿管壁的径向接孔。
main_length = header_end - header_start
main_template = place(ring(main_length, ro, ri), O, "x")
header_cap = turned([
    (0, ro),
    (4, ro),
    (4, ro + 19),
    (6, ro + 21),
    (20, ro + 21),
    (22, ro + 19)
])
header_collar = ring(28, ro + 11, ro)

for z, sign, pipe_items in (
    (zs, 1, supply_parts),
    (zr, -1, return_parts)
):
    tap_tools = []
    for rx in rack_xs:
        px = rx - sign * P["portOffset"]
        tap_tools.append(
            cyl(
                bo + 0.05,
                ro + 10,
                (px - header_start, 0, 0),
                (0, 0, sign)
            )
        )
    manifold = main_template.cut(group(tap_tools))
    pipe_items.append(manifold.translate((header_start, ym, z)))
    pipe_items.append(place(header_cap, (header_end, ym, z), "x"))

    for i in range(n - 1):
        cx = (rack_xs[i] + rack_xs[i + 1]) / 2
        pipe_items.append(place(header_collar, (cx - 14, ym, z), "x"))

# 11 支路管组：主管插入段、阀端法兰、快接套筒与插芯。
valve_offset = P["valveOffset"]
branch_valve_half = 2.4 * bi
tap_insert = math.sqrt(ri * ri - bo * bo) - 4

def branch_pipes(distance):
    valve_start = valve_offset - branch_valve_half
    valve_end = valve_offset + branch_valve_half
    joint = distance - 202
    assert valve_start > tap_insert + 50
    assert joint > valve_end + 100

    root = turned([
        (tap_insert, bo - 0.6),
        (tap_insert + 0.6, bo),
        (104, bo),
        (104, 38),
        (116, 38),
        (116, bo),
        (valve_start - 15, bo),
        (valve_start - 15, 46),
        (valve_start - 14, 47),
        (valve_start - 1, 47),
        (valve_start, 46)
    ], bi)

    socket = spin([
        (valve_end, 46),
        (valve_end + 1, 47),
        (valve_end + 15, 47),
        (valve_end + 15, bo),
        (joint - 76, bo),
        (joint - 65, 39),
        (joint - 57, 39),
        (joint - 57, 45),
        (joint - 44, 45),
        (joint - 44, 41),
        (joint - 36, 41),
        (joint - 36, 45),
        (joint - 8, 45),
        (joint, 41),
        (joint, 34.05),
        (joint - 28, 34.05),
        (joint - 28, bi),
        (valve_end, bi)
    ])

    plug = turned([
        (joint - 28, 33.2),
        (joint - 27.2, 34),
        (joint - 20, 34),
        (joint - 20, 31.6),
        (joint - 16, 31.6),
        (joint - 16, 34),
        (joint, 34),
        (joint, 40),
        (joint + 14, 40),
        (joint + 22, bo),
        (distance - 23, bo),
        (distance - 23, 39),
        (distance - 22, 40),
        (distance - 1, 40),
        (distance, 39),
        (distance, bo),
        (distance + insert - 0.8, bo),
        (distance + insert, bo - 0.8)
    ], bi)

    return group([root, socket, plug])


plate_z = P["plateZ"]
plate_h = P["plateH"]
lower_branch = branch_pipes(plate_z - zs)
upper_branch = branch_pipes(zr - plate_z - plate_h)

# 机柜支架：后部空腔、通风腰孔、前立柱及空心承载托盘。
rack_w = P["rackW"]
rack_h = P["rackH"]
rack_d = P["rackD"]
rack_front = P["rackFront"]
tray_w = P["trayW"]
tray_h = P["trayH"]
tray_d = P["trayD"]
rack_deck = P["rackDeck"]
rack_back_front = rack_front + tray_d
rack_total_d = tray_d + rack_d
rack_center_y = rack_front + rack_total_d / 2
rack_back_y = rack_back_front + rack_d / 2
tray_center_y = rack_front + tray_d / 2
rack_inner_h = rack_h - 2 * rack_deck

rack_holes = [
    (sx * (rack_w / 2 - 32), sy * (rack_total_d / 2 - 126))
    for sx in (-1, 1) for sy in (-1, 1)
]
rack_base = deck(rack_w, rack_total_d, rack_deck, rack_holes)
rack_top = blank(rack_w, rack_total_d, rack_deck, 6, 0.8).val()

rack_back = blank(rack_w, rack_d, rack_inner_h, 6, 0.8).val()
rack_back_void = box(
    rack_w - 24,
    rack_d - 9,
    rack_inner_h - 24,
    0,
    5.5,
    12
)
rack_back = rack_back.cut(rack_back_void)

vent = slot_solid(220, 18, 18)
vent_tools = []
for sx in (-1, 1):
    for z0 in (165, 225, 285, 345, 405, 465,
               1400, 1460, 1520, 1580, 1640, 1700, 1760):
        vent_tools.append(
            place(vent, (sx * 143, -rack_d / 2 + 15, z0), "f")
        )
rack_back = rack_back.cut(group(vent_tools))

rack_post = (
    cq.Workplane("XY")
    .rect(50, 50)
    .rect(40, 40)
    .extrude(rack_inner_h)
    .val()
)

tray = blank(tray_w, tray_d, tray_h, 5, 0.8).val()
tray_cavity = box(tray_w - 16, tray_d - 16, tray_h - 7, 0, 0, -1)
tray = tray.cut(tray_cavity)

plate_w = P["plateW"]
plate_d = P["plateD"]
plate_y = P["plateY"]
plate_cover_h = P["plateCover"]
plate_base_h = plate_h - plate_cover_h
port_y = ym - plate_y
port_dx = P["portOffset"]
mount_points = [
    (sx * (plate_w / 2 - 21), sy * (plate_d / 2 - 26))
    for sx in (-1, 1) for sy in (-1, 1)
]

tray_tools = [
    cyl(45, tray_h + 2, (-port_dx, ym - tray_center_y, -1))
]
for px, py in mount_points:
    tray_tools.append(
        cyl(
            P["plateHole"] / 2,
            tray_h + 2,
            (px, py + plate_y - tray_center_y, -1)
        )
    )
tray = tray.cut(group(tray_tools))

# 12 冷板：底部进口、顶部出口、八条并联流道与两端集流腔。
plate_base = blank(plate_w, plate_d, plate_base_h, 6, 0.8).val()
channel_depth = P["channelDepth"]
cavity_w = plate_w - 90
cavity_d = plate_d - 96
channel_count = int(P["channelCount"])
fin_width = 13
fin_length = 264
channel_floor = plate_base_h - channel_depth
channel_pitch = cavity_d / channel_count

cavity = blank(cavity_w, cavity_d, channel_depth + 1, 5).val()
fin_tools = [
    box(
        fin_length,
        fin_width,
        channel_depth + 3,
        0,
        -cavity_d / 2 + i * channel_pitch,
        -1
    )
    for i in range(1, channel_count)
]
cavity = cavity.cut(group(fin_tools))
plate_base = plate_base.cut(cavity.translate((0, 0, channel_floor)))

seal_depth = P["sealDepth"]
seal_tool = (
    cq.Workplane("XY")
    .rect(cavity_w + 24, cavity_d + 24)
    .rect(cavity_w + 12, cavity_d + 12)
    .extrude(seal_depth + 1)
)
seal_tool = soft_fillet(seal_tool, "|Z", 3)
plate_base = plate_base.cut(
    seal_tool.val().translate((0, 0, plate_base_h - seal_depth))
)

plate_base_tools = [
    turned([
        (-1, bo + 0.08),
        (insert, bo + 0.08),
        (insert, bi),
        (channel_floor + 1, bi)
    ]).translate((-port_dx, port_y, 0))
]
for px, py in mount_points:
    plate_base_tools.append(
        cyl(P["plateHole"] / 2, plate_base_h + 2, (px, py, -1))
    )
plate_base = plate_base.cut(group(plate_base_tools))

plate_lid = blank(plate_w, plate_d, plate_cover_h, 6, 0.6)
plate_lid = (
    plate_lid.faces(">Z")
    .workplane()
    .pushPoints(mount_points)
    .cboreHole(
        P["plateHole"],
        P["plateBore"],
        P["plateBoreDepth"]
    )
    .val()
)

outlet_tool = turned([
    (-1, bi),
    (plate_cover_h - insert, bi),
    (plate_cover_h - insert, bo + 0.08),
    (plate_cover_h + 1, bo + 0.08)
]).translate((port_dx, port_y, 0))

lid_slot = slot_solid(150, 12, 1.6)
lid_tools = [
    outlet_tool,
    box(160, 66, 1.3, 0, 38, plate_cover_h - 0.3),
    lid_slot.translate((-116, 174, plate_cover_h - 0.6)),
    lid_slot.translate((116, 174, plate_cover_h - 0.6))
]
plate_lid = plate_lid.cut(group(lid_tools))
plate_assembly = group([
    plate_base,
    plate_lid.translate((0, 0, plate_base_h))
])

# 重复结构只建造一次；通过变换复制实体，避免逐柜布尔运算。
for index, rx in enumerate(rack_xs, 1):
    frame_parts.append(rack_base.translate((rx, rack_center_y, 0)))
    frame_parts.append(
        rack_top.translate((rx, rack_center_y, rack_h - rack_deck))
    )
    frame_parts.append(
        rack_back.translate((rx, rack_back_y, rack_deck))
    )

    for sx in (-1, 1):
        frame_parts.append(
            rack_post.translate((
                rx + sx * (tray_w / 2 + 25),
                rack_front + 45,
                rack_deck
            ))
        )

    frame_parts.append(
        tray.translate((rx, tray_center_y, plate_z - tray_h))
    )
    coldplate_parts.append(
        plate_assembly.translate((rx, plate_y, plate_z))
    )

    branch_x_supply = rx - port_dx
    branch_x_return = rx + port_dx
    supply_parts.append(
        lower_branch.translate((branch_x_supply, ym, zs))
    )
    return_parts.append(
        place(upper_branch, (branch_x_return, ym, zr), "down")
    )

    branch_state = (
        branch_valve_closed if index == isolated else branch_valve_open
    )
    supply_valve_point = (
        branch_x_supply, ym, zs + valve_offset
    )
    return_valve_point = (
        branch_x_return, ym, zr - valve_offset
    )

    isolation_parts.append(
        branch_valve_body.translate(supply_valve_point)
    )
    isolation_parts.append(
        branch_state.translate(supply_valve_point)
    )
    isolation_parts.append(
        place(branch_valve_body, return_valve_point, "down")
    )
    isolation_parts.append(
        place(branch_state, return_valve_point, "down")
    )

# 系统级复合装配：部件树直接复用上述实体，不重复构造。
frame_assembly = group(frame_parts)
hx_assembly = group(hx_parts)
primary_assembly = group(primary_parts)
primary_valve_assembly = group(primary_valve_parts)
pump1_assembly = group(pump1_parts)
pump2_assembly = group(pump2_parts)
service_assembly = group(service_parts)
sensor_assembly = group(sensor_parts)
supply_assembly = group(supply_parts)
return_assembly = group(return_parts)
isolation_assembly = group(isolation_parts)
coldplate_assembly = group(coldplate_parts)

PARTS = {
    "01 柜架与托盘": frame_assembly,
    "02 钎焊板换": hx_assembly,
    "03 一次侧配管": primary_assembly,
    "04 电子比例阀": primary_valve_assembly,
    "05 一号电子泵": pump1_assembly,
    "06 二号电子泵": pump2_assembly,
    "07 过滤与补液": service_assembly,
    "08 温压流仪表": sensor_assembly,
    "09 供液管与快接": supply_assembly,
    "10 回液管与快接": return_assembly,
    "11 支路电子阀": isolation_assembly,
    "12 机柜冷板": coldplate_assembly
}

MATERIALS = {
    "01 柜架与托盘": "powderCoat",
    "02 钎焊板换": "copper",
    "03 一次侧配管": "steel",
    "04 电子比例阀": "steelDark",
    "05 一号电子泵": "anodized" if running_pump == 1 else "aluminumCast",
    "06 二号电子泵": "anodized" if running_pump == 2 else "aluminumCast",
    "07 过滤与补液": "steel",
    "08 温压流仪表": "brass",
    "09 供液管与快接": "anodized",
    "10 回液管与快接": "copper",
    "11 支路电子阀": "steelDark",
    "12 机柜冷板": "aluminum"
}

# 各类别按示意材料赋密度，不含冷却液、柜内电子设备和未建模零件。
DENSITIES = {
    "01 柜架与托盘": P["frameDensity"],
    "02 钎焊板换": P["copperDensity"],
    "03 一次侧配管": P["steelDensity"],
    "04 电子比例阀": P["steelDensity"],
    "05 一号电子泵": P["aluminumDensity"],
    "06 二号电子泵": P["aluminumDensity"],
    "07 过滤与补液": P["steelDensity"],
    "08 温压流仪表": P["brassDensity"],
    "09 供液管与快接": P["aluminumDensity"],
    "10 回液管与快接": P["copperDensity"],
    "11 支路电子阀": P["steelDensity"],
    "12 机柜冷板": P["aluminumDensity"]
}

result = cq.Compound.makeCompound(list(PARTS.values()))

# 五阶段热流路径：
# 一、机柜冷板吸热；二、回液汇流并经过滤；
# 三、板换交替板间隙换热；四、设施冷却水排热；
# 五、运行泵增压后经主管与支路阀向各机柜分配。
METRICS = [
    {
        "label": "总热负荷",
        "value": round(heat_kw, 2),
        "unit": "kW",
        "note": (
            f"{mode_name}，{active_count} 柜各 {P['kw']} 千瓦，"
            f"{running_pump} 号泵运行"
        )
    },
    {
        "label": "二次侧体积流量",
        "value": round(flow_m3h, 3),
        "unit": "m³/h",
        "note": (
            f"百分之二十五丙二醇溶液，质量流量 {mass_flow:.2f} 千克每秒，"
            f"设施侧估算流量 {primary_flow:.2f} 立方米每小时"
        )
    },
    {
        "label": "二次侧供回液温差",
        "value": round(secondary_out - secondary_in, 2),
        "unit": "℃",
        "note": (
            f"供液 {secondary_in:.1f} ℃，回液 {secondary_out:.1f} ℃，"
            f"设施侧 {water_in:.1f} 至 {water_out:.1f} ℃"
        )
    },
    {
        "label": "板换冷端接近温差",
        "value": round(cold_approach, 2),
        "unit": "℃",
        "note": (
            f"二次供液减设施供水，热端温差 {hot_approach:.2f} ℃，"
            f"比例阀假设开度 {opening}%"
        )
    },
    {
        "label": "运行泵水力功率",
        "value": round(hydraulic_kw, 3),
        "unit": "kW",
        "note": (
            f"占信息设备热负荷 {hydraulic_ratio:.3f}%，"
            f"按恒压差 {P['dp']} 千帕、效率 {P['eta'] * 100:.0f}% "
            f"估算轴功率 {shaft_kw:.3f} 千瓦"
        )
    }
]
