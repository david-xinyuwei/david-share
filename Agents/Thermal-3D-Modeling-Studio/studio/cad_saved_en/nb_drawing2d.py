import cadquery as cq
import math

P = {
    "w": 62.0, "d": 58.0, "h": 7.0,
    "R": 6.0, "t": 0.8,
    "ow": 44.0, "oh": 5.2, "tol": 0.2,
    "x": 28.0, "z": 31.0,
    "di": 32.0, "od": 48.0, "hub": 15.0, "n": 41,
    "e": 9.0, "et": 1.2, "bore": 2.5,
    "hole1X": -4.5, "hole1Z": 49.0,
    "hole2X": -4.5, "hole2Z": 9.0,
    "hole3X": 46.0, "hole3Z": -4.5,
    "gap": 0.3, "web": 0.4,
    "root": 18.0, "bt": 0.35, "turn": 16.0,
    "ch": 0.2,
    "label": 11.0, "film": 0.06,
    "labelDepth": 0.3, "labelClearance": 0.1,
    "rs": 7.90, "rp": 1.40
}

NAME = "Laptop Centrifugal Fan"
DENSITY = P["rp"]

# The front view uses the upper left corner of the housing as the dimensional datum. Right and down are positive.
# Solid coordinate conversion: X=x, Y=d-z, and Z is the axial height, with Z=0 at the bottom face.
# The side view is taken from the negative Y direction, and right-side View A is taken from the positive X direction.
W, D, H = P["w"], P["d"], P["h"]
T, R = P["t"], P["R"]
CX, CY = P["x"], D - P["z"]
N = int(P["n"])
gap, web = P["gap"], P["web"]
eps = P["tol"]
ch = P["ch"]

axis0 = (0, 0, 0)
axisZ = (0, 0, 1)

holes = [
    (P["hole1X"], D - P["hole1Z"]),
    (P["hole2X"], D - P["hole2Z"]),
    (P["hole3X"], D - P["hole3Z"])
]

ri = P["root"] / 2
ro = P["od"] / 2
rh = P["hub"] / 2
diskBottom = T + gap
bladeBottom = diskBottom + web
bladeTop = H - T - gap
bladeHeight = bladeTop - bladeBottom
innerHeight = H - 2 * T

assert 0 < T < R
assert bladeHeight > 0
assert 0 < rh < ri < ro
assert P["oh"] <= innerHeight
assert P["ow"] <= D - 2 * R
assert min(CX, W - CX, CY, D - CY) > ro + T
assert P["labelDepth"] > P["film"]
assert P["label"] / 2 + P["labelClearance"] < rh - ch


def soft_chamfer(part, face_selector, size, edge_selector="not %CIRCLE"):
    for amount in (size, size / 2, size / 4):
        try:
            return part.faces(face_selector).edges(edge_selector).chamfer(amount)
        except Exception:
            continue
    return part


def rounded_block(length, width, height, radius):
    block = cq.Workplane("XY").box(length, width, height)
    return block.edges("|Z").fillet(radius)


# 1. Lower housing: The 0.8 mm base plate and peripheral wall of equal thickness are formed as one piece.
# The outer profile retains the 62×58 dimensions and R6 corners. The cavity uses concentric offset fillets.
shellHeight = H - T
body = rounded_block(W, D, shellHeight, R)
body = body.translate((W / 2, D / 2, shellHeight / 2))

# The three mounting lugs are flush with the base. Each has a rounded end of width 9, thickness 1.2, and a modeled through-hole of diameter 2.5.
# The lug roots extend into the housing profile. The cavity is then cut in a single operation to keep the lugs clear of the impeller.
neck = P["e"] / 2 + T
ear = (
    cq.Workplane("XY")
    .slot2D(P["e"] + neck, P["e"])
    .extrude(P["et"])
)
ear = (
    ear.faces(">Z")
    .workplane()
    .pushPoints([(-neck / 2, 0)])
    .hole(P["bore"])
)
ear = ear.translate((neck / 2, 0, 0))

