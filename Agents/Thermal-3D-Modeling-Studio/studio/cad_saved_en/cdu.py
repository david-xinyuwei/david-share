import cadquery as cq
import math
import functools

P = {
    "n": 8, "kw": 150, "rho": 1020, "cp": 3900,
    "rw": 1000, "cw": 4180, "glycolPercent": 25,
    "supply": 32, "dt": 10, "primaryDT": 12, "approach": 4,
    "dp": 250, "eta": 0.65, "seconds": 2,
    "mode": 0, "primaryCold": 18, "primaryWarm": 32,
    "normalOpening": 55, "leakOpening": 50, "warmOpening": 95,
    "isolatedRack": 5,
    "x": 1830, "pitch": 780,
    "cabW": 2200, "cabH": 2240, "cabD": 1510,
    "cabF": 80, "baseW": 2190, "baseH": 70, "baseD": 1490,
    "postX": 1060, "postF": -610, "postW": 65,
    "rackW": 700, "rackH": 2080, "rackD": 200,
    "rackF": -410, "rackSideX": 320, "rackSideW": 56,
    "rackSideF": 60, "rackSideD": 930,
    "rackCrossH": 110, "rackCrossD": 1020,
    "trayW": 575, "trayH": 145, "trayD": 810, "trayF": -5,
    "trayDrop": 90, "trayWall": 3,
    "plateW": 510, "plateH": 46, "plateD": 520,
    "plateF": 225, "plateZ": 640, "platePitch": 240,
    "plateCount": 5, "plateChannelH": 32, "plateBore": 30,
    "platePortR": 18, "plateCorner": 6, "plateFittingEnd": 535,
    "main": 130, "branch": 50, "primary": 120,
    "mainWall": 7, "branchWall": 5, "primaryWall": 8,
    "mainF": 760, "supplyZ": 210, "returnZ": 1880,
    "tapOffset": 180, "tapR": 82, "tapLength": 68,
    "tapSeat": 72, "branchBend": 70,
    "hxX": -425, "hxZ": 1230, "hxW": 705, "hxH": 1070,
    "hxStartF": -180, "hxPitch": 44, "hxThickness": 32,
    "hxCount": 16, "hxGroups": 8, "hxCavity": 20,
    "hxPrimaryX": -680, "hxSecondaryX": -170,
    "hxLowZ": 820, "hxHighZ": 1640,
    "hxPortR": 112, "hxNeckR": 87, "hxNeckF": 530,
    "primaryF": 610, "primaryStartX": -1600,
    "facilityLength": 180, "facilityR": 115, "facilityFlangeR": 140,
    "pump1X": 245, "pump2X": 775, "pumpZ": 625,
    "pumpF": 360, "pumpR": 199, "pumpLength": 440,
    "pumpPortF": 440, "pumpPortSeat": 181,
    "pumpCenterX": 510, "pumpUpperZ": 1030, "pumpLowerZ": 230,
    "pumpTeeRadius": 110, "pumpTeeLength": 180,
    "pumpTeeSeat": 78, "pumpBend": 90,
    "primaryValveX": -1050, "primaryValveZ": 820,
    "primaryValveR": 130, "primaryValveLength": 260,
    "filterX": 800, "filterR": 144, "filterLength": 390,
    "filterBandR": 155, "filterBandWidth": 34,
    "tankX": 510, "tankZ": 1390, "tankF": 60,
    "tankR": 198, "tankH": 540, "tankBandR": 202,
    "tankTubeR": 32, "tankBoreR": 26,
    "sensorX": 1260, "sensorR": 102, "sensorLength": 144,
    "valveZ": 433, "valveR": 72, "valveLength": 140,
    "couplingR": 53, "couplingZ1": 306, "couplingZ2": 1775,
    "sheet": 2, "frameWall": 4, "fillet": 5,
    "chamfer": 0.8, "insert": 4, "clearance": 0.1,
    "panelRecess": 0.3, "mountDia": 9, "plateMountDia": 6.6,
    "aluminumDensity": 2.70, "steelDensity": 7.90,
    "brassDensity": 8.50, "polymerDensity": 1.40
}

NAME = "Row-Level Coolant Distribution"
DENSITY = P["aluminumDensity"]

MODES = (
    ("Normal Operation", 1, 0, P["primaryCold"], P["normalOpening"]),
    ("Main Pump Failover", 2, 0, P["primaryCold"], P["normalOpening"]),
    ("Rack 5 Leak Isolation", 1, 1, P["primaryCold"], P["leakOpening"]),
    ("Warm Water Cooling", 1, 0, P["primaryWarm"], P["warmOpening"])
)

def operating_case(index):
    title, pump, stopped, primary_in, opening = MODES[index]
    online = P["n"] - stopped
    heat = online * P["kw"]
    flow = heat * 60000000.0 / (P["rho"] * P["cp"] * P["dt"])
    primary_flow = heat * 60000000.0 / (
        P["rw"] * P["cw"] * P["primaryDT"]
    )
    ts = max(P["supply"], primary_in + P["approach"])
    delta = heat * 60000000.0 / (P["rho"] * P["cp"] * flow)
    hydraulic = P["dp"] * flow / 60000.0
    shaft = hydraulic / P["eta"]
    return {
        "name": title, "pump": pump, "online": online,
        "isolated": P["isolatedRack"] if stopped else 0,
        "opening": opening, "heat": heat,
        "flow": flow, "primaryFlow": primary_flow,
        "rackFlow": flow / online,
        "supply": ts, "return": ts + delta, "dt": delta,
        "primaryIn": primary_in,
        "primaryOut": primary_in + P["primaryDT"],
        "approach": ts - primary_in,
        "hydraulic": hydraulic, "shaft": shaft,
        "hydraulicPercent": 100.0 * hydraulic / heat,
        "shaftPercent": 100.0 * shaft / heat,
        "switchSeconds": P["seconds"] if index == 1 else 0
    }

CASES = [operating_case(i) for i in range(4)]
assert 0 <= int(P["mode"]) < 4
CASE = CASES[int(P["mode"])]

