import cadquery as cq
import math

P = {
    "h": 220.0,
    "d": 105.0,
    "n": 6,
    "rho": 2.70,
    "t": 3.0,
    "base": 4.0,
    "level": 56.0,
    "valve": 64.0,
    "holes": 196,
    "holeR": 0.65,
    "filterR": 26.0,
    "filterRings": 8,
    "filterThickness": 1.0,
    "bottomFilterR": 28.0,
    "topFilterR": 30.0,
    "bottomFilterZ": 65.0,
    "topFilterZ": 91.0,
    "gripD": 14.0,
    "bevel": 2.0,
    "grip": "52,185 78,182 93,167 99,143 94,112 80,86 71,88 81,119 82,142 76,159 53,165",
    "footInset": 4.0,
    "footHeight": 4.0,
    "lowerStraightZ": 12.0,
    "lowerShoulderZ": 72.0,
    "lowerShoulderR": 38.0,
    "lowerTopZ": 75.0,
    "lowerTopR": 36.0,
    "neckIDR": 32.0,
    "neckR": 36.0,
    "threadR": 37.0,
    "neckTop": 89.0,
    "threadPitch": 4.0,
    "threadStart": 81.0,
    "threadHeight": 2.0,
    "threadChamfer": 0.35,
    "seatBottom": 79.0,
    "seatTop": 94.0,
    "seatR": 40.0,
    "seatBoreR": 37.2,
    "sealGrooveDepth": 1.6,
    "valveSeat": 38.0,
    "valveInsert": 4.0,
    "valveStemR": 4.25,
    "valveSocketR": 4.35,
    "valveHexD": 12.0,
    "valveHexL": 5.5,
    "valveHeadR": 5.0,
    "valveHeadEnd": 46.0,
    "valveBoreR": 1.55,
    "valvePlungerR": 1.15,
    "valvePinEnd": 47.6,
    "funnelBottom": 8.0,
    "funnelPipeR": 5.3,
    "funnelPipeIDR": 4.0,
    "funnelConeZ": 52.0,
    "funnelBowlZ": 64.0,
    "funnelBowlR": 29.0,
    "funnelTopR": 31.5,
    "funnelLipR": 34.0,
    "funnelTop": 90.0,
    "upperBottom": 94.0,
    "upperBottomR": 37.0,
    "upperFloor": 97.0,
    "upperFloorR": 35.0,
    "upperBreakZ": 160.0,
    "upperBreakR": 45.0,
    "upperInnerBreakR": 42.5,
    "upperTop": 193.0,
    "upperTopR": 49.0,
    "upperInnerTopR": 46.5,
    "spoutExtension": 21.0,
    "spoutRootWidth": 32.0,
    "spoutTipWidth": 19.0,
    "spoutWall": 2.5,
    "chimneyBoreR": 4.0,
    "chimneyFootR": 10.0,
    "chimneyTopR": 5.6,
    "chimneyTop": 173.0,
    "capBottom": 178.0,
    "capTop": 182.0,
    "capR": 7.0,
    "lidR": 49.5,
    "lidRimTop": 195.0,
    "lidTop": 201.0,
    "lidCrownR": 13.0,
    "lidInnerR": 46.0,
    "lidInnerTop": 199.0,
    "knobBaseR": 11.0,
    "knobMaxR": 14.0,
    "knobBoltR": 2.0,
    "boltClearanceD": 4.5,
    "boltCounterboreD": 8.2,
    "hingeX": 54.0,
    "hingeZ": 195.0,
    "hingeR": 2.3,
    "hingeClearanceR": 2.4,
    "hingeHalfLength": 9.0,
    "earWidth": 3.0,
    "earOffset": 6.0,
    "bracketWidth": 15.0,
    "bracketBottom": 167.5,
    "bracketTop": 182.5,
    "gripBoltX": 61.5,
    "gripBoltZ": 174.5,
    "gripBoltHeadDepth": 2.1,
    "tagWidth": 24.0,
    "tagHeight": 10.0,
    "tagThickness": 1.0,
    "tagRecess": 0.3,
    "tagZ": 127.0,
    "steelDensity": 7.90,
    "brassDensity": 8.50,
    "polymerDensity": 1.40,
    "rubberDensity": 1.15
}

DENSITY = P["rho"]
NAME = "6-Cup Octagonal Aluminum Moka Pot"

