import cadquery as cq
import math

P = {
    "w": 312.0, "d": 217.0, "r": 8.0,
    "t": 0.8, "h": 6.5, "f": 1.0,
    "a": 10.0, "g": 3.0, "lip": 0.4,
    "b": 0.8, "k": 2.0, "s": 45.0,
    "u": 2.25, "v": 3.5, "p": 0.8, "angle": 1.0,
    "stud1": 100.0, "stud2": 115.0, "stud3": 130.0,
    "edge": 12.0, "bossChamfer": 0.5, "pilotChamfer": 0.18,
    "pinX": 100.0, "pinY": 60.0, "pinR": 5.0,
    "m": 150.0, "l": 250.0, "open": 120.0, "push": 15.0,
    "ms": 800, "ref": 420.0, "view": "open",
    "gateHalf": 55.0, "gateNeckHalf": 10.0,
    "gateLength": 80.0, "gateDepth": 4.0,
    "sprueDia": 24.0, "runnerLength": 20.0,
    "gateTip": 0.55, "sprueSeat": 4.0,
    "ventPitch": 72.0, "overflowWidth": 28.0,
    "overflowLength": 20.0, "ventWidth": 5.0,
    "ventLength": 80.0, "overflowDepth": 2.5,
    "overflowRadius": 3.0, "overflowBridge": 5.0,
    "bridgeWidth": 14.0, "bridgeDepth": 0.45,
    "riserThickness": 0.9, "ventDepth": 0.12,
    "ventRelief": 0.8,
    "fixedThickness": 100.0, "ejectPlateThickness": 20.0,
    "ejectClearance": 20.0, "ejectPlateMargin": 30.0,
    "frameStep": 10.0, "edgeReserve": 15.0,
    "frameRadius": 5.0, "frameChamfer": 0.8,
    "mountInset": 24.0, "mountDia": 9.0,
    "mountCounterDia": 16.0, "mountCounterDepth": 9.0,
    "guideInsetX": 44.0, "guideInsetY": 85.0,
    "guideR": 12.0, "guideHeadR": 16.0,
    "guideHeadHeight": 7.0, "guideProjection": 78.0,
    "bushR": 16.0, "bushHeadR": 19.0,
    "bushHeadHeight": 6.0, "fit": 0.04,
    "pinHeadR": 8.0, "pinHeadHeight": 5.0,
    "slotLength": 90.0, "slotWidth": 12.0,
    "slotDepth": 4.0, "slotInset": 30.0,
    "labelWidth": 76.0, "labelDepth": 24.0,
    "labelRecess": 0.3,
    "toolOverlap": 0.3,
    "mg": 1.81, "pc": 1.40, "steel": 7.90,
    "q": 1.25, "mpa": 60.0, "sf": 1.2,
    "cycle": 45.0, "eff": 0.85, "hours": 8.0,
    "price": 28.0, "run": 0.35, "re": 0.4,
    "cavities": 1
}

DENSITY = P["mg"]
NAME = "14″ Mg Display A-Cover and Die"

# view: open mold opening and ejection; closed mold closed; product finished product only
mode = P["view"]
assert mode in ("open", "closed", "product")

W, D, R = P["w"], P["d"], P["r"]
T, H, F = P["t"], P["h"], P["f"]
ZP = T + H
A = P["a"]
B, K, S = P["b"], P["k"], P["s"]
slope = math.tan(math.radians(P["angle"]))
eps = P["toolOverlap"]
cx = W / 2 - R
cy = D / 2 - R
seamY = D / 2 - A

assert A >= R
assert P["push"] < P["ejectClearance"]
assert B > 2 * K * slope
assert P["open"] > P["push"] + ZP
assert R - F - H * slope - P["g"] - B > 0

def revolve_profile(points, angle=360):
    return (
        cq.Workplane("XZ")
        .polyline(points).close()
        .revolve(angle, (0, 0), (0, 1))
    )

def yz_prism(points, width):
    return (
        cq.Workplane("YZ")
        .polyline(points).close()
        .extrude(width)
        .translate((-width / 2, 0, 0))
    )