STAGES = (
    "Rack Cold Plate Heat Absorption",
    "Return Main Mixing and Filtration",
    "Heat Transfer Across HX Plates",
    "Primary Facility Water Heat Loss",
    "Duty Pump Pressure and Supply"
)

O = (0.0, 0.0, 0.0)
AX = (1.0, 0.0, 0.0)
AY = (0.0, 1.0, 0.0)
AZ = (0.0, 0.0, 1.0)

def xyz(x, height, front):
    return (x, -front, height)

def shape(obj):
    return obj.val() if isinstance(obj, cq.Workplane) else obj

def mv(obj, x=0, h=0, f=0):
    return shape(obj).translate(xyz(x, h, f))

def pack(items):
    return cq.Compound.makeCompound([shape(s) for s in items])

def soft_fillet(wp, selector, radius):
    if radius <= 0:
        return wp
    for size in (radius, radius / 2, radius / 4):
        try:
            return wp.edges(selector).fillet(size)
        except Exception:
            continue
    return wp

def bevel(wp, selector, amount):
    for size in (amount, amount / 2, amount / 4):
        try:
            return wp.faces(selector).edges("not %CIRCLE").chamfer(size)
        except Exception:
            continue
    return wp

def block(w, h, d, radius=0):
    wp = cq.Workplane("XY").box(w, d, h)
    if radius > 0:
        wp = soft_fillet(wp, "|Z", min(radius, w * 0.28, d * 0.28))
    return wp

def raw_box(w, h, d):
    return cq.Solid.makeBox(
        w, d, h, cq.Vector(-w / 2, -d / 2, -h / 2)
    )

def hollow_post(w, h, d, wall):
    return (cq.Workplane("XY").rect(w, d)
            .rect(w - 2 * wall, d - 2 * wall)
            .extrude(h, combine=False, clean=False)
            .val().translate((0, 0, -h / 2)))

def axial(obj, axis):
    if axis == "x":
        return obj.rotate(O, AY, 90)
    if axis == "f":
        return obj.rotate(O, AX, 90)
    return obj

def turned(profile, axis="z"):
    points = [(radius, station) for station, radius in profile]
    wp = (cq.Workplane("XZ").polyline(points).close()
          .revolve(360, (0, 0), (0, 1), combine=False, clean=False))
    return axial(wp, axis)

def drill(radius, length, axis="z"):
    direction = {"x": AX, "f": (0, -1, 0), "z": AZ}[axis]
    start = tuple(-length * v / 2 for v in direction)
    return cq.Solid.makeCylinder(
        radius, length, cq.Vector(*start), cq.Vector(*direction)
    )

def disk(radius, thickness, axis="z", chamfer=0.8):
    half = thickness / 2
    return shape(turned([
        (-half, 0), (-half, radius - chamfer),
        (-half + chamfer, radius), (half - chamfer, radius),
        (half, radius - chamfer), (half, 0)
    ], axis))

@functools.lru_cache(maxsize=None)
def annulus(ri, ro, length, axis="z"):
    obj = (cq.Workplane("XY").circle(ro).circle(ri)
           .extrude(length, combine=False, clean=False)
           .val().translate((0, 0, -length / 2)))
    return axial(obj, axis)

def panel(w, h, d, r=4, recessed=False):
    obj = block(w, h, d, r)
    if recessed:
        depth = P["panelRecess"]
        tool = mv(raw_box(w * 0.66, h * 0.38, depth + 1),
                  0, 0, d / 2 + (1 - depth) / 2)
        obj = obj.cut(tool, clean=False)
    return shape(obj)

def bolt_tools(count, pitch_radius, diameter, length, axis):
    holes = []
    for k in range(count):
        a = 2 * math.pi * k / count
        u = pitch_radius * math.cos(a)
        v = pitch_radius * math.sin(a)
        tool = drill(diameter / 2, length, axis)
        if axis == "x":
            holes.append(mv(tool, 0, v, u))
        elif axis == "f":
            holes.append(mv(tool, u, v, 0))
        else:
            holes.append(mv(tool, u, 0, v))
    return pack(holes)

def plus(a, b):
    return tuple(a[i] + b[i] for i in range(3))

def minus(a, b):
    return tuple(a[i] - b[i] for i in range(3))

def scale(a, s):
    return tuple(v * s for v in a)

def dot(a, b):
    return sum(a[i] * b[i] for i in range(3))

def cross(a, b):
    return (
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0]
    )

def norm(a):
    return math.sqrt(dot(a, a))

def unit(a):
    return scale(a, 1.0 / norm(a))

# Straight pipes and elbows are cached by cross section and length, without Boolean unions between pipe segments.
@functools.lru_cache(maxsize=None)
def tube_proto(ri, ro, length):
    return (cq.Workplane("XY").circle(ro).circle(ri)
            .extrude(length, combine=False, clean=False).val())

def straight(a, b, ri, ro):
    delta = minus(b, a)
    length = norm(delta)
    u = scale(delta, 1.0 / length)
    phi = math.atan2(u[1], u[0])
    theta = math.atan2(math.hypot(u[0], u[1]), u[2])
    obj = tube_proto(ri, ro, round(length, 8))
    if abs(theta) > 1e-9:
        obj = obj.rotate(O, AY, math.degrees(theta))
    if abs(phi) > 1e-9:
        obj = obj.rotate(O, AZ, math.degrees(phi))
    return obj.translate(a)

@functools.lru_cache(maxsize=None)
def bend_proto(radius, degrees, ri, ro):
    return (cq.Workplane("XZ", origin=(radius, 0, 0))
            .circle(ro).circle(ri)
            .revolve(degrees, (-radius, 0), (-radius, 1),
                     combine=False, clean=False).val())