pi = math.pi
oct_tan = math.tan(pi / 8.0)
oct_area_factor = 8.0 * oct_tan
b = P["d"] * math.cos(pi / 8.0) / 2.0
a = b - P["t"]
z_low = P["lowerStraightZ"]
z_shoulder = P["lowerShoulderZ"]
z_neck = P["lowerTopZ"]
r_shoulder = P["lowerShoulderR"]
ri_shoulder = r_shoulder - P["t"]
rn = P["neckIDR"]

assert P["base"] < z_low < P["level"] < z_shoulder
assert P["valve"] > P["level"]
assert P["funnelTopR"] < rn
assert P["holeR"] + P["filterR"] < P["bottomFilterR"]
assert P["upperFloor"] > P["upperBottom"]


def bundle(*pieces):
    return cq.Compound.makeCompound([piece.val() for piece in pieces])


def turned(profile):
    return (
        cq.Workplane("XZ")
        .polyline(profile)
        .close()
        .revolve(360.0, (0, 0), (0, 1))
    )


def front_axis(piece, x, z):
    return (
        piece.rotate((0, 0, 0), (1, 0, 0), 90.0)
        .translate((x, 0, z))
    )


def xz_prism(points, width, y=0.0):
    return (
        cq.Workplane("XZ", origin=(0, y + width / 2.0, 0))
        .polyline(points)
        .close()
        .extrude(width)
    )


def soft_fillet(piece, radius, edges=None, face=None):
    for size in (radius, radius * 0.65, radius * 0.35):
        try:
            selected = piece.faces(face) if face is not None else piece
            selected = selected.edges(edges) if edges is not None else selected.edges()
            return selected.fillet(size)
        except Exception:
            continue
    return piece


def soft_chamfer(piece, face, size, straight=False):
    for amount in (size, size / 2.0, size / 4.0):
        try:
            selected = piece.faces(face)
            if straight:
                selected = selected.edges("not %CIRCLE")
            else:
                selected = selected.edges()
            return selected.chamfer(amount)
        except Exception:
            continue
    return piece


def octagon_points(apothem):
    d = apothem * oct_tan
    return [
        (apothem, -d),
        (apothem, d),
        (d, apothem),
        (-d, apothem),
        (-apothem, d),
        (-apothem, -d),
        (-d, -apothem),
        (d, -apothem)
    ]


def oct_section(z0, r0, z1, r1):
    height = z1 - z0
    assert height > 0.0 and min(r0, r1) > 0.0
    large = max(r0, r1)
    taper = math.degrees(math.atan(abs(r1 - r0) / height))
    section = (
        cq.Workplane("XY")
        .polyline(octagon_points(large))
        .close()
        .extrude(height, taper=taper)
    )
    if r1 > r0:
        section = section.rotate((0, 0, 0), (1, 0, 0), 180.0)
        return section.translate((0, 0, z1))
    return section.translate((0, 0, z0))


def oct_frustum_volume(r0, r1, height):
    return oct_area_factor * height * (r0 * r0 + r0 * r1 + r1 * r1) / 3.0


def cone_volume(r0, r1, height):
    return pi * height * (r0 * r0 + r0 * r1 + r1 * r1) / 3.0


def upper_radius(z):
    return (
        P["upperBottomR"]
        + (P["upperTopR"] - P["upperBottomR"])
        * (z - P["upperBottom"])
        / (P["upperTop"] - P["upperBottom"])
    )


# The octagonal lower chamber has a chamfered base, straight walls, tapered sidewalls and a shoulder.
foot = oct_section(
    0.0, b - P["footInset"],
    P["footHeight"], b
)
foot = soft_fillet(foot, P["bevel"], face="<Z")

lower_straight = oct_section(P["footHeight"], b, z_low, b)
lower_taper = oct_section(z_low, b, z_shoulder, r_shoulder)
lower_shoulder = oct_section(
    z_shoulder, r_shoulder,
    z_neck, P["lowerTopR"]
)

lower_blank = (
    foot.union(lower_straight)
    .union(lower_taper)
    .union(lower_shoulder)
)

# The lower chamber cavity is retained as a separate tool body for precise geometric volume calculations.
inner_straight = oct_section(P["base"], a, z_low, a)
inner_taper = oct_section(z_low, a, z_shoulder, ri_shoulder)
inner_shoulder = oct_section(z_shoulder, ri_shoulder, z_neck, rn)

