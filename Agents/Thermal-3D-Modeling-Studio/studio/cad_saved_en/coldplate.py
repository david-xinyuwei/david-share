import cadquery as cq
import math

P = {
    "L": 320.0,
    "W": 180.0,
    "H": 12.0,
    "R": 6.0,
    "C": 3.0,
    "n": 6,
    "p": 28.0,
    "u": 136.0,
    "w": 10.0,
    "d": 6.0,
    "minimumWall": 1.5,
    "edgeChamfer": 1.30,
    "X": 148.0,
    "Z": 81.0,
    "q": 3.3,
    "counterRadius": 6.15,
    "counterDepth": 0.30,
    "boltRadius": 3.0,
    "boltHeadDiameter": 10.0,
    "boltHeadHeight": 4.0,
    "washerRadius": 6.0,
    "washerThickness": 1.0,
    "washerBoreRadius": 3.2,
    "washerSeatRadius": 5.15,
    "washerSeatDepth": 0.20,
    "boltChamfer": 0.15,
    "socketAF": 5.0,
    "socketDepth": 2.5,
    "D": 12.0,
    "B": 6.0,
    "F": 4.0,
    "A": 16.0,
    "J": 2.0,
    "k": 0.5,
    "seatInsert": 3.0,
    "pilotRadius": 4.5,
    "plugLength": 22.0,
    "lipStart": 3.0,
    "lipRise": 0.5,
    "lipLand": 2.0,
    "lipHeight": 1.0,
    "grooveStart": 16.0,
    "grooveLength": 1.6,
    "grooveDepth": 0.75,
    "markX": 1.5,
    "markMinor": 0.6,
    "sealX": 16.8,
    "sealMinor": 0.75,
    "tagLength": 38.0,
    "tagWidth": 6.0,
    "tagRadius": 0.4,
    "tagThickness": 0.18,
    "tagDepth": 0.30,
    "barLength": 24.0,
    "barWidth": 0.5,
    "barRadius": 0.1,
    "barHeight": 0.04,
    "gap": 0.04,
    "toolOverrun": 0.10,
    "rho": 2.70,
    "steelDensity": 7.90,
    "polymerDensity": 1.40,
    "rubberDensity": 1.20,
}

NAME = "NEV Pack Al Alloy Cold Plate"
DENSITY = P["rho"]

L, W, H = P["L"], P["W"], P["H"]
C, R = P["C"], P["R"]
n = int(P["n"])
p, u, w, d = P["p"], P["u"], P["w"], P["d"]
r = p / 2.0
eps = P["toolOverrun"]
z_bottom = -H / 2.0
z_top = H / 2.0
z_joint = z_top - C
z_floor = z_joint - d
z_flow = (z_floor + z_joint) / 2.0
ys = [(i - (n - 1) / 2.0) * p for i in range(n)]
port_ys = (ys[0], ys[-1])
mount_pts = [
    (sx * P["X"], sy * P["Z"])
    for sx in (-1, 1)
    for sy in (-1, 1)
]

F, A, J = P["F"], P["A"], P["J"]
insert = P["seatInsert"]
pilot_r = P["pilotRadius"]
plug_r = P["D"] / 2.0
bore_r = P["B"] / 2.0
x_face = -L / 2.0 - F
axis_x = cq.Vector(1, 0, 0)

assert n >= 2 and n % 2 == 0
assert r > w / 2.0
assert abs(z_flow) < 1.0e-7
assert C >= P["minimumWall"]
assert z_floor - z_bottom >= P["minimumWall"]
assert p - w >= P["minimumWall"]
assert L / 2.0 - u - r - w / 2.0 >= P["minimumWall"]
assert W / 2.0 - max(abs(y) for y in ys) - w / 2.0 >= P["minimumWall"]
assert pilot_r - bore_r >= P["minimumWall"]
assert H / 2.0 - pilot_r >= P["minimumWall"]
assert A / 2.0 - J - pilot_r >= P["minimumWall"]
assert plug_r - P["grooveDepth"] - bore_r >= P["minimumWall"]
assert insert > P["edgeChamfer"] + P["k"]
assert F > J
assert P["tagThickness"] + P["barHeight"] <= P["tagDepth"]


