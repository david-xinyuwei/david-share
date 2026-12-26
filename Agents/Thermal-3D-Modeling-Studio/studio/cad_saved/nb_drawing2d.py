import cadquery as cq
import math

# 图纸识别尺寸，长度单位为毫米，角度单位为度。
# 主视图：上盖朝上，外形62×58，四角R6，进风口直径32。
# 侧视图：总厚7，安装耳贴底，耳厚1.2。
# A向图：右侧居中出风，净开口44×5.2。
# 安装孔坐标以主体外接框左下角为原点，向右、向上为正。
P = {
    "w": 62.0,
    "d": 58.0,
    "h": 7.0,
    "R": 6.0,
    "t": 0.8,
    "ow": 44.0,
    "oh": 5.2,
    "tol": 0.2,
    "x": 28.0,
    "z": 31.0,
    "di": 32.0,
    "od": 48.0,
    "hub": 15.0,
    "n": 41,
    "e": 9.0,
    "et": 1.2,
    "bore": 2.5,
    "ear1X": -4.5,
    "ear1Z": 49.0,
    "ear2X": -4.5,
    "ear2Z": 9.0,
    "ear3X": 46.0,
    "ear3Z": -4.5,
    "gap": 0.3,
    "web": 0.4,
    "root": 18.0,
    "bt": 0.35,
    "turn": 16.0,
    "ch": 0.2,
    "label": 11.0,
    "film": 0.06,
    "filmChamfer": 0.01,
    "labelSeat": 0.3,
    "arcBands": 4,
    "rs": 7.90,
    "rp": 1.40
}

NAME = "笔记本离心风扇"
DENSITY = P["rp"]

w, d, h = P["w"], P["d"], P["h"]
R, t = P["R"], P["t"]
ow, oh = P["ow"], P["oh"]
di, od = P["di"], P["od"]
e, et, bore = P["e"], P["et"], P["bore"]
n = int(P["n"])

# 可视场景中的点为(u-w/2, 高度, d/2-v)。
# 转换为工程坐标(u-w/2, v-d/2, 高度)，Z轴竖直向上。
# 主体中心在XY原点，底面位于Z=0，不改变图纸旋向。
def plan_point(u, v):
    return (u - w / 2, v - d / 2)


cx, cy = plan_point(P["x"], P["z"])

drawing_holes = [
    (P["ear1X"], P["ear1Z"]),
    (P["ear2X"], P["ear2Z"]),
    (P["ear3X"], P["ear3Z"])
]
ear_centers = [plan_point(u, v) for u, v in drawing_holes]

# 未明确标注的轴向尺寸沿用可视模型的假设。
# 上下板各厚0.8，轮盘厚0.4，上下轴向间隙各0.3。
# 叶根直径18，叶片周向厚0.35，叶尖前弯16度。
z_disk = t + P["gap"]
z_blades = z_disk + P["web"]
z_rotor_top = h - t - P["gap"]
blade_h = z_rotor_top - z_blades
hub_h = blade_h - P["film"]
lip = (h - oh) / 2 - t

ri = P["root"] / 2
ro = od / 2
pitch = 360.0 / n
turn_rad = math.radians(P["turn"])
bands = int(P["arcBands"])

assert 0 < t < R
assert 0 < oh <= h - 2 * t
assert 0 < ow <= d - 2 * R
assert lip >= 0
assert 0 < P["hub"] < P["root"] < di < od
assert blade_h > P["film"] + P["labelSeat"]
assert bands >= 2 and bands % 2 == 0
assert P["bt"] < 2 * math.pi * ri / n
assert min(P["x"], w - P["x"], P["z"], d - P["z"]) > ro + t


# 圆角矩形板，四角为真实圆柱面。
def rounded_slab(length, width, zmin, zmax, radius):
    return (
        cq.Workplane("XY")
        .box(length, width, zmax - zmin)
        .edges("|Z").fillet(radius)
        .translate((0, 0, (zmin + zmax) / 2))
    )


# 一、玻纤增强塑料下壳
# 由外壳减去等距内腔，底板与周壁保持真实壁厚。
# 内圆角为R5.2，与R6外圆角同心。
housing_blank = rounded_slab(w, d, 0, h - t, R)

cavity_tool = rounded_slab(
    w - 2 * t,
    d - 2 * t,
    t,
    h,
    R - t
)

# 出风方向为+X，开口沿Y方向居中。
# 右侧开口上下边界为Z=0.9和Z=6.1。
# 保留上下各0.1毫米的周壁边框。
outlet_tool = (
    cq.Workplane("XY")
    .box(3 * t, ow, oh)
    .translate((w / 2 - t / 2, 0, h / 2))
)

