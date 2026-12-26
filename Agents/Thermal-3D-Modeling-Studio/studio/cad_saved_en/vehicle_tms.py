import cadquery as cq
import math
import functools

P = {
    "mode": 1,
    "v": 800,
    "e": 100,
    "eta": 0.92,
    "rho": 1069,
    "cp": 3280,
    "k": 0.45,
    "K": 273.15,
    "dpBattery": 45,
    "dpDrive": 60,
    "fb": 12,
    "fd": 15,
    "rpm": 3000,
    "air": -15,
    "winterAmbient": -10,
    "airApproach": 5,
    "dhCooling": 130,
    "dhHeating": 170,
    "rl": 1.05,
    "sh": 5,
    "sc": 3,
    "dis": 15,
    "chargePower": 250,
    "mode1": "2 40 4 0 5 55",
    "mode2": "0.5 25 5 0.5 5 50",
    "mode3": "12 0 0 0 5 55",
    "mode4": "0 25 0 3 0 0",
    "battery": "-150 235 0 2100 136 1320",
    "edrive": "1310 416 -90 366 110 450",
    "itm": "835 358 0 322 64 652",
    "pump1": "893 452 -215 65 128",
    "pump2": "893 452 215 65 128",
    "valve9": "762 450 0 94 120",
    "chiller": "889 474 487 219 180 165",
    "condenser": "2060 617 0 42 496 1210",
    "ltr": "1965 594 0 54 486 1210",
    "compressor": "1550 520 425 106 235",
    "exv1": "1260 770 260 36 112",
    "exv2": "1180 646 534 36 112",
    "hvac": "938 764 -30 324 223 606",
    "ptc": "904 636 -487 231 98 186",
    "batteryPipeR": 10,
    "drivePipeR": 11,
    "refrigerantPipeR": 8,
    "waterWall": 2.0,
    "refrigerantWall": 1.5,
    "waterBend": 22,
    "refrigerantBend": 16,
    "fittingLength": 12,
    "fittingInsert": 4,
    "socketAllowance": 1.6,
    "teeHalf": 16,
    "refTeeBarrelR": 12,
    "refTeeBoreStep": 0.5,
    "refTeeNeck": 3,
    "refTeeChamfer": 0.6,
    "cornerRadius": 5,
    "edgeChamfer": 0.7,
    "coldPlateBase": 38,
    "coldPlateCover": 8,
    "coldPlateDepth": 30,
    "coldPlateChannelWidth": 120,
    "coldPlateToolRadius": 38,
    "batteryRail": 44,
    "batteryModuleColumns": 7,
    "batteryModuleRows": 2,
    "batteryModuleGap": 14,
    "batteryShellWall": 3.5,
    "mountHole": 9,
    "mountCounterbore": 14,
    "mountCounterDepth": 8.5,
    "motorRadius": 103,
    "motorLength": 390,
    "motorClampWidth": 25,
    "inverterHeight": 68,
    "manifoldLid": 10,
    "manifoldChannelWidth": 23,
    "manifoldChannelDepth": 28,
    "valvePitchRadius": 58,
    "valvePortRadius": 9.5,
    "valveRotorRadius": 81,
    "valveLayerHeight": 22,
    "valveBridgeDepth": 18,
    "valveBridgeWidth": 19,
    "plateCount": 11,
    "plateThickness": 3,
    "plateEndThickness": 10,
    "plateFrame": 5,
    "radiatorTubes": 22,
    "condenserTubes": 26,
    "hvacTubes": 11,
    "frontHeaderWidth": 62,
    "hvacHeaderWidth": 98,
    "frontFinCount": 38,
    "hvacFinCount": 16,
    "fanRadius": 225,
    "fanBladeCount": 7,
    "fanPitch": 570,
    "fanDepth": 60,
    "aluminumDensity": 2.70,
    "steelDensity": 7.90,
    "copperDensity": 8.96,
    "polymerDensity": 1.40,
    "rubberDensity": 1.18
}

DENSITY = P["aluminumDensity"]
NAME = "BEV Thermal Management Loops"
MODE = int(P["mode"])
assert MODE in (1, 2, 3, 4)

def numbers(key):
    return tuple(float(s) for s in P[key].split())

def box_data(key):
    x, z, y, length, height, width = numbers(key)
    return x, y, z, length, width, height

def round_data(key):
    x, z, y, radius, height = numbers(key)
    return x, y, z, radius, height

BX, BY, BZ, BL, BW, BH = box_data("battery")
EX, EY, EZ, EL, EW, EH = box_data("edrive")
MX, MY, MZ, ML, MW, MH = box_data("itm")
VX, VY, VZ, VR, VH = round_data("valve9")
CX, CY, CZ, CL, CW, CH = box_data("chiller")
HX, HY, HZ, HL, HW, HH = box_data("hvac")
PX, PY, PZ, PL, PW, PH = box_data("ptc")
PR1 = P["batteryPipeR"]
PR2 = P["drivePipeR"]
PR3 = P["refrigerantPipeR"]
SA = P["socketAllowance"]
UP = (0, 0, 1)
DOWN = (0, 0, -1)
XP = (1, 0, 0)
XM = (-1, 0, 0)
YP = (0, 1, 0)
YM = (0, -1, 0)
ZERO = (0, 0, 0)

def add(a, b):
    return tuple(a[i] + b[i] for i in range(3))

def sub(a, b):
    return tuple(a[i] - b[i] for i in range(3))

def mul(a, k):
    return tuple(v * k for v in a)

def norm(a):
    return math.sqrt(sum(v * v for v in a))

def unit(a):
    length = norm(a)
    assert length > 0.00001
    return tuple(v / length for v in a)

def dot(a, b):
    return sum(a[i] * b[i] for i in range(3))

def shape(obj):
    return obj.val() if isinstance(obj, cq.Workplane) else obj

def compound(items):
    return cq.Compound.makeCompound([shape(item) for item in items])

def rot(s, axis, angle):
    if abs(angle) < 0.000001:
        return s
    return s.rotate(ZERO, axis, angle)

def orient(s, direction):
    if direction[2] > 0.9:
        return s
    if direction[2] < -0.9:
        return rot(s, XP, 180)
    if direction[0] > 0.9:
        return rot(s, YP, 90)
    if direction[0] < -0.9:
        return rot(s, YP, -90)
    if direction[1] > 0.9:
        return rot(s, XP, -90)
    return rot(s, XP, 90)

def cyl(r, length, start, direction=UP):
    return cq.Solid.makeCylinder(
        r, length, cq.Vector(*start), cq.Vector(*direction)
    )

def block(length, width, height, center):
    return cq.Solid.makeBox(
        length, width, height,
        cq.Vector(center[0] - length / 2,
                  center[1] - width / 2,
                  center[2] - height / 2)
    )

def rounded(length, width, height, center, radius=5):
    wp = cq.Workplane("XY").box(length, width, height)
    if radius > 0:
        r = min(radius, length / 3.1, width / 3.1)
        wp = wp.edges("|Z").fillet(r)
    return wp.translate(center)

def soft_chamfer(wp, face, amount):
    for a in (amount, amount / 2, amount / 4):
        try:
            return wp.faces(face).edges("not %CIRCLE").chamfer(a)
        except Exception:
            continue
    return wp

def end_chamfer(wp, face, amount):
    for a in (amount, amount / 2, amount / 4):
        try:
            return wp.faces(face).edges("%CIRCLE").chamfer(a)
        except Exception:
            continue
    return wp

def ring(ro, ri, height, start, direction=UP):
    s = (cq.Workplane("XY").circle(ro).circle(ri)
         .extrude(height, combine=False).val())
    return orient(s, direction).translate(start)

def round_cap(radius, height, start, direction=UP, chamfer=0.7):
    wp = cq.Workplane("XY").circle(radius).extrude(height)
    wp = end_chamfer(wp, ">Z", chamfer)
    return orient(wp.val(), direction).translate(start)

def frame(length, width, height, wall, center, radius=4):
    wp = (cq.Workplane("XY")
          .rect(length, width)
          .rect(length - 2 * wall, width - 2 * wall)
          .extrude(height))
    wp = wp.edges("|Z").fillet(
        min(radius, (length - 2 * wall) / 4,
            (width - 2 * wall) / 4)
    )
    return wp.translate((center[0], center[1], center[2] - height / 2))

def cuts(wp, tools):
    if not tools:
        return wp
    return wp.cut(compound(tools))

def slot_tool(a, b, width, z0, height):
    dx = b[0] - a[0]
    dy = b[1] - a[1]
    length = math.hypot(dx, dy)
    angle = math.degrees(math.atan2(dy, dx))
    return (cq.Workplane("XY")
            .slot2D(length + width, width, angle)
            .extrude(height)
            .translate(((a[0] + b[0]) / 2,
                        (a[1] + b[1]) / 2, z0))
            .val())

