import cadquery as cq
import math

P = {
    "length": 120.0, "width": 66.0, "height": 40.0,
    "stations": "0,0,-60;14,12,-58;24,22,-52;30,29,-43;32,34,-31;33,36,-16;32,34,0;30,30,15;30,24,30;29,18,44;25,12,54;15,6,59;0,0,60",
    "b": 4.0, "f": 0.8, "t": 1.4, "a": 1.12, "p": 0.8, "k": 1.04,
    "rho": 1.40, "fr": 1.85, "aa": 23.0, "other": 14.0,
    "frontRadius": 32.0, "rearRadius": 37.0, "shoulderRadius": 30.0,
    "blankDepth": 52.0, "panelGap": 0.10, "baseGap": 0.06,
    "buttonGap": 0.54, "hingeGap": 0.72,
    "sideFrontStation": 21.0, "sideRearStation": 31.0,
    "sideFrontSlope": 0.40, "sideRearSlope": 0.54,
    "sideTransition": 18.0,
    "linerThickness": 0.95, "linerWidth": 12.2,
    "pcbWidth": 42.0, "pcbThickness": 1.6, "pcbLength": 58.0,
    "pcbY": -15.0, "pcbZ": 6.2, "pcbCorner": 2.2,
    "mountX": 18.0, "mountY": 25.0,
    "mountHole": 2.2, "counterbore": 3.6, "counterDepth": 0.42,
    "bossRadius": 2.25, "bossBore": 1.0,
    "screwRadius": 1.0, "screwHeadRadius": 1.65, "screwHeadHeight": 0.9,
    "wheelRadius": 9.5, "wheelWidth": 8.0,
    "wheelZ": 22.0, "wheelY": -29.0,
    "wheelHubInset": 1.3, "wheelHubExtra": 0.35,
    "wheelAxleRadius": 1.5, "wheelAxleLength": 20.0,
    "wheelTeeth": 36, "toothRise": 0.29, "toothPitchWidth": 0.83,
    "toothEndInset": 0.35, "slot": 12.0,
    "wheelSlotWidth": 11.5, "wheelSlotExtra": 1.6,
    "linerSlotWidth": 9.8, "linerSlotExtra": 0.4,
    "key1X": 30.4, "key1Y": 3.0, "key2X": 28.6, "key2Y": -13.0,
    "key1Lift": 0.08, "key2Lift": 0.55,
    "keyZ": 16.5, "keyWidth": 3.2, "keyHeight": 5.0,
    "keyLength": 14.0, "keyRadius": 1.15,
    "keyPitch": -0.22, "keyYaw": -0.10, "keyClearance": 0.24,
    "sideSwitchX": 23.0, "sideSwitchWidth": 7.0,
    "swWidth": 6.0, "swHeight": 8.0, "swLength": 13.0, "swRadius": 0.8,
    "swX": 15.0, "swY": -31.0, "swPlungerHeight": 4.2,
    "batteryRadius": 7.2, "batteryLength": 50.0,
    "batteryX": 0.0, "batteryY": 30.0, "batteryZ": 9.5,
    "batteryTerminal": 0.65, "batteryTipRadius": 2.2,
    "batteryRailLength": 39.0, "batteryRailSpread": 7.9,
    "batteryRailWidth": 2.0, "batteryRailHeight": 4.0,
    "contactThickness": 0.65, "contactHeight": 13.6, "contactWidth": 8.0,
    "padRadius": 5.6, "padX": 16.0, "padY": 41.0, "padScale": 1.65,
    "lens": 5.0, "lensHousing": 4.9, "lensRing": 3.2,
    "labelWidth": 21.0, "labelLength": 9.0, "labelY": 18.0,
    "labelDepth": 0.3, "powerX": 13.0, "powerY": -7.0,
    "steelDensity": 7.90, "wheelDensity": 1.18,
    "electronicsDensity": 1.65, "footDensity": 2.20
}

