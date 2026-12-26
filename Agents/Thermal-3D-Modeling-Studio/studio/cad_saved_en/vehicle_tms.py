import cadquery as cq
import math

P = {
    "voltage": 800, "capacity": 100, "mode": 0,
    "rho": 1069, "cp": 3280, "eta": 0.92,
    "flowBattery": 12, "flowDrive": 15,
    "dpBattery": 45, "dpDrive": 60,
    "ev": 5, "air": -15, "cond": 55, "heat": 50,
    "k": 0.45, "dh": 120, "rl": 1.05, "sh": 5,
    "m0Battery": 2, "m0Shaft": 40, "m0Cabin": 4, "m0Warm": 0,
    "m1Battery": 0.5, "m1Shaft": 25, "m1Cabin": 5, "m1Warm": 0.5,
    "m2Battery": 12, "m2Shaft": 0, "m2Cabin": 0, "m2Warm": 0,
    "m3Battery": 0, "m3Shaft": 25, "m3Cabin": 0, "m3Warm": 3,
    "coolantOD": 20, "coolantWall": 2,
    "refrigerantOD": 12, "refrigerantWall": 1.2,
    "coolantBend": 29, "refrigerantBend": 18,
    "insert": 4, "fitClearance": 0.08, "collarLength": 5,
    "corner": 5, "edge": 0.6, "mountHole": 6.6,
    "mountCounterbore": 11, "mountDepth": 6,
    "batteryX": -150, "batteryZ": 232,
    "plateL": 2100, "plateW": 1340, "plateT": 34,
    "plateOffsetZ": -67, "plateWall": 6, "plateBorder": 24,
    "plateRuns": 12, "plateRib": 14, "plateTurn": 108,
    "packL": 2070, "packW": 1310, "packH": 125,
    "packWall": 5, "packTop": 293,
    "ribCount": 10, "ribL": 180, "ribW": 1250,
    "ribH": 10, "ribPitch": 202, "ribFirstX": -909,
    "ribOffsetZ": 66,
    "sideY": 689, "sideZ": 185, "sideFrontX": 540,
    "sideRearX": -1060, "turnX": -1120,
    "motorX": 1330, "motorZ": 403,
    "motorR": 166, "motorL": 560, "motorWall": 13,
    "motorCoverR": 170, "motorCoverL": 42, "motorCoverY": -260,
    "inverterL": 300, "inverterW": 395, "inverterH": 100,
    "inverterOffsetZ": 190,
    "oilL": 186, "oilW": 65, "oilH": 130, "oilY": -306,
    "moduleX": 809, "moduleZ": 351,
    "moduleL": 268, "moduleW": 672, "moduleH": 60,
    "moduleGalleryH": 26, "moduleBore": 26,
    "pumpX": 800, "pumpY": 237, "pumpZ": 456,
    "pumpR": 76, "pumpH": 124, "pumpFlangeR": 82,
    "pumpFlangeH": 42, "pumpFlangeOffset": -36,
    "valveX": 835, "valveZ": 480, "valveR": 105,
    "valveH": 145, "valveCapR": 86, "valveCapH": 65,
    "valveCapOffset": 78, "valvePorts": 9,
    "valvePortR": 14, "valvePortH": 50, "valvePortPitch": 105,
    "chillerX": 1090, "chillerY": -475, "chillerZ": 470,
    "chillerL": 188, "chillerW": 160, "chillerT": 14,
    "chillerCount": 10, "chillerPitch": 17, "chillerOffset": -76,
    "chillerPortX": 60, "chillerPortY": 48,
    "condenserX": 2080, "radiatorX": 1985, "frontZ": 627,
    "coreThickness": 50, "coreHeight": 480, "coreWidth": 1260,
    "headerWidth": 60, "headerWall": 4,
    "flatCount": 20, "flatPitch": 24, "flatOffset": -228,
    "flatWidth": 59, "flatHeight": 8, "flatBoreW": 40, "flatBoreH": 4,
    "fanR": 210, "fanThickness": 32, "fanOffsetX": -62,
    "fanY": 316, "fanBladeX": -88, "fanBladeT": 23,
    "fanBladeWidth": 48, "fanBladeLength": 380,
    "fanBladeCount": 10, "fanHubR": 53, "fanHubL": 40,
    "fanHubX": -98,
    "compressorX": 1560, "compressorY": -446, "compressorZ": 530,
    "compressorR": 108, "compressorL": 250,
    "compressorBandR": 111, "compressorBandL": 64,
    "compressorBandY": -88,
    "exvX": 1230, "exvMainY": 370, "exvMainZ": 825,
    "exvBatteryY": -466, "exvBatteryZ": 684,
    "exvR": 34, "exvH": 68, "exvCapR": 44, "exvCapH": 56,
    "exvCapOffset": 55,
    "hvacX": 915, "hvacZ": 785,
    "hvacL": 280, "hvacW": 553, "hvacH": 200,
    "cabinCoreL": 120, "cabinCoreW": 515, "cabinCoreH": 20,
    "cabinCoreOffsetX": 65, "cabinCoreOffsetZ": 105,
    "ptcX": 672, "ptcY": 410, "ptcZ": 648,
    "ptcL": 194, "ptcW": 171, "ptcH": 96,
    "junctionX": 1480, "junctionY": 0, "junctionZ": 810,
    "driveViaX": 1600, "driveViaY": 490, "driveViaZ": 400,
    "returnViaX": 1720, "returnViaY": -530, "returnViaZ": 370,
    "aluminumDensity": 2.70, "copperDensity": 8.96,
    "brassDensity": 8.50, "steelDensity": 7.90,
    "polymerDensity": 1.40, "hoseDensity": 1.15,
    "sealDensity": 1.20
}

DENSITY = P["aluminumDensity"]
NAME = "800 V BEV Thermal Management"

X = (1, 0, 0)
Y = (0, 1, 0)
Z = (0, 0, 1)
O = (0, 0, 0)

def add(a, b):
    return tuple(a[i] + b[i] for i in range(3))

def sub(a, b):
    return tuple(a[i] - b[i] for i in range(3))

def mul(a, s):
    return tuple(v * s for v in a)

def dot(a, b):
    return sum(a[i] * b[i] for i in range(3))

def cross(a, b):
    return (a[1] * b[2] - a[2] * b[1],
            a[2] * b[0] - a[0] * b[2],
            a[0] * b[1] - a[1] * b[0])

def length(a):
    return math.sqrt(dot(a, a))

def unit(a):
    n = length(a)
    return mul(a, 1.0 / n)

def neg(a):
    return mul(a, -1)

def compound(items):
    return cq.Compound.makeCompound(list(items))

def cylinder(r, h, p, axis=Z):
    return cq.Solid.makeCylinder(r, h, cq.Vector(*p), cq.Vector(*axis))

def soft_chamfer(wp, face, c):
    for size in (c, c / 2, c / 4):
        try:
            return wp.faces(face).edges("not %CIRCLE").chamfer(size)
        except Exception:
            continue
    return wp

def rounded(l, w, h, pos=O, r=4, chamfer=0):
    wp = cq.Workplane("XY").box(l, w, h)
    if r > 0:
        rad = min(r, l / 3.2, w / 3.2)
        try:
            wp = wp.edges("|Z").fillet(rad)
        except Exception:
            wp = wp.edges("|Z").fillet(rad / 2)
    if chamfer > 0:
        wp = soft_chamfer(wp, ">Z", chamfer)
    return wp.val().translate(pos)

def turned(profile):
    return (cq.Workplane("XZ").polyline(profile).close()
            .revolve(360, (0, 0), (0, 1)).val())