def repeat_shape(part, positions):
    return cq.Compound.makeCompound([
        part.translate((x, y, 0)).val() for x, y in positions
    ])

def soft_chamfer(part, selector, size):
    for c in (size, size / 2, size / 4):
        try:
            return part.faces(selector).edges("not %CIRCLE").chamfer(c)
        except Exception:
            continue
    return part

def block(width, depth, z0, height, finish):
    part = (
        cq.Workplane("XY")
        .box(width, depth, height)
        .edges("|Z").fillet(P["frameRadius"])
        .translate((0, 0, z0 + height / 2))
    )
    return soft_chamfer(part, finish, P["frameChamfer"])

# Rounded frustum: two orthogonal tapered wall bands and four exact conical sectors.
# The corner centers remain fixed with height, giving both the outer walls and rounded corners true draft.
def rounded_draft(ax, ay, spec):
    z0, z1, r0, r1 = spec
    assert r0 > 0 and r1 > 0 and z1 > z0
    rail_x = (
        cq.Workplane("XZ")
        .polyline([
            (-ax-r0, z0), (ax+r0, z0),
            (ax+r1, z1), (-ax-r1, z1)
        ]).close().extrude(2 * ay)
        .translate((0, ay, 0))
    )
    rail_y = yz_prism([
        (-ay-r0, z0), (ay+r0, z0),
        (ay+r1, z1), (-ay-r1, z1)
    ], 2 * ax)
    corner = revolve_profile([
        (0, z0), (r0, z0), (r1, z1), (0, z1)
    ], 90)
    corner_shapes = []
    for angle, x, y in (
        (0, ax, ay), (90, -ax, ay),
        (180, -ax, -ay), (270, ax, -ay)
    ):
        corner_shapes.append(
            corner.rotate((0, 0, 0), (0, 0, 1), angle)
            .translate((x, y, 0)).val()
        )
    return rail_x.union(rail_y).union(
        cq.Compound.makeCompound(corner_shapes)
    )

def seam_at(z):
    return seamY + (z - ZP) * slope

# The antenna insert lap joint uses a slope in the same direction to prevent lateral undercuts.
def split_tool(end_y):
    z0 = -1.0
    z1 = ZP + 1.0
    return yz_prism([
        (seam_at(z0), z0), (end_y, z0),
        (end_y, z1), (seam_at(z1), z1)
    ], W + 10.0)

# ---------- Casting outline, wall thickness and display adhesive groove ----------
outer_spec = (0.0, ZP, R - ZP * slope, R)
inner_floor_r = R - F - H * slope
inner_spec = (T, ZP, inner_floor_r, R - F)

lip_outer_r = inner_floor_r - P["g"]
lip_inner_r = lip_outer_r - B
lip_outer_spec = (
    T, T + P["lip"],
    lip_outer_r, lip_outer_r - P["lip"] * slope
)
lip_inner_spec = (
    T, T + P["lip"],
    lip_inner_r, lip_inner_r + P["lip"] * slope
)

exterior = rounded_draft(cx, cy, outer_spec)
interior = rounded_draft(cx, cy, inner_spec)
lip_outer = rounded_draft(cx, cy, lip_outer_spec)
lip_inner = rounded_draft(cx, cy, lip_inner_spec)
adhesive_lip = lip_outer.cut(lip_inner)

# A continuous adhesive groove with a clear width of 3 mm separates the inner flange wall from the inner adhesive dam lip.
tray = exterior.cut(interior).union(adhesive_lip)
antenna_tool = split_tool(D / 2 + 10.0)
metal_tool = split_tool(-D / 2 - 10.0)
plastic_insert = tray.cut(metal_tool)
metal_tray = tray.cut(antenna_tool)

# ---------- Longitudinal and transverse rib arrays ----------
rib_half_x = W / 2 - P["edge"]
rib_half_y = D / 2 - A - P["edge"] / 2
ncol = int((rib_half_x - B) / S)
nrow = int((rib_half_y - B) / S)
rib_xs = [i * S for i in range(-ncol, ncol + 1)]
rib_ys = [i * S for i in range(-nrow, nrow + 1)]