boiler_cavity = (
    inner_straight.union(inner_taper)
    .union(inner_shoulder)
)
lower_body = lower_blank.cut(boiler_cavity)

# The valve seat has a flat spotface and a through-hole machined into the inclined chamber wall.
vs = P["valveSeat"]
vz = P["valve"]
valve_socket_local = turned([
    (0, vs - P["valveInsert"] - 3.0),
    (P["valveSocketR"], vs - P["valveInsert"] - 3.0),
    (P["valveSocketR"], vs),
    (P["valveHexD"] / 2.0 + 0.35, vs),
    (P["valveHexD"] / 2.0 + 0.35, vs + 16.0),
    (0, vs + 16.0)
])
valve_socket = front_axis(valve_socket_local, 0.0, vz)
lower_body = lower_body.cut(valve_socket)

# The lower chamber neck uses two beveled annular ridges in place of fine helical threads.
nr = P["neckR"]
tr = P["threadR"]
tc = P["threadChamfer"]
neck_profile = [(rn, z_neck), (nr, z_neck)]
for i in range(2):
    z0 = P["threadStart"] + i * P["threadPitch"]
    z1 = z0 + P["threadHeight"]
    neck_profile.extend([
        (nr, z0),
        (tr - tc, z0),
        (tr, z0 + tc),
        (tr, z1 - tc),
        (tr - tc, z1),
        (nr, z1)
    ])
neck_profile.extend([
    (nr, P["neckTop"] - 0.5),
    (nr - 0.5, P["neckTop"]),
    (rn, P["neckTop"])
])
neck = turned(neck_profile)

# The brass pressure relief valve includes an insertion section, hex wrench flats, a valve bore and a movable valve needle.
valve_stem_start = vs - P["valveInsert"]
valve_end = P["valveHeadEnd"]

valve_turning = turned([
    (0, valve_stem_start),
    (P["valveStemR"] - 0.5, valve_stem_start),
    (P["valveStemR"], valve_stem_start + 0.5),
    (P["valveStemR"], vs + 1.0),
    (P["valveHeadR"], vs + 1.0),
    (P["valveHeadR"], valve_end),
    (0, valve_end)
])
valve_turning = soft_chamfer(valve_turning, ">Z", 0.55)

valve_hex = (
    cq.Workplane("XY", origin=(0, 0, vs))
    .polygon(6, P["valveHexD"])
    .extrude(P["valveHexL"])
)
valve_hex = soft_chamfer(valve_hex, "<Z", 0.25, True)

valve_bore = cq.Solid.makeCylinder(
    P["valveBoreR"],
    valve_end - valve_stem_start + 2.0,
    cq.Vector(0, 0, valve_stem_start - 1.0)
)
valve_body_local = valve_turning.union(valve_hex).cut(valve_bore)

valve_pin_local = turned([
    (0, valve_stem_start + 0.8),
    (P["valvePlungerR"], valve_stem_start + 0.8),
    (P["valvePlungerR"], valve_end),
    (2.8, valve_end),
    (2.8, valve_end + 0.6),
    (1.4, valve_end + 0.6),
    (1.4, P["valvePinEnd"] - 0.2),
    (1.2, P["valvePinEnd"]),
    (0, P["valvePinEnd"])
])
valve_body = front_axis(valve_body_local, 0.0, vz)
valve_pin = front_axis(valve_pin_local, 0.0, vz)

# The funnel basket has a hollow intake tube, a conical transition, a filter plate ledge and a flange.
funnel = turned([
    (P["funnelPipeIDR"], P["funnelBottom"]),
    (P["funnelPipeR"] - 0.3, P["funnelBottom"]),
    (P["funnelPipeR"], P["funnelBottom"] + 0.3),
    (P["funnelPipeR"], P["funnelConeZ"]),
    (P["funnelBowlR"], P["funnelBowlZ"]),
    (P["funnelTopR"], P["neckTop"]),
    (P["funnelLipR"], P["neckTop"]),
    (P["funnelLipR"], P["funnelTop"] - 0.25),
    (P["funnelLipR"] - 0.25, P["funnelTop"]),
    (30.4, P["funnelTop"]),
    (28.05, P["bottomFilterZ"] + P["filterThickness"]),
    (28.05, P["bottomFilterZ"]),
    (26.9, P["bottomFilterZ"]),
    (26.9, 64.45),
    (P["funnelPipeIDR"], 53.0)
])

