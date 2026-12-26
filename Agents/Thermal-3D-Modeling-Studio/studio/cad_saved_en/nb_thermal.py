import cadquery as cq
import math

P = {
    "spaceX": 300, "spaceY": 200, "body": 15.9, "max": 9.0,
    "vcW": 130, "vcD": 85, "vcT": 0.6,
    "vcSourceZ": -44, "vcLevel": 6.7,
    "vcR": 3.0, "vcRim": 2.0, "vcBevel": 0.045,
    "postR": 0.65, "postNX": 8, "postNY": 5,
    "postPitchX": 15.5, "postPitchY": 16.0,
    "cpuW": 40, "cpuD": 30, "gpuW": 29, "gpuD": 29,
    "pkg": 3.0, "tim": 0.2, "timInset": 1.0,
    "chipX": 25, "chipSourceZ": -52,
    "pkgR": 0.65, "timR": 0.07,
    "gw": 290, "gd": 130, "gt": 0.1,
    "graphiteFront": -40, "graphiteLevel": 2.5,
    "graphiteR": 3.0, "hole": 21,
    "fan": 48, "fh": 7, "blades": 33,
    "x": 100, "z": -64, "fanLevel": 7.0,
    "fanWall": 0.75, "fanFloor": 0.6,
    "fanCover": 0.5, "fanRing": 3.0,
    "fanWrap": 5.0, "ductLip": 1.75,
    "ductStart": 16.0,
    "bladeT": 0.65, "bladeL": 15.0, "bladeH": 5.0,
    "bladeOffsetX": 4.0, "bladeOffsetY": -14.7,
    "bladeR": 0.12,
    "hubR": 8.0, "hubH": 6.0, "hubFlangeR": 9.3,
    "hubFlangeT": 0.25, "hubClear": 0.04,
    "shaftR": 1.5, "shaftSeatR": 2.5,
    "shaftSeatT": 0.1, "capR": 4.0, "capT": 0.4,
    "grillePitch": 2.35, "grilleWidth": 1.7,
    "grilleMargin": 0.1, "motorPocketClear": 0.25,
    "sealInset": 0.4,
    "earX": 23, "earY": 12,
    "earW": 8.0, "earD": 7.0, "earT": 1.0,
    "earLevel": 5.0, "earR": 1.2,
    "screwX": 24, "screwD": 2.0,
    "screwHole": 2.2, "screwHeadD": 3.6,
    "screwHeadH": 1.4, "screwLength": 2.6,
    "screwCboreD": 3.9, "screwCboreDepth": 0.2,
    "socketD": 1.73, "socketDepth": 0.6,
    "bossR": 2.25,
    "D": 6.0, "H": 2.0, "wall": 0.3,
    "tubeLevel": 8.0, "bendR": 12.0, "pipeRunX": 58.0,
    "fw": 60, "fd": 10, "ft": 0.10, "gap": 0.35,
    "finSourceZ": -95, "finLevel": 7.0,
    "cu": 8.96, "gr": 2.1, "fill": 0.5,
    "steelDensity": 7.90, "alDensity": 2.70,
    "brassDensity": 8.50, "polymerDensity": 1.40,
    "rubberDensity": 1.15, "packageDensity": 2.33,
    "liquidMetalDensity": 6.44, "pasteDensity": 2.50,
    "amb": 25, "cfm": 2.6, "ref": 5600, "cf": 0.000472,
    "rho": 1.16, "cp": 1005, "h": 45, "j": 0.0065,
    "rc": 0.02, "rg": 0.06, "rv": 0.08, "rp": 0.05,
    "L": 18, "k": 28, "limit": 95,
    "quietRPM": 2800, "quietCPU": 28, "quietGPU": 35,
    "balancedRPM": 4200, "balancedCPU": 28, "balancedGPU": 35,
    "performanceRPM": 5600, "performanceCPU": 45, "performanceGPU": 60,
    "mode": "Performance",
}

NAME = "14-in Ultrabook Dual-Fan Module"
DENSITY = P["cu"]
PARTS = {}
MATERIALS = {}
DENSITIES = {}
PART_GROUPS = {}