long_ribs = (
    cq.Workplane("XY")
    .pushPoints([(x, 0) for x in rib_xs])
    .rect(B, 2 * rib_half_y)
    .extrude(K, taper=P["angle"])
    .translate((0, 0, T))
)
cross_ribs = (
    cq.Workplane("XY")
    .pushPoints([(0, y) for y in rib_ys])
    .rect(2 * rib_half_x, B)
    .extrude(K, taper=P["angle"])
    .translate((0, 0, T))
)
rib_grid = long_ribs.union(cross_ribs)

# ---------- Two sets of three hinge screw bosses ----------
# The screw bosses run parallel to the core draw direction. The pilot holes end at the inner surface of the main wall without penetrating the cosmetic surface.
stud_x = (P["stud1"], P["stud2"], P["stud3"])
stud_y = -D / 2 + P["edge"]
stud_positions = [
    (sign * x, stud_y) for sign in (-1, 1) for x in stud_x
]

U, V, pilot = P["u"], P["v"], P["p"]
bc, ic = P["bossChamfer"], P["pilotChamfer"]
shoulder_r = U - (V - bc) * slope

boss_blank = revolve_profile([
    (0, T), (U, T),
    (shoulder_r, T + V - bc),
    (shoulder_r - bc, T + V),
    (0, T + V)
])
boss_drill = revolve_profile([
    (0, T - eps), (pilot, T - eps),
    (pilot, T + V - ic),
    (pilot + ic + eps, T + V + eps),
    (0, T + V + eps)
])
boss = boss_blank.cut(boss_drill)
boss_shapes = [
    boss.translate((x, y, 0)).val() for x, y in stud_positions
]
internal_features = cq.Compound.makeCompound(
    [rib_grid.val()] + boss_shapes
)
magnesium_shell = metal_tray.union(internal_features)

# ---------- Mold dimensions and parting datum ----------
# The single-cavity, two-plate mold concept places the fixed half below and the moving half and core above.
step = P["frameStep"]
sprue_y = -D / 2 - P["gateLength"] - P["runnerLength"]
sprue_r = P["sprueDia"] / 2

pocket_start = seamY + P["overflowBridge"]
pocket_end = pocket_start + P["overflowLength"]
vent_end = pocket_end + P["ventLength"]

frame_w = math.ceil(max(
    P["ref"], W + P["m"]
) / step) * step
frame_d = math.ceil(max(
    P["ref"],
    D + P["m"],
    2 * (-sprue_y + sprue_r + P["sprueSeat"] + P["edgeReserve"]),
    2 * (vent_end + P["edgeReserve"])
) / step) * step

fixed_t = P["fixedThickness"]
plate_t = P["ejectPlateThickness"]
back_gap = P["ejectClearance"]
moving_t = P["l"] - fixed_t - plate_t - back_gap
assert moving_t > P["guideProjection"]

fixed_bottom = ZP - fixed_t
moving_top = ZP + moving_t
plate_bottom = moving_top + back_gap
plate_top = plate_bottom + plate_t

mount_positions = [
    (sx * (frame_w / 2 - P["mountInset"]),
     sy * (frame_d / 2 - P["mountInset"]))
    for sx in (-1, 1) for sy in (-1, 1)
]
guide_positions = [
    (sx * (frame_w / 2 - P["guideInsetX"]),
     sy * (frame_d / 2 - P["guideInsetY"]))
    for sx in (-1, 1) for sy in (-1, 1)
]
pin_positions = [
    (sx * P["pinX"], sy * P["pinY"])
    for sx in (-1, 1) for sy in (-1, 1)
]
fit = P["fit"]

def mount_holes(part, face, depth):
    return (
        part.faces(face).workplane()
        .pushPoints(mount_positions)
        .cboreHole(
            P["mountDia"], P["mountCounterDia"],
            P["mountCounterDepth"], depth + 1.0
        )
    )

def handling_slots(z0):
    return (
        cq.Workplane("XY")
        .pushPoints([
            (-frame_w / 2 + P["slotInset"], 0),
            (frame_w / 2 - P["slotInset"], 0)
        ])
        .slot2D(P["slotLength"], P["slotWidth"], 90)
        .extrude(P["slotDepth"] + eps)
        .translate((0, 0, z0))
    )