# Each plate retains all 196 circular through-holes in a staggered concentric pattern.
filter_pts = []
ring_count = int(P["filterRings"])
hole_count = int(P["holes"])
previous = 0
for ring in range(1, ring_count + 1):
    accumulated = int(round(
        hole_count * ring * (ring + 1) /
        (ring_count * (ring_count + 1))
    ))
    count = accumulated - previous
    radius = P["filterR"] * ring / ring_count
    offset = (ring % 2) * pi / count
    for j in range(count):
        theta = 2.0 * pi * j / count + offset
        filter_pts.append((
            radius * math.cos(theta),
            radius * math.sin(theta)
        ))
    previous = accumulated

assert len(filter_pts) == hole_count

filter_tool = cq.Compound.makeCompound([
    cq.Solid.makeCylinder(
        P["holeR"],
        P["filterThickness"] + 2.0,
        cq.Vector(x, y, -1.0)
    )
    for x, y in filter_pts
])

bottom_filter = (
    cq.Workplane("XY")
    .circle(P["bottomFilterR"])
    .extrude(P["filterThickness"])
    .cut(filter_tool)
    .translate((0, 0, P["bottomFilterZ"]))
)
top_filter = (
    cq.Workplane("XY")
    .circle(P["topFilterR"])
    .extrude(P["filterThickness"])
    .cut(filter_tool)
    .translate((0, 0, P["topFilterZ"]))
)

# The upper chamber threaded seat has internal annular ridges, a lower sealing recess and a central through-hole.
sb = P["seatBottom"]
st = P["seatTop"]
sr = P["seatR"]
si = P["seatBoreR"]
sg = sb + P["sealGrooveDepth"]

seat = turned([
    (38.3, sb),
    (39.2, sb),
    (sr, sb + 0.8),
    (sr, 92.0),
    (39.0, st),
    (5.0, st),
    (5.0, 93.0),
    (29.0, 92.0),
    (si, 92.0),
    (si, 88.9),
    (36.3, 88.6),
    (36.3, 87.4),
    (si, 87.1),
    (si, 84.9),
    (36.3, 84.6),
    (36.3, 83.4),
    (si, 83.1),
    (si, sg),
    (38.3, sg)
])

# The two seals sit in the threaded seat recess and on the basket flange, respectively.
outer_seal = turned([
    (nr, 77.0),
    (37.0, 77.0),
    (37.0, 78.6),
    (38.15, 78.6),
    (38.15, sg),
    (nr, sg)
])

filter_seal = turned([
    (30.0, 90.0),
    (36.0, 90.0),
    (36.0, 92.0),
    (30.0, 92.0),
    (30.0, 91.0),
    (29.0, 91.0),
    (29.0, 90.5),
    (30.0, 90.5)
])

# The upper chamber exterior is a continuous octagonal frustum, while the inner wall is segmented to preserve the original cross section.
upper_outer = oct_section(
    P["upperBottom"], P["upperBottomR"],
    P["upperTop"], P["upperTopR"]
)
upper_outer = soft_fillet(
    upper_outer, P["bevel"], "not (>Z or <Z)"
)

upper_inner_lower = oct_section(
    P["upperFloor"], P["upperFloorR"],
    P["upperBreakZ"], P["upperInnerBreakR"]
)
upper_inner_upper = oct_section(
    P["upperBreakZ"], P["upperInnerBreakR"],
    P["upperTop"], P["upperInnerTopR"]
)
upper_inner = upper_inner_lower.union(upper_inner_upper)