DENSITY = P["rho"]
NAME = "人体工学无线鼠标"

L = P["length"]
W = P["width"]
H = P["height"]
b = P["b"]
f = P["f"]
t = P["t"]
floor_z = f + t
stations = [tuple(float(q) for q in v.split(",")) for v in P["stations"].split(";")]

def shape_of(obj):
    if isinstance(obj, cq.Workplane):
        return obj.val()
    return obj

def group(items):
    return cq.Compound.makeCompound([shape_of(obj) for obj in items])

def brick(x0, x1, y0, y1, z0, z1):
    return cq.Solid.makeBox(
        x1 - x0, y1 - y0, z1 - z0, cq.Vector(x0, y0, z0)
    )

def soft_round(selection, radius):
    try:
        return selection.fillet(radius)
    except Exception:
        return selection.fillet(radius * 0.75)

def soft_chamfer(selection, size):
    try:
        return selection.chamfer(size)
    except Exception:
        return selection.chamfer(size * 0.45)

def block(dx, dy, dz, x, y, z0, radius=0):
    obj = cq.Workplane("XY").box(dx, dy, dz)
    if radius > 0:
        obj = soft_round(obj.edges("|Z"), radius)
    return obj.translate((x, y, z0 + dz / 2))

def zcyl(radius, height, x, y, z0):
    return cq.Solid.makeCylinder(
        radius, height, cq.Vector(x, y, z0), cq.Vector(0, 0, 1)
    )

def xcyl(radius, length, x0, y, z):
    return cq.Solid.makeCylinder(
        radius, length, cq.Vector(x0, y, z), cq.Vector(1, 0, 0)
    )

def turned_z(points):
    return (cq.Workplane("XZ").polyline(points).close()
            .revolve(360, (0, 0), (0, 1)))

def turned_x(points):
    return (cq.Workplane("XY").polyline(points).close()
            .revolve(360, (0, 0), (1, 0)))

# 纵向轮廓由前缘圆弧、倾斜切线、掌峰圆弧和后缘圆弧构成。
# 横向以连续滚圆拟合原超椭圆截面，内外曲面分别按法向偏置构造。
m = (stations[8][1] - stations[9][1]) / (stations[9][2] - stations[8][2])
q = b + stations[8][1] + m * stations[8][2]
norm = math.sqrt(1 + m * m)
front_end = -L / 2
back_end = L / 2
peak_y = -stations[5][2]
crest_vertex = (H - q) / m
crest_radius = (peak_y - crest_vertex) * (norm + 1) / m
rf = P["frontRadius"]
rb = P["rearRadius"]
rs = P["shoulderRadius"]
front_d = f - q - m * front_end + rf * norm
front_u = (m * front_d + math.sqrt((rf * norm) ** 2 - front_d ** 2)) / (norm ** 2)
front_wall = front_end + front_u - rf
back_wall = back_end
deep_z = -P["blankDepth"]

def envelope(offset):
    half_w = W / 2 - offset
    fy = front_wall + offset
    by = back_wall - offset
    top = H - offset
    intercept = q - offset * norm
    knee = (top - intercept) / m
    path = [
        (fy, deep_z),
        (fy, m * fy + intercept),
        (knee, top),
        (by, top),
        (by, deep_z)
    ]
    obj = (cq.Workplane("YZ").polyline(path).close().extrude(2 * half_w)
           .translate((-half_w, 0, 0)))
    obj = obj.edges("|X").edges(">Z").edges("<Y").fillet(crest_radius - offset)
    obj = obj.edges("|X").edges("<Y").edges(">Z").fillet(rf - offset)
    obj = obj.edges("|X").edges(">Y").edges(">Z").fillet(rb - offset)
    side_edges = obj.edges("|Z").edges("<Y")
    try:
        return side_edges.fillet(rs - offset)
    except Exception:
        return obj.edges("|Z").edges(">Y").fillet(rs - offset - 0.5)

