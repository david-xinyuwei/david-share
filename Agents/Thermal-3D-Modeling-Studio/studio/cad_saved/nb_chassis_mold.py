import cadquery as cq
import math

P = {
    "w": 312.0, "d": 217.0, "r": 8.0,
    "t": 0.8, "h": 6.5, "f": 1.0,
    "a": 10.0, "g": 3.0, "lip": 0.4,
    "b": 0.8, "k": 2.0, "s": 45.0,
    "u": 2.25, "v": 3.5, "p": 0.8, "angle": 1.0,
    "stud1": 100.0, "stud2": 115.0, "stud3": 130.0,
    "edge": 12.0, "bossChamfer": 0.5, "pilotChamfer": 0.18,
    "pinX": 100.0, "pinY": 60.0, "pinR": 5.0,
    "m": 150.0, "l": 250.0, "open": 120.0, "push": 15.0,
    "ms": 800, "ref": 420.0, "view": "open",
    "gateHalf": 55.0, "gateNeckHalf": 10.0,
    "gateLength": 80.0, "gateDepth": 4.0,
    "sprueDia": 24.0, "runnerLength": 20.0,
    "gateTip": 0.55, "sprueSeat": 4.0,
    "ventPitch": 72.0, "overflowWidth": 28.0,
    "overflowLength": 20.0, "ventWidth": 5.0,
    "ventLength": 80.0, "overflowDepth": 2.5,
    "overflowRadius": 3.0, "overflowBridge": 5.0,
    "bridgeWidth": 14.0, "bridgeDepth": 0.45,
    "riserThickness": 0.9, "ventDepth": 0.12,
    "ventRelief": 0.8,
    "fixedThickness": 100.0, "ejectPlateThickness": 20.0,
    "ejectClearance": 20.0, "ejectPlateMargin": 30.0,
    "frameStep": 10.0, "edgeReserve": 15.0,
    "frameRadius": 5.0, "frameChamfer": 0.8,
    "mountInset": 24.0, "mountDia": 9.0,
    "mountCounterDia": 16.0, "mountCounterDepth": 9.0,
    "guideInsetX": 44.0, "guideInsetY": 85.0,
    "guideR": 12.0, "guideHeadR": 16.0,
    "guideHeadHeight": 7.0, "guideProjection": 78.0,
    "bushR": 16.0, "bushHeadR": 19.0,
    "bushHeadHeight": 6.0, "fit": 0.04,
    "pinHeadR": 8.0, "pinHeadHeight": 5.0,
    "slotLength": 90.0, "slotWidth": 12.0,
    "slotDepth": 4.0, "slotInset": 30.0,
    "labelWidth": 76.0, "labelDepth": 24.0,
    "labelRecess": 0.3,
    "toolOverlap": 0.3,
    "mg": 1.81, "pc": 1.40, "steel": 7.90,
    "q": 1.25, "mpa": 60.0, "sf": 1.2,
    "cycle": 45.0, "eff": 0.85, "hours": 8.0,
    "price": 28.0, "run": 0.35, "re": 0.4,
    "cavities": 1
}

DENSITY = P["mg"]
NAME = "十四英寸镁合金屏幕顶盖与压铸模具"

# view: open 开模顶出；closed 合模；product 单独展示成品
mode = P["view"]
assert mode in ("open", "closed", "product")

W, D, R = P["w"], P["d"], P["r"]
T, H, F = P["t"], P["h"], P["f"]
ZP = T + H
A = P["a"]
B, K, S = P["b"], P["k"], P["s"]
slope = math.tan(math.radians(P["angle"]))
eps = P["toolOverlap"]
cx = W / 2 - R
cy = D / 2 - R
seamY = D / 2 - A

assert A >= R
assert P["push"] < P["ejectClearance"]
assert B > 2 * K * slope
assert P["open"] > P["push"] + ZP
assert R - F - H * slope - P["g"] - B > 0

def revolve_profile(points, angle=360):
    return (
        cq.Workplane("XZ")
        .polyline(points).close()
        .revolve(angle, (0, 0), (0, 1))
    )

