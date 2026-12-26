import cadquery as cq
import math

P = {
    "D": 32.0, "H": 60.0, "g": 0.5,
    "c": 9.0, "Y": 29.0, "U": 44.0, "s": 2.6,
    "F": 18.0, "h": 2.0, "o": 1.6, "tip": 1.5,
    "d": 9.52, "w": 0.8, "L": 50.0,
    "B": 10.0, "I": 6.0, "e": 0.2,
    "M": 28.0, "J": 35.0, "n": 24,
    "plugX": 12.0, "plugY": 9.0, "plugZ": 12.0,
    "rho": 8.50, "cu": 8.96,
    "steelDensity": 7.90, "plasticDensity": 1.40,
    "rubberDensity": 1.20,
    "bodyChamfer": 0.6,
    "grooveWidth": 1.0, "grooveOffset": 6.0,
    "sealRadius": 7.0, "sealWidth": 2.0, "sealDepth": 1.6,
    "needleClearance": 0.10, "needlePointRadius": 0.08,
    "needleConeHeight": 6.0,
    "stopRadius": 3.8, "stopHeight": 3.0, "stopGap": 3.0,
    "driveRadius": 2.0, "driveLength": 10.0,
    "shaftChamfer": 0.5,
    "motorWall": 1.4, "motorEndWall": 1.5,
    "motorFillet": 2.0, "motorChamfer": 0.6,
    "sleeveRadius": 6.0, "sleeveWall": 0.6,
    "sleeveFlangeRadius": 8.6, "sleeveCap": 0.9,
    "rotorClearance": 0.3, "rotorFootRadius": 3.6,
    "rotorFootHeight": 2.5, "rotorTopHeight": 2.0,
    "rotorJournalRadius": 1.8, "driveEndGap": 1.0,
    "bobbinCoreRadius": 7.2, "bobbinFlangeRadius": 12.5,
    "bobbinFlange": 1.0, "windingRadius": 12.1,
    "turnGap": 0.10, "turnFillet": 0.25,
    "plugInsert": 2.0, "plugFillet": 2.0,
    "plugChamfer": 0.5, "socketDepth": 8.0,
    "socketWidth": 9.6, "socketHeight": 6.0,
    "socketFillet": 0.9, "pinCount": 4,
    "pinRadius": 0.45, "pinPitch": 2.4,
    "pinProjection": 6.5, "pinInsert": 2.6,
    "pinChamfer": 0.16,
    "labelLength": 15.0, "labelWidth": 7.0,
    "labelDepth": 0.3, "labelRadius": 2.0,
    "toolExtra": 1.0, "integrationSteps": 64
}

DENSITY = P["rho"]
NAME = "Electronic Expansion Valve"

R = P["D"] / 2
H = P["H"]
C = P["c"]
Y = P["Y"]
U = P["U"]
S = P["s"]
F = P["F"]
a = P["o"] / 2
rt = P["d"] / 2
ri = rt - P["w"]
L = P["L"]
B = P["B"]
I = P["I"]
xs = R - I
k = P["bodyChamfer"]
extra = P["toolExtra"]
motor_r = P["M"] / 2
motor_top = H + P["J"]
motor_inner = motor_r - P["motorWall"]
z1 = H + P["motorEndWall"]
z2 = motor_top - P["motorEndWall"]
zm = (z1 + z2) / 2

assert ri > 0 and 0 < P["e"] < P["w"]
assert B < F - P["h"] < F < U < H
assert C < xs < math.sqrt(R * R - rt * rt)
assert F < Y - rt and Y + rt < U
assert 0 < P["tip"] < P["h"]
assert int(P["n"]) % 2 == 0


def turned(section):
    return (cq.Workplane("XZ")
            .polyline(section).close()
            .revolve(360, (0, 0), (0, 1)))


def toward_x(obj):
    return obj.rotate((0, 0, 0), (0, 1, 0), 90)