def curved(center, radial, normal, radius, angle, ri, ro):
    assert radius > ro
    phi = math.atan2(normal[1], normal[0])
    theta = math.atan2(math.hypot(normal[0], normal[1]), normal[2])
    base_x = (
        math.cos(phi) * math.cos(theta),
        math.sin(phi) * math.cos(theta),
        -math.sin(theta)
    )
    base_y = (-math.sin(phi), math.cos(phi), 0.0)
    psi = math.atan2(dot(radial, base_y), dot(radial, base_x))
    obj = bend_proto(radius, round(math.degrees(angle), 9), ri, ro)
    for axis, value in ((AZ, psi), (AY, theta), (AZ, phi)):
        if abs(value) > 1e-9:
            obj = obj.rotate(O, axis, math.degrees(value))
    return obj.translate(center)

def route(ri, ro, radius, *nodes):
    pts = [xyz(*p) for p in nodes]
    current = pts[0]
    pieces = []
    for j in range(1, len(pts) - 1):
        p0, p1, p2 = pts[j - 1], pts[j], pts[j + 1]
        incoming = unit(minus(p1, p0))
        outgoing = unit(minus(p2, p1))
        cosine = max(-1.0, min(1.0, dot(incoming, outgoing)))
        angle = math.acos(cosine)
        if angle < 1e-8:
            continue
        normal = unit(cross(incoming, outgoing))
        radial = unit(cross(incoming, normal))
        trim = radius * math.tan(angle / 2)
        start = minus(p1, scale(incoming, trim))
        finish = plus(p1, scale(outgoing, trim))
        if norm(minus(start, current)) > 0.0001:
            pieces.append(straight(current, start, ri, ro))
        center = minus(start, scale(radial, radius))
        pieces.append(curved(center, radial, normal, radius, angle, ri, ro))
        current = finish
    if norm(minus(pts[-1], current)) > 0.0001:
        pieces.append(straight(current, pts[-1], ri, ro))
    return pieces

ri = P["main"] / 2
ro = ri + P["mainWall"]
bi = P["branch"] / 2
bo = bi + P["branchWall"]
pi = P["primary"] / 2
po = pi + P["primaryWall"]
mf = P["mainF"]
sz, rz = P["supplyZ"], P["returnZ"]
px, pf = P["pumpCenterX"], P["pumpPortF"]
upper, lower = P["pumpUpperZ"], P["pumpLowerZ"]
pfx = P["primaryF"]
hxlo, hxhi = P["hxLowZ"], P["hxHighZ"]
hxp, hxs = P["hxPrimaryX"], P["hxSecondaryX"]
sx = P["sensorX"]
sensor_half = P["sensorLength"] / 2
insert = P["insert"]
clearance = P["clearance"]

# 1. Open coolant distribution cabinet frame.
base = block(P["baseW"], P["baseH"], P["baseD"], 6)
base = bevel(base, ">Z", P["chamfer"])
base_inner = mv(raw_box(
    P["baseW"] - 2 * P["frameWall"],
    P["baseH"] - P["frameWall"] + 2,
    P["baseD"] - 2 * P["frameWall"]
), 0, -P["frameWall"] / 2 - 1, 0)
base = base.cut(base_inner, clean=False)

base_tools = [
    mv(drill(P["mountDia"] / 2, P["baseH"] + 4), x, 0, f)
    for x in (-1010, 1010) for f in (-675, 675)
]
base_slot = (cq.Workplane("XY").slot2D(140, 22)
             .extrude(10, combine=False, clean=False).val())
for x in (-540, 540):
    base_tools.append(mv(base_slot, x, P["baseH"] / 2 - 6, -560))
base = base.cut(pack(base_tools), clean=False)
frame_items = [mv(base, 0, P["baseH"] / 2, P["cabF"])]

post_h = P["cabH"] - 20 - P["baseH"]
post = hollow_post(P["postW"], post_h, P["postW"], P["frameWall"])
for sign in (-1, 1):
    frame_items.append(mv(
        post, sign * P["postX"], P["baseH"] + post_h / 2, P["postF"]
    ))

roof = hollow_post(P["cabW"], 20, P["cabD"], 40)
frame_items.append(mv(roof, 0, P["cabH"] - 10, P["cabF"]))

hx_bottom = P["hxZ"] - P["hxH"] / 2
stand_h = hx_bottom - P["baseH"] - 30
hx_leg = hollow_post(68, stand_h, 68, P["frameWall"])
hx_rail = hollow_post(80, 30, 710, P["frameWall"])
for x in (-665, -185):
    for f in (-135, 420):
        frame_items.append(mv(hx_leg, x, P["baseH"] + stand_h / 2, f))
    frame_items.append(mv(hx_rail, x, hx_bottom - 15, 145))

pump_leg = hollow_post(152, 645, 80, P["frameWall"])
for x in (P["pump1X"], P["pump2X"]):
    frame_items.append(mv(pump_leg, x, P["baseH"] + 322.5, 100))

tank_bottom = P["tankZ"] - P["tankH"] / 2
tank_leg_h = tank_bottom - P["baseH"]
tank_leg = hollow_post(48, tank_leg_h, 48, P["frameWall"])
for sign in (-1, 1):
    frame_items.append(mv(
        tank_leg, P["tankX"] + sign * 100,
        P["baseH"] + tank_leg_h / 2, -20
    ))
frame = pack(frame_items)

# 2. Plate heat exchanger: Eight alternating plate chamber sets reuse one dual-sided through-hole template.
hx_rear = P["hxStartF"] - P["hxThickness"] / 2
hx_front = (
    P["hxStartF"] + (P["hxCount"] - 1) * P["hxPitch"]
    + P["hxThickness"] / 2
)
hx_depth = hx_front - hx_rear
group_t = hx_depth / P["hxGroups"]
group_cavity = group_t - 18
hx_local_x = (hxp - P["hxX"], hxs - P["hxX"])
hx_local_z = (hxlo - P["hxZ"], hxhi - P["hxZ"])
hx_bore = max(pi, ri) + 5

sheet = cq.Workplane("XY").box(P["hxW"], group_t, P["hxH"])
sheet = soft_fillet(sheet, "|Y", 6)
sheet = bevel(sheet, "<Y", 1.2)

hx_tools = [
    mv(drill(hx_bore, group_t + 4, "f"), x, h, 0)
    for x in hx_local_x for h in hx_local_z
]
sheet = sheet.cut(pack(hx_tools), clean=False)