def orient(shape, axis):
    a = unit(axis)
    k = cross(Z, a)
    if length(k) < 1e-9:
        if a[2] < 0:
            return shape.rotate(O, X, 180)
        return shape
    return shape.rotate(O, k, math.degrees(math.atan2(length(k), dot(Z, a))))

def spindle(profile, pos=O, axis=Z):
    return orient(turned(profile), axis).translate(pos)

def ring(ro, ri, h, pos, axis=Z):
    a = (cq.Workplane("XY").circle(ro).circle(ri).extrude(h).val())
    return orient(a, axis).translate(pos)

def slot_tool(l, w, h, pos, angle=0):
    return (cq.Workplane("XY").slot2D(l, w, angle).extrude(h)
            .val().translate(pos))

def hollow_rect(l, w, h, pos, wall, r=4):
    body = rounded(l, w, h, pos, r, P["edge"])
    void = rounded(l - 2 * wall, w - 2 * wall, h - 2 * wall,
                   pos, max(1, r - 1))
    return body.cut(void)

CW = P["coolantOD"]
RF = P["refrigerantOD"]
CI = CW / 2 - P["coolantWall"]
RI = RF / 2 - P["refrigerantWall"]
INS = P["insert"]

def socket(pos, outward, d, depth):
    bore = CI if d == CW else RI
    seat = d / 2 + P["fitClearance"]
    prof = [(0, -depth), (bore, -depth),
            (bore, -INS - 0.1), (seat, -INS - 0.1),
            (seat, -0.6), (seat + 0.6, 0),
            (seat + 0.6, 2), (0, 2)]
    return spindle(prof, pos, outward)

def counterbore(pos, h):
    r = P["mountHole"] / 2
    rb = P["mountCounterbore"] / 2
    dep = P["mountDepth"]
    return spindle([(0, -h - 1), (r, -h - 1), (r, -dep),
                    (rb, -dep), (rb, 1), (0, 1)], pos)

# Battery bottom cold plate: Alternating odd and even baffles form a continuous twelve-pass flow channel.
bx = P["batteryX"]
pz = P["batteryZ"] + P["plateOffsetZ"]
pl = P["plateL"]
pw = P["plateW"]
pt = P["plateT"]
plate_top = pz + pt / 2
plate_bottom = pz - pt / 2
plate = rounded(pl, pw, pt, (bx, 0, pz), 6, P["edge"])
xmin = bx - pl / 2 + P["plateBorder"] + 2
xmax = bx + pl / 2 - P["plateBorder"] - 2
ymin = -pw / 2 + P["plateBorder"]
ymax = -ymin
nr = int(P["plateRuns"])
pitch = (ymax - ymin) / nr
half_web = P["plateRib"] / 2
gap = P["plateTurn"]
boundary = [(xmin, ymin), (xmax, ymin)]
for i in range(2, nr, 2):
    yy = ymin + i * pitch
    boundary.extend([(xmax, yy - half_web),
                     (xmin + gap, yy - half_web),
                     (xmin + gap, yy + half_web),
                     (xmax, yy + half_web)])
boundary.extend([(xmax, ymax), (xmin, ymax)])
for i in range(nr - 1, 0, -2):
    yy = ymin + i * pitch
    boundary.extend([(xmin, yy + half_web),
                     (xmax - gap, yy + half_web),
                     (xmax - gap, yy - half_web),
                     (xmin, yy - half_web)])
channel_h = pt - 2 * P["plateWall"]
channel = (cq.Workplane("XY").polyline(boundary).close()
           .extrude(channel_h).edges("|Z").fillet(4).val()
           .translate((0, 0, plate_bottom + P["plateWall"])))
plate = plate.cut(channel)
plate_tools = []
battery_ports = {}
for s in (-1, 1):
    pos = (P["sideRearX"], s * pw / 2, pz)
    battery_ports[s] = pos
    plate_tools.append(socket(pos, (0, s, 0), CW, 30))
for sx in (-1, 1):
    for sy in (-1, 1):
        plate_tools.append(cylinder(4.5, pt + 2,
                           (bx + sx * (pl / 2 - 10),
                            sy * (pw / 2 - 8), plate_bottom - 1)))
plate = plate.cut(compound(plate_tools))

# The battery tray and cover have true thin-walled cavities. The top cover retains ten stiffening ribs.
pack_top = P["packTop"]
pack_h = pack_top - plate_top
pack_z = (pack_top + plate_top) / 2
pack = hollow_rect(P["packL"], P["packW"], pack_h,
                   (bx, 0, pack_z), P["packWall"], 6)
pack_details = []
for i in range(int(P["ribCount"]) - 1):
    xx = bx + P["ribFirstX"] + (i + 0.5) * P["ribPitch"]
    for sy in (-1, 1):
        pack_details.append(slot_tool(160, 8, 2,
                            (xx, sy * 472, pack_top - 1.5), 90))
for sx in (-1, 1):
    for sy in (-1, 1):
        pack_details.append(cylinder(3.3, 8,
                            (bx + sx * 1015, sy * 640, pack_top - 7)))
pack = pack.cut(compound(pack_details))

rib_z = P["batteryZ"] + P["ribOffsetZ"]
rib_base = rounded(P["ribL"], P["ribW"], P["ribH"], O, 4, 0.5)
ribs = []
mount_xy = [(698, -142), (865, -142), (698, 142), (865, 142)]
for i in range(int(P["ribCount"])):
    xx = bx + P["ribFirstX"] + i * P["ribPitch"]
    item = rib_base.translate((xx, 0, rib_z))
    if i == 4:
        item = item.cut(rounded(122, 58, 0.6,
                        (xx, 0, rib_z + P["ribH"] / 2), 3))
    if i == int(P["ribCount"]) - 1:
        local_holes = [cylinder(3, 9, (x, y, 295))
                       for x, y in mount_xy
                       if abs(x - xx) < P["ribL"] / 2 - 4]
        if local_holes:
            item = item.cut(compound(local_holes))
    ribs.append(item)
pack_group = compound([pack] + ribs)

# Transverse electric drive: The assembly includes a revolved housing, hollow shaft sleeve, flange and oil cooler mounting face.
mx = P["motorX"]
mz = P["motorZ"]
mr = P["motorR"]
mhalf = P["motorL"] / 2
mend = -P["motorCoverY"] - P["motorCoverL"] / 2
motor_profile = [
    (23, -mhalf - 30), (39, -mhalf - 30),
    (40, -mhalf - 29), (40, -mhalf),
    (mr - 4, -mhalf), (mr, -mhalf + 4),
    (mr, mend), (mr - P["motorWall"], mend),
    (mr - P["motorWall"], -mhalf + 13),
    (23, -mhalf + 13)
]
motor_shell = spindle(motor_profile, (mx, 0, mz), neg(Y))
cover_r = P["motorCoverR"]
cover_end = -P["motorCoverY"] + P["motorCoverL"] / 2
motor_cover = spindle([
    (0, mend), (cover_r - 2, mend), (cover_r, mend + 2),
    (cover_r, cover_end - 2), (cover_r - 2, cover_end),
    (0, cover_end)
], (mx, 0, mz), neg(Y))
oil_inner_y = P["oilY"] + P["oilW"] / 2
cover_tools = [rounded(P["oilL"] + 0.4, 15, P["oilH"] + 0.4,
                       (mx, oil_inner_y - 7.5, mz), 4)]
for j in range(8):
    a = j * math.pi / 4
    cover_tools.append(cylinder(4.5, 46,
                       (mx + 143 * math.cos(a), -cover_end - 1,
                        mz + 143 * math.sin(a)), Y))
motor_cover = motor_cover.cut(compound(cover_tools))
motor = compound([motor_shell, motor_cover])