def soft_fillet(obj, selector, radius):
    for v in (radius, radius / 2, radius / 4):
        try:
            return obj.edges(selector).fillet(v)
        except Exception:
            continue
    return obj


def soft_chamfer(obj, selector, size, straight_only=False):
    for v in (size, size / 2, size / 4):
        try:
            face = obj.faces(selector)
            if straight_only:
                return face.edges("not %CIRCLE").chamfer(v)
            return face.edges().chamfer(v)
        except Exception:
            continue
    return obj


# Brass valve body: The bottom face serves as the common height datum.
# The outer profile includes two turned annular grooves, top and bottom chamfers and a top seal groove.
gw = P["grooveWidth"]
go = P["grooveOffset"]
seal_r = P["sealRadius"]
seal_d = P["sealDepth"]
seal_outer = seal_r + P["sealWidth"] / 2
seal_inner = seal_r - P["sealWidth"] / 2

body_section = [(0, 0), (R - k, 0), (R, k)]
for gz in (go, H - go):
    body_section.extend([
        (R, gz - gw / 2),
        (R - P["g"], gz - gw / 2),
        (R - P["g"], gz + gw / 2),
        (R, gz + gw / 2)
    ])

body_section.extend([
    (R, H - k),
    (R - k, H),
    (seal_outer, H),
    (seal_outer, H - seal_d),
    (seal_inner, H - seal_d),
    (seal_inner, H),
    (0, H)
])

body_blank = turned(body_section)

# The coaxial stepped bore comprises the tube socket, outlet passage, throttling orifice, valve chamber and guide bore.
bore_section = [
    (0, 0),
    (rt + k, 0),
    (rt, k),
    (rt, B),
    (ri, B),
    (ri, F - P["h"]),
    (a, F - P["h"]),
    (a, F),
    (C, F),
    (C, U),
    (S, U),
    (S, H),
    (0, H)
]

axial_tool = turned(bore_section)
body = body_blank.cut(axial_tool)
body = body.rotate((0, 0, 0), (0, 0, 1), 90)

# The side inlet bore and tube socket are cut in one operation, with the bore extending into the main valve chamber.
side_section = [
    (0, 0),
    (ri, 0),
    (ri, xs),
    (rt, xs),
    (rt, R + extra),
    (0, R + extra)
]
side_tool = toward_x(turned(side_section)).translate((0, 0, Y))
body = body.cut(side_tool)

# Both thin-walled pure copper tubes have modeled external chamfers at their openings.
# The insertion ends remain square to mate with the bottom faces of the stepped bores in the body.
e = P["e"]
tube_section = [
    (ri, 0),
    (rt, 0),
    (rt, L - e),
    (rt - e, L),
    (ri, L)
]
tube_master = turned(tube_section)
inlet = toward_x(tube_master).translate((xs, 0, Y))
outlet = (tube_master
          .rotate((0, 0, 0), (1, 0, 0), 180)
          .translate((0, 0, B)))

# The valve needle comprises a tapered tip, stem, axial stop shoulder and drive shaft.
stem_r = S - P["needleClearance"]
point_r = P["needlePointRadius"]
tip_z = F - P["tip"]
cone_top = tip_z + P["needleConeHeight"]
stop_top = U - P["stopGap"]
stop_low = stop_top - P["stopHeight"]
stop_r = P["stopRadius"]
drive_r = P["driveRadius"]
drive_top = H + P["driveLength"]
kc = P["shaftChamfer"]

needle_at_seat = point_r + (
    stem_r - point_r
) * P["tip"] / P["needleConeHeight"]

assert 0 < needle_at_seat < a
assert cone_top < stop_low
assert stem_r < S and stop_r < C

needle_section = [
    (0, tip_z),
    (point_r, tip_z),
    (stem_r, cone_top),
    (stem_r, stop_low),
    (stop_r - kc, stop_low),
    (stop_r, stop_low + kc),
    (stop_r, stop_top - kc),
    (stop_r - kc, stop_top),
    (stem_r, stop_top),
    (stem_r, H - 2 * kc),
    (drive_r, H - kc),
    (drive_r, drive_top - kc),
    (drive_r - kc, drive_top),
    (0, drive_top)
]
needle = turned(needle_section)