outer = envelope(0.0)
inner = envelope(t)

# 内腔止于底板上表面，底板与侧壁保留真实厚度。
inner_cavity = inner.cut(brick(-80, 80, -90, 90, deep_z - 5, floor_z))
hollow_body = outer.cut(inner_cavity)
tray = hollow_body.cut(group([
    brick(-80, 80, -90, 90, deep_z - 5, f),
    brick(-80, 80, -90, 90, b, H + 15)
]))
skin = hollow_body.cut(
    brick(-80, 80, -90, 90, deep_z - 5, b + P["baseGap"])
)

# 底部光学通孔、铭牌嵌槽与电源拨键安装凹位。
optical_tool = zcyl(P["lens"], b + 2, 0, 0, -1)
label_tool = block(
    P["labelWidth"], P["labelLength"], f + P["labelDepth"] + 1,
    0, P["labelY"], -1, 1.0
)
power_tool = block(
    6.4, 9.4, f + 1.45, P["powerX"], P["powerY"], -1, 1.2
)
tray = tray.cut(group([optical_tool, label_tool, power_tool]))

pcb_bottom = P["pcbZ"] - P["pcbThickness"] / 2
pcb_top = P["pcbZ"] + P["pcbThickness"] / 2
mount_local = [
    (sx * P["mountX"], sy * P["mountY"])
    for sx in (-1, 1) for sy in (-1, 1)
]
mount_pts = [(x, y + P["pcbY"]) for x, y in mount_local]

boss_proto = (cq.Workplane("XY")
              .circle(P["bossRadius"]).circle(P["bossBore"])
              .extrude(pcb_bottom - floor_z))
bosses = [boss_proto.translate((x, y, floor_z)) for x, y in mount_pts]

rails = [
    block(
        P["batteryRailLength"], P["batteryRailWidth"], P["batteryRailHeight"],
        P["batteryX"], P["batteryY"] + s * P["batteryRailSpread"],
        floor_z, 0.55
    ) for s in (-1, 1)
]
tray = tray.union(group(bosses + rails))

# 侧部拼缝在前后端随外壳高度下降。
seam_z = b + (H - b) * math.cos(P["a"]) ** P["p"]
seam_f = P["sideFrontStation"]
seam_b = P["sideRearStation"]
seam_span = L / 2 + 15
seam_profile = [
    (-seam_span, -12),
    (-seam_span, seam_z - (seam_span - seam_f) * P["sideFrontSlope"]),
    (-seam_f, seam_z),
    (seam_b, seam_z),
    (seam_span, seam_z - (seam_span - seam_b) * P["sideRearSlope"]),
    (seam_span, -12)
]
seam_lower = (cq.Workplane("YZ").polyline(seam_profile).close()
              .extrude(140).translate((-70, 0, 0)))
seam_lower = seam_lower.edges("|X").edges(">Z").fillet(P["sideTransition"])
seam_upper = cq.Workplane("XY").box(110, 136, 56).translate((0, 0, 28))
seam_upper = seam_upper.cut(seam_lower)
grip = skin.cut(seam_upper)
upper = skin.cut(seam_lower.translate((0, 0, P["panelGap"])))

# 掌托和两片独立主按键。
palm = upper.cut(brick(-65, 65, -80, 0, -2, 60))
front_skin = upper.cut(brick(-65, 65, -P["hingeGap"], 80, -2, 60))
wheel_y = P["wheelY"]
wheel_z = P["wheelZ"]
wheel_r = P["wheelRadius"]
wheel_w = P["wheelWidth"]

def wheel_opening(length, width):
    return (cq.Workplane("XY").slot2D(length, width, angle=90)
            .extrude(55).translate((0, wheel_y, 0)))