hx_void = raw_box(506, P["hxH"] - 60, group_cavity)
sheet_primary = shape(sheet.cut(mv(hx_void, -80, 0, 0), clean=False))
sheet_secondary = sheet_primary.rotate(O, AY, 180)

hx_parts = []
for j in range(P["hxGroups"]):
    f = hx_rear + (j + 0.5) * group_t
    template = sheet_primary if j % 2 == 0 else sheet_secondary
    hx_parts.append(mv(template, P["hxX"], P["hxZ"], f))

hx_back_cap = disk(hx_bore + 9, 8, "f")
for x, bore in ((hxp, pi), (hxs, ri)):
    neck = shape(turned([
        (hx_front - insert, bore),
        (hx_front - insert, hx_bore - clearance),
        (hx_front, hx_bore - clearance),
        (hx_front, P["hxPortR"] - 1),
        (hx_front + 1, P["hxPortR"]),
        (hx_front + 15, P["hxPortR"]),
        (hx_front + 16, P["hxPortR"] - 1),
        (hx_front + 16, P["hxNeckR"]),
        (P["hxNeckF"] - 1, P["hxNeckR"]),
        (P["hxNeckF"], P["hxNeckR"] - 1),
        (P["hxNeckF"], bore)
    ], "f"))
    for h in (hxlo, hxhi):
        hx_parts.append(mv(hx_back_cap, x, h, hx_rear - 4))
        hx_parts.append(mv(neck, x, h, 0))
hx = pack(hx_parts)

# 3. Dual variable-frequency electronic pumps. Both pumps share pump casing and end cap templates.
pr = P["pumpR"]
pump_back = P["pumpF"] - P["pumpLength"] / 2
pump_front = P["pumpF"] + P["pumpLength"] / 2
pump_seat = P["pumpPortSeat"]

pump_body = turned([
    (pump_back, 0), (pump_back, 178),
    (pump_back + 4, 184), (pump_back + 24, 184),
    (pump_back + 28, 192), (pump_back + 116, 192),
    (pump_back + 126, pr), (pump_front - 4, pr),
    (pump_front, pr - 4), (pump_front, 173 + clearance),
    (pump_front - insert, 173 + clearance),
    (pump_front - insert, 169), (pump_back + 150, 169),
    (pump_back + 150, 0)
], "f")

pump_drill = turned([
    (-pr - 3, 0), (-pr - 3, ro + clearance),
    (-pump_seat, ro + clearance), (-pump_seat, ri),
    (pump_seat, ri), (pump_seat, ro + clearance),
    (pr + 3, ro + clearance), (pr + 3, 0)
])
pump_body = pump_body.cut(mv(pump_drill, 0, 0, pf), clean=False)

pump_cover = turned([
    (pump_front - insert, 145), (pump_front - insert, 173),
    (pump_front, 173), (pump_front, 183),
    (pump_front + 1, 184), (660, 184), (663, 181),
    (663, 102), (689, 102), (691, 100), (691, 0),
    (650, 0), (650, 138), (642, 145)
], "f")
pump_cover = pump_cover.cut(
    mv(bolt_tools(4, 162, 6.6, 100, "f"), 0, 0, 625),
    clean=False
)

pump_proto = pack([pump_body, pump_cover])
pump1 = mv(pump_proto, P["pump1X"], P["pumpZ"], 0)
pump2 = mv(pump_proto, P["pump2X"], P["pumpZ"], 0)

control_items = []
pump_display = panel(105, 53, 20, 4, True)
for x in (P["pump1X"], P["pump2X"]):
    control_items.append(mv(pump_display, x, P["pumpZ"], 701))

# 4. Primary electronic proportional control valve.
vr = P["primaryValveR"]
vl = P["primaryValveLength"] / 2
primary_valve = turned([
    (-vl, pi), (-vl, vr - 1), (-vl + 1, vr),
    (-vl + 23, vr), (-vl + 24, vr - 1),
    (-vl + 24, 110), (-91, 110), (-85, 124),
    (85, 124), (91, 110), (vl - 24, 110),
    (vl - 24, vr - 1), (vl - 23, vr),
    (vl - 1, vr), (vl, vr - 1), (vl, pi)
], "x")
primary_valve = primary_valve.cut(
    mv(raw_box(188, 56, 280), 0, 133, 0), clean=False
)
primary_valve = mv(
    primary_valve, P["primaryValveX"], P["primaryValveZ"], pfx
)

primary_controller = panel(185, 190, 170, 5)
control_items.append(mv(primary_controller, P["primaryValveX"], 1020, pfx))
control_items.append(mv(
    raw_box(104, 45, 18), P["primaryValveX"], 1020, 704
))

# 5. Facility water flanges and primary supply and return pipes.
fr = P["facilityR"]
ffr = P["facilityFlangeR"]
fl = P["facilityLength"]
facility_port = turned([
    (0, pi + 1), (0, fr - 1), (1, fr),
    (12.5, fr), (12.5, ffr - 1),
    (13.5, ffr), (46.5, ffr), (47.5, ffr - 1),
    (47.5, fr), (fl - 14, fr),
    (fl - 12, fr - 2), (fl - 12, po + 12),
    (fl - 1, po + 12), (fl, po + 11),
    (fl, pi), (1, pi)
], "x")
facility_port = facility_port.cut(
    mv(bolt_tools(8, 127, P["mountDia"], 40, "x"), 30, 0, 0),
    clean=False
)

facility_items = []
for h in (hxlo, hxhi):
    facility_items.append(mv(facility_port, P["primaryStartX"], h, pfx))

facility_end = P["primaryStartX"] + fl
valve_left = P["primaryValveX"] - vl
valve_right = P["primaryValveX"] + vl

facility_items.extend(route(
    pi, po, 80, (facility_end, hxlo, pfx), (valve_left, hxlo, pfx)
))
facility_items.extend(route(
    pi, po, 80,
    (hxp, hxlo, P["hxNeckF"]), (hxp, hxlo, pfx),
    (valve_right, hxlo, pfx)
))
facility_items.extend(route(
    pi, po, 80,
    (hxp, hxhi, P["hxNeckF"]), (hxp, hxhi, pfx),
    (facility_end, hxhi, pfx)
))
facility = pack(facility_items)

