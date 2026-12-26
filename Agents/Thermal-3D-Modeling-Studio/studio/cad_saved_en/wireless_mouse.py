import cadquery as cq
import math

P = {
    "length": 120.0, "width": 66.0, "height": 40.0,
    "s": "0,0,-60;14,12,-58;24,22,-52;30,29,-43;32,34,-31;33,36,-16;32,34,0;30,30,15;30,24,30;29,18,44;25,12,54;15,6,59;0,0,60",
    "b": 4.0, "f": 0.8, "t": 1.4, "a": 1.12, "p": 0.8, "k": 1.04,
    "rho": 1.40, "fr": 1.85, "aa": 23.0, "other": 14.0,
    "steelDensity": 7.90, "rubberDensity": 1.15,
    "footDensity": 2.15, "lensDensity": 1.20,
    "electronicsDensity": 1.75,
    "rearRadius": 35.0, "crownRadius": 100.0,
    "noseRadius": 32.0, "sideRadius": 27.5,
    "crownAngle": 30.0, "noseAngle": 70.0,
    "profileMargin": 22.0, "shellGap": 0.10,
    "buttonStart": 10.0, "buttonEdgeZ": 29.7,
    "buttonGap": 0.75, "buttonSideGap": 0.38,
    "wheelRadius": 9.5, "wheelWidth": 8.0,
    "wheelZ": 22.0, "wheelY": 29.0,
    "slot": 12.0, "wheelSlotLength": 23.5,
    "wheelSlotOffset": 1.6,
    "wheelHubRadius": 6.3, "axleRadius": 1.35,
    "axleLength": 17.0, "treadCount": 24,
    "treadWidth": 0.68, "treadDepth": 0.38,
    "treadLength": 5.6, "tireFillet": 1.10,
    "key1X": 30.4, "key1Y": -3.0,
    "key2X": 28.6, "key2Y": 13.0,
    "keyZ": 21.0, "keyThickness": 3.2,
    "keyHeight": 5.0, "keyLength": 14.0,
    "keyRadius": 1.15, "keyClearance": 0.19,
    "pcbWidth": 42.0, "pcbThickness": 1.6,
    "pcbLength": 58.0, "pcbY": 10.0, "pcbBottom": 5.2,
    "pcbCorner": 2.7, "pcbHoleInset": 3.5,
    "screwHole": 2.2, "screwCounterbore": 4.2,
    "screwCounterDepth": 0.45, "screwPilot": 1.70,
    "bossDiameter": 5.8, "screwHeadDiameter": 3.9,
    "screwHeadHeight": 0.90, "screwBottom": 1.65,
    "batteryRadius": 7.2, "batteryLength": 50.0,
    "batteryX": 0.0, "batteryZ": 9.5, "batteryY": -30.0,
    "batteryPositiveLength": 1.5, "batteryNegativeLength": 0.3,
    "batteryChamfer": 0.5, "batteryPositiveRadius": 2.55,
    "batteryNegativeRadius": 4.5, "batteryCradleX": 14.0,
    "batteryCradleThickness": 2.5, "batteryCradleWidth": 16.8,
    "batteryCradleTop": 7.5, "contactThickness": 0.4,
    "contactWidth": 7.0, "contactTop": 13.2,
    "padRadius": 5.6, "padX": 16.0, "padY": 41.0,
    "padFillet": 0.28,
    "lens": 5.0, "lensY": 2.0, "lensRecess": 0.38,
    "lensFlange": 6.1, "lensSeat": 6.5,
    "sensorAperture": 5.2,
    "switchWidth": 6.0, "switchHeight": 8.0,
    "switchLength": 13.0, "switchTravel": 0.8,
    "switchX": 12.0, "switchY": 28.0,
    "pushrodWidth": 2.4, "pushrodLength": 2.6,
    "pushrodGap": 0.08,
    "supportX": 6.2, "supportWidth": 2.8,
    "supportLength": 6.8, "supportAboveAxle": 3.15,
    "labelWidth": 26.0, "labelLength": 10.0,
    "labelDepth": 0.3, "labelY": -15.5
}

DENSITY = P["rho"]
NAME = "Wireless Optical Mouse"

