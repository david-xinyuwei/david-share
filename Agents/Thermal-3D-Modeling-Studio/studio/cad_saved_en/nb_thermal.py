import cadquery as cq
import math

P = {
    "spaceX": 300.0, "spaceY": 200.0, "body": 15.9, "max": 9.0,
    "vcX": 130.0, "vcY": 85.0, "vcT": 0.6, "vcCenterY": 26.0,
    "vcR": 5.0, "vcRim": 1.8, "vcFill": 0.5,
    "supportR": 1.15, "sealR": 4.1,
    "cpuX": 40.0, "cpuY": 30.0, "cpuCX": -26.0,
    "gpuX": 29.0, "gpuY": 29.0, "gpuCX": 26.0,
    "chipCY": 33.0, "pkg": 3.0, "tim": 0.2,
    "chipR": 2.5, "timInset": 0.75,
    "gw": 290.0, "gd": 130.0, "gt": 0.1,
    "graphiteCY": 24.0, "hole": 21.0,
    "fan": 48.0, "fh": 7.0, "blades": 33,
    "fanX": 100.0, "fanY": 64.0,
    "caseW": 60.0, "caseD": 54.0, "caseR": 3.0,
    "floorT": 0.50, "lidT": 0.65,
    "voluteR": 25.65, "voluteOffset": 0.6,
    "outletHalf": 26.5,
    "bladeT": 0.44, "bladeInner": 11.5, "bladeCurve": 17.0,
    "rotorGap": 0.22, "rotorDisk": 0.45,
    "motorR": 6.8, "shaftR": 3.0,
    "grillePitch": 2.70, "grilleSlot": 2.05, "grilleRows": 15,
    "fanHole": 2.7, "fanCbore": 5.4, "fanCboreDepth": 0.32,
    "stampDepth": 0.20, "labelDepth": 0.30,
    "D": 6.0, "H": 2.0, "wall": 0.30,
    "pipeZ": 8.0, "pipeStart": 25.0, "pipeFirstX": 46.0,
    "pipeStartY": 52.0, "pipeBend": 12.0,
    "pipeSecondY": 83.0, "pipeEnd": 130.0,
    "fw": 60.0, "fd": 10.0, "finH": 9.0,
    "ft": 0.10, "gap": 0.35, "finY": 95.0,
    "saddleClearance": 0.10,
    "mountX1": 58.0, "mountX2": 46.0, "mountInset": 7.0,
    "mountHole": 4.5, "screwD": 4.0,
    "postD": 8.4, "postBore": 4.08, "postFloor": 1.0,
    "washerD": 9.0, "washerT": 1.8,
    "headD": 7.4, "headH": 1.15,
    "cboreD": 7.7, "cboreDepth": 1.25,
    "socketD": 2.89, "socketDepth": 0.65,
    "cu": 8.96, "gr": 2.10, "al": 2.70,
    "steel": 7.90, "polymer": 1.40,
    "chipDensity": 2.35, "liquidDensity": 6.44,
    "pasteDensity": 2.50,
    "fanMass": 22.0, "fix": 15.0,
    "amb": 25.0, "cfm": 2.6, "ref": 5600.0,
    "cf": 0.000472, "rho": 1.16, "cp": 1005.0,
    "h": 45.0, "hExponent": 0.80, "j": 0.0065,
    "rc": 0.02, "rg": 0.06, "rv": 0.08, "rp": 0.05,
    "L": 18.0, "k": 28.0, "noiseRef": 1000.0, "limit": 95.0,
    "quietRPM": 2800, "quietCPU": 28.0, "quietGPU": 35.0,
    "balancedRPM": 4200, "balancedCPU": 28.0, "balancedGPU": 35.0,
    "performanceRPM": 5600, "performanceCPU": 45.0, "performanceGPU": 60.0,
    "mode": "Performance", "stage": 4, "time": 0.0,
    "particleCount": 8, "animationScale": 0.015
}

DENSITY = P["cu"]
NAME = "Ultrathin Dual-Fan Cooling Module"

# Coordinate convention: X points right, Y toward the hinge, and Z upward.
# The negative depth direction of the visualization model maps to positive Y.
# Z=0 is the bottom air intake side, and Z=9 is the highest module surface.
signs = (-1, 1)
eps = 0.05


def compound(shapes):
    return cq.Compound.makeCompound(list(shapes))


def rounded_box(w, d, h, x, y, z, radius):
    body = cq.Workplane("XY").box(w, d, h)
    body = body.edges("|Z").fillet(radius)
    return body.translate((x, y, z + h / 2))


def cylinders(points, radius, z, depth):
    return compound([
        cq.Solid.makeCylinder(radius, depth, cq.Vector(x, y, z))
        for x, y in points
    ])


def soft_chamfer(body, selector, amount):
    for size in (amount, amount / 2, amount / 4):
        try:
            return body.faces(selector).edges("not %CIRCLE").chamfer(size)
        except Exception:
            continue
    return body


def round_chamfer(body, selector, amount):
    for size in (amount, amount / 2, amount / 4):
        try:
            return body.faces(selector).edges().chamfer(size)
        except Exception:
            continue
    return body


def rounded_area(w, d, radius):
    return w * d - (4.0 - math.pi) * radius * radius