wheel_tool = wheel_opening(
    2 * P["slot"] + P["wheelSlotExtra"], P["wheelSlotWidth"]
)
front_skin = front_skin.cut(wheel_tool)
half_gap = P["buttonGap"] / 2
left_button = front_skin.cut(brick(-70, half_gap, -80, 80, -2, 60))
right_button = front_skin.cut(brick(-half_gap, 70, -80, 80, -2, 60))

# 按键内衬沿内曲面生成，滚轮槽贯穿内衬。
ceiling_blank = block(56, 54, 30, 0, -21, 15)
ceiling_tool = ceiling_blank.cut(inner)
lh = P["linerWidth"] / 2
liner_path = [
    (-lh, -44), (lh, -44), (lh, -1.8),
    (24, -1.8), (24, 0.9), (-24, 0.9),
    (-24, -1.8), (-lh, -1.8)
]
liner = (cq.Workplane("XY").polyline(liner_path).close()
         .extrude(26).translate((0, 0, 16)))
liner = liner.cut(ceiling_tool)
liner = liner.cut(inner.translate((0, 0, -P["linerThickness"])))
liner = liner.cut(wheel_opening(
    2 * P["slot"] + P["linerSlotExtra"], P["linerSlotWidth"]
))

# 主按键传力柱的上端由内曲面裁切，底部与微动柱塞接触。
sw_top = pcb_top + P["swHeight"]
plunger_top = sw_top + P["swPlungerHeight"]
button_posts = []
for s in (1, -1):
    post = block(3.0, 3.0, 28 - plunger_top,
                 s * P["swX"], P["swY"], plunger_top, 0.4)
    button_posts.append(post.cut(ceiling_tool))
left_button_part = group([left_button, button_posts[0]])
right_button_part = group([right_button, button_posts[1]])

# 左侧为正X方向，侧键旋转与原场景的坐标转换保持一致。
key_data = [
    (P["key1X"] + P["key1Lift"], P["key1Y"]),
    (P["key2X"] + P["key2Lift"], P["key2Y"])
]

def key_transform(obj, x, y):
    return (obj.rotate((0, 0, 0), (0, 1, 0), math.degrees(P["keyPitch"]))
            .rotate((0, 0, 0), (0, 0, 1), math.degrees(P["keyYaw"]))
            .translate((x, y, P["keyZ"])))

key_body = cq.Workplane("XY").box(
    P["keyWidth"], P["keyLength"], P["keyHeight"]
)
key_body = soft_round(key_body.edges(), P["keyRadius"])
key_stem = cq.Workplane("XY").box(4.8, 2.8, 1.55).translate((-3.8, 0, 0))
key_proto = key_body.union(key_stem)
key_tool = cq.Workplane("XY").box(
    15, P["keyLength"] + 2 * P["keyClearance"],
    P["keyHeight"] + 2 * P["keyClearance"]
)
key_tool = soft_round(key_tool.edges("|X"), P["keyRadius"] + P["keyClearance"])
key_tools = [key_transform(key_tool, x, y) for x, y in key_data]
grip = grip.cut(group(key_tools))

side_contact_x = P["sideSwitchX"] + P["sideSwitchWidth"] / 2
stem_trim = brick(-40, side_contact_x, -45, 45, 0, 40)
side_keys = [
    key_transform(key_proto, x, y).cut(stem_trim)
    for x, y in key_data
]
side_key_part = group(side_keys)
grip_part = group([grip, liner])

# 四片独立腰形低摩擦脚垫，底面为整机Z基准。
pad_d = 2 * P["padRadius"]
pad_proto = (cq.Workplane("XY")
             .slot2D(pad_d * P["padScale"], pad_d)
             .extrude(f))
pad_proto = soft_chamfer(
    pad_proto.faces("<Z").edges("not %CIRCLE"), 0.16
)
pads = [
    pad_proto.translate((sx * P["padX"], sy * P["padY"], 0))
    for sx in (-1, 1) for sy in (-1, 1)
]
pad_part = group(pads)

