import cadquery as cq
import math

P = {
    "span": 450.0,
    "d": 28.0,
    "h": 30.0,
    "prop": 240.0,
    "L": 180.0,
    "D": 18.0,
    "t": 1.0,
    "rho": 1.55,
    "w": 132.0,
    "l": 154.0,
    "H": 44.0,
    "packX": 52.0,
    "packZ": 34.0,
    "packY": 104.0,
    "fc": 38.0,
    "gear": 114.0,
    "track": 184.0,
    "cam": 46.0,
    "skid": 6.0,
    "wall": 2.4,
    "cover": 2.8,
    "corner": 5.0,
    "cornerClip": 33.0,
    "edgeChamfer": 0.65,
    "armOverhang": 8.0,
    "socketRadius": 12.2,
    "socketFlange": 13.2,
    "socketLip": 5.0,
    "postRadius": 5.4,
    "postX": 29.0,
    "postY": 67.0,
    "mountHole": 4.5,
    "counterbore": 8.0,
    "counterboreDepth": 2.0,
    "ventLength": 22.0,
    "ventWidth": 4.5,
    "ventPitch": 10.0,
    "ventCount": 7,
    "ventX": 45.0,
    "labelLength": 52.0,
    "labelWidth": 18.0,
    "labelDepth": 0.3,
    "fcThickness": 1.6,
    "fcStand": 1.2,
    "fcHole": 3.2,
    "fcPitch": 30.0,
    "escPosition": 142.0,
    "escLength": 48.0,
    "escWidth": 24.0,
    "escHeight": 13.0,
    "escFinCount": 7,
    "escFinPitch": 3.0,
    "escFinHeight": 2.0,
    "wireRadius": 1.4,
    "saddleLength": 40.0,
    "saddleWidth": 35.0,
    "saddlePlate": 5.0,
    "saddleRadius": 12.0,
    "motorBaseZ": 15.0,
    "motorHole": 3.4,
    "motorBore": 5.8,
    "motorBoreDepth": 2.2,
    "motorBoltX": 5.0,
    "motorBoltY": 10.0,
    "ventMotorCount": 8,
    "shaftRadius": 2.5,
    "hubRadius": 10.5,
    "hubHeight": 8.0,
    "bladeThickness": 1.8,
    "bladePitch": 12.0,
    "bladeEdge": 0.32,
    "propPhase": 23.0,
    "skidLength": 192.0,
    "skidWall": 1.0,
    "legX": 46.0,
    "legY": 39.0,
    "legWidth": 9.0,
    "legBoltPitch": 18.0,
    "legPlate": 5.0,
    "legCollarRadius": 9.0,
    "legCollarLength": 18.0,
    "cameraDepth": 32.0,
    "cameraHeight": 38.0,
    "cameraY": -36.0,
    "cameraDrop": 60.0,
    "cameraWall": 4.0,
    "lensRadius": 14.5,
    "gimbalWidth": 62.0,
    "gimbalPlateWidth": 60.0,
    "gimbalPlateLength": 46.0,
    "gimbalPlateThickness": 4.0,
    "damperHeight": 6.0,
    "damperX": 22.0,
    "damperY": 15.0,
    "massBattery": 380.0,
    "massFrame": 165.0,
    "massFC": 30.0,
    "massHarness": 45.0,
    "massGimbal": 155.0,
    "massGear": 85.0,
    "massMotor": 60.0,
    "massProp": 12.0,
    "massSaddle": 18.0,
    "massESC": 22.0,
    "refFrameCm3": 170.6,
    "refBatteryCm3": 183.35,
    "refFCCm3": 3.14,
    "refESCHarnessCm3": 19.12,
    "refSaddleCm3": 13.0,
    "refMotorCm3": 17.02,
    "refPropCm3": 10.01,
    "refGearCm3": 64.4,
    "refGimbalCm3": 85.1,
    "explode": 0.0
}

# explode=0 为正常装配状态，设为 1 可沿装配方向展开。
# 所有尺寸均为毫米，零件的材料密度单位为克每立方厘米。
DENSITY = P["rho"]
NAME = "四旋翼无人机总装"

R = P["span"] / 2
W = P["w"]
L = P["l"]
H = P["H"]
zt = H / 2
zb = -H / 2
wall = P["wall"]
lidT = P["cover"]
deck = zt - lidT
floorZ = zb + wall
armR = P["D"] / 2
armRi = armR - P["t"]
armEnd = R + P["armOverhang"]
armStart = armEnd - P["L"]
clipC = (W + L) / 2 - P["cornerClip"]
socketFace = clipC / math.sqrt(2)
motorZ = P["motorBaseZ"]
motorTop = motorZ + P["h"]
propR = P["prop"] / 2
e = P["explode"]
angles = (45.0, 135.0, 225.0, 315.0)
camY = P["cameraY"]
camZ = zb - P["cameraDrop"]
groundZ = zb - P["gear"]
skidZ = groundZ + P["skid"]