inv_z = mz + P["inverterOffsetZ"]
inv_top = inv_z + P["inverterH"] / 2
inverter = rounded(P["inverterL"], P["inverterW"], P["inverterH"],
                   (mx, 0, inv_z), 6, 0.8)
inv_void = rounded(268, 369, 60, (mx, 0, 605), 5)
motor_saddle = cylinder(mr, P["inverterW"] + 4,
                        (mx, -P["inverterW"] / 2 - 2, mz), Y)
inverter = inverter.cut(compound([inv_void, motor_saddle]))
inv_ports = {}
inv_tools = []
for s in (-1, 1):
    pos = (1288, s * P["inverterW"] / 2, 605)
    inv_ports[s] = pos
    inv_tools.append(socket(pos, (0, s, 0), CW, 22))
for sx in (-1, 1):
    for sy in (-1, 1):
        inv_tools.append(counterbore((mx + sx * 140, sy * 176, inv_top), 20))
for sy in (-1, 1):
    inv_tools.append(slot_tool(164, 10, 2.5,
                     (mx, sy * 117, inv_top - 2)))
inv_tools.append(rounded(106, 48, 0.6, (mx, 0, inv_top), 4))
inverter = inverter.cut(compound(inv_tools))

oy = P["oilY"]
oil = hollow_rect(P["oilL"], P["oilW"], P["oilH"],
                  (mx, oy, mz), 9, 5)
oil_in = (1288, oy, mz + P["oilH"] / 2)
oil_out = (mx + P["oilL"] / 2, oy, 400)
oil_tools = [socket(oil_in, Z, CW, 16),
             socket(oil_out, X, CW, 16)]
for i in range(5):
    oil_tools.append(
        cq.Workplane("XZ").slot2D(132, 7).extrude(2.5).val()
        .translate((mx, oy - P["oilW"] / 2 + 2, mz - 40 + i * 20))
    )
oil = oil.cut(compound(oil_tools))

# Integrated module: Two tiers of ports serve separate upstream and downstream valve chambers and a pump suction chamber.
mod_x = P["moduleX"]
mod_z = P["moduleZ"]
mod_l = P["moduleL"]
mod_w = P["moduleW"]
mod_h = P["moduleH"]
mod_left = mod_x - mod_l / 2
mod_right = mod_x + mod_l / 2
mod_top = mod_z + mod_h / 2
mod_bottom = mod_z - mod_h / 2
manifold = rounded(mod_l, mod_w, mod_h, (mod_x, 0, mod_z), 6, 0.8)
gh = P["moduleGalleryH"]
galleries = [
    rounded(134, 68, gh, (752, -58, mod_z), 6),
    rounded(82, 68, gh, (892, -58, mod_z), 6),
    rounded(82, 68, gh, (892, 58, mod_z), 6),
    rounded(174, 72, gh, (846, -237, mod_z), 6),
    rounded(56, 58, gh, (713, 60, mod_z), 6)
]
drive_gallery = [
    (774, 24), (826, 24), (826, 276), (750, 276),
    (750, 326), (698, 326), (698, 226), (774, 226)
]
galleries.append(
    cq.Workplane("XY").polyline(drive_gallery).close().extrude(gh)
    .edges("|Z").fillet(5).val().translate((0, 0, mod_z - gh / 2))
)
manifold = manifold.cut(compound(galleries))
module_ports = {
    "batteryReturn": (mod_left, -60, mod_z),
    "batteryExchange": (mod_right, -60, mod_z),
    "chillerReturn": (mod_right, -237, mod_z),
    "driveReturn": (mod_right, 60, mod_z),
    "heaterFeed": (mod_left, 60, mod_z),
    "heaterReturn": (724, mod_w / 2, mod_z)
}
mod_tools = [
    socket(module_ports["batteryReturn"], neg(X), CW, 18),
    socket(module_ports["batteryExchange"], X, CW, 18),
    socket(module_ports["chillerReturn"], X, CW, 18),
    socket(module_ports["driveReturn"], X, CW, 18),
    socket(module_ports["heaterFeed"], neg(X), CW, 18),
    socket(module_ports["heaterReturn"], Y, CW, 18)
]
for x in (800, 870):
    for y in (-50, 50):
        mod_tools.append(cylinder(P["moduleBore"] / 2, 24,
                         (x, y, mod_top - 23)))
for s in (-1, 1):
    mod_tools.append(cylinder(20, 24,
                     (P["pumpX"], s * P["pumpY"], mod_top - 23)))
for x, y in mount_xy:
    mod_tools.append(counterbore((x, y, mod_top), mod_h))
manifold = manifold.cut(compound(mod_tools))

# The posts and counterbored screws use the top surface of the battery stiffening ribs as the datum plane.
rib_top = rib_z + P["ribH"] / 2
stand_h = mod_bottom - rib_top
spacer = ring(10, 3.3, stand_h, (0, 0, rib_top))
screw = turned([(0, 295), (2.5, 295), (3, 295.5),
                (3, mod_top - P["mountDepth"]),
                (5, mod_top - P["mountDepth"]),
                (5, mod_top - 1), (4.5, mod_top - 0.5),
                (0, mod_top - 0.5)])
hex_key = (cq.Workplane("XY").polygon(6, 5.8).extrude(3.4)
           .val().translate((0, 0, mod_top - 3.5)))
screw = screw.cut(hex_key)
mounts = []
for x, y in mount_xy:
    mounts.append(spacer.translate((x, y, 0)))
    mounts.append(screw.translate((x, y, 0)))
mount_group = compound(mounts)

# Dual electric pumps: Each has a bottom suction port, volute cavity, side outlet fitting and motor cover.
pump_z = P["pumpZ"]
pump_r = P["pumpR"]
pump_fr = P["pumpFlangeR"]
pump_fl = P["pumpFlangeOffset"] - P["pumpFlangeH"] / 2
pump_fu = P["pumpFlangeOffset"] + P["pumpFlangeH"] / 2
pump_bottom = -P["pumpH"] / 2
pump_top = P["pumpH"] / 2
pump_profile = [
    (20, mod_top - pump_z), (53, mod_top - pump_z),
    (54, mod_top - pump_z + 1), (54, pump_bottom),
    (pump_r - 1, pump_bottom), (pump_r, pump_bottom + 1),
    (pump_r, pump_fl), (pump_fr - 1, pump_fl),
    (pump_fr, pump_fl + 1), (pump_fr, pump_fu - 1),
    (pump_fr - 1, pump_fu), (pump_r, pump_fu),
    (pump_r, -4), (pump_r - 1, -3), (0, -3),
    (0, -22), (67, -22), (67, -49), (20, -49)
]
pump_body = turned(pump_profile)
pump_body = pump_body.cut(socket((0, pump_fr, -36), Y, CW, 22))
pump_cap = turned([
    (0, -3), (pump_r, -3), (pump_r, 38),
    (pump_r - 2, 40), (pump_r - 5, 40),
    (pump_r - 5, pump_top - 3),
    (pump_r - 8, pump_top), (45, pump_top),
    (45, pump_top - 2), (0, pump_top - 2)
])
pump_units = {}
pump_out = {}
for s in (-1, 1):
    pp = (P["pumpX"], s * P["pumpY"], pump_z)
    b = pump_body if s == 1 else pump_body.rotate(O, Z, 180)
    pump_units[s] = compound([b.translate(pp), pump_cap.translate(pp)])
    pump_out[s] = (P["pumpX"], s * (P["pumpY"] + pump_fr), pump_z - 36)