def yz_prism(points, width):
    return (
        cq.Workplane("YZ")
        .polyline(points).close()
        .extrude(width)
        .translate((-width / 2, 0, 0))
    )

def repeat_shape(part, positions):
    return cq.Compound.makeCompound([
        part.translate((x, y, 0)).val() for x, y in positions
    ])

def soft_chamfer(part, selector, size):
    for c in (size, size / 2, size / 4):
        try:
            return part.faces(selector).edges("not %CIRCLE").chamfer(c)
        except Exception:
            continue
    return part

def block(width, depth, z0, height, finish):
    part = (
        cq.Workplane("XY")
        .box(width, depth, height)
        .edges("|Z").fillet(P["frameRadius"])
        .translate((0, 0, z0 + height / 2))
    )
    return soft_chamfer(part, finish, P["frameChamfer"])

# 圆角锥台：两条正交斜壁带和四个精确圆锥扇区。
# 圆角中心不随高度移动，外壁和圆角均具有真实拔模斜度。
def rounded_draft(ax, ay, spec):
    z0, z1, r0, r1 = spec
    assert r0 > 0 and r1 > 0 and z1 > z0
    rail_x = (
        cq.Workplane("XZ")
        .polyline([
            (-ax-r0, z0), (ax+r0, z0),
            (ax+r1, z1), (-ax-r1, z1)
        ]).close().extrude(2 * ay)
        .translate((0, ay, 0))
    )
    rail_y = yz_prism([
        (-ay-r0, z0), (ay+r0, z0),
        (ay+r1, z1), (-ay-r1, z1)
    ], 2 * ax)
    corner = revolve_profile([
        (0, z0), (r0, z0), (r1, z1), (0, z1)
    ], 90)
    corner_shapes = []
    for angle, x, y in (
        (0, ax, ay), (90, -ax, ay),
        (180, -ax, -ay), (270, ax, -ay)
    ):
        corner_shapes.append(
            corner.rotate((0, 0, 0), (0, 0, 1), angle)
            .translate((x, y, 0)).val()
        )
    return rail_x.union(rail_y).union(
        cq.Compound.makeCompound(corner_shapes)
    )

def seam_at(z):
    return seamY + (z - ZP) * slope

# 天线镶件的搭接分界采用同方向斜面，避免形成横向倒扣。
def split_tool(end_y):
    z0 = -1.0
    z1 = ZP + 1.0
    return yz_prism([
        (seam_at(z0), z0), (end_y, z0),
        (end_y, z1), (seam_at(z1), z1)
    ], W + 10.0)

# ---------- 压铸件外形、壁厚及屏幕胶槽 ----------
outer_spec = (0.0, ZP, R - ZP * slope, R)
inner_floor_r = R - F - H * slope
inner_spec = (T, ZP, inner_floor_r, R - F)

lip_outer_r = inner_floor_r - P["g"]
lip_inner_r = lip_outer_r - B
lip_outer_spec = (
    T, T + P["lip"],
    lip_outer_r, lip_outer_r - P["lip"] * slope
)
lip_inner_spec = (
    T, T + P["lip"],
    lip_inner_r, lip_inner_r + P["lip"] * slope
)

exterior = rounded_draft(cx, cy, outer_spec)
interior = rounded_draft(cx, cy, inner_spec)
lip_outer = rounded_draft(cx, cy, lip_outer_spec)
lip_inner = rounded_draft(cx, cy, lip_inner_spec)
adhesive_lip = lip_outer.cut(lip_inner)

# 翻边内壁与内侧挡胶唇之间保留净宽3毫米的连续胶槽。
tray = exterior.cut(interior).union(adhesive_lip)
antenna_tool = split_tool(D / 2 + 10.0)
metal_tool = split_tool(-D / 2 - 10.0)
plastic_insert = tray.cut(metal_tool)
metal_tray = tray.cut(antenna_tool)

# ---------- 纵横加强筋阵列 ----------
rib_half_x = W / 2 - P["edge"]
rib_half_y = D / 2 - A - P["edge"] / 2
ncol = int((rib_half_x - B) / S)
nrow = int((rib_half_y - B) / S)
rib_xs = [i * S for i in range(-ncol, ncol + 1)]
rib_ys = [i * S for i in range(-nrow, nrow + 1)]