def rounded_vertical(part, radius, face=None):
    for factor in (1.0, 0.75, 0.5):
        try:
            source = part if face is None else part.faces(face)
            return source.edges("|Z").fillet(radius * factor)
        except Exception:
            continue
    source = part if face is None else part.faces(face)
    return source.edges("|Z").fillet(radius * 0.25)


def safe_chamfer(part, face, selector, size):
    for factor in (1.0, 0.75, 0.5):
        try:
            return part.faces(face).edges(selector).chamfer(size * factor)
        except Exception:
            continue
    return part.faces(face).edges(selector).chamfer(size * 0.25)


def group_at(shape, positions):
    return cq.Compound.makeCompound(
        [shape.translate(pos) for pos in positions]
    )


def rounded_box(length, width, height, radius, z):
    part = cq.Workplane("XY").box(length, width, height)
    part = rounded_vertical(part, radius)
    return part.translate((0, 0, z))


# The base plate is 9 mm thick and the cover plate is 3 mm thick. The mating faces are in direct contact.
base = cq.Workplane("XY").box(L, W, H - C)
base = rounded_vertical(base, R)
base = safe_chamfer(base, "<Z", "not %CIRCLE", P["edgeChamfer"])
base = base.translate((0, 0, (z_bottom + z_joint) / 2.0))

lid = cq.Workplane("XY").box(L, W, C)
lid = rounded_vertical(lid, R)
lid = safe_chamfer(lid, ">Z", "not %CIRCLE", P["edgeChamfer"])
lid = lid.translate((0, 0, (z_top + z_joint) / 2.0))

# The model includes four through mounting holes and recessed washer seats in the cover plate.
base = (
    base.faces(">Z")
    .workplane()
    .pushPoints(mount_pts)
    .hole(2.0 * P["q"])
)
lid = (
    lid.faces(">Z")
    .workplane()
    .pushPoints(mount_pts)
    .cboreHole(
        2.0 * P["q"],
        2.0 * P["counterRadius"],
        P["counterDepth"],
    )
)

# The weld boss has front fillets and a rear lead-in chamfer.
# The weld boss extends 3 mm into the plate. The same blank is used to cut the matching mounting notch.
seat_length = F + insert
seat_blank = (
    cq.Workplane("XY")
    .box(seat_length, A, H)
    .translate((seat_length / 2.0, 0, 0))
)
seat_blank = rounded_vertical(seat_blank, J, "<X")
seat_blank = safe_chamfer(seat_blank, ">X", "|Z", P["k"])

port_positions = [(x_face, y, z_flow) for y in port_ys]
seat_tools = group_at(seat_blank.val(), port_positions)
base = base.cut(seat_tools)
lid = lid.cut(seat_tools)

# Six straight grooves and five semicircular return bends form a single continuous cutting solid.
# The return bends are formed by revolving a rectangular section with inner and outer radii of 9 and 19 mm, respectively.
channel_top = z_joint + eps
channel_height = channel_top - z_floor
channel_z = (channel_top + z_floor) / 2.0

straight_tools = []
for i, y in enumerate(ys):
    x_start = -L / 2.0 if i in (0, n - 1) else -u
    x_end = u
    straight = (
        cq.Workplane("XY")
        .box(x_end - x_start, w, channel_height)
        .translate(((x_start + x_end) / 2.0, y, channel_z))
    )
    straight_tools.append(straight)

half_turn = (
    cq.Workplane("XZ")
    .polyline([
        (r - w / 2.0, z_floor),
        (r + w / 2.0, z_floor),
        (r + w / 2.0, channel_top),
        (r - w / 2.0, channel_top),
    ])
    .close()
    .revolve(180.0, (0, 0), (0, 1))
)