earSolids = []
for i, (hx, hy) in enumerate(holes):
    tab = ear if i < 2 else ear.rotate(axis0, axisZ, -90)
    earSolids.append(tab.translate((hx, hy, 0)).val())

body = body.union(cq.Compound.makeCompound(earSolids))
body = soft_chamfer(body, "<Z", ch)

# The cavity extends to the top cover mating face, preserving the actual base plate and peripheral wall thicknesses.
cavity = rounded_block(
    W - 2 * T,
    D - 2 * T,
    innerHeight + eps,
    R - T
)
cavity = cavity.translate((
    W / 2,
    D / 2,
    T + (innerHeight + eps) / 2
))

# Outlet in View A: The clear opening measures 44×5.2 and is assumed to be centered on the right wall.
# An additional 0.1 mm lip remains above and below the opening.
outlet = (
    cq.Workplane("XY")
    .box(T + 2 * eps, P["ow"], P["oh"])
    .translate((W - T / 2, D / 2, H / 2))
)
airTool = cavity.union(outlet)
body = body.cut(airTool)

# 2. Metal top cover: The 0.8 mm sheet has an R6 outer profile and a modeled axial inlet hole.
cover = rounded_block(W, D, T, R)
cover = soft_chamfer(cover, ">Z", ch)
cover = (
    cover.faces(">Z")
    .workplane()
    .pushPoints([(CX - W / 2, CY - D / 2)])
    .cskHole(P["di"], P["di"] + 2 * ch, 90)
)
cover = cover.translate((W / 2, D / 2, H - T / 2))

# 3. Impeller disk and hub: A 0.3 mm axial gap is provided below the disk.
# The impeller disk has an outside diameter of 48 and a thickness of 0.4. The hub has an outside diameter of 15.
disk = (
    cq.Workplane("XY")
    .circle(ro)
    .extrude(web)
    .translate((CX, CY, diskBottom))
)

hub = cq.Workplane("XY").circle(rh).extrude(bladeHeight)
hub = soft_chamfer(hub, ">Z", ch, "%CIRCLE")
hub = hub.translate((CX, CY, bladeBottom))

# A shallow circular nameplate recess is machined into the top of the hub. The film sits on the floor of the recess.
seatRadius = P["label"] / 2 + P["labelClearance"]
seatBottom = bladeTop - P["labelDepth"]
seatTool = (
    cq.Workplane("XY")
    .circle(seatRadius)
    .extrude(P["labelDepth"] + eps)
    .translate((CX, CY, seatBottom))
)
hub = hub.cut(seatTool)
rotorBase = disk.union(hub)

label = (
    cq.Workplane("XY")
    .circle(P["label"] / 2)
    .extrude(P["film"])
    .translate((CX, CY, seatBottom))
)

# 4. The impeller has 41 forward-curved blades.
# The blade root centerline is assumed to start radially at a radius of 9,
# and the blade tip centerline lies at a radius of 24, advanced 16 degrees in the positive direction of rotation.
# The exact arc radius is calculated from the two specified endpoints and the tangent at the blade root.
# A rectangular section is revolved to form constant-thickness circular-arc blades without polyline approximation.
phase = math.radians(P["turn"])
tipX = ro * math.cos(phase)
tipY = ro * math.sin(phase)
dx = tipX - ri
dy = tipY
curveRadius = (dx * dx + dy * dy) / (2 * dy)
arcRadians = 2 * math.atan2(dy, dx)
arcDegrees = math.degrees(arcRadians)
halfBlade = P["bt"] / 2

assert curveRadius > halfBlade
assert 2 * math.pi * ri / N > P["bt"]

# Both ends are extended and then trimmed with coaxial cylinders to ensure accurate blade root and tip envelopes.
extension = P["bt"] + eps
extraAngle = math.degrees(extension / curveRadius)
profile = [
    (curveRadius - halfBlade, bladeBottom),
    (curveRadius + halfBlade, bladeBottom),
    (curveRadius + halfBlade, bladeTop),
    (curveRadius - halfBlade, bladeTop)
]