air_tool = cavity_tool.union(outlet_tool)
housing = housing_blank.cut(air_tool)


# 二、不锈钢上盖
# 上盖底面与下壳周壁顶面直接配合。
# 进风口为真实贯通圆孔，与叶轮轴线重合。
cover = rounded_slab(w, d, h - t, h, R)
cover = (
    cover.faces(">Z")
    .workplane()
    .pushPoints([(cx, cy)])
    .hole(di)
)


# 三、三处贴底安装耳
# 保留图纸中的9×9方形轮廓及直径2.5贯通安装孔。
# 左上、左下和下侧安装耳分别与壳体侧面贴合。
ear_seed = (
    cq.Workplane("XY")
    .rect(e, e)
    .extrude(et)
    .faces(">Z")
    .workplane()
    .hole(bore)
)

ears = [
    ear_seed.translate((ex, ey, 0)).val()
    for ex, ey in ear_centers
]


# 四、叶轮底盘
# 底盘外径48，位于Z=1.1至1.5。
disk = (
    cq.Workplane("XY")
    .circle(ro)
    .extrude(P["web"])
    .translate((cx, cy, z_disk))
)


# 五、轮毂及铭牌嵌座
# 轮毂直径15，上下端均做0.2毫米真实倒角。
# 假设铭牌下方有0.3毫米深的配合嵌座。
# 嵌座由铭牌衬底填满，不改变可视模型的外部轮廓。
label_r = P["label"] / 2
film_ch = P["filmChamfer"]
seat_r = label_r - film_ch
seat_depth = P["labelSeat"]

hub_blank = (
    cq.Workplane("XY")
    .circle(P["hub"] / 2)
    .extrude(hub_h)
    .edges("%CIRCLE")
    .chamfer(P["ch"])
)

seat_tool = (
    cq.Workplane("XY")
    .circle(seat_r)
    .extrude(seat_depth + t)
    .translate((0, 0, hub_h - seat_depth))
)

hub = (
    hub_blank.cut(seat_tool)
    .translate((cx, cy, z_blades))
)

# 铭牌上层厚0.06，直径11，边缘倒角0.01。
# 用回转截面同时形成薄片和下方配合衬座。
label_profile = [
    (0, -seat_depth),
    (seat_r, -seat_depth),
    (seat_r, 0),
    (label_r, film_ch),
    (label_r, P["film"] - film_ch),
    (seat_r, P["film"]),
    (0, P["film"])
]

label_insert = (
    cq.Workplane("XZ")
    .polyline(label_profile)
    .close()
    .revolve(360, (0, 0), (0, 1))
    .translate((cx, cy, z_blades + hub_h))
)


# 六、前向离心叶片
# 可视模型的叶型规律：
# r = ri + (ro-ri)*f
# theta = turn*f^2 +/- bt/(2*r)
# 正角度为从+X向+Y转动，保持原图和可视模型的前弯方向。
#
# 在径向分成4段，每段两侧使用真实圆柱面。
# 从中间站位向两端传播切线，保证各段圆弧相切。
# 每个控制站位均满足原始叶型的角度和周向厚度。

radii = [
    ri + (ro - ri) * i / bands
    for i in range(bands + 1)
]


def blade_edge_arcs(offset):
    points = []
    angles = []

    for i, r in enumerate(radii):
        f = i / bands
        a = turn_rad * f * f + offset / r
        angles.append(a)
        points.append((r * math.cos(a), r * math.sin(a)))

    middle = bands // 2
    rm = radii[middle]
    fm = middle / bands

    # 极坐标曲线在中间控制点的解析切线方向。
    angular_slope = (
        2 * turn_rad * fm / (ro - ri)
        - offset / (rm * rm)
    )
    tangent_mid = angles[middle] + math.atan(rm * angular_slope)

    arcs = [None] * bands

    for step in (-1, 1):
        i = middle
        tangent = tangent_mid

        for _ in range(middle):
            j = i + step
            px, py = points[i]
            qx, qy = points[j]
            dx = qx - px
            dy = qy - py

            nx = -math.sin(tangent)
            ny = math.cos(tangent)
            denominator = 2 * (dx * nx + dy * ny)

            assert denominator > 0

            radius = (dx * dx + dy * dy) / denominator
            ox = px + radius * nx
            oy = py + radius * ny

            arcs[min(i, j)] = (ox, oy, radius)

            chord_angle = math.atan2(step * dy, step * dx)
            tangent = 2 * chord_angle - tangent
            i = j

    return arcs


lower_arcs = blade_edge_arcs(-P["bt"] / 2)
upper_arcs = blade_edge_arcs(P["bt"] / 2)