# ============================================================
# Operating mode. Change P[mode] to select the current mode.
# ============================================================
MODE_INPUTS = {
    "Quiet": (P["quietRPM"], P["quietCPU"], P["quietGPU"]),
    "Balanced": (P["balancedRPM"], P["balancedCPU"], P["balancedGPU"]),
    "Performance": (P["performanceRPM"], P["performanceCPU"], P["performanceGPU"])
}
assert P["mode"] in MODE_INPUTS
assert 1 <= int(P["stage"]) <= 4

rpm_active, cpu_active, gpu_active = MODE_INPUTS[P["mode"]]

# ============================================================
# 01 Dual-chip package and 02, 03 interface materials
# ============================================================
vc_top = P["pipeZ"] - P["H"] / 2
vc_bottom = vc_top - P["vcT"]
tim_bottom = vc_bottom - P["tim"]
pkg_bottom = tim_bottom - P["pkg"]

cpu = rounded_box(
    P["cpuX"], P["cpuY"], P["pkg"],
    P["cpuCX"], P["chipCY"], pkg_bottom, P["chipR"]
)
gpu = rounded_box(
    P["gpuX"], P["gpuY"], P["pkg"],
    P["gpuCX"], P["chipCY"], pkg_bottom, P["chipR"]
)
cpu = soft_chamfer(cpu, "<Z", 0.28)
gpu = soft_chamfer(gpu, "<Z", 0.28)
packages = compound([cpu.val(), gpu.val()])

inset = P["timInset"]
liquid_metal = rounded_box(
    P["cpuX"] - 2 * inset, P["cpuY"] - 2 * inset, P["tim"],
    P["cpuCX"], P["chipCY"], tim_bottom, 2.0
).val()

thermal_paste = rounded_box(
    P["gpuX"] - 2 * inset, P["gpuY"] - 2 * inset, P["tim"],
    P["gpuCX"], P["chipCY"], tim_bottom, 2.0
).val()

# ============================================================
# 04 Copper vapor chamber: sealed vapor cavity, perimeter weld zone, dry mounting-hole zones and support posts
# The actual cavity volume determines the copper solid volume fraction without using an artificial low density.
# ============================================================
vx, vy, vt = P["vcX"], P["vcY"], P["vcT"]
vcy = P["vcCenterY"]
vr = P["vcR"]
rim = P["vcRim"]

front_mount_y = vcy - vy / 2 + P["mountInset"]
rear_mount_y = vcy + vy / 2 - P["mountInset"]
mount_points = [
    (-P["mountX1"], front_mount_y),
    ( P["mountX1"], front_mount_y),
    (-P["mountX2"], rear_mount_y),
    ( P["mountX2"], rear_mount_y)
]

support_points = [
    (x, y)
    for x in (-50.0, -25.0, 0.0, 25.0, 50.0)
    for y in (-1.0, 15.0, 31.0, 47.0)
]

outer_area = rounded_area(vx, vy, vr)
mount_area = len(mount_points) * math.pi * (P["mountHole"] / 2) ** 2
inner_area = rounded_area(vx - 2 * rim, vy - 2 * rim, vr - rim)
inner_area -= len(mount_points) * math.pi * P["sealR"] ** 2
inner_area -= len(support_points) * math.pi * P["supportR"] ** 2

cavity_t = (
    (outer_area - mount_area) * vt * (1.0 - P["vcFill"]) / inner_area
)
skin_t = (vt - cavity_t) / 2
assert skin_t > 0.10

vc_shell = rounded_box(vx, vy, vt, 0, vcy, vc_bottom, vr)
vc_void = rounded_box(
    vx - 2 * rim, vy - 2 * rim, cavity_t,
    0, vcy, vc_bottom + skin_t, vr - rim
)

retained_copper = [
    cq.Solid.makeCylinder(
        P["supportR"], vt + 2 * eps,
        cq.Vector(x, y, vc_bottom - eps)
    )
    for x, y in support_points
]
retained_copper.extend([
    cq.Solid.makeCylinder(
        P["sealR"], vt + 2 * eps,
        cq.Vector(x, y, vc_bottom - eps)
    )
    for x, y in mount_points
])

vc_void = vc_void.cut(compound(retained_copper))
vc_shell = vc_shell.cut(vc_void)
vc_shell = vc_shell.cut(cylinders(
    mount_points, P["mountHole"] / 2, vc_bottom - eps, vt + 2 * eps
))
vapor_chamber = vc_shell.val()

# ============================================================
# 05 Two flat sintered copper heat pipes
# A racetrack cross section with constant perimeter approximates flattening.
# The original tube has a 6 mm outside diameter, a flattened height of 2 mm and a retained copper wall thickness of 0.30 mm.
# Two true quarter-circle bends are tangent to the straight sections, and the ends are sealed.
# ============================================================
pipe_w = P["H"] + math.pi * (P["D"] - P["H"]) / 2
bend_r = P["pipeBend"]
x_first = P["pipeFirstX"]
y_first = P["pipeStartY"]
x_vertical = x_first + bend_r
y_vertical = y_first + bend_r
y_second = P["pipeSecondY"]
x_second = x_vertical + bend_r
y_exit = y_second + bend_r

