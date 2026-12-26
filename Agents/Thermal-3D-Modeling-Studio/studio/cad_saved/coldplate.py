import cadquery as cq
import math

P = {
    "L": 320.0,
    "W": 180.0,
    "H": 12.0,
    "R": 6.0,
    "C": 3.0,
    "n": 6,
    "p": 28.0,
    "u": 136.0,
    "w": 10.0,
    "d": 6.0,
    "minimumWall": 1.5,
    "edgeChamfer": 1.30,
    "X": 148.0,
    "Z": 81.0,
    "q": 3.3,
    "counterRadius": 6.15,
    "counterDepth": 0.30,
    "boltRadius": 3.0,
    "boltHeadDiameter": 10.0,
    "boltHeadHeight": 4.0,
    "washerRadius": 6.0,
    "washerThickness": 1.0,
    "washerBoreRadius": 3.2,
    "washerSeatRadius": 5.15,
    "washerSeatDepth": 0.20,
    "boltChamfer": 0.15,
    "socketAF": 5.0,
    "socketDepth": 2.5,
    "D": 12.0,
    "B": 6.0,
    "F": 4.0,
    "A": 16.0,
    "J": 2.0,
    "k": 0.5,
    "seatInsert": 3.0,
    "pilotRadius": 4.5,
    "plugLength": 22.0,
    "lipStart": 3.0,
    "lipRise": 0.5,
    "lipLand": 2.0,
    "lipHeight": 1.0,
    "grooveStart": 16.0,
    "grooveLength": 1.6,
    "grooveDepth": 0.75,
    "markX": 1.5,
    "markMinor": 0.6,
    "sealX": 16.8,
    "sealMinor": 0.75,
    "tagLength": 38.0,
    "tagWidth": 6.0,
    "tagRadius": 0.4,
    "tagThickness": 0.18,
    "tagDepth": 0.30,
    "barLength": 24.0,
    "barWidth": 0.5,
    "barRadius": 0.1,
    "barHeight": 0.04,
    "gap": 0.04,
    "toolOverrun": 0.10,
    "rho": 2.70,
    "steelDensity": 7.90,
    "polymerDensity": 1.40,
    "rubberDensity": 1.20,
}

NAME = "新能源电池包铝合金水冷板"
DENSITY = P["rho"]

L, W, H = P["L"], P["W"], P["H"]
C, R = P["C"], P["R"]
n = int(P["n"])
p, u, w, d = P["p"], P["u"], P["w"], P["d"]
r = p / 2.0
eps = P["toolOverrun"]
z_bottom = -H / 2.0
z_top = H / 2.0
z_joint = z_top - C
z_floor = z_joint - d
z_flow = (z_floor + z_joint) / 2.0
ys = [(i - (n - 1) / 2.0) * p for i in range(n)]
port_ys = (ys[0], ys[-1])
mount_pts = [
    (sx * P["X"], sy * P["Z"])
    for sx in (-1, 1)
    for sy in (-1, 1)
]

F, A, J = P["F"], P["A"], P["J"]
insert = P["seatInsert"]
pilot_r = P["pilotRadius"]
plug_r = P["D"] / 2.0
bore_r = P["B"] / 2.0
x_face = -L / 2.0 - F
axis_x = cq.Vector(1, 0, 0)

assert n >= 2 and n % 2 == 0
assert r > w / 2.0
assert abs(z_flow) < 1.0e-7
assert C >= P["minimumWall"]
assert z_floor - z_bottom >= P["minimumWall"]
assert p - w >= P["minimumWall"]
assert L / 2.0 - u - r - w / 2.0 >= P["minimumWall"]
assert W / 2.0 - max(abs(y) for y in ys) - w / 2.0 >= P["minimumWall"]
assert pilot_r - bore_r >= P["minimumWall"]
assert H / 2.0 - pilot_r >= P["minimumWall"]
assert A / 2.0 - J - pilot_r >= P["minimumWall"]
assert plug_r - P["grooveDepth"] - bore_r >= P["minimumWall"]
assert insert > P["edgeChamfer"] + P["k"]
assert F > J
assert P["tagThickness"] + P["barHeight"] <= P["tagDepth"]


