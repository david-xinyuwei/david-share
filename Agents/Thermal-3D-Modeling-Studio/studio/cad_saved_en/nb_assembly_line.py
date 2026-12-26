import cadquery as cq
import math

P = {
    "mode": 1,
    "snapshotPhase": 0.0,
    "a": 11000,
    "b": 8000,
    "w": 1300,
    "h": 820,
    "d": 1750,
    "stationCount": 14,
    "deskLength": 3300,
    "deskThickness": 140,
    "deskDepth": 1500,
    "deskCenterZ": 800,
    "cabinetLength": 2900,
    "cabinetDepth": 1240,
    "cabinetWall": 22,
    "deskWall": 20,
    "cornerRadius": 6,
    "edgeChamfer": 0.8,
    "mountHole": 9,
    "labelDepth": 0.3,
    "fixtureLength": 1050,
    "fixtureDepth": 730,
    "fixtureHeight": 95,
    "operatorOffset": 1120,
    "operatorPitch": 1400,
    "operatorPadRadius": 240,
    "operatorPadThickness": 12,
    "lampLength": 3400,
    "lampDepth": 110,
    "lampHeight": 100,
    "beltThickness": 18,
    "beltMargin": 95,
    "deckThickness": 28,
    "webHeight": 190,
    "webThickness": 30,
    "crossHeight": 96,
    "crossWidth": 150,
    "legWidth": 128,
    "legDepth": 108,
    "legWall": 8,
    "footLength": 340,
    "footWidth": 230,
    "footHeight": 20,
    "whLength": 4000,
    "whHeight": 2400,
    "whDepth": 3200,
    "whShelfLength": 3800,
    "whShelfDepth": 2900,
    "whShelfThickness": 90,
    "whShelfPitch": 690,
    "whShelfCount": 3,
    "whBinLength": 980,
    "whBinDepth": 2580,
    "whBinHeight": 530,
    "whBinPitch": 1200,
    "whPost": 120,
    "route1X": -2000,
    "route1Z": -800,
    "route1EndX": -8850,
    "route1EndZ": -6600,
    "route2X": -500,
    "route2Z": -1600,
    "route2EndX": -4570,
    "route2EndZ": -6600,
    "route3X": -2000,
    "route3Z": 800,
    "route3EndX": -8850,
    "route3EndZ": 6600,
    "route1Fraction": 0.82,
    "route2Fraction": 0.52,
    "route3Fraction": 0.91,
    "guideWidth": 80,
    "guideThickness": 15,
    "carLength": 1240,
    "carHeight": 360,
    "carDepth": 1550,
    "carRadius": 80,
    "carBaseLength": 1160,
    "carBaseDepth": 1500,
    "carBaseBottom": 40,
    "carBodyBottom": 260,
    "carLoadLength": 970,
    "carLoadDepth": 1230,
    "carLoadHeight": 425,
    "wheelRadius": 105,
    "unitLength": 301,
    "unitHeight": 14.5,
    "unitDepth": 220,
    "trayLength": 345,
    "trayHeight": 24,
    "trayDepth": 255,
    "scale": 3,
    "trayClearance": 4,
    "trayWall": 12,
    "rackPitch": 380,
    "slotsPerRow": 50,
    "slotsPerModule": 10,
    "rackShelfLength": 3250,
    "rackShelfDepth": 1400,
    "rackShelfThickness": 70,
    "rackModuleLength": 550,
    "rackModuleDepth": 1290,
    "rackModuleHeight": 285,
    "rackModulePitch": 630,
    "rackSlotLength": 220,
    "rackSlotWidth": 28,
    "rackSlotPitch": 50,
    "testLength": 310,
    "testDepth": 850,
    "testHeight": 730,
    "testPitch": 355,
    "testWall": 12,
    "robotBaseRadius": 340,
    "robotBaseHeight": 200,
    "robotShoulderZ": 1230,
    "robotElbowY": 360,
    "robotElbowZ": 2030,
    "robotWristY": -760,
    "robotWristZ": 1810,
    "robotPinRadius": 68,
    "robotPinBore": 15,
    "robotToolZ": 1350,
    "cameraPostDistance": 1760,
    "cameraBridgeLength": 2100,
    "cameraBridgeDepth": 800,
    "cameraBridgeHeight": 240,
    "cameraBridgeBottom": 1780,
    "hours": 8,
    "mode1Shifts": 1,
    "mode1Target": 800,
    "mode1Tests": 6,
    "mode1Slots": 240,
    "mode1OEE": 0.85,
    "mode2Shifts": 2,
    "mode2Target": 1800,
    "mode2Tests": 9,
    "mode2Slots": 300,
    "mode2OEE": 0.85,
    "mode3Shifts": 2,
    "mode3Target": 1800,
    "mode3Tests": 9,
    "mode3Slots": 300,
    "mode3OEE": 0.88,
    "jobSeconds": "22 34 26 28 30 32 26 24 180 7200 28 30 24 12",
    "jobCodes": "1 2 3 1 2 2 3 4 5 6 2 1 3 1",
    "operatorWeights": "0 1 2 0.5 0.5 2 2",
    "upgrade04": 22,
    "upgrade06": 24,
    "upgrade12": 20,
    "move": 14,
    "speed": 16,
    "stageSeconds": 5,
    "aluminumDensity": 2.70,
    "steelDensity": 7.90,
    "polymerDensity": 1.40,
    "rubberDensity": 1.18
}