# The spout is a solid with a sloping base and converging sides. Its inner and outer surfaces are formed separately.
def spout_piece(inside):
    z0 = P["upperBreakZ"]
    z1 = P["upperTop"]
    root = P["upperInnerBreakR"] if inside else P["upperBreakR"]
    tip = (
        P["upperInnerTopR"] if inside else P["upperTopR"]
    ) + P["spoutExtension"]
    wall = P["spoutWall"] if inside else 0.0
    back = 38.0
    wedge = xz_prism([
        (-back, z0),
        (-root, z0),
        (-tip, z1),
        (-back, z1)
    ], 46.0)

    outer_tip = P["upperTopR"] + P["spoutExtension"]
    slope = (
        (P["spoutRootWidth"] - P["spoutTipWidth"]) / 2.0
        / (outer_tip - P["upperBreakR"])
    )

    def half_width(x):
        return (
            P["spoutRootWidth"] / 2.0
            + slope * (x + P["upperBreakR"])
            - wall * math.sqrt(1.0 + slope * slope)
        )

    x0 = -outer_tip - 5.0
    x1 = -back + 2.0
    trims = []
    for sign in (-1.0, 1.0):
        points = [
            (x0, sign * half_width(x0)),
            (x1, sign * half_width(x1)),
            (x1, sign * 27.0),
            (x0, sign * 27.0)
        ]
        trim = (
            cq.Workplane("XY", origin=(0, 0, z0 - 1.0))
            .polyline(points)
            .close()
            .extrude(z1 - z0 + 2.0)
        )
        trims.append(trim.val())

    wedge = wedge.cut(cq.Compound.makeCompound(trims))
    wedge = soft_fillet(
        wedge,
        1.0 if inside else 2.5,
        "not (>Z or <Z or |Z)"
    )
    return wedge


spout_outer = spout_piece(False)
spout_inner = spout_piece(True)

upper_blank = upper_outer.union(spout_outer)
upper_void = upper_inner.union(spout_inner)
upper_body = upper_blank.cut(upper_void)

# The outlet tube socket extends through the upper chamber base plate.
chimney_socket = cq.Solid.makeCylinder(
    5.0,
    P["upperFloor"] - P["upperBottom"] + 2.0,
    cq.Vector(0, 0, P["upperBottom"] - 1.0)
)
upper_body = upper_body.cut(chimney_socket)

# The capacity plate matches the chamber wall angle, is recessed 0.3 mm and has six capacity grooves machined into its face.
wall_slope = (
    (P["upperTopR"] - P["upperBottomR"])
    / (P["upperTop"] - P["upperBottom"])
)
wall_angle = math.degrees(math.atan(wall_slope))
tag_center_y = P["tagRecess"] - P["tagThickness"] / 2.0

badge_local = (
    cq.Workplane("XY")
    .box(P["tagWidth"], P["tagThickness"], P["tagHeight"])
    .translate((0, tag_center_y, 0))
)
badge_local = soft_fillet(badge_local, 0.65, "|Y")


def place_badge(piece):
    return (
        piece.rotate((0, 0, 0), (1, 0, 0), wall_angle)
        .translate((0, -upper_radius(P["tagZ"]), P["tagZ"]))
    )


badge_pocket = place_badge(badge_local)
upper_body = upper_body.cut(badge_pocket)

mark_points = [
    ((i - (P["n"] - 1) / 2.0) * 3.0, 0.0)
    for i in range(int(P["n"]))
]
engraving = (
    cq.Workplane(
        "XZ",
        origin=(0, P["tagRecess"] - P["tagThickness"] + 0.3, 0)
    )
    .pushPoints(mark_points)
    .slot2D(3.0, 0.8, 90.0)
    .extrude(0.6)
)
badge = place_badge(badge_local.cut(engraving))

# The central outlet tube extends 3 mm into the upper chamber base plate and has a continuously tapering flow passage.
cz = P["chimneyTop"]
chimney = turned([
    (P["chimneyBoreR"], P["upperBottom"]),
    (4.95, P["upperBottom"]),
    (4.95, P["upperFloor"]),
    (P["chimneyFootR"], P["upperFloor"]),
    (P["chimneyFootR"], 100.0),
    (9.0, 103.0),
    (P["chimneyTopR"], cz - 0.3),
    (P["chimneyTopR"] - 0.3, cz),
    (3.5, cz),
    (P["chimneyBoreR"], 103.0)
])

cap = turned([
    (0, P["capBottom"]),
    (P["capR"], P["capBottom"]),
    (P["capR"], 180.0),
    (5.0, P["capTop"]),
    (0, P["capTop"])
])

bridge_height = P["capBottom"] - cz
bridge = (
    cq.Workplane("XY")
    .box(3.0, 2.0, bridge_height)
    .translate((0, 0, cz + bridge_height / 2.0))
)
bridge = soft_fillet(bridge, 0.3, "|Z")
bridge_front = bridge.translate((0, -4.5, 0))
bridge_back = bridge.translate((0, 4.5, 0))