# 主板实体：四角圆角、四个螺钉通孔和沉孔。
board = cq.Workplane("XY").box(
    P["pcbWidth"], P["pcbLength"], P["pcbThickness"]
)
board = soft_round(board.edges("|Z"), P["pcbCorner"])
board = (board.faces(">Z").workplane().pushPoints(mount_local)
         .cboreHole(P["mountHole"], P["counterbore"], P["counterDepth"]))
board = board.translate((0, P["pcbY"], P["pcbZ"]))

# 光学组件的阶梯外壳进入底盘圆孔，顶部贴合主板下表面。
sensor_profile = [
    (0, 0.825), (1.5, 0.825), (1.5, 1.24),
    (P["lensHousing"] - 0.25, 1.24),
    (P["lensHousing"], 1.49),
    (P["lensHousing"], pcb_bottom), (0, pcb_bottom)
]
sensor = turned_z(sensor_profile)
lens_bezel = (cq.Workplane("XY").circle(P["lensRing"]).circle(1.60)
              .extrude(0.29).translate((0, 0, 0.95)))

# 底部铭牌、拨键座和拨钮。
label = block(
    P["labelWidth"] - 0.3, P["labelLength"] - 0.3, 0.48,
    0, P["labelY"], f + P["labelDepth"] - 0.48, 0.9
)
power_seat = block(6.0, 9.0, 0.70, P["powerX"], P["powerY"], 0.55, 1.0)
power_slider = block(4.0, 4.0, 0.35, P["powerX"], P["powerY"] - 1, 0.20, 0.6)

electronics = [sensor, label, power_seat]
hardware = [lens_bezel, power_slider]
for i in range(4):
    hardware.append(block(
        9.0 - i, 0.35, 0.10, -3.0, 15.5 + i * 1.45, 0.52, 0.10
    ))

# 主控、无线芯片、微动开关与侧键触发器。
electronics.append(block(12, 12, 2.8, 0, -1, pcb_top, 0.45))
electronics.append(block(8, 8, 2, -11, -14, pcb_top, 0.30))

for s in (-1, 1):
    electronics.append(block(
        P["swWidth"], P["swLength"], P["swHeight"],
        s * P["swX"], P["swY"], pcb_top, P["swRadius"]
    ))
    electronics.append(block(
        3.5, 4.0, P["swPlungerHeight"],
        s * P["swX"], P["swY"], sw_top, 0.40
    ))

for x, y in key_data:
    electronics.append(block(
        P["sideSwitchWidth"], 6.0, 8.0,
        P["sideSwitchX"], y, pcb_top, 0.55
    ))
    electronics.append(block(
        2.8, 5.2, 2.25, side_contact_x - 1.4, y, pcb_top + 8.0, 0.30
    ))

# 主板上的接触焊盘与贴片元件。
for i in range(8):
    hardware.append(block(0.65, 3.0, 0.23, -17 + i * 1.45, -23, pcb_top, 0.10))
    electronics.append(block(1.1, 1.8, 0.55, 12, 6 - i * 2.7, pcb_top, 0.14))

# 滚轮采用环形胎面、轮毂和真实轴孔。
hub_r = wheel_r - P["wheelHubInset"]
hub_w = wheel_w + P["wheelHubExtra"]
tire = (cq.Workplane("YZ").circle(wheel_r).circle(hub_r)
        .extrude(wheel_w))
tire = soft_round(tire.edges("%CIRCLE"), 0.23)
tire = tire.translate((-wheel_w / 2, wheel_y, wheel_z))

hub = (cq.Workplane("YZ").circle(hub_r).circle(P["wheelAxleRadius"])
       .extrude(hub_w))
hub = soft_chamfer(hub.edges("%CIRCLE"), 0.5)
hub = hub.translate((-hub_w / 2, wheel_y, wheel_z))