DENSITY = P["steelDensity"]
A = P["a"]
B = P["b"]
W = P["w"]
H = P["h"]
D = P["d"]
N = int(P["stationCount"])
LINE_LENGTH = 4 * A + 2 * B
PITCH = LINE_LENGTH / N
TOP = P["deskCenterZ"] + P["deskThickness"] / 2
DESK_BOTTOM = TOP - P["deskThickness"]
R = P["cornerRadius"]
C = P["edgeChamfer"]
MODE = int(P["mode"])

assert MODE in (1, 2, 3)
assert 0 <= P["snapshotPhase"] < 1
assert W > P["trayDepth"] * P["scale"]

JOB_NAMES = (
    " Bottom Case Loading",
    " Mainboard and Cooling Assembly",
    " Six-Axis Screwdriving",
    " Battery and Speakers",
    " Display and Hinges",
    " Keyboard and Touchpad Closure",
    " Automatic Screwdriving",
    " Visual Inspection",
    " Flashing and Functional Testing",
    " Burn-In Rack",
    " Software and Final Inspection",
    " Labeling and Packaging",
    " Cobot Boxing and Palletizing",
    " Finished Goods Handoff"
)

JOB_SECONDS = [float(v) for v in P["jobSeconds"].split()]
JOB_CODES = [int(v) for v in P["jobCodes"].split()]
OP_WEIGHTS = [float(v) for v in P["operatorWeights"].split()]
UPGRADE = {3: P["upgrade04"], 5: P["upgrade06"], 11: P["upgrade12"]}
MODE_NAMES = ("Single Shift", "Double Shift", "Automation Upgrade")
TYPE_NAMES = ("", "Manual Station", "Manual Station", "Robot", "AOI", "Test Bench", " Burn-In Rack")

assert len(JOB_SECONDS) == N
assert len(JOB_CODES) == N

def calculate_mode(k):
    prefix = "mode" + str(k)
    shifts = int(P[prefix + "Shifts"])
    target = int(P[prefix + "Target"])
    tests = int(P[prefix + "Tests"])
    slots = int(P[prefix + "Slots"])
    oee = P[prefix + "OEE"]
    hours = P["hours"] * shifts
    available = hours * 3600 * oee
    takt = available / target
    effective = []
    codes = []
    operators = 0.0
    for i in range(N):
        seconds = JOB_SECONDS[i]
        code = JOB_CODES[i]
        if k == 3 and i in UPGRADE:
            seconds = UPGRADE[i]
            code = 3
        if i == 8:
            seconds /= tests
        elif i == 9:
            seconds /= slots
        effective.append(seconds)
        codes.append(code)
        operators += OP_WEIGHTS[code]
    slow = max(effective)
    work = sum(effective)
    bottleneck = effective.index(slow)
    wip = int(math.floor(work / takt + 0.5))
    capacity = int(math.floor(available / slow))
    return {
        "mode": k,
        "name": MODE_NAMES[k - 1],
        "hours": hours,
        "target": target,
        "tests": tests,
        "slots": slots,
        "oee": oee,
        "takt": takt,
        "times": effective,
        "codes": codes,
        "work": work,
        "slow": slow,
        "bottleneck": bottleneck,
        "balance": 100 * work / (N * slow),
        "wip": wip,
        "operators": operators,
        "productivity": target / hours / operators,
        "capacity": capacity,
        "cycle": work + N * P["move"],
        "agingDemand": target / hours * JOB_SECONDS[9] / 3600
    }

MODE_STATS = [calculate_mode(k) for k in (1, 2, 3)]
CURRENT = MODE_STATS[MODE - 1]
NAME = "Notebook Final Assembly Line -" + CURRENT["name"]

STAGES = (
    {"name": "Material Loading", "first": 1, "last": 1, "note": "The line-side store supplies bottom cases and mainboards, and bottom cases enter the line."},
    {"name": "Assembly", "first": 2, "last": 7, "note": "Internal modules, displays and keyboards are installed, and screws are tightened."},
    {"name": "Testing and Burn-In", "first": 8, "last": 10, "note": "Units undergo optical inspection, parallel functional testing and two hours of burn-in."},
    {"name": "Packaging and Shipping", "first": 11, "last": 14, "note": "Units undergo final inspection, labeling, packaging and palletizing before handoff to delivery carts."}
)

PARTS = {}
MATERIALS = {}
DENSITIES = {}
STATIONS = []

PRESET_DENSITY = {
    "aluminum": P["aluminumDensity"],
    "aluminumCast": P["aluminumDensity"],
    "anodized": P["aluminumDensity"],
    "steel": P["steelDensity"],
    "steelDark": P["steelDensity"],
    "powderCoat": P["steelDensity"],
    "polymer": P["polymerDensity"],
    "polymerLight": P["polymerDensity"],
    "rubber": P["rubberDensity"]
}

def add_part(name, shape, material):
    PARTS[name] = shape
    MATERIALS[name] = material
    DENSITIES[name] = PRESET_DENSITY[material]

def compound(items):
    return cq.Compound.makeCompound(list(items))

def block(l, w, t, x=0, y=0, z=0):
    return cq.Solid.makeBox(l, w, t, (x - l / 2, y - w / 2, z))

def cylinder(r, t, x=0, y=0, z=0):
    return cq.Solid.makeCylinder(r, t, (x, y, z), (0, 0, 1))