long_ribs = (
    cq.Workplane("XY")
    .pushPoints([(x, 0) for x in rib_xs])
    .rect(B, 2 * rib_half_y)
    .extrude(K, taper=P["angle"])
    .translate((0, 0, T))
)
cross_ribs = (
    cq.Workplane("XY")
    .pushPoints([(0, y) for y in rib_ys])
    .rect(2 * rib_half_x, B)
    .extrude(K, taper=P["angle"])
    .translate((0, 0, T))
)
rib_grid = long_ribs.union(cross_ribs)

# ---------- 两组三个转轴螺柱 ----------
# 螺柱与型芯方向平行，底孔止于主壁内表面，不穿透外观面。
stud_x = (P["stud1"], P["stud2"], P["stud3"])
stud_y = -D / 2 + P["edge"]
stud_positions = [
    (sign * x, stud_y) for sign in (-1, 1) for x in stud_x
]

U, V, pilot = P["u"], P["v"], P["p"]
bc, ic = P["bossChamfer"], P["pilotChamfer"]
shoulder_r = U - (V - bc) * slope

boss_blank = revolve_profile([
    (0, T), (U, T),
    (shoulder_r, T + V - bc),
    (shoulder_r - bc, T + V),
    (0, T + V)
])
boss_drill = revolve_profile([
    (0, T - eps), (pilot, T - eps),
    (pilot, T + V - ic),
    (pilot + ic + eps, T + V + eps),
    (0, T + V + eps)
])
boss = boss_blank.cut(boss_drill)
boss_shapes = [
    boss.translate((x, y, 0)).val() for x, y in stud_positions
]
internal_features = cq.Compound.makeCompound(
    [rib_grid.val()] + boss_shapes
)
magnesium_shell = metal_tray.union(internal_features)

# ---------- 模具尺寸及分型基准 ----------
# 模具为单腔两板概念，固定半模在下，动模及型芯在上。
step = P["frameStep"]
sprue_y = -D / 2 - P["gateLength"] - P["runnerLength"]
sprue_r = P["sprueDia"] / 2

pocket_start = seamY + P["overflowBridge"]
pocket_end = pocket_start + P["overflowLength"]
vent_end = pocket_end + P["ventLength"]

frame_w = math.ceil(max(
    P["ref"], W + P["m"]
) / step) * step
frame_d = math.ceil(max(
    P["ref"],
    D + P["m"],
    2 * (-sprue_y + sprue_r + P["sprueSeat"] + P["edgeReserve"]),
    2 * (vent_end + P["edgeReserve"])
) / step) * step

fixed_t = P["fixedThickness"]
plate_t = P["ejectPlateThickness"]
back_gap = P["ejectClearance"]
moving_t = P["l"] - fixed_t - plate_t - back_gap
assert moving_t > P["guideProjection"]

fixed_bottom = ZP - fixed_t
moving_top = ZP + moving_t
plate_bottom = moving_top + back_gap
plate_top = plate_bottom + plate_t

mount_positions = [
    (sx * (frame_w / 2 - P["mountInset"]),
     sy * (frame_d / 2 - P["mountInset"]))
    for sx in (-1, 1) for sy in (-1, 1)
]
guide_positions = [
    (sx * (frame_w / 2 - P["guideInsetX"]),
     sy * (frame_d / 2 - P["guideInsetY"]))
    for sx in (-1, 1) for sy in (-1, 1)
]
pin_positions = [
    (sx * P["pinX"], sy * P["pinY"])
    for sx in (-1, 1) for sy in (-1, 1)
]
fit = P["fit"]

def mount_holes(part, face, depth):
    return (
        part.faces(face).workplane()
        .pushPoints(mount_positions)
        .cboreHole(
            P["mountDia"], P["mountCounterDia"],
            P["mountCounterDepth"], depth + 1.0
        )
    )