# 6. A single revolved profile defines the filter housing, end rings and media chamber.
filter_half = P["filterLength"] / 2
filter_r = P["filterR"]
filter_band = P["filterBandR"]
filter_body = turned([
    (-filter_half, ri), (-filter_half, filter_r - 1),
    (-filter_half + 1, filter_r), (-185, filter_r),
    (-185, filter_band - 1), (-184, filter_band),
    (-152, filter_band), (-151, filter_band - 1),
    (-151, filter_r), (151, filter_r),
    (151, filter_band - 1), (152, filter_band),
    (184, filter_band), (185, filter_band - 1),
    (185, filter_r), (filter_half - 1, filter_r),
    (filter_half, filter_r - 1), (filter_half, ri),
    (168, ri), (168, 124), (-168, 124), (-168, ri)
], "x")
filter_screen = annulus(92, 95, 336, "x")
filter_part = mv(
    pack([filter_body, filter_screen]), P["filterX"], rz, mf
)

# 7. Thin-walled expansion and makeup tank, bands and makeup port.
tank_top = P["tankZ"] + P["tankH"] / 2
tr = P["tankR"]
tb = P["tankBandR"]
tank_body = turned([
    (tank_bottom, P["tankTubeR"] + clearance),
    (tank_bottom, tr - 22), (tank_bottom + 6, tr - 10),
    (tank_bottom + 20, tr), (P["tankZ"] - 24, tr),
    (P["tankZ"] - 24, tb - 1), (P["tankZ"] - 23, tb),
    (P["tankZ"] + 23, tb), (P["tankZ"] + 24, tb - 1),
    (P["tankZ"] + 24, tr), (tank_top - 20, tr),
    (tank_top - 6, tr - 10), (tank_top, tr - 22),
    (tank_top, 36), (tank_top + 14, 36),
    (tank_top + 15, 35), (tank_top + 15, 24),
    (tank_top - 8, 24), (tank_top - 8, tr - 25),
    (tank_top - 23, tr - 8), (tank_bottom + 23, tr - 8),
    (tank_bottom + 8, tr - 25), (tank_bottom + 8, P["tankBoreR"]),
    (tank_bottom + insert, P["tankBoreR"]),
    (tank_bottom + insert, P["tankTubeR"] + clearance)
])
fill_cap = turned([
    (tank_top + 11, 0), (tank_top + 11, 23.8),
    (tank_top + 15, 23.8), (tank_top + 15, 42),
    (tank_top + 16, 43), (tank_top + 27, 43),
    (tank_top + 28, 42), (tank_top + 28, 0)
])
tank = mv(pack([tank_body, fill_cap]), P["tankX"], 0, P["tankF"])

# 8. Supply and return temperature, pressure and flow metering spools and instrument housings.
sr = P["sensorR"]
sensor_body = turned([
    (-sensor_half, ri), (-sensor_half, sr - 1),
    (-sensor_half + 1, sr), (-sensor_half + 11, sr),
    (-sensor_half + 12, sr - 1), (-sensor_half + 12, 91),
    (sensor_half - 12, 91), (sensor_half - 12, sr - 1),
    (sensor_half - 11, sr), (sensor_half - 1, sr),
    (sensor_half, sr - 1), (sensor_half, ri)
], "x")
sensor_body = sensor_body.cut(
    mv(raw_box(130, 45, 220), 0, 100.5, 0), clean=False
)
sensor_supply = mv(sensor_body, sx, sz, mf)
sensor_return = mv(sensor_body, sx, rz, mf)
sensor_box = panel(128, 89.5, 100, 4)
sensor_display = raw_box(95, 47, 15)

for h in (sz, rz):
    control_items.append(mv(sensor_box, sx, h + 122.75, mf))
    control_items.append(mv(sensor_display, sx, h + 115, mf + 57.5))

# 9. Pump suction and discharge tees each have a through bore in the branch.
tee_half = P["pumpTeeLength"] / 2
tee_r = P["pumpTeeRadius"]
tee_seat = P["pumpTeeSeat"]
pump_tee = turned([
    (-tee_half, ri), (-tee_half, tee_r - 1),
    (-tee_half + 1, tee_r), (tee_half - 1, tee_r),
    (tee_half, tee_r - 1), (tee_half, ri)
], "x")
tee_drill = turned([
    (0, 0), (0, ri - 0.5), (tee_seat, ri - 0.5),
    (tee_seat, ro + clearance), (tee_r + 3, ro + clearance),
    (tee_r + 3, 0)
], "f")
pump_tee = pump_tee.cut(shape(tee_drill), clean=False)
rear_seat = 101
rear_drill = turned([
    (0, 0), (0, P["tankBoreR"]), (rear_seat, P["tankBoreR"]),
    (rear_seat, P["tankTubeR"] + clearance),
    (tee_r + 3, P["tankTubeR"] + clearance), (tee_r + 3, 0)
], "f").rotate(O, AX, 180)
upper_tee = pump_tee.cut(shape(rear_drill), clean=False)

supply_items = [
    mv(upper_tee, px, upper, pf),
    mv(pump_tee, px, lower, pf)
]

for pump_x in (P["pump1X"], P["pump2X"]):
    sign = -1 if pump_x < px else 1
    supply_items.extend(route(
        ri, ro, P["pumpBend"],
        (px + sign * tee_half, upper, pf),
        (pump_x, upper, pf),
        (pump_x, P["pumpZ"] + pump_seat, pf)
    ))
    supply_items.extend(route(
        ri, ro, P["pumpBend"],
        (pump_x, P["pumpZ"] - pump_seat, pf),
        (pump_x, lower, pf),
        (px + sign * tee_half, lower, pf)
    ))

supply_items.extend(route(
    P["tankBoreR"], P["tankTubeR"], 48,
    (px, upper, pf - rear_seat),
    (px, upper, P["tankF"]),
    (px, tank_bottom + insert, P["tankF"])
))

