import cadquery as cq
import math

P = {
    "L": 320, "W": 180, "H": 12, "R": 6, "C": 3,
    "n": 6, "p": 28, "u": 136, "w": 10, "d": 6,
    "minimumWall": 1.5,
    "X": 148, "Z": 81, "q": 3.3,
    "boltRadius": 3, "boltAF": 10, "boltHeadH": 4,
    "washerRadius": 6, "washerH": 1, "washerID": 6.4,
    "boltChamfer": 0.15,
    "seatDia": 10.2, "seatDepth": 0.2, "washerPilotDia": 10,
    "D": 12, "B": 6, "F": 4, "A": 16, "J": 2, "k": 0.5,
    "socketDia": 9, "keyDepth": 2, "keyWidth": 1.5,
    "lipStart": 3, "lipRiseEnd": 3.5, "lipFlatEnd": 5.5,
    "lipEnd": 6, "lipHeight": 1,
    "grooveStart": 16, "grooveEnd": 17.6, "grooveDepth": 0.75,
    "portLength": 22,
    "markX": 1.5, "markR": 0.6,
    "sealX": 16.8, "sealR": 0.75,
    "tagLength": 38, "tagHeight": 6, "tagThickness": 0.4,
    "tagRadius": 0.18, "tagPocketLength": 24,
    "tagPocketHeight": 2, "tagPocketDepth": 0.3,
    "barLength": 24, "barHeight": 0.5, "barThickness": 0.1,
    "barRadius": 0.04, "barOffset": 1,
    "gap": 0.04,
    "rho": 2.70, "steelDensity": 7.90,
    "polymerDensity": 1.40, "rubberDensity": 1.20
}

DENSITY = P["rho"]
NAME = "EV Battery Al Alloy Cold Plate"

L, W, H = P["L"], P["W"], P["H"]
R, C = P["R"], P["C"]
n = int(P["n"])
p, u, w, d = P["p"], P["u"], P["w"], P["d"]
X, Z, q = P["X"], P["Z"], P["q"]
D, B, F = P["D"], P["B"], P["F"]
A, J, k = P["A"], P["J"], P["k"]

a, b, h = L / 2, W / 2, H / 2
t = p / 2
s = t * (n - 1)
e = h - C
floor_z = e - d
base_h = H - C
o, c = D / 2, B / 2
eps = P["gap"]
key_d, key_w = P["keyDepth"], P["keyWidth"]
socket_r = P["socketDia"] / 2
port_root = a + F

# The original visualization maps coordinates to (x, -z, y).
# The inlet is on positive Y and the outlet on negative Y, with both ports facing positive X.
ys = [s - i * p for i in range(n)]
corner_pts = [(sx * X, sy * Z) for sx in (-1, 1) for sy in (-1, 1)]
middle_pts = [(0, -Z), (0, Z)]
mount_pts = corner_pts + middle_pts

minimum_wall = min(
    C - P["seatDepth"],
    H - C - d,
    p - w,
    b - s - w / 2,
    a - u - t - w / 2,
    Z - q - s - w / 2,
    a - X - q,
    b - Z - q
)

assert n >= 2 and n % 2 == 0
assert minimum_wall >= P["minimumWall"]
assert t > w / 2
assert socket_r - c >= P["minimumWall"]
assert h - socket_r >= P["minimumWall"]
assert o - P["grooveDepth"] - c >= P["minimumWall"]
assert A / 2 >= w / 2 + key_w
assert P["washerID"] / 2 > P["boltRadius"]
assert P["washerPilotDia"] < P["seatDia"]


def end_chamfer(wp, selector, size):
    for amount in (size, size / 2, size / 4):
        try:
            return wp.faces(selector).edges().chamfer(amount)
        except Exception:
            continue
    return wp.faces(selector).edges().chamfer(size / 8)


def rounded_plate(thickness, bottom):
    return (
        cq.Workplane("XY")
        .box(L, W, thickness)
        .edges("|Z").fillet(R)
        .translate((0, 0, bottom + thickness / 2))
    )


def pair_at_y(shape, distance):
    return cq.Compound.makeCompound([
        shape.translate((0, distance, 0)),
        shape.translate((0, -distance, 0))
    ])