channel_tool = straight_tools[0]
for i in range(n - 1):
    right = i % 2 == 0
    turn = half_turn.rotate(
        (0, 0, 0),
        (0, 0, 1),
        -90.0 if right else 90.0,
    ).translate((
        u if right else -u,
        (ys[i] + ys[i + 1]) / 2.0,
        0,
    ))
    channel_tool = channel_tool.union(turn)
    channel_tool = channel_tool.union(straight_tools[i + 1])

base = base.cut(channel_tool)

# The front of the weld boss has a mating bore for the insert, and the rear continues the rectangular channel.
# The insert end face lies on the short-edge datum plane of the plate and opens directly into the rectangular channel.
seat_throat = (
    cq.Workplane("XY")
    .box(insert + eps, w, d)
    .translate((F + (insert + eps) / 2.0, 0, 0))
)
seat_socket = cq.Solid.makeCylinder(
    pilot_r,
    F + eps,
    cq.Vector(-eps, 0, 0),
    axis_x,
)
seat = seat_blank.cut(seat_throat)
seat = seat.cut(seat_socket)
seats = group_at(seat.val(), port_positions)

# The central nameplate recess in the cover plate lies over solid material between adjacent channels.
tag_l = P["tagLength"]
tag_w = P["tagWidth"]
tag_r = P["tagRadius"]
tag_t = P["tagThickness"]
tag_d = P["tagDepth"]
gap = P["gap"]
tag_floor = z_top - tag_d

tag_tool = rounded_box(
    tag_l + 2.0 * gap,
    tag_w + 2.0 * gap,
    tag_d + eps,
    tag_r + gap,
    tag_floor + (tag_d + eps) / 2.0,
)
lid = lid.cut(tag_tool)

tag = rounded_box(
    tag_l,
    tag_w,
    tag_t,
    tag_r,
    tag_floor + tag_t / 2.0,
)
bar = rounded_box(
    P["barLength"],
    P["barWidth"],
    P["barHeight"],
    P["barRadius"],
    tag_floor + tag_t + P["barHeight"] / 2.0,
)
tag = tag.union(bar)

# The quick-connect fittings are formed by revolving an axial section.
# The local origin is at the front of the weld boss. The negative direction points outward.
lip0 = P["lipStart"]
lip1 = lip0 + P["lipRise"]
lip2 = lip1 + P["lipLand"]
lip3 = lip2 + P["lipRise"]
g0 = P["grooveStart"]
g1 = g0 + P["grooveLength"]
mark0 = P["markX"] - P["markMinor"] - gap
mark1 = P["markX"] + P["markMinor"] + gap
plug_length = P["plugLength"]

assert 0.0 < mark0 < mark1 < lip0
assert lip3 < g0 < g1 < plug_length
assert P["sealX"] - P["sealMinor"] >= g0
assert P["sealX"] + P["sealMinor"] <= g1

plug_profile = [
    (F, 0),
    (F, pilot_r),
    (0, pilot_r),
    (0, plug_r),
    (-mark0, plug_r),
    (-mark0, plug_r - P["markMinor"]),
    (-mark1, plug_r - P["markMinor"]),
    (-mark1, plug_r),
    (-lip0, plug_r),
    (-lip1, plug_r + P["lipHeight"]),
    (-lip2, plug_r + P["lipHeight"]),
    (-lip3, plug_r),
    (-g0, plug_r),
    (-g0, plug_r - P["grooveDepth"]),
    (-g1, plug_r - P["grooveDepth"]),
    (-g1, plug_r),
    (-plug_length, plug_r),
    (-plug_length, 0),
]

plug = (
    cq.Workplane("XY")
    .polyline(plug_profile)
    .close()
    .revolve(360.0, (0, 0), (1, 0))
)

plug_bore = cq.Solid.makeCylinder(
    bore_r,
    plug_length + F + 2.0 * eps,
    cq.Vector(-plug_length - eps, 0, 0),
    axis_x,
)
plug = plug.cut(plug_bore)
plug = safe_chamfer(plug, "<X", "%CIRCLE", P["k"])

inlet = plug.val().translate(port_positions[0])
outlet = plug.val().translate(port_positions[1])