def radial_profile(points):
    return (cq.Workplane("XZ").polyline(points).close()
            .revolve(360, (0, 0), (0, 1), combine=False).val())

def socket_tool(point, normal, radius, wall):
    return cyl(radius + SA + 0.05, wall + 2,
               add(point, normal), mul(normal, -1))

# Operating data: Coolant heat load is positive for heat absorption and negative for heat rejection.
MODE_NAMES = {
    1: "Summer Cabin and Battery Cooling",
    2: "Winter Heat Pump and Recovery",
    3: "Fast-Charge Battery Boost Cooling",
    4: "Waste Heat and Electric Preheat"
}

VALVE_LINKS = {
    1: ((6, 7), (8, 5), (2, 3), (4, 1)),
    2: ((2, 5), (6, 3), (9, 1)),
    3: ((2, 3), (4, 1)),
    4: ((6, 1), (2, 5))
}

PORT_NAMES = {
    1: "Battery Pump Inlet",
    2: "Battery Return",
    3: "Plate HX Supply",
    4: "Plate HX Direct Return",
    5: "E-drive Pump Inlet",
    6: "E-drive Return",
    7: "Radiator Supply",
    8: "Radiator Return",
    9: "Heater Core Return"
}

def thermal_state(mode):
    self_heat, shaft, cabin, battery_take, te, tc = numbers("mode" + str(mode))
    drive = shaft * (1 / P["eta"] - 1)
    fb = P["fb"]
    fd = P["fd"] if mode == 1 else (0 if mode == 3 else fb)
    qbat = self_heat if mode in (1, 3) else -battery_take
    heating = mode == 2
    compressor_on = mode != 4
    ptc = max(0, battery_take - drive) if mode == 4 else 0
    evap = 0.0
    cond = 0.0
    compressor_power = 0.0
    cop = 0.0
    refrigerant_mass = 0.0
    if heating:
        te = min(te, P["air"], P["winterAmbient"] - P["airApproach"])
        cond = max(0, cabin + battery_take - drive)
        cop = P["k"] * (tc + P["K"]) / (tc - te)
        compressor_power = cond / cop
        evap = cond - compressor_power
        refrigerant_mass = cond / P["dhHeating"]
    elif compressor_on:
        evap = self_heat + cabin
        cop = P["k"] * (te + P["K"]) / (tc - te)
        compressor_power = evap / cop
        cond = evap + compressor_power
        refrigerant_mass = evap / P["dhCooling"]

    def temperature_change(q, flow):
        if flow <= 0:
            return 0.0
        return q * 1000 / (P["rho"] * flow / 60000 * P["cp"])

    pump_b = fb * P["dpBattery"] / 60
    pump_d = fd * P["dpDrive"] / 60
    return {
        "mode": mode,
        "name": MODE_NAMES[mode],
        "links": VALVE_LINKS[mode],
        "batteryHeat": qbat,
        "batterySelfHeat": self_heat,
        "batteryAbsorption": battery_take,
        "driveHeat": drive,
        "cabinHeat": cabin,
        "heaterPower": ptc,
        "batteryFlow": fb,
        "driveFlow": fd,
        "batteryDeltaT": temperature_change(qbat, fb),
        "driveDeltaT": temperature_change(drive, fd),
        "chillerDeltaT": temperature_change(
            cond if heating else (-self_heat if mode in (1, 3) else 0), fb
        ),
        "heaterDeltaT": temperature_change(ptc, fb),
        "cabinWaterDeltaT": temperature_change(-cabin, fb) if heating else 0,
        "radiatorHeat": drive if mode == 1 else 0,
        "radiatorDeltaT": temperature_change(-drive, fd) if mode == 1 else 0,
        "batteryPumpPower": pump_b,
        "drivePumpPower": pump_d,
        "pumpPower": pump_b + pump_d,
        "evaporatorHeat": evap,
        "condenserHeat": cond,
        "compressorPower": compressor_power,
        "COP": cop,
        "refrigerantMass": refrigerant_mass,
        "refrigerantFlow": refrigerant_mass * 60 / P["rl"],
        "evapTemperature": te,
        "condTemperature": tc,
        "evaporatorDeltaT": P["sh"] if compressor_on else 0,
        "condenserDeltaT": -(P["dis"] + P["sc"]) if compressor_on else 0,
        "compressorDeltaT": tc + P["dis"] - te - P["sh"] if compressor_on else 0,
        "exv1Open": mode == 1,
        "exv2Open": mode in (1, 2, 3),
        "reversed": heating,
        "fanEnabled": compressor_on or mode == 1,
        "chargeCurrent": P["chargePower"] * 1000 / P["v"] if mode == 3 else 0
    }

MODE_DATA = {i: thermal_state(i) for i in range(1, 5)}
STATE = MODE_DATA[MODE]

# 1. Battery cooling plate: Four-pass serpentine channel, physical side ports, top cover and cell modules.
battery_parts = []
plate_bottom = BZ - BH / 2
base_h = P["coldPlateBase"]
cover_h = P["coldPlateCover"]
plate_split = plate_bottom + base_h
plate_top = plate_split + cover_h
plate_channel_z = plate_split - P["coldPlateDepth"] / 2
front_battery_x = BX + BL / 2
base = rounded(BL, BW, base_h,
               (BX, BY, plate_bottom + base_h / 2), 6)
base = soft_chamfer(base, "<Z", P["edgeChamfer"])

left_x = BX - 928
turn_x = BX + 694
end_x = front_battery_x - 52
lane_y = [BY - 555, BY - 170, BY + 188, BY + 560]
half_channel = P["coldPlateChannelWidth"] / 2
a, b, c, d = lane_y
w = half_channel
serpentine_outline = [
    (end_x, a - w),
    (left_x - w, a - w),
    (left_x - w, b + w),
    (turn_x - w, b + w),
    (turn_x - w, c - w),
    (left_x - w, c - w),
    (left_x - w, d + w),
    (end_x, d + w),
    (end_x, d - w),
    (left_x + w, d - w),
    (left_x + w, c + w),
    (turn_x + w, c + w),
    (turn_x + w, b - w),
    (left_x + w, b - w),
    (left_x + w, a + w),
    (end_x, a + w)
]
channel = (cq.Workplane("XY").polyline(serpentine_outline).close()
           .extrude(P["coldPlateDepth"] + 1)
           .edges("|Z").fillet(P["coldPlateToolRadius"])
           .translate((0, 0, plate_split - P["coldPlateDepth"])))
base = base.cut(channel)
battery_inlet = (front_battery_x, a, plate_channel_z)
battery_return = (front_battery_x, d, plate_channel_z)

mount_xy_local = [
    (sx * BL * 0.44, sy * (BW / 2 - 22))
    for sx in (-1, 1) for sy in (-1, 1)
] + [
    (sx * BL * 0.15, sy * (BW / 2 - 22))
    for sx in (-1, 1) for sy in (-1, 1)
]
mount_xy = [(BX + x, BY + y) for x, y in mount_xy_local]
base_tools = [
    cyl(P["mountHole"] / 2, base_h + 2,
        (x, y, plate_bottom - 1)) for x, y in mount_xy
]
base_tools.extend([
    socket_tool(battery_inlet, XP, PR1, 64),
    socket_tool(battery_return, XP, PR1, 64)
])
base = cuts(base, base_tools)
battery_parts.append(base.val())

plate_cover = rounded(BL, BW, cover_h,
                      (BX, BY, plate_split + cover_h / 2), 6)
plate_cover = cuts(plate_cover, [
    cyl(P["mountHole"] / 2, cover_h + 2,
        (x, y, plate_split - 1)) for x, y in mount_xy
])
battery_parts.append(plate_cover.val())

rack_h = BH - base_h - cover_h
rail = P["batteryRail"]
rack = frame(BL, BW, rack_h, rail, (0, 0, rack_h / 2), 6)
rack = (rack.faces(">Z").workplane()
        .pushPoints(mount_xy_local)
        .cboreHole(P["mountHole"], P["mountCounterbore"],
                   P["mountCounterDepth"]))
battery_parts.append(rack.val().translate((BX, BY, plate_top)))

columns = int(P["batteryModuleColumns"])
rows = int(P["batteryModuleRows"])
gap = P["batteryModuleGap"]
module_l = (BL - 2 * rail - (columns + 1) * gap) / columns
module_w = (BW - 2 * rail - (rows + 1) * gap) / rows
module_h = rack_h - 3
wall = P["batteryShellWall"]
module = rounded(module_l, module_w, module_h,
                 (0, 0, module_h / 2), 6)
module = soft_chamfer(module, ">Z", 0.8)
module_inside = rounded(module_l - 2 * wall, module_w - 2 * wall,
                        module_h - wall + 1,
                        (0, 0, (module_h - wall - 1) / 2), 3)