assert armRi > 0
assert armStart < socketFace < P["escPosition"] < R
assert P["span"] / math.sqrt(2) > P["prop"]
assert P["socketFlange"] < (W - clipC) / math.sqrt(2)
assert P["packZ"] + P["fcStand"] + P["fcThickness"] < deck - floorZ
assert camZ - P["cameraHeight"] / 2 > groundZ

def shape(obj):
    return obj.val() if isinstance(obj, cq.Workplane) else obj

def group(items):
    return cq.Compound.makeCompound([shape(item) for item in items])

def rz(obj, angle):
    return obj.rotate((0, 0, 0), (0, 0, 1), angle)

def rx(obj, angle):
    return obj.rotate((0, 0, 0), (1, 0, 0), angle)

def ry(obj, angle):
    return obj.rotate((0, 0, 0), (0, 1, 0), angle)

def cylinder(radius, length, origin, axis=(0, 0, 1)):
    return cq.Solid.makeCylinder(
        radius, length, cq.Vector(*origin), cq.Vector(*axis)
    )

def block(dx, dy, dz, x, y, z):
    return cq.Solid.makeBox(
        dx, dy, dz,
        cq.Vector(x - dx / 2, y - dy / 2, z - dz / 2)
    )

def rounded_box(dx, dy, dz, x, y, z, radius):
    obj = cq.Workplane("XY").box(dx, dy, dz)
    if radius > 0:
        obj = obj.edges("|Z").fillet(radius)
    return obj.translate((x, y, z))

def soft_chamfer(obj, selector, size):
    for value in (size, size / 2, size / 4):
        try:
            return obj.faces(selector).edges("not %CIRCLE").chamfer(value)
        except Exception:
            continue
    return obj

def end_chamfer(obj, selector, size):
    for value in (size, size / 2, size / 4):
        try:
            return obj.faces(selector).edges().chamfer(value)
        except Exception:
            continue
    return obj

def spin(profile, plane="XZ"):
    return (
        cq.Workplane(plane)
        .polyline(profile)
        .close()
        .revolve(360, (0, 0), (0, 1))
    )

def ring_z(ro, ri, height, bottom, x=0, y=0):
    return (
        cq.Workplane("XY")
        .circle(ro)
        .circle(ri)
        .extrude(height)
        .translate((x, y, bottom))
    )

def orbit(obj, outward=0, upward=0):
    shifted = obj.translate((outward * e, 0, upward * e))
    return group([rz(shifted, a) for a in angles])

def radial_vector(a, distance):
    ar = math.radians(a)
    return (distance * math.cos(ar), distance * math.sin(ar), 0)

def fastener(shank, length, head, headH, hexD, recess, bevel):
    body = spin([
        (0, -length),
        (shank - 0.2, -length),
        (shank, -length + 0.2),
        (shank, 0),
        (head, 0),
        (head, headH - bevel),
        (head - bevel, headH),
        (0, headH)
    ])
    socket = (
        cq.Workplane("XY")
        .polygon(6, hexD)
        .extrude(recess + 0.3)
        .translate((0, 0, headH - recess))
    )
    return body.cut(socket)

def footprint(inset, bottom, height):
    x = W / 2 - inset
    y = L / 2 - inset
    c = clipC - math.sqrt(2) * inset
    points = [
        (x, c - x),
        (c - y, y),
        (y - c, y),
        (-x, c - x),
        (-x, x - c),
        (y - c, -y),
        (c - y, -y),
        (x, x - c)
    ]
    outline = (
        cq.Workplane("XY")
        .polyline(points)
        .close()
        .extrude(height)
        .translate((0, 0, bottom))
    )
    return outline.edges("|Z").fillet(P["corner"] - inset)

# ---- 中央承力机壳：斜角八边形外形、等壁厚内腔及四向碳管插孔
frameOuter = footprint(0, zb, deck - zb)
frameOuter = soft_chamfer(frameOuter, "<Z", P["edgeChamfer"])
frameInner = footprint(wall, floorZ, deck - floorZ + 1.0)
frameShell = frameOuter.cut(frameInner)

postPts = [
    (sx * P["postX"], sy * P["postY"])
    for sx in (-1, 1) for sy in (-1, 1)
]
gearPts = [
    (sx * P["legX"], sy * P["legY"] + j * P["legBoltPitch"] / 2)
    for sx in (-1, 1) for sy in (-1, 1) for j in (-1, 1)
]
damperPts = [
    (sx * P["damperX"], sy * P["damperY"])
    for sx in (-1, 1) for sy in (-1, 1)
]

frameTools = []
for a in angles:
    socketTool = cylinder(
        P["socketRadius"],
        18.0,
        (socketFace - 10.0, 0, 0),
        (1, 0, 0)
    )
    frameTools.append(rz(socketTool, a))