supply_items.extend(route(
    ri, ro, 80,
    (hxs, hxlo, P["hxNeckF"]),
    (hxs, hxlo, pfx),
    (30, hxlo, pfx),
    (280, upper, mf),
    (px, upper, mf),
    (px, upper, pf + tee_seat)
))

supply_items.extend(route(
    ri, ro, 80,
    (px, lower, pf + tee_seat),
    (px, lower, 548),
    (px, sz, 648),
    (px, sz, mf),
    (sx - sensor_half, sz, mf)
))

filter_left = P["filterX"] - filter_half
filter_right = P["filterX"] + filter_half
return_items = []

return_items.extend(route(
    ri, ro, 80,
    (hxs, hxhi, P["hxNeckF"]),
    (hxs, hxhi, pfx),
    (260, hxhi, pfx),
    (515, rz, mf),
    (filter_left, rz, mf)
))
return_items.extend(route(
    ri, ro, 80,
    (filter_right, rz, mf),
    (sx - sensor_half, rz, mf)
))

# 10. The main tee is machined once. Rotating the template sets the supply and return orientations.
tap_half = P["tapLength"] / 2
tap_r = P["tapR"]
tap_seat = P["tapSeat"]
tap = turned([
    (-tap_half, ri), (-tap_half, tap_r - 1),
    (-tap_half + 1, tap_r), (tap_half - 1, tap_r),
    (tap_half, tap_r - 1), (tap_half, ri)
], "x")
tap_tool = turned([
    (0, 0), (0, bi), (tap_seat, bi),
    (tap_seat, bo + clearance),
    (tap_r + 3, bo + clearance), (tap_r + 3, 0)
])
tap = shape(tap.cut(shape(tap_tool), clean=False))
tap_down = tap.rotate(O, AX, 180)
header_cap = disk(tap_r, 10, "x")

header_segment = annulus(
    ri, ro, P["pitch"] - P["tapLength"], "x"
)

for returning in (False, True):
    line = return_items if returning else supply_items
    height = rz if returning else sz
    offset = P["tapOffset"] if returning else -P["tapOffset"]
    first = P["x"] + offset
    x0 = sx + sensor_half
    first_length = first - tap_half - x0
    line.append(mv(
        annulus(ri, ro, first_length, "x"),
        x0 + first_length / 2, height, mf
    ))
    for i in range(P["n"]):
        station_x = first + i * P["pitch"]
        line.append(mv(
            tap_down if returning else tap, station_x, height, mf
        ))
        if i < P["n"] - 1:
            line.append(mv(
                header_segment,
                station_x + P["pitch"] / 2, height, mf
            ))
    last = first + (P["n"] - 1) * P["pitch"]
    line.append(mv(header_cap, last + tap_half + 5, height, mf))

supply_manifold = pack(supply_items)
return_manifold = pack(return_items)

# 11. Thin-walled rack frame with flanges extruded directly from the profile.
rw = P["rackW"]
rh = P["rackH"]
sheet_t = P["sheet"]
rack_items = []
rear_f = P["rackF"] - P["rackD"] / 2
front_fold_f = P["rackF"] + P["rackD"] / 2

back_profile = [
    (-rw / 2, -front_fold_f),
    (-rw / 2, -rear_f),
    (rw / 2, -rear_f),
    (rw / 2, -front_fold_f),
    (rw / 2 - sheet_t, -front_fold_f),
    (rw / 2 - sheet_t, -rear_f - sheet_t),
    (-rw / 2 + sheet_t, -rear_f - sheet_t),
    (-rw / 2 + sheet_t, -front_fold_f)
]
rack_back = (cq.Workplane("XY").polyline(back_profile).close()
             .extrude(rh, combine=False, clean=False).val())
rack_items.append(rack_back)

side_bottom = 120
side_top = 1970
side_h = side_top - side_bottom
side = hollow_post(
    P["rackSideW"], side_h, P["rackSideD"], sheet_t
)
for sign in (-1, 1):
    rack_items.append(mv(
        side, sign * P["rackSideX"],
        (side_top + side_bottom) / 2, P["rackSideF"]
    ))

cross_w = rw - 2 * sheet_t
cross_d = P["rackCrossD"] - sheet_t
cross_h = P["rackCrossH"]
crossbar = (cq.Workplane("YZ").rect(cross_d, cross_h)
            .rect(cross_d - 2 * sheet_t, cross_h - 2 * sheet_t)
            .extrude(cross_w, combine=False, clean=False)
            .val().translate((-cross_w / 2, 0, 0)))
for h in (65, 2025):
    rack_items.append(mv(crossbar, 0, h, sheet_t / 2))

rack_label = panel(245, 65, 24, 4, True)
rack_items.append(mv(rack_label, 0, 2025, 522))

# 12. Server trays and rails use hollow profiles with recessed steps.
tw, th, td = P["trayW"], P["trayH"], P["trayD"]
tray_wall = P["trayWall"]
plate_drop = P["trayDrop"]
seat_h = th / 2 - plate_drop + P["plateH"] / 2
carrier_width = 2 * P["rackSideX"] - P["rackSideW"]
tray_min_y = -P["trayF"] - td / 2
tray_max_y = -P["trayF"] + td / 2
seat_y = -P["plateF"] + P["plateD"] / 2 + 1
tray_floor = -th / 2
tray_top = th / 2
tray_flat = tray_top - seat_h

tray_outer = [
    (tray_min_y, tray_floor),
    (tray_max_y, tray_floor),
    (tray_max_y, tray_top),
    (seat_y, tray_top),
    (seat_y, tray_flat),
    (tray_min_y, tray_flat)
]
tray_inner = [
    (tray_min_y + tray_wall, tray_floor + tray_wall),
    (tray_min_y + tray_wall, tray_flat - tray_wall),
    (seat_y + tray_wall, tray_flat - tray_wall),
    (seat_y + tray_wall, tray_top - tray_wall),
    (tray_max_y - tray_wall, tray_top - tray_wall),
    (tray_max_y - tray_wall, tray_floor + tray_wall)
]
tray = (cq.Workplane("YZ").polyline(tray_outer).close()
        .polyline(tray_inner).close()
        .extrude(carrier_width, combine=False, clean=False)
        .translate((-carrier_width / 2, 0, 0)))