def handling_slots(z0):
    return (
        cq.Workplane("XY")
        .pushPoints([
            (-frame_w / 2 + P["slotInset"], 0),
            (frame_w / 2 - P["slotInset"], 0)
        ])
        .slot2D(P["slotLength"], P["slotWidth"], 90)
        .extrude(P["slotDepth"] + eps)
        .translate((0, 0, z0))
    )

# ---------- 定模：与镁件外表面互补的真实型腔 ----------
cavity_tool = exterior.cut(antenna_tool)

fixed_die = block(
    frame_w, frame_d, fixed_bottom, fixed_t, "<Z"
)
fixed_die = mount_holes(fixed_die, "<Z", fixed_t)
fixed_die = (
    fixed_die.faces("<Z").workplane()
    .pushPoints(guide_positions)
    .cboreHole(
        2 * (P["guideR"] + fit),
        2 * (P["guideHeadR"] + fit),
        P["guideHeadHeight"], fixed_t + 1.0
    )
)
fixed_die = fixed_die.cut(handling_slots(fixed_bottom - eps))
fixed_die = fixed_die.cut(cavity_tool)

# ---------- 转轴侧扇形浇口及贯通浇套孔 ----------
gate_y0 = -D / 2 - P["gateLength"]
gate_y1 = -D / 2 + eps
gate_h = P["gateDepth"]
gate_tip = P["gateTip"]
gate_w = P["gateHalf"]
neck_w = P["gateNeckHalf"]

fan = (
    cq.Workplane("XY")
    .polyline([
        (-gate_w, gate_y1), (gate_w, gate_y1),
        (neck_w, gate_y0), (neck_w, sprue_y),
        (-neck_w, sprue_y), (-neck_w, gate_y0)
    ]).close()
    .extrude(gate_h + eps)
    .translate((0, 0, ZP - gate_h))
)

gate_slope = (gate_h - gate_tip) / (gate_y1 - gate_y0)
fan_floor_tool = yz_prism([
    (gate_y0, ZP - gate_h),
    (gate_y1 + eps, ZP - gate_tip + eps * gate_slope),
    (gate_y1 + eps, ZP - gate_h - 1.0),
    (gate_y0, ZP - gate_h - 1.0)
], 2 * gate_w + 4.0)
fan = fan.cut(fan_floor_tool)

seat = P["sprueSeat"]
so = sprue_r + seat
si = sprue_r - (fixed_t - seat) * slope
sprue = revolve_profile([
    (0, fixed_bottom - 1.0),
    (so, fixed_bottom - 1.0),
    (so, fixed_bottom + seat),
    (si + 0.8, fixed_bottom + seat),
    (si, fixed_bottom + seat + 0.8),
    (sprue_r, ZP),
    (sprue_r, ZP + eps),
    (0, ZP + eps)
]).translate((0, sprue_y, 0))
feed_tool = fan.union(sprue)

# ---------- 对侧四路溢流槽及分级排气道 ----------
# 塑料镶件区域不参与压铸。
# 在镁件平板端部设置向分型面上引的窄溢流桥。
pocket_r = P["overflowRadius"]
pocket_depth = P["overflowDepth"]
pocket_y = (pocket_start + pocket_end) / 2
overflow_pocket = rounded_draft(
    P["overflowWidth"] / 2 - pocket_r,
    P["overflowLength"] / 2 - pocket_r,
    (
        ZP - pocket_depth, ZP,
        pocket_r - pocket_depth * slope, pocket_r
    )
).translate((0, pocket_y, 0))

riser_low = T - P["bridgeDepth"]
riser_h = ZP - riser_low
riser_y0 = seam_at(riser_low) - eps - riser_h * slope
riser_y1 = seamY + P["riserThickness"]

riser = (
    cq.Workplane("XY")
    .rect(P["bridgeWidth"], riser_y1 - riser_y0)
    .extrude(riser_h, taper=P["angle"])
    .rotate((0, 0, 0), (1, 0, 0), 180)
    .translate((0, (riser_y0 + riser_y1) / 2, ZP))
)