L = P["length"]
W = P["width"]
H = P["height"]
t = P["t"]
f = P["f"]
b = P["b"]
floor_z = f + t
pcb_z = P["pcbBottom"]
pcb_top = pcb_z + P["pcbThickness"]
stations = [tuple(float(v) for v in row.split(",")) for row in P["s"].split(";")]
crest_station = max(stations, key=lambda row: row[1])
crest_y = crest_station[2]
alpha = math.radians(P["crownAngle"])
beta = math.radians(P["noseAngle"])
m1 = math.tan(alpha)
m2 = math.tan(beta)
profile_h = H + P["profileMargin"]
span = W + 24.0
z_low = f - P["profileMargin"]

assert abs(2.0 * max(row[0] for row in stations) - W) < 0.001
assert abs(crest_station[1] + b - H) < 0.001
assert P["batteryZ"] - P["batteryRadius"] >= floor_z
assert P["wheelWidth"] < P["slot"]
assert P["pcbBottom"] > floor_z

def pack(shapes):
    return cq.Compound.makeCompound(list(shapes))

def block(dx, dy, dz, x, y, z):
    return cq.Solid.makeBox(
        dx, dy, dz,
        cq.Vector(x - dx / 2.0, y - dy / 2.0, z)
    )

def x_cylinder(radius, length, x, y, z):
    return cq.Solid.makeCylinder(
        radius, length, cq.Vector(x, y, z), cq.Vector(1, 0, 0)
    )

def z_cylinder(radius, length, x, y, z):
    return cq.Solid.makeCylinder(
        radius, length, cq.Vector(x, y, z), cq.Vector(0, 0, 1)
    )

def yz_prism(points, x0, width):
    return (
        cq.Workplane("YZ")
        .polyline(points).close().extrude(width)
        .translate((x0, 0, 0))
    )

def soft_fillet(wp, selector, radius):
    for factor in (1.0, 0.70, 0.45):
        try:
            return wp.edges(selector).fillet(radius * factor)
        except Exception:
            continue
    return wp

def soft_chamfer(wp, face, size):
    for factor in (1.0, 0.6, 0.3):
        try:
            return wp.faces(face).edges("not %CIRCLE").chamfer(size * factor)
        except Exception:
            continue
    return wp

def paired_fillet(profiles, selector, radius):
    selections = [selector(q) for q in profiles]
    for factor in (1.0, 0.985, 0.95):
        r = radius * factor
        try:
            pair = [
                selections[0].fillet(r),
                selections[1].fillet(r - t)
            ]
            return pair, r
        except Exception:
            continue
    r = radius * 0.90
    return [selections[0].fillet(r), selections[1].fillet(r - t)], r

# The longitudinal palm rest profile comprises a rear arch, shallow top arc, nose transition and sloped front edge.
# Offset the inner and outer profiles separately along their normals and reduce the transverse rounding radius by the wall thickness.
q0 = crest_y + P["crownRadius"] * math.tan(alpha / 2.0)

def raw_profile(offset):
    top = H - offset
    rear = -L / 2.0 + offset
    q = q0 - offset * math.tan(alpha / 2.0)
    toe = L / 2.0 - (z_low - f) / m2 - offset / math.sin(beta)
    junction = (
        z_low + m2 * toe - top - m1 * q
    ) / (m2 - m1)
    junction_z = top - m1 * (junction - q)
    points = [
        (rear, z_low),
        (rear, top),
        (q, top),
        (junction, junction_z),
        (toe, z_low)
    ]
    width = W - 2.0 * offset
    return yz_prism(points, -width / 2.0, width)

skins = [raw_profile(0.0), raw_profile(t)]

skins, nose_r = paired_fillet(
    skins,
    lambda q: q.edges("|X").edges("not (>Z or <Z)"),
    P["noseRadius"]
)

skins, rear_r = paired_fillet(
    skins,
    lambda q: q.edges("|X").edges(">Z").edges("<Y"),
    P["rearRadius"]
)

skins, crown_r = paired_fillet(
    skins,
    lambda q: q.edges("|X").edges(">Z").edges(">Y"),
    P["crownRadius"]
)

skins, side_r = paired_fillet(
    skins,
    lambda q: q.edges("|Y and >Z"),
    P["sideRadius"]
)

crown_origin_y = q0 - crown_r * math.tan(alpha / 2.0)

outer_floor_tool = block(
    span, L + 60.0, f - z_low + 2.0,
    0, 0, z_low - 2.0
)
inner_floor_tool = block(
    span, L + 60.0, floor_z - z_low + 2.0,
    0, 0, z_low - 2.0
)