assert bend_r > pipe_w / 2
assert abs(y_exit - P["finY"]) < 0.001
assert P["wall"] * 2 < P["H"]


def pipe_envelope(offset):
    width = pipe_w - 2 * offset
    height = P["H"] - 2 * offset
    start = P["pipeStart"] + offset
    end = P["pipeEnd"] - offset

    first = (
        cq.Workplane("YZ")
        .slot2D(width, height)
        .extrude(x_first - start)
        .translate((start, y_first, 0))
    )

    elbow = (
        cq.Workplane("XZ")
        .pushPoints([(bend_r, 0)])
        .slot2D(width, height)
        .revolve(90, (0, 0), (0, 1))
    )

    elbow1 = (
        elbow.rotate((0, 0, 0), (0, 0, 1), -90)
        .translate((x_first, y_vertical, 0))
    )

    middle = (
        cq.Workplane("XZ")
        .slot2D(width, height)
        .extrude(y_second - y_vertical)
        .translate((x_vertical, y_second, 0))
    )

    elbow2 = (
        elbow.rotate((0, 0, 0), (0, 0, 1), 90)
        .translate((x_second, y_second, 0))
    )

    last = (
        cq.Workplane("YZ")
        .slot2D(width, height)
        .extrude(end - x_second)
        .translate((x_second, y_exit, 0))
    )

    return first.union(elbow1).union(middle).union(elbow2).union(last)


pipe_outer = pipe_envelope(0.0)
pipe_inner = pipe_envelope(P["wall"])
pipe_local = pipe_outer.cut(pipe_inner)

right_pipe = pipe_local.translate((0, 0, P["pipeZ"])).val()
left_pipe = (
    pipe_local.rotate((0, 0, 0), (0, 1, 0), 180)
    .translate((0, 0, P["pipeZ"]))
    .val()
)
heat_pipes = compound([left_pipe, right_pipe])

pipe_length_one = (
    x_first - P["pipeStart"]
    + math.pi * bend_r
    + y_second - y_vertical
    + P["pipeEnd"] - x_second
)

# ============================================================
# 06 Copper Fin Array
# Each stack contains 133 fins with actual thickness and clear spacing.
# The top has a heat pipe clearance groove with a continuous copper support strip at its base. A folded joining strip runs along the bottom.
# ============================================================
fw, fd, fin_h = P["fw"], P["fd"], P["finH"]
ft, gap = P["ft"], P["gap"]
pitch = ft + gap
fin_count = int(math.floor(fw / pitch))
fin_span = (fin_count - 1) * pitch + ft
fin_margin = (fw - fin_span) / 2

notch_w = pipe_w + 2 * P["saddleClearance"]
saddle_z = vc_top - ft
fin_bottom = ft

assert notch_w < fd
assert saddle_z > fin_bottom
assert fin_count > 0

fin_profile = [
    (-fd / 2, fin_bottom),
    ( fd / 2, fin_bottom),
    ( fd / 2, fin_h),
    ( notch_w / 2, fin_h),
    ( notch_w / 2, saddle_z),
    (-notch_w / 2, saddle_z),
    (-notch_w / 2, fin_h),
    (-fd / 2, fin_h)
]

fin_master = (
    cq.Workplane("YZ")
    .polyline(fin_profile).close()
    .extrude(ft)
    .val()
)

fin_solids = []
for side in signs:
    cx = side * P["fanX"]
    x_left = cx - fw / 2
    for i in range(fin_count):
        px = x_left + fin_margin + i * pitch
        fin_solids.append(
            fin_master.translate((px, P["finY"], 0))
        )

    foot = cq.Solid.makeBox(
        fw, fd, ft,
        cq.Vector(x_left, P["finY"] - fd / 2, 0)
    )
    saddle = cq.Solid.makeBox(
        fw, notch_w, ft,
        cq.Vector(x_left, P["finY"] - notch_w / 2, saddle_z)
    )
    fin_solids.extend([foot, saddle])

fin_banks = compound(fin_solids)

# ============================================================
# 07 Dual Centrifugal Fan Volutes
# The lower housing includes a bottom intake grille, a physical cavity, an asymmetric diffuser duct and mounting holes.
# The rear opening aligns directly with the leading edges of the fins.
# ============================================================
fan_centers = [(side * P["fanX"], P["fanY"]) for side in signs]
case_w = P["caseW"]
case_d = P["caseD"]
case_z = P["gt"]
case_top = case_z + P["fh"]
lid_bottom = case_top - P["lidT"]
floor_top = case_z + P["floorT"]

outlet_y = P["finY"] - fd / 2 - P["fanY"]
case_cy = outlet_y - case_d / 2
cavity_h = lid_bottom - floor_top

fan_mount_local = [
    (-25.0, -22.5),
    ( 25.0, -22.5),
    (-26.0,  14.0)
]

case_master = rounded_box(
    case_w, case_d, lid_bottom - case_z,
    0, case_cy, case_z, P["caseR"]
)
case_master = soft_chamfer(case_master, "<Z", 0.18)

volute_cavity = (
    cq.Workplane("XY")
    .circle(P["voluteR"])
    .extrude(cavity_h + eps)
    .translate((P["voluteOffset"], 0, floor_top))
)