# ---------- Fixed mold: true cavity matching the outer surface of the magnesium casting ----------
cavity_tool = exterior.cut(antenna_tool)

fixed_die = block(
    frame_w, frame_d, fixed_bottom, fixed_t, "<Z"
)
fixed_die = mount_holes(fixed_die, "<Z", fixed_t)
fixed_die = (
    fixed_die.faces("<Z").workplane()
    .pushPoints(guide_positions)
    .cboreHole(
        2 * (P["guideR"] + fit),
        2 * (P["guideHeadR"] + fit),
        P["guideHeadHeight"], fixed_t + 1.0
    )
)
fixed_die = fixed_die.cut(handling_slots(fixed_bottom - eps))
fixed_die = fixed_die.cut(cavity_tool)

# ---------- Hinge-side fan gate and through bore for sprue bushing ----------
gate_y0 = -D / 2 - P["gateLength"]
gate_y1 = -D / 2 + eps
gate_h = P["gateDepth"]
gate_tip = P["gateTip"]
gate_w = P["gateHalf"]
neck_w = P["gateNeckHalf"]

fan = (
    cq.Workplane("XY")
    .polyline([
        (-gate_w, gate_y1), (gate_w, gate_y1),
        (neck_w, gate_y0), (neck_w, sprue_y),
        (-neck_w, sprue_y), (-neck_w, gate_y0)
    ]).close()
    .extrude(gate_h + eps)
    .translate((0, 0, ZP - gate_h))
)

gate_slope = (gate_h - gate_tip) / (gate_y1 - gate_y0)
fan_floor_tool = yz_prism([
    (gate_y0, ZP - gate_h),
    (gate_y1 + eps, ZP - gate_tip + eps * gate_slope),
    (gate_y1 + eps, ZP - gate_h - 1.0),
    (gate_y0, ZP - gate_h - 1.0)
], 2 * gate_w + 4.0)
fan = fan.cut(fan_floor_tool)

seat = P["sprueSeat"]
so = sprue_r + seat
si = sprue_r - (fixed_t - seat) * slope
sprue = revolve_profile([
    (0, fixed_bottom - 1.0),
    (so, fixed_bottom - 1.0),
    (so, fixed_bottom + seat),
    (si + 0.8, fixed_bottom + seat),
    (si, fixed_bottom + seat + 0.8),
    (sprue_r, ZP),
    (sprue_r, ZP + eps),
    (0, ZP + eps)
]).translate((0, sprue_y, 0))
feed_tool = fan.union(sprue)

# ---------- Four opposite-side overflow channels and stepped vents ----------
# The plastic insert region is excluded from die casting.
# A narrow overflow bridge rises from the end of the flat magnesium panel to the parting surface.
pocket_r = P["overflowRadius"]
pocket_depth = P["overflowDepth"]
pocket_y = (pocket_start + pocket_end) / 2
overflow_pocket = rounded_draft(
    P["overflowWidth"] / 2 - pocket_r,
    P["overflowLength"] / 2 - pocket_r,
    (
        ZP - pocket_depth, ZP,
        pocket_r - pocket_depth * slope, pocket_r
    )
).translate((0, pocket_y, 0))

riser_low = T - P["bridgeDepth"]
riser_h = ZP - riser_low
riser_y0 = seam_at(riser_low) - eps - riser_h * slope
riser_y1 = seamY + P["riserThickness"]

riser = (
    cq.Workplane("XY")
    .rect(P["bridgeWidth"], riser_y1 - riser_y0)
    .extrude(riser_h, taper=P["angle"])
    .rotate((0, 0, 0), (1, 0, 0), 180)
    .translate((0, (riser_y0 + riser_y1) / 2, ZP))
)

bridge_y0 = seamY + P["riserThickness"] / 2
bridge_y1 = pocket_start + 1.0
bridge = (
    cq.Workplane("XY")
    .box(
        P["bridgeWidth"] - 1.0,
        bridge_y1 - bridge_y0,
        P["bridgeDepth"] + eps
    )
    .translate((
        0, (bridge_y0 + bridge_y1) / 2,
        ZP + (eps - P["bridgeDepth"]) / 2
    ))
)