outer = skins[0].cut(outer_floor_tool)
core = skins[1].cut(inner_floor_tool)
housing = outer.cut(core)

# Separate the upper and base shells, retain the assembly seam and remove material to form the internal cavity.
base = housing.cut(block(span, L + 50.0, H + 10.0, 0, 0, b))
upper = housing.cut(
    block(span, L + 50.0, b + P["shellGap"] + 5.0, 0, 0, -5.0)
)

# Split the two independent front buttons from a single continuous shell surface.
button_y = P["buttonStart"]
button_z = P["buttonEdgeZ"]
button_slope = 1.0 / math.tan(P["a"])
button_clear = P["buttonSideGap"]
far_y = L / 2.0 + 6.0
far_z = H + 8.0

def button_line(y):
    return button_z - button_slope * (y - button_y)

button_mask = yz_prism([
    (button_y, button_z),
    (far_y, button_line(far_y)),
    (far_y, far_z),
    (button_y, far_z)
], -span / 2.0, span)

palm = upper.cut(button_mask)

panel_start = button_y + button_clear
panel_inverse = yz_prism([
    (-L / 2.0 - 8.0, -3.0),
    (far_y, -3.0),
    (far_y, button_line(far_y) + button_clear),
    (panel_start, button_line(panel_start) + button_clear),
    (panel_start, far_z),
    (-L / 2.0 - 8.0, far_z)
], -span / 2.0, span)

button_panel = upper.cut(panel_inverse)

wheel_y = P["wheelY"]
wheel_z = P["wheelZ"]
wheel_r = P["wheelRadius"]
wheel_w = P["wheelWidth"]

wheel_opening = (
    cq.Workplane("XY")
    .slot2D(P["wheelSlotLength"], P["slot"], 90)
    .extrude(H + 4.0)
    .translate((0, wheel_y + P["wheelSlotOffset"], 0))
)
button_panel = button_panel.cut(wheel_opening)

# The top faces of the internal button plungers follow the local slope of the palm rest arc.
def crown_height(x, y, offset):
    flat_half = W / 2.0 - side_r
    lateral = max(abs(x) - flat_half, 0.0)
    rr = side_r - offset
    radial = crown_r - side_r + math.sqrt(rr * rr - lateral * lateral)
    longitudinal = y - crown_origin_y
    return H - crown_r + math.sqrt(radial * radial - longitudinal * longitudinal)

switch_top = pcb_top + P["switchHeight"] + P["switchTravel"]
rod_bottom = switch_top + P["pushrodGap"]
rod_y0 = P["switchY"] - P["pushrodLength"] / 2.0
rod_y1 = P["switchY"] + P["pushrodLength"] / 2.0
rod_parts = []

for sign in (-1, 1):
    x = sign * P["switchX"]
    rod = yz_prism([
        (rod_y0, rod_bottom),
        (rod_y1, rod_bottom),
        (rod_y1, crown_height(x, rod_y1, t * 0.48)),
        (rod_y0, crown_height(x, rod_y0, t * 0.48))
    ], x - P["pushrodWidth"] / 2.0, P["pushrodWidth"])
    rod_parts.append(rod.val())

button_panel = button_panel.union(pack(rod_parts))
gap = P["buttonGap"]

left_button = button_panel.cut(
    block(span, L + 40.0, H + 12.0, span / 2.0 - gap / 2.0, 0, -4.0)
)
right_button = button_panel.cut(
    block(span, L + 40.0, H + 12.0, -span / 2.0 + gap / 2.0, 0, -4.0)
)

# Align the two left-side buttons with the local shell normals and cut through-holes with assembly clearance.
side_keys = []
side_key_tools = []
key_w = P["keyThickness"]
key_l = P["keyLength"]
key_h = P["keyHeight"]
key_z = P["keyZ"]
key_gap = P["keyClearance"]

def place_side_key(wp, x, y, z, tilt, yaw):
    return (
        wp.rotate((0, 0, 0), (0, 1, 0), math.degrees(tilt))
        .rotate((0, 0, 0), (0, 0, 1), math.degrees(yaw))
        .translate((x, y, z))
    )