def rounded_vertical(part, radius, face=None):
    for factor in (1.0, 0.75, 0.5):
        try:
            source = part if face is None else part.faces(face)
            return source.edges("|Z").fillet(radius * factor)
        except Exception:
            continue
    source = part if face is None else part.faces(face)
    return source.edges("|Z").fillet(radius * 0.25)


def safe_chamfer(part, face, selector, size):
    for factor in (1.0, 0.75, 0.5):
        try:
            return part.faces(face).edges(selector).chamfer(size * factor)
        except Exception:
            continue
    return part.faces(face).edges(selector).chamfer(size * 0.25)


def group_at(shape, positions):
    return cq.Compound.makeCompound(
        [shape.translate(pos) for pos in positions]
    )


def rounded_box(length, width, height, radius, z):
    part = cq.Workplane("XY").box(length, width, height)
    part = rounded_vertical(part, radius)
    return part.translate((0, 0, z))


# 基板为九毫米厚，盖板为三毫米厚，结合面直接贴合。
base = cq.Workplane("XY").box(L, W, H - C)
base = rounded_vertical(base, R)
base = safe_chamfer(base, "<Z", "not %CIRCLE", P["edgeChamfer"])
base = base.translate((0, 0, (z_bottom + z_joint) / 2.0))

lid = cq.Workplane("XY").box(L, W, C)
lid = rounded_vertical(lid, R)
lid = safe_chamfer(lid, ">Z", "not %CIRCLE", P["edgeChamfer"])
lid = lid.translate((0, 0, (z_top + z_joint) / 2.0))

# 四个安装通孔及盖板上的垫圈沉座。
base = (
    base.faces(">Z")
    .workplane()
    .pushPoints(mount_pts)
    .hole(2.0 * P["q"])
)
lid = (
    lid.faces(">Z")
    .workplane()
    .pushPoints(mount_pts)
    .cboreHole(
        2.0 * P["q"],
        2.0 * P["counterRadius"],
        P["counterDepth"],
    )
)

# 焊座前端圆角，后端导入倒角。
# 焊座向板内嵌入三毫米，使用同一毛坯加工匹配安装缺口。
seat_length = F + insert
seat_blank = (
    cq.Workplane("XY")
    .box(seat_length, A, H)
    .translate((seat_length / 2.0, 0, 0))
)
seat_blank = rounded_vertical(seat_blank, J, "<X")
seat_blank = safe_chamfer(seat_blank, ">X", "|Z", P["k"])

port_positions = [(x_face, y, z_flow) for y in port_ys]
seat_tools = group_at(seat_blank.val(), port_positions)
base = base.cut(seat_tools)
lid = lid.cut(seat_tools)

# 六条直槽与五个半圆回弯组成单一连续刀具体。
# 回弯采用矩形截面旋转，内外半径分别为九和十九毫米。
channel_top = z_joint + eps
channel_height = channel_top - z_floor
channel_z = (channel_top + z_floor) / 2.0

straight_tools = []
for i, y in enumerate(ys):
    x_start = -L / 2.0 if i in (0, n - 1) else -u
    x_end = u
    straight = (
        cq.Workplane("XY")
        .box(x_end - x_start, w, channel_height)
        .translate(((x_start + x_end) / 2.0, y, channel_z))
    )
    straight_tools.append(straight)

half_turn = (
    cq.Workplane("XZ")
    .polyline([
        (r - w / 2.0, z_floor),
        (r + w / 2.0, z_floor),
        (r + w / 2.0, channel_top),
        (r - w / 2.0, channel_top),
    ])
    .close()
    .revolve(180.0, (0, 0), (0, 1))
)

