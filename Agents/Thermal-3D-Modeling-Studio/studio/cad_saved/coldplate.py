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
NAME = "动力电池包铝合金水冷板"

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

# 原可视化坐标映射为 (x, -z, y)。
# 进口位于正 Y，出口位于负 Y，两个接口均朝正 X。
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


# ---------- 六程蛇形流道刀具体 ----------
# 首末直槽伸至正 X 端面，开口两侧增加焊座定位榫槽。
# 回弯以矩形截面旋转 180 度获得精确同心圆柱面。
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


# ---------- 铣槽基板 ----------
# 基板范围 Z=-6 至 +3，流道底面 Z=-3，保留 3 mm 底壁。
base = rounded_plate(base_h, -h)
base = (
    base.faces(">Z").workplane()
    .pushPoints(mount_pts)
    .hole(2 * q)
)
base = base.cut(channel_tool)

# 前侧铭牌的浅定位凹区。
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


# ---------- 钎焊盖板 ----------
# 与基板直接配合，独立实体便于隐藏盖板查看完整流道。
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


# ---------- 双快插焊座 ----------
# 焊座外伸 4 mm；左右定位榫插入基板 2 mm，
# 填满槽口两侧的定位凹位，恢复 10×6 mm 有效流道。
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

# 焊座承插孔与接头根部外圆配合。
socket_tool = cq.Solid.makeCylinder(
    socket_r,
    F + 2 * eps,
    cq.Vector(a - eps, 0, 0),
    cq.Vector(1, 0, 0)
)
pad = pad.cut(socket_tool)
pads = pair_at_y(pad.val(), s)


# ---------- 旋转成形快插接头 ----------
# 以焊座外端面为局部 X=0，根部承插段延伸至 X=-4。
# 分段轮廓包括承插段、直管、止退凸缘、密封槽和插接端。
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

# 真实贯穿内孔，插接端内、外圆同时倒角。
port_bore = cq.Solid.makeCylinder(
    c,
    F + P["portLength"] + 2 * eps,
    cq.Vector(-F - eps, 0, 0),
    cq.Vector(1, 0, 0)
)
port = port.cut(port_bore)
port = end_chamfer(port, ">X", k)

# 标识环采用半嵌入式圆弧槽，避免标识环与铝接头体积重叠。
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


# ---------- 中部安装螺栓 ----------
# 螺杆穿过盖板、基板与垫片，螺纹用公称直径光杆代替。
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


# ---------- 带沉孔定位台阶的垫片 ----------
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


# ---------- 前侧铭牌及嵌入式饰条 ----------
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


# ---------- 分件装配及材质 ----------
PARTS = {
    "铣槽铝基板": base.val(),
    "钎焊盖板": lid.val(),
    "快插焊座": pads,
    "进口快插头": inlet,
    "出口快插头": outlet,
    "进口标识圈": inlet_mark,
    "出口标识圈": outlet_mark,
    "快插密封圈": seals,
    "中部安装螺栓": bolts,
    "定位垫片": washers,
    "侧边铭牌": tag.val(),
    "铭牌饰条": bars
}

MATERIALS = {
    "铣槽铝基板": "aluminum",
    "钎焊盖板": "aluminumCast",
    "快插焊座": "aluminum",
    "进口快插头": "aluminum",
    "出口快插头": "aluminum",
    "进口标识圈": "polymer",
    "出口标识圈": "polymerLight",
    "快插密封圈": "rubber",
    "中部安装螺栓": "steelDark",
    "定位垫片": "steel",
    "侧边铭牌": "steelDark",
    "铭牌饰条": "steel"
}

DENSITIES = {
    "铣槽铝基板": P["rho"],
    "钎焊盖板": P["rho"],
    "快插焊座": P["rho"],
    "进口快插头": P["rho"],
    "出口快插头": P["rho"],
    "进口标识圈": P["polymerDensity"],
    "出口标识圈": P["polymerDensity"],
    "快插密封圈": P["rubberDensity"],
    "中部安装螺栓": P["steelDensity"],
    "定位垫片": P["steelDensity"],
    "侧边铭牌": P["steelDensity"],
    "铭牌饰条": P["steelDensity"]
}

result = cq.Compound.makeCompound(list(PARTS.values()))


# ---------- 工程量计算 ----------
# 板内中心线长度：两条端部直道、四条中间直道、五个半圆弯。
straight_length = 2 * (a + u) + (n - 2) * 2 * u
bend_length = (n - 1) * math.pi * t
channel_length = straight_length + bend_length

# 四壁几何湿润面积，包含盖板与流道接触面，不含接头。
wetted_area = 2 * (w + d) * channel_length / 100
cover_contact_area = w * channel_length / 100
hydraulic_diameter = 2 * w * d / (w + d)

# 单独核算基板和盖板的净铝用量，不包含焊座、接头和紧固件。
# 扣除外轮廓圆角、贯穿孔、流道、定位榫槽、垫片沉孔和铭牌凹区。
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
        "label": "流道中心线总长",
        "value": round(channel_length, 2),
        "unit": "mm",
        "note": "六段直道及五个半径14毫米的半圆弯，不含接头"
    },
    {
        "label": "流道换热面积",
        "value": round(wetted_area, 2),
        "unit": "cm²",
        "note": "矩形流道四壁湿润面积，包含盖板接液面"
    },
    {
        "label": "盖板接液面积",
        "value": round(cover_contact_area, 2),
        "unit": "cm²",
        "note": "流道宽度乘板内中心线总长"
    },
    {
        "label": "板体最小净壁厚",
        "value": round(minimum_wall, 2),
        "unit": "mm",
        "note": "安装孔至流道的最小净距，未计制造公差"
    },
    {
        "label": "流道水力直径",
        "value": round(hydraulic_diameter, 2),
        "unit": "mm",
        "note": "四倍流通截面积除以矩形湿周"
    }
]