module_tools = [module_inside.val()]
for x in (-module_l * 0.28, module_l * 0.28):
    for y in (-module_w * 0.24, module_w * 0.24):
        module_tools.append(
            slot_tool((x, y - 72), (x, y + 72), 13,
                      module_h - 1.2, 2.2)
        )
module_tools.append(
    block(96, 46, 1.3, (0, 0, module_h + 0.35))
)
module = cuts(module, module_tools)
for i in range(columns):
    for j in range(rows):
        x = BX - BL / 2 + rail + gap + module_l / 2 + i * (module_l + gap)
        y = BY - BW / 2 + rail + gap + module_w / 2 + j * (module_w + gap)
        battery_parts.append(module.val().translate((x, y, plate_top)))

battery_assembly = compound(battery_parts)

# 2. Front e-drive: Transverse motor, end caps, clamping mounts, inverter and oil-to-coolant heat exchange chamber.
drive_parts = []
motor_r = P["motorRadius"]
motor_l = P["motorLength"]
edrive_bottom = EZ - EH / 2
motor_z = edrive_bottom - motor_r - 7
motor_start = (EX, EY - motor_l / 2, motor_z)
drive_parts.append(ring(motor_r, motor_r - 8, motor_l, motor_start, YP))
drive_parts.append(ring(motor_r - 10, 47, motor_l - 10,
                        (EX, EY - motor_l / 2 + 5, motor_z), YP))
drive_parts.append(cyl(43, motor_l,
                       (EX, EY - motor_l / 2, motor_z), YP))
for sign in (-1, 1):
    direction = (0, sign, 0)
    end = (EX, EY + sign * motor_l / 2, motor_z)
    drive_parts.append(round_cap(motor_r + 5, 18, end, direction, 1))
    drive_parts.append(round_cap(44, 12, add(end, mul(direction, 18)),
                                 direction, 0.8))
    for j in range(8):
        ang = math.pi * j / 4
        screw = (EX + 86 * math.cos(ang),
                 end[1] + sign * 18,
                 motor_z + 86 * math.sin(ang))
        drive_parts.append(round_cap(5.5, 4, screw, direction, 0.5))

clamp_w = P["motorClampWidth"]
clamp = rounded(246, clamp_w, 217, (EX, 0, edrive_bottom - 108.5), 4)
clamp = clamp.cut(cyl(motor_r + 0.05, clamp_w + 2,
                      (EX, -clamp_w / 2 - 1, motor_z), YP))
for shift in (-125, 125):
    drive_parts.append(clamp.val().translate((0, EY + shift, 0)))

inv_h = P["inverterHeight"]
inv_top = edrive_bottom + inv_h
inv = rounded(EL, EW, inv_h, (EX, EY, edrive_bottom + inv_h / 2), 6)
inv = soft_chamfer(inv, "<Z", 0.7)
inv_inner = rounded(EL - 12, EW - 12, inv_h - 10,
                    (EX, EY, edrive_bottom + inv_h / 2), 4)
inv = inv.cut(inv_inner)
drive_parts.append(inv.val())
for k in range(8):
    y = EY - 175 + 50 * k
    drive_parts.append(block(5, 25, 38,
                             (EX + EL / 2 + 2.5, y, edrive_bottom + 33)))

oil_h = EH - inv_h
oil_top = EZ + EH / 2
oil = rounded(EL, EW, oil_h, (EX, EY, inv_top + oil_h / 2), 6)
oil = soft_chamfer(oil, ">Z", 0.7)
oil_chamber = rounded(EL - 20, EW - 20, oil_h - 12,
                      (EX, EY, inv_top + oil_h / 2), 5)
oil = oil.cut(oil_chamber)
drive_inlet = (1180, 65, oil_top)
drive_outlet = (1180, -103, oil_top)
oil_tools = [
    socket_tool(drive_inlet, UP, PR2, 7),
    socket_tool(drive_outlet, UP, PR2, 7),
    block(110, 42, 1.3, (EX + 48, EY, oil_top + 0.35))
]
for y in (EY - 160, EY + 160):
    oil_tools.append(slot_tool((EX - 65, y), (EX + 70, y), 12,
                               oil_top - 1.5, 2.5))
oil = cuts(oil, oil_tools)
drive_parts.append(oil.val())
for i in range(5):
    x = EX - 60 + i * 40
    drive_parts.append(block(4, EW - 64, oil_h - 12,
                             (x, EY, inv_top + oil_h / 2)))
drive_assembly = compound(drive_parts)

# 3. Manifold: Nine nonoverlapping milled branches and a ported cover plate.
manifold_parts = []
manifold_bottom = MZ - MH / 2
manifold_top = MZ + MH / 2
manifold_split = manifold_top - P["manifoldLid"]
manifold_body_h = MH - P["manifoldLid"]
manifold = rounded(ML, MW, manifold_body_h,
                   (MX, MY, manifold_bottom + manifold_body_h / 2), 6)
manifold = soft_chamfer(manifold, "<Z", 0.7)
p1x, p1y, p1z, p1r, p1h = round_data("pump1")
p2x, p2y, p2z, p2r, p2h = round_data("pump2")
port_angles = {
    7: 0, 8: 40, 5: 80, 3: 120, 4: 160,
    9: 200, 2: 240, 1: 280, 6: 320
}
valve_ports = {}
for n, angle in port_angles.items():
    ar = math.radians(angle)
    valve_ports[n] = (
        VX + P["valvePitchRadius"] * math.cos(ar),
        VY + P["valvePitchRadius"] * math.sin(ar)
    )
manifold_ports = {
    1: (p1x, p1y),
    2: (759, -260),
    3: (811, 288),
    4: (700, 222),
    5: (p2x, p2y),
    6: (957, -103),
    7: (957, 0),
    8: (957, 103),
    9: (699, -123)
}
mount_manifold = [
    (MX + sx * (ML / 2 - 17), MY + sy * (MW / 2 - 18))
    for sx in (-1, 1) for sy in (-1, 1)
]
manifold_tools = [
    slot_tool(valve_ports[n], manifold_ports[n],
              P["manifoldChannelWidth"],
              manifold_split - P["manifoldChannelDepth"],
              P["manifoldChannelDepth"] + 1)
    for n in range(1, 10)
]
manifold_tools.extend([
    cyl(3.3, manifold_body_h + 2, (x, y, manifold_bottom - 1))
    for x, y in mount_manifold
])
manifold = cuts(manifold, manifold_tools)
manifold_parts.append(manifold.val())

manifold_lid = rounded(ML, MW, P["manifoldLid"],
                       (MX, MY, manifold_split + P["manifoldLid"] / 2), 6)
manifold_lid = soft_chamfer(manifold_lid, ">Z", 0.6)
lid_tools = [
    cyl(P["valvePortRadius"], P["manifoldLid"] + 2,
        (x, y, manifold_split - 1)) for x, y in valve_ports.values()
]
for n, xy in manifold_ports.items():
    radius = 15.05 if n in (1, 5) else (
        (PR2 if n in (6, 7, 8) else PR1) + SA + 0.05
    )
    lid_tools.append(cyl(radius, P["manifoldLid"] + 2,
                         (xy[0], xy[1], manifold_split - 1)))
for x, y in mount_manifold:
    lid_tools.append(cyl(3.3, P["manifoldLid"] + 2,
                         (x, y, manifold_split - 1)))
manifold_lid = cuts(manifold_lid, lid_tools)
manifold_parts.append(manifold_lid.val())

# The nine-way valve uses switchable, layered equivalent valve chambers. Each layer connects only the currently assigned pair of ports.
active_links = VALVE_LINKS[MODE]
layer_h = P["valveLayerHeight"]
rotor_r = P["valveRotorRadius"]
for level in range(4):
    z0 = manifold_top + level * layer_h
    disk = (cq.Workplane("XY").circle(rotor_r).extrude(layer_h)
            .translate((VX, VY, z0)))
    if level < len(active_links):
        u, v = active_links[level]
        tools = [
            slot_tool(valve_ports[u], valve_ports[v],
                      P["valveBridgeWidth"], z0 - 1,
                      P["valveBridgeDepth"] + 1)
        ]
        remaining = set()
        for link in active_links[level + 1:]:
            remaining.update(link)
        for n in sorted(remaining):
            x, y = valve_ports[n]
            tools.append(cyl(P["valvePortRadius"], layer_h + 2,
                             (x, y, z0 - 1)))
        disk = cuts(disk, tools)
    manifold_parts.append(disk.val())

valve_body_top = manifold_top + 4 * layer_h
manifold_parts.append(ring(VR, rotor_r + 0.15, 4 * layer_h,
                           (VX, VY, manifold_top)))