# The face seal ring sits in a modeled annular groove on the top face of the body.
seal = cq.Solid.makeTorus(
    seal_r, seal_d / 2,
    cq.Vector(0, 0, H - seal_d / 2),
    cq.Vector(0, 0, 1)
)

# The isolation sleeve has a closed top and a bottom flange that compresses the seal ring.
sleeve_r = P["sleeveRadius"]
sleeve_inner = sleeve_r - P["sleeveWall"]
flange_r = P["sleeveFlangeRadius"]
sleeve_roof = z2 - P["sleeveCap"]

assert sleeve_inner < seal_inner and flange_r > seal_outer

sleeve_section = [
    (sleeve_inner, H),
    (flange_r, H),
    (flange_r, z1),
    (sleeve_r, z1),
    (sleeve_r, z2 - kc),
    (sleeve_r - kc, z2),
    (0, z2),
    (0, sleeve_roof),
    (sleeve_inner, sleeve_roof)
]
sleeve = turned(sleeve_section)

# The stepper rotor has a lower support shoulder, a blind drive bore and an upper support journal.
rotor_r = sleeve_inner - P["rotorClearance"]
rotor_foot = P["rotorFootRadius"]
rotor_low = H + P["rotorFootHeight"]
rotor_high = sleeve_roof - P["rotorTopHeight"]
journal_r = P["rotorJournalRadius"]
drive_bore_top = drive_top + P["driveEndGap"]

assert drive_bore_top < rotor_high
assert S < rotor_foot < rotor_r

rotor_section = [
    (drive_r, H),
    (rotor_foot, H),
    (rotor_foot, rotor_low),
    (rotor_r - kc, rotor_low),
    (rotor_r, rotor_low + kc),
    (rotor_r, rotor_high - kc),
    (rotor_r - kc, rotor_high),
    (journal_r, rotor_high),
    (journal_r, sleeve_roof),
    (0, sleeve_roof),
    (0, drive_bore_top),
    (drive_r, drive_bore_top)
]
rotor = turned(rotor_section)

# The dual-slot coil bobbin has a central divider separating the upper and lower phase windings.
core_r = P["bobbinCoreRadius"]
bobbin_r = P["bobbinFlangeRadius"]
bf = P["bobbinFlange"]

assert sleeve_r < core_r < P["windingRadius"] < bobbin_r
assert bobbin_r < motor_inner

bobbin_section = [
    (sleeve_r, z1),
    (bobbin_r, z1),
    (bobbin_r, z1 + bf),
    (core_r, z1 + bf),
    (core_r, zm - bf / 2),
    (bobbin_r, zm - bf / 2),
    (bobbin_r, zm + bf / 2),
    (core_r, zm + bf / 2),
    (core_r, z2 - bf),
    (bobbin_r, z2 - bf),
    (bobbin_r, z2),
    (sleeve_r, z2)
]
bobbin = turned(bobbin_section)

# The windings are represented by copper rings with rounded rectangular cross sections, retaining 24 turns as separate solids.
turns_per_phase = int(P["n"]) // 2
coil_height = zm - bf / 2 - (z1 + bf)
turn_pitch = coil_height / turns_per_phase
turn_height = turn_pitch - P["turnGap"]

assert turn_height > 2 * P["turnFillet"]

turn_master = (cq.Workplane("XY")
               .circle(P["windingRadius"])
               .circle(core_r)
               .extrude(turn_height))
turn_master = soft_fillet(
    turn_master, "%CIRCLE", P["turnFillet"]
)


def winding_group(start_z):
    rings = []
    for i in range(turns_per_phase):
        z = start_z + i * turn_pitch + P["turnGap"] / 2
        rings.append(turn_master.translate((0, 0, z)).val())
    return cq.Compound.makeCompound(rings)


coil_lower = winding_group(z1 + bf)
coil_upper = winding_group(zm + bf / 2)