channel_tool = straight_tools[0]
for i in range(n - 1):
    right = i % 2 == 0
    turn = half_turn.rotate(
        (0, 0, 0),
        (0, 0, 1),
        -90.0 if right else 90.0,
    ).translate((
        u if right else -u,
        (ys[i] + ys[i + 1]) / 2.0,
        0,
    ))
    channel_tool = channel_tool.union(turn)
    channel_tool = channel_tool.union(straight_tools[i + 1])

base = base.cut(channel_tool)

# 焊座内部前段为插芯配合孔，后段延续矩形流道。
# 插芯端面位于板体短边基准面，直接连通矩形流道。
seat_throat = (
    cq.Workplane("XY")
    .box(insert + eps, w, d)
    .translate((F + (insert + eps) / 2.0, 0, 0))
)
seat_socket = cq.Solid.makeCylinder(
    pilot_r,
    F + eps,
    cq.Vector(-eps, 0, 0),
    axis_x,
)
seat = seat_blank.cut(seat_throat)
seat = seat.cut(seat_socket)
seats = group_at(seat.val(), port_positions)

# 盖板中央铭牌凹区，位于相邻流道之间的实体区域。
tag_l = P["tagLength"]
tag_w = P["tagWidth"]
tag_r = P["tagRadius"]
tag_t = P["tagThickness"]
tag_d = P["tagDepth"]
gap = P["gap"]
tag_floor = z_top - tag_d

tag_tool = rounded_box(
    tag_l + 2.0 * gap,
    tag_w + 2.0 * gap,
    tag_d + eps,
    tag_r + gap,
    tag_floor + (tag_d + eps) / 2.0,
)
lid = lid.cut(tag_tool)

tag = rounded_box(
    tag_l,
    tag_w,
    tag_t,
    tag_r,
    tag_floor + tag_t / 2.0,
)
bar = rounded_box(
    P["barLength"],
    P["barWidth"],
    P["barHeight"],
    P["barRadius"],
    tag_floor + tag_t + P["barHeight"] / 2.0,
)
tag = tag.union(bar)

# 快插接头以轴向截面旋转成形。
# 局部坐标原点位于焊座前端，负方向为外伸方向。
lip0 = P["lipStart"]
lip1 = lip0 + P["lipRise"]
lip2 = lip1 + P["lipLand"]
lip3 = lip2 + P["lipRise"]
g0 = P["grooveStart"]
g1 = g0 + P["grooveLength"]
mark0 = P["markX"] - P["markMinor"] - gap
mark1 = P["markX"] + P["markMinor"] + gap
plug_length = P["plugLength"]

assert 0.0 < mark0 < mark1 < lip0
assert lip3 < g0 < g1 < plug_length
assert P["sealX"] - P["sealMinor"] >= g0
assert P["sealX"] + P["sealMinor"] <= g1

plug_profile = [
    (F, 0),
    (F, pilot_r),
    (0, pilot_r),
    (0, plug_r),
    (-mark0, plug_r),
    (-mark0, plug_r - P["markMinor"]),
    (-mark1, plug_r - P["markMinor"]),
    (-mark1, plug_r),
    (-lip0, plug_r),
    (-lip1, plug_r + P["lipHeight"]),
    (-lip2, plug_r + P["lipHeight"]),
    (-lip3, plug_r),
    (-g0, plug_r),
    (-g0, plug_r - P["grooveDepth"]),
    (-g1, plug_r - P["grooveDepth"]),
    (-g1, plug_r),
    (-plug_length, plug_r),
    (-plug_length, 0),
]

plug = (
    cq.Workplane("XY")
    .polyline(plug_profile)
    .close()
    .revolve(360.0, (0, 0), (1, 0))
)

plug_bore = cq.Solid.makeCylinder(
    bore_r,
    plug_length + F + 2.0 * eps,
    cq.Vector(-plug_length - eps, 0, 0),
    axis_x,
)
plug = plug.cut(plug_bore)
plug = safe_chamfer(plug, "<X", "%CIRCLE", P["k"])