pi = math.pi
eps = 0.08
fan_y = -P["z"]
fin_y = -P["finSourceZ"]
vc_y = -P["vcSourceZ"]
chip_y = -P["chipSourceZ"]
fan_r = P["fan"] / 2
fin_pitch = P["ft"] + P["gap"]
fin_count = int(math.floor(P["fw"] / fin_pitch))
fin_bottom = P["finLevel"] - P["max"] / 2
fin_top = P["finLevel"] + P["max"] / 2
graphite_top = P["graphiteLevel"] + P["gt"]
vc_bottom = P["vcLevel"] - P["vcT"] / 2
vc_top = P["vcLevel"] + P["vcT"] / 2
tim_bottom = vc_bottom - P["tim"]
pkg_bottom = tim_bottom - P["pkg"]

assert abs(fin_bottom - P["graphiteLevel"]) < 1e-7
assert fin_top - P["graphiteLevel"] <= P["max"] + 1e-7
assert P["gw"] <= P["spaceX"]
assert fin_y + P["fd"] / 2 <= P["spaceY"] / 2 + 1e-7
assert abs(P["tubeLevel"] - P["H"] / 2 - vc_top) < 1e-7


def register(name, shape, material, density, group):
    PARTS[name] = shape
    MATERIALS[name] = material
    DENSITIES[name] = density
    PART_GROUPS.setdefault(group, []).append(name)


def compound(shapes):
    return cq.Compound.makeCompound(shapes)


def rounded_plate(w, d, h, bottom, radius):
    obj = cq.Workplane("XY").box(w, d, h)
    obj = obj.edges("|Z").fillet(radius)
    return obj.translate((0, 0, bottom + h / 2))


def soft_chamfer(obj, face, size):
    for amount in (size, size / 2, size / 4):
        try:
            return obj.faces(face).edges("not %CIRCLE").chamfer(amount)
        except Exception:
            continue
    return obj


def turned(profile):
    return (
        cq.Workplane("XZ")
        .polyline(profile)
        .close()
        .revolve(360, (0, 0), (0, 1))
    )


# The graphite sheet sits inside the bottom case. The air inlets are coaxial with the two fans.
graphite_y = P["graphiteFront"] + P["gd"] / 2
graphite = rounded_plate(
    P["gw"], P["gd"], P["gt"],
    P["graphiteLevel"], P["graphiteR"]
).translate((0, graphite_y, 0))

intake_tools = [
    cq.Solid.makeCylinder(
        P["hole"], P["gt"] + 2 * eps,
        (side * P["x"], fan_y, P["graphiteLevel"] - eps)
    )
    for side in (-1, 1)
]
graphite = graphite.cut(compound(intake_tools))
register("Bottom Case Graphite Sheet", graphite.val(), "polymer", P["gr"], 1)


# The two heat source packages have separate thermal interface materials.
for side, w, d, package_name, tim_name, group in (
    (-1, P["cpuW"], P["cpuD"], "Processor Package", "Liquid Metal Layer", 3),
    (1, P["gpuW"], P["gpuD"], "Discrete GPU Package", "Discrete GPU Thermal Paste", 8),
):
    cx = side * P["chipX"]
    package = rounded_plate(w, d, P["pkg"], pkg_bottom, P["pkgR"])
    package = soft_chamfer(package, "<Z", 0.10)
    package = package.translate((cx, chip_y, 0))

    tim = rounded_plate(
        w - 2 * P["timInset"],
        d - 2 * P["timInset"],
        P["tim"], tim_bottom, P["timR"]
    ).translate((cx, chip_y, 0))

    register(package_name, package.val(), "pcb", P["packageDensity"], group)
    register(
        tim_name, tim.val(),
        "steel" if side < 0 else "polymerLight",
        P["liquidMetalDensity"] if side < 0 else P["pasteDensity"],
        group + 1
    )


# The copper vapor chamber has two copper skins, a perimeter seal and internal support posts.
# The vapor cavity height is derived from the solid volume fraction. Mass is no longer estimated using a solid copper block.
vw, vd, vt = P["vcW"], P["vcD"], P["vcT"]
rim = P["vcRim"]
inner_w, inner_d = vw - 2 * rim, vd - 2 * rim
inner_r = P["vcR"] - rim
post_points = [
    (
        (i - (P["postNX"] - 1) / 2) * P["postPitchX"],
        (j - (P["postNY"] - 1) / 2) * P["postPitchY"]
    )
    for i in range(P["postNX"])
    for j in range(P["postNY"])
]