# The nine-way valve has two sets of bottom valve chambers and nine removable service fittings.
vx = P["valveX"]
vz = P["valveZ"]
vr = P["valveR"]
valve_floor = vz - P["valveH"] / 2
valve_body = spindle([
    (0, mod_top), (94, mod_top), (94, valve_floor),
    (vr - 1, valve_floor), (vr, valve_floor + 1),
    (vr, 486), (120, 486), (120, 499),
    (119, 500), (88, 500), (88, 525.5), (0, 525.5)
], (vx, 0, 0))
valve_tools = []
for s in (-1, 1):
    valve_tools.append(rounded(106, 56, 101, (vx, s * 46, 430), 6))
port_locations = []
for i in range(int(P["valvePorts"])):
    a = 2 * math.pi * i / P["valvePorts"]
    xx = vx + P["valvePortPitch"] * math.sin(a)
    yy = -P["valvePortPitch"] * math.cos(a)
    port_locations.append((xx, yy))
    valve_tools.append(spindle([(0, 489), (7, 489), (7, 496),
                                (10.1, 496), (10.1, 501), (0, 501)],
                               (xx, yy, 0)))
valve_body = valve_body.cut(compound(valve_tools))
vc_top = vz + P["valveCapOffset"] + P["valveCapH"] / 2
vcr = P["valveCapR"]
valve_cap = spindle([
    (0, 525.5), (vcr - 1, 525.5), (vcr, 526.5),
    (vcr, vc_top - 4), (vcr - 4, vc_top),
    (58, vc_top), (58, vc_top - 2), (0, vc_top - 2)
], (vx, 0, 0))
valve_group = compound([valve_body, valve_cap])
plug_height = P["valvePortH"]
plug_r = P["valvePortR"]
plug = turned([
    (7, -4), (10, -4), (10, 0), (plug_r - 1, 0),
    (plug_r, 1), (plug_r, 12), (12, 12),
    (12, plug_height - 5), (plug_r, plug_height - 5),
    (plug_r, plug_height - 1), (plug_r - 1, plug_height),
    (0, plug_height), (0, plug_height - 7), (7, plug_height - 7)
])
valve_plugs = compound([plug.translate((x, y, 500)) for x, y in port_locations])

# Plate cooler: The assembly has alternating plate cavities, four through headers and interlayer gaskets.
cx = P["chillerX"]
cy = P["chillerY"]
ct = P["chillerT"]
cn = int(P["chillerCount"])
cpitch = P["chillerPitch"]
cz0 = P["chillerZ"] + P["chillerOffset"]
cbot = cz0 - ct / 2
ctop = cz0 + (cn - 1) * cpitch + ct / 2
cpx = P["chillerPortX"]
cpy = P["chillerPortY"]
plate_blank = rounded(P["chillerL"], P["chillerW"], ct, O, 5, 0.5)
cool_plate = plate_blank.cut(rounded(120, 136, 6, (-20, 0, 0), 6))
ref_plate = cool_plate.rotate(O, Z, 180)
plate_templates = {}
for variant in ("bottom", "cool", "ref", "top"):
    b = cool_plate if variant in ("bottom", "cool") else ref_plate
    cutters = []
    for sx in (-1, 1):
        for sy in (-1, 1):
            px, py = sx * cpx, sy * cpy
            rad = CI if sx < 0 else RI
            if variant == "bottom" and sx < 0:
                cutters.append(socket((px, py, -ct / 2), neg(Z), CW, ct + 1))
            elif variant == "top" and sx > 0:
                cutters.append(socket((px, py, ct / 2), Z, RF, ct + 1))
            elif variant == "bottom" and sx > 0:
                cutters.append(cylinder(rad, ct - 3, (px, py, -ct / 2 + 4)))
            elif variant == "top" and sx < 0:
                cutters.append(cylinder(rad, ct - 3, (px, py, -ct / 2 - 1)))
            else:
                cutters.append(cylinder(rad, ct + 2, (px, py, -ct / 2 - 1)))
    plate_templates[variant] = b.cut(compound(cutters))
chiller_plates = []
chiller_seals = []
seal_gap = cpitch - ct
seal_templates = {
    -1: ring(13, CI, seal_gap, O),
    1: ring(10, RI, seal_gap, O)
}
for i in range(cn):
    variant = "cool" if i % 2 == 0 else "ref"
    if i == 0:
        variant = "bottom"
    if i == cn - 1:
        variant = "top"
    zc = cz0 + i * cpitch
    chiller_plates.append(plate_templates[variant].translate((cx, cy, zc)))
    if i < cn - 1:
        for sx in (-1, 1):
            for sy in (-1, 1):
                chiller_seals.append(seal_templates[sx].translate(
                    (cx + sx * cpx, cy + sy * cpy, zc + ct / 2)))
chiller = compound(chiller_plates)
chiller_gaskets = compound(chiller_seals)
ch_cool_in = (cx - cpx, cy - cpy, cbot)
ch_cool_out = (cx - cpx, cy + cpy, cbot)
ch_ref_in = (cx + cpx, cy - cpy, ctop)
ch_ref_out = (cx + cpx, cy + cpy, ctop)

# Dual front heat exchangers: Each has twenty hollow flat tubes and independently slotted left and right header tanks.
front_z = P["frontZ"]
header_y = P["coreWidth"] / 2 - P["headerWidth"] / 2
tube_end = P["coreWidth"] / 2 - P["headerWidth"]
header_t = P["coreThickness"]
header_h = P["coreHeight"]
header_body = rounded(header_t, P["headerWidth"], header_h,
                      (0, header_y, 0), 5, 0.7)
header_cavity = rounded(header_t - 8, P["headerWidth"] - 16,
                        header_h - 12, (0, header_y, 0), 3)
header_body = header_body.cut(header_cavity)
flat_tube = (cq.Workplane("XZ", origin=(0, tube_end, 0))
             .slot2D(P["flatWidth"], P["flatHeight"])
             .slot2D(P["flatBoreW"], P["flatBoreH"])
             .extrude(2 * tube_end).val())
slot_header = (cq.Workplane("XZ", origin=(0, tube_end + 11, 0))
               .slot2D(P["flatBoreW"], P["flatBoreH"])
               .extrude(13).val())
flat_zs = [P["flatOffset"] + i * P["flatPitch"]
           for i in range(int(P["flatCount"]))]
header_slots = [slot_header.translate((0, 0, h)) for h in flat_zs]
rx = P["radiatorX"]
fx = P["condenserX"]
rad_in = (rx - header_t / 2, header_y, 411)
rad_out = (rx - header_t / 2, -header_y, 837)
cond_in = (fx, -P["coreWidth"] / 2, 700)
cond_out = (fx, P["coreWidth"] / 2, 810)

def make_front_core(center_x, coolant):
    pieces = [flat_tube.translate((center_x, 0, front_z + h)) for h in flat_zs]
    for s in (-1, 1):
        if coolant:
            pos = (0, header_y, (411 if s == 1 else 837) - front_z)
            local_port = (-header_t / 2, pos[1], pos[2])
            tool = socket(local_port, neg(X), CW, 13)
        else:
            zz = (810 if s == 1 else 700) - front_z
            tool = socket((0, P["coreWidth"] / 2, zz), Y, RF, 15)
        b = header_body.cut(compound(header_slots + [tool]))
        if s < 0:
            b = b.rotate(O, X, 180)
            if coolant:
                b = header_body.cut(compound(header_slots + [
                    socket((-header_t / 2, header_y, front_z - 837),
                           neg(X), CW, 13)
                ])).rotate(O, X, 180)
            else:
                b = header_body.cut(compound(header_slots + [
                    socket((0, P["coreWidth"] / 2, front_z - 700),
                           Y, RF, 15)
                ])).rotate(O, X, 180)
        pieces.append(b.translate((center_x, 0, front_z)))
    return compound(pieces)