for nominal_x, y in (
    (P["key1X"], P["key1Y"]),
    (P["key2X"], P["key2Y"])
):
    dy = y - crown_origin_y
    dz = key_z - H + crown_r
    radial_distance = math.hypot(dy, dz)
    depth = crown_r - radial_distance
    normal_ratio = max(0.0, min(0.92, (side_r - depth) / side_r))
    longitudinal = math.atan2(dy, dz)
    tilt = math.asin(normal_ratio * math.cos(longitudinal))
    yaw = -math.atan2(
        normal_ratio * math.sin(longitudinal),
        math.sqrt(1.0 - normal_ratio * normal_ratio)
    )
    half_extent = (
        key_w * math.cos(tilt) * math.cos(yaw)
        + key_l * abs(math.sin(yaw))
        + key_h * math.sin(tilt) * math.cos(yaw)
    ) / 2.0
    x = -min(nominal_x, W / 2.0 - half_extent - 0.02)
    cap = cq.Workplane("XY").box(key_w, key_l, key_h)
    cap = soft_fillet(cap, "|X", P["keyRadius"])
    cap = soft_chamfer(cap, "<X", 0.5)
    tool = cq.Workplane("XY").box(
        10.0, key_l + 2.0 * key_gap, key_h + 2.0 * key_gap
    )
    tool = soft_fillet(tool, "|X", P["keyRadius"] + key_gap)
    side_keys.append(place_side_key(cap, x, y, key_z, tilt, yaw).val())
    side_key_tools.append(place_side_key(tool, x, y, key_z, tilt, yaw).val())

palm = palm.cut(pack(side_key_tools))
side_keys_part = pack(side_keys)

# The base shell contains mounting bosses, an AA battery cradle and terminal support walls.
pcb_w = P["pcbWidth"]
pcb_l = P["pcbLength"]
pcb_t = P["pcbThickness"]
pcb_y = P["pcbY"]
hole_x = pcb_w / 2.0 - P["pcbHoleInset"]
hole_y = pcb_l / 2.0 - P["pcbHoleInset"]

board_holes = [
    (sx * hole_x, sy * hole_y)
    for sx in (-1, 1) for sy in (-1, 1)
]
boss_points = [(x, y + pcb_y) for x, y in board_holes]

bosses = [
    z_cylinder(
        P["bossDiameter"] / 2.0, pcb_z - floor_z + 0.12,
        x, y, floor_z - 0.12
    )
    for x, y in boss_points
]

bat_r = P["batteryRadius"]
bat_l = P["batteryLength"]
bat_y = P["batteryY"]
bat_z = P["batteryZ"]
bat_x = P["batteryX"]

cradle_blanks = [
    block(
        P["batteryCradleThickness"], P["batteryCradleWidth"],
        P["batteryCradleTop"] - floor_z + 0.12,
        bat_x + sign * P["batteryCradleX"], bat_y, floor_z - 0.12
    )
    for sign in (-1, 1)
]

cradles = (
    cq.Workplane("XY").newObject([pack(cradle_blanks)])
    .cut(x_cylinder(bat_r, bat_l + 4.0, bat_x - bat_l / 2.0 - 2.0, bat_y, bat_z))
)

contact_t = P["contactThickness"]
contact_backing = [
    block(
        2.4, P["contactWidth"] + 1.0, 10.6 - floor_z + 0.12,
        bat_x + sign * (bat_l / 2.0 + contact_t + 1.2),
        bat_y, floor_z - 0.12
    )
    for sign in (-1, 1)
]

base = base.union(pack(bosses + [cradles.val()] + contact_backing))

# Add blind holes to the four corner mounting bosses, plus a bottom optical window, stepped recess and shallow nameplate recess.
pilot_bottom = P["screwBottom"] - 0.12
pilot_tools = [
    z_cylinder(
        P["screwPilot"] / 2.0, pcb_z - pilot_bottom + 0.4,
        x, y, pilot_bottom
    )
    for x, y in boss_points
]

lens_r = P["lens"]
lens_y = P["lensY"]

window_tool = (
    cq.Workplane("XZ")
    .polyline([
        (0, -0.5),
        (P["lensSeat"], -0.5),
        (P["lensSeat"], f + P["lensRecess"]),
        (lens_r, f + P["lensRecess"]),
        (lens_r, floor_z + 1.0),
        (0, floor_z + 1.0)
    ]).close().revolve(360, (0, 0), (0, 1))
    .translate((0, lens_y, 0))
)