def cylinder_x(r, t, x, y, z):
    return cq.Solid.makeCylinder(r, t, (x, y, z), (1, 0, 0))

def soft_chamfer(wp, selector, size):
    for value in (size, size / 2, size / 4):
        try:
            return wp.faces(selector).edges("not %CIRCLE").chamfer(value)
        except Exception:
            continue
    return wp

def round_plate(l, w, t, z=0, radius=6, chamfer=0):
    q = cq.Workplane("XY").box(l, w, t)
    if radius > 0:
        q = q.edges("|Z").fillet(radius)
    if chamfer > 0:
        q = soft_chamfer(q, ">Z", chamfer)
    return q.val().translate((0, 0, z + t / 2))

def hollow_case(l, w, t, wall, z=0, radius=6):
    outer = round_plate(l, w, t, z, radius, C)
    inner = block(l - 2 * wall, w - 2 * wall, t - wall + 1, 0, 0, z - 1)
    return outer.cut(inner)

def tube_z(l, w, wall, t, z=0):
    return (cq.Workplane("XY")
            .rect(l, w)
            .rect(l - 2 * wall, w - 2 * wall)
            .extrude(t).val().translate((0, 0, z)))

def tube_x(l, w, h, wall, z):
    return (cq.Workplane("YZ")
            .rect(w, h)
            .rect(w - 2 * wall, h - 2 * wall)
            .extrude(l).val()
            .translate((-l / 2, 0, z + h / 2)))

def tube_y(l, w, h, wall, z):
    return (cq.Workplane("XZ")
            .rect(l, h)
            .rect(l - 2 * wall, h - 2 * wall)
            .extrude(w).val()
            .translate((0, w / 2, z + h / 2)))

def slot_xy(length, width, height, angle=0):
    return cq.Workplane("XY").slot2D(length, width, angle).extrude(height).val()

def slot_xz(length, width, depth, angle=0):
    return (cq.Workplane("XZ")
            .slot2D(length, width, angle)
            .extrude(depth).val()
            .translate((0, depth / 2, 0)))

def turn_z(profile):
    return (cq.Workplane("XZ")
            .polyline(profile).close()
            .revolve(360, (0, 0), (0, 1)).val())

def turn_x(profile):
    return (cq.Workplane("XY")
            .polyline(profile).close()
            .revolve(360, (0, 0), (1, 0)).val())

def place(shape, x, y, z=0, angle=0):
    q = shape
    if abs(angle) > 0.000001:
        q = q.rotate((0, 0, 0), (0, 0, 1), angle)
    return q.translate((x, y, z))

def line_pose(s, offset=0):
    s = s % LINE_LENGTH
    t = s - 2 * A
    if t < 0:
        return (s - A, B + offset, 0)
    if t < 2 * B:
        return (A + offset, B - t, -90)
    return (A + 2 * B - t, -B - offset, 180)

def on_line(shape, s, offset=0, z=0):
    x, y, angle = line_pose(s, offset)
    return place(shape, x, y, z, angle)

def u_strip(low, high, z, thickness):
    points = [
        (-A, B + low),
        (A + low, B + low),
        (A + low, -B - low),
        (-A, -B - low),
        (-A, -B - high),
        (A + high, -B - high),
        (A + high, B + high),
        (-A, B + high)
    ]
    q = cq.Workplane("XY").polyline(points).close().extrude(thickness)
    q = q.edges("|Z").fillet(min(R, (high - low) / 4))
    return q.val().translate((0, 0, z))

# The conveyor has a continuous U-shaped load surface, load-bearing webs on both sides, crossbeams and mounting feet with holes.
belt_bottom = H - P["beltThickness"]
deck_bottom = belt_bottom - P["deckThickness"]
web_bottom = deck_bottom - P["webHeight"]
cross_bottom = web_bottom - P["crossHeight"]
leg_bottom = P["footHeight"]
leg_height = cross_bottom - leg_bottom
half_w = W / 2
belt_half = half_w - P["beltMargin"]
web_t = P["webThickness"]

line_parts = [
    u_strip(-half_w, half_w, deck_bottom, P["deckThickness"]),
    u_strip(-half_w, -half_w + web_t, web_bottom, P["webHeight"]),
    u_strip(half_w - web_t, half_w, web_bottom, P["webHeight"]),
    u_strip(-belt_half, belt_half, belt_bottom, P["beltThickness"]),
    u_strip(-half_w, -belt_half, belt_bottom, P["beltThickness"]),
    u_strip(belt_half, half_w, belt_bottom, P["beltThickness"])
]

foot = round_plate(P["footLength"], P["footWidth"], P["footHeight"], 0, R, C)
foot_holes = [
    cylinder(P["mountHole"] / 2, P["footHeight"] + 2, sx * 122, sy * 70, -1)
    for sx in (-1, 1) for sy in (-1, 1)
]
foot = foot.cut(compound(foot_holes))
leg = tube_z(P["legWidth"], P["legDepth"], P["legWall"], leg_height, leg_bottom)
crossbeam = tube_y(P["crossWidth"], W, P["crossHeight"], 8, cross_bottom)
trestle_items = [crossbeam]
for sy in (-1, 1):
    leg_y = sy * (half_w - 170)
    trestle_items.append(foot.translate((0, leg_y, 0)))
    trestle_items.append(leg.translate((0, leg_y, 0)))