bridge_y0 = seamY + P["riserThickness"] / 2
bridge_y1 = pocket_start + 1.0
bridge = (
    cq.Workplane("XY")
    .box(
        P["bridgeWidth"] - 1.0,
        bridge_y1 - bridge_y0,
        P["bridgeDepth"] + eps
    )
    .translate((
        0, (bridge_y0 + bridge_y1) / 2,
        ZP + (eps - P["bridgeDepth"]) / 2
    ))
)

vent = yz_prism([
    (pocket_end - 1.0, ZP - P["ventDepth"]),
    (vent_end, ZP - P["ventDepth"]),
    (vent_end, ZP - P["ventRelief"]),
    (frame_d / 2 + 1.0, ZP - P["ventRelief"]),
    (frame_d / 2 + 1.0, ZP + eps),
    (pocket_end - 1.0, ZP + eps)
], P["ventWidth"])

overflow_unit = overflow_pocket.union(bridge).union(riser).union(vent)
overflow_xs = [(i - 1.5) * P["ventPitch"] for i in range(4)]
flow_tools = cq.Compound.makeCompound(
    [feed_tool.val()] +
    [overflow_unit.translate((x, 0, 0)).val() for x in overflow_xs]
)
fixed_die = fixed_die.cut(flow_tools)

# ---------- 动模型芯 ----------
# 从内腔实体扣除挡胶唇、加强筋和螺柱。
# 保留下来的六个细圆柱形成螺柱底孔成型芯。
core = interior.cut(antenna_tool)
core = core.cut(adhesive_lip).cut(internal_features)

moving_die = block(frame_w, frame_d, ZP, moving_t, ">Z")
moving_die = mount_holes(moving_die, ">Z", moving_t)
moving_die = (
    moving_die.faces("<Z").workplane()
    .pushPoints(guide_positions)
    .cboreHole(
        2 * (P["bushR"] + fit),
        2 * (P["bushHeadR"] + fit),
        P["bushHeadHeight"], moving_t + 1.0
    )
)
moving_die = moving_die.cut(
    handling_slots(moving_top - P["slotDepth"])
)
moving_die = moving_die.union(core)

# 顶针避开筋网及螺柱，端面与铸件内底实际接触。
pin_holes = (
    cq.Workplane("XY")
    .pushPoints(pin_positions)
    .circle(P["pinR"] + fit)
    .extrude(moving_top - T + 2.0)
    .translate((0, 0, T - 1.0))
)
moving_die = moving_die.cut(pin_holes)

# ---------- 导柱和带肩导套 ----------
def shouldered_shaft(z0, z1, shaft_r, head_r, head_h, chamfer):
    return revolve_profile([
        (0, z0),
        (head_r - chamfer, z0),
        (head_r, z0 + chamfer),
        (head_r, z0 + head_h),
        (shaft_r, z0 + head_h),
        (shaft_r, z1 - chamfer),
        (shaft_r - chamfer, z1),
        (0, z1)
    ])

guide = shouldered_shaft(
    fixed_bottom, ZP + P["guideProjection"],
    P["guideR"], P["guideHeadR"],
    P["guideHeadHeight"], 0.8
)
guide_group = repeat_shape(guide, guide_positions)

bush_blank = shouldered_shaft(
    ZP, moving_top, P["bushR"], P["bushHeadR"],
    P["bushHeadHeight"], 0.6
)
bush_bore_r = P["guideR"] + fit
bush_bore = revolve_profile([
    (0, ZP - 1.0),
    (bush_bore_r + 0.8, ZP - 1.0),
    (bush_bore_r + 0.8, ZP),
    (bush_bore_r, ZP + 0.8),
    (bush_bore_r, moving_top - 0.8),
    (bush_bore_r + 0.8, moving_top),
    (bush_bore_r + 0.8, moving_top + 1.0),
    (0, moving_top + 1.0)
])
bush = bush_blank.cut(bush_bore)
bush_group = repeat_shape(bush, guide_positions)

# ---------- 顶出板、沉孔及四根顶针 ----------
plate_w = 2 * (P["pinX"] + P["ejectPlateMargin"])
plate_d = 2 * (P["pinY"] + P["ejectPlateMargin"])
eject_plate = block(plate_w, plate_d, plate_bottom, plate_t, ">Z")