vent = yz_prism([
    (pocket_end - 1.0, ZP - P["ventDepth"]),
    (vent_end, ZP - P["ventDepth"]),
    (vent_end, ZP - P["ventRelief"]),
    (frame_d / 2 + 1.0, ZP - P["ventRelief"]),
    (frame_d / 2 + 1.0, ZP + eps),
    (pocket_end - 1.0, ZP + eps)
], P["ventWidth"])

overflow_unit = overflow_pocket.union(bridge).union(riser).union(vent)
overflow_xs = [(i - 1.5) * P["ventPitch"] for i in range(4)]
flow_tools = cq.Compound.makeCompound(
    [feed_tool.val()] +
    [overflow_unit.translate((x, 0, 0)).val() for x in overflow_xs]
)
fixed_die = fixed_die.cut(flow_tools)

# ---------- Moving mold core ----------
# Subtract the adhesive dam lip, ribs and screw bosses from the inner cavity solid.
# The six remaining slender cylinders form the cores for the screw boss pilot holes.
core = interior.cut(antenna_tool)
core = core.cut(adhesive_lip).cut(internal_features)

moving_die = block(frame_w, frame_d, ZP, moving_t, ">Z")
moving_die = mount_holes(moving_die, ">Z", moving_t)
moving_die = (
    moving_die.faces("<Z").workplane()
    .pushPoints(guide_positions)
    .cboreHole(
        2 * (P["bushR"] + fit),
        2 * (P["bushHeadR"] + fit),
        P["bushHeadHeight"], moving_t + 1.0
    )
)
moving_die = moving_die.cut(
    handling_slots(moving_top - P["slotDepth"])
)
moving_die = moving_die.union(core)

# The ejector pins clear the rib grid and screw bosses, and their tips contact the inner floor of the casting.
pin_holes = (
    cq.Workplane("XY")
    .pushPoints(pin_positions)
    .circle(P["pinR"] + fit)
    .extrude(moving_top - T + 2.0)
    .translate((0, 0, T - 1.0))
)
moving_die = moving_die.cut(pin_holes)

# ---------- Guide pins and shouldered guide bushings ----------
def shouldered_shaft(z0, z1, shaft_r, head_r, head_h, chamfer):
    return revolve_profile([
        (0, z0),
        (head_r - chamfer, z0),
        (head_r, z0 + chamfer),
        (head_r, z0 + head_h),
        (shaft_r, z0 + head_h),
        (shaft_r, z1 - chamfer),
        (shaft_r - chamfer, z1),
        (0, z1)
    ])

guide = shouldered_shaft(
    fixed_bottom, ZP + P["guideProjection"],
    P["guideR"], P["guideHeadR"],
    P["guideHeadHeight"], 0.8
)
guide_group = repeat_shape(guide, guide_positions)

bush_blank = shouldered_shaft(
    ZP, moving_top, P["bushR"], P["bushHeadR"],
    P["bushHeadHeight"], 0.6
)
bush_bore_r = P["guideR"] + fit
bush_bore = revolve_profile([
    (0, ZP - 1.0),
    (bush_bore_r + 0.8, ZP - 1.0),
    (bush_bore_r + 0.8, ZP),
    (bush_bore_r, ZP + 0.8),
    (bush_bore_r, moving_top - 0.8),
    (bush_bore_r + 0.8, moving_top),
    (bush_bore_r + 0.8, moving_top + 1.0),
    (0, moving_top + 1.0)
])
bush = bush_blank.cut(bush_bore)
bush_group = repeat_shape(bush, guide_positions)

# ---------- Ejector plate, counterbores and four ejector pins ----------
plate_w = 2 * (P["pinX"] + P["ejectPlateMargin"])
plate_d = 2 * (P["pinY"] + P["ejectPlateMargin"])
eject_plate = block(plate_w, plate_d, plate_bottom, plate_t, ">Z")

eject_plate = (
    eject_plate.faces(">Z").workplane()
    .pushPoints(pin_positions)
    .cboreHole(
        2 * (P["pinR"] + fit),
        2 * (P["pinHeadR"] + fit),
        P["pinHeadHeight"], plate_t + 1.0
    )
)