trestle = compound(trestle_items)

for sy in (-1, 1):
    for k in range(7):
        x = -A + 500 + k * (2 * A - 1000) / 6
        line_parts.append(place(trestle, x, sy * B))
for k in range(5):
    y = (k - 2) * 2625
    line_parts.append(place(trestle, A, y, 0, -90))

# The bent indicator strip along the front edge of the workbench follows the outer edge of the conveyor.
ld = P["lampDepth"] / 2
lh = P["lampHeight"] / 2
lamp_profile = [
    (-ld, H),
    (0, H),
    (0, H - lh),
    (ld, H - lh),
    (ld, H + lh),
    (-ld, H + lh)
]
lamp = (cq.Workplane("YZ")
        .polyline(lamp_profile).close()
        .extrude(P["lampLength"]).val()
        .translate((-P["lampLength"] / 2, -D + half_w, 0)))

# All stations reuse open thin-walled cabinets, ventilation slots and workbenches with countersunk holes.
cab_l = P["cabinetLength"]
cab_w = P["cabinetDepth"]
cabinet = hollow_case(cab_l, cab_w, DESK_BOTTOM, P["cabinetWall"], 0, R)
cab_vent = slot_xz(490, 34, cab_w + 2)
cab_tools = [
    cab_vent.translate((x, 0, z))
    for x in (-930, 0, 930) for z in (180, 252, 324)
]
for x in (-465, 465):
    cab_tools.append(block(8, 5, 560, x, -cab_w / 2 + 1.5, 80))
cab_tools.append(block(420, P["labelDepth"] + 1, 135,
                       0, -cab_w / 2 + (P["labelDepth"] - 1) / 2, 465))
cabinet = cabinet.cut(compound(cab_tools))

desk_l = P["deskLength"]
desk_w = P["deskDepth"]
desk_t = P["deskThickness"]
desk = round_plate(desk_l, desk_w, desk_t, DESK_BOTTOM, R, C)
desk_tools = [
    block(cab_l - 160, cab_w - 140, desk_t - P["deskWall"] + 1,
          0, 0, DESK_BOTTOM - 1)
]
for sx in (-1, 1):
    for sy in (-1, 1):
        x = sx * (desk_l / 2 - 55)
        y = sy * (desk_w / 2 - 55)
        desk_tools.append(cylinder(P["mountHole"] / 2, desk_t + 2, x, y, DESK_BOTTOM - 1))
service_slot = slot_xy(480, 64, desk_t + 2, 90)
for sx in (-1, 1):
    desk_tools.append(service_slot.translate((sx * 1545, 0, DESK_BOTTOM - 1)))
desk_tools.append(block(460, 75, P["labelDepth"] + 1,
                        0, -desk_w / 2 + 66, TOP - P["labelDepth"]))
desk = desk.cut(compound(desk_tools))
counterbores = [
    cylinder(7.5, 9, sx * (desk_l / 2 - 55), sy * (desk_w / 2 - 55), TOP - 8)
    for sx in (-1, 1) for sy in (-1, 1)
]
desk = desk.cut(compound(counterbores))
station_base = compound([cabinet, desk, lamp])

# The manual assembly fixture has locating holes, elongated clamping slots and a shallow workpiece locating pocket.
fixture = round_plate(P["fixtureLength"], P["fixtureDepth"],
                      P["fixtureHeight"], TOP, R, C)
fixture_top = TOP + P["fixtureHeight"]
fixture_tools = [
    block(850, 540, 13, 0, 0, fixture_top - 12),
    block(865, 560, 54, 0, 0, TOP - 1)
]
for sx in (-1, 1):
    for sy in (-1, 1):
        fixture_tools.append(cylinder(4.5, P["fixtureHeight"] + 2,
                                      sx * 475, sy * 310, TOP - 1))
clamp_slot = slot_xy(300, 32, P["fixtureHeight"] + 2, 90)
for sx in (-1, 1):
    fixture_tools.append(clamp_slot.translate((sx * 475, 0, TOP - 1)))
fixture = fixture.cut(compound(fixture_tools))

operator_pad = (cq.Workplane("XY")
                .circle(P["operatorPadRadius"])
                .extrude(P["operatorPadThickness"])
                .faces(">Z").chamfer(0.8).val())

# The robot arm has a rotating base, forked upper arm, elbow shaft, forearm, wrist shaft and interchangeable end effector.
robot_base_top = TOP + P["robotBaseHeight"]
base_r = P["robotBaseRadius"]
robot_base = (cq.Workplane("XY").circle(base_r)
              .extrude(P["robotBaseHeight"])
              .faces(">Z").chamfer(0.8).val()
              .translate((0, 0, TOP)))
robot_base_tools = []
for k in range(8):
    angle = math.radians(45 * k + 22.5)
    robot_base_tools.append(
        cylinder(P["mountHole"] / 2, P["robotBaseHeight"] + 2,
                 (base_r - 38) * math.cos(angle),
                 (base_r - 38) * math.sin(angle), TOP - 1)
    )
robot_base_tools.append(cylinder(90, P["robotBaseHeight"] + 2, 0, 0, TOP - 1))
base_groove = (cq.Workplane("XY").circle(257).circle(251)
               .extrude(3).val().translate((0, 0, robot_base_top - 2)))
robot_base_tools.append(base_groove)
robot_base = robot_base.cut(compound(robot_base_tools))