inlet = plug.val().translate(port_positions[0])
outlet = plug.val().translate(port_positions[1])

# 两组圆截面环件与各自的环形槽底相切，不与插头实体重叠。
mark_ring = cq.Solid.makeTorus(
    plug_r,
    P["markMinor"],
    cq.Vector(-P["markX"], 0, 0),
    axis_x,
)
seal_major = plug_r - P["grooveDepth"] + P["sealMinor"]
seal_ring = cq.Solid.makeTorus(
    seal_major,
    P["sealMinor"],
    cq.Vector(-P["sealX"], 0, 0),
    axis_x,
)
mark_rings = group_at(mark_ring, port_positions)
seal_rings = group_at(seal_ring, port_positions)

# 垫圈采用回转截面，底面落入盖板沉座，顶面设螺钉头定位沉台。
wr = P["washerRadius"]
wi = P["washerBoreRadius"]
wt = P["washerThickness"]
wsr = P["washerSeatRadius"]
wsd = P["washerSeatDepth"]
bc = P["boltChamfer"]
washer_z0 = z_top - P["counterDepth"]
washer_z1 = washer_z0 + wt
head_z0 = washer_z1 - wsd

washer = (
    cq.Workplane("XZ")
    .polyline([
        (wi, washer_z0),
        (wr - bc, washer_z0),
        (wr, washer_z0 + bc),
        (wr, washer_z1 - bc),
        (wr - bc, washer_z1),
        (wsr, washer_z1),
        (wsr, head_z0),
        (wi, head_z0),
    ])
    .close()
    .revolve(360.0, (0, 0), (0, 1))
)

# 低圆柱头内六角螺钉，杆部为简化公称直径。
br = P["boltRadius"]
hr = P["boltHeadDiameter"] / 2.0
head_z1 = head_z0 + P["boltHeadHeight"]

assert br < wi < hr < wsr < wr
assert wr < P["counterRadius"]
assert P["socketDepth"] < P["boltHeadHeight"]

bolt = (
    cq.Workplane("XZ")
    .polyline([
        (0, z_bottom),
        (br - bc, z_bottom),
        (br, z_bottom + bc),
        (br, head_z0),
        (hr - bc, head_z0),
        (hr, head_z0 + bc),
        (hr, head_z1 - bc),
        (hr - bc, head_z1),
        (0, head_z1),
    ])
    .close()
    .revolve(360.0, (0, 0), (0, 1))
)

hex_tool = (
    cq.Workplane("XY")
    .polygon(6, 2.0 * P["socketAF"] / math.sqrt(3.0))
    .extrude(P["socketDepth"] + eps)
    .translate((0, 0, head_z1 - P["socketDepth"]))
)
bolt = bolt.cut(hex_tool)

mount_positions = [(x, y, 0) for x, y in mount_pts]
washers = group_at(washer.val(), mount_positions)
bolts = group_at(bolt.val(), mount_positions)

PARTS = {
    "铣槽基板": base.val(),
    "钎焊盖板": lid.val(),
    "接头焊座": seats,
    "进液快插": inlet,
    "回液快插": outlet,
    "端口标识环": mark_rings,
    "快插密封圈": seal_rings,
    "安装螺钉": bolts,
    "沉座垫圈": washers,
    "铝质铭牌": tag.val(),
}

MATERIALS = {
    "铣槽基板": "aluminum",
    "钎焊盖板": "aluminum",
    "接头焊座": "aluminumCast",
    "进液快插": "polymer",
    "回液快插": "polymer",
    "端口标识环": "polymerLight",
    "快插密封圈": "rubber",
    "安装螺钉": "steelDark",
    "沉座垫圈": "steel",
    "铝质铭牌": "anodized",
}