# ---------- Six-Pass Serpentine Channel Tool ----------
# The first and last straight slots extend to the positive X end face, with weld boss locating mortises on both sides of each opening.
# Revolving a rectangular section through 180 degrees creates precise concentric cylindrical surfaces at the return bends.
def straight_channel(index):
    y = ys[index]
    if index == 0 or index == n - 1:
        x_step = a - key_d
        bank = w / 2
        mouth = bank + key_w
        outline = [
            (-u, -bank),
            (x_step, -bank),
            (x_step, -mouth),
            (a + eps, -mouth),
            (a + eps, mouth),
            (x_step, mouth),
            (x_step, bank),
            (-u, bank)
        ]
        return (
            cq.Workplane("XY")
            .polyline(outline).close()
            .extrude(d + eps)
            .translate((0, y, floor_z))
        )
    return (
        cq.Workplane("XY")
        .box(2 * u, w, d + eps)
        .translate((0, y, floor_z + (d + eps) / 2))
    )


half_turn = (
    cq.Workplane("XZ")
    .polyline([
        (t - w / 2, floor_z),
        (t + w / 2, floor_z),
        (t + w / 2, e + eps),
        (t - w / 2, e + eps)
    ])
    .close()
    .revolve(180, (0, 0), (0, 1))
)

channel_tool = straight_channel(0)
for i in range(n - 1):
    on_left = i % 2 == 0
    turn_x = -u if on_left else u
    turn_y = (ys[i] + ys[i + 1]) / 2
    angle = 90 if on_left else -90
    turn = (
        half_turn
        .rotate((0, 0, 0), (0, 0, 1), angle)
        .translate((turn_x, turn_y, 0))
    )
    channel_tool = channel_tool.union(turn).union(straight_channel(i + 1))


# ---------- Milled Base Plate ----------
# The base plate spans Z=-6 to +3, with the channel floor at Z=-3, leaving a 3 mm bottom wall.
base = rounded_plate(base_h, -h)
base = (
    base.faces(">Z").workplane()
    .pushPoints(mount_pts)
    .hole(2 * q)
)
base = base.cut(channel_tool)

# A shallow locating recess accommodates the front nameplate.
tag_x = -a / 2
tag_pocket = (
    cq.Workplane("XY")
    .box(
        P["tagPocketLength"],
        P["tagPocketDepth"] + eps,
        P["tagPocketHeight"]
    )
    .translate((
        tag_x,
        -b + (P["tagPocketDepth"] - eps) / 2,
        0
    ))
)
base = base.cut(tag_pocket)


# ---------- Brazed Cover Plate ----------
# The cover plate mates directly with the base plate and is a separate solid that can be hidden to reveal the entire channel.
lid = rounded_plate(C, e)
lid = (
    lid.faces(">Z").workplane()
    .pushPoints(corner_pts)
    .hole(2 * q)
)
lid = (
    lid.faces(">Z").workplane()
    .pushPoints(middle_pts)
    .cboreHole(2 * q, P["seatDia"], P["seatDepth"])
)


# ---------- Dual Quick-Connect Weld Bosses ----------
# The weld bosses project 4 mm outward; the left and right locating tenons extend 2 mm into the base plate,
# filling the locating recesses on both sides of each slot opening to restore the 10×6 mm effective channel section.
pad = (
    cq.Workplane("XY")
    .box(F, A, H)
    .edges("|X").fillet(J)
    .translate((a + F / 2, 0, 0))
)

for sign in (-1, 1):
    key = (
        cq.Workplane("XY")
        .box(key_d, key_w, d)
        .translate((
            a - key_d / 2,
            sign * (w / 2 + key_w / 2),
            floor_z + d / 2
        ))
    )
    pad = pad.union(key)

# The weld boss socket bore mates with the outer diameter of the fitting base.
socket_tool = cq.Solid.makeCylinder(
    socket_r,
    F + 2 * eps,
    cq.Vector(a - eps, 0, 0),
    cq.Vector(1, 0, 0)
)
pad = pad.cut(socket_tool)
pads = pair_at_y(pad.val(), s)


# ---------- Revolved Quick-Connect Fitting ----------
# With the outer end face of the weld boss at local X=0, the socket insertion section extends to X=-4.
# The segmented profile includes the socket insertion section, straight tube, retaining flange, seal groove and plug end.
port_profile = [
    (-F, 0),
    (-F, socket_r),
    (0, socket_r),
    (0, o),
    (P["lipStart"], o),
    (P["lipRiseEnd"], o + P["lipHeight"]),
    (P["lipFlatEnd"], o + P["lipHeight"]),
    (P["lipEnd"], o),
    (P["grooveStart"], o),
    (P["grooveStart"], o - P["grooveDepth"]),
    (P["grooveEnd"], o - P["grooveDepth"]),
    (P["grooveEnd"], o),
    (P["portLength"], o),
    (P["portLength"], 0)
]