shoulder = (0, P["robotShoulderZ"])
elbow = (P["robotElbowY"], P["robotElbowZ"])
wrist = (P["robotWristY"], P["robotWristZ"])
pin_r = P["robotPinRadius"]

def arm_link(p0, p1, radius, x0, thick):
    dy = p1[0] - p0[0]
    dz = p1[1] - p0[1]
    length = math.hypot(dy, dz)
    angle = math.degrees(math.atan2(dz, dy))
    body = (cq.Workplane("YZ")
            .slot2D(length + 2 * radius, 2 * radius, angle)
            .extrude(thick).val()
            .translate((x0, (p0[0] + p1[0]) / 2, (p0[1] + p1[1]) / 2)))
    holes = [
        cylinder_x(pin_r, thick + 2, x0 - 1, p[0], p[1])
        for p in (p0, p1)
    ]
    return body.cut(compound(holes))

def joint_pin(half_length):
    bore = P["robotPinBore"]
    a = half_length
    profile = [
        (-a - 16, bore),
        (-a - 16, 92),
        (-a - 15.2, 92.8),
        (-a, 92.8),
        (-a, pin_r),
        (a, pin_r),
        (a, 92.8),
        (a + 15.2, 92.8),
        (a + 16, 92),
        (a + 16, bore)
    ]
    return turn_x(profile)

shoulder_block = round_plate(150, 250, 270, robot_base_top, R, C)
shoulder_block = shoulder_block.cut(cylinder_x(pin_r, 152, -76, shoulder[0], shoulder[1]))
lower_arm = arm_link(shoulder, elbow, 155, 75, 85)
upper_arm = arm_link(elbow, wrist, 125, -75, 150)
large_pin = joint_pin(160)
small_pin = joint_pin(111)

wrist_cheek = block(36, 198, 280, 93, wrist[0], 1625)
wrist_cheek = wrist_cheek.cut(cylinder_x(pin_r, 38, 74, wrist[0], wrist[1]))
wrist_bridge = round_plate(222, 198, 45, 1580, R, C).translate((0, wrist[0], 0))
wrist_bridge = wrist_bridge.cut(cylinder(37, 47, 0, wrist[0], 1579))

robot_structure = compound([
    robot_base,
    shoulder_block,
    lower_arm,
    lower_arm.translate((-235, 0, 0)),
    upper_arm,
    large_pin.translate((0, shoulder[0], shoulder[1])),
    large_pin.translate((0, elbow[0], elbow[1])),
    wrist_cheek,
    wrist_cheek.translate((-186, 0, 0)),
    wrist_bridge,
    small_pin.translate((0, wrist[0], wrist[1]))
])

driver_profile = [
    (12, 0), (24.2, 0), (25, 0.8), (25, 48),
    (45, 48), (45, 85), (71, 85), (71, 190),
    (77.5, 190), (77.5, 229.2), (76.7, 230),
    (37, 230), (37, 234), (12, 234)
]
driver = turn_z(driver_profile).translate((0, wrist[0], P["robotToolZ"]))
screw_robot = compound([robot_structure, driver])

gripper_adapter = turn_z([
    (15, 0), (69, 0), (70, 1), (70, 84),
    (77, 84), (77, 129.2), (76.2, 130),
    (37, 130), (37, 134), (15, 134)
]).translate((0, wrist[0], 1450))
gripper_plate = round_plate(480, 210, 45, 1405, R, C).translate((0, wrist[0], 0))
gripper_holes = [
    cylinder(9, 47, sx * 174, wrist[0], 1404)
    for sx in (-1, 1)
]
gripper_plate = gripper_plate.cut(compound(gripper_holes))
gripper_items = [robot_structure, gripper_adapter, gripper_plate]
for sx in (-1, 1):
    gripper_items.append(block(45, 145, 108, sx * 196, wrist[0], 1297))
handling_robot = compound(gripper_items)

# The vision inspection gantry has hollow columns, a crossbeam, a camera housing and a coaxial lens barrel.
cam_bottom = P["cameraBridgeBottom"]
cam_post = tube_z(150, 600, 14, cam_bottom - TOP, TOP)
cam_bridge = tube_x(P["cameraBridgeLength"], P["cameraBridgeDepth"],
                    P["cameraBridgeHeight"], 18, cam_bottom)
cam_housing = round_plate(750, 400, 380, 1400, R, C)
cam_housing = cam_housing.cut(block(710, 360, 365, 0, 0, 1416))
cam_housing_tools = [
    cylinder(85, 19, 0, 0, 1399),
    slot_xz(190, 28, 402).translate((-230, 0, 1610)),
    slot_xz(190, 28, 402).translate((230, 0, 1610))
]
cam_housing = cam_housing.cut(compound(cam_housing_tools))
cam_lens = turn_z([
    (58, 0), (98, 0), (99, 1), (99, 35),
    (118, 35), (118, 65), (105, 65), (105, 139.2),
    (104.2, 140), (85, 140), (85, 144), (58, 144)
]).translate((0, 0, 1260))
camera_assembly = compound([
    cam_post.translate((-P["cameraPostDistance"] / 2, 0, 0)),
    cam_post.translate((P["cameraPostDistance"] / 2, 0, 0)),
    cam_bridge, cam_housing, cam_lens
])