outer_area = vw * vd - (4 - pi) * P["vcR"] ** 2
inner_area = inner_w * inner_d - (4 - pi) * inner_r ** 2
void_area = inner_area - len(post_points) * pi * P["postR"] ** 2
vapor_h = (1 - P["fill"]) * outer_area * vt / void_area
skin_t = (vt - vapor_h) / 2
assert skin_t > P["vcBevel"] and inner_r > 0

vc_base = rounded_plate(
    vw, vd, vt - skin_t, vc_bottom, P["vcR"]
)
vc_base = soft_chamfer(vc_base, "<Z", P["vcBevel"])

cavity_bottom = vc_bottom + skin_t
cavity_tool = rounded_plate(
    inner_w, inner_d, vapor_h + eps,
    cavity_bottom, inner_r
)
pillar_tools = [
    cq.Solid.makeCylinder(
        P["postR"], vapor_h + 3 * eps,
        (px, py, cavity_bottom - eps)
    )
    for px, py in post_points
]
cavity_tool = cavity_tool.cut(compound(pillar_tools))
vc_base = vc_base.cut(cavity_tool).translate((0, vc_y, 0))

vc_lid = rounded_plate(
    vw, vd, skin_t, vc_top - skin_t, P["vcR"]
)
vc_lid = soft_chamfer(vc_lid, ">Z", P["vcBevel"])
vc_lid = vc_lid.translate((0, vc_y, 0))

register("Vapor Chamber Lower Shell", vc_base.val(), "copper", P["cu"], 2)
register("Vapor Chamber Upper Cover", vc_lid.val(), "copper", P["cu"], 2)


# The flattened copper heat pipes have an obround cross section that retains the outer circumference of the original round tube.
# Two quarter-circle bends pass through the two respective corner regions of the original path.
# The ends extend through the entire fin stack to provide a physical thermal contact surface on every fin.
pipe_width = P["H"] + pi * (P["D"] - P["H"]) / 2
bend = P["bendR"]
pipe_x = P["pipeRunX"]
pipe_z = P["tubeLevel"]
pipe_start = P["chipX"]
pipe_first_end = pipe_x - bend
pipe_middle_start = chip_y + bend
pipe_middle_end = fin_y - bend
pipe_last_start = pipe_x + bend
pipe_end = P["x"] + P["fw"] / 2

assert pipe_first_end > pipe_start
assert pipe_middle_end > pipe_middle_start
assert pipe_last_start <= P["x"] - P["fw"] / 2 + 1e-7
assert pipe_width < P["fd"]
assert P["H"] > 2 * P["wall"]
assert bend > pipe_width / 2


def pipe_envelope(inset):
    width = pipe_width - 2 * inset
    height = P["H"] - 2 * inset
    x0 = pipe_start + inset
    x1 = pipe_end - inset

    first = (
        cq.Workplane("YZ", origin=(x0, chip_y, pipe_z))
        .slot2D(width, height)
        .extrude(pipe_first_end - x0)
    )

    elbow_a = (
        cq.Workplane("YZ", origin=(pipe_first_end, chip_y, pipe_z))
        .slot2D(width, height)
        .revolve(90, (bend, 0), (bend, 1))
    )

    middle = (
        cq.Workplane("YZ")
        .slot2D(width, height)
        .extrude(pipe_middle_end - pipe_middle_start)
        .rotate((0, 0, 0), (0, 0, 1), 90)
        .translate((pipe_x, pipe_middle_start, pipe_z))
    )

    elbow_b = (
        cq.Workplane("YZ", origin=(pipe_last_start, fin_y, pipe_z))
        .slot2D(width, height)
        .revolve(90, (-bend, 0), (-bend, 1))
    )

    last = (
        cq.Workplane("YZ", origin=(pipe_last_start, fin_y, pipe_z))
        .slot2D(width, height)
        .extrude(x1 - pipe_last_start)
    )

    return first.union(elbow_a).union(middle).union(elbow_b).union(last)