duct_profile = [
    (-9.0, -1.0),
    (26.25, -1.0),
    (P["outletHalf"], outlet_y + 2.0),
    (-P["outletHalf"], outlet_y + 2.0)
]
duct_cavity = (
    cq.Workplane("XY")
    .polyline(duct_profile).close()
    .extrude(cavity_h + eps)
    .translate((0, 0, floor_top))
)

fan_cavity = volute_cavity.union(duct_cavity)
case_master = case_master.cut(fan_cavity)

grille_tools = []
row_count = int(P["grilleRows"])
slot_width = P["grilleSlot"]
slot_radius = P["hole"] - slot_width / 2

for i in range(row_count):
    yy = (i - (row_count - 1) / 2) * P["grillePitch"]
    half_straight = math.sqrt(slot_radius ** 2 - yy ** 2)
    slot_length = 2 * half_straight + slot_width
    slot = (
        cq.Workplane("XY")
        .slot2D(slot_length, slot_width)
        .extrude(P["floorT"] + 2 * eps)
        .translate((0, yy, case_z - eps))
    )
    grille_tools.append(slot.val())

for xx, yy in fan_mount_local:
    grille_tools.append(cq.Solid.makeCylinder(
        P["fanHole"] / 2, P["fh"] + 2 * eps,
        cq.Vector(xx, yy, case_z - eps)
    ))

case_master = case_master.cut(compound(grille_tools))
fan_housings = compound([
    case_master.val().translate((x, y, 0))
    for x, y in fan_centers
])

# ============================================================
# 08 Removable Fan Top Cover
# The thin aluminum cover has counterbores, concentric reinforcing embossments, a shallow nameplate recess and two obround stamped grooves.
# ============================================================
lid_master = rounded_box(
    case_w, case_d, P["lidT"],
    0, case_cy, lid_bottom, P["caseR"]
)
lid_master = soft_chamfer(lid_master, ">Z", 0.18)

lid_master = (
    lid_master.faces(">Z").workplane()
    .pushPoints(fan_mount_local)
    .cboreHole(P["fanHole"], P["fanCbore"], P["fanCboreDepth"])
)

stamp_tools = []
ring_stamp = (
    cq.Workplane("XY")
    .circle(22.3).circle(21.1)
    .extrude(P["stampDepth"] + eps)
    .translate((0, 0, case_top - P["stampDepth"]))
)
stamp_tools.append(ring_stamp.val())

label_stamp = rounded_box(
    20.0, 8.0, P["labelDepth"] + eps,
    0, 0, case_top - P["labelDepth"], 2.0
)
stamp_tools.append(label_stamp.val())

for yy in (-12.0, 12.0):
    slot_stamp = (
        cq.Workplane("XY")
        .slot2D(21.0, 2.2)
        .extrude(P["stampDepth"] + eps)
        .translate((0, yy, case_top - P["stampDepth"]))
    )
    stamp_tools.append(slot_stamp.val())

lid_master = lid_master.cut(compound(stamp_tools))
fan_lids = compound([
    lid_master.val().translate((x, y, 0))
    for x, y in fan_centers
])

# ============================================================
# 09 Centrifugal Impeller
# The blades use true circular-arc thin-walled solids of revolution rather than polyline approximations.
# Each of the 33 blades contacts the impeller backplate while maintaining axial and radial clearances.
# ============================================================
rotor_top = lid_bottom - P["rotorGap"]
disk_bottom = rotor_top - P["rotorDisk"]
blade_bottom = floor_top + P["rotorGap"]
blade_top = disk_bottom
blade_h = blade_top - blade_bottom

rotor_r = P["fan"] / 2
ri = P["bladeInner"]
curve_r = P["bladeCurve"]
blade_t = P["bladeT"]
arc_outer = curve_r + blade_t / 2
arc_inner = curve_r - blade_t / 2

curve_center_dist = math.hypot(ri, curve_r)
angle_value = (
    (rotor_r ** 2 - curve_center_dist ** 2 - arc_outer ** 2)
    / (2 * curve_center_dist * arc_outer)
)
blade_angle = math.degrees(
    math.atan2(curve_r, ri) + math.pi / 2
    - math.acos(max(-1.0, min(1.0, angle_value)))
)

assert blade_h > 0
assert 0 < blade_angle < 90
assert P["voluteR"] - abs(P["voluteOffset"]) > rotor_r

blade_master = (
    cq.Workplane("XZ")
    .polyline([
        (arc_inner, blade_bottom),
        (arc_outer, blade_bottom),
        (arc_outer, blade_top),
        (arc_inner, blade_top)
    ]).close()
    .revolve(blade_angle, (0, 0), (0, 1))
    .rotate((0, 0, 0), (0, 0, 1), -90)
    .translate((ri, curve_r, 0))
    .val()
)

disk_master = (
    cq.Workplane("XY")
    .circle(rotor_r).circle(P["motorR"])
    .extrude(P["rotorDisk"])
    .translate((0, 0, disk_bottom))
    .val()
)

rotor_solids = []
blade_count = int(P["blades"])
rotor_phase = (
    360.0 * rpm_active * P["time"] / 60.0
) % (360.0 / blade_count)