label_tool = (
    cq.Workplane("XY")
    .box(P["labelWidth"], P["labelLength"], P["labelDepth"] + 0.5)
)
label_tool = soft_fillet(label_tool, "|Z", 2.0)
label_tool = label_tool.translate((
    0, P["labelY"], f + (P["labelDepth"] - 0.5) / 2.0
))

base = base.cut(pack(pilot_tools + [window_tool.val(), label_tool.val()]))

# The PCB has rounded edges, four standard mounting counterbores and a central optical through-hole.
board = cq.Workplane("XY").box(pcb_w, pcb_l, pcb_t)
board = soft_fillet(board, "|Z", P["pcbCorner"])
board = (
    board.faces(">Z").workplane()
    .pushPoints(board_holes)
    .cboreHole(P["screwHole"], P["screwCounterbore"], P["screwCounterDepth"])
)
board = board.translate((0, pcb_y, pcb_z + pcb_t / 2.0))
board = board.cut(
    z_cylinder(P["sensorAperture"] / 2.0, pcb_t + 2.0, 0, lens_y, pcb_z - 1.0)
)

# The optical lens has a lower locating section, mounting flange and upper light guide.
lens_bottom = f + P["lensRecess"] + 0.05
lens = (
    cq.Workplane("XZ")
    .polyline([
        (0, lens_bottom),
        (lens_r - 0.56, lens_bottom),
        (lens_r - 0.12, lens_bottom + 0.44),
        (lens_r - 0.12, floor_z),
        (P["lensFlange"], floor_z),
        (P["lensFlange"], floor_z + 0.65),
        (lens_r - 0.25, floor_z + 0.65),
        (lens_r - 0.25, pcb_z),
        (0, pcb_z)
    ]).close().revolve(360, (0, 0), (0, 1))
    .translate((0, lens_y, 0))
)

# The battery uses a true revolved profile with a raised positive cap, flat negative end and chamfered cylindrical body.
bat_left = -bat_l / 2.0
bat_right = bat_l / 2.0
bat_neg = bat_left + P["batteryNegativeLength"]
bat_pos = bat_right - P["batteryPositiveLength"]
bat_c = P["batteryChamfer"]

battery_profile = [
    (bat_left, P["batteryNegativeRadius"]),
    (bat_neg, P["batteryNegativeRadius"]),
    (bat_neg, bat_r - bat_c),
    (bat_neg + bat_c, bat_r),
    (bat_pos - bat_c, bat_r),
    (bat_pos, bat_r - bat_c),
    (bat_pos, P["batteryPositiveRadius"]),
    (bat_right - 0.22, P["batteryPositiveRadius"]),
    (bat_right, P["batteryPositiveRadius"] - 0.22)
]

battery = (
    cq.Workplane("XY")
    .polyline([(bat_left, 0)] + battery_profile + [(bat_right, 0)])
    .close().revolve(360, (0, 0), (1, 0))
    .translate((bat_x, bat_y, bat_z))
)

# Integrate the profile of revolution segment by segment to match the equivalent battery density to the nominal mass of one cell.
battery_volume = sum(
    math.pi * (x1 - x0) * (r0 * r0 + r0 * r1 + r1 * r1) / 3.0
    for (x0, r0), (x1, r1) in zip(battery_profile, battery_profile[1:])
)
battery_density = P["aa"] * 1000.0 / battery_volume

# The rubber scroll wheel ring has rounded shoulders, an axial through-hole and transverse grip ridges around its circumference.
tire = (
    cq.Workplane("YZ")
    .circle(wheel_r).extrude(wheel_w)
    .translate((-wheel_w / 2.0, 0, 0))
)
tire = soft_fillet(tire, "%CIRCLE", P["tireFillet"])

hub_r = P["wheelHubRadius"]
tire_bore = x_cylinder(hub_r, wheel_w + 2.0, -wheel_w / 2.0 - 1.0, 0, 0)

tread_seed = block(
    P["treadLength"], P["treadWidth"], P["treadDepth"] + 0.65,
    0, 0, wheel_r - P["treadDepth"]
)
tread_tools = [
    tread_seed.rotate(
        (0, 0, 0), (1, 0, 0),
        360.0 * (i + 0.5) / int(P["treadCount"])
    )
    for i in range(int(P["treadCount"]))
]
tire = tire.cut(pack([tire_bore] + tread_tools))
tire = tire.translate((0, wheel_y, wheel_z))

