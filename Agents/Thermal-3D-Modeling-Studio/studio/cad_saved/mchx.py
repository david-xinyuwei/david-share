import cadquery as cq
import math

P = {
    "n": 24, "d": 16.0, "h": 1.3, "l": 300.0, "p": 8.0,
    "k": 12, "w": 1.0, "a": 0.7, "e": 1.2,
    "f": 1.2, "t": 0.1,
    "R": 10.0, "u": 1.5, "C": 1.5, "S": 7.5,
    "B": 6.0, "v": 1.0, "L": 25.0, "Y": 80.0,
    "U": 16.0, "E": 6.0, "J": 3.0, "M": 3.0,
    "c": 0.3, "b": 1.2, "o": 0.65, "z": 5.0,
    "tagWidth": 7.0, "tagHeight": 29.0, "tagThickness": 1.0,
    "tagDepth": 0.3, "tagClearance": 0.1,
    "seatStand": 0.5, "portInsert": 4.5,
    "portChamfer": 0.6, "mountClearance": 0.3,
    "baffleThickness": 1.5, "toolExtra": 1.0,
    "rho": 2.70
}

DENSITY = P["rho"]
NAME = "双流程微通道换热器芯体"

n = int(P["n"])
d, h, length, pitch = P["d"], P["h"], P["l"], P["p"]
k = int(P["k"])
w, a, channel_pitch = P["w"], P["a"], P["e"]
fin_pitch, fin_t = P["f"], P["t"]
R, wall, cap_t, slot_half = P["R"], P["u"], P["C"], P["S"]
ri = R - wall
B, pipe_wall, pipe_len, pipe_z = P["B"], P["v"], P["L"], P["Y"]
U, E, J, M = P["U"], P["E"], P["J"], P["M"]
c = P["c"]
extra = P["toolExtra"]
insert = P["portInsert"]

gap = pitch - h
fin_per_gap = int(math.floor(length / fin_pitch + 1.0e-8))
fin_count = fin_per_gap * (n - 1)
tube_zs = [(i - (n - 1) / 2.0) * pitch for i in range(n)]
header_height = (n + 1) * pitch
half_height = header_height / 2.0
seat_length = R + P["seatStand"]
header_x = length / 2.0 + seat_length

assert n >= 2 and n % 2 == 0
assert gap > 0 and fin_t < fin_pitch
assert fin_per_gap > 0
assert 0 < a < h < d
assert (k - 1) * channel_pitch + w < d - h
assert channel_pitch > w
assert (k - 1) * channel_pitch + w <= 2.0 * slot_half - a
assert 0 < wall < R and slot_half < ri
assert 0 < pipe_wall < B
assert (R - insert) ** 2 + B ** 2 < ri ** 2
assert P["baffleThickness"] < gap
assert pipe_z + B + P["b"] < half_height - 2.0 * E - c


def compound_of(wp):
    return cq.Compound.makeCompound(wp.vals())


def soft_chamfer(wp, selector, size, straight_only=False):
    for amount in (size, size / 2.0, size / 4.0):
        try:
            face = wp.faces(selector)
            if straight_only:
                return face.edges("not %CIRCLE").chamfer(amount)
            return face.edges().chamfer(amount)
        except Exception:
            continue
    return wp


def axial_cylinder(radius, extent, start, direction):
    return cq.Solid.makeCylinder(
        radius, extent, cq.Vector(*start), cq.Vector(*direction)
    )


# 一、圆端微通道扁管
# X 为流动方向，Y 为扁管宽度，Z 为芯体高度。
# 在一个原型上同时切除十二条矩形微孔，再复制完整实体。
tube_blank = (
    cq.Workplane("YZ", origin=(-length / 2.0, 0, 0))
    .slot2D(d, h)
    .extrude(length)
)

channel_tool = (
    cq.Workplane("YZ", origin=(-length / 2.0 - extra, 0, 0))
    .rarray(channel_pitch, channel_pitch, k, 1)
    .rect(w, a)
    .extrude(length + 2.0 * extra, combine=False, clean=False)
)