for cx, cy in fan_centers:
    rotor_solids.append(disk_master.translate((cx, cy, 0)))
    for i in range(blade_count):
        angle = rotor_phase + 360.0 * i / blade_count
        rotor_solids.append(
            blade_master
            .rotate((0, 0, 0), (0, 0, 1), angle)
            .translate((cx, cy, 0))
        )

impellers = compound(rotor_solids)

# ============================================================
# 10 Motor hub: load-bearing shaft shoulder, end chamfer and bottom bearing recess.
# ============================================================
motor_r = P["motorR"]
shaft_r = P["shaftR"]
motor_z = blade_bottom

motor_profile = [
    (0, motor_z + 0.40),
    (motor_r * 0.48, motor_z + 0.40),
    (motor_r * 0.48, motor_z),
    (motor_r - 0.55, motor_z),
    (motor_r, motor_z + 0.55),
    (motor_r, rotor_top),
    (shaft_r, rotor_top),
    (shaft_r, lid_bottom),
    (0, lid_bottom)
]

motor_master = (
    cq.Workplane("XZ")
    .polyline(motor_profile).close()
    .revolve(360, (0, 0), (0, 1))
    .val()
)
motors = compound([
    motor_master.translate((cx, cy, 0))
    for cx, cy in fan_centers
])

# ============================================================
# 11 Bottom Cover Inner Graphite Sheet
# The two intake openings, fan mounting holes and clearance holes for the vapor chamber support posts are retained.
# ============================================================
graphite = rounded_box(
    P["gw"], P["gd"], P["gt"],
    0, P["graphiteCY"], 0, 5.0
)

graphite_tools = []
for cx, cy in fan_centers:
    graphite_tools.append(cq.Solid.makeCylinder(
        P["hole"], P["gt"] + 2 * eps,
        cq.Vector(cx, cy, -eps)
    ))
    for dx, dy in fan_mount_local:
        graphite_tools.append(cq.Solid.makeCylinder(
            P["fanHole"] / 2 + 0.15, P["gt"] + 2 * eps,
            cq.Vector(cx + dx, cy + dy, -eps)
        ))

for x, y in mount_points:
    graphite_tools.append(cq.Solid.makeCylinder(
        P["postD"] / 2 + 0.12, P["gt"] + 2 * eps,
        cq.Vector(x, y, -eps)
    ))

graphite = graphite.cut(compound(graphite_tools)).val()

# ============================================================
# 12 Vapor Chamber Clamp Assembly
# Four blind-hole support posts, counterbored clamping rings and low-head hex socket screws.
# The screws pass through the clamping rings and vapor chamber into the support posts;
# Threads are represented by nominal cylinders and assembly clearances.
# ============================================================
post = cq.Workplane("XY").circle(P["postD"] / 2).extrude(vc_bottom)
post = round_chamfer(post, ">Z", 0.25)
post = round_chamfer(post, "<Z", 0.20)
post = (
    post.faces(">Z").workplane()
    .hole(P["postBore"], vc_bottom - P["postFloor"])
)

washer = (
    cq.Workplane("XY")
    .circle(P["washerD"] / 2)
    .extrude(P["washerT"])
)
washer = round_chamfer(washer, ">Z", 0.15)
washer = (
    washer.faces(">Z").workplane()
    .cboreHole(P["mountHole"], P["cboreD"], P["cboreDepth"])
    .translate((0, 0, vc_top))
)

head_seat = vc_top + P["washerT"] - P["cboreDepth"]
shank_bottom = P["postFloor"] + 0.10
shank_h = head_seat - shank_bottom

shank = (
    cq.Workplane("XY")
    .circle(P["screwD"] / 2)
    .extrude(shank_h)
    .translate((0, 0, shank_bottom))
)
shank = round_chamfer(shank, "<Z", 0.30)

head = (
    cq.Workplane("XY")
    .circle(P["headD"] / 2)
    .extrude(P["headH"])
    .translate((0, 0, head_seat))
)
head = round_chamfer(head, ">Z", 0.22)

screw = shank.union(head)
screw = (
    screw.faces(">Z").workplane()
    .polygon(6, P["socketD"])
    .cutBlind(-P["socketDepth"])
)

fastener_solids = []
for x, y in mount_points:
    fastener_solids.extend([
        post.val().translate((x, y, 0)),
        washer.val().translate((x, y, 0)),
        screw.val().translate((x, y, 0))
    ])
fasteners = compound(fastener_solids)

# ============================================================
# Assembly Boundary Check
# ============================================================
assert P["gw"] <= P["spaceX"]
assert P["fanX"] + case_w / 2 <= P["spaceX"] / 2
assert P["finY"] + fd / 2 <= P["spaceY"] / 2
assert P["graphiteCY"] - P["gd"] / 2 >= -P["spaceY"] / 2
assert P["pipeZ"] + P["H"] / 2 <= P["max"]
assert case_top <= P["max"]
assert vc_top + P["washerT"] <= P["max"]
assert head_seat + P["headH"] <= P["max"]
assert fin_h <= P["max"]
assert pkg_bottom >= P["gt"]
assert abs(P["fanY"] + outlet_y - (P["finY"] - fd / 2)) < 0.001
assert P["fanX"] - case_w / 2 > vx / 2
assert P["vcT"] > cavity_t