for x, y in gearPts + damperPts:
    frameTools.append(
        cylinder(P["mountHole"] / 2, wall + 2.0, (x, y, zb - 1.0))
    )

frameShell = frameShell.cut(group(frameTools))

# 带外翻挡肩的中空臂套，与机壳斜面贴合。
sr = P["socketRadius"]
sf = P["socketFlange"]
socketEnd = socketFace + P["socketLip"]

socketLocal = spin([
    (armR, armStart),
    (sr - 0.5, armStart),
    (sr, armStart + 0.5),
    (sr, socketFace),
    (sf, socketFace),
    (sf, socketEnd - 0.6),
    (sf - 0.6, socketEnd),
    (armR + 0.4, socketEnd),
    (armR, socketEnd - 0.4)
])
socketLocal = ry(socketLocal, 90)

frameItems = [frameShell]
frameItems.extend([rz(socketLocal, a) for a in angles])

for x, y in postPts:
    frameItems.append(
        ring_z(P["postRadius"], 2.0, deck - floorZ, floorZ, x, y)
    )

for x, y in gearPts:
    frameItems.append(ring_z(4.6, 2.0, 2.6, floorZ, x, y))

frame = group(frameItems)

# ---- 上盖：沉孔紧固、双排通风腰形槽、铭牌凹区和前向识别槽
lid = footprint(0, deck, lidT)
lid = soft_chamfer(lid, ">Z", P["edgeChamfer"])
lid = (
    lid.faces(">Z")
    .workplane()
    .pushPoints(postPts)
    .cboreHole(
        P["mountHole"],
        P["counterbore"],
        P["counterboreDepth"],
        lidT + 0.5
    )
)

lidTools = []
ventN = int(P["ventCount"])
for side in (-1, 1):
    for i in range(ventN):
        y = (i - (ventN - 1) / 2) * P["ventPitch"]
        vent = (
            cq.Workplane("XY")
            .slot2D(P["ventLength"], P["ventWidth"])
            .extrude(lidT + 1.0)
            .translate((side * P["ventX"], y, deck - 0.5))
        )
        lidTools.append(vent)

labelTool = rounded_box(
    P["labelLength"], P["labelWidth"], P["labelDepth"] + 0.5,
    0, 15.0, zt + (0.5 - P["labelDepth"]) / 2, 2.0
)
lidTools.append(labelTool)

for y in (-50.0, -38.0):
    arrowTool = (
        cq.Workplane("XY")
        .polyline([
            (-18.0, 6.0),
            (0, -5.5),
            (18.0, 6.0),
            (18.0, 10.0),
            (0, -1.5),
            (-18.0, 10.0)
        ])
        .close()
        .extrude(1.2)
        .translate((0, y, zt - 0.7))
    )
    lidTools.append(arrowTool)

lid = lid.cut(group(lidTools))
screw4 = fastener(2.0, 8.0, 3.65, 1.8, 3.5, 1.1, 0.3)
lidItems = [lid]
for x, y in postPts:
    lidItems.append(
        screw4.translate((x, y, zt - P["counterboreDepth"]))
    )
coverAssembly = group(lidItems).translate((0, 0, 150.0 * e))

# ---- 电池及其上方飞控组件
batteryZ = floorZ + P["packZ"] / 2
batteryTop = floorZ + P["packZ"]
batteryRaw = rounded_box(
    P["packX"], P["packY"], P["packZ"],
    0, 0, batteryZ, 3.5
)
batteryRaw = soft_chamfer(batteryRaw, ">Z", 0.7)
batteryRaw = soft_chamfer(batteryRaw, "<Z", 0.7)
battery = batteryRaw.translate((0, 0, 50.0 * e))

fcBottom = batteryTop + P["fcStand"]
fcTop = fcBottom + P["fcThickness"]
fcBoard = rounded_box(
    P["fc"], P["fc"], P["fcThickness"],
    0, 0, (fcBottom + fcTop) / 2, 3.2
)
fcPts = [
    (sx * P["fcPitch"] / 2, sy * P["fcPitch"] / 2)
    for sx in (-1, 1) for sy in (-1, 1)
]
fcBoard = (
    fcBoard.faces(">Z")
    .workplane()
    .pushPoints(fcPts)
    .hole(P["fcHole"])
)

fcItems = [fcBoard]
for x, y in fcPts:
    fcItems.append(
        ring_z(2.8, P["fcHole"] / 2, P["fcStand"], batteryTop, x, y)
    )

fcItems.append(
    rounded_box(14.0, 14.0, 1.6, 0, 0, fcTop + 0.8, 1.0)
)
for sx in (-1, 1):
    fcItems.append(
        rounded_box(5.0, 16.0, 1.55, sx * 13.0, 0, fcTop + 0.775, 0.7)
    )