valve_top = VZ + VH / 2
manifold_parts.append(round_cap(VR, 9, (VX, VY, valve_body_top), UP, 0.8))
manifold_parts.append(round_cap(68, valve_top - valve_body_top - 15,
                                (VX, VY, valve_body_top + 9), UP, 0.8))
pointer_z = valve_top - 6
pointer = (cq.Workplane("XY")
           .polyline([(-22, -7), (24, -7), (24, -14),
                      (52, 0), (24, 14), (24, 7), (-22, 7)])
           .close().extrude(6).val())
pointer = rot(pointer, UP, (MODE - 1) * 90)
manifold_parts.append(pointer.translate((VX, VY, pointer_z)))
for i in range(9):
    theta = math.radians(i * 40)
    x = VX + 80 * math.cos(theta)
    y = VY + 80 * math.sin(theta)
    manifold_parts.append(round_cap(4, 3, (x, y, valve_body_top + 9),
                                    UP, 0.5))

# Two vertical electric coolant pumps have bottom locating spigots that fit into the manifold and physical outlet bores at the top.
pump_outlets = {}
for number, key, pipe_r in ((1, "pump1", PR1), (2, "pump2", PR2)):
    x, y, z, radius, height = round_data(key)
    top_z = z + height / 2
    volute_z = manifold_top + 10
    manifold_parts.append(ring(15, pipe_r - P["waterWall"], 2,
                               (x, y, manifold_top - 2)))
    manifold_parts.append(ring(radius, pipe_r - P["waterWall"], 10,
                               (x, y, manifold_top)))
    manifold_parts.append(ring(radius, radius - 8, 42,
                               (x, y, volute_z)))
    manifold_parts.append(ring(radius - 5, radius - 16,
                               top_z - volute_z - 52,
                               (x, y, volute_z + 42)))
    manifold_parts.append(ring(radius - 3, pipe_r + SA + 0.05, 10,
                               (x, y, top_z - 10)))
    manifold_parts.append(ring(34, 22, 17,
                               (x, y, volute_z + 12)))
    for j in range(8):
        theta = j * 45
        rib = block(13, 5, 17, (40.5, 0, volute_z + 20.5))
        manifold_parts.append(rot(rib, UP, theta).translate((x, y, 0)))
    for j in range(10):
        theta = j * 36
        rib = block(4, 6, 33,
                    (radius - 3, 0, volute_z + 59))
        manifold_parts.append(rot(rib, UP, theta).translate((x, y, 0)))
    pump_outlets[number] = (x, y, top_z)

manifold_assembly = compound(manifold_parts)

# 4. Plate heat exchanger: Alternating fluid layers, four through-plate header bores and isolation collars.
chiller_parts = []
chiller_bottom = CZ - CH / 2
chiller_top = CZ + CH / 2
water_a = (811, 445, chiller_top)
water_b = (811, 534, chiller_top)
ref_a = (966, 534, chiller_top)
ref_b = (966, 445, chiller_top)
chiller_ports = [(water_a, PR1), (water_b, PR1),
                 (ref_a, PR3), (ref_b, PR3)]
plate_t = P["plateThickness"]
end_t = P["plateEndThickness"]
plate_n = int(P["plateCount"])
fluid_gap = (CH - 2 * end_t - plate_n * plate_t) / (plate_n + 1)
assert fluid_gap > 1

bottom_end = rounded(CL, CW, end_t,
                     (CX, CY, chiller_bottom + end_t / 2), 6)
bottom_end = soft_chamfer(bottom_end, "<Z", 0.7)
top_end = rounded(CL, CW, end_t,
                  (CX, CY, chiller_top - end_t / 2), 6)
top_end = soft_chamfer(top_end, ">Z", 0.7)
top_end_tools = [
    socket_tool(point, UP, radius, end_t + 1)
    for point, radius in chiller_ports
]
for sx in (-1, 1):
    for sy in (-1, 1):
        top_end_tools.append(cyl(
            2.75, end_t + 2,
            (CX + sx * (CL / 2 - 12),
             CY + sy * (CW / 2 - 12),
             chiller_top - end_t - 1)
        ))
top_end = cuts(top_end, top_end_tools)
chiller_parts.extend([bottom_end.val(), top_end.val()])
middle_plate = rounded(CL - 2, CW - 2, plate_t,
                       (CX, CY, plate_t / 2), 5)
middle_plate = cuts(middle_plate, [
    cyl(radius - (P["waterWall"] if radius == PR1 else P["refrigerantWall"]),
        plate_t + 2, (point[0], point[1], -1))
    for point, radius in chiller_ports
])
gasket_frame = frame(CL - 5, CW - 5, fluid_gap,
                     P["plateFrame"], (CX, CY, fluid_gap / 2), 4)
for i in range(plate_n + 1):
    z0 = chiller_bottom + end_t + i * (fluid_gap + plate_t)
    chiller_parts.append(gasket_frame.val().translate((0, 0, z0)))
    isolated = chiller_ports[2:] if i % 2 == 0 else chiller_ports[:2]
    for point, radius in isolated:
        inside_r = radius - (
            P["waterWall"] if radius == PR1 else P["refrigerantWall"]
        )
        chiller_parts.append(ring(inside_r + 3.2, inside_r, fluid_gap,
                                  (point[0], point[1], z0)))
    if i < plate_n:
        chiller_parts.append(middle_plate.val().translate(
            (0, 0, z0 + fluid_gap)
        ))
chiller_assembly = compound(chiller_parts)

# 5. Heat exchanger core template: Headers with through-holes on both sides, hollow flat tubes and simplified fins.
def exchanger_core(center, thickness, width, height, header_w,
                   count, fin_count, connections, tube_wall=1.1):
    x0, y0, z0 = center
    result_items = []
    span = width - 2 * header_w
    pitch = (height - 30) / count
    tube_h = min(8.5, pitch * 0.48)
    tube_w = thickness - 14
    assert tube_h > 2 * tube_wall and tube_w > 2 * tube_wall
    header = rounded(thickness, header_w, height, (0, 0, 0), 5)
    header_inside = rounded(thickness - 12, header_w - 12,
                            height - 12, (0, 0, 0), 3)
    header = header.cut(header_inside)
    offsets = [(i - (count - 1) / 2) * pitch for i in range(count)]
    for sign in (-1, 1):
        cy = y0 + sign * (width / 2 - header_w / 2)
        tank = header.translate((x0, cy, z0))
        slot_tools = [
            block(tube_w - 2 * tube_wall, 9,
                  tube_h - 2 * tube_wall,
                  (x0, cy - sign * (header_w / 2 - 3), z0 + dz))
            for dz in offsets
        ]
        point, direction, pipe_radius = connections[sign]
        slot_tools.append(socket_tool(point, direction, pipe_radius, 8))
        tank = cuts(tank, slot_tools)
        result_items.append(tank.val())
    tube = (cq.Workplane("XY").rect(tube_w, tube_h)
            .rect(tube_w - 2 * tube_wall, tube_h - 2 * tube_wall)
            .extrude(span, combine=False).val())
    tube = orient(tube, YP)
    for dz in offsets:
        result_items.append(tube.translate((x0, y0 - span / 2, z0 + dz)))
    fin_height = height - 18
    fin_x = x0 + tube_w / 2 + 0.45
    fin_step = span / (fin_count + 1)
    for i in range(fin_count):
        y = y0 - span / 2 + (i + 1) * fin_step
        result_items.append(block(0.9, 1.3, fin_height, (fin_x, y, z0)))
    for sign in (-1, 1):
        result_items.append(block(
            thickness - 4, span, 6,
            (x0, y0, z0 + sign * (height / 2 - 3))
        ))
    return result_items

front_parts = []
RX, RY, RZ, RT, RW, RH = box_data("ltr")
FX, FY, FZ, FT, FW, FH = box_data("condenser")
rad_in = (RX, RY - RW / 2, RZ - 90)
rad_out = (RX, RY + RW / 2, RZ + 75)
cond_hot = (FX, FY - FW / 2, 731)
cond_liquid = (FX, FY + FW / 2, 646)

front_parts.extend(exchanger_core(
    (RX, RY, RZ), RT, RW, RH, P["frontHeaderWidth"],
    int(P["radiatorTubes"]), int(P["frontFinCount"]),
    {-1: (rad_in, YM, PR2), 1: (rad_out, YP, PR2)}
))
front_parts.extend(exchanger_core(
    (FX, FY, FZ), FT, FW, FH, P["frontHeaderWidth"],
    int(P["condenserTubes"]), int(P["frontFinCount"]),
    {-1: (cond_hot, YM, PR3), 1: (cond_liquid, YP, PR3)}, 0.95
))

