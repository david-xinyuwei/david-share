import cadquery as cq
import math

P = {
    # Layout and state: mode is 1, 2 or 3; snapshot is an animation time snapshot
    "mode": 1,
    "snapshot": 4.5,
    "stage": 0,
    "focus": 0,
    "a": 11000,
    "b": 8000,
    "w": 1300,
    "h": 820,
    "d": 1750,
    "deskL": 3300,
    "deskT": 140,
    "deskW": 1500,
    "whL": 4000,
    "whH": 2400,
    "whW": 3200,
    "unitL": 301,
    "unitT": 14.5,
    "unitW": 220,
    "scale": 3,
    "trayL": 345,
    "trayT": 24,
    "trayW": 255,
    "carL": 1240,
    "carH": 360,
    "carW": 1550,
    "rackPitch": 380,
    "slotsPerRow": 50,
    "rackDepth": 620,
    "rackLevel": 400,
    "rackBase": 150,
    "rackWall": 12,
    "rackY": -12600,
    "topStationX": "-8850 -4570 0 4570 8850",
    "sideStationY": "6000 2000 -2000 -6000",
    "bottomStationX": "8850 4570 0 -4570 -8850",
    "routes": "-2000 -800 -8850 -6600;-500 -1600 -4570 -6600;-2000 800 -8850 6600",
    # Each group lists shifts, target units, parallel test count, run-in slots and assumed OEE, in that order
    "mode1": "1 800 6 240 0.85",
    "mode2": "2 1800 9 300 0.85",
    "mode3": "2 1800 9 300 0.88",
    "hours": 8,
    "jobs": "Bottom cover loading,Mainboard and cooling assembly,6-axis screwdriving,Battery and speakers,Display and hinges,Keyboard touchpad and top cover,Automatic screwdriving,Visual appearance inspection,Flashing and functional testing,Run-in operation,Release software and final QC,Labeling and packaging,Cobot packing and palletizing,Finished goods handoff",
    "jobSeconds": "22 34 26 28 30 32 26 24 180 7200 28 30 24 12",
    "jobTypes": "1 2 3 1 2 2 3 4 5 6 2 1 3 1",
    "operatorFactors": "0 1 2 0.5 0.5 2 2",
    "upgradeJobs": "4 6 12",
    "upgradeSeconds": "22 24 20",
    "move": 14,
    "speed": 16,
    "stageSeconds": 5,
    "deliverySeconds": 84,
    # Conveyor structure
    "beltT": 25,
    "panT": 32,
    "guideW": 32,
    "guideH": 80,
    "panMargin": 40,
    "beamW": 100,
    "beamH": 150,
    "beamWall": 6,
    "beamOffset": 500,
    "legSize": 90,
    "legWall": 6,
    "footL": 180,
    "footT": 18,
    "longSupports": 10,
    "crossSupports": 7,
    "endInset": 450,
    "turnClearance": 4,
    # Machining and mounting features
    "cornerR": 5,
    "edgeC": 0.8,
    "mountHole": 9,
    "mountCounter": 16,
    "mountDepth": 8,
    "deskRim": 160,
    "deskSkin": 18,
    "deskLegInset": 96,
    "slotL": 420,
    "slotW": 62,
    "slotX": 1180,
    "slotY": -520,
    "tagL": 600,
    "tagW": 95,
    "tagDepth": 0.3,
    "tagY": -670,
    "trayRecess": 14,
    "trayClearance": 8,
    "keyDepth": 6,
    # Signs
    "signL": 1040,
    "signW": 600,
    "signT": 36,
    "signZ": 2680,
    "signY": 650,
    "signTilt": 32,
    "signPost": 94,
    "digitT": 12,
    "digitStroke": 42,
    # Test and inspection equipment
    "testColumns": 3,
    "testPitch": 1020,
    "testWidth": 960,
    "testDepth": 900,
    "testHeight": 480,
    "testWall": 24,
    "visionSpan": 1600,
    "visionHeight": 1280,
    "visionBeam": 180,
    "visionLensOD": 168,
    "visionLensID": 108,
    # Robots and end effectors
    "robotBaseX": -900,
    "robotBaseY": -230,
    "robotFlangeR": 315,
    "robotFlangeT": 50,
    "robotBoltR": 275,
    "robotBoltCount": 8,
    "shoulderZ": 430,
    "elbowX": -450,
    "elbowZ": 1280,
    "wristX": 480,
    "wristZ": 810,
    "upperArmW": 240,
    "foreArmW": 210,
    "toolOD": 112,
    "toolID": 36,
    # Storage and logistics
    "whClear": 740,
    "whShelfT": 60,
    "whLevels": 3,
    "whPost": 110,
    "cartonL": 1110,
    "cartonW": 850,
    "cartonH": 300,
    "cartonWall": 12,
    "wheelR": 105,
    "wheelT": 100,
    "carClear": 70,
    "carDeckT": 60,
    "carWall": 18,
    "routeDash": 420,
    "routePitch": 850,
    "routeWidth": 65,
    "routeT": 2,
    # Density in grams per cubic centimeter
    "aluminumDensity": 2.70,
    "steelDensity": 7.90,
    "polymerDensity": 1.40,
    "rubberDensity": 1.15,
    "packageDensity": 1.05,
    "deviceDensity": 1.40
}

DENSITY = P["aluminumDensity"]
NAME = "Notebook assembly digital twin"

mode = int(P["mode"])
assert mode in (1, 2, 3)
assert int(P["stage"]) in (0, 1, 2, 3, 4)
assert 0 <= int(P["focus"]) <= 14

A, B = P["a"], P["b"]
W, H = P["w"], P["h"]
Q = W / 2
D = P["d"]
DL, DW, DT = P["deskL"], P["deskW"], P["deskT"]
S = P["scale"]
UL, UW, UT = P["unitL"] * S, P["unitW"] * S, P["unitT"] * S
TL, TW, TT = P["trayL"] * S, P["trayW"] * S, P["trayT"] * S
LINE_LENGTH = 4 * A + 2 * B