# ============================================================
# Assembly Tree and Part Materials
# All components reuse the solids above. Repeated parts form compounds rather than individually fused solids.
# The copper volume excludes the heat pipe and vapor chamber cavities.
# ============================================================
PARTS = {
    "01 Dual-Chip Package": packages,
    "02 Liquid Metal Layer": liquid_metal,
    "03 Thermal Paste Layer": thermal_paste,
    "04 Copper Vapor Chamber": vapor_chamber,
    "05 Dual Flat Heat Pipes": heat_pipes,
    "06 Copper Fin Stack": fin_banks,
    "07 Intake Volute": fan_housings,
    "08 Fan Top Cover": fan_lids,
    "09 Centrifugal Impeller": impellers,
    "10 Motor Hub": motors,
    "11 Graphite Heat Spreader": graphite,
    "12 Clamping Stud Set": fasteners
}

MATERIALS = {
    "01 Dual-Chip Package": "pcb",
    "02 Liquid Metal Layer": "steel",
    "03 Thermal Paste Layer": "polymerLight",
    "04 Copper Vapor Chamber": "copper",
    "05 Dual Flat Heat Pipes": "copper",
    "06 Copper Fin Stack": "copper",
    "07 Intake Volute": "polymer",
    "08 Fan Top Cover": "anodized",
    "09 Centrifugal Impeller": "polymer",
    "10 Motor Hub": "steelDark",
    "11 Graphite Heat Spreader": "polymer",
    "12 Clamping Stud Set": "steelDark"
}

DENSITIES = {
    "01 Dual-Chip Package": P["chipDensity"],
    "02 Liquid Metal Layer": P["liquidDensity"],
    "03 Thermal Paste Layer": P["pasteDensity"],
    "04 Copper Vapor Chamber": P["cu"],
    "05 Dual Flat Heat Pipes": P["cu"],
    "06 Copper Fin Stack": P["cu"],
    "07 Intake Volute": P["polymer"],
    "08 Fan Top Cover": P["al"],
    "09 Centrifugal Impeller": P["polymer"],
    "10 Motor Hub": P["steel"],
    "11 Graphite Heat Spreader": P["gr"],
    "12 Clamping Stud Set": P["steel"]
}

result = compound(PARTS.values())

# ============================================================
# Lumped Thermal Estimate
# Airflow is estimated in proportion to the speed of both fans. Rated airflow is treated as effective installed airflow.
# No additional static pressure correction is applied because no fan pressure curve is available.
# rc and rg are the respective interface thermal resistances; rv and rp are the equivalent thermal resistances of the shared vapor chamber and dual heat pipes.
# j represents the thermal contact resistance of the solder joint between the heat pipes and fins.
# h is the effective mean heat-transfer coefficient at rated conditions.
# Thin-fin efficiency uses a one-dimensional straight copper fin approximation.
# Air temperature rise uses heat exchanger effectiveness with an isothermal hot wall to avoid counting air heat capacity twice.
# Temperatures are steady-state lumped predictions, not simulations of the flow field or internal chip temperatures.
# ============================================================
fin_face_area = (
    fd * (fin_h - fin_bottom)
    - notch_w * (fin_h - saddle_z)
)
fin_area_mm2 = 2 * fin_count * 2 * fin_face_area
fin_area_m2 = fin_area_mm2 / 1000000.0

free_width = fw - fin_count * ft
free_height = saddle_z - fin_bottom
free_area_m2 = 2 * free_width * free_height / 1000000.0

COPPER_CONDUCTIVITY = 385.0


def calculate_mode(rpm, cpu_w, gpu_w):
    ratio = rpm / P["ref"]
    total_w = cpu_w + gpu_w
    flow_cfm = 2.0 * P["cfm"] * ratio
    flow_m3s = flow_cfm * P["cf"]
    capacity_rate = flow_m3s * P["rho"] * P["cp"]
    air_velocity = flow_m3s / free_area_m2

    h_eff = P["h"] * ratio ** P["hExponent"]
    fin_m = math.sqrt(
        2.0 * h_eff / (COPPER_CONDUCTIVITY * ft / 1000.0)
    )
    fin_ml = fin_m * free_height / 1000.0
    eta_fin = math.tanh(fin_ml) / fin_ml

    ua = h_eff * fin_area_m2 * eta_fin
    ntu = ua / capacity_rate
    effectiveness = -math.expm1(-ntu)

    r_film = 1.0 / ua
    r_exchanger = 1.0 / (capacity_rate * effectiveness)
    r_air = r_exchanger - r_film
    r_fin = P["j"] + r_film

    r_shared = P["rv"] + P["rp"] + r_fin + r_air
    cpu_junction = P["amb"] + total_w * r_shared + cpu_w * P["rc"]
    gpu_junction = P["amb"] + total_w * r_shared + gpu_w * P["rg"]
    outlet_temp = P["amb"] + total_w / capacity_rate

    cpu_fraction = cpu_w / total_w
    power_limit = (
        (P["limit"] - P["amb"])
        / (r_shared + cpu_fraction * P["rc"])
    )

    noise_one = P["L"] + P["k"] * math.log10(rpm / P["noiseRef"])
    noise_pair = noise_one + 10.0 * math.log10(2.0)

    return {
        "rpm": rpm,
        "cpuPower": cpu_w,
        "gpuPower": gpu_w,
        "power": total_w,
        "flowCFM": flow_cfm,
        "flowM3S": flow_m3s,
        "airVelocity": air_velocity,
        "finAreaM2": fin_area_m2,
        "finEfficiency": eta_fin,
        "heatCoefficient": h_eff,
        "rTIMcpu": P["rc"],
        "rTIMgpu": P["rg"],
        "rVC": P["rv"],
        "rPipe": P["rp"],
        "rFin": r_fin,
        "rAir": r_air,
        "rShared": r_shared,
        "cpuJunction": cpu_junction,
        "gpuJunction": gpu_junction,
        "outletTemperature": outlet_temp,
        "noise": noise_pair,
        "cpuPowerLimit": power_limit,
        "thermalMargin": P["limit"] - cpu_junction
    }


