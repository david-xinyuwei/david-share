import cadquery as cq
import math

P = {
    # Drawing Dimensions, mm
    "D": 32,
    "h": 60,
    "d": 14,
    "o": 1.6,
    "J": 9.52,
    "L": 40,
    "H": 22,
    "l": 35,
    "A": 28,
    "k": 35,
    # Top Boss Est. from Front View
    "U": 20,
    "a": 6,
    # Internal Design Assumptions
    "f": 4,
    "s": 8,
    "w": 0.8,
    "e": 2,
    "c": 0.3,
    "bodyFillet": 0.8,
    "coilFillet": 2.0,
    "endChamfer": 0.5,
    "seatLead": 1.2,
    "tubeStep": 0.2,
    "tubeStepLength": 0.9,
    "capDiameter": 22,
    "sealRadius": 9.0,
    "sealWidth": 2.0,
    "sealDepth": 1.6,
    "keyOffset": 4.5,
    "keyLength": 6.0,
    "keyWidth": 2.4,
    "keyDepth": 2.0,
    "keyClearance": 0.1,
    "toolOverrun": 1.0,
    # Density, g/cm³
    "rb": 8.50,
    "rc": 8.96,
    "rp": 1.40,
    "rs": 1.15,
}

DENSITY = P["rb"]
NAME = "EEV Body Assembly"

D, h, d, o = P["D"], P["h"], P["d"], P["o"]
J, L, H, l = P["J"], P["L"], P["H"], P["l"]
A, k, U, a = P["A"], P["k"], P["U"], P["a"]
f, s, w, e, c = P["f"], P["s"], P["w"], P["e"], P["c"]

R = D / 2
boreR = d / 2
throatR = o / 2
tubeR = J / 2
tubeInnerR = tubeR - w
tipR = tubeR - P["tubeStep"]
stepLength = P["tubeStepLength"]
capR = P["capDiameter"] / 2
capZ = h - f
seatZ = f + s
pad = P["toolOverrun"]
sealR = P["sealRadius"]
sealW = P["sealWidth"]
sealD = P["sealDepth"]

# Coordinate definition: The body bottom face is at Z=0, the side tube extends along +X, and the bottom tube extends along -Z.
# Side projection is measured from the tangent plane of the body OD, and bottom projection from the body bottom face.
assert tubeInnerR > 0
assert tipR > tubeInnerR
assert P["endChamfer"] < w
assert 0 < stepLength < min(e, f)
assert seatZ < H - tubeInnerR
assert H + tubeInnerR < capZ
assert throatR + P["seatLead"] < boreR
assert s > P["seatLead"] + c
assert boreR < sealR - sealW / 2
assert sealR + sealW / 2 < capR
assert capR < R
assert P["keyDepth"] < f
assert sealD < f
assert U < A


def turned(profile):
    # The meridional section uses radius and axial height as coordinates and is revolved about the Z axis to generate an exact solid of revolution.
    return (
        cq.Workplane("XZ")
        .polyline(profile)
        .close()
        .revolve(360, (0, 0), (0, 1))
    )


def finish_rim(wp, face_selector, size, rounded=False):
    # Local fillets or chamfers are applied only to unmachined edges of cylindrical end faces.
    for factor in (1.0, 0.5, 0.25):
        try:
            edge_set = wp.faces(face_selector).edges("%CIRCLE")
            if rounded:
                return edge_set.fillet(size * factor)
            return edge_set.chamfer(size * factor)
        except Exception:
            if factor == 0.25:
                raise


def tube_profile(insert, extension):
    # The inserted tube sections have reduced diameters, retaining the locating shoulders and full exposed tube OD.
    return [
        (tipR, -insert),
        (tipR, -insert + stepLength),
        (tubeR, -insert + stepLength),
        (tubeR, extension),
    ]