assert LINE_LENGTH == 60000
assert math.hypot(TL, TW) / 2 < Q
assert P["trayRecess"] < TT
assert P["beamOffset"] + P["beamW"] / 2 < Q

job_names = P["jobs"].split(",")
job_times = [float(v) for v in P["jobSeconds"].split()]
job_types = [int(v) for v in P["jobTypes"].split()]
operator_factors = [float(v) for v in P["operatorFactors"].split()]
upgrade_ids = [int(v) for v in P["upgradeJobs"].split()]
upgrade_times = [float(v) for v in P["upgradeSeconds"].split()]

assert len(job_names) == len(job_times) == len(job_types) == 14

# All three modes use the same station task times and parallel time adjustment rules.
# Demand takt time and achievable takt time adjusted for OEE are calculated separately.
def calculate_mode(m):
    config = [float(v) for v in P["mode" + str(m)].split()]
    shifts, target, parallel, slots = [int(v) for v in config[:4]]
    efficiency = config[4]
    raw = list(job_times)
    codes = list(job_types)
    if m == 3:
        for station, seconds in zip(upgrade_ids, upgrade_times):
            raw[station - 1] = seconds
            codes[station - 1] = 3
    effective = list(raw)
    effective[8] /= parallel
    effective[9] /= slots
    available = shifts * P["hours"] * 3600
    takt = available / target
    bottleneck = max(effective)
    bottleneck_id = effective.index(bottleneck) + 1
    balance = 100 * sum(effective) / (len(effective) * bottleneck)
    headcount = sum(operator_factors[c] for c in codes)
    hourly = 3600 * efficiency / bottleneck
    output = hourly * shifts * P["hours"]
    transport = (len(effective) - 1) * P["move"]
    equivalent_wip = hourly * (sum(effective) + transport) / 3600
    residence_wip = hourly * (sum(raw) + transport) / 3600
    aging_occupancy = hourly * raw[9] / 3600
    return {
        "mode": m,
        "shifts": shifts,
        "target": target,
        "parallel": parallel,
        "slots": slots,
        "oee": efficiency,
        "rawSeconds": raw,
        "effectiveSeconds": effective,
        "codes": codes,
        "takt": takt,
        "balance": balance,
        "bottleneck": bottleneck,
        "bottleneckID": bottleneck_id,
        "effectiveCycle": bottleneck / efficiency,
        "operators": headcount,
        "hourlyOutput": hourly,
        "estimatedOutput": output,
        "outputGap": target - output,
        "perOperatorHour": hourly / headcount,
        "equivalentWIP": equivalent_wip,
        "residenceWIP": residence_wip,
        "agingOccupancy": aging_occupancy,
        "fullInspection": m == 3
    }

MODE_REPORTS = {m: calculate_mode(m) for m in (1, 2, 3)}
R = MODE_REPORTS[mode]

STAGES = {
    1: {"name": "Loading", "stations": (1,)},
    2: {"name": "Assembly", "stations": (2, 3, 4, 5, 6, 7)},
    3: {"name": "Testing and run-in", "stations": (8, 9, 10, 11)},
    4: {"name": "Packaging and shipping", "stations": (12, 13, 14)}
}

active_stage = int(P["stage"])
if active_stage == 0:
    active_stage = int(P["snapshot"] / P["stageSeconds"]) % 4 + 1

focus = int(P["focus"])
process_time = P["snapshot"] * P["speed"]

# Coordinate convention: The visualization model maps planar coordinates to X and negative Y, with Z vertical.
# At each station, local X follows material flow and local Y points outward from the line.
top_x = [float(v) for v in P["topStationX"].split()]
side_y = [float(v) for v in P["sideStationY"].split()]
bottom_x = [float(v) for v in P["bottomStationX"].split()]

station_poses = []
station_distances = []

for x in top_x:
    station_poses.append((x, B + D, 0))
    station_distances.append(A + x)
for y in side_y:
    station_poses.append((A + D, y, -90))
    station_distances.append(2 * A + B - y)
for x in bottom_x:
    station_poses.append((x, -B - D, 180))
    station_distances.append(2 * A + 2 * B + A - x)

assert len(station_poses) == 14
assert all(station_distances[i] < station_distances[i + 1] for i in range(13))

type_names = {
    1: "Manual station",
    2: "Manual station",
    3: "Robot",
    4: "Vision inspection",
    5: "Test station",
    6: "Run-in rack",
    7: "Automated guided vehicle"
}

# Short bars on the right of each sign: manual 1, robot 2, vision 3, testing 4, run-in 5, logistics 6.
category_bars = {1: 1, 2: 1, 3: 2, 4: 3, 5: 4, 6: 5, 7: 6}

def world_point(pose, x, y, z):
    px, py, angle = pose
    angle = math.radians(angle)
    return (
        px + x * math.cos(angle) - y * math.sin(angle),
        py + x * math.sin(angle) + y * math.cos(angle),
        z
    )

STATIONS = []
for i, pose in enumerate(station_poses):
    number = i + 1
    stage_id = next(k for k in STAGES if number in STAGES[k]["stations"])
    code = 7 if number == 14 else R["codes"][i]
    highlighted = number == focus if focus else stage_id == active_stage
    STATIONS.append({
        "number": number,
        "name": job_names[i],
        "category": type_names[code],
        "categoryCode": code,
        "stage": stage_id,
        "active": highlighted,
        "position": pose,
        "hotspot": world_point(pose, 0, P["signY"], P["signZ"] + P["signT"]),
        "distance": station_distances[i],
        "rawSeconds": R["rawSeconds"][i],
        "effectiveSeconds": R["effectiveSeconds"][i],
        "operators": operator_factors[R["codes"][i]],
        "parallel": R["parallel"] if number == 9 else R["slots"] if number == 10 else 1,
        "fullInspection": number == 8 and mode == 3,
        "bottleneck": number == R["bottleneckID"]
    })