# 每条防滑凸齿为真实圆弧旋转段，与胎面共用配合圆柱面。
tooth_half = wheel_w / 2 - P["toothEndInset"]
tooth_angle = math.degrees(P["toothPitchWidth"] / wheel_r)
tooth_r = wheel_r + P["toothRise"]
tooth_profile = [
    (-tooth_half, wheel_r),
    (tooth_half, wheel_r),
    (tooth_half, tooth_r - 0.12),
    (tooth_half - 0.12, tooth_r),
    (-tooth_half + 0.12, tooth_r),
    (-tooth_half, tooth_r - 0.12)
]
tooth_proto = (cq.Workplane("XY").polyline(tooth_profile).close()
               .revolve(tooth_angle, (0, 0), (1, 0)))
teeth = [
    tooth_proto.rotate(
        (0, 0, 0), (1, 0, 0),
        360 * i / P["wheelTeeth"] - tooth_angle / 2
    ).translate((0, wheel_y, wheel_z))
    for i in range(P["wheelTeeth"])
]
wheel_part = group([tire, hub] + teeth)

# 转轴及两侧开口轴承座。
axle = (cq.Workplane("YZ").circle(P["wheelAxleRadius"])
        .extrude(P["wheelAxleLength"]))
axle = soft_chamfer(axle.edges("%CIRCLE"), 0.25)
axle = axle.translate((-P["wheelAxleLength"] / 2, wheel_y, wheel_z))
hardware.append(axle)

frame_proto = block(2.0, 8.0, 16.0, 7.4, wheel_y, pcb_top, 0.50)
frame_proto = frame_proto.cut(
    xcyl(P["wheelAxleRadius"] + 0.06, 6, 4.4, wheel_y, wheel_z)
)
electronics.extend([frame_proto, frame_proto.translate((-14.8, 0, 0))])

# 螺钉头坐入主板沉孔，杆部延伸至底壳螺柱。
screw_seat = pcb_top - P["counterDepth"]
screw_bottom = floor_z + 0.30
screw_r = P["screwRadius"]
head_r = P["screwHeadRadius"]
head_h = P["screwHeadHeight"]
screw_profile = [
    (0, screw_bottom),
    (screw_r - 0.18, screw_bottom),
    (screw_r, screw_bottom + 0.18),
    (screw_r, screw_seat),
    (head_r, screw_seat),
    (head_r, screw_seat + head_h - 0.18),
    (head_r - 0.18, screw_seat + head_h),
    (0, screw_seat + head_h)
]
screw_proto = turned_z(screw_profile)
screw_proto = (screw_proto.faces(">Z").workplane()
               .slot2D(2.4, 0.50).cutBlind(-0.28))
hardware.extend([screw_proto.translate((x, y, 0)) for x, y in mount_pts])

# 五号电池：包皮台阶、端部压边、正极凸头和负极端帽。
ar = P["batteryRadius"]
al = P["batteryLength"] / 2
at = P["batteryTerminal"]
tip = P["batteryTipRadius"]
battery_profile = [
    (-al - at, 0),
    (-al - at, 4.6),
    (-al - at + 0.15, 4.75),
    (-al, 4.75),
    (-al, ar - 0.32),
    (-al + 0.32, ar),
    (-al + 0.50, ar),
    (-al + 0.50, ar + 0.05),
    (-al + 9.50, ar + 0.05),
    (-al + 9.50, ar),
    (al - 1.4, ar),
    (al - 1.4, ar - 0.12),
    (al - 0.8, ar - 0.12),
    (al - 0.8, ar),
    (al - 0.30, ar),
    (al, ar - 0.30),
    (al, tip),
    (al + at - 0.12, tip),
    (al + at, tip - 0.12),
    (al + at, 0)
]
battery = turned_x(battery_profile).translate((
    P["batteryX"], P["batteryY"], P["batteryZ"]
))

# 用旋转截面的精确圆台积分标定电池等效密度，不把内部视为实心金属。
cell_capacity = 0.0
for i in range(len(battery_profile) - 1):
    x0, r0 = battery_profile[i]
    x1, r1 = battery_profile[i + 1]
    cell_capacity += math.pi * (x1 - x0) * (r0 * r0 + r0 * r1 + r1 * r1) / 3