# Twin fans and rear frame: The blades use swept solid profiles with gaps between blades.
fan_r = P["fanRadius"]
fan_back = RX - RT / 2
fan_cy = [RY - P["fanPitch"] / 2, RY + P["fanPitch"] / 2]
fan_frame = (cq.Workplane("XY").box(10, RW - 12, RH - 8)
             .edges("|X").fillet(5)
             .translate((fan_back - 5, RY, RZ)))
fan_frame = cuts(fan_frame, [
    cyl(fan_r - 9, 12, (fan_back - 11, y, RZ), XP) for y in fan_cy
])
front_parts.append(fan_frame.val())
fan_x = fan_back - P["fanDepth"]
blade = (cq.Workplane("YZ")
         .polyline([(37, -10), (100, -21), (179, 0),
                    (204, 36), (183, 63), (115, 44), (39, 12)])
         .close().extrude(7).edges("|X").fillet(5))
blade = blade.cut(cyl(48, 9, (-1, 0, 0), XP))
blade_shape = blade.val()
for y in fan_cy:
    front_parts.append(ring(fan_r, fan_r - 9,
                            P["fanDepth"] - 10, (fan_x, y, RZ), XP))
    front_parts.append(block(8, 2 * fan_r, 18,
                             (fan_x - 4, y, RZ)))
    front_parts.append(round_cap(48, 43, (fan_x, y, RZ), XP, 0.8))
    for j in range(int(P["fanBladeCount"])):
        blade_angle = j * 360 / int(P["fanBladeCount"])
        blade_item = rot(blade_shape, XP, blade_angle)
        front_parts.append(blade_item.translate((fan_x + 17, y, RZ)))
    front_parts.append(round_cap(26, 5, (fan_x - 8, y, RZ), XM, 0.6))

# The heat exchanger mounting bridge has through-holes at both ends for mounting.
bridge_l = FX - FT / 2 - (RX + RT / 2)
bridge = rounded(bridge_l, 30, 14, (0, 0, 0), 3)
bridge = bridge.faces(">Z").workplane().hole(6.6)
for sy in (-1, 1):
    for sz in (-1, 1):
        front_parts.append(bridge.val().translate((
            RX + RT / 2 + bridge_l / 2,
            sy * (RW / 2 - 20), RZ + sz * 190
        )))
front_assembly = compound(front_parts)

# 6. Cabin air-side assembly: The heater core and evaporator are arranged side by side.
hvac_parts = []
core_thickness = (HL - 8) / 2
heater_x = HX - HL / 2 + core_thickness / 2
evap_x = HX + HL / 2 - core_thickness / 2
hvac_header = P["hvacHeaderWidth"]
hvac_y_lo = HY - HW / 2 + hvac_header / 2
hvac_y_hi = HY + HW / 2 - hvac_header / 2
heater_in = (HX - HL / 2, hvac_y_hi, 785)
heater_out = (HX - HL / 2, hvac_y_lo, 785)
evap_in = (HX + HL / 2, hvac_y_hi, 770)
evap_out = (HX + HL / 2, hvac_y_lo, 770)
hvac_parts.extend(exchanger_core(
    (heater_x, HY, HZ), core_thickness, HW, HH, hvac_header,
    int(P["hvacTubes"]), int(P["hvacFinCount"]),
    {-1: (heater_out, XM, PR1), 1: (heater_in, XM, PR1)}
))
hvac_parts.extend(exchanger_core(
    (evap_x, HY, HZ), core_thickness, HW, HH, hvac_header,
    int(P["hvacTubes"]), int(P["hvacFinCount"]),
    {-1: (evap_out, XP, PR3), 1: (evap_in, XP, PR3)}
))
for sy in (-1, 1):
    for sz in (-1, 1):
        hvac_parts.append(block(
            8, 48, 16,
            (HX, HY + sy * (HW / 2 - 30), HZ + sz * (HH / 2 - 12))
        ))
hvac_assembly = compound(hvac_parts)

# 7. Electric heater: Coolant jacket cavity, heating elements, ports and weight-reduction grooves on the cover face.
ptc_parts = []
ptc_in = (893, PY + PW / 2, PZ)
ptc_out = (PX + PL / 2, -555, PZ)
ptc_body = rounded(PL, PW, PH, (PX, PY, PZ), 6)
ptc_body = soft_chamfer(ptc_body, ">Z", 0.8)
ptc_cavity = rounded(PL - 14, PW - 14, PH - 16, (PX, PY, PZ), 4)
ptc_body = ptc_body.cut(ptc_cavity)
ptc_tools = [
    socket_tool(ptc_in, YP, PR1, 9),
    socket_tool(ptc_out, XP, PR1, 9),
    block(74, 32, 1.3, (PX, PY, PZ + PH / 2 + 0.35))
]
for sy in (-1, 1):
    y = PY + sy * 52
    ptc_tools.append(slot_tool((PX - 72, y), (PX + 72, y),
                               11, PZ + PH / 2 - 1.5, 2.5))
for sx in (-1, 1):
    for sy in (-1, 1):
        ptc_tools.append(cyl(
            2.75, 9,
            (PX + sx * (PL / 2 - 15), PY + sy * (PW / 2 - 15),
             PZ + PH / 2 - 8)
        ))
ptc_body = cuts(ptc_body, ptc_tools)
ptc_parts.append(ptc_body.val())
for i in range(7):
    x = PX - 78 + 26 * i
    ptc_parts.append(block(5, PW - 48, PH - 16, (x, PY, PZ)))
ptc_assembly = compound(ptc_parts)

# 8. Electric compressor and two electronic expansion valves.
compressor_parts = []
KX, KY, KZ, KR, KH = round_data("compressor")
compressor_bottom = KZ - KH / 2
compressor_top = KZ + KH / 2
compressor_high = (KX + 56, KY, compressor_top)
compressor_low = (KX - 56, KY, compressor_top)
compressor_parts.append(round_cap(KR, 16, (KX, KY, compressor_bottom),
                                  UP, 0.8))
compressor_parts.append(ring(KR, KR - 9, KH - 36,
                             (KX, KY, compressor_bottom + 16)))
compressor_parts.append(ring(73, 42, KH - 76,
                             (KX, KY, compressor_bottom + 26)))
compressor_parts.append(cyl(37, KH - 64,
                            (KX, KY, compressor_bottom + 20)))
compressor_lid = (cq.Workplane("XY").circle(KR).extrude(20)
                  .translate((KX, KY, compressor_top - 20)))
compressor_lid = end_chamfer(compressor_lid, ">Z", 0.8)
compressor_tools = [
    socket_tool(compressor_high, UP, PR3, 21),
    socket_tool(compressor_low, UP, PR3, 21)
]
for i in range(6):
    theta = math.radians(i * 60 + 30)
    compressor_tools.append(cyl(
        3.3, 22,
        (KX + 90 * math.cos(theta),
         KY + 90 * math.sin(theta), compressor_top - 21)
    ))
compressor_tools.append(block(48, 25, 1.3,
                              (KX, KY, compressor_top + 0.35)))
compressor_lid = cuts(compressor_lid, compressor_tools)
compressor_parts.append(compressor_lid.val())
for i in range(12):
    fin = block(5, 7, 125, (KR + 2.5, 0, KZ - 12))
    compressor_parts.append(rot(fin, UP, i * 30).translate((KX, KY, 0)))
compressor_assembly = compound(compressor_parts)

exv_parts = []
exv_ports = {}
for index, key in ((1, "exv1"), (2, "exv2")):
    x, y, z, radius, height = round_data(key)
    low = z - height / 2
    high = z + height / 2
    valve_len = 2 * radius
    valve_block = rounded(valve_len, 54, 36, (x, y, z), 5)
    valve_block = soft_chamfer(valve_block, ">Z", 0.6)
    valve_block = valve_block.cut(
        cyl(PR3 + SA + 0.05, valve_len + 2,
            (x - radius - 1, y, z), XP)
    )
    exv_parts.append(valve_block.val())
    exv_parts.append(round_cap(24, 12, (x, y, z - 18), DOWN, 0.7))
    exv_parts.append(round_cap(19, z - 30 - low,
                               (x, y, z - 30), DOWN, 0.6))
    exv_parts.append(ring(30, 13, high - z - 24,
                          (x, y, z + 18)))
    exv_parts.append(round_cap(30, 6, (x, y, high - 6), UP, 0.7))
    exv_parts.append(cyl(12, high - z - 24,
                         (x, y, z + 18)))
    exv_parts.append(block(22, 12, 19, (x, y - 36, z + 31)))
    exv_ports[index] = {
        "inlet": (x + radius, y, z),
        "outlet": (x - radius, y, z)
    }
exv_assembly = compound(exv_parts)