# Geometry helper functions. Input coordinates for all boxes specify the bottom face center.
def box(x, y, z, length, width, height):
    return cq.Solid.makeBox(
        length, width, height,
        cq.Vector(x - length / 2, y - width / 2, z)
    )

def cyl(x, y, z, radius, height):
    return cq.Solid.makeCylinder(radius, height, cq.Vector(x, y, z))

def cyl_y(x, y, z, radius, length):
    return cq.Solid.makeCylinder(
        radius, length, cq.Vector(x, y, z), cq.Vector(0, 1, 0)
    )

def cyl_x(x, y, z, radius, length):
    return cq.Solid.makeCylinder(
        radius, length, cq.Vector(x, y, z), cq.Vector(1, 0, 0)
    )

def group(items):
    return cq.Compound.makeCompound(items)

def at(shape, pose, x=0, y=0, z=0):
    px, py, angle = pose
    out = shape.translate((x, y, z))
    if angle:
        out = out.rotate((0, 0, 0), (0, 0, 1), angle)
    return out.translate((px, py, 0))

def soft_chamfer(wp, face, size):
    for c in (size, size / 2, size / 4):
        try:
            return wp.faces(face).edges("not %CIRCLE").chamfer(c)
        except Exception:
            continue
    return wp

def round_block(length, width, height, radius):
    body = cq.Workplane("XY").box(length, width, height, centered=(True, True, False))
    r = min(radius, length / 4, width / 4)
    for candidate in (r, r / 2, r / 4):
        try:
            return body.edges("|Z").fillet(candidate)
        except Exception:
            continue
    return body

def tube_z(size, thickness, height):
    return (
        cq.Workplane("XY")
        .rect(size, size)
        .rect(size - 2 * thickness, size - 2 * thickness)
        .extrude(height).val()
    )

def tube_x(length, width, height, thickness):
    return (
        cq.Workplane("YZ")
        .rect(width, height)
        .rect(width - 2 * thickness, height - 2 * thickness)
        .extrude(length)
        .translate((-length / 2, 0, height / 2)).val()
    )

def annulus(outer, inner, height):
    return cq.Workplane("XY").circle(outer).circle(inner).extrude(height).val()

def circular_chamfer(wp, face, size):
    for c in (size, size / 2, size / 4):
        try:
            return wp.faces(face).edges().chamfer(c)
        except Exception:
            continue
    return wp

frames = []
belts = []
desks = []
markers = []
robots = []
vision = []
testers = []
racks = []
warehouse = []
vehicles = []
packaging = []
devices = []

# 1. Continuous U-shaped conveyor frame, straight belt sections and two corner turntables.
belt_t = P["beltT"]
pan_t = P["panT"]
belt_bottom = H - belt_t
pan_bottom = belt_bottom - pan_t
beam_bottom = pan_bottom - P["beamH"]
wide = Q + P["panMargin"]

pan_outline = [
    (-A, B + wide),
    (A + wide, B + wide),
    (A + wide, -B - wide),
    (-A, -B - wide),
    (-A, -B + wide),
    (A - wide, -B + wide),
    (A - wide, B - wide),
    (-A, B - wide)
]

pan = cq.Workplane("XY").polyline(pan_outline).close().extrude(pan_t)
pan = pan.edges("|Z").fillet(P["cornerR"])
pan = soft_chamfer(pan, "<Z", P["edgeC"])
frames.append(pan.val().translate((0, 0, pan_bottom)))

for side in (-1, 1):
    belts.append(box(-Q / 2, side * B, belt_bottom, 2 * A - Q, W, belt_t))
    turn = cq.Workplane("XY").circle(Q - P["turnClearance"]).extrude(belt_t)
    turn = circular_chamfer(turn, ">Z", P["edgeC"])
    frames.append(turn.val().translate((A, side * B, belt_bottom)))

belts.append(box(A, 0, belt_bottom, W, 2 * (B - Q), belt_t))

gw, gh = P["guideW"], P["guideH"]
for side in (-1, 1):
    frames.append(box(
        Q / 2, side * (B + Q + gw / 2), belt_bottom,
        2 * A + Q, gw, gh
    ))
    frames.append(box(
        -Q / 2, side * (B - Q - gw / 2), belt_bottom,
        2 * A - Q, gw, gh
    ))

frames.append(box(A + Q + gw / 2, 0, belt_bottom, gw, 2 * (B + Q + gw), gh))
frames.append(box(A - Q - gw / 2, 0, belt_bottom, gw, 2 * (B - Q - gw), gh))

beam_long = tube_x(2 * A + Q, P["beamW"], P["beamH"], P["beamWall"])
beam_cross = tube_x(2 * (B - Q), P["beamW"], P["beamH"], P["beamWall"])
beam_cross = beam_cross.rotate((0, 0, 0), (0, 0, 1), 90)

foot_t = P["footT"]
foot_size = P["footL"]
foot = round_block(foot_size, foot_size, foot_t, P["cornerR"])
foot = soft_chamfer(foot, ">Z", P["edgeC"])
foot_pitch = foot_size / 2 - 22
foot_points = [(sx * foot_pitch, sy * foot_pitch) for sx in (-1, 1) for sy in (-1, 1)]
foot = (
    foot.faces(">Z").workplane().pushPoints(foot_points)
    .cboreHole(P["mountHole"], P["mountCounter"], P["mountDepth"])
)
foot_shape = foot.val()
line_leg = tube_z(P["legSize"], P["legWall"], beam_bottom - foot_t)
support = group([foot_shape, line_leg.translate((0, 0, foot_t))])

