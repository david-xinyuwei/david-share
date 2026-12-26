import cadquery as cq
import math

P = {
    "L": 110, "W": 90, "t": 3, "c": 2, "Q": 1200,
    "l": 76, "h": 3, "f": 0.3, "s": 0.6, "n": 84, "b": 12,
    "d": 8, "j": 12, "a": 6, "u": 2.2, "m": 2.3,
    "R": 2, "g": 1,
    "baseMaterial": "Copper",
    "kCu": 400, "rhoCu": 8.96, "priceCu": 75,
    "kAl": 200, "rhoAl": 2.70, "priceAl": 21,
    "kDC": 700, "rhoDC": 6.24, "priceDC": 3000,
    "diamondVolumePercent": 50,
    "rhoSteel": 7.90, "rhoRubber": 1.20,
    "mountHole": 4.5, "mountCounterDia": 8.0,
    "mountCounterDepth": 0.8, "lugOverlap": 4.0,
    "sealLand": 0.9, "sealDepth": 1.5,
    "edgeChamfer": 0.35,
    "portPilotDia": 10.0, "portFitClearance": 0.05,
    "portBodyDia": 11.0, "portFlangeDia": 14.0,
    "portFlangeHeight": 2.3, "portBeadDia": 12.4,
    "portBeadHeight": 2.0, "portBeadInset": 2.0,
    "portChamfer": 0.6, "portSealLand": 0.35,
    "screwsPerSide": 5, "screwEdgeOffset": 3.2,
    "screwDia": 2.5, "screwClearDia": 2.8,
    "screwCounterDia": 4.9, "screwCounterDepth": 0.8,
    "screwEngagement": 2.4, "screwTapDepth": 2.7,
    "screwHeadHeight": 1.6, "screwChamfer": 0.15,
    "hexAcrossFlats": 2.0, "hexDepth": 0.9,
    "labelLength": 34, "labelWidth": 12, "labelDepth": 0.3,
    "toolAllowance": 0.2
}

NAME = "1200 W microchannel cold plate"

BASE_OPTIONS = {
    "Copper": (P["kCu"], P["rhoCu"], P["priceCu"], "copper"),
    "Aluminum": (P["kAl"], P["rhoAl"], P["priceAl"], "aluminum"),
    "Diamond-copper": (P["kDC"], P["rhoDC"], P["priceDC"], "aluminumCast")
}

selected = BASE_OPTIONS[P["baseMaterial"]]
DENSITY = selected[1]

L, W, t, c = P["L"], P["W"], P["t"], P["c"]
l, h, f, s = P["l"], P["h"], P["f"], P["s"]
n, b = int(P["n"]), P["b"]
R, a = P["R"], P["a"]
g, gd = P["g"], P["sealDepth"]
eps = P["toolAllowance"]

pitch = f + s
fin_span = (n - 1) * pitch + f
cavity_L = l + 2 * b
cavity_W = fin_span + 2 * s
deck_z = t + h
top_z = deck_z + c
port_x = (l + b) / 2
port_pts = [(-port_x, 0), (port_x, 0)]

assert n > 1
assert cavity_L < L and cavity_W < W
assert gd < h
assert P["portPilotDia"] < b
assert P["portPilotDia"] > P["d"]
assert P["screwTapDepth"] < h
assert P["screwEngagement"] < P["screwTapDepth"]
assert P["screwCounterDepth"] < c


def vertical_round(wp, radius):
    try:
        return wp.edges("|Z").fillet(radius)
    except Exception:
        return wp.edges("|Z").fillet(radius / 2)


def rounded_block(length, width, height, z0, radius):
    block = cq.Workplane("XY").box(length, width, height)
    block = vertical_round(block, radius)
    return block.translate((0, 0, z0 + height / 2))


def straight_chamfer(wp, face_selector, size):
    for amount in (size, size / 2):
        try:
            return wp.faces(face_selector).edges("not %CIRCLE").chamfer(amount)
        except Exception:
            continue
    return wp.faces(face_selector).edges("|X").chamfer(size / 4)


def circular_chamfer(wp, face_selector, size):
    try:
        return wp.faces(face_selector).edges("%CIRCLE").chamfer(size)
    except Exception:
        return wp.faces(face_selector).edges("%CIRCLE").chamfer(size / 2)


