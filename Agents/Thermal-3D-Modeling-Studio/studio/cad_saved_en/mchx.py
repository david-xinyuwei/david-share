import cadquery as cq
import math

P = {
    "n": 24, "d": 16.0, "h": 1.3, "l": 300.0, "p": 8.0,
    "k": 12, "w": 1.0, "a": 0.7, "e": 1.2,
    "f": 1.2, "t": 0.1,
    "R": 10.0, "u": 1.5, "C": 1.5, "S": 7.5,
    "B": 6.0, "v": 1.0, "L": 25.0, "Y": 80.0,
    "U": 16.0, "E": 6.0, "J": 3.0, "M": 3.0,
    "c": 0.3, "b": 1.2, "o": 0.65, "z": 5.0,
    "tagWidth": 7.0, "tagHeight": 29.0, "tagThickness": 1.0,
    "tagDepth": 0.3, "tagClearance": 0.1,
    "seatStand": 0.5, "portInsert": 4.5,
    "portChamfer": 0.6, "mountClearance": 0.3,
    "baffleThickness": 1.5, "toolExtra": 1.0,
    "rho": 2.70
}

DENSITY = P["rho"]
NAME = "Two-Pass Microchannel Core"

n = int(P["n"])
d, h, length, pitch = P["d"], P["h"], P["l"], P["p"]
k = int(P["k"])
w, a, channel_pitch = P["w"], P["a"], P["e"]
fin_pitch, fin_t = P["f"], P["t"]
R, wall, cap_t, slot_half = P["R"], P["u"], P["C"], P["S"]
ri = R - wall
B, pipe_wall, pipe_len, pipe_z = P["B"], P["v"], P["L"], P["Y"]
U, E, J, M = P["U"], P["E"], P["J"], P["M"]
c = P["c"]
extra = P["toolExtra"]
insert = P["portInsert"]

gap = pitch - h
fin_per_gap = int(math.floor(length / fin_pitch + 1.0e-8))
fin_count = fin_per_gap * (n - 1)
tube_zs = [(i - (n - 1) / 2.0) * pitch for i in range(n)]
header_height = (n + 1) * pitch
half_height = header_height / 2.0
seat_length = R + P["seatStand"]
header_x = length / 2.0 + seat_length

assert n >= 2 and n % 2 == 0
assert gap > 0 and fin_t < fin_pitch
assert fin_per_gap > 0
assert 0 < a < h < d
assert (k - 1) * channel_pitch + w < d - h
assert channel_pitch > w
assert (k - 1) * channel_pitch + w <= 2.0 * slot_half - a
assert 0 < wall < R and slot_half < ri
assert 0 < pipe_wall < B
assert (R - insert) ** 2 + B ** 2 < ri ** 2
assert P["baffleThickness"] < gap
assert pipe_z + B + P["b"] < half_height - 2.0 * E - c


def compound_of(wp):
    return cq.Compound.makeCompound(wp.vals())


def soft_chamfer(wp, selector, size, straight_only=False):
    for amount in (size, size / 2.0, size / 4.0):
        try:
            face = wp.faces(selector)
            if straight_only:
                return face.edges("not %CIRCLE").chamfer(amount)
            return face.edges().chamfer(amount)
        except Exception:
            continue
    return wp


def axial_cylinder(radius, extent, start, direction):
    return cq.Solid.makeCylinder(
        radius, extent, cq.Vector(*start), cq.Vector(*direction)
    )


# 1. Round-Ended Microchannel Flat Tubes
# X is the flow direction, Y is the flat tube width direction, and Z is the core height direction.
# Cut twelve rectangular microports simultaneously in one prototype, then copy the complete solid.
tube_blank = (
    cq.Workplane("YZ", origin=(-length / 2.0, 0, 0))
    .slot2D(d, h)
    .extrude(length)
)

channel_tool = (
    cq.Workplane("YZ", origin=(-length / 2.0 - extra, 0, 0))
    .rarray(channel_pitch, channel_pitch, k, 1)
    .rect(w, a)
    .extrude(length + 2.0 * extra, combine=False, clean=False)
)