# The solid wheel hub has stepped journals on both sides.
axle_r = P["axleRadius"]
axle_half = P["axleLength"] / 2.0
hub_half = wheel_w / 2.0

hub = (
    cq.Workplane("XY")
    .polyline([
        (-axle_half, 0),
        (-axle_half, axle_r - 0.25),
        (-axle_half + 0.25, axle_r),
        (-hub_half, axle_r),
        (-hub_half, hub_r - 0.55),
        (-hub_half + 0.55, hub_r),
        (hub_half - 0.55, hub_r),
        (hub_half, hub_r - 0.55),
        (hub_half, axle_r),
        (axle_half - 0.25, axle_r),
        (axle_half, axle_r - 0.25),
        (axle_half, 0)
    ]).close().revolve(360, (0, 0), (1, 0))
    .translate((0, wheel_y, wheel_z))
)

# The shaft holes on both sides of the scroll wheel bracket form a running fit with the metal wheel shaft.
support_h = wheel_z + P["supportAboveAxle"] - pcb_top
support_seed = cq.Workplane("XY").box(
    P["supportWidth"], P["supportLength"], support_h
)
support_seed = soft_fillet(support_seed, "|X and >Z", 2.3)
support_blanks = [
    support_seed.translate((
        sign * P["supportX"], wheel_y, pcb_top + support_h / 2.0
    )).val()
    for sign in (-1, 1)
]

supports = (
    cq.Workplane("XY").newObject([pack(support_blanks)])
    .cut(x_cylinder(axle_r + 0.06, P["axleLength"] + 3.0,
                    -axle_half - 1.5, wheel_y, wheel_z))
)

# The electronics include left and right microswitches, actuator posts, an optical sensor package and control components.
electronics = [supports.val()]
switch_body = cq.Workplane("XY").box(
    P["switchWidth"], P["switchLength"], P["switchHeight"]
)
switch_body = soft_fillet(switch_body, "|Z", 0.8)

for sign in (-1, 1):
    sx = sign * P["switchX"]
    sy = P["switchY"]
    electronics.append(
        switch_body.translate((
            sx, sy, pcb_top + P["switchHeight"] / 2.0
        )).val()
    )
    electronics.append(
        block(
            3.6, 3.8, P["switchTravel"],
            sx, sy, pcb_top + P["switchHeight"]
        )
    )

chip_specs = [
    (0.0, lens_y, 11.0, 12.0, 2.8),
    (-12.8, 1.5, 7.2, 8.4, 1.8),
    (13.0, 2.0, 6.6, 7.6, 1.7),
    (0.0, -11.2, 9.0, 5.4, 2.0),
    (-12.0, 13.4, 5.4, 4.8, 1.6),
    (12.0, 13.4, 5.4, 4.8, 1.6)
]
for x, y, dx, dy, dz in chip_specs:
    chip = cq.Workplane("XY").box(dx, dy, dz)
    chip = soft_fillet(chip, "|Z", 0.45)
    electronics.append(chip.translate((x, y, pcb_top + dz / 2.0)).val())

for x in (-15.0, -11.0, 11.0, 15.0):
    electronics.append(block(2.0, 3.0, 1.25, x, -8.8, pcb_top))

electronics_part = pack(electronics)

# The mounting screw heads seat in the PCB counterbores. Smooth shanks at the minor diameter represent the threads.
head_bottom = pcb_top - P["screwCounterDepth"]
head_top = head_bottom + P["screwHeadHeight"]
head_r = P["screwHeadDiameter"] / 2.0
shaft_r = P["screwPilot"] / 2.0 - 0.03

screw_seed = (
    cq.Workplane("XZ")
    .polyline([
        (0, P["screwBottom"]),
        (shaft_r - 0.18, P["screwBottom"]),
        (shaft_r, P["screwBottom"] + 0.18),
        (shaft_r, head_bottom),
        (head_r, head_bottom),
        (head_r, head_top - 0.18),
        (head_r - 0.18, head_top),
        (0, head_top)
    ]).close().revolve(360, (0, 0), (0, 1))
)