# 1. Thermal baseplate: The entire bottom face contacts the chip, and the material can be switched independently.
# The baseplate has no through mounting holes. The peripheral frame carries the mounting loads.
base = rounded_block(L, W, t, 0, R)

# 2. Microchannel fins: All 84 fins are modeled as separate solids without reducing the count for equivalence.
# The fins run along X with a pitch of 0.9 and a clear channel width of 0.6.
# One full clear spacing is retained on each side. The fin bottoms contact the top face of the baseplate.
fin_blank = cq.Solid.makeBox(
    l, f, h,
    cq.Vector(-l / 2, -f / 2, t)
)
fin_y = [(i - (n - 1) / 2) * pitch for i in range(n)]
fin_shapes = [
    fin_blank.translate((0, y, 0))
    for y in fin_y
]
fins = cq.Compound.makeCompound(fin_shapes)

# 3. Manifold surround: Each end has 12 mm of manifold space, with the microchannel region in the center.
# The mounting lugs are machined integrally with the surround. The bottom face contacts the thermal baseplate.
frame_blank = (
    cq.Workplane("XY")
    .box(L, W, h)
    .translate((0, 0, t + h / 2))
)

lug_x = L / 2 - 2 * a
lug_y = W / 2 + a
overlap = P["lugOverlap"]

lug_pts = [
    (sx * lug_x, sy * lug_y)
    for sx in (-1, 1)
    for sy in (-1, 1)
]

lug_blank_pts = [
    (sx * lug_x, sy * (lug_y - overlap / 2))
    for sx in (-1, 1)
    for sy in (-1, 1)
]

lug_blanks = (
    cq.Workplane("XY")
    .pushPoints(lug_blank_pts)
    .rect(2 * a, 2 * a + overlap)
    .extrude(h)
    .translate((0, 0, t))
)

frame = frame_blank.union(lug_blanks)
frame = vertical_round(frame, R)

# Standard M4 mounting through holes and counterbores are provided.
mount_d = max(P["mountHole"], 2 * P["u"])
frame = (
    frame.faces(">Z").workplane()
    .pushPoints(lug_pts)
    .cboreHole(
        mount_d,
        P["mountCounterDia"],
        P["mountCounterDepth"]
    )
)

# A single cut forms the continuous manifold and fin cavities.
cavity_tool = rounded_block(
    cavity_L, cavity_W,
    h + 2 * eps, t - eps, R
)
frame = frame.cut(cavity_tool)

# 4. Top cover seal groove: The groove forms a closed rectangular loop with rounded corners.
# The gasket reuses the groove solid and has a rectangular cross section representing its compressed state after assembly.
land = P["sealLand"]
seal_inner_L = cavity_L + 2 * land
seal_inner_W = cavity_W + 2 * land
seal_outer_L = seal_inner_L + 2 * g
seal_outer_W = seal_inner_W + 2 * g

assert seal_outer_L < L and seal_outer_W < W

seal_outer = rounded_block(
    seal_outer_L, seal_outer_W,
    gd, deck_z - gd, R + land + g
)
seal_inner = rounded_block(
    seal_inner_L, seal_inner_W,
    gd + 2 * eps, deck_z - gd - eps, R + land
)
frame_seal = seal_outer.cut(seal_inner)
frame = frame.cut(frame_seal)

# 5. Cover fastening holes: Each long edge has 5 blind holes.
# Internal threads are represented by cylindrical holes of nominal diameter.
screw_count = int(P["screwsPerSide"])
screw_x_limit = L / 2 - a
screw_y = W / 2 - P["screwEdgeOffset"]

screw_pts = [
    (
        -screw_x_limit + 2 * screw_x_limit * i / (screw_count - 1),
        sy * screw_y
    )
    for sy in (-1, 1)
    for i in range(screw_count)
]

assert screw_y - P["screwClearDia"] / 2 > seal_outer_W / 2
assert screw_y + P["screwCounterDia"] / 2 < W / 2

frame = (
    frame.faces(">Z").workplane()
    .pushPoints(screw_pts)
    .hole(P["screwDia"], P["screwTapDepth"])
)

# 6. Top cover: The 2 mm thick cover has two port through holes, a counterbore array and a nameplate recess.
lid = rounded_block(L, W, c, deck_z, R)
lid = straight_chamfer(lid, ">Z", P["edgeChamfer"])

port_socket_d = (
    P["portPilotDia"] + 2 * P["portFitClearance"]
)