plate_slots = (
    cq.Workplane("XY")
    .pushPoints([(0, -P["pinY"]), (0, P["pinY"])])
    .slot2D(P["slotLength"], P["slotWidth"])
    .extrude(P["slotDepth"] + eps)
    .translate((0, 0, plate_top - P["slotDepth"]))
)
plate_label = (
    cq.Workplane("XY")
    .rect(P["labelWidth"], P["labelDepth"])
    .extrude(P["labelRecess"] + eps)
    .translate((0, 0, plate_top - P["labelRecess"]))
)
eject_plate = eject_plate.cut(
    cq.Compound.makeCompound([plate_slots.val(), plate_label.val()])
)

pin_seat_z = plate_top - P["pinHeadHeight"]
eject_pin = revolve_profile([
    (0, T), (P["pinR"], T),
    (P["pinR"], pin_seat_z),
    (P["pinHeadR"], pin_seat_z),
    (P["pinHeadR"], plate_top - 0.6),
    (P["pinHeadR"] - 0.6, plate_top),
    (0, plate_top)
])
eject_pin_group = repeat_shape(eject_pin, pin_positions)

# ---------- Assembly states ----------
# Mold closed: The casting fills the actual cavity, and the plastic part is not installed.
# Mold opening: The moving half rises 120 mm, and the ejector pins move down 15 mm relative to the moving half.
# Finished product: The mold is omitted, leaving only the magnesium casting and antenna insert.
travel = P["open"] if mode == "open" else 0.0
ejection = P["push"] if mode == "open" else 0.0
casting_travel = travel - ejection

PARTS = {}
MATERIALS = {}
DENSITIES = {}

def add_part(name, shape, material, density):
    PARTS[name] = shape
    MATERIALS[name] = material
    DENSITIES[name] = density

add_part(
    "Die-cast magnesium alloy housing",
    magnesium_shell.translate((0, 0, casting_travel)).val(),
    "aluminumCast", P["mg"]
)

if mode != "closed":
    add_part(
        "Plastic antenna insert",
        plastic_insert.translate((0, 0, casting_travel)).val(),
        "polymer", P["pc"]
    )

if mode != "product":
    add_part(
        "Fixed mold cavity plate", fixed_die.val(),
        "steel", P["steel"]
    )
    add_part(
        "Moving mold core plate",
        moving_die.translate((0, 0, travel)).val(),
        "steelDark", P["steel"]
    )
    add_part(
        "Guide pin set", guide_group,
        "steel", P["steel"]
    )
    add_part(
        "Guide bushing set", bush_group.translate((0, 0, travel)),
        "steel", P["steel"]
    )
    add_part(
        "Ejector pin set", eject_pin_group.translate((0, 0, casting_travel)),
        "steel", P["steel"]
    )
    add_part(
        "Ejector plate",
        eject_plate.translate((0, 0, casting_travel)).val(),
        "steelDark", P["steel"]
    )

result = cq.Compound.makeCompound(list(PARTS.values()))

# ---------- Net material calculation for finished product ----------
# The server calculates assembly volume and mass for each solid separately.
# An additional calculation integrates geometric cross-sectional areas to determine net product material usage, excluding the mold.
# The corner radii and partition boundaries vary linearly with height, so the cross-sectional area is a quadratic function.
def band_volume(spec, metal_side):
    z0, z1, r0, r1 = spec
    def section(frac):
        z = z0 + (z1 - z0) * frac
        r = r0 + (r1 - r0) * frac
        width = 2 * (cx + r)
        side = seam_at(z) if metal_side else -seam_at(z)
        depth = cy + r + side
        return width * depth - 2 * (1 - math.pi / 4) * r * r
    return (z1 - z0) * (
        section(0.0) + 4 * section(0.5) + section(1.0)
    ) / 6

def tray_volume(metal_side):
    return (
        band_volume(outer_spec, metal_side)
        - band_volume(inner_spec, metal_side)
        + band_volume(lip_outer_spec, metal_side)
        - band_volume(lip_inner_spec, metal_side)
    )