driver_tool = (
    cq.Workplane("XY")
    .polyline([
        (-1.35, -0.24), (-0.24, -0.24),
        (-0.24, -1.35), (0.24, -1.35),
        (0.24, -0.24), (1.35, -0.24),
        (1.35, 0.24), (0.24, 0.24),
        (0.24, 1.35), (-0.24, 1.35),
        (-0.24, 0.24), (-1.35, 0.24)
    ]).close().extrude(0.60)
    .translate((0, 0, head_top - 0.32))
)
screw_seed = screw_seed.cut(driver_tool)
screws = [
    screw_seed.translate((x, y, 0)).val()
    for x, y in boss_points
]

# The positive and negative metal battery contacts sit flush against the battery ends and base shell support walls.
battery_contacts = []
for sign in (-1, 1):
    contact = cq.Workplane("XY").box(
        contact_t, P["contactWidth"], P["contactTop"] - floor_z
    )
    contact = soft_fillet(contact, "|X and >Z", 1.0)
    contact = contact.translate((
        bat_x + sign * (bat_l / 2.0 + contact_t / 2.0),
        bat_y, (P["contactTop"] + floor_z) / 2.0
    ))
    battery_contacts.append(contact.val())

metal_part = pack([hub.val()] + screws + battery_contacts)

# The lowest points of the four low-friction feet lie on the work surface.
pad_seed = cq.Workplane("XY").circle(P["padRadius"]).extrude(f)
pad_seed = soft_fillet(pad_seed, "<Z", P["padFillet"])
feet = pack([
    pad_seed.translate((sx * P["padX"], sy * P["padY"], 0)).val()
    for sx in (-1, 1) for sy in (-1, 1)
])

PARTS = {
    "Palm rest upper shell": palm.val(),
    "Base shell and battery holder": base.val(),
    "Left button": left_button.val(),
    "Right button": right_button.val(),
    "Two side buttons": side_keys_part,
    "Non-slip scroll wheel": tire.val(),
    "Wheel shaft and hardware": metal_part,
    "PCB": board.val(),
    "Switches and components": electronics_part,
    "AA battery": battery.val(),
    "Optical lens": lens.val(),
    "Four foot pads": feet
}

MATERIALS = {
    "Palm rest upper shell": "polymerLight",
    "Base shell and battery holder": "polymer",
    "Left button": "polymerLight",
    "Right button": "polymerLight",
    "Two side buttons": "polymer",
    "Non-slip scroll wheel": "rubber",
    "Wheel shaft and hardware": "steel",
    "PCB": "pcb",
    "Switches and components": "polymer",
    "AA battery": "anodized",
    "Optical lens": "polymerLight",
    "Four foot pads": "polymerLight"
}

DENSITIES = {
    "Palm rest upper shell": P["rho"],
    "Base shell and battery holder": P["rho"],
    "Left button": P["rho"],
    "Right button": P["rho"],
    "Two side buttons": P["rho"],
    "Non-slip scroll wheel": P["rubberDensity"],
    "Wheel shaft and hardware": P["steelDensity"],
    "PCB": P["fr"],
    "Switches and components": P["electronicsDensity"],
    "AA battery": battery_density,
    "Optical lens": P["lensDensity"],
    "Four foot pads": P["footDensity"]
}

result = cq.Compound.makeCompound(list(PARTS.values()))

wheel_exposure = wheel_z + wheel_r - crown_height(0, wheel_y, 0.0)
battery_clearance = bat_z - bat_r - floor_z
foot_area = 4.0 * math.pi * (P["padRadius"] - P["padFillet"]) ** 2
mount_spacing = 2.0 * hole_y

METRICS = [
    {
        "label": "Nominal housing wall thickness",
        "value": round(t, 2),
        "unit": "mm",
        "note": "The inner and outer arcs and transverse rounds use constant-distance offsets"
    },
    {
        "label": "Scroll wheel protrusion",
        "value": round(wheel_exposure, 2),
        "unit": "mm",
        "note": "Relative to the theoretical unslotted shell surface directly above the wheel shaft"
    },
    {
        "label": "Battery bottom clearance",
        "value": round(battery_clearance, 2),
        "unit": "mm",
        "note": "From the lowest point of the battery cylinder to the inner floor of the base shell"
    },
    {
        "label": "Effective foot pad contact area",
        "value": round(foot_area, 2),
        "unit": "mm²",
        "note": "Flat area of all four foot pads excluding the bottom edge fillets"
    },
    {
        "label": "Longitudinal PCB hole spacing",
        "value": round(mount_spacing, 2),
        "unit": "mm",
        "note": "Front-to-rear center distance between the corner mounting counterbores"
    }
]