MODE_DATA = {
    mode: calculate_mode(*inputs)
    for mode, inputs in MODE_INPUTS.items()
}
ACTIVE_MODE = MODE_DATA[P["mode"]]

# ============================================================
# Numbered Hotspots and Stage Data
# All coordinates use the assembly coordinate system for selection in an external interactive viewer.
# Hotspots, annotations and particles are not solids and are excluded from mass and assembly envelope calculations.
# ============================================================
HOTSPOTS = [
    {"id": 1, "part": "01 Dual-Chip Package",
     "point": (P["cpuCX"], P["chipCY"], tim_bottom),
     "text": "CPU, 45 W in Performance mode"},
    {"id": 2, "part": "01 Dual-Chip Package",
     "point": (P["gpuCX"], P["chipCY"], tim_bottom),
     "text": "Discrete GPU, 60 W in Performance mode"},
    {"id": 3, "part": "02 Liquid Metal Layer",
     "point": (P["cpuCX"], P["chipCY"], vc_bottom - P["tim"] / 2),
     "text": "CPU Liquid Metal Interface"},
    {"id": 4, "part": "03 Thermal Paste Layer",
     "point": (P["gpuCX"], P["chipCY"], vc_bottom - P["tim"] / 2),
     "text": "GPU Thermal Paste Interface"},
    {"id": 5, "part": "04 Copper Vapor Chamber",
     "point": (0, vcy, vc_top),
     "text": "Sealed Vapor Cavity and Posts"},
    {"id": 6, "part": "05 Dual Flat Heat Pipes",
     "point": (x_vertical, 74.0, P["pipeZ"]),
     "text": "Flat sintered copper heat pipes carry heat to both sides."},
    {"id": 7, "part": "06 Copper Fin Stack",
     "point": (-P["fanX"], P["finY"], fin_h / 2),
     "text": "Left Copper Fin Heat Exchanger"},
    {"id": 8, "part": "06 Copper Fin Stack",
     "point": (P["fanX"], P["finY"], fin_h / 2),
     "text": "Right Copper Fin Heat Exchanger"},
    {"id": 9, "part": "07 Intake Volute",
     "point": (-P["fanX"], P["fanY"], floor_top),
     "text": "Bottom Grille and Diffuser Duct"},
    {"id": 10, "part": "08 Fan Top Cover",
     "point": (P["fanX"], P["fanY"] + 12.0, case_top),
     "text": "Sealed Fan Top Cover"},
    {"id": 11, "part": "09 Centrifugal Impeller",
     "point": (-P["fanX"] + 18.0, P["fanY"], blade_bottom + blade_h / 2),
     "text": "33-Blade Centrifugal Impeller"},
    {"id": 12, "part": "10 Motor Hub",
     "point": (P["fanX"], P["fanY"], motor_z),
     "text": "Motor and Bearing Hub"},
    {"id": 13, "part": "11 Graphite Heat Spreader",
     "point": (0, -30.0, P["gt"]),
     "text": "Inner Cover Graphite Spreader"},
    {"id": 14, "part": "12 Clamping Stud Set",
     "point": (P["mountX2"], rear_mount_y, head_seat + P["headH"]),
     "text": "Counterbored clamping rings and low-head fasteners"}
]

STAGES = [
    {
        "id": 1, "title": "Chip Heat Conduction",
        "hotspots": (1, 2, 3, 4),
        "text": "The two heat sources conduct heat to the shared vapor chamber through liquid metal and thermal paste, respectively."
    },
    {
        "id": 2, "title": "Vapor Chamber and Pipe Spreading",
        "hotspots": (5, 6, 13, 14),
        "text": "The vapor chamber spreads heat laterally, and two flat heat pipes carry it toward the hinge."
    },
    {
        "id": 3, "title": "Fin Convection",
        "hotspots": (7, 8),
        "text": "Copper support strips conduct heat into the thin fins, and air absorbs heat as it passes between them."
    },
    {
        "id": 4, "title": "Fan Exhaust",
        "hotspots": (9, 10, 11, 12),
        "text": "Air enters through the bottom grille, gains pressure in the centrifugal impeller and flows through the fins toward the hinge-side exhaust."
    }
]

ACTIVE_STAGE = STAGES[int(P["stage"]) - 1]