tube_master = tube_blank.cut(compound_of(channel_tool)).val()

tube_solids = [
    tube_master.translate((0, 0, zz))
    for zz in tube_zs
]
tubes = cq.Compound.makeCompound(tube_solids)


# 二、平直翅片实例阵列
# XZ 工作面的局部第三轴为 -Y。
# 每片厚度沿 X，净高度沿 Z，宽度沿 Y。
# 采用未融合的重复实体，保留全部 5750 片及实际材料体积。
fin_array = (
    cq.Workplane("XZ")
    .rarray(fin_pitch, pitch, fin_per_gap, n - 1)
    .box(fin_t, gap, d, combine=False, clean=False)
)
fin_shapes = fin_array.vals()
assert len(fin_shapes) == fin_count
fins = cq.Compound.makeCompound(fin_shapes)


# 三、集流管公用原型
# 正 X 方向为扁管连接面。
# 独立短管座补偿圆柱面的弧高，使扁管端面与管座完整贴合，
# 同时保留 300 mm 的扁管有效长度和完整翅片阵列。
barrel = (
    cq.Workplane("XY", origin=(0, 0, -half_height))
    .circle(R)
    .extrude(header_height)
    .edges("%CIRCLE")
    .fillet(c)
    .rotate((0, 0, 0), (0, 0, 1), -90)
)

seat_centers = [(0.0, zz) for zz in tube_zs]

seat_stock = (
    cq.Workplane("YZ")
    .pushPoints(seat_centers)
    .slot2D(d, h)
    .extrude(seat_length, combine=False, clean=False)
)

header_stock = barrel.union(compound_of(seat_stock))

# 先加工集流管内腔，形成真实的 1.5 mm 圆柱壁。
header_bore = axial_cylinder(
    ri,
    header_height + 2.0 * extra,
    (0, 0, -half_height - extra),
    (0, 0, 1)
).rotate((0, 0, 0), (0, 0, 1), -90)

header_shell = header_stock.cut(header_bore)

# 各管座均有与微通道相连的圆端开槽。
# 24 个开槽合为单一复合刀具，一次切除。
header_windows = (
    cq.Workplane("YZ")
    .pushPoints(seat_centers)
    .slot2D(2.0 * slot_half, a)
    .extrude(seat_length + extra, combine=False, clean=False)
)

header_master = header_shell.cut(compound_of(header_windows))


# 四、分程集流管及同侧接口安装孔
# 接管向外沿 -X 伸出，插入部分进入集流管内腔。
port_tools = []
for zz in (pipe_z, -pipe_z):
    port_tools.append(
        axial_cylinder(
            B,
            R + 2.0 * extra,
            (-R - extra, 0, zz),
            (1, 0, 0)
        )
    )

left_local = header_master.cut(cq.Compound.makeCompound(port_tools))
left_header = left_local.val().translate((-header_x, 0, 0))

# 右侧集流管不设隔板，使上下两个流程连通。
right_local = header_master.rotate(
    (0, 0, 0), (0, 0, 1), 180
)


# 五、曲面铭牌及其浅安装凹区
# 使用真实旋转曲面，使铭牌与外圆柱面贴合。
tag_w = P["tagWidth"]
tag_h = P["tagHeight"]
tag_t = P["tagThickness"]
tag_depth = P["tagDepth"]
tag_clearance = P["tagClearance"]
tag_inner = R - tag_depth
tag_mid_r = tag_inner + tag_t / 2.0


def curved_sector(inner_r, outer_r, height, arc_width, ref_r):
    angle = math.degrees(arc_width / ref_r)
    section = [
        (inner_r, -height / 2.0),
        (outer_r, -height / 2.0),
        (outer_r, height / 2.0),
        (inner_r, height / 2.0)
    ]
    return (
        cq.Workplane("XZ")
        .polyline(section)
        .close()
        .revolve(360.0 * angle / 360.0, (0, 0), (0, 1))
        .rotate((0, 0, 0), (0, 0, 1), -90.0 - angle / 2.0)
    )