condenser = make_front_core(fx, False)
radiator = make_front_core(rx, True)

# Dual fans: Each has an annular shroud, hub, ten curved-edge blades and four spokes.
fan_r = P["fanR"]
fan_half = P["fanThickness"] / 2
fan_ring = spindle([
    (196, -fan_half), (fan_r - 2, -fan_half),
    (fan_r, -fan_half + 2), (fan_r, fan_half - 2),
    (fan_r - 2, fan_half), (196, fan_half)
], (P["fanOffsetX"], 0, 0), X)
hub_r = P["fanHubR"]
fan_hub = spindle([
    (0, -20), (hub_r - 2, -20), (hub_r, -18),
    (hub_r, 21.5), (32, 21.5), (32, 40),
    (30, 42), (0, 42)
], (P["fanHubX"], 0, 0), X)
blade_half = P["fanBladeWidth"] / 2
blade_radius = P["fanBladeLength"] / 2
blade = (cq.Workplane("YZ", origin=(P["fanBladeX"] - P["fanBladeT"] / 2, 0, 0))
         .polyline([(-12, 41), (13, 41), (blade_half, 135),
                    (17, blade_radius - 2), (-20, blade_radius),
                    (-blade_half, 145)])
         .close().extrude(P["fanBladeT"]).edges("|X").fillet(3).val())
blade = blade.cut(cylinder(hub_r, 28, (-102, 0, 0), X))
spoke = (cq.Workplane("XZ").polyline([(32, -4), (196, -4),
          (196, 4), (32, 4)]).close()
         .revolve(5, (0, 0), (0, 1)).val())
spoke = orient(spoke, X).translate((P["fanOffsetX"], 0, 0))
bracket_len = -P["flatWidth"] / 2 - (P["fanOffsetX"] + fan_half)
bracket_x = P["fanOffsetX"] + fan_half + bracket_len / 2
bracket = rounded(bracket_len, 10, 36, (bracket_x, 202, 0), 2)
bracket = bracket.cut(cylinder(3.3, bracket_len + 2,
                       (bracket_x - bracket_len / 2 - 1, 202, 0), X))
fan_pieces = [fan_ring, fan_hub]
for i in range(int(P["fanBladeCount"])):
    fan_pieces.append(blade.rotate(O, X, 360 * i / P["fanBladeCount"]))
for i in range(4):
    fan_pieces.append(spoke.rotate(O, X, 45 + 90 * i))
fan_pieces.extend([bracket, bracket.rotate(O, X, 180)])
fan_template = compound(fan_pieces)
fan_left = fan_template.translate((rx, -P["fanY"], front_z))
fan_right = fan_template.translate((rx, P["fanY"], front_z))

# The electric compressor has a two-step outer diameter and fully modeled sockets at the top suction and discharge ports.
comp_x = P["compressorX"]
comp_y = P["compressorY"]
comp_z = P["compressorZ"]
cr = P["compressorR"]
cl = P["compressorL"] / 2
band_start = -P["compressorBandY"] - P["compressorBandL"] / 2
band_end = band_start + P["compressorBandL"]
br = P["compressorBandR"]
compressor = spindle([
    (0, -cl), (cr - 3, -cl), (cr, -cl + 3),
    (cr, band_start), (br - 1, band_start),
    (br, band_start + 1), (br, band_end - 1),
    (br - 1, band_end), (cr, band_end),
    (cr, cl - 2), (cr - 2, cl), (0, cl),
    (0, cl - 13), (cr - 12, cl - 13),
    (cr - 12, -cl + 13), (0, -cl + 13)
], (comp_x, comp_y, comp_z), neg(Y))
comp_suction = (comp_x, -390, comp_z + cr)
comp_discharge = (comp_x, -475, comp_z + cr)
compressor = compressor.cut(compound([
    socket(comp_suction, Z, RF, 22),
    socket(comp_discharge, Z, RF, 22)
]))

# Electronic expansion valve: The valve body has a dual-diameter throttling orifice and pipe sockets at both ends.
er = P["exvR"]
eh = P["exvH"] / 2
exv_body = turned([
    (0, -eh), (er - 2, -eh), (er, -eh + 2),
    (er, 23), (er - 2, 25), (26, 25),
    (26, 27), (0, 27)
])
exv_passage = spindle([
    (0, -er - 2), (6.5, -er - 2), (6.5, -er),
    (6.08, -er + 0.6), (6.08, -er + INS + 0.1),
    (RI, -er + INS + 0.1), (RI, -4),
    (1.5, -2), (1.5, 2), (RI, 4),
    (RI, er - INS - 0.1), (6.08, er - INS - 0.1),
    (6.08, er - 0.6), (6.5, er), (6.5, er + 2), (0, er + 2)
], O, X)
exv_body = exv_body.cut(exv_passage)
ecap_top = P["exvCapOffset"] + P["exvCapH"] / 2
ecr = P["exvCapR"]
exv_cap = turned([
    (0, 27), (ecr - 2, 27), (ecr, 29),
    (ecr, ecap_top - 4), (ecr - 4, ecap_top),
    (28, ecap_top), (28, ecap_top - 2), (0, ecap_top - 2)
])
exv_main_pos = (P["exvX"], P["exvMainY"], P["exvMainZ"])
exv_bat_pos = (P["exvX"], P["exvBatteryY"], P["exvBatteryZ"])
exv_main = exv_body.translate(exv_main_pos)
exv_bat = exv_body.translate(exv_bat_pos)
exv_caps = compound([exv_cap.translate(exv_main_pos), exv_cap.translate(exv_bat_pos)])

# The cabin assembly includes the air duct housing, evaporator and heater core.
hx = P["hvacX"]
hz = P["hvacZ"]
core_z = hz + P["cabinCoreOffsetZ"]
core_bottom = core_z - P["cabinCoreH"] / 2
hvac_bottom = hz - P["hvacH"] / 2
case_h = core_bottom - hvac_bottom
hvac_case = rounded(P["hvacL"], P["hvacW"], case_h,
                    (hx, 0, hvac_bottom + case_h / 2), 6, 0.7)
air_void = rounded(P["hvacL"] - 36, P["hvacW"] - 36,
                   case_h - 10, (hx, 0, hvac_bottom + case_h / 2 + 6), 5)
hvac_case = hvac_case.cut(air_void)
air_slots = []
for i in range(5):
    air_slots.append(
        cq.Workplane("YZ", origin=(hx - P["hvacL"] / 2 - 1, 0, 0))
        .slot2D(412, 13).extrude(P["hvacL"] + 2).val()
        .translate((0, 0, 719 + i * 30))
    )
hvac_case = hvac_case.cut(compound(air_slots))
cabin_core = hollow_rect(P["cabinCoreL"], P["cabinCoreW"],
                         P["cabinCoreH"], O, 4, 4)
half_core_y = P["cabinCoreW"] / 2
core_tools = []
for s in (-1, 1):
    core_tools.append(cylinder(RI, 12, (0, s * (half_core_y + 1), 0),
                               (0, -s, 0)))
for dx in (-36, -12, 12, 36):
    core_tools.append(slot_tool(426, 6, 1.4,
                      (dx, 0, P["cabinCoreH"] / 2 - 1), 90))
cabin_core = cabin_core.cut(compound(core_tools))
evaporator = cabin_core.translate((hx - P["cabinCoreOffsetX"], 0, core_z))
heater_core = cabin_core.translate((hx + P["cabinCoreOffsetX"], 0, core_z))
tank_center_y = half_core_y + 16
cabin_tank = hollow_rect(190, 32, 20, (hx, tank_center_y, core_z), 4, 4)
tank_tools = [socket((hx, half_core_y + 32, core_z), Y, RF, 12)]
for dx in (-P["cabinCoreOffsetX"], P["cabinCoreOffsetX"]):
    tank_tools.append(cylinder(RI, 10,
                      (hx + dx, half_core_y - 1, core_z), Y))