port = (
    cq.Workplane("XZ")
    .polyline(port_profile).close()
    .revolve(360, (0, 0), (1, 0))
)

# The fitting has a through bore, with both inner and outer edges chamfered at the plug end.
port_bore = cq.Solid.makeCylinder(
    c,
    F + P["portLength"] + 2 * eps,
    cq.Vector(-F - eps, 0, 0),
    cq.Vector(1, 0, 0)
)
port = port.cut(port_bore)
port = end_chamfer(port, ">X", k)

# A partially recessed circular-arc groove prevents volumetric overlap between the identification ring and the aluminum fitting.
mark_local = cq.Solid.makeTorus(
    o, P["markR"],
    cq.Vector(P["markX"], 0, 0),
    cq.Vector(1, 0, 0)
)
port = port.cut(mark_local)

seal_local = cq.Solid.makeTorus(
    o, P["sealR"],
    cq.Vector(P["sealX"], 0, 0),
    cq.Vector(1, 0, 0)
)

inlet = port.val().translate((port_root, s, 0))
outlet = port.val().translate((port_root, -s, 0))
inlet_mark = mark_local.translate((port_root, s, 0))
outlet_mark = mark_local.translate((port_root, -s, 0))
seals = cq.Compound.makeCompound([
    seal_local.translate((port_root, s, 0)),
    seal_local.translate((port_root, -s, 0))
])


# ---------- Central Mounting Bolt ----------
# The bolt shank passes through the cover plate, base plate and washer, with the thread represented by a smooth shank of nominal diameter.
shaft = (
    cq.Workplane("XY")
    .circle(P["boltRadius"])
    .extrude(H + P["washerH"])
    .translate((0, 0, -h))
)
shaft = end_chamfer(shaft, "<Z", P["boltChamfer"])

head_dia = P["boltAF"] / math.cos(math.pi / 6)
head = (
    cq.Workplane("XY")
    .polygon(6, head_dia)
    .extrude(P["boltHeadH"])
    .translate((0, 0, h + P["washerH"]))
)
head = end_chamfer(head, ">Z", P["boltChamfer"])
bolt = shaft.union(head)
bolts = pair_at_y(bolt.val(), Z)


# ---------- Washer with Counterbore Pilot ----------
ri = P["washerID"] / 2
rp = P["washerPilotDia"] / 2
wr = P["washerRadius"]
wh = P["washerH"]
ch = P["boltChamfer"]
seat_bottom = h - P["seatDepth"]

washer_profile = [
    (ri, seat_bottom),
    (rp, seat_bottom),
    (rp, h),
    (wr - ch, h),
    (wr, h + ch),
    (wr, h + wh - ch),
    (wr - ch, h + wh),
    (ri + ch, h + wh),
    (ri, h + wh - ch)
]

washer = (
    cq.Workplane("XZ")
    .polyline(washer_profile).close()
    .revolve(360, (0, 0), (0, 1))
)
washers = pair_at_y(washer.val(), Z)


# ---------- Front Nameplate and Inlaid Trim ----------
tag = (
    cq.Workplane("XY")
    .box(P["tagLength"], P["tagThickness"], P["tagHeight"])
    .edges("|Y").fillet(P["tagRadius"])
    .translate((tag_x, -b - P["tagThickness"] / 2, 0))
)

tag_tenon = (
    cq.Workplane("XY")
    .box(
        P["tagPocketLength"],
        P["tagPocketDepth"],
        P["tagPocketHeight"]
    )
    .translate((tag_x, -b + P["tagPocketDepth"] / 2, 0))
)
tag = tag.union(tag_tenon)

bar_shapes = []
for sign in (-1, 1):
    bar = (
        cq.Workplane("XY")
        .box(P["barLength"], P["barThickness"], P["barHeight"])
        .edges("|Y").fillet(P["barRadius"])
        .translate((
            tag_x,
            -b - P["tagThickness"],
            sign * P["barOffset"]
        ))
    )
    bar_shapes.append(bar.val())

bars = cq.Compound.makeCompound(bar_shapes)
tag = tag.cut(bars)