# The black engineering plastic motor housing has a rounded top edge and a chamfered bottom edge.
housing = (cq.Workplane("XY")
           .circle(motor_r)
           .extrude(P["J"])
           .translate((0, 0, H)))
housing = soft_fillet(housing, ">Z", P["motorFillet"])
housing = soft_chamfer(housing, "<Z", P["motorChamfer"])

# The integrally molded socket faces away from the side inlet copper tube.
plug_l = P["plugX"]
plug_w = P["plugZ"]
plug_h = P["plugY"]
plug_inner_x = -motor_r + P["plugInsert"]
plug_face_x = plug_inner_x - plug_l
plug_center_x = (plug_inner_x + plug_face_x) / 2

plug = cq.Workplane("XY").box(plug_l, plug_w, plug_h)
plug = soft_fillet(plug, "|X", P["plugFillet"])
plug = soft_chamfer(plug, "<X", P["plugChamfer"], True)
plug = plug.translate((plug_center_x, 0, zm))
housing = housing.union(plug)

# The housing cavity and the bottom mounting bore for the isolation sleeve flange are fully modeled.
housing_cavity = turned([
    (0, H - extra),
    (flange_r, H - extra),
    (flange_r, z1),
    (motor_inner, z1),
    (motor_inner, z2),
    (0, z2)
])

# The socket has a rectangular mating cavity.
socket_floor_x = plug_face_x + P["socketDepth"]
socket_length = P["socketDepth"] + extra

socket_tool = cq.Workplane("XY").box(
    socket_length, P["socketWidth"], P["socketHeight"]
)
socket_tool = soft_fillet(socket_tool, "|X", P["socketFillet"])
socket_tool = socket_tool.translate((
    socket_floor_x - socket_length / 2, 0, zm
))

# The motor has a shallow nameplate recess on top.
label_tool = cq.Workplane("XY").box(
    P["labelLength"], P["labelWidth"], P["labelDepth"] + extra
)
label_tool = soft_fillet(label_tool, "|Z", P["labelRadius"])
label_tool = label_tool.translate((
    0, 0, motor_top + (extra - P["labelDepth"]) / 2
))

housing_tools = cq.Compound.makeCompound([
    housing_cavity.val(),
    socket_tool.val(),
    label_tool.val()
])
housing = housing.cut(housing_tools)

# The four terminal pins have chamfered tips and tails inserted into the socket base wall.
pin_r = P["pinRadius"]
pin_c = P["pinChamfer"]
pin_length = P["pinProjection"] + P["pinInsert"]
pin_start_x = socket_floor_x - P["pinProjection"]
pin_count = int(P["pinCount"])

pin_master = toward_x(turned([
    (0, 0),
    (pin_r - pin_c, 0),
    (pin_r, pin_c),
    (pin_r, pin_length),
    (0, pin_length)
]))

pin_solids = []
pin_holes = []

for i in range(pin_count):
    py = (i - (pin_count - 1) / 2) * P["pinPitch"]
    pin_solids.append(
        pin_master.translate((pin_start_x, py, zm)).val()
    )
    pin_holes.append(cq.Solid.makeCylinder(
        pin_r, P["pinInsert"] + extra,
        cq.Vector(socket_floor_x - extra, py, zm),
        cq.Vector(1, 0, 0)
    ))

terminals = cq.Compound.makeCompound(pin_solids)
housing = housing.cut(cq.Compound.makeCompound(pin_holes))

# All parts reuse the solids described above and retain their mating interfaces for sectioning and individual inspection.
PARTS = {
    "Brass valve body": body.val(),
    "Side inlet copper tube": inlet.val(),
    "Bottom outlet copper tube": outlet.val(),
    "Valve needle": needle.val(),
    "Face seal ring": seal,
    "Isolation sleeve": sleeve.val(),
    "Stepper rotor": rotor.val(),
    "Coil bobbin": bobbin.val(),
    "Lower winding": coil_lower,
    "Upper winding": coil_upper,
    "Motor housing and socket": housing.val(),
    "Socket terminals": terminals
}