# Both sets of circular-section rings are tangent to their respective annular groove bottoms and do not overlap the plug solids.
mark_ring = cq.Solid.makeTorus(
    plug_r,
    P["markMinor"],
    cq.Vector(-P["markX"], 0, 0),
    axis_x,
)
seal_major = plug_r - P["grooveDepth"] + P["sealMinor"]
seal_ring = cq.Solid.makeTorus(
    seal_major,
    P["sealMinor"],
    cq.Vector(-P["sealX"], 0, 0),
    axis_x,
)
mark_rings = group_at(mark_ring, port_positions)
seal_rings = group_at(seal_ring, port_positions)

# The washer is formed by revolving a section. Its bottom sits in the cover plate recess, and its top has a locating recess for the screw head.
wr = P["washerRadius"]
wi = P["washerBoreRadius"]
wt = P["washerThickness"]
wsr = P["washerSeatRadius"]
wsd = P["washerSeatDepth"]
bc = P["boltChamfer"]
washer_z0 = z_top - P["counterDepth"]
washer_z1 = washer_z0 + wt
head_z0 = washer_z1 - wsd

washer = (
    cq.Workplane("XZ")
    .polyline([
        (wi, washer_z0),
        (wr - bc, washer_z0),
        (wr, washer_z0 + bc),
        (wr, washer_z1 - bc),
        (wr - bc, washer_z1),
        (wsr, washer_z1),
        (wsr, head_z0),
        (wi, head_z0),
    ])
    .close()
    .revolve(360.0, (0, 0), (0, 1))
)

# The low-head socket cap screw has a simplified shank of nominal diameter.
br = P["boltRadius"]
hr = P["boltHeadDiameter"] / 2.0
head_z1 = head_z0 + P["boltHeadHeight"]

assert br < wi < hr < wsr < wr
assert wr < P["counterRadius"]
assert P["socketDepth"] < P["boltHeadHeight"]

bolt = (
    cq.Workplane("XZ")
    .polyline([
        (0, z_bottom),
        (br - bc, z_bottom),
        (br, z_bottom + bc),
        (br, head_z0),
        (hr - bc, head_z0),
        (hr, head_z0 + bc),
        (hr, head_z1 - bc),
        (hr - bc, head_z1),
        (0, head_z1),
    ])
    .close()
    .revolve(360.0, (0, 0), (0, 1))
)

hex_tool = (
    cq.Workplane("XY")
    .polygon(6, 2.0 * P["socketAF"] / math.sqrt(3.0))
    .extrude(P["socketDepth"] + eps)
    .translate((0, 0, head_z1 - P["socketDepth"]))
)
bolt = bolt.cut(hex_tool)

mount_positions = [(x, y, 0) for x, y in mount_pts]
washers = group_at(washer.val(), mount_positions)
bolts = group_at(bolt.val(), mount_positions)

PARTS = {
    "Grooved base plate": base.val(),
    "Brazed cover plate": lid.val(),
    "Fitting weld boss": seats,
    "Supply quick-connect": inlet,
    "Return quick-connect": outlet,
    "Port ID ring": mark_rings,
    "Quick-connect seal": seal_rings,
    "Mounting screw": bolts,
    "Recessed-seat washer": washers,
    "Aluminum nameplate": tag.val(),
}

MATERIALS = {
    "Grooved base plate": "aluminum",
    "Brazed cover plate": "aluminum",
    "Fitting weld boss": "aluminumCast",
    "Supply quick-connect": "polymer",
    "Return quick-connect": "polymer",
    "Port ID ring": "polymerLight",
    "Quick-connect seal": "rubber",
    "Mounting screw": "steelDark",
    "Recessed-seat washer": "steel",
    "Aluminum nameplate": "anodized",
}

material_density = {
    "aluminum": P["rho"],
    "aluminumCast": P["rho"],
    "anodized": P["rho"],
    "polymer": P["polymerDensity"],
    "polymerLight": P["polymerDensity"],
    "rubber": P["rubberDensity"],
    "steel": P["steelDensity"],
    "steelDark": P["steelDensity"],
}
DENSITIES = {
    name: material_density[material]
    for name, material in MATERIALS.items()
}