pipe_outer = pipe_envelope(0.0)
pipe_inner = pipe_envelope(P["wall"])
right_pipe = pipe_outer.cut(pipe_inner)
left_pipe = right_pipe.rotate(
    (0, 0, pipe_z), (0, 1, pipe_z), 180
)

register("Left Sintered Copper Heat Pipe", left_pipe.val(), "copper", P["cu"], 5)
register("Right Sintered Copper Heat Pipe", right_pipe.val(), "copper", P["cu"], 10)


# The obround pipe hole is cut once in the prototype fin before the fin is replicated to form the full array.
fin_blank = cq.Workplane("XY").box(P["ft"], P["fd"], P["max"])
fin_hole = (
    cq.Workplane(
        "YZ",
        origin=(-P["ft"] / 2 - eps, 0, pipe_z - P["finLevel"])
    )
    .slot2D(pipe_width, P["H"])
    .extrude(P["ft"] + 2 * eps)
)
single_fin = fin_blank.cut(fin_hole).val()

for side, label, group in ((-1, "Left", 6), (1, "Right", 11)):
    fins = [
        single_fin.translate((
            side * P["x"] + (j - (fin_count - 1) / 2) * fin_pitch,
            fin_y, P["finLevel"]
        ))
        for j in range(fin_count)
    ]
    register(label + "Copper Fin Stack", compound(fins), "copper", P["cu"], group)


# In the local fan coordinate system, the axis passes through the origin and the vertical coordinate retains the assembly height.
# The diffuser outlets of both volutes face the hinge side, in the positive Y direction.
fan_low = P["fanLevel"] - P["fh"] / 2
fan_high = P["fanLevel"] + P["fh"] / 2
floor_top = fan_low + P["fanFloor"]
cover_bottom = fan_high - P["fanCover"]
wall_h = cover_bottom - floor_top
inner_fan_r = fan_r - P["fanWall"]

exit_y = fin_y - P["fd"] / 2 - fan_y
exit_half_w = P["fw"] / 2
inner_exit_half_w = exit_half_w - P["ductLip"]
half_opening = pi - P["fanWrap"] / 2
throat_x = inner_fan_r * math.sin(half_opening)
throat_y = inner_fan_r * math.cos(half_opening)
duct_slope = (inner_exit_half_w - throat_x) / (exit_y - throat_y)

assert exit_y > fan_r
assert fan_low > graphite_top
assert fan_high < fin_top
assert wall_h > 0


def fan_outline(radius, outlet_half, bottom, height, overrun):
    start_y = P["ductStart"]
    start_x = outlet_half + (start_y - exit_y) * duct_slope
    end_y = exit_y + overrun
    end_x = outlet_half + overrun * duct_slope

    disc = (
        cq.Workplane("XY", origin=(0, 0, bottom))
        .circle(radius)
        .extrude(height)
    )
    diffuser = (
        cq.Workplane("XY", origin=(0, 0, bottom))
        .polyline([
            (-start_x, start_y),
            (start_x, start_y),
            (end_x, end_y),
            (-end_x, end_y)
        ])
        .close()
        .extrude(height)
    )
    return disc.union(diffuser)


housing_outer = fan_outline(
    fan_r, exit_half_w, floor_top, wall_h, 0
)
housing_inner = fan_outline(
    inner_fan_r, inner_exit_half_w,
    floor_top - eps, wall_h + 2 * eps, eps
)

# The obround through-slots in the lower cover inlet grille clear the motor bearing seat.
floor_plate = fan_outline(
    fan_r, exit_half_w, fan_low, P["fanFloor"], 0
)

hub_low = P["fanLevel"] - P["hubH"] / 2
hub_high = P["fanLevel"] + P["hubH"] / 2
seat_z = hub_low - P["shaftSeatT"]
pocket_r = P["hubR"] + P["motorPocketClear"]

slot_w = P["grilleWidth"]
slot_pitch = P["grillePitch"]
slot_outer_r = P["hole"] - slot_w / 2 - P["grilleMargin"]
slot_inner_r = pocket_r + slot_w / 2 + 0.25
slot_rows = int(math.floor(slot_outer_r / slot_pitch))