# ============================================================
# Parametric Airflow Animation Paths
# Each side has six illustrative streamlines with outlets aligned to actual fin gaps.
# The time parameter controls particle positions. The operating mode determines speed along each path and impeller phase.
# The paths are kinematic data for visualization, not fluid simulation results.
# ============================================================
AIR_PATHS = []
air_z = (floor_top + disk_bottom) / 2

for cx, cy in fan_centers:
    for direction in signs:
        for lane in range(3):
            x_in = direction * (9.0 + 3.0 * lane)
            x_out_target = direction * (7.0 + 7.0 * lane)

            gap_index = int(round(
                (x_out_target + fw / 2 - fin_margin - ft - gap / 2)
                / pitch
            ))
            gap_index = max(0, min(fin_count - 2, gap_index))

            x_out = (
                -fw / 2 + fin_margin + ft + gap / 2
                + gap_index * pitch
            )

            path = [
                (cx + x_in, cy, -5.0),
                (cx + x_in, cy, floor_top + 0.35),
                (cx + x_in, cy + 3.0, air_z),
                (cx + x_in * 1.12, cy + 11.0, air_z),
                (cx + x_out * 0.82, cy + 19.0, air_z),
                (cx + x_out, P["finY"] - fd / 2, air_z),
                (cx + x_out, P["finY"] + fd / 2, air_z),
                (cx + x_out, P["finY"] + fd / 2 + 13.0, air_z + 0.6)
            ]
            AIR_PATHS.append(path)


def path_lengths(path):
    values = [0.0]
    for a, b in zip(path[:-1], path[1:]):
        length = math.sqrt(sum((b[i] - a[i]) ** 2 for i in range(3)))
        values.append(values[-1] + length)
    return values


def path_position(path, lengths, distance):
    position = distance % lengths[-1]
    for i in range(len(path) - 1):
        if position <= lengths[i + 1]:
            fraction = (
                (position - lengths[i]) / (lengths[i + 1] - lengths[i])
            )
            return tuple(
                path[i][j] + fraction * (path[i + 1][j] - path[i][j])
                for j in range(3)
            )
    return path[-1]


def airflow_particles(time_seconds, mode_name):
    data = MODE_DATA[mode_name]
    velocity_mm_s = data["airVelocity"] * 1000.0 * P["animationScale"]
    count = int(P["particleCount"])
    particles = []
    for stream_index, path in enumerate(AIR_PATHS):
        lengths = path_lengths(path)
        for i in range(count):
            phase = (i + 0.17 * stream_index) / count
            distance = time_seconds * velocity_mm_s + phase * lengths[-1]
            position = path_position(path, lengths, distance)
            temperature_fraction = max(
                0.0, min(1.0, (position[1] - (P["finY"] - fd / 2)) / fd)
            )
            temperature = (
                P["amb"] + temperature_fraction
                * (data["outletTemperature"] - P["amb"])
            )
            particles.append({
                "stream": stream_index,
                "position": position,
                "temperature": round(temperature, 2)
            })
    return particles


AIR_PARTICLES = airflow_particles(P["time"], P["mode"])

# ============================================================
# Additional Engineering Quantities
# The server calculates mass and volume from the actual solids and individual part densities.
# ============================================================
METRICS = [
    {
        "label": "Effective Two-Sided Fin Area",
        "value": round(fin_area_mm2 / 100.0, 2),
        "unit": "cm²",
        "note": (
            f"Each side:{fin_count}fins, thickness{ft:.2f}mm, clear spacing{gap:.2f}mm;"
            f"excluding the heat pipe support grooves and bottom joining strips, total centerline length of both heat pipes{2 * pipe_length_one:.2f}mm"
        )
    }
]

for mode_name in ("Quiet", "Balanced", "Performance"):
    data = MODE_DATA[mode_name]
    status = "Above Junction Temperature Limit" if data["thermalMargin"] < 0 else "Below Junction Temperature Limit"
    METRICS.append({
        "label": mode_name + "Dual-Fan Airflow",
        "value": round(data["flowCFM"], 2),
        "unit": "CFM",
        "note": (
            f"{data['rpm']}rpm, CPU{data['cpuPower']:.0f}W"
            f"+ GPU{data['gpuPower']:.0f}W;"
            f"Thermal resistance chain: interface{data['rTIMcpu']:.3f}, "
            f"Vapor Chamber{data['rVC']:.3f}, heat pipes{data['rPipe']:.3f}, "
            f"Fins{data['rFin']:.3f}, air{data['rAir']:.3f}K/W;"
            f"Estimated CPU temperature{data['cpuJunction']:.2f}℃, "
            f"Estimated GPU temperature{data['gpuJunction']:.2f}℃, "
            f"Approximate dual-fan noise{data['noise']:.2f}dB(A),{status}"
        )
    })

METRICS.append({
    "label": P["mode"] + "mode steady-state power limit",
    "value": round(ACTIVE_MODE["cpuPowerLimit"], 2),
    "unit": "W",
    "note": (
        f"Ambient{P['amb']:.0f}°C, CPU junction temperature limit{P['limit']:.0f}℃, "
        f"Maintain the current power ratio between the two heat sources;"
        f"Current Junction Temperature Margin{ACTIVE_MODE['thermalMargin']:.2f}℃. "
        "The estimate uses lumped thermal resistance and heat exchanger effectiveness. Measured airflow and thermal resistance are required for validation."
    )
})