tag_pocket = curved_sector(
    tag_inner,
    R + extra,
    tag_h + 2.0 * tag_clearance,
    tag_w + 2.0 * tag_clearance,
    tag_mid_r
)

right_header = (
    right_local.cut(tag_pocket)
    .val()
    .translate((header_x, 0, 0))
)

nameplate = (
    curved_sector(tag_inner, tag_inner + tag_t, tag_h, tag_w, tag_mid_r)
    .val()
    .translate((header_x, 0, 0))
)


# 六、集流管端盖与中间分程隔板
# 四个端盖直接压合在集流管端面。
cap_master = (
    cq.Workplane("XY")
    .circle(R)
    .extrude(cap_t)
    .faces(">Z")
    .edges()
    .fillet(c)
    .val()
)

cap_bottom = cap_master.rotate((0, 0, 0), (1, 0, 0), 180)
cap_shapes = []
for xx in (-header_x, header_x):
    cap_shapes.append(cap_master.translate((xx, 0, half_height)))
    cap_shapes.append(cap_bottom.translate((xx, 0, -half_height)))

caps = cq.Compound.makeCompound(cap_shapes)

baffle_t = P["baffleThickness"]
baffle = axial_cylinder(
    ri,
    baffle_t,
    (-header_x, 0, -baffle_t / 2.0),
    (0, 0, 1)
)


# 七、进出口接管
# 旋转轮廓形成外径 12 mm 的管身、加厚卡口凸缘及环形密封槽。
# 接管内径 10 mm，端面独立倒角，内孔贯穿整个插接段。
bead = P["b"]
seal_r = P["o"]
seal_center = P["z"]
bead_r = B + bead
bead_start = seal_center / 2.0
bead_end = seal_center * 1.5
groove_half = seal_r + c / 2.0
groove_root = bead_r - (2.0 * seal_r - c)
port_total_length = pipe_len + insert

assert groove_root > B - pipe_wall
assert bead_start + c < seal_center - groove_half
assert seal_center + groove_half < bead_end - c
assert bead_end < pipe_len

port_profile = [
    (0.0, 0.0),
    (0.0, B),
    (bead_start, B),
    (bead_start, bead_r - c),
    (bead_start + c, bead_r),
    (seal_center - groove_half, bead_r),
    (seal_center - groove_half, groove_root),
    (seal_center + groove_half, groove_root),
    (seal_center + groove_half, bead_r),
    (bead_end - c, bead_r),
    (bead_end, bead_r - c),
    (bead_end, B),
    (port_total_length, B),
    (port_total_length, 0.0)
]

port_outer = (
    cq.Workplane("XY")
    .polyline(port_profile)
    .close()
    .revolve(360, (0, 0), (1, 0))
)

port_outer = soft_chamfer(
    port_outer, "<X", P["portChamfer"]
)

port_bore = axial_cylinder(
    B - pipe_wall,
    port_total_length + 2.0 * extra,
    (-extra, 0, 0),
    (1, 0, 0)
)

port_master = port_outer.cut(port_bore).val()
port_start_x = -header_x - R - pipe_len

inlet = port_master.translate((port_start_x, 0, pipe_z))
outlet = port_master.translate((port_start_x, 0, -pipe_z))


# 八、四角安装耳
# 圆端耳板根部按集流管外圆切出配合面。
# 安装孔为公称 6 mm 紧固件预留 6.6 mm 通孔。
ear_root_center = R - wall / 2.0
ear_center_x = (ear_root_center + U) / 2.0
ear_length = U - ear_root_center + 2.0 * E
mount_radius = J + P["mountClearance"]

ear_blank = (
    cq.Workplane("XZ", origin=(ear_center_x, M / 2.0, 0))
    .slot2D(ear_length, 2.0 * E)
    .extrude(M)
)