# ---------- Part Assembly and Materials ----------
PARTS = {
    "Milled Aluminum Base Plate": base.val(),
    "Brazed Cover Plate": lid.val(),
    "Quick-Connect Weld Boss": pads,
    "Inlet Quick-Connect Plug": inlet,
    "Outlet Quick-Connect Plug": outlet,
    "Inlet Identification Ring": inlet_mark,
    "Outlet Identification Ring": outlet_mark,
    "Quick-Connect Seal Ring": seals,
    "Central Mounting Bolt": bolts,
    "Locating Washer": washers,
    "Side Nameplate": tag.val(),
    "Nameplate Trim": bars
}

MATERIALS = {
    "Milled Aluminum Base Plate": "aluminum",
    "Brazed Cover Plate": "aluminumCast",
    "Quick-Connect Weld Boss": "aluminum",
    "Inlet Quick-Connect Plug": "aluminum",
    "Outlet Quick-Connect Plug": "aluminum",
    "Inlet Identification Ring": "polymer",
    "Outlet Identification Ring": "polymerLight",
    "Quick-Connect Seal Ring": "rubber",
    "Central Mounting Bolt": "steelDark",
    "Locating Washer": "steel",
    "Side Nameplate": "steelDark",
    "Nameplate Trim": "steel"
}

DENSITIES = {
    "Milled Aluminum Base Plate": P["rho"],
    "Brazed Cover Plate": P["rho"],
    "Quick-Connect Weld Boss": P["rho"],
    "Inlet Quick-Connect Plug": P["rho"],
    "Outlet Quick-Connect Plug": P["rho"],
    "Inlet Identification Ring": P["polymerDensity"],
    "Outlet Identification Ring": P["polymerDensity"],
    "Quick-Connect Seal Ring": P["rubberDensity"],
    "Central Mounting Bolt": P["steelDensity"],
    "Locating Washer": P["steelDensity"],
    "Side Nameplate": P["steelDensity"],
    "Nameplate Trim": P["steelDensity"]
}

result = cq.Compound.makeCompound(list(PARTS.values()))


# ---------- Engineering Calculations ----------
# The channel centerline length within the plate includes two end straights, four intermediate straights and five semicircular bends.
straight_length = 2 * (a + u) + (n - 2) * 2 * u
bend_length = (n - 1) * math.pi * t
channel_length = straight_length + bend_length

# The geometric wetted area of all four walls includes the cover plate surface in contact with the coolant but excludes the fittings.
wetted_area = 2 * (w + d) * channel_length / 100
cover_contact_area = w * channel_length / 100
hydraulic_diameter = 2 * w * d / (w + d)

# Net aluminum usage is calculated separately for the base plate and cover plate, excluding weld bosses, fittings and fasteners.
# Deductions include outer profile fillets, through holes, the channel, locating mortises, washer counterbores and the nameplate recess.
net_plate_area = (
    L * W
    - (4 - math.pi) * R ** 2
    - len(mount_pts) * math.pi * q ** 2
)
channel_removal = w * d * channel_length
key_removal = 4 * key_d * key_w * d
seat_removal = (
    len(middle_pts)
    * math.pi
    * ((P["seatDia"] / 2) ** 2 - q ** 2)
    * P["seatDepth"]
)
tag_removal = (
    P["tagPocketLength"]
    * P["tagPocketHeight"]
    * P["tagPocketDepth"]
)
plate_aluminum_kg = (
    net_plate_area * H
    - channel_removal
    - key_removal
    - seat_removal
    - tag_removal
) * P["rho"] / 1000000

METRICS = [
    {
        "label": "Total Channel Centerline Length",
        "value": round(channel_length, 2),
        "unit": "mm",
        "note": "The length includes six straights and five semicircular bends of 14 mm radius, excluding fittings."
    },
    {
        "label": "Channel Heat Transfer Area",
        "value": round(wetted_area, 2),
        "unit": "cm²",
        "note": "The wetted area of all four rectangular channel walls includes the wetted surface of the cover plate."
    },
    {
        "label": "Cover Plate Wetted Area",
        "value": round(cover_contact_area, 2),
        "unit": "cm²",
        "note": "The area equals the channel width times the total centerline length within the plate."
    },
    {
        "label": "Minimum Net Plate Wall Thickness",
        "value": round(minimum_wall, 2),
        "unit": "mm",
        "note": "This is the minimum clearance between the mounting hole and channel, excluding manufacturing tolerances."
    },
    {
        "label": "Channel Hydraulic Diameter",
        "value": round(hydraulic_diameter, 2),
        "unit": "mm",
        "note": "The diameter equals four times the flow cross-sectional area divided by the rectangular wetted perimeter."
    }
]