ALUMINUM_PARTS = (
    "Grooved base plate",
    "Brazed cover plate",
    "Fitting weld boss",
    "Aluminum nameplate",
)

# Mating solids are kept separate for sectioning and exploded views.
result = cq.Compound.makeCompound(list(PARTS.values()))

# Engineering quantities are calculated along the centerline between the port faces on the short edge of the plate, excluding protruding quick-connect sections.
straight_length = 2.0 * u * n + 2.0 * (L / 2.0 - u)
turn_length = (n - 1) * math.pi * r
channel_length = straight_length + turn_length
wetted_area = 2.0 * (w + d) * channel_length
flow_area = w * d
hydraulic_diameter = 2.0 * w * d / (w + d)

outer_y = max(abs(y) for y in ys)
plate_min_wall = min(
    C,
    z_floor - z_bottom,
    p - w,
    W / 2.0 - outer_y - w / 2.0,
    L / 2.0 - u - r - w / 2.0,
    P["Z"] - outer_y - w / 2.0 - P["q"],
    C - P["counterDepth"],
    C - P["tagDepth"],
)
assert plate_min_wall >= P["minimumWall"]

# Aluminum usage is checked separately using nominal dimensions, excluding steel parts, plastic parts and seals.
# The embedded portion of the weld boss replaces plate material. Only the protruding portion and the chamfer regions it fills are added.
pi = math.pi
c = P["edgeChamfer"]
plate_plan_area = L * W - (4.0 - pi) * R * R
plate_perimeter = 2.0 * (L + W) - 2.0 * (4.0 - pi) * R
edge_removal = plate_perimeter * c * c - 2.0 * pi * c ** 3 / 3.0
mount_removal = len(mount_pts) * pi * (
    P["q"] ** 2 * H
    + (P["counterRadius"] ** 2 - P["q"] ** 2) * P["counterDepth"]
)
tag_pocket_area = (
    (tag_l + 2.0 * gap) * (tag_w + 2.0 * gap)
    - (4.0 - pi) * (tag_r + gap) ** 2
)
tag_metal = (
    (tag_l * tag_w - (4.0 - pi) * tag_r ** 2) * tag_t
    + (
        P["barLength"] * P["barWidth"]
        - (4.0 - pi) * P["barRadius"] ** 2
    ) * P["barHeight"]
)
seat_external = (
    (F * A - (2.0 - pi / 2.0) * J ** 2) * H
    - pi * pilot_r ** 2 * F
)
ALUMINUM_KG_NOMINAL = (
    plate_plan_area * H
    - edge_removal
    - mount_removal
    - channel_length * flow_area
    - tag_pocket_area * tag_d
    + tag_metal
    + len(port_ys) * (seat_external + A * c ** 2)
) * P["rho"] / 1000000.0

METRICS = [
    {
        "label": "Total channel centerline length",
        "value": round(channel_length, 2),
        "unit": "mm",
        "note": "The length covers six straight grooves and five semicircular return bends, including the straight lead sections at both ends.",
    },
    {
        "label": "Four-wall heat transfer area",
        "value": round(wetted_area / 100.0, 2),
        "unit": "cm²",
        "note": "The area covers the four wetted walls of the rectangular channel, excluding the inner walls of protruding quick-connect sections.",
    },
    {
        "label": "Channel flow area",
        "value": round(flow_area, 2),
        "unit": "mm²",
        "note": "The rectangular section is constant at 10 mm wide and 6 mm deep.",
    },
    {
        "label": "Channel hydraulic diameter",
        "value": round(hydraulic_diameter, 2),
        "unit": "mm",
        "note": "The hydraulic diameter equals four times the flow area divided by the wetted perimeter.",
    },
    {
        "label": "Minimum plate wall thickness",
        "value": round(plate_min_wall, 2),
        "unit": "mm",
        "note": "Check the remaining material between the channel and the plate faces, mounting holes and shallow recesses.",
    },
]