for side in (-1, 1):
    for offset in (-P["beamOffset"], P["beamOffset"]):
        yy = side * B + offset
        frames.append(beam_long.translate((Q / 2, yy, beam_bottom)))
        for j in range(int(P["longSupports"])):
            x = -A + P["endInset"]
            x += j * (2 * A + Q - 2 * P["endInset"]) / (P["longSupports"] - 1)
            frames.append(support.translate((x, yy, 0)))

for offset in (-P["beamOffset"], P["beamOffset"]):
    xx = A + offset
    frames.append(beam_cross.translate((xx, 0, beam_bottom)))
    for j in range(int(P["crossSupports"])):
        y = -B + Q + P["endInset"]
        y += j * (2 * (B - Q) - 2 * P["endInset"]) / (P["crossSupports"] - 1)
        frames.append(support.translate((xx, y, 0)))

# 2. Fourteen hollow workbenches with counterbores, oblong cable slots and shallow nameplate recesses.
deck = round_block(DL, DW, DT, P["cornerR"])
deck = soft_chamfer(deck, ">Z", P["edgeC"])
leg_x = DL / 2 - P["deskLegInset"]
leg_y = DW / 2 - P["deskLegInset"]
desk_points = [(sx * leg_x, sy * leg_y) for sx in (-1, 1) for sy in (-1, 1)]

deck = (
    deck.faces(">Z").workplane().pushPoints(desk_points)
    .cboreHole(P["mountHole"], P["mountCounter"], P["mountDepth"])
)
desk_cavity = box(
    0, 0, -1,
    DL - 2 * P["deskRim"],
    DW - 2 * P["deskRim"],
    DT - P["deskSkin"] + 1
)
deck = deck.cut(desk_cavity)

desk_slots = (
    cq.Workplane("XY")
    .pushPoints([(-P["slotX"], P["slotY"]), (P["slotX"], P["slotY"])])
    .slot2D(P["slotL"], P["slotW"])
    .extrude(DT + 2)
    .translate((0, 0, -1))
)
deck = deck.cut(desk_slots)
tag_tool = box(
    0, P["tagY"], DT - P["tagDepth"],
    P["tagL"], P["tagW"], P["tagDepth"] + 1
)
deck = deck.cut(tag_tool)

desk_post = tube_z(P["legSize"], P["legWall"], H - DT - foot_t)
desk_elements = [deck.val().translate((0, 0, H - DT))]
for x, y in desk_points:
    desk_elements.append(foot_shape.translate((x, y, 0)))
    desk_elements.append(desk_post.translate((x, y, foot_t)))

desk_frame = group(desk_elements)
for pose in station_poses:
    desks.append(at(desk_frame, pose))

# 3. Solid numbered signs. Raised seven-segment digits show station numbers, and short bars on the right indicate the automation category.
# An additional raised border highlights the current stage or specified hotspot.
sign_l, sign_w, sign_t = P["signL"], P["signW"], P["signT"]
sign_y, sign_z = P["signY"], P["signZ"]
tilt = P["signTilt"]
slope = math.tan(math.radians(tilt))
post_half = P["signPost"] / 2

sign_plate = round_block(sign_l, sign_w, sign_t, P["cornerR"])
sign_plate = soft_chamfer(sign_plate, ">Z", P["edgeC"])
sign_plate = sign_plate.val()

sign_support = (
    cq.Workplane("YZ")
    .polyline([
        (sign_y - post_half, H),
        (sign_y + post_half, H),
        (sign_y + post_half, sign_z + post_half * slope),
        (sign_y - post_half, sign_z - post_half * slope)
    ]).close().extrude(P["signPost"])
    .translate((-post_half, 0, 0)).val()
)

def incline_sign(shape):
    return (
        shape.rotate((0, 0, 0), (1, 0, 0), tilt)
        .translate((0, sign_y, sign_z))
    )

sign_base = group([sign_support, incline_sign(sign_plate)])

digit_map = {
    "0": "abcdef",
    "1": "bc",
    "2": "abdeg",
    "3": "abcdg",
    "4": "bcfg",
    "5": "acdfg",
    "6": "acdefg",
    "7": "abc",
    "8": "abcdefg",
    "9": "abcdfg"
}
stroke = P["digitStroke"]
digit_thickness = P["digitT"]
segment_layout = {
    "a": (0, 218, 194, stroke),
    "b": (122, 109, stroke, 170),
    "c": (122, -109, stroke, 170),
    "d": (0, -218, 194, stroke),
    "e": (-122, -109, stroke, 170),
    "f": (-122, 109, stroke, 170),
    "g": (0, 0, 194, stroke)
}
sign_border = (
    cq.Workplane("XY")
    .rect(sign_l - 24, sign_w - 24)
    .rect(sign_l - 60, sign_w - 60)
    .extrude(digit_thickness)
    .translate((0, 0, sign_t)).val()
)

for info in STATIONS:
    pose = info["position"]
    desks.append(at(sign_base, pose))
    numeral = "{:02d}".format(info["number"])
    pieces = []
    for xc, digit in zip((-286, 52), numeral):
        for segment in digit_map[digit]:
            dx, dy, length, width = segment_layout[segment]
            pieces.append(box(xc + dx, dy, sign_t, length, width, digit_thickness))
    count = category_bars[info["categoryCode"]]
    for j in range(count):
        pieces.append(box(354, (j - (count - 1) / 2) * 66, sign_t, 118, 32, digit_thickness))
    if info["active"]:
        pieces.append(sign_border)
    markers.append(at(incline_sign(group(pieces)), pose))

# 4. Traveling pallets, notebook workpieces, function key areas, touchpads and totes.
tray = round_block(TL, TW, TT, P["cornerR"])
tray = soft_chamfer(tray, ">Z", P["edgeC"])
tray_pocket = box(
    0, 0, TT - P["trayRecess"],
    UL + P["trayClearance"], UW + P["trayClearance"],
    P["trayRecess"] + 1
)
tray_shape = tray.cut(tray_pocket).val()