for sy in (-1, 1):
    for j in (-1, 0, 1):
        fcItems.append(
            block(6.0, 4.0, 1.75, j * 8.0, sy * 13.0, fcTop + 0.875)
        )

flightController = group(fcItems).translate((0, 0, 95.0 * e))

# ---- 四根真实中空碳管，沿对角线布置
carbonTemplate = (
    cq.Workplane("YZ")
    .circle(armR)
    .circle(armRi)
    .extrude(P["L"])
    .translate((armStart, 0, 0))
)
carbonArms = orbit(carbonTemplate, 90.0, 0)

# ---- 电调：抱箍式底座、贯穿管孔、散热齿及管内三芯线束
escX = P["escPosition"]
escBottom = 6.0
escTop = escBottom + P["escHeight"]
escBody = rounded_box(
    P["escLength"], P["escWidth"], P["escHeight"],
    0, 0, (escBottom + escTop) / 2, 3.0
)
escBody = soft_chamfer(escBody, ">Z", 0.6)

escBands = group([
    cylinder(11.5, 6.0, (x - 3.0, 0, 0), (1, 0, 0))
    for x in (-17.0, 17.0)
])
escBody = escBody.union(escBands)
escBore = cylinder(
    armR,
    P["escLength"] + 2.0,
    (-P["escLength"] / 2 - 1.0, 0, 0),
    (1, 0, 0)
)
escBody = escBody.cut(escBore)

escItems = [escBody]
finCount = int(P["escFinCount"])
for j in range(finCount):
    fy = (j - (finCount - 1) / 2) * P["escFinPitch"]
    escItems.append(
        block(
            32.0, 1.4, P["escFinHeight"],
            0, fy, escTop + P["escFinHeight"] / 2
        )
    )

escTemplate = group(escItems).translate((escX, 0, 0))
escFour = orbit(escTemplate, 210.0, 0)

wireTemplate = group([
    cylinder(
        P["wireRadius"],
        armEnd - 30.0,
        (30.0, 0, z),
        (1, 0, 0)
    )
    for z in (-3.0, 0.0, 3.0)
])
wireItems = []
for a in angles:
    wireWorld = rz(wireTemplate, a).cut(batteryRaw.val())
    wireItems.append(
        wireWorld.translate(radial_vector(a, 90.0 * e))
    )
escHarness = group([escFour] + wireItems)

# ---- 电机夹座：盲孔碳臂插座、下部夹紧开缝、减重槽和沉孔
plateT = P["saddlePlate"]
plateBottom = motorZ - plateT
boltPts = [
    (sx * P["motorBoltX"], sy * P["motorBoltY"])
    for sx in (-1, 1) for sy in (-1, 1)
]

mountPlate = rounded_box(
    P["saddleLength"], P["saddleWidth"], plateT,
    0, 0, plateBottom + plateT / 2, 4.5
)
mountPlate = soft_chamfer(mountPlate, ">Z", 0.6)
mountPlate = (
    mountPlate.faces("<Z")
    .workplane(centerOption="CenterOfMass")
    .pushPoints([(x + 3.0, y) for x, y in boltPts])
    .cboreHole(
        P["motorHole"],
        P["motorBore"],
        P["motorBoreDepth"],
        plateT + 0.5
    )
)
mountPlate = mountPlate.translate((-3.0, 0, 0))

sleeveEnd = P["armOverhang"] + 3.0
mountSleeve = (
    cq.Workplane("YZ")
    .circle(P["saddleRadius"])
    .extrude(sleeveEnd + 22.0)
    .translate((-22.0, 0, 0))
)
mountSleeve = end_chamfer(mountSleeve, ">X", 0.65)
mount = mountPlate.union(mountSleeve)

mountTools = [
    cylinder(
        armR,
        23.0 + P["armOverhang"],
        (-23.0, 0, 0),
        (1, 0, 0)
    )
]
for y in (-11.0, 11.0):
    mountTools.append(
        cq.Workplane("XY")
        .slot2D(9.0, 4.5)
        .extrude(plateT + 1.0)
        .translate((-15.5, y, plateBottom - 0.5))
    )

mount = mount.cut(group(mountTools))
splitTool = block(
    22.0 + P["armOverhang"],
    2.6, 13.0,
    (P["armOverhang"] - 24.0) / 2,
    0, -6.5
)
mount = mount.cut(splitTool)

screw3Length = plateT - P["motorBoreDepth"] + 3.0
screw3 = fastener(1.5, screw3Length, 2.65, 2.0, 2.6, 1.1, 0.25)
screw3 = rx(screw3, 180)
mountItems = [mount]
for x, y in boltPts:
    mountItems.append(
        screw3.translate((x, y, plateBottom + P["motorBoreDepth"]))
    )