grille_tools = []
for row in range(-slot_rows, slot_rows + 1):
    yy = row * slot_pitch
    xo = math.sqrt(slot_outer_r ** 2 - yy ** 2)
    if abs(yy) < slot_inner_r:
        xi = math.sqrt(slot_inner_r ** 2 - yy ** 2)
        sections = [(-xo, -xi), (xi, xo)]
    else:
        sections = [(-xo, xo)]

    for xa, xb in sections:
        if xb - xa > 0.2:
            slot = (
                cq.Workplane(
                    "XY",
                    origin=((xa + xb) / 2, yy, fan_low - eps)
                )
                .slot2D(xb - xa + slot_w, slot_w)
                .extrude(P["fanFloor"] + 2 * eps)
            )
            grille_tools.append(slot.val())

grille_tools.append(
    cq.Solid.makeCylinder(
        pocket_r, floor_top - seat_z + eps, (0, 0, seat_z)
    )
)
floor_plate = floor_plate.cut(compound(grille_tools))

# The upper cover ring retains a central opening for viewing the impeller.
fan_cover = fan_outline(
    fan_r, exit_half_w, cover_bottom, P["fanCover"], 0
)
cover_opening = cq.Solid.makeCylinder(
    fan_r - P["fanRing"], P["fanCover"] + 2 * eps,
    (0, 0, cover_bottom - eps)
)
fan_cover = fan_cover.cut(cover_opening)

# The inlet seal connects the graphite sheet to the fan lower cover to prevent lateral bypass airflow.
seal = (
    cq.Workplane("XY", origin=(0, 0, graphite_top))
    .circle(fan_r - P["sealInset"])
    .circle(P["hole"])
    .extrude(fan_low - graphite_top)
)

# The motor hub is a revolved solid with a support flange, a central shaft bore and modeled end-face chamfers.
blade_low = P["fanLevel"] - P["bladeH"] / 2
blade_high = P["fanLevel"] + P["bladeH"] / 2
flange_low = blade_low - P["hubFlangeT"]
hub_r = P["hubR"]
hub_bore = P["shaftR"] + P["hubClear"]
flange_r = P["hubFlangeR"]

motor_hub = turned([
    (hub_bore, hub_low),
    (hub_r - 0.25, hub_low),
    (hub_r, hub_low + 0.20),
    (hub_r, flange_low),
    (flange_r - 0.10, flange_low),
    (flange_r, flange_low + 0.10),
    (flange_r, blade_low),
    (hub_r, blade_low),
    (hub_r, hub_high - 0.4),
    (hub_r - 0.4, hub_high),
    (hub_bore, hub_high)
])

# The lower end of the stepped spindle seats in the motor mount. A chamfered retaining cap fits at the top.
shaft = turned([
    (0, seat_z),
    (P["shaftSeatR"], seat_z),
    (P["shaftSeatR"], hub_low),
    (P["shaftR"], hub_low),
    (P["shaftR"], hub_high),
    (P["capR"] - 0.10, hub_high),
    (P["capR"], hub_high + 0.10),
    (P["capR"], hub_high + P["capT"] - 0.10),
    (P["capR"] - 0.10, hub_high + P["capT"]),
    (0, hub_high + P["capT"])
])

# Blade positions and polar angles follow the original model rotation about the vertical axis.
# The base of each blade contacts the hub flange. The replicated blades are not individually merged.
blade_base = (
    cq.Workplane("XY")
    .box(P["bladeT"], P["bladeL"], P["bladeH"])
    .edges("|Z").fillet(P["bladeR"])
    .translate((
        P["bladeOffsetX"],
        P["bladeOffsetY"],
        P["fanLevel"]
    ))
).val()

blade_set = compound([
    blade_base.rotate(
        (0, 0, 0), (0, 0, 1), 360 * j / P["blades"]
    )
    for j in range(P["blades"])
])

assert blade_low > floor_top
assert blade_high < cover_bottom
assert math.sqrt(
    (abs(P["bladeOffsetX"]) + P["bladeT"] / 2) ** 2
    + (abs(P["bladeOffsetY"]) + P["bladeL"] / 2) ** 2
) < inner_fan_r