# The thin-walled octagonal lid has separately formed shallow outer and inner slopes.
lid_rim = oct_section(
    P["upperTop"], P["lidR"],
    P["lidRimTop"], P["lidR"]
)
lid_rim = soft_fillet(lid_rim, 0.45, face="<Z")

lid_roof = oct_section(
    P["lidRimTop"], P["lidR"],
    P["lidTop"], P["lidCrownR"]
)
lid_roof = soft_fillet(lid_roof, 0.8, face=">Z")

lid_inside = oct_section(
    P["upperTop"], P["lidInnerR"],
    P["lidInnerTop"], 12.0
)
lid = lid_rim.union(lid_roof).cut(lid_inside)

# The lid hinge tab is joined to the lid, with a pin bore through the tab.
hx = P["hingeX"]
hz = P["hingeZ"]

lever = xz_prism([
    (45.0, 193.6),
    (49.7, 193.6),
    (50.1, 191.6),
    (57.8, 191.6),
    (62.0, 194.0),
    (62.0, 198.3),
    (45.0, 198.3)
], 8.0)
lever = soft_fillet(lever, 0.45, "|Y")

hinge_drill = cq.Solid.makeCylinder(
    P["hingeClearanceR"],
    24.0,
    cq.Vector(hx, -12.0, hz),
    cq.Vector(0, 1, 0)
)
lid = lid.union(lever).cut(hinge_drill)

# The knob mounting hole has a counterbore machined from the underside of the lid.
knob_seat_z = P["lidInnerTop"] + 0.6
knob_hole = turned([
    (0, P["lidInnerTop"] - 3.0),
    (P["boltCounterboreD"] / 2.0, P["lidInnerTop"] - 3.0),
    (P["boltCounterboreD"] / 2.0, knob_seat_z),
    (P["boltClearanceD"] / 2.0, knob_seat_z),
    (P["boltClearanceD"] / 2.0, P["lidTop"] + 2.0),
    (0, P["lidTop"] + 2.0)
])
lid = lid.cut(knob_hole)

# The black insulating knob has a blind hole in its base.
knob = turned([
    (P["knobBoltR"] + 0.03, P["lidTop"]),
    (P["knobBaseR"], P["lidTop"]),
    (P["knobBaseR"], 203.0),
    (8.0, 205.0),
    (8.0, 209.0),
    (P["knobMaxR"], 215.0),
    (P["knobMaxR"], P["h"] - 2.0),
    (12.0, P["h"]),
    (0, P["h"]),
    (0, 211.0),
    (P["knobBoltR"] + 0.03, 211.0)
])
knob = soft_fillet(knob, 0.8, face=">Z")

# The knob retaining screw head sits in the counterbore and has a straight slot on its underside.
knob_screw = turned([
    (0, 197.6),
    (3.6, 197.6),
    (4.0, 198.0),
    (4.0, knob_seat_z),
    (P["knobBoltR"], knob_seat_z),
    (P["knobBoltR"], 210.3),
    (1.7, 210.6),
    (0, 210.6)
])
screw_slot = (
    cq.Workplane("XY", origin=(0, 0, 197.3))
    .slot2D(5.6, 0.9)
    .extrude(1.1)
)
knob_screw = knob_screw.cut(screw_slot)

# The lid lift pad clips onto the aluminum tab inside the pad.
thumb_pad = (
    cq.Workplane("XY")
    .box(12.0, 12.0, 5.0)
    .translate((64.6, 0, 197.0))
)
thumb_pad = soft_fillet(thumb_pad, 1.5, "|Z")
thumb_pad = soft_fillet(
    thumb_pad, 0.8, "not %CIRCLE", ">Z"
)
thumb_pad = thumb_pad.cut(lever)

# The inner surface of the metal handle mount fits the inclined upper chamber sidewall precisely.
zb0 = P["bracketBottom"]
zb1 = P["bracketTop"]

mount = xz_prism([
    (upper_radius(zb0), zb0),
    (51.6, zb0),
    (51.6, zb1),
    (upper_radius(zb1), zb1)
], P["bracketWidth"])

# A load-bearing tab is embedded in the handle.
tang = (
    cq.Workplane("XY")
    .box(15.2, 7.8, 12.4)
    .translate((57.9, 0, P["gripBoltZ"]))
)
tang = soft_fillet(tang, 2.0, "|Y")