bladeBlank = (
    cq.Workplane("XZ")
    .polyline(profile)
    .close()
    .revolve(arcDegrees + 2 * extraAngle, (0, 0), (0, 1))
    .rotate(axis0, axisZ, -90 - extraAngle)
    .translate((ri, curveRadius, 0))
)

trimHeight = bladeHeight + 2 * eps
rootTrim = cq.Solid.makeCylinder(
    ri,
    trimHeight,
    cq.Vector(0, 0, bladeBottom - eps)
)
rootTrim = rootTrim.rotate(axis0, axisZ, 90)

tipTrim = (
    cq.Workplane("XY")
    .circle(ro + 2 * extension)
    .circle(ro)
    .extrude(trimHeight)
    .translate((0, 0, bladeBottom - eps))
)

trimTools = cq.Compound.makeCompound([rootTrim, tipTrim.val()])
bladeMaster = bladeBlank.cut(trimTools).val()

# All 41 blades are retained without individual Boolean unions.
# The bottom face of each blade mates exactly with the top face of the impeller disk without volumetric overlap.
bladeSolids = [
    bladeMaster.rotate(axis0, axisZ, i * 360.0 / N)
    .translate((CX, CY, 0))
    for i in range(N)
]
blades = cq.Compound.makeCompound(bladeSolids)

# 5. Assembly and materials.
# The lower housing, mounting lugs and impeller are assumed to be engineering plastic, and the top cover is assumed to be stainless steel.
# The motor, bearings, wiring harness and volute tongue are not modeled and are excluded from the solid mass.
PARTS = {
    "Lower Housing and Mounting Lugs": body.val(),
    "Inlet Top Cover": cover.val(),
    "Impeller Disk and Hub": rotorBase.val(),
    "Forward-Curved Blade Set": blades,
    "Hub Nameplate": label.val()
}

MATERIALS = {
    "Lower Housing and Mounting Lugs": "polymer",
    "Inlet Top Cover": "steel",
    "Impeller Disk and Hub": "polymer",
    "Forward-Curved Blade Set": "polymer",
    "Hub Nameplate": "polymerLight"
}

DENSITIES = {
    "Lower Housing and Mounting Lugs": P["rp"],
    "Inlet Top Cover": P["rs"],
    "Impeller Disk and Hub": P["rp"],
    "Forward-Curved Blade Set": P["rp"],
    "Hub Nameplate": P["rp"]
}

result = cq.Compound.makeCompound(list(PARTS.values()))

METRICS = [
    {
        "label": "Inlet Hole Diameter",
        "value": round(P["di"], 2),
        "unit": "mm",
        "note": f"Front view, hole center from left housing edge{P['x']:g}, from top edge{P['z']:g}mm"
    },
    {
        "label": "Clear Outlet Area",
        "value": round(P["ow"] * P["oh"], 2),
        "unit": "mm²",
        "note": f"Right-side View A, clear width{P['ow']:g}, clear height{P['oh']:g}mm, assumed centered"
    },
    {
        "label": "Impeller Outside Diameter",
        "value": round(P["od"], 2),
        "unit": "mm",
        "note": f"{N}forward-curved blades, hub diameter{P['hub']:g}, estimated blade root diameter{P['root']:g}mm"
    },
    {
        "label": "Axial Blade Height",
        "value": round(bladeHeight, 2),
        "unit": "mm",
        "note": f"Top and base plate thickness each{T:g}, impeller disk thickness{web:g}, top and bottom gaps each{gap:g}mm, all based on assumptions"
    },
    {
        "label": "Mounting Lug Hole Diameter",
        "value": round(P["bore"], 2),
        "unit": "mm",
        "note": f"Total of{len(holes)}through-holes, lug width{P['e']:g}, thickness{P['et']:g}mm, hole centers located per original drawing dimensions"
    }
]