lid = (
    lid.faces(">Z").workplane()
    .pushPoints(port_pts)
    .hole(port_socket_d)
)

lid = (
    lid.faces(">Z").workplane()
    .pushPoints(screw_pts)
    .cboreHole(
        P["screwClearDia"],
        P["screwCounterDia"],
        P["screwCounterDepth"]
    )
)

lid = (
    lid.faces(">Z").workplane()
    .rect(P["labelLength"], P["labelWidth"])
    .cutBlind(-P["labelDepth"])
)

# 7. Fittings: The turned profile includes an insertion section, flange, hose connection and retaining bead.
# Local Z=0 corresponds to the outer face of the top cover. The insertion depth equals the top cover thickness.
pilot_r = P["portPilotDia"] / 2
body_r = P["portBodyDia"] / 2
flange_r = P["portFlangeDia"] / 2
bead_r = P["portBeadDia"] / 2
flange_h = P["portFlangeHeight"]
j = P["j"]
bead_top = j - P["portBeadInset"]
bead_bottom = bead_top - P["portBeadHeight"]
bead_chamfer = min(P["portChamfer"] / 2, (bead_r - body_r) / 2)

port_profile = [
    (0, -c),
    (pilot_r, -c),
    (pilot_r, 0),
    (flange_r, 0),
    (flange_r, flange_h),
    (body_r, flange_h),
    (body_r, bead_bottom),
    (bead_r, bead_bottom),
    (bead_r, bead_top - bead_chamfer),
    (bead_r - bead_chamfer, bead_top),
    (body_r, bead_top),
    (body_r, j),
    (0, j)
]

port_blank = (
    cq.Workplane("XZ")
    .polyline(port_profile)
    .close()
    .revolve(360, (0, 0), (0, 1))
)

port_blank = circular_chamfer(
    port_blank, ">Z", P["portChamfer"]
)

# The fully modeled φ8 through bore opens directly into the manifold at its lower end.
port_bore = cq.Solid.makeCylinder(
    P["d"] / 2,
    j + c + 2 * eps,
    cq.Vector(0, 0, -c - eps),
    cq.Vector(0, 0, 1)
)
port_blank = port_blank.cut(port_bore)

# The flange underside has a seal groove and gasket.
port_seal_ri = pilot_r + P["portSealLand"]
port_seal_ro = port_seal_ri + g

assert port_seal_ro < flange_r
assert gd < flange_h

port_seal_local = (
    cq.Workplane("XY")
    .circle(port_seal_ro)
    .circle(port_seal_ri)
    .extrude(gd)
)

port_blank = port_blank.cut(port_seal_local)

inlet = port_blank.translate((-port_x, 0, top_z))
outlet = port_blank.translate((port_x, 0, top_z))

port_seals = cq.Compound.makeCompound([
    port_seal_local.val().translate((x, y, top_z))
    for x, y in port_pts
])

# 8. Hex socket fasteners: The heads seat on the bottom faces of the cover counterbores.
# The prototype is machined once and translated to form a compound, avoiding repeated Boolean operations.
shaft_r = P["screwDia"] / 2
head_r = P["m"]
head_h = P["screwHeadHeight"]
shaft_length = (
    c - P["screwCounterDepth"] + P["screwEngagement"]
)
screw_seat_z = top_z - P["screwCounterDepth"]
sc = P["screwChamfer"]

assert 2 * head_r < P["screwCounterDia"]
assert P["hexDepth"] < head_h

screw_profile = [
    (0, -shaft_length),
    (shaft_r - sc, -shaft_length),
    (shaft_r, -shaft_length + sc),
    (shaft_r, 0),
    (head_r, 0),
    (head_r, head_h),
    (0, head_h)
]

screw_blank = (
    cq.Workplane("XZ")
    .polyline(screw_profile)
    .close()
    .revolve(360, (0, 0), (0, 1))
)

screw_blank = circular_chamfer(screw_blank, ">Z", sc)

hex_diameter = (
    P["hexAcrossFlats"] / math.cos(math.pi / 6)
)

screw_blank = (
    screw_blank.faces(">Z").workplane()
    .polygon(6, hex_diameter)
    .cutBlind(-P["hexDepth"])
)

fasteners = cq.Compound.makeCompound([
    screw_blank.val().translate((x, y, screw_seat_z))
    for x, y in screw_pts
])