tray_slot = (cq.Workplane("XZ").slot2D(100, 14)
             .extrude(tray_wall + 4, combine=False, clean=False).val())
tray_vent_tools = [
    mv(tray_slot, x, 0, -tray_min_y - tray_wall - 2)
    for x in (-155, 155)
]
tray = shape(tray.cut(pack(tray_vent_tools), clean=False))

tray_set = []
for j in range(P["plateCount"]):
    plate_z = P["plateZ"] + j * P["platePitch"]
    tray_set.append(mv(tray, 0, plate_z - plate_drop, 0))
tray_proto = pack(tray_set)
all_trays = []

# 13. A single cold plate template includes a fully modeled flat return chamber, four corner holes and insert-type pipe fittings.
pw, ph, pd = P["plateW"], P["plateH"], P["plateD"]
plate_body = block(pw, ph, pd, P["plateCorner"])
plate_body = bevel(plate_body, ">Z", P["chamfer"])

cw = pw / 2 - 25
cd = pd / 2 - 28
divider = 14
channel_outline = [
    (-cw, -cd), (-divider, -cd),
    (-divider, cd - 74), (divider, cd - 74),
    (divider, -cd), (cw, -cd),
    (cw, cd), (-cw, cd)
]
channel = (cq.Workplane("XY").polyline(channel_outline).close()
           .extrude(P["plateChannelH"], combine=False, clean=False)
           .val().translate((0, 0, -P["plateChannelH"] / 2)))
plate_body = plate_body.cut(channel, clean=False)

plate_front = pd / 2
plate_bore_r = P["plateBore"] / 2
plate_port_r = P["platePortR"]

cold_port_tool = turned([
    (cd - 4, 0), (cd - 4, plate_bore_r),
    (plate_front - insert, plate_bore_r),
    (plate_front - insert, plate_port_r + clearance),
    (plate_front + 2, plate_port_r + clearance),
    (plate_front + 2, 0)
], "f")

cold_tools = [
    mv(cold_port_tool, sign * P["tapOffset"], 0, 0)
    for sign in (-1, 1)
]
for x in (-pw / 2 + 12, pw / 2 - 12):
    for f in (-pd / 2 + 43, pd / 2 - 43):
        cold_tools.append(mv(
            drill(P["plateMountDia"] / 2, ph + 4), x, 0, f
        ))
plate_body = shape(plate_body.cut(pack(cold_tools), clean=False))

fitting_end = P["plateFittingEnd"]
plate_abs_front = P["plateF"] + pd / 2

plate_fitting = shape(turned([
    (plate_abs_front - insert, plate_bore_r),
    (plate_abs_front - insert, plate_port_r),
    (plate_abs_front, plate_port_r),
    (plate_abs_front, 21),
    (plate_abs_front + 8, 22),
    (plate_abs_front + 18, bo),
    (fitting_end - 0.8, bo),
    (fitting_end, bo - 0.8),
    (fitting_end, bi),
    (plate_abs_front + 19, bi),
    (plate_abs_front + 7, plate_bore_r)
], "f"))

plate_module = pack([
    mv(plate_body, 0, 0, P["plateF"]),
    mv(plate_fitting, -P["tapOffset"], 0, 0),
    mv(plate_fitting, P["tapOffset"], 0, 0)
])

for j in range(P["plateCount"]):
    plate_z = P["plateZ"] + j * P["platePitch"]
    rack_items.append(mv(plate_module, 0, plate_z, 0))

# Adjacent cold plates are connected in series using the same hollow semicircular elbow in alternating orientations.
return_radius = P["platePitch"] / 2
u_bend = curved(
    O, (0, 0, -1), (-1, 0, 0),
    return_radius, math.pi, bi, bo
)
for j in range(P["plateCount"] - 1):
    sign = 1 if j % 2 == 0 else -1
    h = P["plateZ"] + (j + 0.5) * P["platePitch"]
    rack_items.append(mv(
        u_bend, sign * P["tapOffset"], h, fitting_end
    ))

# 14. Supply and return quick couplings have shoulders that fit recessed seats in the mains.
low_socket = sz + tap_seat
high_socket = rz - tap_seat
valve_low = P["valveZ"] - P["valveLength"] / 2
valve_high = P["valveZ"] + P["valveLength"] / 2
qr = P["couplingR"]

quick_supply = shape(turned([
    (low_socket, bi), (low_socket, bo),
    (sz + tap_r + 1, bo), (sz + tap_r + 1, qr - 5),
    (sz + tap_r + 6, qr), (315, qr),
    (316, qr - 5), (323, qr - 5), (324, qr),
    (343, qr), (345, qr - 2), (345, bo),
    (valve_low + insert, bo), (valve_low + insert, bi)
]))
quick_return = shape(turned([
    (1736, bi), (1736, qr - 1), (1737, qr),
    (1752, qr), (1753, qr - 5), (1761, qr - 5),
    (1762, qr), (1792, qr), (1797, qr - 5),
    (1797, bo), (high_socket, bo), (high_socket, bi)
]))
rack_items.append(mv(quick_supply, -P["tapOffset"], 0, mf))
rack_items.append(mv(quick_return, P["tapOffset"], 0, mf))

rack_items.extend(route(
    bi, bo, P["branchBend"],
    (-P["tapOffset"], valve_high - insert, mf),
    (-P["tapOffset"], P["plateZ"], mf),
    (-P["tapOffset"], P["plateZ"], fitting_end)
))

last_plate_z = P["plateZ"] + (P["plateCount"] - 1) * P["platePitch"]
rack_items.extend(route(
    bi, bo, P["branchBend"],
    (P["tapOffset"], last_plate_z, fitting_end),
    (P["tapOffset"], last_plate_z, mf),
    (P["tapOffset"], 1736, mf)
))
rack_proto = pack(rack_items)