mountTemplate = group(mountItems).translate((R, 0, 0))
motorMounts = orbit(mountTemplate, 250.0, 0)

# ---- 无刷电机：直径28、高30的回转机壳，分段肩台及顶部通风孔
mr = P["d"] / 2
mh = P["h"]
motorProfile = [
    (0, 0),
    (mr - 0.75, 0),
    (mr, 0.75),
    (mr, 4.0),
    (mr - 0.7, 4.5),
    (mr - 1.6, 4.5),
    (mr - 1.6, 5.5),
    (mr - 0.7, 5.5),
    (mr, 6.2),
    (mr, mh - 6.0),
    (mr - 0.5, mh - 5.5),
    (mr - 0.5, mh - 4.8),
    (mr, mh - 4.3),
    (mr, mh - 2.1),
    (mr - 0.85, mh - 1.25),
    (6.6, mh - 1.25),
    (6.6, mh - 0.4),
    (6.2, mh),
    (0, mh)
]
motorBody = spin(motorProfile)
motorTools = []
for x, y in boltPts:
    motorTools.append(cylinder(1.5, 3.5, (x, y, -0.5)))

motorTools.append(
    cylinder(P["shaftRadius"], 4.5, (0, 0, mh - 4.0))
)

motorVent = (
    cq.Workplane("XY")
    .slot2D(5.0, 2.3)
    .extrude(6.5)
    .translate((10.0, 0, mh - 6.0))
)
for i in range(int(P["ventMotorCount"])):
    motorTools.append(
        rz(motorVent, 360.0 * i / P["ventMotorCount"])
    )

motorBody = motorBody.cut(group(motorTools))
motorTemplate = motorBody.translate((R, 0, motorZ))
motors = orbit(motorTemplate, 250.0, 48.0)

# ---- 两叶螺旋桨：变弦长、掠形轮廓、真实倾角及精确旋转包络
bladeScale = propR / 120.0
bladePoints = [
    (6.0, -3.5),
    (18.0, -6.5),
    (34.0, -10.0),
    (56.0, -12.0),
    (80.0, -11.0),
    (101.0, -8.0),
    (114.0, -4.0),
    (120.8, -1.6),
    (120.8, 5.0),
    (113.0, 7.4),
    (90.0, 9.5),
    (62.0, 10.2),
    (38.0, 8.6),
    (18.0, 6.2),
    (6.0, 3.5)
]
bladePoints = [(x * bladeScale, y * bladeScale) for x, y in bladePoints]
bladeBlank = (
    cq.Workplane("XY")
    .polyline(bladePoints)
    .close()
    .extrude(P["bladeThickness"])
    .translate((0, 0, -P["bladeThickness"] / 2))
)
bladeBlank = bladeBlank.edges("|Z").fillet(2.3 * bladeScale)
bladeBlank = soft_chamfer(bladeBlank, ">Z", P["bladeEdge"])
bladeBlank = soft_chamfer(bladeBlank, "<Z", P["bladeEdge"])

tipTrim = (
    cq.Workplane("XY")
    .circle(propR + 12.0)
    .circle(propR)
    .extrude(24.0)
    .translate((0, 0, -12.0))
)

hubR = P["hubRadius"]
hubHalf = P["hubHeight"] / 2
shaftR = P["shaftRadius"]
hub = spin([
    (shaftR, -hubHalf),
    (hubR - 0.6, -hubHalf),
    (hubR, -hubHalf + 0.6),
    (hubR, hubHalf - 0.6),
    (hubR - 0.6, hubHalf),
    (shaftR, hubHalf)
])
hub = rz(hub, 90)

propBolt = fastener(
    shaftR,
    P["hubHeight"] + 4.0,
    5.25,
    4.5,
    4.5,
    1.9,
    1.1
)
propBolt = propBolt.translate((0, 0, hubHalf))

def make_propeller(hand):
    wing = bladeBlank
    if hand < 0:
        wing = rx(wing, 180)
    wing = rx(wing, hand * P["bladePitch"])
    wing = wing.cut(tipTrim)
    pair = group([wing, rz(wing, 180)])
    propBody = hub.union(pair)
    return group([propBody, propBolt])

propCW = make_propeller(1)
propCCW = make_propeller(-1)

propItems = []
for i, a in enumerate(angles):
    hand = 1 if i % 2 == 0 else -1
    propObj = propCW if hand == 1 else propCCW
    propObj = rz(propObj, hand * P["propPhase"])
    dx, dy, dz = radial_vector(a, R + 250.0 * e)
    propItems.append(
        propObj.translate((dx, dy, motorTop + hubHalf + 100.0 * e))
    )
propellers = group(propItems)