# 9. Hollow piping. Straight tubes and toroidal elbows meet at precisely tangent end faces.
PIPE_SPECS = {
    "battery": (PR1, P["waterWall"], P["waterBend"]),
    "drive": (PR2, P["waterWall"], P["waterBend"]),
    "refrigerant": (PR3, P["refrigerantWall"], P["refrigerantBend"])
}
pipe_groups = {"battery": [], "drive": [], "refrigerant": []}
FLOW_PATHS = []

@functools.lru_cache(maxsize=None)
def straight_template(radius, wall, length):
    return (cq.Workplane("XY").circle(radius).circle(radius - wall)
            .extrude(length, combine=False).val())

@functools.lru_cache(maxsize=None)
def elbow_template(radius, wall, bend):
    return (cq.Workplane("XZ")
            .pushPoints([(bend, 0)]).circle(radius)
            .pushPoints([(bend, 0)]).circle(radius - wall)
            .revolve(90, (0, 0), (0, 1), combine=False).val())

# Refrigerant elbows use closed annular sections.
# The local workplane origin is at the section center, and the rotation axis passes through the bend center.
@functools.lru_cache(maxsize=None)
def refrigerant_elbow_template(radius, wall, bend):
    inner = radius - wall
    assert bend > radius > inner > 0
    profile = (cq.Workplane("XZ", origin=(bend, 0, 0))
               .circle(radius)
               .circle(inner))
    return profile.revolve(
        90, (-bend, 0), (-bend, 1), combine=False
    ).val()

@functools.lru_cache(maxsize=None)
def fitting_template(radius, wall):
    insert = P["fittingInsert"]
    length = P["fittingLength"]
    inside = radius - wall
    profile = [
        (inside, -insert),
        (radius + SA - 0.6, -insert),
        (radius + SA, -insert + 0.6),
        (radius + SA, 0),
        (radius + 4.0, 0),
        (radius + 4.0, 3.4),
        (radius + 3.4, 4.0),
        (radius + 1.5, 4.0),
        (radius + 1.5, 7.0),
        (radius + 2.4, 7.0),
        (radius + 2.4, 9.4),
        (radius + 1.8, 10.0),
        (radius + 1.8, length - 0.6),
        (radius + 1.2, length),
        (inside, length)
    ]
    return radial_profile(profile)

def bend_orientation(s, u, v):
    if abs(u[2]) < 0.5:
        angle = math.degrees(math.atan2(u[1], u[0]))
        if abs(v[2]) > 0.5:
            twist = 90 * v[2]
        else:
            twist = 0 if u[0] * v[1] - u[1] * v[0] > 0 else 180
        return rot(rot(s, XP, twist), UP, angle)
    s = rot(s, YP, -90 * u[2])
    return rot(s, UP, math.degrees(math.atan2(v[1], v[0])) - 90)

# Refrigerant piping is grouped into continuous runs. Subsequent unions occur only at matching annular end faces within each run.
REFRIGERANT_RUNS = {}
REFRIGERANT_TEES = []

def line_route(name, circuit, tag, points, fitting_start=True, fitting_end=True):
    radius, wall, bend = PIPE_SPECS[circuit]
    original = [tuple(float(v) for v in p) for p in points]
    stations = list(original)
    directions = [unit(sub(stations[i + 1], stations[i]))
                  for i in range(len(stations) - 1)]
    for direction in directions:
        assert sum(abs(v) > 0.00001 for v in direction) == 1
    for i in range(len(directions) - 1):
        assert abs(dot(directions[i], directions[i + 1])) < 0.00001

    is_ref = circuit == "refrigerant"
    destination = [] if is_ref else pipe_groups[circuit]
    end_fitting = None

    if fitting_start:
        direction = directions[0]
        destination.append(orient(fitting_template(radius, wall), direction)
                           .translate(stations[0]))
        stations[0] = add(stations[0], mul(direction, P["fittingLength"]))
    if fitting_end:
        direction = mul(directions[-1], -1)
        end_fitting = orient(fitting_template(radius, wall), direction)
        end_fitting = end_fitting.translate(stations[-1])
        if not is_ref:
            destination.append(end_fitting)
        stations[-1] = add(stations[-1], mul(direction, P["fittingLength"]))

    movements = []
    total = 0.0
    cursor = stations[0]
    for i, direction in enumerate(directions):
        target = stations[i + 1]
        has_corner = i < len(directions) - 1
        finish = sub(target, mul(direction, bend)) if has_corner else target
        length = dot(sub(finish, cursor), direction)
        assert length > 0.001, name
        straight = straight_template(radius, wall, round(length, 6))
        destination.append(orient(straight, direction).translate(cursor))
        movements.append(("line", cursor, direction, length))
        total += length
        if has_corner:
            next_dir = directions[i + 1]
            center = add(finish, mul(next_dir, bend))
            u = mul(next_dir, -1)
            v = direction
            if is_ref:
                elbow_source = refrigerant_elbow_template(radius, wall, bend)
            else:
                elbow_source = elbow_template(radius, wall, bend)
            elbow = bend_orientation(elbow_source, u, v)
            destination.append(elbow.translate(center))
            arc_length = math.pi * bend / 2
            movements.append(("arc", center, u, v, bend, arc_length))
            total += arc_length
            cursor = add(target, mul(next_dir, bend))

    if is_ref:
        if end_fitting is not None:
            destination.append(end_fitting)
        REFRIGERANT_RUNS[name] = destination

    FLOW_PATHS.append({
        "name": name,
        "circuit": circuit,
        "tag": tag,
        "points": original,
        "segments": movements,
        "length": total,
        "innerRadius": radius - wall
    })

@functools.lru_cache(maxsize=None)
def tee_template(radius, wall, sideways):
    h = P["teeHalf"]
    branch = XM if sideways else UP
    main = cq.Workplane("XY").newObject([
        cyl(radius, 2 * h, (0, -h, 0), YP)
    ])
    main = main.union(cyl(radius, h, ZERO, branch))
    main = main.cut(cyl(radius - wall, 2 * h + 2, (0, -h - 1, 0), YP))
    main = main.cut(cyl(radius - wall, h + 1, ZERO, branch))
    return main.val()

# Refrigerant tee: The main tube uses a revolved thick-walled sleeve with a locally enlarged diameter.
# The main bore expands slightly at the branch so that the branch and main bores intersect away from tangency.
# The branch root is fully embedded in the main tube wall to prevent coplanar slivers and zero-thickness joints.
@functools.lru_cache(maxsize=None)
def refrigerant_tee_template(radius, wall):
    h = P["teeHalf"]
    ri = radius - wall
    chamber_r = ri + P["refTeeBoreStep"]
    barrel_r = P["refTeeBarrelR"]
    shoulder = h - P["refTeeNeck"]
    bore_shoulder = shoulder - 2.0
    chamfer = P["refTeeChamfer"]
    root = chamber_r + 0.5

    assert ri > 0
    assert chamber_r > ri
    assert barrel_r > radius
    assert bore_shoulder - chamfer > radius
    assert math.hypot(root, radius) < barrel_r
    assert h > shoulder > bore_shoulder > 0

    main_profile = [
        (ri, -h),
        (radius, -h),
        (radius, -shoulder),
        (barrel_r - chamfer, -shoulder),
        (barrel_r, -shoulder + chamfer),
        (barrel_r, shoulder - chamfer),
        (barrel_r - chamfer, shoulder),
        (radius, shoulder),
        (radius, h),
        (ri, h),
        (ri, bore_shoulder),
        (chamber_r, bore_shoulder - chamfer),
        (chamber_r, -bore_shoulder + chamfer),
        (ri, -bore_shoulder)
    ]
    barrel = orient(radial_profile(main_profile), YP)
    body = cq.Workplane("XY").newObject([barrel])
    branch = cyl(radius, h - root, (-h, 0, 0), XP)
    body = body.union(branch, clean=False)
    side_bore = cyl(ri, h + 1, (-h - 1, 0, 0), XP)
    body = body.cut(side_bore, clean=False)
    return body.val()

def tee(circuit, center, sideways=False):
    radius, wall, bend = PIPE_SPECS[circuit]
    if circuit == "refrigerant":
        assert sideways
        tee_body = refrigerant_tee_template(radius, wall).translate(center)
        REFRIGERANT_TEES.append(tee_body)
    else:
        pipe_groups[circuit].append(
            tee_template(radius, wall, sideways).translate(center)
        )
    h = P["teeHalf"]
    return (add(center, (0, -h, 0)),
            add(center, (0, h, 0)),
            add(center, (-h, 0, 0) if sideways else (0, 0, h)))

def manifold_point(n):
    x, y = manifold_ports[n]
    return (x, y, manifold_top)