unit = round_block(UL, UW, UT, P["cornerR"])
unit = soft_chamfer(unit, ">Z", P["edgeC"])
flat_unit = unit.val()
key_tool = group([
    box(0, UW * 0.18, UT - P["keyDepth"], UL * 0.82, UW * 0.43, P["keyDepth"] + 1),
    box(0, -UW * 0.255, UT - P["keyDepth"], UL * 0.27, UW * 0.23, P["keyDepth"] + 1)
])
keyboard_unit = unit.cut(key_tool).val()

unit_bottom = TT - P["trayRecess"]
unit_top = unit_bottom + UT

screen = round_block(UL, 40, 530, P["cornerR"])
screen_window = box(0, -19, 33, UL - 64, 12, 464)
screen_shape = screen.cut(screen_window).val()

carton_l, carton_w, carton_h = P["cartonL"], P["cartonW"], P["cartonH"]
carton_wall = P["cartonWall"]
carton_body = round_block(carton_l, carton_w, carton_h, P["cornerR"])
carton_void = box(
    0, 0, carton_wall,
    carton_l - 2 * carton_wall, carton_w - 2 * carton_wall,
    carton_h - 2 * carton_wall
)
carton_body = carton_body.cut(carton_void)
carton_shape = group([
    carton_body.val(),
    box(0, 0, carton_h, 86, carton_w - 12, 3)
])

def place_product(pose, x, y, z, keyboard=False, opened=False):
    packaging.append(at(tray_shape, pose, x, y, z))
    body = keyboard_unit if keyboard else flat_unit
    devices.append(at(body, pose, x, y, z + unit_bottom))
    if opened:
        devices.append(at(screen_shape, pose, x, y + UW / 2 - 26, z + unit_top))

# Positioning by arc length along the conveyor path. Workpiece orientation changes continuously near corners.
def path_pose(distance):
    s = max(0, min(LINE_LENGTH, distance))
    if s <= 2 * A:
        x, y = -A + s, B
    elif s <= 2 * A + 2 * B:
        x, y = A, B - (s - 2 * A)
    else:
        x, y = A - (s - 2 * A - 2 * B), -B
    turn1 = max(0, min(1, (s - 2 * A + Q) / (2 * Q)))
    turn2 = max(0, min(1, (s - 2 * A - 2 * B + Q) / (2 * Q)))
    angle = -90 * (turn1 + turn2)
    return (x, y, angle)

flow_fraction = (process_time / P["move"]) % 1
flow_nodes = [TL / 2 + 45] + station_distances + [LINE_LENGTH - carton_l / 2 - 45]
FLOW_STATE = []

for j in range(len(flow_nodes) - 1):
    distance = flow_nodes[j] + flow_fraction * (flow_nodes[j + 1] - flow_nodes[j])
    pose = path_pose(distance)
    boxed = distance >= station_distances[11]
    if boxed:
        packaging.append(at(carton_shape, pose, 0, 0, H))
    else:
        place_product(pose, 0, 0, H, keyboard=distance >= station_distances[4])
    FLOW_STATE.append({
        "distance": distance,
        "position": pose,
        "boxed": boxed,
        "nextStation": min(14, j + 1)
    })

# 5. Robots. Side-mounted links, rotary shafts and shoulder, elbow and wrist joints use true cylinders and oblong links.
def arm_link(x1, z1, x2, z2, width, ymin, ymax):
    dx, dz = x2 - x1, z2 - z1
    length = math.hypot(dx, dz)
    angle = math.degrees(math.atan2(dz, dx))
    return (
        cq.Workplane("XZ")
        .slot2D(length + width, width, angle)
        .extrude(ymax - ymin)
        .translate(((x1 + x2) / 2, ymax, (z1 + z2) / 2)).val()
    )

base_x, base_y = P["robotBaseX"], P["robotBaseY"]
shoulder_z = P["shoulderZ"]
elbow_x, elbow_z = P["elbowX"], P["elbowZ"]
wrist_x, wrist_z = P["wristX"], P["wristZ"]

robot_flange = cq.Workplane("XY").circle(P["robotFlangeR"]).extrude(P["robotFlangeT"])
robot_flange = circular_chamfer(robot_flange, ">Z", P["edgeC"])
robot_flange = (
    robot_flange.faces(">Z").workplane()
    .polarArray(P["robotBoltR"], 0, 360, int(P["robotBoltCount"]))
    .hole(P["mountHole"])
)

swivel = (
    cq.Workplane("XZ")
    .polyline([
        (0, 50), (244, 50), (245, 51),
        (245, 115), (220, 115), (220, 208),
        (200, 208), (200, 259), (199, 260), (0, 260)
    ]).close().revolve(360, (0, 0), (0, 1)).val()
)

robot_common = [
    robot_flange.val().translate((base_x, base_y, 0)),
    swivel.translate((base_x, base_y, 0)),
    box(base_x, base_y, 260, 330, 240, 340),
    cyl_y(base_x, -110, shoulder_z, 155, 70),
    arm_link(base_x, shoulder_z, elbow_x, elbow_z, P["upperArmW"], -40, 95),
    cyl_y(elbow_x, -185, elbow_z, 150, 145),
    arm_link(elbow_x, elbow_z, wrist_x, wrist_z, P["foreArmW"], -310, -185),
    cyl_y(wrist_x, -185, wrist_z, 125, 85),
    box(wrist_x, 0, wrist_z - 140, 250, 200, 280),
    cyl(wrist_x, 0, 530, 95, wrist_z - 140 - 530)
]

