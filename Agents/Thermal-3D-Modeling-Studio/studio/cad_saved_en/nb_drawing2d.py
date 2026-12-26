import cadquery as cq
import math

# Dimensions are read from the drawing. Lengths are in millimeters and angles in degrees.
# Front view: Top cover facing up, overall dimensions 62×58, four R6 corners, inlet diameter 32.
# Side view: Overall thickness 7, mounting tabs flush with the bottom, tab thickness 1.2.
# View A: The outlet is centered on the right side, with a clear opening of 44×5.2.
# Mounting hole coordinates originate at the lower left corner of the body bounding box, with positive directions to the right and upward.
P = {
    "w": 62.0,
    "d": 58.0,
    "h": 7.0,
    "R": 6.0,
    "t": 0.8,
    "ow": 44.0,
    "oh": 5.2,
    "tol": 0.2,
    "x": 28.0,
    "z": 31.0,
    "di": 32.0,
    "od": 48.0,
    "hub": 15.0,
    "n": 41,
    "e": 9.0,
    "et": 1.2,
    "bore": 2.5,
    "ear1X": -4.5,
    "ear1Z": 49.0,
    "ear2X": -4.5,
    "ear2Z": 9.0,
    "ear3X": 46.0,
    "ear3Z": -4.5,
    "gap": 0.3,
    "web": 0.4,
    "root": 18.0,
    "bt": 0.35,
    "turn": 16.0,
    "ch": 0.2,
    "label": 11.0,
    "film": 0.06,
    "filmChamfer": 0.01,
    "labelSeat": 0.3,
    "arcBands": 4,
    "rs": 7.90,
    "rp": 1.40
}

NAME = "Laptop centrifugal fan"
DENSITY = P["rp"]

w, d, h = P["w"], P["d"], P["h"]
R, t = P["R"], P["t"]
ow, oh = P["ow"], P["oh"]
di, od = P["di"], P["od"]
e, et, bore = P["e"], P["et"], P["bore"]
n = int(P["n"])

# The point in the visual scene is (u-w/2, height, d/2-v).
# Convert to engineering coordinates (u-w/2, v-d/2, height), with the Z axis pointing vertically upward.
# The body center is at the XY origin and the bottom face is at Z=0. The drawing orientation is preserved.
def plan_point(u, v):
    return (u - w / 2, v - d / 2)


cx, cy = plan_point(P["x"], P["z"])

drawing_holes = [
    (P["ear1X"], P["ear1Z"]),
    (P["ear2X"], P["ear2Z"]),
    (P["ear3X"], P["ear3Z"])
]
ear_centers = [plan_point(u, v) for u, v in drawing_holes]

# Unspecified axial dimensions follow the assumptions of the visual model.
# The top and bottom plates are each 0.8 thick, the impeller disc is 0.4 thick, and the top and bottom axial clearances are each 0.3.
# The blade root diameter is 18, the circumferential blade thickness is 0.35, and the blade tips curve forward by 16 degrees.
z_disk = t + P["gap"]
z_blades = z_disk + P["web"]
z_rotor_top = h - t - P["gap"]
blade_h = z_rotor_top - z_blades
hub_h = blade_h - P["film"]
lip = (h - oh) / 2 - t

ri = P["root"] / 2
ro = od / 2
pitch = 360.0 / n
turn_rad = math.radians(P["turn"])
bands = int(P["arcBands"])

assert 0 < t < R
assert 0 < oh <= h - 2 * t
assert 0 < ow <= d - 2 * R
assert lip >= 0
assert 0 < P["hub"] < P["root"] < di < od
assert blade_h > P["film"] + P["labelSeat"]
assert bands >= 2 and bands % 2 == 0
assert P["bt"] < 2 * math.pi * ri / n
assert min(P["x"], w - P["x"], P["z"], d - P["z"]) > ro + t


# The rounded rectangular plate has true cylindrical surfaces at all four corners.
def rounded_slab(length, width, zmin, zmax, radius):
    return (
        cq.Workplane("XY")
        .box(length, width, zmax - zmin)
        .edges("|Z").fillet(radius)
        .translate((0, 0, (zmin + zmax) / 2))
    )


# 1. GFRP lower housing
# Subtract a uniformly offset cavity from the outer shell to maintain the actual thickness of the bottom plate and perimeter wall.
# The R5.2 inner fillets are concentric with the R6 outer fillets.
housing_blank = rounded_slab(w, d, 0, h - t, R)

cavity_tool = rounded_slab(
    w - 2 * t,
    d - 2 * t,
    t,
    h,
    R - t
)

# The outlet faces +X and the opening is centered along Y.
# The lower and upper limits of the right-side opening are Z=0.9 and Z=6.1.
# Retain a 0.1 mm strip of the perimeter wall at both the top and bottom.
outlet_tool = (
    cq.Workplane("XY")
    .box(3 * t, ow, oh)
    .translate((w / 2 - t / 2, 0, h / 2))
)