def arc_cutter(arc, outside):
    ox, oy, radius = arc

    if outside:
        # 环形刀具体保留目标圆柱内部的材料。
        tool = (
            cq.Workplane("XY")
            .circle(radius + od)
            .circle(radius)
            .extrude(blade_h + 2 * t)
        )
    else:
        tool = (
            cq.Workplane("XY")
            .circle(radius)
            .extrude(blade_h + 2 * t)
        )

    return tool.translate((ox, oy, -t))


def blade_band(index):
    r0 = radii[index]
    r1 = radii[index + 1]

    # 回转生成精确的径向扇环，叶根和叶尖均为真实圆弧。
    sector = (
        cq.Workplane("XZ")
        .polyline([
            (r0, 0),
            (r1, 0),
            (r1, blade_h),
            (r0, blade_h)
        ])
        .close()
        .revolve(P["turn"] + 2 * pitch, (0, 0), (0, 1))
        .rotate((0, 0, 0), (0, 0, 1), -pitch)
    )

    lower_tool = arc_cutter(lower_arcs[index], True)
    upper_tool = arc_cutter(upper_arcs[index], False)

    return sector.cut(lower_tool).cut(upper_tool)


# 仅构造一片完整叶片，四段相切曲面合并为一个实体。
blade_seed = blade_band(0)

for i in range(1, bands):
    blade_seed = blade_seed.union(blade_band(i))

# 41片全数保留，不做叶片数量折减。
# 通过刚体旋转复制，不逐片进行布尔合并。
blade_shape = blade_seed.val()
blade_solids = [
    blade_shape.rotate(
        (0, 0, 0),
        (0, 0, 1),
        i * pitch
    ).translate((cx, cy, z_blades))
    for i in range(n)
]

blade_array = cq.Compound.makeCompound(blade_solids)


# 七、装配结构及材料
# 叶片底面与轮盘上表面相接，轮毂与轮盘同轴。
# 叶轮上下各留0.3毫米运动间隙。
# 不推测图中没有标注的电机、轴承、蜗舌及紧固件结构。
PARTS = {
    "玻纤增强下壳": housing.val(),
    "不锈钢上盖": cover.val(),
    "左上安装耳": ears[0],
    "左下安装耳": ears[1],
    "下侧安装耳": ears[2],
    "叶轮底盘": disk.val(),
    "中心轮毂": hub.val(),
    "前向叶片组": blade_array,
    "轮毂铭牌": label_insert.val()
}

MATERIALS = {
    "玻纤增强下壳": "polymer",
    "不锈钢上盖": "steel",
    "左上安装耳": "polymer",
    "左下安装耳": "polymer",
    "下侧安装耳": "polymer",
    "叶轮底盘": "polymerLight",
    "中心轮毂": "polymerLight",
    "前向叶片组": "polymerLight",
    "轮毂铭牌": "polymer"
}

DENSITIES = {
    key: P["rs"] if key == "不锈钢上盖" else P["rp"]
    for key in PARTS
}

result = cq.Compound.makeCompound(list(PARTS.values()))


# 八、按图纸标注和建模假设计算补充工程量。
inlet_area = math.pi * (di ** 2 - P["hub"] ** 2) / 4
outlet_area = ow * oh
tip_clearance = min(
    P["x"],
    w - P["x"],
    P["z"],
    d - P["z"]
) - t - ro

hole_note = "、".join(
    f"({u:g},{v:g})" for u, v in drawing_holes
)

METRICS = [
    {
        "label": "进风环形面积",
        "value": round(inlet_area, 2),
        "unit": "mm²",
        "note": f"进风孔直径{di:g}，圆心({P['x']:g},{P['z']:g})；扣除直径{P['hub']:g}轮毂投影，未扣叶片"
    },
    {
        "label": "出风口净面积",
        "value": round(outlet_area, 2),
        "unit": "mm²",
        "note": f"A向图右侧居中开口{ow:g}×{oh:g}，上下边框各{lip:.2f}毫米"
    },
    {
        "label": "叶片有效高度",
        "value": round(blade_h, 3),
        "unit": "mm",
        "note": f"{n}片前向叶片；外径{od:g}，估算叶根直径{P['root']:g}、周向厚{P['bt']:g}、前弯{P['turn']:g}度"
    },
    {
        "label": "叶尖最小径向间隙",
        "value": round(tip_clearance, 3),
        "unit": "mm",
        "note": f"按叶轮扫掠圆至上侧内壁计算；假设轮盘厚{P['web']:g}、上下轴向间隙各{P['gap']:g}毫米"
    },
    {
        "label": "安装通孔直径",
        "value": round(bore, 2),
        "unit": "mm",
        "note": f"三耳均为{e:g}×{e:g}×{et:g}，图纸孔心{hole_note}；未注尺寸公差±{P['tol']:g}毫米"
    }
]