material_density = {
    "aluminum": P["rho"],
    "aluminumCast": P["rho"],
    "anodized": P["rho"],
    "polymer": P["polymerDensity"],
    "polymerLight": P["polymerDensity"],
    "rubber": P["rubberDensity"],
    "steel": P["steelDensity"],
    "steelDark": P["steelDensity"],
}
DENSITIES = {
    name: material_density[material]
    for name, material in MATERIALS.items()
}

ALUMINUM_PARTS = (
    "铣槽基板",
    "钎焊盖板",
    "接头焊座",
    "铝质铭牌",
)

# 保留独立配合实体，便于剖切及拆分查看。
result = cq.Compound.makeCompound(list(PARTS.values()))

# 工程量采用板体短边口面之间的中心线计算，不计外伸快插段。
straight_length = 2.0 * u * n + 2.0 * (L / 2.0 - u)
turn_length = (n - 1) * math.pi * r
channel_length = straight_length + turn_length
wetted_area = 2.0 * (w + d) * channel_length
flow_area = w * d
hydraulic_diameter = 2.0 * w * d / (w + d)

outer_y = max(abs(y) for y in ys)
plate_min_wall = min(
    C,
    z_floor - z_bottom,
    p - w,
    W / 2.0 - outer_y - w / 2.0,
    L / 2.0 - u - r - w / 2.0,
    P["Z"] - outer_y - w / 2.0 - P["q"],
    C - P["counterDepth"],
    C - P["tagDepth"],
)
assert plate_min_wall >= P["minimumWall"]

# 铝材独立用量的名义尺寸校核，不包含钢制件、塑料件和密封件。
# 焊座嵌入部分替代板体材料，仅补计外伸部分及其填充的倒角区域。
pi = math.pi
c = P["edgeChamfer"]
plate_plan_area = L * W - (4.0 - pi) * R * R
plate_perimeter = 2.0 * (L + W) - 2.0 * (4.0 - pi) * R
edge_removal = plate_perimeter * c * c - 2.0 * pi * c ** 3 / 3.0
mount_removal = len(mount_pts) * pi * (
    P["q"] ** 2 * H
    + (P["counterRadius"] ** 2 - P["q"] ** 2) * P["counterDepth"]
)
tag_pocket_area = (
    (tag_l + 2.0 * gap) * (tag_w + 2.0 * gap)
    - (4.0 - pi) * (tag_r + gap) ** 2
)
tag_metal = (
    (tag_l * tag_w - (4.0 - pi) * tag_r ** 2) * tag_t
    + (
        P["barLength"] * P["barWidth"]
        - (4.0 - pi) * P["barRadius"] ** 2
    ) * P["barHeight"]
)
seat_external = (
    (F * A - (2.0 - pi / 2.0) * J ** 2) * H
    - pi * pilot_r ** 2 * F
)
ALUMINUM_KG_NOMINAL = (
    plate_plan_area * H
    - edge_removal
    - mount_removal
    - channel_length * flow_area
    - tag_pocket_area * tag_d
    + tag_metal
    + len(port_ys) * (seat_external + A * c ** 2)
) * P["rho"] / 1000000.0

METRICS = [
    {
        "label": "流道中心线总长",
        "value": round(channel_length, 2),
        "unit": "mm",
        "note": "六条直槽及五个半圆回弯，包含两端引流直段",
    },
    {
        "label": "流道四壁换热面积",
        "value": round(wetted_area / 100.0, 2),
        "unit": "cm²",
        "note": "矩形截面四壁湿润面积，不含外伸快插内壁",
    },
    {
        "label": "流道过流截面积",
        "value": round(flow_area, 2),
        "unit": "mm²",
        "note": "十毫米宽、六毫米深的恒定矩形截面",
    },
    {
        "label": "流道水力直径",
        "value": round(hydraulic_diameter, 2),
        "unit": "mm",
        "note": "按四倍过流面积除以湿周计算",
    },
    {
        "label": "板体最小壁厚",
        "value": round(plate_min_wall, 2),
        "unit": "mm",
        "note": "校核流道至板面、安装孔及浅沉座的剩余材料",
    },
]