battery_density = P["aa"] * 1000 / cell_capacity

for s in (-1, 1):
    contact_x = P["batteryX"] + s * (al + at + P["contactThickness"] / 2)
    contact = block(
        P["contactThickness"], P["contactWidth"], P["contactHeight"],
        contact_x, P["batteryY"], floor_z, 0.20
    )
    hardware.append(contact)

electronic_part = group(electronics)
hardware_part = group(hardware)

PARTS = {
    "开孔底壳及电池仓": tray,
    "握持侧壳及中衬": grip_part,
    "连续曲面掌托": palm,
    "左主按键": left_button_part,
    "右主按键": right_button_part,
    "左侧双键": side_key_part,
    "防滑滚轮": wheel_part,
    "无线主电路板": board,
    "光学模块及微动": electronic_part,
    "转轴及装配五金": hardware_part,
    "五号电池": battery,
    "四片低摩擦脚垫": pad_part
}

MATERIALS = {
    "开孔底壳及电池仓": "polymer",
    "握持侧壳及中衬": "polymer",
    "连续曲面掌托": "polymerLight",
    "左主按键": "polymerLight",
    "右主按键": "polymerLight",
    "左侧双键": "steelDark",
    "防滑滚轮": "rubber",
    "无线主电路板": "pcb",
    "光学模块及微动": "polymer",
    "转轴及装配五金": "steel",
    "五号电池": "anodized",
    "四片低摩擦脚垫": "polymerLight"
}

DENSITIES = {
    "开孔底壳及电池仓": P["rho"],
    "握持侧壳及中衬": P["rho"],
    "连续曲面掌托": P["rho"],
    "左主按键": P["rho"],
    "右主按键": P["rho"],
    "左侧双键": P["rho"],
    "防滑滚轮": P["wheelDensity"],
    "无线主电路板": P["fr"],
    "光学模块及微动": P["electronicsDensity"],
    "转轴及装配五金": P["steelDensity"],
    "五号电池": battery_density,
    "四片低摩擦脚垫": P["footDensity"]
}

result = group(list(PARTS.values()))

# 复用可视版的截面积分作为概念阶段面积参考。
reference_area = 0.0
for i in range(1, len(stations)):
    w0, h0, z0 = stations[i - 1]
    w1, h1, z1 = stations[i]
    u0 = (w0 + h0) / 2
    u1 = (w1 + h1) / 2
    dz = z1 - z0
    reference_area += (w0 + w1) * dz
    reference_area += math.pi * P["k"] * (u0 + u1) / 2 * math.hypot(u0 - u1, dz)
    reference_area += 2 * (b - f) * math.hypot(w1 - w0, dz)

METRICS = [
    {
        "label": "外壳参考展开面积",
        "value": round(reference_area / 100, 2),
        "unit": "cm²",
        "note": "沿用可视版截面等效圆台积分，供概念质量估算对照"
    },
    {
        "label": "名义壳体壁厚",
        "value": round(t, 2),
        "unit": "mm",
        "note": "主体曲面按法向偏置，底板采用同等厚度"
    },
    {
        "label": "滚轮露出高度",
        "value": round(wheel_z + tooth_r - (q + m * wheel_y), 2),
        "unit": "mm",
        "note": "滚轮最高凸齿相对中心处未开槽外壳曲面"
    },
    {
        "label": "主板纵向孔距",
        "value": round(2 * P["mountY"], 2),
        "unit": "mm",
        "note": "四点螺柱固定，采用直径2.2毫米通孔和沉孔"
    },
    {
        "label": "光窗径向间隙",
        "value": round(P["lens"] - P["lensHousing"], 2),
        "unit": "mm",
        "note": "光学模块外圆与底壳通孔之间的单边间隙"
    }
]