eject_plate = (
    eject_plate.faces(">Z").workplane()
    .pushPoints(pin_positions)
    .cboreHole(
        2 * (P["pinR"] + fit),
        2 * (P["pinHeadR"] + fit),
        P["pinHeadHeight"], plate_t + 1.0
    )
)

plate_slots = (
    cq.Workplane("XY")
    .pushPoints([(0, -P["pinY"]), (0, P["pinY"])])
    .slot2D(P["slotLength"], P["slotWidth"])
    .extrude(P["slotDepth"] + eps)
    .translate((0, 0, plate_top - P["slotDepth"]))
)
plate_label = (
    cq.Workplane("XY")
    .rect(P["labelWidth"], P["labelDepth"])
    .extrude(P["labelRecess"] + eps)
    .translate((0, 0, plate_top - P["labelRecess"]))
)
eject_plate = eject_plate.cut(
    cq.Compound.makeCompound([plate_slots.val(), plate_label.val()])
)

pin_seat_z = plate_top - P["pinHeadHeight"]
eject_pin = revolve_profile([
    (0, T), (P["pinR"], T),
    (P["pinR"], pin_seat_z),
    (P["pinHeadR"], pin_seat_z),
    (P["pinHeadR"], plate_top - 0.6),
    (P["pinHeadR"] - 0.6, plate_top),
    (0, plate_top)
])
eject_pin_group = repeat_shape(eject_pin, pin_positions)

# ---------- 装配状态 ----------
# 合模：铸件填充实际型腔，塑件未装配。
# 开模：动模上移120毫米，顶针相对动模下行15毫米。
# 成品：省略模具，仅保留镁合金件和天线镶件。
travel = P["open"] if mode == "open" else 0.0
ejection = P["push"] if mode == "open" else 0.0
casting_travel = travel - ejection

PARTS = {}
MATERIALS = {}
DENSITIES = {}

def add_part(name, shape, material, density):
    PARTS[name] = shape
    MATERIALS[name] = material
    DENSITIES[name] = density

add_part(
    "镁合金压铸壳",
    magnesium_shell.translate((0, 0, casting_travel)).val(),
    "aluminumCast", P["mg"]
)

if mode != "closed":
    add_part(
        "天线塑料镶件",
        plastic_insert.translate((0, 0, casting_travel)).val(),
        "polymer", P["pc"]
    )

if mode != "product":
    add_part(
        "定模型腔板", fixed_die.val(),
        "steel", P["steel"]
    )
    add_part(
        "动模型芯板",
        moving_die.translate((0, 0, travel)).val(),
        "steelDark", P["steel"]
    )
    add_part(
        "导柱组", guide_group,
        "steel", P["steel"]
    )
    add_part(
        "导套组", bush_group.translate((0, 0, travel)),
        "steel", P["steel"]
    )
    add_part(
        "顶针组", eject_pin_group.translate((0, 0, casting_travel)),
        "steel", P["steel"]
    )
    add_part(
        "顶出板",
        eject_plate.translate((0, 0, casting_travel)).val(),
        "steelDark", P["steel"]
    )

result = cq.Compound.makeCompound(list(PARTS.values()))

# ---------- 成品净用料计算 ----------
# 服务器按实体分别核算装配体积和质量。
# 此处额外按几何截面积分计算不含模具的产品净用料。
# 圆角半径和切分边界均随高度线性变化，截面积为二次式。
def band_volume(spec, metal_side):
    z0, z1, r0, r1 = spec
    def section(frac):
        z = z0 + (z1 - z0) * frac
        r = r0 + (r1 - r0) * frac
        width = 2 * (cx + r)
        side = seam_at(z) if metal_side else -seam_at(z)
        depth = cy + r + side
        return width * depth - 2 * (1 - math.pi / 4) * r * r
    return (z1 - z0) * (
        section(0.0) + 4 * section(0.5) + section(1.0)
    ) / 6

def tray_volume(metal_side):
    return (
        band_volume(outer_spec, metal_side)
        - band_volume(inner_spec, metal_side)
        + band_volume(lip_outer_spec, metal_side)
        - band_volume(lip_inner_spec, metal_side)
    )