# The mounting lugs have small standard through-holes and counterbores. The screw heads seat on the counterbore floors.
ear_bottom = P["earLevel"] - P["earT"] / 2
ear_top = P["earLevel"] + P["earT"] / 2
screw_seat = ear_top - P["screwCboreDepth"]
screw_bottom = screw_seat - P["screwLength"]
screw_top = screw_seat + P["screwHeadH"]
screw_r = P["screwD"] / 2
head_r = P["screwHeadD"] / 2

assert screw_bottom >= graphite_top
assert screw_seat < ear_top
assert P["screwCboreD"] > P["screwHeadD"]
assert P["screwHole"] > P["screwD"]

screw = turned([
    (0, screw_bottom),
    (screw_r - 0.15, screw_bottom),
    (screw_r, screw_bottom + 0.15),
    (screw_r, screw_seat),
    (head_r - 0.10, screw_seat),
    (head_r, screw_seat + 0.10),
    (head_r, screw_top - 0.20),
    (head_r - 0.20, screw_top),
    (0, screw_top)
])

socket_tool = (
    cq.Workplane("XY", origin=(0, 0, screw_top - P["socketDepth"]))
    .polygon(6, P["socketD"])
    .extrude(P["socketDepth"] + eps)
)
screw = screw.cut(socket_tool)

# The brass mounting inserts sit flush against the top of the graphite sheet and the underside of the mounting lugs.
boss = turned([
    (screw_r, graphite_top),
    (P["bossR"] - 0.15, graphite_top),
    (P["bossR"], graphite_top + 0.15),
    (P["bossR"], ear_bottom - 0.15),
    (P["bossR"] - 0.15, ear_bottom),
    (screw_r, ear_bottom)
])

for side, label, group in ((-1, "Left", 7), (1, "Right", 12)):
    fan_x = side * P["x"]
    offset = (fan_x, fan_y, 0)

    ear = (
        cq.Workplane("XY")
        .box(P["earW"], P["earD"], P["earT"])
        .edges("|Z").fillet(P["earR"])
    )
    ear = (
        ear.faces(">Z").workplane()
        .pushPoints([(side * (P["screwX"] - P["earX"]), 0)])
        .cboreHole(
            P["screwHole"], P["screwCboreD"],
            P["screwCboreDepth"], P["earT"] + eps
        )
    )

    ears = compound([
        ear.val().translate((
            side * P["earX"], direction * P["earY"], P["earLevel"]
        ))
        for direction in (-1, 1)
    ])

    housing = housing_outer.union(ears).cut(housing_inner)
    housing = housing.translate(offset)

    screw_pair = compound([
        screw.val().translate((
            fan_x + side * P["screwX"],
            fan_y + direction * P["earY"], 0
        ))
        for direction in (-1, 1)
    ])

    boss_pair = compound([
        boss.val().translate((
            fan_x + side * P["screwX"],
            fan_y + direction * P["earY"], 0
        ))
        for direction in (-1, 1)
    ])

    register(
        label + "Fan Volute", housing.val(),
        "polymer", P["polymerDensity"], group
    )
    register(
        label + "Inlet Grille", floor_plate.val().translate(offset),
        "steelDark", P["steelDensity"], group
    )
    register(
        label + "Fan Upper Cover", fan_cover.val().translate(offset),
        "steelDark", P["steelDensity"], group
    )
    register(
        label + "Impeller Blade", blade_set.translate(offset),
        "polymer", P["polymerDensity"], group
    )
    register(
        label + "Motor Hub", motor_hub.val().translate(offset),
        "steelDark", P["steelDensity"], group
    )
    register(
        label + "Fan Spindle", shaft.val().translate(offset),
        "aluminum", P["alDensity"], group
    )
    register(
        label + "Inlet Seal Ring", seal.val().translate(offset),
        "rubber", P["rubberDensity"], group
    )
    register(
        label + "Mounting Insert", boss_pair,
        "brass", P["brassDensity"], group
    )
    register(
        label + "Retaining Screw", screw_pair,
        "steel", P["steelDensity"], group
    )