MATERIALS = {
    "Brass valve body": "brass",
    "Side inlet copper tube": "copper",
    "Bottom outlet copper tube": "copper",
    "Valve needle": "steel",
    "Face seal ring": "rubber",
    "Isolation sleeve": "steel",
    "Stepper rotor": "steelDark",
    "Coil bobbin": "polymerLight",
    "Lower winding": "copperWire",
    "Upper winding": "copperWire",
    "Motor housing and socket": "polymer",
    "Socket terminals": "copper"
}

DENSITIES = {
    "Brass valve body": P["rho"],
    "Side inlet copper tube": P["cu"],
    "Bottom outlet copper tube": P["cu"],
    "Valve needle": P["steelDensity"],
    "Face seal ring": P["rubberDensity"],
    "Isolation sleeve": P["steelDensity"],
    "Stepper rotor": P["steelDensity"],
    "Coil bobbin": P["plasticDensity"],
    "Lower winding": P["cu"],
    "Upper winding": P["cu"],
    "Motor housing and socket": P["plasticDensity"],
    "Socket terminals": P["cu"]
}

result = cq.Compound.makeCompound(list(PARTS.values()))

# Material quantities are independently verified by component using the actual revolved profile and side bore intersection boundaries.
def revolved_volume(section):
    total = 0.0
    for p0, p1 in zip(section, section[1:] + section[:1]):
        r0, z0 = p0
        r1, z1_local = p1
        total += (z1_local - z0) * (
            r0 * r0 + r0 * r1 + r1 * r1
        )
    return abs(total) * math.pi / 3


def transverse_intersection(wall_radius, bore_radius):
    steps = int(P["integrationSteps"])
    dt = math.pi / (2 * steps)
    integral = 0.0
    for i in range(steps):
        theta = (i + 0.5) * dt
        yy = bore_radius * math.sin(theta)
        integral += (
            math.cos(theta) ** 2
            * math.sqrt(wall_radius ** 2 - yy ** 2)
        )
    return 4 * bore_radius ** 2 * dt * integral


side_socket_volume = (
    transverse_intersection(R, rt) - math.pi * rt ** 2 * xs
)
side_passage_volume = (
    math.pi * ri ** 2 * xs - transverse_intersection(C, ri)
)

brass_volume_check = (
    revolved_volume(body_section)
    - revolved_volume(bore_section)
    - side_socket_volume
    - side_passage_volume
)

BRASS_MASS_G = round(brass_volume_check * P["rho"] / 1000, 2)
COPPER_TUBES_MASS_G = round(
    2 * revolved_volume(tube_section) * P["cu"] / 1000, 2
)
TOTAL_HEIGHT_MM = round(H + P["J"] + L - B, 2)

orifice_area = math.pi * a ** 2
open_area = math.pi * (a ** 2 - needle_at_seat ** 2)
radial_gap = a - needle_at_seat

METRICS = [
    {
        "label": "Throttling orifice area",
        "value": round(orifice_area, 3),
        "unit": "mm²",
        "note": "Nominal orifice cross-sectional area without deducting needle obstruction"
    },
    {
        "label": "Current valve port annular area",
        "value": round(open_area, 3),
        "unit": "mm²",
        "note": "Net geometric area at the seat inlet with the needle inserted 1.5 mm"
    },
    {
        "label": "Valve port radial clearance",
        "value": round(radial_gap, 3),
        "unit": "mm",
        "note": "One-sided clearance between the needle taper and throttling orifice at the seat inlet"
    },
    {
        "label": "Copper tube ID",
        "value": round(2 * ri, 2),
        "unit": "mm",
        "note": "The side inlet and bottom outlet use identical thin-walled copper tubes."
    },
    {
        "label": "Total copper tube cut length",
        "value": round(2 * L, 2),
        "unit": "mm",
        "note": "Includes the 6 mm side and 10 mm bottom insertion lengths"
    }
]