cabin_tank = cabin_tank.cut(compound(tank_tools))
cabin_headers = compound([
    cabin_tank,
    cabin_tank.rotate((hx, 0, 0), (hx, 0, 1), 180)
])
cabin_in = (hx, half_core_y + 32, core_z)
cabin_out = (hx, -half_core_y - 32, core_z)

# Auxiliary electric heater: The unit has an internal heat exchange chamber and bottom inlet and outlet ports.
px = P["ptcX"]
py = P["ptcY"]
ptz = P["ptcZ"]
ptc_bottom = ptz - P["ptcH"] / 2
ptc_top = ptz + P["ptcH"] / 2
ptc = hollow_rect(P["ptcL"], P["ptcW"], P["ptcH"], (px, py, ptz), 8, 5)
ptc_in = (620, py, ptc_bottom)
ptc_out = (724, py, ptc_bottom)
ptc_tools = [socket(ptc_in, neg(Z), CW, 15),
             socket(ptc_out, neg(Z), CW, 15),
             rounded(94, 40, 0.6, (px, py, ptc_top), 3)]
for s in (-1, 1):
    ptc_tools.append(slot_tool(126, 8, 2,
                     (px, py + s * 53, ptc_top - 1.5)))
ptc = ptc.cut(compound(ptc_tools))

# The refrigerant distribution and suction return tees have sockets at both ends and three internally connected branches.
tee_half = 16
split_center = (P["junctionX"], P["junctionY"], P["junctionZ"])
merge_center = (ch_ref_out[0], ch_ref_out[1], core_z)

def make_tee(center, axes):
    block = rounded(2 * tee_half, 2 * tee_half, 2 * tee_half,
                    center, 3, 0.5)
    void = rounded(16, 16, 16, center, 3)
    block = block.cut(void)
    tools = []
    for direction in axes:
        face_pos = add(center, mul(direction, tee_half))
        tools.append(socket(face_pos, direction, RF, 10))
    return block.cut(compound(tools))

split_tee = make_tee(split_center, [Y, neg(Y), neg(X)])
merge_tee = make_tee(merge_center, [X, neg(X), neg(Z)])

# Pipe generator: Straight pipes are extruded from concentric circles, and bends are formed by revolving annular sections about the bend center.
# Segments join at tangent end faces without polygonal arc approximation or segment-by-segment Boolean unions.
pipe_cache = {}
bend_cache = {}
collar_cache = {}
fittings = []
route_lengths = {"battery": 0.0, "drive": 0.0, "ref": 0.0}
route_bends = {"battery": 0, "drive": 0, "ref": 0}

def pipe_straight(p1, p2, d):
    direction = sub(p2, p1)
    l = length(direction)
    ri = CI if d == CW else RI
    key = (d, round(l, 8))
    if key not in pipe_cache:
        pipe_cache[key] = ring(d / 2, ri, l, O)
    return orient(pipe_cache[key], direction).translate(p1)

def pipe_bend(start, u, v, r, theta, d):
    normal = unit(cross(u, v))
    radial = unit(cross(u, normal))
    center = sub(start, mul(radial, r))
    ri = CI if d == CW else RI
    key = (d, round(r, 8), round(theta, 10))
    if key not in bend_cache:
        bend_cache[key] = (
            cq.Workplane("XZ", origin=(r, 0, 0))
            .circle(d / 2).circle(ri)
            .revolve(math.degrees(theta), (-r, 0), (-r, 1)).val()
        )
    b = bend_cache[key]
    az = math.atan2(normal[1], normal[0])
    inc = math.acos(max(-1.0, min(1.0, normal[2])))
    basis_x = (math.cos(az) * math.cos(inc),
               math.sin(az) * math.cos(inc), -math.sin(inc))
    basis_y = (-math.sin(az), math.cos(az), 0)
    roll = math.atan2(dot(radial, basis_y), dot(radial, basis_x))
    if abs(roll) > 1e-10:
        b = b.rotate(O, Z, math.degrees(roll))
    if abs(inc) > 1e-10:
        b = b.rotate(O, Y, math.degrees(inc))
    if abs(az) > 1e-10:
        b = b.rotate(O, Z, math.degrees(az))
    return b.translate(center)

def connector_collar(pos, axis, d):
    if d not in collar_cache:
        rr = d / 2
        h = P["collarLength"]
        collar_cache[d] = turned([
            (rr, 0), (rr + 2.4, 0), (rr + 3, 0.6),
            (rr + 3, 1.8), (rr + 2, 1.8),
            (rr + 2, h - 0.6), (rr + 1.4, h), (rr, h)
        ])
    return orient(collar_cache[d], axis).translate(pos)

def route(points, d, group):
    pts = []
    for p in points:
        p = tuple(float(t) for t in p)
        if not pts or length(sub(p, pts[-1])) > 1e-7:
            pts.append(p)
    reduced = [pts[0]]
    for i in range(1, len(pts) - 1):
        a = unit(sub(pts[i], reduced[-1]))
        b = unit(sub(pts[i + 1], pts[i]))
        if dot(a, b) < 0.999999999:
            reduced.append(pts[i])
    reduced.append(pts[-1])
    pts = reduced
    n = len(pts)
    dirs = [unit(sub(pts[i + 1], pts[i])) for i in range(n - 1)]
    seg_lengths = [length(sub(pts[i + 1], pts[i])) for i in range(n - 1)]
    nominal = P["coolantBend"] if d == CW else P["refrigerantBend"]
    start_pt = sub(pts[0], mul(dirs[0], INS))
    end_pt = add(pts[-1], mul(dirs[-1], INS))
    fittings.append(connector_collar(pts[0], dirs[0], d))
    fittings.append(connector_collar(pts[-1], neg(dirs[-1]), d))
    pieces = []
    current = start_pt
    centerline = 0.0
    for i in range(1, n - 1):
        u = dirs[i - 1]
        v = dirs[i]
        theta = math.acos(max(-1.0, min(1.0, dot(u, v))))
        t = math.tan(theta / 2)
        max_a = seg_lengths[i - 1] * 0.46 if i > 1 else seg_lengths[i - 1] - 6
        max_b = seg_lengths[i] * 0.46 if i < n - 2 else seg_lengths[i] - 6
        rad = min(nominal, max_a / t, max_b / t)
        assert rad > d / 2 + 0.1
        tangent = rad * t
        q0 = sub(pts[i], mul(u, tangent))
        q1 = add(pts[i], mul(v, tangent))
        straight_len = length(sub(q0, current))
        if straight_len > 1e-6:
            pieces.append(pipe_straight(current, q0, d))
            centerline += straight_len
        pieces.append(pipe_bend(q0, u, v, rad, theta, d))
        centerline += rad * theta
        route_bends[group] += 1
        current = q1
    if length(sub(end_pt, current)) > 1e-6:
        pieces.append(pipe_straight(current, end_pt, d))
        centerline += length(sub(end_pt, current))
    route_lengths[group] += centerline
    return pieces