# ---- 滑橇起落架：空心橇管、端塞、斜撑、减重槽及带沉孔安装脚
skidR = P["skid"]
skidRi = skidR - P["skidWall"]
trackHalf = P["track"] / 2
skidLen = P["skidLength"]
legTop = zb - P["legPlate"]
legX = P["legX"]
legY = P["legY"]
legW = P["legWidth"]

runner = (
    cq.Workplane("XZ")
    .circle(skidR)
    .circle(skidRi)
    .extrude(skidLen)
    .translate((trackHalf, skidLen / 2, skidZ))
)

skidPlug = spin([
    (0, -3.0),
    (skidRi - 0.3, -3.0),
    (skidRi, -2.7),
    (skidRi, 0),
    (skidR + 0.6, 0),
    (skidR + 0.6, 2.1),
    (skidR - 0.3, 3.0),
    (0, 3.0)
], "XY")

plugFront = rz(skidPlug, 180).translate(
    (trackHalf, -skidLen / 2, skidZ)
)
plugRear = skidPlug.translate(
    (trackHalf, skidLen / 2, skidZ)
)

legPad = rounded_box(
    22.0, 30.0, P["legPlate"],
    legX, 0, zb - P["legPlate"] / 2, 3.0
)
legPad = soft_chamfer(legPad, "<Z", 0.45)
legPad = (
    legPad.faces("<Z")
    .workplane(centerOption="CenterOfMass")
    .pushPoints([
        (0, -P["legBoltPitch"] / 2),
        (0, P["legBoltPitch"] / 2)
    ])
    .cboreHole(
        P["mountHole"],
        P["counterbore"],
        P["counterboreDepth"],
        P["legPlate"] + 0.5
    )
)

legBeam = (
    cq.Workplane("XZ")
    .polyline([
        (legX - 6.0, legTop),
        (legX + 6.0, legTop),
        (trackHalf + 4.0, skidZ),
        (trackHalf - 4.0, skidZ)
    ])
    .close()
    .extrude(legW)
    .translate((0, legW / 2, 0))
)
legBeam = legBeam.edges("|Y").fillet(2.0)

collar = cylinder(
    P["legCollarRadius"],
    P["legCollarLength"],
    (trackHalf, -P["legCollarLength"] / 2, skidZ),
    (0, 1, 0)
)
legBeam = legBeam.union(collar)

legAngle = math.degrees(
    math.atan2(skidZ - legTop, trackHalf - legX)
)
legSlot = (
    cq.Workplane("XZ")
    .slot2D(66.0, 4.0, legAngle)
    .extrude(legW + 2.0)
    .translate((
        (trackHalf + legX) / 2,
        legW / 2 + 1.0,
        (skidZ + legTop) / 2
    ))
)
runnerBore = cylinder(
    skidR,
    P["legCollarLength"] + 2.0,
    (trackHalf, -P["legCollarLength"] / 2 - 1.0, skidZ),
    (0, 1, 0)
)
legBeam = legBeam.cut(group([legSlot, runnerBore]))

legScrew = rx(screw4, 180)
legItems = [legPad, legBeam]
for j in (-1, 1):
    legItems.append(
        legScrew.translate((
            legX,
            j * P["legBoltPitch"] / 2,
            legTop + P["counterboreDepth"]
        ))
    )
legAssembly = group(legItems)

rightGear = group([
    runner,
    plugFront,
    plugRear,
    legAssembly.translate((0, legY, 0)),
    legAssembly.translate((0, -legY, 0))
])
leftGear = rz(rightGear, 180)
landingGear = group([
    rightGear.translate((50.0 * e, 0, -40.0 * e)),
    leftGear.translate((-50.0 * e, 0, -40.0 * e))
])

# ---- 两轴云台：隔振安装平台、横滚电机、俯仰叉架及同轴转动配合
plateTop = zb - P["damperHeight"]
plateFloor = plateTop - P["gimbalPlateThickness"]
gimbalPlate = rounded_box(
    P["gimbalPlateWidth"],
    P["gimbalPlateLength"],
    P["gimbalPlateThickness"],
    0, 0,
    (plateTop + plateFloor) / 2,
    4.0
)
gimbalPlate = soft_chamfer(gimbalPlate, "<Z", 0.45)
isolationSlot = (
    cq.Workplane("XY")
    .slot2D(28.0, 7.0)
    .extrude(P["gimbalPlateThickness"] + 1.0)
    .translate((0, -11.0, plateFloor - 0.5))
)
gimbalPlate = gimbalPlate.cut(isolationSlot)

damper = spin([
    (0, 0),
    (4.8, 0),
    (5.2, 0.4),
    (5.2, 1.5),
    (3.65, 1.5),
    (3.65, P["damperHeight"] - 1.5),
    (5.2, P["damperHeight"] - 1.5),
    (5.2, P["damperHeight"] - 0.4),
    (4.8, P["damperHeight"]),
    (P["mountHole"] / 2, P["damperHeight"]),
    (P["mountHole"] / 2, P["damperHeight"] + wall),
    (0, P["damperHeight"] + wall)
])