def rib_section(z):
    width = B - 2 * z * slope
    nx, ny = len(rib_xs), len(rib_ys)
    return (
        nx * width * (2 * rib_half_y - 2 * z * slope)
        + ny * width * (2 * rib_half_x - 2 * z * slope)
        - nx * ny * width * width
    )

rib_volume = K * (
    rib_section(0.0) + 4 * rib_section(K / 2) + rib_section(K)
) / 6

def frustum_volume(height, r0, r1):
    return math.pi * height * (r0*r0 + r0*r1 + r1*r1) / 3

single_boss_volume = (
    frustum_volume(V - bc, U, shoulder_r)
    + frustum_volume(bc, shoulder_r, shoulder_r - bc)
    - math.pi * pilot * pilot * (V - ic)
    - frustum_volume(ic, pilot, pilot + ic)
)

mg_volume = (
    tray_volume(True) + rib_volume
    + len(stud_positions) * single_boss_volume
)
pc_volume = tray_volume(False)
mg_mass = mg_volume * P["mg"] / 1000
pc_mass = pc_volume * P["pc"] / 1000
net_mass = mg_mass + pc_mass

# ---------- 单腔压铸工程估算 ----------
# 镁件投影不计后装天线件；浇排附加面积采用给定放大系数。
full_projection = W * D - (4 - math.pi) * R * R
mg_projection = W * (D - A) - 2 * (1 - math.pi / 4) * R * R
effective_projection = mg_projection * P["q"] * P["cavities"]
clamp_kn = effective_projection * P["mpa"] * P["sf"] / 1000
clamp_tf = clamp_kn / 9.80665

shots_per_shift = math.floor(
    P["hours"] * 3600 * P["eff"] / P["cycle"]
)
pieces_per_shift = shots_per_shift * P["cavities"]

# 浇排料按镁件净质量的35%估算，其中40%回用抵扣新料。
runner_mass = mg_mass * P["run"]
fresh_mass = mg_mass + runner_mass * (1 - P["re"])
material_cost = fresh_mass / 1000 * P["price"]
closed_stack = fixed_t + moving_t + back_gap + plate_t

METRICS = [
    {
        "label": "成品净质量",
        "value": round(net_mass, 2),
        "unit": "g",
        "note": (
            f"截面积分计算：镁合金{mg_mass:.2f}克，"
            f"天线镶件{pc_mass:.2f}克；不含模具、胶及涂层"
        )
    },
    {
        "label": "镁件投影面积",
        "value": round(mg_projection / 100, 2),
        "unit": "cm²",
        "note": (
            f"完整顶盖投影{full_projection/100:.2f}平方厘米；"
            f"计入浇排系数{P['q']:.2f}后锁模计算面积"
            f"{effective_projection/100:.2f}平方厘米"
        )
    },
    {
        "label": "估算锁模力",
        "value": round(clamp_kn, 2),
        "unit": "kN",
        "note": (
            f"比压{P['mpa']:.0f}兆帕，安全系数{P['sf']:.1f}，"
            f"约{clamp_tf:.1f}吨力；合模模架约"
            f"{frame_w:.0f}×{frame_d:.0f}×{closed_stack:.0f}毫米"
        )
    },
    {
        "label": "单班估算产量",
        "value": round(float(pieces_per_shift), 2),
        "unit": "件/班",
        "note": (
            f"单腔每模{P['cycle']:.0f}秒，"
            f"每班{P['hours']:.0f}小时，设备综合效率"
            f"{P['eff']*100:.0f}%；周期未经凝固分析验证"
        )
    },
    {
        "label": "单件镁料成本",
        "value": round(material_cost, 3),
        "unit": "元/件",
        "note": (
            f"镁料{P['price']*1000:.0f}元/吨，"
            f"浇排料占净重{P['run']*100:.0f}%，"
            f"回用{P['re']*100:.0f}%，折算新料{fresh_mass:.2f}克；"
            "不含塑件、加工及模具摊销"
        )
    }
]