def make_end_tool(target_height, gripper):
    if gripper:
        bottom = target_height + 65
    else:
        bottom = target_height + 35
    sleeve = (
        cq.Workplane("XY")
        .circle(P["toolOD"] / 2).circle(P["toolID"] / 2)
        .extrude(530 - bottom)
    )
    sleeve = circular_chamfer(sleeve, "<Z", P["edgeC"])
    items = [sleeve.val().translate((wrist_x, 0, bottom))]
    if gripper:
        items.append(box(wrist_x, 0, target_height + 30, 360, 220, 35))
        for sx in (-1, 1):
            items.append(cyl(wrist_x + sx * 120, 0, target_height + 4, 48, 26))
    else:
        items.append(cyl(wrist_x, 0, target_height + 4, P["toolID"] / 2, 36))
    return group(items)

robot_body = group(robot_common)
screw_tool = make_end_tool(unit_top, False)
assembly_tool = make_end_tool(unit_top, True)
packing_tool = make_end_tool(carton_h + 3, True)

for info in STATIONS:
    number = info["number"]
    pose = info["position"]
    if info["categoryCode"] != 3:
        continue
    robots.append(at(robot_body, pose, 0, 0, H))
    if number in (12, 13):
        robots.append(at(packing_tool, pose, 0, 0, H))
        packaging.append(at(carton_shape, pose, wrist_x, 0, H))
    else:
        tool = screw_tool if number in (3, 7) else assembly_tool
        robots.append(at(tool, pose, 0, 0, H))
        place_product(pose, wrist_x, 0, H, keyboard=number >= 6)

# 6. Manual assembly, material fixtures and sample workpieces at each process stage.
for info in STATIONS:
    number = info["number"]
    pose = info["position"]
    if info["categoryCode"] == 3 or number in (8, 9):
        continue
    if number == 1:
        place_product(pose, -610, 0, H)
        place_product(pose, 610, 0, H)
    elif number == 2:
        place_product(pose, 0, 0, H)
        board_z = H + unit_top
        devices.append(at(box(-80, 0, 0, 640, 440, 18), pose, 0, 0, board_z))
        for x, y in [(-230, -80), (-45, 95), (85, -85)]:
            devices.append(at(box(x, y, 0, 112, 94, 28), pose, 0, 0, board_z + 18))
        devices.append(at(annulus(128, 76, 42), pose, 260, 30, board_z + 18))
        devices.append(at(cyl(0, 0, 0, 55, 42), pose, 260, 30, board_z + 18))
    elif number == 4:
        place_product(pose, 0, 0, H)
        for x in (-180, 180):
            devices.append(at(box(x, 0, 0, 330, 330, 46), pose, 0, 0, H + unit_top))
        for x in (-394, 394):
            devices.append(at(cyl(0, 0, 0, 44, 38), pose, x, 0, H + unit_top))
    elif number in (5, 11):
        place_product(pose, 0, -80, H, keyboard=True, opened=True)
    elif number == 6:
        place_product(pose, 0, 0, H, keyboard=True)
    elif number == 10:
        place_product(pose, -610, 0, H, keyboard=True)
        place_product(pose, 610, 0, H, keyboard=True)
    elif number in (12, 14):
        packaging.append(at(carton_shape, pose, 0, 0, H))

# 7. Vision inspection gantry with a true ring light and hollow lens barrel.
vision_pose = station_poses[7]
vision_height = P["visionHeight"]
vision_span = P["visionSpan"]
vision_items = []

vision_column = (
    cq.Workplane("XY")
    .rect(160, 360).rect(136, 336)
    .extrude(vision_height).val()
)
for side in (-1, 1):
    vision_items.append(vision_column.translate((side * vision_span / 2, 0, 0)))

vision_beam = tube_x(vision_span + 200, 360, P["visionBeam"], 14)
vision_items.append(vision_beam.translate((0, 0, vision_height)))

lens_body = (
    cq.Workplane("XY")
    .circle(P["visionLensOD"] / 2)
    .circle(P["visionLensID"] / 2)
    .extrude(230)
)
lens_body = circular_chamfer(lens_body, "<Z", P["edgeC"])
lens_ring = annulus(135, 82, 45)

camera_xs = (-360, 0, 360) if mode == 3 else (-290, 290)
for x in camera_xs:
    vision_items.append(lens_body.val().translate((x, 0, vision_height - 230)))
    vision_items.append(lens_ring.translate((x, 0, vision_height - 275)))
    vision_items.append(cyl(x, 0, vision_height - 220, 53, 16))

vision.append(at(group(vision_items), vision_pose, 0, 0, H))
place_product(vision_pose, 0, 0, H, keyboard=True)

# 8. Flashing and functional test stations: six units on two levels in single-shift mode and nine units on three levels in double-shift and upgrade modes.
test_pose = station_poses[8]
test_w, test_h = P["testWidth"], P["testHeight"]
test_d, test_wall = P["testDepth"], P["testWall"]
columns = int(P["testColumns"])
assert R["parallel"] % columns == 0

test_case = (
    cq.Workplane("XZ")
    .rect(test_w, test_h)
    .rect(test_w - 2 * test_wall, test_h - 2 * test_wall)
    .extrude(test_d)
    .translate((0, test_d / 2, test_h / 2)).val()
)
test_back = box(
    0, test_d / 2 - test_wall / 2, test_wall,
    test_w - 2 * test_wall, test_wall, test_h - 2 * test_wall
)
test_console = box(0, 175, test_wall, 730, 260, 280)
test_display = box(0, 36, test_wall + 62, 560, 18, 170)
test_pad = box(0, -221, test_wall, 670, 345, 34)
test_fixture = box(0, -221, test_wall + 34, 560, 270, 35)
test_machine = group([
    test_case, test_back, test_console,
    test_display, test_pad, test_fixture
])

for j in range(R["parallel"]):
    col, row = j % columns, j // columns
    x = (col - (columns - 1) / 2) * P["testPitch"]
    z = H + row * test_h
    testers.append(at(test_machine, test_pose, x, 0, z))