gimbalItems = [gimbalPlate]
for x, y in damperPts:
    gimbalItems.append(damper.translate((x, y, plateTop)))

postHeight = plateFloor - camZ
rollPost = rounded_box(
    18.0, 10.0, postHeight,
    0, 45.0, postHeight / 2, 2.5
)

rollMotor = spin([
    (5.5, 35.0),
    (12.4, 35.0),
    (13.0, 35.6),
    (13.0, 54.4),
    (12.4, 55.0),
    (0, 55.0),
    (0, 39.0),
    (5.5, 39.0)
], "XY")
rollSupport = rollPost.union(rollMotor)
rollSlot = (
    cq.Workplane("XZ")
    .slot2D(18.0, 7.0, 90.0)
    .extrude(16.0)
    .translate((0, 53.0, 31.0))
)
rollSupport = rollSupport.cut(rollSlot)

forkWidth = P["gimbalWidth"]
forkInner = P["cam"] + 4.0
fork = rounded_box(forkWidth, 42.0, 18.0, 0, 11.0, 0, 4.0)
forkInnerTool = rounded_box(forkInner, 42.0, 20.0, 0, 5.0, 0, 2.5)
fork = fork.cut(forkInnerTool)
pitchBore = cylinder(
    5.0, forkWidth + 2.0,
    (-forkWidth / 2 - 1.0, 0, 0),
    (1, 0, 0)
)
fork = fork.cut(pitchBore)

rollSpindle = cylinder(5.5, 7.0, (0, 32.0, 0), (0, 1, 0))

pitchMotor = spin([
    (0, 0),
    (10.8, 0),
    (11.5, 0.7),
    (11.5, 3.0),
    (10.8, 3.5),
    (10.8, 4.5),
    (11.5, 5.0),
    (11.5, 9.8),
    (10.3, 11.0),
    (6.0, 11.0),
    (5.5, 10.5),
    (0, 10.5)
])
pitchMotor = ry(pitchMotor, 90).translate((forkWidth / 2, 0, 0))

gimbalLocal = group([rollSupport, fork, rollSpindle, pitchMotor])
gimbalItems.append(gimbalLocal.translate((0, camY, camZ)))
gimbal = group(gimbalItems).translate((0, 0, -48.0 * e))

# ---- 相机：中空圆角机壳、镜头安装孔、俯仰轴孔及多级镜筒
cw = P["cam"]
cd = P["cameraDepth"]
ch = P["cameraHeight"]
ct = P["cameraWall"]
camHalf = cw / 2

cameraShell = (
    cq.Workplane("XY")
    .box(cw, cd, ch)
    .edges("|Y")
    .fillet(5.0)
)
cameraShell = soft_chamfer(cameraShell, "<Y", 0.8)
cameraShell = soft_chamfer(cameraShell, ">Y", 0.45)

cameraVoid = (
    cq.Workplane("XY")
    .box(cw - 2 * ct, cd - 2 * ct, ch - 2 * ct)
    .edges("|Y")
    .fillet(3.0)
)
cameraShell = cameraShell.cut(cameraVoid)

cameraTools = [
    cylinder(
        10.5, ct + 2.0,
        (0, -cd / 2 - 1.0, 0),
        (0, 1, 0)
    ),
    cylinder(
        5.0, cw + 2.0,
        (-camHalf - 1.0, 0, 0),
        (1, 0, 0)
    )
]
for sx in (-1, 1):
    for sz in (-1, 1):
        cameraTools.append(
            cylinder(
                1.5, 2.1,
                (sx * 18.0, -cd / 2 - 0.5, sz * 13.5),
                (0, 1, 0)
            )
        )

cameraShell = cameraShell.cut(group(cameraTools))

frontY = -cd / 2
lr = P["lensRadius"]
lens = spin([
    (0, frontY + ct),
    (10.5, frontY + ct),
    (10.5, frontY),
    (lr, frontY),
    (lr, frontY - 2.4),
    (lr - 0.6, frontY - 3.0),
    (12.0, frontY - 3.0),
    (12.0, frontY - 6.0),
    (13.0, frontY - 6.0),
    (13.0, frontY - 9.0),
    (12.0, frontY - 9.0),
    (12.0, frontY - 10.0),
    (13.0, frontY - 10.0),
    (13.0, frontY - 13.0),
    (12.0, frontY - 13.0),
    (12.0, frontY - 14.0),
    (13.0, frontY - 14.0),
    (13.0, frontY - 18.4),
    (12.4, frontY - 19.0),
    (10.0, frontY - 19.0),
    (9.5, frontY - 18.5),
    (9.5, frontY - 17.0),
    (0, frontY - 17.0)
], "XY")