# Each parallel test bench is modeled separately with ventilation openings, a loading port and a recessed display area.
test_z = TOP + 5
test_l = P["testLength"]
test_w = P["testDepth"]
test_h = P["testHeight"]
test_case = hollow_case(test_l, test_w, test_h, P["testWall"], test_z, R)
test_vent = slot_xz(215, 22, test_w + 2)
test_tools = [test_vent.translate((0, 0, test_z + q)) for q in (110, 160, 210)]
test_tools.append(slot_xz(240, 65, test_w + 2).translate((0, 0, test_z + 365)))
test_tools.append(block(215, 5, 150, 0, -test_w / 2 + 1.5, test_z + 495))
test_case = test_case.cut(compound(test_tools))
test_foot = block(test_l - 18, test_w - 18, 5, 0, 0, TOP)
test_module = compound([test_case, test_foot])

# Each burn-in rack module has ten fully open through-slots. The final tier matches the actual number of positions.
rack_l = P["rackShelfLength"]
rack_w = P["rackShelfDepth"]
rack_t = P["rackShelfThickness"]
rack_top0 = 935
rack_pitch = P["rackPitch"]
rack_h = P["rackModuleHeight"]
rack_mod_l = P["rackModuleLength"]
rack_mod_w = P["rackModuleDepth"]
slots_per_module = int(P["slotsPerModule"])
rack_module = hollow_case(rack_mod_l, rack_mod_w, rack_h, 12, 0, R)
rack_slot = slot_xz(P["rackSlotLength"], P["rackSlotWidth"],
                    rack_mod_w + 2, 90)
rack_slot_tools = [
    rack_slot.translate(((i - (slots_per_module - 1) / 2) * P["rackSlotPitch"], 0, rack_h / 2))
    for i in range(slots_per_module)
]
rack_module = rack_module.cut(compound(rack_slot_tools))
rack_module = compound([
    rack_module.translate((0, 0, 2.5)),
    block(rack_mod_l, rack_mod_w, 2.5)
])
rack_shelf = hollow_case(rack_l, rack_w, rack_t, 18, 0, R)
rack_first_shelf = hollow_case(rack_l, rack_w, rack_top0 - TOP, 18, 0, R)
rack_post = tube_z(46, 44, 5, rack_pitch - rack_t)
rack_rows = int(math.ceil(CURRENT["slots"] / P["slotsPerRow"]))
rack_items = []
rack_remaining = CURRENT["slots"]
assert CURRENT["slots"] % slots_per_module == 0

for row in range(rack_rows):
    shelf_top = rack_top0 + row * rack_pitch
    if row == 0:
        rack_items.append(rack_first_shelf.translate((0, 0, TOP)))
    else:
        rack_items.append(rack_shelf.translate((0, 0, shelf_top - rack_t)))
    row_slots = min(int(P["slotsPerRow"]), rack_remaining)
    module_count = row_slots // slots_per_module
    for col in range(module_count):
        x = (col - 2) * P["rackModulePitch"]
        rack_items.append(rack_module.translate((x, 0, shelf_top)))
    rack_remaining -= row_slots
    if row < rack_rows - 1:
        for sx in (-1, 1):
            for sy in (-1, 1):
                rack_items.append(rack_post.translate((sx * 1575, sy * 675, shelf_top)))
aging_rack = compound(rack_items)

# The station layout follows the original scene coordinate mapping: (x,y,z) is converted to (x,-z,y).
for i in range(N):
    s = (i + 0.5) * PITCH
    x, y, angle = line_pose(s, D)
    code = CURRENT["codes"][i]
    items = [station_base]
    material = "powderCoat"
    if code in (1, 2):
        items.append(fixture)
        for j in range(code):
            px = (2 * j - code + 1) * P["operatorPitch"] / 2
            items.append(operator_pad.translate((px, P["operatorOffset"], 0)))
    elif code == 3:
        items.append(handling_robot if i in (3, 5, 11, 12) else screw_robot)
        material = "anodized"
    elif code == 4:
        items.append(camera_assembly)
        material = "aluminum"
    elif code == 6:
        items.append(aging_rack)
        material = "steelDark"

    part_name = f"{i + 1:02d}" + JOB_NAMES[i]
    local_station = compound(items)
    add_part(part_name, place(local_station, x, y, 0, angle), material)

    stage_id = 0 if i == 0 else 1 if i < 7 else 2 if i < 10 else 3
    category = TYPE_NAMES[code]
    if i == 13:
        category = "Manual Station and Cart Handoff"
    if i == 7 and MODE == 3:
        category = "100% AOI"
    STATIONS.append({
        "number": i + 1,
        "name": JOB_NAMES[i],
        "category": category,
        "stage": STAGES[stage_id]["name"],
        "x": round(x, 3),
        "y": round(y, 3),
        "rotation": angle,
        "effectiveSeconds": round(CURRENT["times"][i], 3),
        "operators": OP_WEIGHTS[code],
        "bottleneck": i == CURRENT["bottleneck"]
    })

    if i == 8:
        for j in range(CURRENT["tests"]):
            dx = (j - (CURRENT["tests"] - 1) / 2) * P["testPitch"]
            machine = test_module.translate((dx, 0, 0))
            add_part(f"09 Test Machine {j + 1:02d}",
                     place(machine, x, y, 0, angle),
                     "anodized" if j % 2 == 0 else "steelDark")