# 9. Run-in rack. Each cell has an independent hollow rectangular section rather than a solid block.
# Slots are modeled at actual pitch. Products in the rack use original dimensions, while conveyed workpieces are enlarged for illustration.
rack_pitch = P["rackPitch"]
rack_level = P["rackLevel"]
rack_wall = P["rackWall"]
rack_depth = P["rackDepth"]
rack_base = P["rackBase"]
rack_y = P["rackY"]
rack_columns = int(P["slotsPerRow"])
slot_count = int(R["slots"])
rack_length = rack_columns * rack_pitch

assert P["trayL"] < rack_pitch - 2 * rack_wall
assert P["trayW"] < rack_depth
assert rack_y + rack_depth / 2 < -B - D - DW / 2

rack_plinth = tube_x(rack_length, rack_depth, rack_base, rack_wall)
racks.append(rack_plinth.translate((0, rack_y, 0)))

rack_cell = (
    cq.Workplane("XZ")
    .rect(rack_pitch, rack_level)
    .rect(rack_pitch - 2 * rack_wall, rack_level - 2 * rack_wall)
    .extrude(rack_depth)
    .translate((0, rack_depth / 2, rack_level / 2)).val()
)

rack_tray = box(0, 0, 0, P["trayL"], P["trayW"], P["trayT"])
rack_unit = box(0, 0, 0, P["unitL"], P["unitW"], P["unitT"])
occupied_slots = min(slot_count, int(round(R["agingOccupancy"])))
rack_rows = int(math.ceil(slot_count / rack_columns))
AGING_STATE = []