pinLength = forkWidth / 2 - camHalf + ct
rightPin = cylinder(
    5.0, pinLength,
    (camHalf - ct, 0, 0),
    (1, 0, 0)
)
leftPin = cylinder(
    5.0, pinLength,
    (-camHalf + ct, 0, 0),
    (-1, 0, 0)
)

pitchCap = spin([
    (0, 0),
    (7.0, 0),
    (7.5, 0.5),
    (7.5, 2.0),
    (7.0, 2.5),
    (0, 2.5)
])
pitchCap = ry(pitchCap, -90).translate((-forkWidth / 2, 0, 0))

camera = group([
    cameraShell, lens, rightPin, leftPin, pitchCap
]).translate((
    0,
    camY - 85.0 * e,
    camZ - 48.0 * e
))

# ---- 分件总装；采用复合体保持各独立零件及其配合面
PARTS = {
    "中框及臂套": frame,
    "通风上盖": coverAssembly,
    "碳纤维机臂": carbonArms,
    "动力电池": battery,
    "飞控组件": flightController,
    "电调及线束": escHarness,
    "电机夹座": motorMounts,
    "无刷电机": motors,
    "双叶螺旋桨": propellers,
    "滑橇起落架": landingGear,
    "两轴云台": gimbal,
    "相机及镜头": camera
}

MATERIALS = {
    "中框及臂套": "polymer",
    "通风上盖": "polymerLight",
    "碳纤维机臂": "steelDark",
    "动力电池": "polymer",
    "飞控组件": "pcb",
    "电调及线束": "copperWire",
    "电机夹座": "anodized",
    "无刷电机": "aluminum",
    "双叶螺旋桨": "polymer",
    "滑橇起落架": "steelDark",
    "两轴云台": "anodized",
    "相机及镜头": "polymer"
}

# 碳纤维采用真实材料密度。
# 其余组件包含电芯、绕组、电子元件和紧固件等未逐一展开的内部结构。
# 按标称组件质量及基准简化几何的近似净容积标定等效密度，
# 供服务器对当前实体的实际体积进行质量估算。
frameDensity = P["massFrame"] / P["refFrameCm3"]
gimbalDensity = P["massGimbal"] / P["refGimbalCm3"]

DENSITIES = {
    "中框及臂套": frameDensity,
    "通风上盖": frameDensity,
    "碳纤维机臂": P["rho"],
    "动力电池": P["massBattery"] / P["refBatteryCm3"],
    "飞控组件": P["massFC"] / P["refFCCm3"],
    "电调及线束": (
        P["massESC"] + P["massHarness"] / 4
    ) / P["refESCHarnessCm3"],
    "电机夹座": P["massSaddle"] / P["refSaddleCm3"],
    "无刷电机": P["massMotor"] / P["refMotorCm3"],
    "双叶螺旋桨": P["massProp"] / P["refPropCm3"],
    "滑橇起落架": P["massGear"] / P["refGearCm3"],
    "两轴云台": gimbalDensity,
    "相机及镜头": gimbalDensity
}

result = cq.Compound.makeCompound([shape(obj) for obj in PARTS.values()])

# ---- 工程量按正常装配状态计算，不受爆炸查看位移影响
adjacentSpacing = P["span"] / math.sqrt(2)
tipClearance = adjacentSpacing - P["prop"]
rotorArea = 4 * math.pi * propR ** 2 / 100
cameraClearance = camZ - ch / 2 - groundZ
carbonSection = math.pi * (armR ** 2 - armRi ** 2)

nominalMassG = (
    P["massBattery"]
    + P["massFrame"]
    + P["massFC"]
    + P["massHarness"]
    + P["massGimbal"]
    + P["massGear"]
    + 4 * (
        P["massMotor"]
        + P["massProp"]
        + P["massSaddle"]
        + P["massESC"]
    )
    + 4 * carbonSection * P["L"] * P["rho"] / 1000
)

METRICS = [
    {
        "label": "相邻电机中心距",
        "value": round(adjacentSpacing, 2),
        "unit": "mm",
        "note": "正方形布局，对角轴距除以根号二"
    },
    {
        "label": "相邻桨盘净间距",
        "value": round(tipClearance, 2),
        "unit": "mm",
        "note": "按两相邻螺旋桨的完整旋转包络计算"
    },
    {
        "label": "四桨总扫掠面积",
        "value": round(rotorArea, 2),
        "unit": "cm²",
        "note": "四个互不重叠的圆形桨盘面积之和"
    },
    {
        "label": "相机离地间隙",
        "value": round(cameraClearance, 2),
        "unit": "mm",
        "note": "云台水平姿态下相机下缘至滑橇接地面"
    },
    {
        "label": "碳管承载截面积",
        "value": round(carbonSection, 3),
        "unit": "mm²",
        "note": "单根碳臂的实际环形材料截面"
    }
]