# Battery coolant loop: Longitudinal pipes on both sides connect to the fully modeled serpentine cavity in the cold plate.
battery_pipes = []
sy = P["sideY"]
sz = P["sideZ"]
sx = P["sideFrontX"]
rear_x = P["sideRearX"]
battery_pipes.extend(route([
    pump_out[-1], (800, -sy, 420), (800, -sy, sz),
    (sx, -sy, sz), (-940, -sy, sz),
    (-1020, -sy, pz), (rear_x, -sy, pz),
    battery_ports[-1]
], CW, "battery"))
battery_pipes.extend(route([
    battery_ports[1], (rear_x, sy, pz),
    (-1020, sy, pz), (-940, sy, sz),
    (sx, sy, sz), (sx, sy, mod_z),
    (sx, -60, mod_z), module_ports["batteryReturn"]
], CW, "battery"))
battery_pipes.extend(route([
    module_ports["batteryExchange"], (1130, -60, mod_z),
    (1130, ch_cool_in[1], mod_z),
    (ch_cool_in[0], ch_cool_in[1], mod_z), ch_cool_in
], CW, "battery"))
battery_pipes.extend(route([
    ch_cool_out, (ch_cool_out[0], ch_cool_out[1], mod_z),
    (ch_cool_out[0], -237, mod_z), module_ports["chillerReturn"]
], CW, "battery"))
battery_pipes.extend(route([
    module_ports["heaterFeed"], (620, 60, mod_z),
    (620, py, mod_z), ptc_in
], CW, "battery"))
battery_pipes.extend(route([
    ptc_out, (724, py, mod_z), module_ports["heaterReturn"]
], CW, "battery"))
battery_lines = compound(battery_pipes)

# Electric drive loop: The loop includes the electric drive pump, inverter, oil cooler and front low-temperature radiator.
drive_pipes = []
drive_pipes.extend(route([
    pump_out[1], (800, 490, 420), (1288, 490, 420),
    (1288, 490, 605), inv_ports[1]
], CW, "drive"))
drive_pipes.extend(route([
    inv_ports[-1], (1288, oy, 605), oil_in
], CW, "drive"))
drive_pipes.extend(route([
    oil_out, (P["driveViaX"], oy, P["driveViaZ"]),
    (P["driveViaX"], P["driveViaY"], P["driveViaZ"]),
    (1790, P["driveViaY"], P["driveViaZ"]),
    (1790, header_y, 411), rad_in
], CW, "drive"))
drive_pipes.extend(route([
    rad_out, (P["returnViaX"], -header_y, rad_out[2]),
    (P["returnViaX"], -header_y, P["returnViaZ"]),
    (P["returnViaX"], P["returnViaY"], P["returnViaZ"]),
    (P["returnViaX"], -365, P["returnViaZ"]),
    (P["returnViaX"], -365, 210), (1100, -365, 210),
    (1100, 60, 210), (1100, 60, mod_z), module_ports["driveReturn"]
], CW, "drive"))
drive_lines = compound(drive_pipes)

# Refrigerant loop: The loop includes the condenser, distribution tee, dual expansion valve branches and compressor suction return.
ref_pipes = []
ref_pipes.extend(route([
    comp_discharge, (comp_x, -475, 700),
    (comp_x, -668, 700), (fx, -668, 700), cond_in
], RF, "ref"))
ref_pipes.extend(route([
    cond_out, (fx, 668, 810), (P["junctionX"], 668, 810),
    add(split_center, mul(Y, tee_half))
], RF, "ref"))
ref_pipes.extend(route([
    sub(split_center, mul(X, tee_half)),
    (1350, 0, 810), (1350, P["exvMainY"], P["exvMainZ"]),
    add(exv_main_pos, mul(X, er))
], RF, "ref"))
ref_pipes.extend(route([
    sub(exv_main_pos, mul(X, er)),
    (hx, P["exvMainY"], P["exvMainZ"]),
    (hx, P["exvMainY"], core_z), cabin_in
], RF, "ref"))
ref_pipes.extend(route([
    cabin_out, (hx, merge_center[1], core_z),
    sub(merge_center, mul(X, tee_half))
], RF, "ref"))
ref_pipes.extend(route([
    sub(split_center, mul(Y, tee_half)),
    (P["junctionX"], P["exvBatteryY"], P["junctionZ"]),
    (1380, P["exvBatteryY"], P["junctionZ"]),
    (1380, P["exvBatteryY"], P["exvBatteryZ"]),
    add(exv_bat_pos, mul(X, er))
], RF, "ref"))
ref_pipes.extend(route([
    sub(exv_bat_pos, mul(X, er)),
    (ch_ref_in[0], P["exvBatteryY"], P["exvBatteryZ"]),
    (ch_ref_in[0], ch_ref_in[1], P["exvBatteryZ"]), ch_ref_in
], RF, "ref"))
ref_pipes.extend(route([
    ch_ref_out, sub(merge_center, mul(Z, tee_half))
], RF, "ref"))
ref_pipes.extend(route([
    add(merge_center, mul(X, tee_half)),
    (1330, merge_center[1], core_z),
    (1460, comp_suction[1], core_z),
    (comp_x, comp_suction[1], core_z), comp_suction
], RF, "ref"))
ref_lines = compound(ref_pipes + [split_tee, merge_tee])
connector_group = compound(fittings)

# Thermal balance is calculated separately for four operating modes; the solids represent shared hardware, and the assembly coordinates remain unchanged across modes.
# A positive coolant temperature difference indicates heat absorption by the fluid, and a negative value indicates heat release from the fluid to the battery.
# Refrigerant volumetric flow is expressed as a liquid equivalent and does not represent compressor suction volumetric flow.
MODE_NAMES = ["Summer Cooling", "Winter Heat Pump", "Fast-Charge Intensive Cooling", "Battery Preheating"]
MODE_PATHS = [
    "The two pumps run in parallel; the battery plate cooler and cabin branches are open",
    "The two pumps run in series; electric drive waste heat recovery takes priority, with supplemental heat from ambient air",
    "The two pumps run in parallel; the cabin branch is closed, and the battery plate cooler provides intensive cooling",
    "The two pumps run in series; electric drive waste heat and auxiliary electric heating supply heat, and the compressor is off"
]
STAGES = {
    "Heat Collection": "Battery, Drive and Cabin Cores",
    "Flow Control": "Coolant Valve, Dual Pumps and EEV",
    "Heat Exchange": "Plate Cooler, Front HXs, Cores",
    "Circulation": "Coolant and Vapor Return"
}