# The open line-side store has a fully hollow frame, shelves and removable material bins.
wh_l = P["whLength"]
wh_w = P["whDepth"]
wh_h = P["whHeight"]
wh_post_w = P["whPost"]
wh_post = tube_z(wh_post_w, wh_post_w, 8, wh_h)
wh_items = []
for sx in (-1, 1):
    for sy in (-1, 1):
        wh_items.append(wh_post.translate((
            sx * (wh_l - wh_post_w) / 2,
            sy * (wh_w - wh_post_w) / 2, 0
        )))

wh_shelf = hollow_case(P["whShelfLength"], P["whShelfDepth"],
                       P["whShelfThickness"], 20, 0, R)
bin_l = P["whBinLength"]
bin_w = P["whBinDepth"]
bin_h = P["whBinHeight"]
wh_bin = round_plate(bin_l, bin_w, bin_h, 0, R, C)
wh_bin = wh_bin.cut(block(bin_l - 36, bin_w - 36, bin_h - 17, 0, 0, 18))
wh_grip = slot_xz(340, 65, bin_w + 2).translate((0, 0, bin_h - 100))
wh_bin = wh_bin.cut(wh_grip)

wh_long_beam = tube_x(wh_l - 2 * wh_post_w, 80, 90, 8, 0)
wh_side_beam = tube_y(80, wh_w - 2 * wh_post_w, 90, 8, 0)
for k in range(int(P["whShelfCount"])):
    z = 75 + k * P["whShelfPitch"]
    wh_items.append(wh_shelf.translate((0, 0, z)))
    for sy in (-1, 1):
        wh_items.append(wh_long_beam.translate((0, sy * 1490, z)))
        wh_items.append(wh_side_beam.translate((sy * 1940, 0, z)))
    for j in (-1, 0, 1):
        wh_items.append(wh_bin.translate((
            j * P["whBinPitch"], 0, z + P["whShelfThickness"]
        )))
for sy in (-1, 1):
    wh_items.append(wh_long_beam.translate((0, sy * 1540, wh_h - 90)))
    wh_items.append(wh_side_beam.translate((sy * 1940, 0, wh_h - 90)))
add_part("Line-Side Store", compound(wh_items), "powderCoat")

# The delivery cart has a rounded body, wheel wells, swivel wheels and a hollow material bin.
car_l = P["carLength"]
car_w = P["carDepth"]
car_h = P["carHeight"]
car_z = P["carBodyBottom"]
chassis_l = P["carBaseLength"]
chassis_w = P["carBaseDepth"]
chassis_z = P["carBaseBottom"]
chassis_h = car_z - chassis_z
chassis = round_plate(chassis_l, chassis_w, chassis_h, chassis_z, 6, C)
chassis_tools = [
    block(840, chassis_w - 90, chassis_h - 21, 0, 0, chassis_z - 1)
]
for sx in (-1, 1):
    for sy in (-1, 1):
        chassis_tools.append(block(121, 270, 187, sx * 520.5, sy * 450, chassis_z - 1))
chassis = chassis.cut(compound(chassis_tools))

car_body = round_plate(car_l, car_w, car_h, car_z, P["carRadius"], C)
inner_car = round_plate(car_l - 100, car_w - 100, car_h - 39,
                       car_z - 1, P["carRadius"] - 50, 0)
car_body = car_body.cut(inner_car)
car_sensor_tools = [
    slot_xz(580, 48, car_w + 2).translate((0, 0, car_z + 145)),
    slot_xz(300, 26, car_w + 2).translate((0, 0, car_z + 235))
]
car_body = car_body.cut(compound(car_sensor_tools))

wr = P["wheelRadius"]
wheel = turn_x([
    (0, 0), (0, 65), (12, 65), (12, wr - 7),
    (19, wr), (105, wr), (112, wr - 7), (112, 60),
    (123.2, 60), (124, 59.2), (124, 0)
])
wheel_left = wheel.rotate((0, 0, 0), (0, 0, 1), 180)
car_items = [chassis, car_body]
for sy in (-1, 1):
    car_items.append(wheel.translate((460, sy * 450, wr)))
    car_items.append(wheel_left.translate((-460, sy * 450, wr)))

load_l = P["carLoadLength"]
load_w = P["carLoadDepth"]
load_h = P["carLoadHeight"]
load_z = car_z + car_h
load_box = round_plate(load_l, load_w, load_h, load_z, R, C)
load_box = load_box.cut(block(load_l - 36, load_w - 36, load_h - 17, 0, 0, load_z + 18))
load_handle = slot_xz(290, 62, load_w + 2).translate((0, 0, load_z + load_h - 95))
load_box = load_box.cut(load_handle)
car_items.append(load_box)
car_template = compound(car_items)

AGV_ROUTES = []
for k in (1, 2, 3):
    key = "route" + str(k)
    x = P[key + "X"]
    source_z = P[key + "Z"]
    u = P[key + "EndX"]
    v = P[key + "EndZ"]
    fraction = P[key + "Fraction"]
    dx = u - x
    dz = v - source_z
    path_length = math.hypot(dx, dz)
    angle = math.degrees(math.atan2(dx, dz))
    cx = x + fraction * dx
    cy = -(source_z + fraction * dz)
    guide = block(P["guideWidth"], path_length, P["guideThickness"], 0, 0, 2.5)
    line_parts.append(place(guide, (x + u) / 2, -(source_z + v) / 2, 0, angle))
    add_part("Delivery Cart " + str(k), place(car_template, cx, cy, 0, angle), "anodized")
    AGV_ROUTES.append({
        "number": k,
        "category": "AGV",
        "start": (x, -source_z),
        "end": (u, -v),
        "length": round(path_length, 3),
        "position": (round(cx, 3), round(cy, 3)),
        "rotation": round(angle, 3)
    })