air_tool = cavity_tool.union(outlet_tool)
housing = housing_blank.cut(air_tool)


# 2. Stainless steel top cover
# The bottom face of the top cover mates directly with the top face of the lower housing perimeter wall.
# The inlet is a true circular through hole coaxial with the impeller.
cover = rounded_slab(w, d, h - t, h, R)
cover = (
    cover.faces(">Z")
    .workplane()
    .pushPoints([(cx, cy)])
    .hole(di)
)


# 3. Three flush-bottom tabs
# Retain the 9×9 square profiles and diameter 2.5 through mounting holes shown in the drawing.
# The upper left, lower left and bottom mounting tabs sit flush against their respective housing faces.
ear_seed = (
    cq.Workplane("XY")
    .rect(e, e)
    .extrude(et)
    .faces(">Z")
    .workplane()
    .hole(bore)
)

ears = [
    ear_seed.translate((ex, ey, 0)).val()
    for ex, ey in ear_centers
]


# 4. Impeller base disc
# The base disc has an outer diameter of 48 and extends from Z=1.1 to 1.5.
disk = (
    cq.Workplane("XY")
    .circle(ro)
    .extrude(P["web"])
    .translate((cx, cy, z_disk))
)


# 5. Hub and nameplate recess
# The hub diameter is 15, with true 0.2 mm chamfers at both ends.
# A 0.3 mm deep mating recess is assumed beneath the nameplate.
# The nameplate backing fills the recess without changing the external profile of the visual model.
label_r = P["label"] / 2
film_ch = P["filmChamfer"]
seat_r = label_r - film_ch
seat_depth = P["labelSeat"]

hub_blank = (
    cq.Workplane("XY")
    .circle(P["hub"] / 2)
    .extrude(hub_h)
    .edges("%CIRCLE")
    .chamfer(P["ch"])
)

seat_tool = (
    cq.Workplane("XY")
    .circle(seat_r)
    .extrude(seat_depth + t)
    .translate((0, 0, hub_h - seat_depth))
)

hub = (
    hub_blank.cut(seat_tool)
    .translate((cx, cy, z_blades))
)

# The nameplate top layer is 0.06 thick and 11 in diameter, with a 0.01 edge chamfer.
# Revolve a single profile to form both the thin plate and the mating backing beneath it.
label_profile = [
    (0, -seat_depth),
    (seat_r, -seat_depth),
    (seat_r, 0),
    (label_r, film_ch),
    (label_r, P["film"] - film_ch),
    (seat_r, P["film"]),
    (0, P["film"])
]

label_insert = (
    cq.Workplane("XZ")
    .polyline(label_profile)
    .close()
    .revolve(360, (0, 0), (0, 1))
    .translate((cx, cy, z_blades + hub_h))
)


# 6. Forward-curved radial blades
# Blade profile rule for the visual model:
# r = ri + (ro-ri)*f
# theta = turn*f^2 +/- bt/(2*r)
# Positive angles run from +X toward +Y, preserving the forward curvature of the original drawing and visual model.
#
# Divide the blade radially into 4 segments, with true cylindrical surfaces on both sides of each segment.
# Propagate tangents from the middle station toward both ends to ensure tangency between adjacent arcs.
# Each control station matches the angle and circumferential thickness of the original blade profile.

radii = [
    ri + (ro - ri) * i / bands
    for i in range(bands + 1)
]


def blade_edge_arcs(offset):
    points = []
    angles = []

    for i, r in enumerate(radii):
        f = i / bands
        a = turn_rad * f * f + offset / r
        angles.append(a)
        points.append((r * math.cos(a), r * math.sin(a)))

    middle = bands // 2
    rm = radii[middle]
    fm = middle / bands

    # The tangent direction at the middle control point is derived analytically from the polar curve.
    angular_slope = (
        2 * turn_rad * fm / (ro - ri)
        - offset / (rm * rm)
    )
    tangent_mid = angles[middle] + math.atan(rm * angular_slope)

    arcs = [None] * bands

    for step in (-1, 1):
        i = middle
        tangent = tangent_mid

        for _ in range(middle):
            j = i + step
            px, py = points[i]
            qx, qy = points[j]
            dx = qx - px
            dy = qy - py

            nx = -math.sin(tangent)
            ny = math.cos(tangent)
            denominator = 2 * (dx * nx + dy * ny)

            assert denominator > 0

            radius = (dx * dx + dy * dy) / denominator
            ox = px + radius * nx
            oy = py + radius * ny

            arcs[min(i, j)] = (ox, oy, radius)

            chord_angle = math.atan2(step * dy, step * dx)
            tangent = 2 * chord_angle - tangent
            i = j

    return arcs


lower_arcs = blade_edge_arcs(-P["bt"] / 2)
upper_arcs = blade_edge_arcs(P["bt"] / 2)