for j in range(slot_count):
    row, col = j // rack_columns, j % rack_columns
    x = ((rack_columns - 1) / 2 - col) * rack_pitch
    z = rack_base + row * rack_level
    racks.append(rack_cell.translate((x, rack_y, z)))
    occupied = ((j + 1) * occupied_slots // slot_count) > (j * occupied_slots // slot_count)
    if occupied:
        inner_y = rack_y + (rack_depth - P["trayW"]) / 2 - 24
        inner_z = z + rack_wall
        packaging.append(rack_tray.translate((x, inner_y, inner_z)))
        devices.append(rack_unit.translate((x, inner_y, inner_z + P["trayT"])))
    AGING_STATE.append({
        "slot": j + 1,
        "row": row + 1,
        "column": col + 1,
        "occupied": occupied
    })

# 10. Line-side storage. The base provides clearance for delivery vehicles, with three open shelving levels above.
wh_l, wh_w, wh_h = P["whL"], P["whW"], P["whH"]
wh_clear, wh_t = P["whClear"], P["whShelfT"]
wh_post = P["whPost"]
wh_levels = int(P["whLevels"])
wh_pitch = (wh_h - wh_clear - wh_t) / wh_levels

warehouse_lower = tube_z(150, 8, wh_clear)
for sx in (-1, 1):
    for sy in (-1, 1):
        warehouse.append(warehouse_lower.translate((sx * 1030, sy * 490, 0)))

warehouse.append(box(0, 0, wh_clear, wh_l, wh_w, wh_t))
warehouse.append(box(0, 0, wh_h - wh_t, wh_l, wh_w, wh_t))

wh_upright = tube_z(wh_post, 7, wh_h - wh_clear - 2 * wh_t)
for sx in (-1, 1):
    for sy in (-1, 1):
        warehouse.append(wh_upright.translate((
            sx * (wh_l - wh_post) / 2,
            sy * (wh_w - wh_post) / 2,
            wh_clear + wh_t
        )))

for level in range(1, wh_levels):
    warehouse.append(box(
        0, 0, wh_clear + level * wh_pitch,
        wh_l - 2 * wh_post, wh_w, wh_t
    ))

for level in range(wh_levels):
    shelf_z = wh_clear + level * wh_pitch + wh_t
    for x in (-1220, 0, 1220):
        for y in (-800, 800):
            packaging.append(carton_shape.translate((x, y, shelf_z)))

# 11. Delivery vehicle. Hollow lower housing, four cylindrical wheels, cargo platform with counterbores and a wiring slot.
car_l, car_w, car_h = P["carL"], P["carW"], P["carH"]
wheel_r, wheel_t = P["wheelR"], P["wheelT"]
car_clear = P["carClear"]
car_t = P["carDeckT"]
car_wall = P["carWall"]
hull_l = car_l - 2 * wheel_t
hull_h = car_h - car_clear - car_t

car_hull = round_block(hull_l, car_w, hull_h, P["cornerR"])
car_hull = soft_chamfer(car_hull, "<Z", P["edgeC"])
car_void = box(
    0, 0, -1,
    hull_l - 2 * car_wall,
    car_w - 2 * car_wall,
    hull_h - car_wall + 1
)
car_hull = car_hull.cut(car_void)

car_deck = round_block(car_l, car_w, car_t, P["cornerR"])
car_deck = soft_chamfer(car_deck, ">Z", P["edgeC"])
car_holes = [
    (sx * (car_l / 2 - 65), sy * (car_w / 2 - 70))
    for sx in (-1, 1) for sy in (-1, 1)
]
car_deck = (
    car_deck.faces(">Z").workplane().pushPoints(car_holes)
    .cboreHole(P["mountHole"], P["mountCounter"], P["mountDepth"])
)
car_slots = (
    cq.Workplane("XY")
    .pushPoints([(0, -605), (0, 605)])
    .slot2D(440, 62)
    .extrude(car_t + 2)
    .translate((0, 0, -1))
)
car_deck = car_deck.cut(car_slots)

car_items = [
    car_hull.val().translate((0, 0, car_clear)),
    car_deck.val().translate((0, 0, car_h - car_t))
]
for y in (-495, 495):
    car_items.append(cyl_x(-car_l / 2, y, wheel_r, wheel_r, wheel_t))
    car_items.append(cyl_x(hull_l / 2, y, wheel_r, wheel_r, wheel_t))

car_template = group(car_items)
route_values = [
    [float(v) for v in row.split()]
    for row in P["routes"].split(";")
]
delivery_phase = (process_time / P["deliverySeconds"]) % 2
delivery_fraction = 1 - abs(1 - delivery_phase)
DELIVERY_STATE = []

for j, route in enumerate(route_values):
    x0, z0, x1, z1 = route
    y0, y1 = -z0, -z1
    x = x0 + (x1 - x0) * delivery_fraction
    y = y0 + (y1 - y0) * delivery_fraction
    vehicles.append(car_template.translate((x, y, 0)))
    if j == 2:
        packaging.append(carton_shape.translate((x, y, car_h)))
    else:
        place_product((x, y, 0), 0, 0, car_h, keyboard=False)

    dx, dy = x1 - x0, y1 - y0
    distance = math.hypot(dx, dy)
    angle = math.degrees(math.atan2(dy, dx))
    dash_count = int(distance / P["routePitch"])
    for k in range(dash_count):
        f = (k + 0.5) / dash_count
        dash = box(0, 0, -P["routeT"], P["routeDash"], P["routeWidth"], P["routeT"])
        dash = dash.rotate((0, 0, 0), (0, 0, 1), angle)
        markers.append(dash.translate((x0 + dx * f, y0 + dy * f, 0)))

    DELIVERY_STATE.append({
        "vehicle": j + 1,
        "position": (x, y, 0),
        "destination": (x1, y1, 0),
        "outbound": delivery_phase <= 1,
        "routeLength": distance
    })

# Each group is an assembly compound to avoid individual Boolean unions of numerous repeated parts.
PARTS = {
    "Steel conveyor frame": group(frames),
    "Conveyor belt": group(belts),
    "Station bench frame": group(desks),
    "Number and route signs": group(markers),
    "Assembly and palletizing robots": group(robots),
    "Vision inspection gantry": group(vision),
    "Parallel test station bank": group(testers),
    "Run-in slot rack": group(racks),
    "Line-side material storage": group(warehouse),
    "Delivery and handoff fleet": group(vehicles),
    "Returnable pallets and packaging": group(packaging),
    "Notebooks and tooling": group(devices)
}

MATERIALS = {
    "Steel conveyor frame": "powderCoat",
    "Conveyor belt": "rubber",
    "Station bench frame": "aluminum",
    "Number and route signs": "polymer",
    "Assembly and palletizing robots": "anodized",
    "Vision inspection gantry": "aluminumCast",
    "Parallel test station bank": "steel",
    "Run-in slot rack": "aluminum",
    "Line-side material storage": "powderCoat",
    "Delivery and handoff fleet": "anodized",
    "Returnable pallets and packaging": "polymerLight",
    "Notebooks and tooling": "polymer"
}

DENSITIES = {
    "Steel conveyor frame": P["steelDensity"],
    "Conveyor belt": P["rubberDensity"],
    "Station bench frame": P["aluminumDensity"],
    "Number and route signs": P["polymerDensity"],
    "Assembly and palletizing robots": P["aluminumDensity"],
    "Vision inspection gantry": P["aluminumDensity"],
    "Parallel test station bank": P["steelDensity"],
    "Run-in slot rack": P["aluminumDensity"],
    "Line-side material storage": P["steelDensity"],
    "Delivery and handoff fleet": P["aluminumDensity"],
    "Returnable pallets and packaging": P["packageDensity"],
    "Notebooks and tooling": P["deviceDensity"]
}

result = cq.Compound.makeCompound(list(PARTS.values()))

# Engineering metrics are analytical estimates. They exclude simulation of failures, blocking, queues and random task times.
# Equivalent WIP uses task times adjusted for parallel processing. Resident WIP retains the full run-in time.
METRICS = [
    {
        "label": "Demand takt time",
        "value": round(R["takt"], 2),
        "unit": "s/unit",
        "note": "Mode %s, %s shifts totaling %s hours, target %s units; achievable takt time after overall efficiency adjustment is %.2f s/unit.".format(
            mode, R["shifts"], R["shifts"] * P["hours"],
            R["target"], R["effectiveCycle"]
        )
    },
    {
        "label": "Line-balance rate (%)",
        "value": round(R["balance"], 2),
        "unit": "%",
        "note": "The bottleneck is station %02d %s, with an equivalent processing time of %.2f s; testing runs %s units in parallel, with %s burn-in slots.".format(
            R["bottleneckID"], job_names[R["bottleneckID"] - 1],
            R["bottleneck"], R["parallel"], R["slots"]
        )
    },
    {
        "label": "Estimated resident WIP",
        "value": round(R["residenceWIP"], 2),
        "unit": "units",
        "note": "The estimate includes full dwell time and interstation transfer but excludes queuing; burn-in accounts for about %.2f units, and parallel-adjusted work in process is %.2f units.".format(
            R["agingOccupancy"], R["equivalentWIP"]
        )
    },
    {
        "label": "Equivalent operators per shift",
        "value": round(R["operators"], 2),
        "unit": "operators",
        "note": "Shared positions count proportionally, with manual handoff at line exit; output is about %.2f units per operator-hour and %.2f units/hour for the full line.".format(
            R["perOperatorHour"], R["hourlyOutput"]
        )
    },
    {
        "label": "Assumed OEE",
        "value": round(R["oee"] * 100, 2),
        "unit": "%",
        "note": "Estimated daily output based on the bottleneck and assumed efficiency is %.2f units, with a target shortfall of %.2f units; %s".format(
            R["estimatedOutput"], R["outputGap"],
            "Upgrade mode uses 100% inspection" if R["fullInspection"] else "Standard vision inspection is used"
        )
    }
]