def thermal_state(i):
    prefix = "m" + str(i)
    battery_heat = P[prefix + "Battery"]
    shaft = P[prefix + "Shaft"]
    cabin_load = P[prefix + "Cabin"]
    warm = P[prefix + "Warm"]
    series = i in (1, 3)
    heating = i == 1
    drive_heat = shaft * (1 - P["eta"])
    fb = P["flowDrive"] if series else P["flowBattery"]
    fd = P["flowDrive"]
    net_flow = fd if series else fb + fd
    pump_b = P["dpBattery"] * fb / 60
    pump_d = P["dpDrive"] * fd / 60
    qb = -warm if warm > 0 else battery_heat
    dt_b = 6e7 * qb / (P["rho"] * P["cp"] * fb)
    dt_d = 6e7 * drive_heat / (P["rho"] * P["cp"] * fd)
    service = cabin_load if series else cabin_load + battery_heat
    high = P["heat"] if heating else P["cond"]
    cop_ref = P["k"] * (high + 273.15) / (high - P["ev"])
    cop_air = P["k"] * (high + 273.15) / (high - P["air"])
    compressor_kw = 0.0
    evap_kw = 0.0
    available_waste = max(0.0, drive_heat - warm)
    recovered_kw = 0.0
    ambient_kw = 0.0
    cop_actual = 0.0
    if heating and service > 0:
        covered = min(service, available_waste / (1 - 1 / cop_ref))
        recovered_kw = covered * (1 - 1 / cop_ref)
        compressor_kw = covered / cop_ref + (service - covered) / cop_air
        evap_kw = service - compressor_kw
        ambient_kw = max(0.0, evap_kw - recovered_kw)
        cop_actual = service / compressor_kw
    elif service > 0:
        evap_kw = service
        compressor_kw = service / cop_ref
        cop_actual = cop_ref
    ref_mass = evap_kw / P["dh"]
    ref_liquid = 60 * ref_mass / P["rl"]
    branch_heat = recovered_kw if heating else (battery_heat if service else 0)
    branch_flow = 60 * branch_heat / (P["rl"] * P["dh"])
    ptc_kw = max(0.0, warm - drive_heat) if i == 3 else 0.0
    return {
        "mode": MODE_NAMES[i],
        "path": MODE_PATHS[i],
        "batteryLoadKW": round(abs(qb), 3),
        "driveLoadKW": round(drive_heat, 3),
        "cabinLoadKW": round(cabin_load, 3),
        "batteryFlowLmin": round(fb, 2),
        "driveFlowLmin": round(fd, 2),
        "totalCoolantFlowLmin": round(net_flow, 2),
        "batteryDeltaTK": round(dt_b, 3),
        "driveDeltaTK": round(dt_d, 3),
        "batteryPumpW": round(pump_b, 3),
        "drivePumpW": round(pump_d, 3),
        "pumpHydraulicW": round(pump_b + pump_d, 3),
        "refrigerantServiceKW": round(service, 3),
        "evaporatorKW": round(evap_kw, 3),
        "refrigerantMassGsec": round(1000 * ref_mass, 3),
        "refrigerantLiquidLmin": round(ref_liquid, 3),
        "batteryBranchLmin": round(branch_flow, 3),
        "cabinBranchLmin": round(max(0, ref_liquid - branch_flow), 3),
        "superheatK": round(P["sh"] if service else 0, 2),
        "compressorKW": round(compressor_kw, 3),
        "recoveredHeatKW": round(recovered_kw, 3),
        "ambientHeatKW": round(ambient_kw, 3),
        "ptcKW": round(ptc_kw, 3),
        "cop": round(cop_actual, 3),
        "copUpper": round(cop_ref if service else 0, 3),
        "copAmbient": round(cop_air if heating else 0, 3)
    }

THERMAL = [thermal_state(i) for i in range(4)]
ACTIVE_MODE = THERMAL[int(P["mode"])]

PARTS = {
    "01 Battery Pack": pack_group,
    "01 Bottom Cold Plate": plate,
    "02 Front Drive Motor": motor,
    "02 Inverter": inverter,
    "02 Oil Cooler": oil,
    "03 Integrated Piping Module": manifold,
    "03 Module Fasteners": mount_group,
    "04 Battery Electric Pump": pump_units[-1],
    "05 Drive Electric Pump": pump_units[1],
    "06 Nine-Way Coolant Valve": valve_group,
    "06 Nine-Way Valve Fittings": valve_plugs,
    "07 Plate Cooler": chiller,
    "07 Interplate Seals": chiller_gaskets,
    "08 Microchannel Condenser": condenser,
    "09 Low-Temperature Radiator": radiator,
    "09 Left Cooling Fan": fan_left,
    "09 Right Cooling Fan": fan_right,
    "10 Electric Compressor": compressor,
    "11 Main Expansion Valve": exv_main,
    "12 Battery Expansion Valve": exv_bat,
    "Dual Valve Actuator": exv_caps,
    "13 Cabin Air Duct": hvac_case,
    "13 Evaporator": evaporator,
    "13 Heater Core": heater_core,
    "13 Cabin Header": cabin_headers,
    "14 Electric Heater": ptc,
    "Battery Coolant Piping": battery_lines,
    "Electric Drive Coolant Piping": drive_lines,
    "Refrigerant Piping and Tees": ref_lines,
    "Pipe Socket Fittings": connector_group
}

MATERIALS = {
    "01 Battery Pack": "anodized",
    "01 Bottom Cold Plate": "aluminum",
    "02 Front Drive Motor": "aluminumCast",
    "02 Inverter": "aluminum",
    "02 Oil Cooler": "aluminum",
    "03 Integrated Piping Module": "anodized",
    "03 Module Fasteners": "steelDark",
    "04 Battery Electric Pump": "polymer",
    "05 Drive Electric Pump": "polymer",
    "06 Nine-Way Coolant Valve": "aluminumCast",
    "06 Nine-Way Valve Fittings": "brass",
    "07 Plate Cooler": "aluminum",
    "07 Interplate Seals": "rubber",
    "08 Microchannel Condenser": "aluminum",
    "09 Low-Temperature Radiator": "anodized",
    "09 Left Cooling Fan": "polymer",
    "09 Right Cooling Fan": "polymer",
    "10 Electric Compressor": "aluminumCast",
    "11 Main Expansion Valve": "brass",
    "12 Battery Expansion Valve": "brass",
    "Dual Valve Actuator": "polymer",
    "13 Cabin Air Duct": "polymer",
    "13 Evaporator": "aluminum",
    "13 Heater Core": "copper",
    "13 Cabin Header": "aluminum",
    "14 Electric Heater": "anodized",
    "Battery Coolant Piping": "rubber",
    "Electric Drive Coolant Piping": "polymer",
    "Refrigerant Piping and Tees": "aluminum",
    "Pipe Socket Fittings": "steel"
}

DENSITIES = {
    "03 Module Fasteners": P["steelDensity"],
    "04 Battery Electric Pump": P["polymerDensity"],
    "05 Drive Electric Pump": P["polymerDensity"],
    "06 Nine-Way Valve Fittings": P["brassDensity"],
    "07 Interplate Seals": P["sealDensity"],
    "09 Left Cooling Fan": P["polymerDensity"],
    "09 Right Cooling Fan": P["polymerDensity"],
    "11 Main Expansion Valve": P["brassDensity"],
    "12 Battery Expansion Valve": P["brassDensity"],
    "Dual Valve Actuator": P["polymerDensity"],
    "13 Cabin Air Duct": P["polymerDensity"],
    "13 Heater Core": P["copperDensity"],
    "Battery Coolant Piping": P["hoseDensity"],
    "Electric Drive Coolant Piping": P["hoseDensity"],
    "Pipe Socket Fittings": P["steelDensity"]
}

result = compound(PARTS.values())

METRICS = []
for i, state in enumerate(THERMAL):
    cop_note = ("COP approx. %.2f" % state["cop"]
                if state["cop"] else "Compressor off, electric heating %.2f kW" % state["ptcKW"])
    if i == 1:
        cop_note += ", waste heat limit %.2f" % state["copUpper"]
    note = (
        "Battery/drive load %.2f/%.2f kW, flow %.0f/%.0f L/min,"
        "Drive temperature difference %.2f K, dual-pump hydraulic power %.2f W;"
        "Refrigerant heat transfer %.2f kW, liquid equivalent %.2f L/min, %s"
        % (state["batteryLoadKW"], state["driveLoadKW"],
           state["batteryFlowLmin"], state["driveFlowLmin"],
           state["driveDeltaTK"], state["pumpHydraulicW"],
           state["refrigerantServiceKW"], state["refrigerantLiquidLmin"],
           cop_note)
    )
    METRICS.append({
        "label": MODE_NAMES[i] + "Battery Temperature Difference",
        "value": round(state["batteryDeltaTK"], 2),
        "unit": "K",
        "note": note
    })
METRICS.append({
    "label": "Total External Pipe Axis Length",
    "value": round(sum(route_lengths.values()) / 1000, 3),
    "unit": "m",
    "note": "The length includes socket sections and circular bends; it excludes internal equipment cavities. Mass covers only the modeled structure and excludes cells, fluids and unmodeled internal parts"
})