tube_master = tube_blank.cut(compound_of(channel_tool)).val()

tube_solids = [
    tube_master.translate((0, 0, zz))
    for zz in tube_zs
]
tubes = cq.Compound.makeCompound(tube_solids)


# 2. Straight Fin Instance Array
# The third local axis of the XZ workplane is -Y.
# Each fin has thickness along X, clear height along Z and width along Y.
# Use repeated, unfused solids to retain all 5750 fins and the actual material volume.
fin_array = (
    cq.Workplane("XZ")
    .rarray(fin_pitch, pitch, fin_per_gap, n - 1)
    .box(fin_t, gap, d, combine=False, clean=False)
)
fin_shapes = fin_array.vals()
assert len(fin_shapes) == fin_count
fins = cq.Compound.makeCompound(fin_shapes)


# 3. Common Header Prototype
# The flat tube connection face points in the positive X direction.
# Separate short tube pads compensate for the cylindrical surface sagitta to ensure full contact with the flat tube end faces,
# while retaining the 300 mm effective flat tube length and the complete fin array.
barrel = (
    cq.Workplane("XY", origin=(0, 0, -half_height))
    .circle(R)
    .extrude(header_height)
    .edges("%CIRCLE")
    .fillet(c)
    .rotate((0, 0, 0), (0, 0, 1), -90)
)

seat_centers = [(0.0, zz) for zz in tube_zs]

seat_stock = (
    cq.Workplane("YZ")
    .pushPoints(seat_centers)
    .slot2D(d, h)
    .extrude(seat_length, combine=False, clean=False)
)

header_stock = barrel.union(compound_of(seat_stock))

# Machine the header cavity first to form a true 1.5 mm cylindrical wall.
header_bore = axial_cylinder(
    ri,
    header_height + 2.0 * extra,
    (0, 0, -half_height - extra),
    (0, 0, 1)
).rotate((0, 0, 0), (0, 0, 1), -90)

header_shell = header_stock.cut(header_bore)

# Each tube pad has a round-ended slot connected to the microchannels.
# Combine the 24 slot cutters into a single compound tool for one cut.
header_windows = (
    cq.Workplane("YZ")
    .pushPoints(seat_centers)
    .slot2D(2.0 * slot_half, a)
    .extrude(seat_length + extra, combine=False, clean=False)
)

header_master = header_shell.cut(compound_of(header_windows))


# 4. Divided Header and Same-Side Port Mounting Holes
# The nozzles project outward along -X, with the inserted sections extending into the header cavity.
port_tools = []
for zz in (pipe_z, -pipe_z):
    port_tools.append(
        axial_cylinder(
            B,
            R + 2.0 * extra,
            (-R - extra, 0, zz),
            (1, 0, 0)
        )
    )

left_local = header_master.cut(cq.Compound.makeCompound(port_tools))
left_header = left_local.val().translate((-header_x, 0, 0))

# The right header has no baffle, allowing flow between the upper and lower passes.
right_local = header_master.rotate(
    (0, 0, 0), (0, 0, 1), 180
)


# 5. Curved Nameplate and Shallow Mounting Recess
# Use a true surface of revolution to fit the nameplate to the outer cylindrical surface.
tag_w = P["tagWidth"]
tag_h = P["tagHeight"]
tag_t = P["tagThickness"]
tag_depth = P["tagDepth"]
tag_clearance = P["tagClearance"]
tag_inner = R - tag_depth
tag_mid_r = tag_inner + tag_t / 2.0


def curved_sector(inner_r, outer_r, height, arc_width, ref_r):
    angle = math.degrees(arc_width / ref_r)
    section = [
        (inner_r, -height / 2.0),
        (outer_r, -height / 2.0),
        (outer_r, height / 2.0),
        (inner_r, height / 2.0)
    ]
    return (
        cq.Workplane("XZ")
        .polyline(section)
        .close()
        .revolve(360.0 * angle / 360.0, (0, 0), (0, 1))
        .rotate((0, 0, 0), (0, 0, 1), -90.0 - angle / 2.0)
    )