# The rounded tops of both hinge lugs are concentric with the transverse hinge pin.
ear = (
    cq.Workplane("XY")
    .box(8.0, P["earWidth"], 22.5)
    .translate((hx, 0, 187.75))
)
ear = soft_fillet(ear, 3.6, "|Y", ">Z")

ear_a = ear.translate((0, P["earOffset"], 0))
ear_b = ear.translate((0, -P["earOffset"], 0))

bracket_blank = mount.union(tang).union(ear_a).union(ear_b)

# The heat-resistant handle follows the original profile, with both sides rounded and a mating slot cut for the mount.
grip_points = []
for pair in P["grip"].split():
    values = pair.split(",")
    grip_points.append((float(values[0]), float(values[1])))

grip = xz_prism(grip_points, P["gripD"])
grip = soft_fillet(grip, P["bevel"], "|Y")
grip = soft_fillet(
    grip, 1.35, "not %CIRCLE", ">Y or <Y"
)
grip = grip.cut(bracket_blank)

# The transverse handle screw has a standard through-hole with counterbores on both sides.
gh = P["gripD"] / 2.0
gs = gh - P["gripBoltHeadDepth"]
gx = P["gripBoltX"]
gz = P["gripBoltZ"]
clear_r = P["boltClearanceD"] / 2.0
cb_r = P["boltCounterboreD"] / 2.0

grip_drill_local = turned([
    (0, -gh - 3.0),
    (cb_r, -gh - 3.0),
    (cb_r, -gs),
    (clear_r, -gs),
    (clear_r, gs),
    (cb_r, gs),
    (cb_r, gh + 3.0),
    (0, gh + 3.0)
])
grip_drill = front_axis(grip_drill_local, gx, gz)
grip = grip.cut(grip_drill)

bracket_tools = cq.Compound.makeCompound([
    hinge_drill, grip_drill.val()
])
bracket = bracket_blank.cut(bracket_tools)

# The double-ended handle fastener has a modeled hex socket.
grip_bolt_local = turned([
    (0, -gh),
    (3.45, -gh),
    (3.9, -gh + 0.45),
    (3.9, -gs),
    (2.0, -gs),
    (2.0, gs),
    (3.9, gs),
    (3.9, gh - 0.45),
    (3.45, gh),
    (0, gh)
])
grip_bolt_socket = (
    cq.Workplane("XY", origin=(0, 0, gh - 1.15))
    .polygon(6, 3.5)
    .extrude(1.8)
)
grip_bolt = front_axis(
    grip_bolt_local.cut(grip_bolt_socket), gx, gz
)

# The shoulders of the transverse lid hinge pin contact both hinge lugs.
pin_half = P["hingeHalfLength"]
ear_outer = P["earOffset"] + P["earWidth"] / 2.0

hinge_pin_local = turned([
    (0, -pin_half),
    (2.6, -pin_half),
    (3.0, -pin_half + 0.4),
    (3.0, -ear_outer),
    (P["hingeR"], -ear_outer),
    (P["hingeR"], ear_outer),
    (3.0, ear_outer),
    (3.0, pin_half - 0.4),
    (2.6, pin_half),
    (0, pin_half)
])
hinge_pin = front_axis(hinge_pin_local, hx, hz)

# The assembly is organized by function and material, retaining separate solids and actual mating interfaces.
PARTS = {
    "Octagonal lower chamber and neck": bundle(lower_body, neck),
    "Brass pressure relief valve": bundle(valve_body, valve_pin),
    "Funnel basket": funnel.val(),
    "Upper and lower filter plates": bundle(bottom_filter, top_filter),
    "Chamber rim seals": bundle(outer_seal, filter_seal),
    "Octagonal upper chamber and spout": bundle(upper_body, badge),
    "Threaded seat and outlet tube": bundle(
        seat, chimney, cap, bridge_front, bridge_back
    ),
    "Hinged lid": lid.val(),
    "Knob and lid lift pad": bundle(knob, thumb_pad),
    "Heat-resistant handle": grip.val(),
    "Handle mount and hinge lugs": bracket.val(),
    "Hinge pin and fasteners": bundle(hinge_pin, grip_bolt, knob_screw)
}