def copper_tube(insert, extension):
    # The local Z axis points outward from the tube opening, with the mating section inserted into the body extending in the negative direction.
    blank = turned(
        [(0, -insert)]
        + tube_profile(insert, extension)
        + [(0, extension)]
    )
    blank = finish_rim(blank, ">Z", P["endChamfer"])
    passage = cq.Solid.makeCylinder(
        tubeInnerR,
        insert + extension + 2 * pad,
        cq.Vector(0, 0, -insert - pad),
        cq.Vector(0, 0, 1),
    )
    return blank.cut(passage)


def side_position(wp):
    return (
        wp.rotate((0, 0, 0), (0, 1, 0), 90)
        .translate((R, 0, H))
    )


# ------------------------------------------------------------
# 1. Brass body profile: A turned cylindrical part has a chamfered bottom end and a rounded upper rim.
# ------------------------------------------------------------
body = cq.Workplane("XY").circle(R).extrude(h)
body = finish_rim(body, "<Z", c)
body = finish_rim(body, ">Z", P["bodyFillet"], True)

# ------------------------------------------------------------
# 2. Axial machining tool solids.
# From bottom to top, the features are the stepped bottom tube socket, orifice, conical valve seat,
# main valve chamber and upper end cap recess. The bottom tube extends through the full lower end wall thickness.
# ------------------------------------------------------------
bottomSocket = [
    (radius, -axial)
    for radius, axial in reversed(tube_profile(f, pad))
]

axialProfile = (
    [(0, -pad)]
    + bottomSocket
    + [
        (throatR + c, f),
        (throatR, f + c),
        (throatR, seatZ - P["seatLead"]),
        (throatR + P["seatLead"], seatZ),
        (boreR, seatZ),
        (boreR, capZ),
        (capR, capZ),
        (capR, h + pad),
        (0, h + pad),
    ]
)

axialTool = turned(axialProfile)

# The side tube mounting bore is coaxial with the transverse passage and opens directly into the main valve chamber.
sideProfile = (
    [
        (0, -R),
        (tubeInnerR, -R),
        (tubeInnerR, -e),
    ]
    + tube_profile(e, pad)
    + [(0, pad)]
)

sideTool = side_position(turned(sideProfile))
cavityTool = axialTool.union(sideTool)
body = body.cut(cavityTool)

# ------------------------------------------------------------
# 3. Brass sealing end cap.
# The upper end wall is assumed to be a separate recessed end cap with its outer face flush with the body.
# The lower face has an annular seal groove, and the upper face has two oblong anti-rotation slots.
# ------------------------------------------------------------
cap = (
    cq.Workplane("XY", origin=(0, 0, capZ))
    .circle(capR)
    .extrude(f)
)
cap = finish_rim(cap, "<Z", c)

sealGrooveTool = (
    cq.Workplane("XY", origin=(0, 0, capZ - pad))
    .circle(sealR + sealW / 2)
    .circle(sealR - sealW / 2)
    .extrude(sealD + pad)
)
cap = cap.cut(sealGrooveTool)

keyPoints = [
    (-P["keyOffset"], 0),
    (P["keyOffset"], 0),
]

keySlotTool = (
    cq.Workplane("XY", origin=(0, 0, h - P["keyDepth"]))
    .pushPoints(keyPoints)
    .slot2D(P["keyLength"], P["keyWidth"], 90)
    .extrude(P["keyDepth"] + pad)
)
cap = cap.cut(keySlotTool)

# The seal ring is modeled with a circular cross section, neglecting local compression.
seal = cq.Solid.makeTorus(
    sealR,
    sealD / 2,
    cq.Vector(0, 0, capZ + sealD / 2),
    cq.Vector(0, 0, 1),
)

# ------------------------------------------------------------
# 4. Two copper tubes have actual wall thicknesses, through bores and stepped insertion sections.
# ------------------------------------------------------------
sideTube = side_position(copper_tube(e, L))

bottomTube = (
    copper_tube(f, l)
    .rotate((0, 0, 0), (0, 1, 0), 180)
)