# Battery coolant path: Pump 1 - heater - battery cold plate - nine-way valve.
line_route("Battery Pump to Heater", "battery", "battery", [
    pump_outlets[1],
    (p1x, p1y, PZ),
    ptc_in
])
line_route("Heater to Cold Plate", "battery", "battery", [
    ptc_out,
    (1070, -555, PZ),
    (1070, -555, plate_channel_z),
    battery_inlet
])
line_route("Cold Plate Return", "battery", "battery", [
    battery_return,
    (1040, d, plate_channel_z),
    (1040, -360, plate_channel_z),
    (1040, -360, 466),
    (759, -360, 466),
    (759, -260, 466),
    manifold_point(2)
])

# Plate HX coolant path: The direct return and heater core branch share an outlet through a tee.
water_tee_minus, water_tee_plus, water_tee_up = tee(
    "battery", (700, 350, 624)
)
line_route("Plate HX Supply", "battery", "chillerWater", [
    manifold_point(3),
    (811, 288, 610),
    (811, 445, 610),
    water_a
])
line_route("Plate HX Outlet", "battery", "chillerWater", [
    water_b,
    (811, 534, 624),
    (700, 534, 624),
    water_tee_plus
], True, False)
line_route("Plate HX Direct Return", "battery", "directReturn", [
    water_tee_minus,
    (700, 222, 624),
    manifold_point(4)
], False, True)
line_route("Heater Core Supply", "battery", "heaterCore", [
    water_tee_up,
    (700, 350, 785),
    (700, hvac_y_hi, 785),
    heater_in
], False, True)
line_route("Heater Core Return", "battery", "heaterCore", [
    heater_out,
    (699, hvac_y_lo, 785),
    (699, -123, 785),
    manifold_point(9)
])

# E-drive coolant path: Pump 2 - oil cooler - nine-way valve - low-temperature radiator.
line_route("E-drive Pump to Oil Cooler", "drive", "drive", [
    pump_outlets[2],
    (p2x, p2y, 562),
    (1180, p2y, 562),
    (1180, 65, 562),
    drive_inlet
])
line_route("Oil Cooler Return", "drive", "drive", [
    drive_outlet,
    (1180, -103, 535),
    (957, -103, 535),
    manifold_point(6)
])
line_route("Radiator Supply", "drive", "radiator", [
    manifold_point(7),
    (957, 0, 599),
    (1650, 0, 599),
    (1650, -675, 599),
    (1650, -675, RZ - 90),
    (RX, -675, RZ - 90),
    rad_in
])
line_route("Radiator Return", "drive", "radiator", [
    rad_out,
    (RX, 675, RZ + 75),
    (1750, 675, RZ + 75),
    (1750, 675, 599),
    (1750, 103, 599),
    (957, 103, 599),
    manifold_point(8)
])

# Refrigerant hydraulic topology: The compressor incorporates an equivalent reversing mechanism that reverses flow in the common trunk in winter.
liquid_minus, liquid_plus, liquid_branch = tee(
    "refrigerant", (1355, 534, 646), True
)
suction_minus, suction_plus, suction_branch = tee(
    "refrigerant", (1494, 330, 830), True
)
line_route("Compressor to Front HX", "refrigerant", "refCommon", [
    compressor_high,
    (KX + 56, KY, 731),
    (1810, KY, 731),
    (1810, -746, 731),
    (FX, -746, 731),
    cond_hot
])
line_route("Front HX Liquid Line", "refrigerant", "refCommon", [
    cond_liquid,
    (FX, 746, 646),
    (1355, 746, 646),
    liquid_plus
], True, False)
line_route("Cabin Valve Liquid Supply", "refrigerant", "refCabin", [
    liquid_minus,
    (1355, 387, 646),
    (1355, 387, 770),
    (1355, 260, 770),
    exv_ports[1]["inlet"]
], False, True)
line_route("Cabin Valve to Evaporator", "refrigerant", "refCabin", [
    exv_ports[1]["outlet"],
    (1162, 260, 770),
    (1162, hvac_y_hi, 770),
    evap_in
])
line_route("Evaporator Vapor Return", "refrigerant", "refCabin", [
    evap_out,
    (1494, hvac_y_lo, 770),
    (1494, hvac_y_lo, 830),
    suction_minus
], True, False)
line_route("Plate HX Valve Liquid Supply", "refrigerant", "refChiller", [
    liquid_branch,
    exv_ports[2]["inlet"]
], False, True)
line_route("Plate HX Valve to Plate HX", "refrigerant", "refChiller", [
    exv_ports[2]["outlet"],
    (966, 534, 646),
    ref_a
])
line_route("Plate HX Vapor Return", "refrigerant", "refChiller", [
    ref_b,
    (966, 445, 830),
    (1410, 445, 830),
    (1410, 330, 830),
    suction_branch
], True, False)
line_route("Compressor Common Vapor Return", "refrigerant", "refCommon", [
    suction_plus,
    (1494, KY, 830),
    compressor_low
], False, True)

# Grouped batch fusion applies only to refrigerant piping.
# Each of the five independent pipe groups forms a continuous solid with all physical bores retained.
def join_refrigerant_sections(sections):
    assert len(sections) > 0
    if len(sections) == 1:
        return sections[0]
    first = cq.Workplane("XY").newObject([sections[0]])
    others = cq.Workplane("XY").newObject(sections[1:])
    return first.union(others, clean=False).val()

ref_high_line = join_refrigerant_sections(
    REFRIGERANT_RUNS["Compressor to Front HX"]
)

ref_liquid_sections = [REFRIGERANT_TEES[0]]
for route_name in ("Front HX Liquid Line", "Cabin Valve Liquid Supply", "Plate HX Valve Liquid Supply"):
    ref_liquid_sections.extend(REFRIGERANT_RUNS[route_name])
ref_liquid_network = join_refrigerant_sections(ref_liquid_sections)

ref_cabin_line = join_refrigerant_sections(
    REFRIGERANT_RUNS["Cabin Valve to Evaporator"]
)

ref_chiller_line = join_refrigerant_sections(
    REFRIGERANT_RUNS["Plate HX Valve to Plate HX"]
)

ref_suction_sections = [REFRIGERANT_TEES[1]]
for route_name in ("Evaporator Vapor Return", "Plate HX Vapor Return", "Compressor Common Vapor Return"):
    ref_suction_sections.extend(REFRIGERANT_RUNS[route_name])
ref_suction_network = join_refrigerant_sections(ref_suction_sections)

pipe_groups["refrigerant"] = [
    ref_high_line,
    ref_liquid_network,
    ref_cabin_line,
    ref_chiller_line,
    ref_suction_network
]

battery_pipes = compound(pipe_groups["battery"])
drive_pipes = compound(pipe_groups["drive"])
refrigerant_pipes = compound(pipe_groups["refrigerant"])

# 10. Assembly tree and materials. Each subassembly reuses the solids above without rebuilding them.
PARTS = {
    "01 Battery Pack and Cold Plate": battery_assembly,
    "02 Front E-drive and Oil Cooler": drive_assembly,
    "03 to 06 Integrated Pumps/Valves": manifold_assembly,
    "07 Plate Heat Exchanger": chiller_assembly,
    "08 to 09 Front-End Assembly": front_assembly,
    "10 Electric Compressor": compressor_assembly,
    "11 to 12 Expansion Valves": exv_assembly,
    "13 Cabin HVAC": hvac_assembly,
    "14 Electric Heater": ptc_assembly,
    "Battery Coolant Piping": battery_pipes,
    "E-drive Coolant Piping": drive_pipes,
    "Refrigerant Piping": refrigerant_pipes
}
MATERIALS = {
    "01 Battery Pack and Cold Plate": "aluminum",
    "02 Front E-drive and Oil Cooler": "aluminumCast",
    "03 to 06 Integrated Pumps/Valves": "anodized",
    "07 Plate Heat Exchanger": "steel",
    "08 to 09 Front-End Assembly": "aluminum",
    "10 Electric Compressor": "aluminumCast",
    "11 to 12 Expansion Valves": "steel",
    "13 Cabin HVAC": "aluminum",
    "14 Electric Heater": "anodized",
    "Battery Coolant Piping": "rubber",
    "E-drive Coolant Piping": "polymer",
    "Refrigerant Piping": "copper"
}
DENSITIES = {
    "01 Battery Pack and Cold Plate": P["aluminumDensity"],
    "02 Front E-drive and Oil Cooler": P["aluminumDensity"],
    "03 to 06 Integrated Pumps/Valves": P["aluminumDensity"],
    "07 Plate Heat Exchanger": P["steelDensity"],
    "08 to 09 Front-End Assembly": P["aluminumDensity"],
    "10 Electric Compressor": P["aluminumDensity"],
    "11 to 12 Expansion Valves": P["steelDensity"],
    "13 Cabin HVAC": P["aluminumDensity"],
    "14 Electric Heater": P["aluminumDensity"],
    "Battery Coolant Piping": P["rubberDensity"],
    "E-drive Coolant Piping": P["polymerDensity"],
    "Refrigerant Piping": P["copperDensity"]
}
result = cq.Compound.makeCompound(list(PARTS.values()))