ear_blank = soft_chamfer(ear_blank, ">Y", c, True)
ear_blank = soft_chamfer(ear_blank, "<Y", c, True)

mount_hole = axial_cylinder(
    mount_radius,
    M + 2.0 * extra,
    (U, -M / 2.0 - extra, 0),
    (0, 1, 0)
)

ear_saddle = axial_cylinder(
    R,
    2.0 * (E + extra),
    (0, 0, -E - extra),
    (0, 0, 1)
)

ear_tools = cq.Compound.makeCompound([mount_hole, ear_saddle])
ear_right = ear_blank.cut(ear_tools).val()
ear_left = ear_right.rotate((0, 0, 0), (0, 0, 1), 180)

ear_z = half_height - E - c
ear_shapes = []
for zz in (ear_z, -ear_z):
    ear_shapes.append(ear_left.translate((-header_x, 0, zz)))
    ear_shapes.append(ear_right.translate((header_x, 0, zz)))

mounts = cq.Compound.makeCompound(ear_shapes)


# 九、装配体与材质
# 采用复合实体保存装配关系，不对大量薄片进行逐一融合。
# 各分件均按铝合金计算质量，密封槽内不计密封圈材料。
PARTS = {
    "微通道扁管组": tubes,
    "平直翅片组": fins,
    "分程集流管": left_header,
    "回流集流管": right_header,
    "集流管端盖": caps,
    "分程隔板": baffle,
    "进口接管": inlet,
    "出口接管": outlet,
    "安装耳": mounts,
    "曲面铭牌": nameplate
}

MATERIALS = {
    "微通道扁管组": "aluminum",
    "平直翅片组": "aluminum",
    "分程集流管": "aluminum",
    "回流集流管": "aluminum",
    "集流管端盖": "aluminum",
    "分程隔板": "aluminum",
    "进口接管": "aluminum",
    "出口接管": "aluminum",
    "安装耳": "aluminum",
    "曲面铭牌": "anodized"
}

DENSITIES = {part_name: DENSITY for part_name in PARTS}

result = cq.Compound.makeCompound(list(PARTS.values()))


# 十、空气侧换热面积
# 单位换算：平方毫米除以 1000000 得平方米。
# 扁管外周由两条直边和两个半圆构成。
# 翅片以两个主要换热面计，不计厚度方向的窄边。
tube_perimeter = 2.0 * (d - h) + math.pi * h
tube_area = n * tube_perimeter * length
fin_area = 2.0 * fin_count * d * gap
gross_area = tube_area + fin_area

# 翅片上下端与扁管平直段的接触区域不直接接触空气。
contact_area = 2.0 * fin_count * fin_t * (d - h)
net_area = gross_area - contact_area

# 每个流程包含十二根并联扁管。
flow_area = (n / 2.0) * k * w * a

METRICS = [
    {
        "label": "扁管外表面积",
        "value": round(tube_area / 1.0e6, 3),
        "unit": "m²",
        "note": "24根圆端扁管外周乘有效长度，不计端面及集流管"
    },
    {
        "label": "翅片双面面积",
        "value": round(fin_area / 1.0e6, 3),
        "unit": "m²",
        "note": f"{n - 1}个间隙，每隙{fin_per_gap}片，共{fin_count}片平直翅片"
    },
    {
        "label": "总换热面积",
        "value": round(gross_area / 1.0e6, 3),
        "unit": "m²",
        "note": "空气侧名义面积，扁管外表面积与翅片双面面积之和"
    },
    {
        "label": "净换热面积",
        "value": round(net_area / 1.0e6, 3),
        "unit": "m²",
        "note": "扣除翅片上下端与扁管平直段的接触面积，不计片边"
    },
    {
        "label": "单流程通流面积",
        "value": round(flow_area, 2),
        "unit": "mm²",
        "note": f"每流程{n // 2}根并联扁管，每根含{k}个矩形微孔"
    }
]