# 9. The multi-material assembly uses the corresponding original solid for each part.
# The fins make coplanar contact with the baseplate and top cover. The fluid space contains no solids.
PARTS = {
    "Thermal baseplate": base.val(),
    "Microchannel fins": fins,
    "Manifold surround": frame.val(),
    "Perimeter gasket": frame_seal.val(),
    "Top cover plate": lid.val(),
    "Inlet fitting": inlet.val(),
    "Outlet fitting": outlet.val(),
    "Port gasket": port_seals,
    "Hex socket screws": fasteners
}

MATERIALS = {
    "Thermal baseplate": selected[3],
    "Microchannel fins": "copper",
    "Manifold surround": "copper",
    "Perimeter gasket": "rubber",
    "Top cover plate": "anodized",
    "Inlet fitting": "steel",
    "Outlet fitting": "steel",
    "Port gasket": "rubber",
    "Hex socket screws": "steelDark"
}

DENSITIES = {
    "Thermal baseplate": selected[1],
    "Microchannel fins": P["rhoCu"],
    "Manifold surround": P["rhoCu"],
    "Perimeter gasket": P["rhoRubber"],
    "Top cover plate": P["rhoAl"],
    "Inlet fitting": P["rhoSteel"],
    "Outlet fitting": P["rhoSteel"],
    "Port gasket": P["rhoRubber"],
    "Hex socket screws": P["rhoSteel"]
}

result = cq.Compound.makeCompound(list(PARTS.values()))

# 10. Three baseplate materials are compared.
# Only the thermal baseplate is replaced. The fins, surround, top cover and fittings remain unchanged.
# The baseplate area accounts for the four rounded corners. Baseplate mass is calculated from the net geometric volume.
# 1D steady-state conduction: R=t/(k*A), ΔT=Q*R.
# Uniform heat flux is assumed over the entire baseplate bottom face. Spreading, contact and convection thermal resistances are excluded.
# Raw material costs use assumed prices per kilogram and exclude machining, scrap and assembly costs.
base_area_mm2 = L * W - (4 - math.pi) * R * R
base_area_m2 = base_area_mm2 * 1e-6
base_volume_cm3 = base_area_mm2 * t / 1000
thickness_m = t / 1000
Q = P["Q"]

comparison = {}
METRICS = []

for material_name, properties in BASE_OPTIONS.items():
    conductivity, density, price, preset = properties
    mass_g = base_volume_cm3 * density
    resistance = thickness_m / (conductivity * base_area_m2)
    delta_t = Q * resistance
    cost = mass_g * price / 1000

    comparison[material_name] = {
        "mass": mass_g,
        "resistance": resistance,
        "deltaT": delta_t,
        "cost": cost
    }

    material_note = (
        f"Thermal conductivity{conductivity:g}W/(m·K),"
        f"Baseplate{mass_g:.2f}g,"
        f"{Q:g}W, ΔT{delta_t:.3f}K;"
        f"At{price:g}CNY/kg, net raw material cost{cost:.2f}CNY"
    )

    if material_name == "Diamond-copper":
        material_note += (
            f"; assumed diamond volume fraction"
            f"{P['diamondVolumePercent']:g}%"
        )

    METRICS.append({
        "label": material_name + "Baseplate thermal resistance",
        "value": round(resistance * 1000, 3),
        "unit": "mK/W",
        "note": material_note
    })

cu = comparison["Copper"]
al = comparison["Aluminum"]
dc = comparison["Diamond-copper"]

METRICS.append({
    "label": "Al vs Cu material savings",
    "value": round(cu["cost"] - al["cost"], 2),
    "unit": "CNY/plate",
    "note": (
        f"Total plate mass reduction{cu['mass'] - al['mass']:.2f}g,"
        f"Baseplate ΔT increase{al['deltaT'] - cu['deltaT']:.3f}K;"
        f"Baseplate material cost savings"
        f"{100 * (1 - al['cost'] / cu['cost']):.2f}%"
    )
})

METRICS.append({
    "label": "Diamond-copper cost premium",
    "value": round(dc["cost"] - cu["cost"], 2),
    "unit": "CNY/plate",
    "note": (
        f"Plate mass reduction vs copper{cu['mass'] - dc['mass']:.2f}g,"
        f"Baseplate ΔT reduction{cu['deltaT'] - dc['deltaT']:.3f}K;"
        f"Net material cost relative to Cu{dc['cost'] / cu['cost']:.2f}times,"
        "Machining costs and other thermal resistances excluded"
    )
})