tag_pocket = curved_sector(
    tag_inner,
    R + extra,
    tag_h + 2.0 * tag_clearance,
    tag_w + 2.0 * tag_clearance,
    tag_mid_r
)

right_header = (
    right_local.cut(tag_pocket)
    .val()
    .translate((header_x, 0, 0))
)

nameplate = (
    curved_sector(tag_inner, tag_inner + tag_t, tag_h, tag_w, tag_mid_r)
    .val()
    .translate((header_x, 0, 0))
)


# 6. Header End Caps and Central Pass Baffle
# Press the four end caps directly against the header end faces.
cap_master = (
    cq.Workplane("XY")
    .circle(R)
    .extrude(cap_t)
    .faces(">Z")
    .edges()
    .fillet(c)
    .val()
)

cap_bottom = cap_master.rotate((0, 0, 0), (1, 0, 0), 180)
cap_shapes = []
for xx in (-header_x, header_x):
    cap_shapes.append(cap_master.translate((xx, 0, half_height)))
    cap_shapes.append(cap_bottom.translate((xx, 0, -half_height)))

caps = cq.Compound.makeCompound(cap_shapes)

baffle_t = P["baffleThickness"]
baffle = axial_cylinder(
    ri,
    baffle_t,
    (-header_x, 0, -baffle_t / 2.0),
    (0, 0, 1)
)


# 7. Inlet and Outlet Nozzles
# Revolve the profile to form a 12 mm OD nozzle body, a thickened locking flange and an annular seal groove.
# The nozzle has a 10 mm bore, separately chamfered end faces and a bore extending through the entire insertion section.
bead = P["b"]
seal_r = P["o"]
seal_center = P["z"]
bead_r = B + bead
bead_start = seal_center / 2.0
bead_end = seal_center * 1.5
groove_half = seal_r + c / 2.0
groove_root = bead_r - (2.0 * seal_r - c)
port_total_length = pipe_len + insert

assert groove_root > B - pipe_wall
assert bead_start + c < seal_center - groove_half
assert seal_center + groove_half < bead_end - c
assert bead_end < pipe_len

port_profile = [
    (0.0, 0.0),
    (0.0, B),
    (bead_start, B),
    (bead_start, bead_r - c),
    (bead_start + c, bead_r),
    (seal_center - groove_half, bead_r),
    (seal_center - groove_half, groove_root),
    (seal_center + groove_half, groove_root),
    (seal_center + groove_half, bead_r),
    (bead_end - c, bead_r),
    (bead_end, bead_r - c),
    (bead_end, B),
    (port_total_length, B),
    (port_total_length, 0.0)
]

port_outer = (
    cq.Workplane("XY")
    .polyline(port_profile)
    .close()
    .revolve(360, (0, 0), (1, 0))
)

port_outer = soft_chamfer(
    port_outer, "<X", P["portChamfer"]
)

port_bore = axial_cylinder(
    B - pipe_wall,
    port_total_length + 2.0 * extra,
    (-extra, 0, 0),
    (1, 0, 0)
)

port_master = port_outer.cut(port_bore).val()
port_start_x = -header_x - R - pipe_len

inlet = port_master.translate((port_start_x, 0, pipe_z))
outlet = port_master.translate((port_start_x, 0, -pipe_z))


# 8. Corner Mounting Lugs
# Cut the root of each round-ended lug plate to match the outer cylindrical surface of the header.
# Provide a 6.6 mm through hole for each nominal 6 mm fastener.
ear_root_center = R - wall / 2.0
ear_center_x = (ear_root_center + U) / 2.0
ear_length = U - ear_root_center + 2.0 * E
mount_radius = J + P["mountClearance"]

ear_blank = (
    cq.Workplane("XZ", origin=(ear_center_x, M / 2.0, 0))
    .slot2D(ear_length, 2.0 * E)
    .extrude(M)
)

ear_blank = soft_chamfer(ear_blank, ">Y", c, True)
ear_blank = soft_chamfer(ear_blank, "<Y", c, True)