def rib_section(z):
    width = B - 2 * z * slope
    nx, ny = len(rib_xs), len(rib_ys)
    return (
        nx * width * (2 * rib_half_y - 2 * z * slope)
        + ny * width * (2 * rib_half_x - 2 * z * slope)
        - nx * ny * width * width
    )

rib_volume = K * (
    rib_section(0.0) + 4 * rib_section(K / 2) + rib_section(K)
) / 6

def frustum_volume(height, r0, r1):
    return math.pi * height * (r0*r0 + r0*r1 + r1*r1) / 3

single_boss_volume = (
    frustum_volume(V - bc, U, shoulder_r)
    + frustum_volume(bc, shoulder_r, shoulder_r - bc)
    - math.pi * pilot * pilot * (V - ic)
    - frustum_volume(ic, pilot, pilot + ic)
)

mg_volume = (
    tray_volume(True) + rib_volume
    + len(stud_positions) * single_boss_volume
)
pc_volume = tray_volume(False)
mg_mass = mg_volume * P["mg"] / 1000
pc_mass = pc_volume * P["pc"] / 1000
net_mass = mg_mass + pc_mass

# ---------- Single-cavity die-casting engineering estimates ----------
# The projected area of the magnesium casting excludes the antenna part installed later. The specified multiplier accounts for additional gating and venting area.
full_projection = W * D - (4 - math.pi) * R * R
mg_projection = W * (D - A) - 2 * (1 - math.pi / 4) * R * R
effective_projection = mg_projection * P["q"] * P["cavities"]
clamp_kn = effective_projection * P["mpa"] * P["sf"] / 1000
clamp_tf = clamp_kn / 9.80665

shots_per_shift = math.floor(
    P["hours"] * 3600 * P["eff"] / P["cycle"]
)
pieces_per_shift = shots_per_shift * P["cavities"]

# Gating and venting material is estimated at 35% of the net magnesium casting mass, with 40% reused to offset virgin material.
runner_mass = mg_mass * P["run"]
fresh_mass = mg_mass + runner_mass * (1 - P["re"])
material_cost = fresh_mass / 1000 * P["price"]
closed_stack = fixed_t + moving_t + back_gap + plate_t

METRICS = [
    {
        "label": "Net finished product mass",
        "value": round(net_mass, 2),
        "unit": "g",
        "note": (
            f"Area integration: magnesium alloy{mg_mass:.2f}g,"
            f"Antenna insert{pc_mass:.2f}g; excludes mold, adhesive and coating"
        )
    },
    {
        "label": "Mg casting projected area",
        "value": round(mg_projection / 100, 2),
        "unit": "cm²",
        "note": (
            f"Full A-cover projected area{full_projection/100:.2f}cm²;"
            f"Applying gating and venting factor{P['q']:.2f}gives clamping area"
            f"{effective_projection/100:.2f}cm²"
        )
    },
    {
        "label": "Estimated clamping force",
        "value": round(clamp_kn, 2),
        "unit": "kN",
        "note": (
            f"Specific pressure{P['mpa']:.0f}MPa, safety factor{P['sf']:.1f},"
            f"approx.{clamp_tf:.1f}tf; closed mold base approx."
            f"{frame_w:.0f}×{frame_d:.0f}×{closed_stack:.0f}mm"
        )
    },
    {
        "label": "Estimated single-shift output",
        "value": round(float(pieces_per_shift), 2),
        "unit": "pcs/shift",
        "note": (
            f"Single cavity, per shot{P['cycle']:.0f}s,"
            f"per shift{P['hours']:.0f}h, overall equipment effectiveness"
            f"{P['eff']*100:.0f}%; cycle time not verified by solidification analysis"
        )
    },
    {
        "label": "Magnesium cost per part",
        "value": round(material_cost, 3),
        "unit": "CNY/pc",
        "note": (
            f"Magnesium{P['price']*1000:.0f}CNY/t,"
            f"Gating and venting material as a percentage of net mass{P['run']*100:.0f}%,"
            f"Reuse{P['re']*100:.0f}%, virgin material equivalent{fresh_mass:.2f}g;"
            "excludes plastic parts, machining and mold amortization"
        )
    }
]