def arc_cutter(arc, outside):
    ox, oy, radius = arc

    if outside:
        # The annular cutting body preserves the material inside the target cylinder.
        tool = (
            cq.Workplane("XY")
            .circle(radius + od)
            .circle(radius)
            .extrude(blade_h + 2 * t)
        )
    else:
        tool = (
            cq.Workplane("XY")
            .circle(radius)
            .extrude(blade_h + 2 * t)
        )

    return tool.translate((ox, oy, -t))


def blade_band(index):
    r0 = radii[index]
    r1 = radii[index + 1]

    # Revolve the profile to generate an exact annular sector with true circular arcs at the blade root and tip.
    sector = (
        cq.Workplane("XZ")
        .polyline([
            (r0, 0),
            (r1, 0),
            (r1, blade_h),
            (r0, blade_h)
        ])
        .close()
        .revolve(P["turn"] + 2 * pitch, (0, 0), (0, 1))
        .rotate((0, 0, 0), (0, 0, 1), -pitch)
    )

    lower_tool = arc_cutter(lower_arcs[index], True)
    upper_tool = arc_cutter(upper_arcs[index], False)

    return sector.cut(lower_tool).cut(upper_tool)


# Construct only one complete blade, merging the four tangent surface segments into a single solid.
blade_seed = blade_band(0)

for i in range(1, bands):
    blade_seed = blade_seed.union(blade_band(i))

# Retain all 41 blades without reducing the blade count.
# Copy the blade by rigid rotation without performing individual Boolean unions.
blade_shape = blade_seed.val()
blade_solids = [
    blade_shape.rotate(
        (0, 0, 0),
        (0, 0, 1),
        i * pitch
    ).translate((cx, cy, z_blades))
    for i in range(n)
]

blade_array = cq.Compound.makeCompound(blade_solids)


# 7. Assembly and materials
# The blade bottom faces meet the top face of the impeller disc, and the hub is coaxial with the disc.
# Allow 0.3 mm running clearance above and below the impeller.
# Do not infer details of the motor, bearings, volute tongue or fasteners that are not specified in the drawing.
PARTS = {
    "Glass-reinforced lower housing": housing.val(),
    "Stainless steel top cover": cover.val(),
    "Upper left mounting tab": ears[0],
    "Lower left mounting tab": ears[1],
    "Bottom mounting tab": ears[2],
    "Impeller base disc": disk.val(),
    "Central hub": hub.val(),
    "Forward-curved blade set": blade_array,
    "Hub nameplate": label_insert.val()
}

MATERIALS = {
    "Glass-reinforced lower housing": "polymer",
    "Stainless steel top cover": "steel",
    "Upper left mounting tab": "polymer",
    "Lower left mounting tab": "polymer",
    "Bottom mounting tab": "polymer",
    "Impeller base disc": "polymerLight",
    "Central hub": "polymerLight",
    "Forward-curved blade set": "polymerLight",
    "Hub nameplate": "polymer"
}

DENSITIES = {
    key: P["rs"] if key == "Stainless steel top cover" else P["rp"]
    for key in PARTS
}

result = cq.Compound.makeCompound(list(PARTS.values()))


# 8. Calculate additional engineering quantities from the drawing dimensions and modeling assumptions.
inlet_area = math.pi * (di ** 2 - P["hub"] ** 2) / 4
outlet_area = ow * oh
tip_clearance = min(
    P["x"],
    w - P["x"],
    P["z"],
    d - P["z"]
) - t - ro

hole_note = ", ".join(
    f"({u:g},{v:g})" for u, v in drawing_holes
)

METRICS = [
    {
        "label": "Annular inlet area",
        "value": round(inlet_area, 2),
        "unit": "mm²",
        "note": f"Inlet hole diameter{di:g}, center ({P['x']:g},{P['z']:g}); subtract the projected area of the diameter{P['hub']:g}hub, excluding no blade area"
    },
    {
        "label": "Net outlet area",
        "value": round(outlet_area, 2),
        "unit": "mm²",
        "note": f"Centered right opening in view A{ow:g}×{oh:g}, top and bottom strips each{lip:.2f}mm"
    },
    {
        "label": "Effective blade height",
        "value": round(blade_h, 3),
        "unit": "mm",
        "note": f"{n}forward-curved blades; outer diameter{od:g}, estimated blade root diameter{P['root']:g}, circumferential thickness{P['bt']:g}, forward curvature{P['turn']:g}degrees"
    },
    {
        "label": "Minimum radial blade tip gap",
        "value": round(tip_clearance, 3),
        "unit": "mm",
        "note": f"Calculated from the impeller swept circle to the upper inner wall; assumed impeller disc thickness{P['web']:g}, top and bottom axial clearances each{P['gap']:g}mm"
    },
    {
        "label": "Mounting through hole diameter",
        "value": round(bore, 2),
        "unit": "mm",
        "note": f"All three tabs have{e:g}×{e:g}×{et:g}, hole centers per drawing{hole_note}; unspecified dimensional tolerance ±{P['tol']:g}mm"
    }
]