# 15. Electronic rack isolation water valve template.
valve_r = P["valveR"]
half_valve = P["valveLength"] / 2
rack_valve = turned([
    (-half_valve, bo + clearance),
    (-half_valve, valve_r - 1),
    (-half_valve + 1, valve_r),
    (-half_valve + 12, valve_r),
    (-half_valve + 13, valve_r - 5),
    (-half_valve + 19, valve_r - 5),
    (-half_valve + 20, valve_r),
    (half_valve - 20, valve_r),
    (half_valve - 19, valve_r - 5),
    (half_valve - 13, valve_r - 5),
    (half_valve - 12, valve_r),
    (half_valve - 1, valve_r),
    (half_valve, valve_r - 1),
    (half_valve, bo + clearance),
    (half_valve - insert, bo + clearance),
    (half_valve - insert, bi),
    (-half_valve + insert, bi),
    (-half_valve + insert, bo + clearance)
])
rack_valve = rack_valve.cut(
    mv(raw_box(60, 116, 180), 80, 0, 0), clean=False
)
valve_open = shape(rack_valve)
valve_closed = pack([valve_open, disk(bi, 8, "z", 0.4)])
rack_controller = panel(101, 113, 138, 5)

# 16. Assembly components. Completed solid templates are translated directly into position for each rack.
PARTS = {}
MATERIALS = {}
DENSITIES = {}
HOTSPOTS = {}

def add_part(label, obj, material, density, category):
    PARTS[label] = shape(obj)
    MATERIALS[label] = material
    DENSITIES[label] = density
    HOTSPOTS[label] = {
        "number": len(PARTS),
        "category": category
    }

al = P["aluminumDensity"]
steel = P["steelDensity"]
brass = P["brassDensity"]
polymer = P["polymerDensity"]

add_part("CDU Cabinet Support Frame", frame, "powderCoat", steel, "Mounting Frame")
add_part("Brazed Plate Heat Exchanger", hx, "steel", steel, "Plate Heat Exchanger")
add_part(
    "Variable-Frequency Water Pump 1", pump1,
    "aluminumCast" if CASE["pump"] == 1 else "anodized",
    al, "Electronic Water Pump"
)
add_part(
    "Variable-Frequency Water Pump 2", pump2,
    "aluminumCast" if CASE["pump"] == 2 else "anodized",
    al, "Electronic Water Pump"
)
add_part("Primary Proportional Valve", primary_valve, "brass", brass, "Electronic Water Valve")
add_part("Return Coolant Filter", filter_part, "steel", steel, "Filter")
add_part("Expansion and Makeup Tank", tank, "polymerLight", polymer, "Makeup Unit")
add_part("Supply Metering Spool", sensor_supply, "steel", steel, "Temp, Pressure and Flow Sensor")
add_part("Return Metering Spool", sensor_return, "steel", steel, "Temp, Pressure and Flow Sensor")
add_part("Dual Facility Water Connection", facility, "steel", steel, "Primary Connection")
add_part("Supply Main and Pump Header", supply_manifold, "anodized", al, "Supply Distribution Main")
add_part("Return Collection Main", return_manifold, "steel", steel, "Return Collection Main")

for i in range(P["n"]):
    rack_id = i + 1
    rack_x = P["x"] + i * P["pitch"]
    vx = rack_x - P["tapOffset"]
    rack = mv(rack_proto, rack_x, 0, 0)
    valve_template = (
        valve_closed if CASE["isolated"] == rack_id else valve_open
    )
    valve = mv(valve_template, vx, P["valveZ"], mf)
    add_part(
        f"{rack_id} Rack Cold Plate Branch", rack,
        "aluminum", al, "Cold Plates and Quick Couplings"
    )
    add_part(
        f"{rack_id} Rack Isolation Valve", valve,
        "brass", brass, "Electronic Water Valve"
    )
    all_trays.append(mv(tray_proto, rack_x, 0, 0))
    control_items.append(mv(
        rack_controller, vx + 100.5, P["valveZ"], mf + 30
    ))

tray_assembly = pack(all_trays)
control_assembly = pack(control_items)

add_part(
    "Server Trays and Rails", tray_assembly,
    "powderCoat", steel, "Rack Support Accessories"
)
add_part(
    "Control and Actuator Face Covers", control_assembly,
    "polymer", polymer, "Electrical Control Accessories"
)

result = cq.Compound.makeCompound(list(PARTS.values()))

# All four operating modes use steady-state lumped-parameter calculations with fixed flow resistance and pump efficiency.
METRICS = [
    {
        "label": "Total Online Rack Heat Load",
        "value": round(CASE["heat"], 2),
        "unit": "kW",
        "note": f'{CASE["name"]}, {CASE["online"]} racks online, per rack {P["kw"]} kW'
    },
    {
        "label": "Secondary Circulation Flow Rate",
        "value": round(CASE["flow"], 2),
        "unit": "L/min",
        "note": f'{P["glycolPercent"]}% aqueous propylene glycol, per rack {CASE["rackFlow"]:.2f} L/min'
    },
    {
        "label": "Secondary Supply-Return Delta T",
        "value": round(CASE["dt"], 2),
        "unit": "K",
        "note": f'Supply {CASE["supply"]:.1f} deg C, return {CASE["return"]:.1f}℃'
    },
    {
        "label": "Plate HX Cold-End Approach",
        "value": round(CASE["approach"], 2),
        "unit": "K",
        "note": f'Facility Water {CASE["primaryIn"]:.1f} to {CASE["primaryOut"]:.1f} deg C, primary flow rate {CASE["primaryFlow"]:.2f} L/min'
    },
    {
        "label": "Duty Pump Hydraulic Power",
        "value": round(CASE["hydraulic"], 3),
        "unit": "kW",
        "note": f'{CASE["pump"]} pump running, hydraulic power as a share of load {CASE["hydraulicPercent"]:.3f}%, shaft power {CASE["shaft"]:.2f} kW, share of load {CASE["shaftPercent"]:.3f}%'
    }
]