mount_hole = axial_cylinder(
    mount_radius,
    M + 2.0 * extra,
    (U, -M / 2.0 - extra, 0),
    (0, 1, 0)
)

ear_saddle = axial_cylinder(
    R,
    2.0 * (E + extra),
    (0, 0, -E - extra),
    (0, 0, 1)
)

ear_tools = cq.Compound.makeCompound([mount_hole, ear_saddle])
ear_right = ear_blank.cut(ear_tools).val()
ear_left = ear_right.rotate((0, 0, 0), (0, 0, 1), 180)

ear_z = half_height - E - c
ear_shapes = []
for zz in (ear_z, -ear_z):
    ear_shapes.append(ear_left.translate((-header_x, 0, zz)))
    ear_shapes.append(ear_right.translate((header_x, 0, zz)))

mounts = cq.Compound.makeCompound(ear_shapes)


# 9. Assembly and Materials
# Use compound solids to preserve assembly relationships without fusing the numerous thin fins individually.
# Calculate the mass of each component as aluminum alloy, excluding seal material in the seal grooves.
PARTS = {
    "Microchannel Flat Tube Set": tubes,
    "Straight Fin Set": fins,
    "Divided Header": left_header,
    "Return Header": right_header,
    "Header End Cap": caps,
    "Pass Baffle": baffle,
    "Intake Nozzle": inlet,
    "Outlet Nozzle": outlet,
    "Mounting Lug": mounts,
    "Curved Nameplate": nameplate
}

MATERIALS = {
    "Microchannel Flat Tube Set": "aluminum",
    "Straight Fin Set": "aluminum",
    "Divided Header": "aluminum",
    "Return Header": "aluminum",
    "Header End Cap": "aluminum",
    "Pass Baffle": "aluminum",
    "Intake Nozzle": "aluminum",
    "Outlet Nozzle": "aluminum",
    "Mounting Lug": "aluminum",
    "Curved Nameplate": "anodized"
}

DENSITIES = {part_name: DENSITY for part_name in PARTS}

result = cq.Compound.makeCompound(list(PARTS.values()))


# 10. Air-Side Heat Transfer Area
# Unit conversion: Divide square millimeters by 1000000 to obtain square meters.
# The outer perimeter of each flat tube consists of two straight sides and two semicircles.
# Count the two main heat transfer faces of each fin, excluding the narrow edges across its thickness.
tube_perimeter = 2.0 * (d - h) + math.pi * h
tube_area = n * tube_perimeter * length
fin_area = 2.0 * fin_count * d * gap
gross_area = tube_area + fin_area

# The contact areas between the upper and lower fin ends and the flat tube faces are not directly exposed to air.
contact_area = 2.0 * fin_count * fin_t * (d - h)
net_area = gross_area - contact_area

# Each pass contains twelve parallel flat tubes.
flow_area = (n / 2.0) * k * w * a

METRICS = [
    {
        "label": "Flat Tube Outer Surface Area",
        "value": round(tube_area / 1.0e6, 3),
        "unit": "m²",
        "note": "Outer perimeter of 24 round-ended flat tubes times effective length, excluding end faces and headers"
    },
    {
        "label": "Two-Sided Fin Area",
        "value": round(fin_area / 1.0e6, 3),
        "unit": "m²",
        "note": f"{n - 1}gaps, each with{fin_per_gap}fins, totaling{fin_count}straight fins"
    },
    {
        "label": "Total Heat Transfer Area",
        "value": round(gross_area / 1.0e6, 3),
        "unit": "m²",
        "note": "Nominal air-side area, equal to the sum of the flat tube outer surface area and two-sided fin area"
    },
    {
        "label": "Net Heat Transfer Area",
        "value": round(net_area / 1.0e6, 3),
        "unit": "m²",
        "note": "Deduct the contact areas between the upper and lower fin ends and the flat tube faces, excluding fin edges"
    },
    {
        "label": "Flow Area per Pass",
        "value": round(flow_area, 2),
        "unit": "mm²",
        "note": f"Per pass{n // 2}parallel flat tubes, each with{k}rectangular microports"
    }
]