# ------------------------------------------------------------
# 5. Solid engineering plastic coil base and top boss.
# The central diameter dimension in the top view is not interpreted as a separate through hole in the top face.
# The OD, height and top boss dimensions are reconstructed from the front view.
# ------------------------------------------------------------
coil = (
    cq.Workplane("XY", origin=(0, 0, h))
    .circle(A / 2)
    .extrude(k)
)
coil = finish_rim(coil, "<Z", c)
coil = finish_rim(coil, ">Z", P["coilFillet"], True)

topBoss = (
    cq.Workplane("XY", origin=(0, 0, h + k))
    .circle(U / 2)
    .extrude(a)
)
topBoss = finish_rim(topBoss, ">Z", P["endChamfer"])
coil = coil.union(topBoss)

# The anti-rotation keys at the bottom of the coil base fit into the oblong end cap slots with assembly clearance.
keyGap = P["keyClearance"]
keys = (
    cq.Workplane(
        "XY",
        origin=(0, 0, h - P["keyDepth"] + keyGap),
    )
    .pushPoints(keyPoints)
    .slot2D(
        P["keyLength"] - 2 * keyGap,
        P["keyWidth"] - 2 * keyGap,
        90,
    )
    .extrude(P["keyDepth"])
)
coil = coil.union(keys)

# ------------------------------------------------------------
# 6. Part assembly: Each part retains its own solid and material, with no double counting of volume.
# ------------------------------------------------------------
PARTS = {
    "Brass Body": body.val(),
    "Sealing End Cap": cap.val(),
    "Seal Ring": seal,
    "Side Tube": sideTube.val(),
    "Bottom Tube": bottomTube.val(),
    "Coil Base and Top Boss": coil.val(),
}

MATERIALS = {
    "Brass Body": "brass",
    "Sealing End Cap": "brass",
    "Seal Ring": "rubber",
    "Side Tube": "copper",
    "Bottom Tube": "copper",
    "Coil Base and Top Boss": "polymer",
}

DENSITIES = {
    "Brass Body": P["rb"],
    "Sealing End Cap": P["rb"],
    "Seal Ring": P["rs"],
    "Side Tube": P["rc"],
    "Bottom Tube": P["rc"],
    "Coil Base and Top Boss": P["rp"],
}

result = cq.Compound.makeCompound(list(PARTS.values()))

# ------------------------------------------------------------
# 7. Main drawing dimensions, inferred features and additional engineering quantities.
# ------------------------------------------------------------
METRICS = [
    {
        "label": "Main Chamber Straight Height",
        "value": round(capZ - seatZ, 2),
        "unit": "mm",
        "note": (
            f"Body Ø{D}×{h}, bore Ø{d};"
            f"Upper and lower end walls each assumed to be{f}, valve seat thickness assumed to be{s}"
        ),
    },
    {
        "label": "Coil Base OD",
        "value": round(float(A), 2),
        "unit": "mm",
        "note": (
            f"Base Height{k}, modeled as solid plastic;"
            f"Top boss estimated from the front view as Ø{U}×{a}"
        ),
    },
    {
        "label": "Tube ID",
        "value": round(J - 2 * w, 2),
        "unit": "mm",
        "note": (
            f"Both tubes have an OD of Ø{J},"
            f"Assumed tube wall thickness{w}, side tube insertion depth{e}, bottom tube insertion depth{f}"
        ),
    },
    {
        "label": "Side Tube Axis Height",
        "value": round(float(H), 2),
        "unit": "mm",
        "note": (
            f"Referenced to the body bottom face;"
            f"Side tube projection from the body OD{L}, bottom tube projection from the bottom face{l}"
        ),
    },
    {
        "label": "Orifice Cross-Sectional Area",
        "value": round(math.pi * throatR ** 2, 3),
        "unit": "mm²",
        "note": (
            f"Orifice Ø{o}, calculated at the minimum circular cross section;"
            f"The conical valve seat and bore depth are inferred, and the area occupied by the valve needle is not deducted."
        ),
    },
]