# The assembly contains 29 named parts, with separate solids and mating faces retained for different materials.
result = compound(list(PARTS.values()))


# Numbered hotspots and staged explanations are stored as metadata. No marker geometry is generated that would affect solid mass.
STAGES = [
    {
        "title": "Chip Heat Conduction",
        "text": "The processor transfers heat to the vapor chamber through liquid metal and the discrete GPU through thermal paste."
    },
    {
        "title": "Vapor Chamber and Pipe Spreading",
        "text": "The vapor chamber spreads heat from both sources. Two flattened heat pipes carry it to the left and right fin stacks."
    },
    {
        "title": "Fin Convection",
        "text": "The heat pipes pass through the copper fin stacks and release heat to the airflow through the closely spaced heat transfer surfaces on both sides of each fin."
    },
    {
        "title": "Fan Exhaust",
        "text": "Cool air enters through the bottom grille, passes through the centrifugal impeller and diffuser duct, and exits on the hinge side."
    }
]

HOTSPOTS = [
    {"n": 1, "label": "Bottom Case Graphite Sheet", "position": (0, -23, 15), "stage": 1},
    {"n": 2, "label": "Copper Vapor Chamber", "position": (0, 76, 15), "stage": 1},
    {"n": 3, "label": "Processor Package", "position": (-25, 40, 15), "stage": 0},
    {"n": 4, "label": "Liquid Metal", "position": (-25, 62, 15), "stage": 0},
    {"n": 5, "label": "Left Sintered Heat Pipe", "position": (-58, 74, 15), "stage": 1},
    {"n": 6, "label": "Left Copper Fin Stack", "position": (-100, 95, 15), "stage": 2},
    {"n": 7, "label": "Left Centrifugal Fan", "position": (-100, 58, 15), "stage": 3},
    {"n": 8, "label": "Discrete GPU Package", "position": (25, 40, 15), "stage": 0},
    {"n": 9, "label": "Thermal Paste", "position": (25, 62, 15), "stage": 0},
    {"n": 10, "label": "Right Sintered Heat Pipe", "position": (58, 74, 15), "stage": 1},
    {"n": 11, "label": "Right Copper Fin Stack", "position": (100, 95, 15), "stage": 2},
    {"n": 12, "label": "Right Centrifugal Fan", "position": (100, 58, 15), "stage": 3},
]

for hotspot in HOTSPOTS:
    hotspot["parts"] = PART_GROUPS[hotspot["n"]]

AIR_PATHS = [
    {
        "label": label + "Air Duct",
        "points": [
            (side * P["x"], fan_y, 0.2),
            (side * P["x"], fan_y, 6),
            (side * P["x"], 74, 10),
            (side * P["x"], 86, 8),
            (side * P["x"], fin_y, 8),
            (side * P["x"], 105, 11)
        ]
    }
    for side, label in ((-1, "Left"), (1, "Right"))
]


# The operating thermal network uses the same lumped empirical parameters as the visualization frontend.
# The net fin area after subtracting the pipe holes and the corresponding temperature sensitivity are also calculated.
# The shared air-side thermal resistance is loaded with the combined power of both heat sources. Each interface branch is loaded with its respective source power.
fin_gross_cm2 = 4 * fin_count * P["fd"] * P["max"] / 100
pipe_section_area = (
    (pipe_width - P["H"]) * P["H"]
    + pi * P["H"] ** 2 / 4
)
fin_net_cm2 = (
    4 * fin_count
    * (P["fd"] * P["max"] - pipe_section_area) / 100
)

MODE_INPUTS = {
    "Quiet": (P["quietRPM"], P["quietCPU"], P["quietGPU"]),
    "Balanced": (P["balancedRPM"], P["balancedCPU"], P["balancedGPU"]),
    "Performance": (
        P["performanceRPM"],
        P["performanceCPU"],
        P["performanceGPU"]
    )
}