MATERIALS = {
    "Octagonal lower chamber and neck": "aluminumCast",
    "Brass pressure relief valve": "brass",
    "Funnel basket": "aluminum",
    "Upper and lower filter plates": "steel",
    "Chamber rim seals": "rubber",
    "Octagonal upper chamber and spout": "aluminumCast",
    "Threaded seat and outlet tube": "aluminum",
    "Hinged lid": "aluminumCast",
    "Knob and lid lift pad": "polymer",
    "Heat-resistant handle": "polymer",
    "Handle mount and hinge lugs": "steel",
    "Hinge pin and fasteners": "steelDark"
}

DENSITIES = {
    "Octagonal lower chamber and neck": P["rho"],
    "Brass pressure relief valve": P["brassDensity"],
    "Funnel basket": P["rho"],
    "Upper and lower filter plates": P["steelDensity"],
    "Chamber rim seals": P["rubberDensity"],
    "Octagonal upper chamber and spout": P["rho"],
    "Threaded seat and outlet tube": P["rho"],
    "Hinged lid": P["rho"],
    "Knob and lid lift pad": P["polymerDensity"],
    "Heat-resistant handle": P["polymerDensity"],
    "Handle mount and hinge lugs": P["steelDensity"],
    "Hinge pin and fasteners": P["steelDensity"]
}

result = cq.Compound.makeCompound(list(PARTS.values()))

# The net aluminum mass is calculated by directly summing the boundary representation volumes of the aluminum solids and applying the aluminum density.
aluminum_volume = sum(
    shape.Volume()
    for name, shape in PARTS.items()
    if MATERIALS[name] in ("aluminum", "aluminumCast")
)
aluminum_mass = aluminum_volume * P["rho"] / 1000.0

# The lower chamber geometric volume is the sum of the octagonal cavity and the circular neck cavity.
neck_capacity = pi * rn * rn * (P["neckTop"] - z_neck)
boiler_capacity = (
    boiler_cavity.val().Volume() + neck_capacity
) / 1000.0

# The reference water fill volume is the cavity volume below the 56 mm level minus the funnel envelope volume.
fill_z = P["level"]
fill_radius = (
    a + (ri_shoulder - a)
    * (fill_z - z_low) / (z_shoulder - z_low)
)
fill_raw = (
    oct_area_factor * a * a * (z_low - P["base"])
    + oct_frustum_volume(a, fill_radius, fill_z - z_low)
)

pipe_submerged = max(
    0.0,
    min(fill_z, P["funnelConeZ"]) - P["funnelBottom"]
)
displacement = pi * P["funnelPipeR"] ** 2 * pipe_submerged

cone_submerged = max(
    0.0,
    min(fill_z, P["funnelBowlZ"]) - P["funnelConeZ"]
)
cone_radius = (
    P["funnelPipeR"]
    + (P["funnelBowlR"] - P["funnelPipeR"])
    * cone_submerged
    / (P["funnelBowlZ"] - P["funnelConeZ"])
)
displacement += cone_volume(
    P["funnelPipeR"], cone_radius, cone_submerged
)

reference_fill = (fill_raw - displacement) / 1000.0
filter_open_area = len(filter_pts) * pi * P["holeR"] ** 2
filter_open_ratio = (
    100.0 * filter_open_area
    / (pi * P["bottomFilterR"] ** 2)
)

METRICS = [
    {
        "label": "Net aluminum mass",
        "value": round(aluminum_mass, 2),
        "unit": "g",
        "note": "Net solid volume of aluminum parts multiplied by aluminum density, excluding valve, filter plates, seals and handle"
    },
    {
        "label": "Lower chamber geometric volume",
        "value": round(boiler_capacity, 2),
        "unit": "mL",
        "note": "Empty cavity up to the neck rim, without deducting funnel or valve core displacement"
    },
    {
        "label": "Reference water fill volume",
        "value": round(reference_fill, 2),
        "unit": "mL",
        "note": "Water level 56 mm above the base, less funnel envelope volume; geometric reference only, not a verified pressure rating"
    },
    {
        "label": "Total hole area per filter plate",
        "value": round(filter_open_area, 2),
        "unit": "mm²",
        "note": "196 circular through-holes per plate, each 1.30 mm in diameter"
    },
    {
        "label": "Bottom filter plate open area %",
        "value": round(filter_open_ratio, 2),
        "unit": "%",
        "note": "Ratio of total filter hole area to full bottom filter disc area"
    }
]