# 11. Component hotspots, staged explanations and viewer-readable flow direction data for each operating condition.
HOTSPOT_DEFINITIONS = [
    (1, "battery", "Battery Pack", "Battery Cooling Plate", "The bottom serpentine coolant channel regulates cell temperature.", 1),
    (2, "edrive", "Front E-drive", "E-drive Oil Cooler", "It transfers e-drive losses to the coolant.", 1),
    (3, "itm", "Integrated Module", "Integrated Thermal Module", "The nine-branch manifold configures series and parallel loops.", 2),
    (4, "pump1", "Battery Pump", "Electric Coolant Pump", "It circulates battery coolant.", 2),
    (5, "pump2", "E-drive Pump", "Electric Coolant Pump", "It circulates e-drive coolant.", 2),
    (6, "valve9", "Nine-Way Valve", "Multiport Electric Coolant Valve", "It switches between heat rejection, plate HX, recovery and bypass branches.", 2),
    (7, "chiller", "Chiller", "Plate Heat Exchanger", "Refrigerant and coolant exchange heat through separating plates.", 3),
    (8, "condenser", "Front Condenser", "Microchannel Heat Exchanger", "It rejects heat in cooling mode and absorbs ambient heat in heat pump mode.", 3),
    (9, "ltr", "Low-Temperature Radiator", "Low-Temperature Radiator and Fan", "It rejects e-drive waste heat to the surroundings.", 3),
    (10, "compressor", "Electric Compressor", "Electric Compressor", "It compresses refrigerant and maintains refrigerant circulation.", 4),
    (11, "exv1", "Cabin Expansion Valve", "Electronic Expansion Valve", "It regulates refrigerant flow to the cabin evaporator.", 2),
    (12, "exv2", "Plate HX Expansion Valve", "Electronic Expansion Valve", "It regulates the plate HX branch and supports reverse throttling in heat pump mode.", 2),
    (13, "hvac", "Cabin HVAC", "Evaporator and Heater Core", "The two cores regulate air-side temperature.", 3),
    (14, "ptc", "Electric Heater", "Electric Coolant Heater", "It supplies additional power for winter battery preheating.", 1)
]
HOTSPOTS = []
for idx, key, title, category, note, stage in HOTSPOT_DEFINITIONS:
    raw = numbers(key)
    HOTSPOTS.append({
        "id": idx,
        "name": title,
        "category": category,
        "point": (raw[0], raw[2], raw[1]),
        "note": note,
        "stage": stage
    })

STAGES = [
    {"id": 1, "name": "Heat Collection",
     "parts": [1, 2, 14],
     "note": "Read battery self-heating, e-drive losses, cabin demand and auxiliary heating power."},
    {"id": 2, "name": "Flow Path Control",
     "parts": [3, 4, 5, 6, 11, 12],
     "note": "Set the nine-way valve connections, coolant pumps and two expansion valves according to operating conditions."},
    {"id": 3, "name": "Heat Exchange",
     "parts": [7, 8, 9, 13],
     "note": "The plate HX, front-end module and cabin cores transfer heat."},
    {"id": 4, "name": "Circulation",
     "parts": [4, 5, 10],
     "note": "Circulate fluid through active branches and calculate heat loads, temperature differences and hydraulic power."}
]

def flow_direction(tag, mode):
    if tag == "battery":
        return 1
    if tag == "drive":
        return 0 if mode == 3 else 1
    if tag == "radiator":
        return 1 if mode == 1 else 0
    if tag == "chillerWater":
        return 1 if mode in (1, 2, 3) else 0
    if tag == "directReturn":
        return 1 if mode in (1, 3) else 0
    if tag == "heaterCore":
        return 1 if mode == 2 else 0
    if tag == "refCabin":
        return 1 if mode == 1 else 0
    if tag in ("refChiller", "refCommon"):
        return -1 if mode == 2 else (1 if mode in (1, 3) else 0)
    return 0

def flow_rate(path, mode):
    state = MODE_DATA[mode]
    if flow_direction(path["tag"], mode) == 0:
        return 0.0
    if path["circuit"] == "battery":
        return state["batteryFlow"]
    if path["circuit"] == "drive":
        return state["driveFlow"]
    rate = state["refrigerantFlow"]
    if mode == 1:
        total = state["evaporatorHeat"]
        if path["tag"] == "refCabin":
            return rate * state["cabinHeat"] / total
        if path["tag"] == "refChiller":
            return rate * state["batterySelfHeat"] / total
    return rate

def trajectory_point(path, distance):
    remaining = distance % path["length"]
    for segment in path["segments"]:
        segment_length = segment[-1]
        if remaining <= segment_length:
            if segment[0] == "line":
                return add(segment[1], mul(segment[2], remaining))
            center, u, v, radius = segment[1:5]
            angle = remaining / radius
            return add(center, add(mul(u, radius * math.cos(angle)),
                                   mul(v, radius * math.sin(angle))))
        remaining -= segment_length
    return path["segments"][0][1]

def flow_frame(mode, seconds, marker_spacing=180):
    frame_data = []
    for path in FLOW_PATHS:
        direction = flow_direction(path["tag"], mode)
        rate = flow_rate(path, mode)
        if direction == 0 or rate <= 0:
            continue
        area = math.pi * path["innerRadius"] ** 2
        speed = rate * 1000000 / 60 / area
        count = max(1, int(path["length"] / marker_spacing))
        markers = [
            trajectory_point(path, direction * seconds * speed
                             + j * path["length"] / count)
            for j in range(count)
        ]
        frame_data.append({
            "name": path["name"],
            "circuit": path["circuit"],
            "direction": direction,
            "flow": rate,
            "markers": markers
        })
    return frame_data

FLOW_STATES = {
    mode: {
        "name": MODE_NAMES[mode],
        "valveLinks": VALVE_LINKS[mode],
        "paths": [
            {
                "name": path["name"],
                "direction": flow_direction(path["tag"], mode),
                "flow": round(flow_rate(path, mode), 3)
            }
            for path in FLOW_PATHS
        ]
    }
    for mode in range(1, 5)
}

# 12. Engineering quantities: Calculations apply only to the selected operating condition. Pump power is hydraulic output power, not electrical input power.
s = STATE
cop_type = "Heating" if MODE == 2 else "Cooling"
cop_note = (
    "Compressor off, waste heat and the electric heater supply heat; electric heating power"
    + str(round(s["heaterPower"], 2)) + " kW"
    if MODE == 4 else
    cop_type + "Cycle estimate, compressor power"
    + str(round(s["compressorPower"], 2)) + "kW; evaporation/condensation temperature"
    + str(round(s["evapTemperature"], 1)) + "/"
    + str(round(s["condTemperature"], 1)) + " ℃"
)
METRICS = [
    {
        "label": "Battery-Side Heat Load",
        "value": round(s["batteryHeat"], 3),
        "unit": "kW",
        "note": MODE_NAMES[MODE] + "; flow"
                + str(round(s["batteryFlow"], 2)) + "L/min, outlet temperature rise"
                + str(round(s["batteryDeltaT"], 2))
                + "K; negative values indicate heat transfer from coolant to battery"
    },
    {
        "label": "E-drive-Side Heat Load",
        "value": round(s["driveHeat"], 3),
        "unit": "kW",
        "note": "Flow" + str(round(s["driveFlow"], 2))
                + "L/min, outlet temperature rise" + str(round(s["driveDeltaT"], 2))
                + "K; losses calculated from e-drive efficiency"
    },
    {
        "label": "Refrigerant Cycle Heat Load",
        "value": round(s["condenserHeat"] if MODE == 2
                       else s["evaporatorHeat"], 3),
        "unit": "kW",
        "note": "Mass Flow" + str(round(s["refrigerantMass"] * 1000, 2))
                + "g/s, liquid equivalent" + str(round(s["refrigerantFlow"], 2))
                + "L/min; evaporator and condenser terminal temperature differences"
                + str(round(s["evaporatorDeltaT"], 2)) + "/"
                + str(round(s["condenserDeltaT"], 2)) + " K"
    },
    {
        "label": "Twin-Pump Hydraulic Power",
        "value": round(s["pumpPower"], 2),
        "unit": "W",
        "note": "Battery Pump" + str(round(s["batteryPumpPower"], 2))
                + "W, e-drive pump" + str(round(s["drivePumpPower"], 2))
                + "W; calculated as branch pressure drop times volumetric flow"
    },
    {
        "label": "Heat Pump Cycle COP",
        "value": round(s["COP"], 3),
        "unit": "",
        "note": cop_note
    }
]