add_part("U-Shaped Conveyor Line", compound(line_parts), "steelDark")

# The carrier pallet retains the illustrative 3x scale for visualization and has through-slots for handholds, an underside cavity and slide shoes.
scale = P["scale"]
tray_l = P["trayLength"] * scale
tray_w = P["trayDepth"] * scale
tray_h = P["trayHeight"] * scale
tray_gap = P["trayClearance"]
tray = round_plate(tray_l, tray_w, tray_h, 0, R, C)
tray_tools = [
    block(tray_l - 150, tray_w - 100, tray_h - P["trayWall"] + 1, 0, 0, -1)
]
tray_grip = slot_xy(240, 30, tray_h + 2, 90)
for sx in (-1, 1):
    tray_tools.append(tray_grip.translate((sx * (tray_l / 2 - 34), 0, -1)))
tray = tray.cut(compound(tray_tools))
tray_skids = [
    block(tray_l - 150, 32, tray_gap, 0, sy * (tray_w / 2 - 22), -tray_gap)
    for sy in (-1, 1)
]
tray_template = compound([tray] + tray_skids)

# The closed workpiece has thin-walled upper and lower shells, a front opening notch and a recessed nameplate area on top.
unit_l = P["unitLength"] * scale
unit_w = P["unitDepth"] * scale
unit_h = P["unitHeight"] * scale
lower_h = unit_h * 0.68
upper_h = unit_h - lower_h
unit_lower = round_plate(unit_l, unit_w, lower_h, 0, R, C)
unit_lower = unit_lower.cut(block(unit_l - 18, unit_w - 18, lower_h - 4, 0, 0, 5))
unit_notch = block(145, 12, 6, 0, -unit_w / 2 + 5, lower_h - 5)
unit_lower = unit_lower.cut(unit_notch)
unit_upper = round_plate(unit_l, unit_w, upper_h, lower_h, R, C)
unit_upper_tools = [
    block(unit_l - 18, unit_w - 18, upper_h - 3, 0, 0, lower_h - 1),
    block(116, 60, P["labelDepth"] + 1, 0, 0, unit_h - P["labelDepth"])
]
unit_upper = unit_upper.cut(compound(unit_upper_tools))
unit_template = compound([unit_lower, unit_upper])

def snapshot_distance(index):
    flow_time = CURRENT["cycle"]
    count = CURRENT["wip"]
    t = ((P["snapshotPhase"] + index / count) % 1.0) * flow_time
    i = 0
    while i < N - 1 and t >= CURRENT["times"][i] + P["move"]:
        t -= CURRENT["times"][i] + P["move"]
        i += 1
    travel = max(t - CURRENT["times"][i], 0) / P["move"]
    return ((i + 0.5 + travel) * PITCH) % LINE_LENGTH

tray_instances = []
unit_instances = []
WORKPIECE_POSITIONS = []
for k in range(CURRENT["wip"]):
    s = snapshot_distance(k)
    tray_instances.append(on_line(tray_template, s, 0, H + tray_gap))
    unit_instances.append(on_line(unit_template, s, 0, H + tray_gap + tray_h))
    xx, yy, aa = line_pose(s)
    WORKPIECE_POSITIONS.append({
        "number": k + 1,
        "distance": round(s, 3),
        "x": round(xx, 3),
        "y": round(yy, 3),
        "rotation": aa
    })

add_part("Carrier Pallet", compound(tray_instances), "anodized")
add_part("Notebook in Process", compound(unit_instances), "aluminum")

result = cq.Compound.makeCompound(list(PARTS.values()))

METRICS = []
for data in MODE_STATS:
    note = (
        f"{data['target']} units/{data['hours']} hour;"
        f"Testing {data['tests']} machines, burn-in {data['slots']} positions;"
        f"Line Balance Efficiency {data['balance']:.2f}%; "
        f"Equivalent WIP {data['wip']} units;"
        f"{data['operators']:g} operators/shift;"
        f"Target Labor Productivity {data['productivity']:.2f} units/person-hour;"
        f"Assumed OEE {data['oee'] * 100:.0f}%; "
        f"Estimated Capacity {data['capacity']} units"
    )
    METRICS.append({
        "label": data["name"] + "Effective Takt Time",
        "value": round(data["takt"], 2),
        "unit": "s/unit",
        "note": note
    })

METRICS.append({
    "label": "Common Bottleneck Process Time",
    "value": round(CURRENT["slow"], 2),
    "unit": "s/unit",
    "note": "02 Mainboard and Cooling Assembly. The effective target takt time is shorter than the bottleneck process time in all three modes, so none can meet the output target under the current assumptions."
})
METRICS.append({
    "label": "Conveyor Centerline Length",
    "value": round(LINE_LENGTH / 1000, 2),
    "unit": "m",
    "note": (
        f"14 stations, center spacing {PITCH / 1000:.3f} m;"
        f"Current {CURRENT['name']} configuration, burn-in {CURRENT['slots']} positions."
        "WIP is estimated using process times adjusted for parallel operation and does not represent actual burn-in occupancy."
    )
})