def solve_mode(rpm, cpu_power, gpu_power):
    total_power = cpu_power + gpu_power
    flow_cfm = 2 * P["cfm"] * rpm / P["ref"]
    flow_m3s = flow_cfm * P["cf"]
    air_rise = total_power / (P["rho"] * P["cp"] * flow_m3s)
    h_conv = P["h"] + P["j"] * rpm

    r_fin = 10000 / (h_conv * fin_gross_cm2)
    r_fin_net = 10000 / (h_conv * fin_net_cm2)
    r_pipe = P["rp"] / 2
    r_cpu_branch = P["rc"] + P["rv"] + r_pipe
    r_gpu_branch = P["rg"] + P["rv"] + r_pipe

    sink_temp = P["amb"] + air_rise / 2 + total_power * r_fin
    cpu_temp = sink_temp + cpu_power * r_cpu_branch
    gpu_temp = sink_temp + gpu_power * r_gpu_branch
    cpu_net_temp = cpu_temp + total_power * (r_fin_net - r_fin)
    noise = P["L"] + P["k"] * math.log10(rpm / 1000)

    return {
        "rpm": rpm,
        "cpuPower": cpu_power,
        "gpuPower": gpu_power,
        "totalPower": total_power,
        "flowCFM": flow_cfm,
        "flowLPM": flow_m3s * 60000,
        "hConv": h_conv,
        "airRise": air_rise,
        "exhaustTemp": P["amb"] + air_rise,
        "rTimCPU": P["rc"],
        "rTimGPU": P["rg"],
        "rVapor": P["rv"],
        "rPipe": r_pipe,
        "rFinAir": r_fin,
        "rFinAirNet": r_fin_net,
        "rCPUChain": r_cpu_branch + r_fin,
        "rGPUChain": r_gpu_branch + r_fin,
        "rMeanAir": 1 / (2 * P["rho"] * P["cp"] * flow_m3s),
        "cpuTemp": cpu_temp,
        "gpuTemp": gpu_temp,
        "cpuNetTemp": cpu_net_temp,
        "noiseDBA": noise,
        "overLimit": max(cpu_temp, gpu_temp) > P["limit"]
    }


OPERATING_POINTS = {
    name: solve_mode(*inputs)
    for name, inputs in MODE_INPUTS.items()
}


def select_mode(name):
    active = OPERATING_POINTS[name]
    P["mode"] = name

    for path in AIR_PATHS:
        path["flowLPM"] = active["flowLPM"] / 2

    metrics = [
        {
            "label": "Two-Sided Fin Heat Transfer Area",
            "value": round(fin_gross_cm2, 2),
            "unit": "cm²",
            "note": (
                f"Per stack:{fin_count}fins, clear fin spacing{P['gap']:.2f}mm;"
                f"Net two-sided area less pipe holes{fin_net_cm2:.2f}cm²"
            )
        },
        {
            "label": name + "mode processor thermal resistance chain",
            "value": round(active["rCPUChain"], 3),
            "unit": "K/W",
            "note": (
                f"Interface{active['rTimCPU']:.3f}→Vapor chamber{active['rVapor']:.3f}"
                f"→Two parallel heat pipes{active['rPipe']:.3f}"
                f"→Fins to air{active['rFinAir']:.3f}; "
                f"Additional mean air temperature rise resistance{active['rMeanAir']:.3f} K/W"
            )
        }
    ]

    for mode_name, data in OPERATING_POINTS.items():
        status = "Temperature limit exceeded" if data["overLimit"] else "Temperature limit not exceeded"
        metrics.append({
            "label": mode_name + "mode processor junction temperature",
            "value": round(data["cpuTemp"], 2),
            "unit": "℃",
            "note": (
                f"{data['rpm']} rpm, "
                f"{data['cpuPower']}+{data['gpuPower']} W, "
                f"Dual Fans{data['flowCFM']:.2f} CFM, "
                f"Noise{data['noiseDBA']:.2f} dBA; "
                f"Thermal Resistance Chain{data['rCPUChain']:.3f} K/W, "
                f"Discrete GPU{data['gpuTemp']:.2f}℃, "
                f"Exhaust Air{data['exhaustTemp']:.2f}℃; "
                f"Processor estimate based on net fin area{data['cpuNetTemp']:.2f}℃. "
                f"Ambient{P['amb']}°C, lumped estimate,{status}"
            )
        })

    return active, metrics


ACTIVE_MODE, METRICS = select_mode(P["mode"])
