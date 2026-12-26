import cadquery as cq
import math

P = {
    "L": 320.0, "W": 180.0, "H": 12.0,
    "n": 6, "w": 10.0, "d": 6.0, "t": 1.5,
    "p": 28.0, "e": 24.0, "D": 12.0,
    "cr": 4.0, "bottomChamfer": 0.45, "topChamfer": 0.20,
    "hole": 3.2, "holeAllowance": 0.1, "inset": 10.0,
    "pad": 4.8, "padHeight": 1.0, "padChamfer": 0.2,
    "nut": 7.0, "nutHeight": 2.0, "nutChamfer": 0.25,
    "boltDia": 6.0, "boltChamfer": 0.35,
    "collarR": 3.8, "collarClearance": 0.1, "cboreDepth": 0.45,
    "tagLength": 42.0, "tagHeight": 7.0,
    "tagThickness": 0.6, "tagRadius": 0.2,
    "tagPocket": 0.3, "tagClearance": 0.1,
    "flangeR": 10.0, "flangeLength": 4.0,
    "shoulderR": 9.0, "shoulderX": 5.0,
    "neckR": 8.0, "neckEnd": 10.0,
    "threadR": 8.6, "threadEnd": 19.0,
    "tipR": 7.6, "portLength": 20.0,
    "boreChamfer": 0.6, "portInsert": 3.0,
    "insertWall": 1.5, "transitionLength": 1.5,
    "seal": 8.2, "wire": 0.85,
    "sealX": 6.5, "sealGrooveWidth": 1.9,
    "aluminumDensity": 2.70, "steelDensity": 7.90,
    "rubberDensity": 1.15,
    "fluid": "50%乙二醇水溶液",
    "T": 25.0, "Q": 8.0, "F": 2000.0,
    "k": 200.0, "K": 1.5,
    "rho": 1069.0, "cp": 3280.0,
    "mu": 0.0034, "kf": 0.38, "Pr": 29.0,
    "decay": 20.0, "mapStep": 1.0,
    "ramp": "1d4ed8 06b6d4 22c55e facc15 dc2626",
    "epsilon": 0.1
}

NAME = "六道串联电池水冷板"
DENSITY = P["aluminumDensity"]

L, W, H = P["L"], P["W"], P["H"]
n, w, d = int(P["n"]), P["w"], P["d"]
X, Y, Z = L / 2, W / 2, H / 2
R = P["p"] / 2
A = X - P["e"]
B = (n - 1) * R
zt = Z - P["t"]
zf = zt - d
zc = (zt + zf) / 2
eps = P["epsilon"]
q = P["D"] / 2
insert = P["portInsert"]
iw = P["insertWall"]
land = P["transitionLength"]

assert n >= 2 and n % 2 == 0
assert R > w / 2
assert X - A - R - w / 2 >= P["t"]
assert Y - B - w / 2 >= P["t"]
assert zf + Z - iw >= P["t"]
assert math.hypot(w / 2, d / 2) < q
assert P["cboreDepth"] < P["t"]
assert P["Q"] > 0 and P["F"] > 0

# 坐标换算：原可视化坐标(x,y,z)对应工程坐标(x,-z,y)。
# 进口位于右侧正Y端，出口位于右侧负Y端。
mount_x = X - P["inset"]
mount_y = Y - P["inset"]
mounts = [
    (sx * mount_x, -sz * mount_y)
    for sx in (-1, 1) for sz in (-1, 1)
]
hole_d = 2 * (P["hole"] + P["holeAllowance"])
seat_r = P["collarR"] + P["collarClearance"]


def edge_break(wp, selector, size):
    for c in (size, size / 2, size / 4):
        try:
            return wp.faces(selector).edges("not %CIRCLE").chamfer(c)
        except Exception:
            continue
    return wp.faces(selector).edges("|X").chamfer(size / 8)


def plate(z0, z1):
    return (
        cq.Workplane("XY")
        .box(L, W, z1 - z0)
        .edges("|Z").fillet(P["cr"])
        .translate((0, 0, (z0 + z1) / 2))
    )


def turned_z(profile):
    return (
        cq.Workplane("XZ")
        .polyline(profile).close()
        .revolve(360, (0, 0), (0, 1))
    )


# 底板、贯通式机加工流道层、钎焊上盖。
# 三层接合面分别位于Z=-1.5及Z=4.5。
bottom = edge_break(plate(-Z, zf), "<Z", P["bottomChamfer"])
core = plate(zf, zt)
cover = edge_break(plate(zt, Z), ">Z", P["topChamfer"])

bottom = (
    bottom.faces(">Z").workplane()
    .pushPoints(mounts).hole(hole_d, zf + Z + eps)
)
core = (
    core.faces(">Z").workplane()
    .pushPoints(mounts).hole(hole_d, d + eps)
)
cover = (
    cover.faces(">Z").workplane()
    .pushPoints(mounts)
    .cboreHole(hole_d, 2 * seat_r, P["cboreDepth"], P["t"] + eps)
)

# 建立精确中心线，同时供流道布尔工具、流阻模型及温度场共用。
# 每条直段记录起终点、方向和累计弧长；回弯使用真实半圆。
runs = []
bends = []
S = 0.0
for i in range(n):
    direction = -1 if i % 2 == 0 else 1
    yc = B - i * P["p"]
    xa = -direction * (X if i == 0 else A)
    xb = direction * (X if i == n - 1 else A)
    runs.append((xa, xb, yc, direction, S))
    S += abs(xb - xa)
    if i < n - 1:
        bends.append((xb, yc - R, direction, S))
        S += math.pi * R

# 矩形截面环形回弯，不使用多边形逼近圆弧。
turn_proto = (
    cq.Workplane("XZ")
    .polyline([
        (R - w / 2, zf - eps),
        (R + w / 2, zf - eps),
        (R + w / 2, zt + eps),
        (R - w / 2, zt + eps)
    ]).close()
    .revolve(180, (0, 0), (0, 1))
)

for i, run in enumerate(runs):
    xa, xb, yc, direction, s0 = run
    xmin = min(xa, xb)
    xmax = max(xa, xb)
    if i == 0 or i == n - 1:
        xmax += eps
    straight = (
        cq.Workplane("XY")
        .box(xmax - xmin, w, d + 2 * eps)
        .translate(((xmin + xmax) / 2, yc, zc))
    )
    if i == 0:
        channel_tool = straight
    else:
        channel_tool = channel_tool.union(straight)
    if i < n - 1:
        bx, by, side, sb = bends[i]
        arc = (
            turn_proto
            .rotate((0, 0, 0), (0, 0, 1), -90 * side)
            .translate((bx, by, 0))
        )
        channel_tool = channel_tool.union(arc)

# 接头插座：在两个流道端部增加3毫米深的承插槽。
# 插入段为U形，装配后有效通流截面仍为10×6毫米。
socket_tools = []
for yc in (B, -B):
    socket_tools.append(
        cq.Solid.makeBox(
            insert + eps,
            w + 2 * iw,
            d + iw + eps,
            cq.Vector(X - insert, yc - w / 2 - iw, zf - iw)
        )
    )

# 前侧铭牌沉槽，原可视化模型的正Z对应此处负Y。
tag_recess = (
    cq.Workplane("XY")
    .box(
        P["tagLength"] + 2 * P["tagClearance"],
        P["tagPocket"] + eps,
        P["tagHeight"] + 2 * P["tagClearance"]
    )
    .edges("|Y").fillet(P["tagRadius"] + P["tagClearance"])
    .translate((0, -Y + (P["tagPocket"] - eps) / 2, 0))
)

bottom_tools = cq.Compound.makeCompound(
    socket_tools + [tag_recess.val()]
)
bottom = bottom.cut(bottom_tools)

channel_tool = channel_tool.union(
    cq.Compound.makeCompound(socket_tools)
)
core_tools = cq.Compound.makeCompound([
    channel_tool.val(), tag_recess.val()
])
core = core.cut(core_tools)

# 接头外形采用轴向精确旋转截面。
# 保留原模型的法兰、收颈、密封槽、螺纹包络及端部内外倒角。
# 接口根部由矩形窗口过渡到直径12毫米圆孔，
# 避免圆孔高于薄板上壁导致的贯穿泄漏。
g1 = P["sealX"] - P["sealGrooveWidth"] / 2
g2 = P["sealX"] + P["sealGrooveWidth"] / 2
groove_r = P["seal"] - P["wire"]

assert q < groove_r < P["neckR"]
assert P["shoulderX"] < g1 < g2 < P["neckEnd"]

port_profile = [
    (0, 0),
    (0, P["flangeR"]),
    (P["flangeLength"], P["flangeR"]),
    (P["shoulderX"], P["shoulderR"]),
    (P["shoulderX"], P["neckR"]),
    (g1, P["neckR"]),
    (g1, groove_r),
    (g2, groove_r),
    (g2, P["neckR"]),
    (P["neckEnd"], P["neckR"]),
    (P["neckEnd"], P["threadR"]),
    (P["threadEnd"], P["threadR"]),
    (P["portLength"], P["tipR"]),
    (P["portLength"], q + P["boreChamfer"]),
    (P["portLength"] - P["boreChamfer"], q),
    (land, q),
    (land, 0)
]

port_body = (
    cq.Workplane("XY")
    .polyline(port_profile).close()
    .revolve(360, (0, 0), (1, 0))
)

insert_blank = (
    cq.Workplane("XY")
    .box(insert + eps, w + 2 * iw, d + iw)
    .translate(((eps - insert) / 2, 0, -iw / 2))
)
port_window = (
    cq.Workplane("XY")
    .box(insert + land + 2 * eps, w, d)
    .translate(((land - insert) / 2, 0, 0))
)
port_master = port_body.union(insert_blank).cut(port_window)

inlet = port_master.translate((X, B, zc))
outlet = port_master.translate((X, -B, zc))

inlet_seal = cq.Solid.makeTorus(
    P["seal"], P["wire"],
    cq.Vector(X + P["sealX"], B, zc),
    cq.Vector(1, 0, 0)
)
outlet_seal = cq.Solid.makeTorus(
    P["seal"], P["wire"],
    cq.Vector(X + P["sealX"], -B, zc),
    cq.Vector(1, 0, 0)
)

# 四套安装紧固件：带定位肩的六角螺栓及双侧倒角垫圈。
# 定位肩坐入上盖沉孔，螺杆穿过三层板，末端与底面齐平。
washer_inner = seat_r
washer_outer = P["pad"]
washer_top = Z + P["padHeight"]
wc = P["padChamfer"]

assert washer_outer - washer_inner > 2 * wc

washer_master = turned_z([
    (washer_inner + wc, Z),
    (washer_outer - wc, Z),
    (washer_outer, Z + wc),
    (washer_outer, washer_top - wc),
    (washer_outer - wc, washer_top),
    (washer_inner + wc, washer_top),
    (washer_inner, washer_top - wc),
    (washer_inner, Z + wc)
])

shaft_r = P["boltDia"] / 2
seat_z = Z - P["cboreDepth"]
stem = turned_z([
    (0, -Z),
    (shaft_r - P["boltChamfer"], -Z),
    (shaft_r, -Z + P["boltChamfer"]),
    (shaft_r, seat_z),
    (P["collarR"], seat_z),
    (P["collarR"], washer_top),
    (0, washer_top)
])

hex_head = (
    cq.Workplane("XY")
    .polygon(6, 2 * P["nut"])
    .extrude(P["nutHeight"])
    .translate((0, 0, washer_top))
)
hex_head = edge_break(hex_head, ">Z", P["nutChamfer"])
bolt_master = stem.union(hex_head)

washers = cq.Compound.makeCompound([
    washer_master.val().translate((x, y, 0))
    for x, y in mounts
])
bolts = cq.Compound.makeCompound([
    bolt_master.val().translate((x, y, 0))
    for x, y in mounts
])

# 铭牌可见厚度0.6毫米，背面另嵌入板体0.3毫米。
tag = (
    cq.Workplane("XY")
    .box(
        P["tagLength"],
        P["tagThickness"] + P["tagPocket"],
        P["tagHeight"]
    )
    .edges().fillet(P["tagRadius"])
    .translate((
        0,
        -Y + (P["tagPocket"] - P["tagThickness"]) / 2,
        0
    ))
)

# 工程实体仅包含实际固体零部件。
# 冷却液、温度色层和图例不计入干质量或实体体积。
PARTS = {
    "铝合金底板": bottom.val(),
    "蛇形流道层": core.val(),
    "钎焊上盖": cover.val(),
    "进液管接头": inlet.val(),
    "出液管接头": outlet.val(),
    "进口密封圈": inlet_seal,
    "出口密封圈": outlet_seal,
    "安装垫圈组": washers,
    "六角螺栓组": bolts,
    "侧面铭牌": tag.val()
}

MATERIALS = {
    "铝合金底板": "aluminum",
    "蛇形流道层": "aluminum",
    "钎焊上盖": "aluminum",
    "进液管接头": "steel",
    "出液管接头": "steel",
    "进口密封圈": "rubber",
    "出口密封圈": "rubber",
    "安装垫圈组": "steelDark",
    "六角螺栓组": "steel",
    "侧面铭牌": "steelDark"
}

DENSITIES = {
    "铝合金底板": P["aluminumDensity"],
    "蛇形流道层": P["aluminumDensity"],
    "钎焊上盖": P["aluminumDensity"],
    "进液管接头": P["steelDensity"],
    "出液管接头": P["steelDensity"],
    "进口密封圈": P["rubberDensity"],
    "出口密封圈": P["rubberDensity"],
    "安装垫圈组": P["steelDensity"],
    "六角螺栓组": P["steelDensity"],
    "侧面铭牌": P["steelDensity"]
}

result = cq.Compound.makeCompound(list(PARTS.values()))

# ------------------------------------------------------------
# 稳态一维热流估算
# ------------------------------------------------------------
# 几何尺寸由毫米转换为米，流量由升每分钟转换为立方米每秒。
# 六道流道串联，各段通过全部流量，不按流道数量分流。
# 假设物性恒定、不可压缩、全部输入热量进入冷却液。
rho = P["rho"]
cp = P["cp"]
mu = P["mu"]
kf = P["kf"]
Pr = P["Pr"]

flow = P["Q"] / 60000.0
mass_flow = rho * flow
length_m = S / 1000.0
area = w * d / 1.0e6
perimeter = 2 * (w + d) / 1000.0
Dh = 4 * area / perimeter
velocity = flow / area
Re = rho * velocity * Dh / mu

delta_T = P["F"] / (mass_flow * cp)
Tout = P["T"] + delta_T

# 与可视化模型保持相同的经验关联式。
# 当前雷诺数低于充分发展湍流换热关联式的常用适用下限，
# 因而换热系数是外推估值，不作为热设计保证值。
if Re < 2300:
    Nu = 4.0
    friction = 64.0 / Re
    correlation_note = "层流近似，未修正矩形截面及热入口段"
elif Re < 10000:
    Nu = 0.023 * Re ** 0.8 * Pr ** 0.4
    friction = 0.316 * Re ** (-0.25)
    correlation_note = "低雷诺数湍流关联式外推，换热系数不确定性较大"
else:
    Nu = 0.023 * Re ** 0.8 * Pr ** 0.4
    friction = 0.316 * Re ** (-0.25)
    correlation_note = "光滑流道充分发展湍流近似"

h_conv = Nu * kf / Dh
heated_area = L * W / 1.0e6
surface_flux = P["F"] / heated_area
wetted_area = perimeter * length_m
effective_flux = P["F"] / wetted_area

# 上表面总热量均匀输入，集总模型将其等效分配至全部湿周。
# 对流热阻及上壁厚度方向导热热阻串联。
# 未求解铝板平面内的二维热扩散。
film_rise = effective_flux / h_conv
metal_rise = effective_flux * (P["t"] / 1000.0) / P["k"]
wall_rise = film_rise + metal_rise
Tmax = Tout + wall_rise

# 沿程摩擦包含圆弧中心线长度，回弯另计附加局部损失。
# 每个回弯采用K=1.5，两个接口合计采用K=1.5。
dynamic_kpa = rho * velocity ** 2 / 2000.0
port_area = math.pi * (P["D"] / 2000.0) ** 2
port_velocity = flow / port_area
dp_friction = friction * length_m / Dh * dynamic_kpa
dp_bends = P["K"] * (n - 1) * dynamic_kpa
dp_ports = P["K"] * rho * port_velocity ** 2 / 2000.0
dp_channel = dp_friction + dp_bends
dp_total = dp_channel + dp_ports

METRICS = [
    {
        "label": "出口冷却液温度",
        "value": round(Tout, 2),
        "unit": "°C",
        "note": (
            f"{P['fluid']}，{P['Q']:g} L/min，入口{P['T']:g} °C，"
            f"吸热{P['F'] / 1000:g} kW，温升{delta_T:.2f} K"
        )
    },
    {
        "label": "最高上壁温度",
        "value": round(Tmax, 2),
        "unit": "°C",
        "note": (
            f"一维出口端估值；对流温差{film_rise:.2f} K，"
            f"壁厚导热温差{metal_rise:.2f} K，不代表真实局部峰值"
        )
    },
    {
        "label": "总压降",
        "value": round(dp_total, 2),
        "unit": "kPa",
        "note": (
            f"沿程{dp_friction:.2f}＋{n - 1}个回弯{dp_bends:.2f}"
            f"＝{dp_channel:.2f} kPa；另含接口{dp_ports:.2f} kPa"
        )
    },
    {
        "label": "雷诺数",
        "value": round(Re, 2),
        "unit": "",
        "note": (
            f"六道串联，流速{velocity:.3f} m/s，"
            f"水力直径{Dh * 1000:.2f} mm，流路长{length_m:.3f} m"
        )
    },
    {
        "label": "对流换热系数",
        "value": round(h_conv, 2),
        "unit": "W/(m²·K)",
        "note": (
            f"截面平均估值，Nu={Nu:.2f}；{correlation_note}，"
            "仅供方案初筛，需试验或CFD复核"
        )
    }
]

# ------------------------------------------------------------
# 独立的液温与上壁温度伪彩栅格
# ------------------------------------------------------------
# 两幅图使用统一蓝、青、绿、黄、红色标。
# 栅格从工程坐标左上角(-X,+Y)向右、向下排列。
# 每个有效像素保存(摄氏温度,R,G,B)，无实体或流体处为None。
# 温度栅格仅为后处理数据，不以额外实体覆盖盖板或填充流道。

palette = [
    tuple(int(code[j:j + 2], 16) for j in (0, 2, 4))
    for code in P["ramp"].split()
]


def to_linear(c):
    u = c / 255.0
    if u <= 0.04045:
        return u / 12.92
    return ((u + 0.055) / 1.055) ** 2.4


def to_srgb(c):
    if c <= 0.0031308:
        u = 12.92 * c
    else:
        u = 1.055 * c ** (1.0 / 2.4) - 0.055
    return int(round(255.0 * max(0.0, min(1.0, u))))


linear_palette = [
    tuple(to_linear(c) for c in rgb) for rgb in palette
]


def temperature_color(temp):
    u = (temp - P["T"]) / (Tmax - P["T"])
    u = max(0.0, min(1.0, u)) * (len(linear_palette) - 1)
    j = min(len(linear_palette) - 2, int(math.floor(u)))
    f = u - j
    c0 = linear_palette[j]
    c1 = linear_palette[j + 1]
    return tuple(
        to_srgb(c0[k] * (1.0 - f) + c1[k] * f)
        for k in range(3)
    )


def thermal_pixel(temp):
    if temp is None:
        return None
    return (round(temp, 3),) + temperature_color(temp)


def nearest_station(x, y):
    # 求点到六条直线段、五个精确半圆的最近距离及累计流路位置。
    best2 = float("inf")
    station = 0.0
    for xa, xb, yc, direction, s0 in runs:
        u = max(0.0, min(abs(xb - xa), direction * (x - xa)))
        xp = xa + direction * u
        dist2 = (x - xp) ** 2 + (y - yc) ** 2
        if dist2 < best2:
            best2 = dist2
            station = s0 + u
    for bx, by, side, s0 in bends:
        dx = side * (x - bx)
        if dx > 0:
            dy = y - by
            radius = math.hypot(dx, dy)
            dist2 = (radius - R) ** 2
            if dist2 < best2:
                best2 = dist2
                station = s0 + R * math.atan2(dx, dy)
    return math.sqrt(best2), max(0.0, min(S, station))


def sample_temperatures(x, y):
    # 接头内液体近似保持相应进出口温度。
    if x > X:
        half_width = w / 2 if x < X + land else q
        if x <= X + P["portLength"] and abs(abs(y) - B) <= half_width:
            return (P["T"] if y > 0 else Tout), None
        return None, None

    if abs(x) > X or abs(y) > Y:
        return None, None

    dx_corner = max(0.0, abs(x) - (X - P["cr"]))
    dy_corner = max(0.0, abs(y) - (Y - P["cr"]))
    if dx_corner ** 2 + dy_corner ** 2 > P["cr"] ** 2:
        return None, None

    dist, station = nearest_station(x, y)
    liquid_temp = P["T"] + delta_T * station / S
    fluid_value = liquid_temp if dist <= w / 2 else None

    if (abs(x) - mount_x) ** 2 + (abs(y) - mount_y) ** 2 < seat_r ** 2:
        return fluid_value, None

    # 与可视化轨保持一致的经验衰减，仅用于上壁云图插值。
    # 该衰减不是二维导热方程的数值解。
    attenuation = math.exp(-max(0.0, dist - w / 2) / P["decay"])
    wall_value = P["T"] + (delta_T * station / S + wall_rise) * attenuation
    return fluid_value, wall_value


step = P["mapStep"]
nx = int(round((L + P["portLength"]) / step)) + 1
ny = int(round(W / step)) + 1
fluid_grid = []
wall_grid = []

for j in range(ny):
    y = Y - j * step
    fluid_row = []
    wall_row = []
    for i in range(nx):
        x = -X + i * step
        fluid_temp, wall_temp = sample_temperatures(x, y)
        fluid_row.append(thermal_pixel(fluid_temp))
        wall_row.append(thermal_pixel(wall_temp))
    fluid_grid.append(fluid_row)
    wall_grid.append(wall_row)

TEMPERATURE_MAPS = {
    "originXY_mm": (-X, Y),
    "stepXY_mm": (step, -step),
    "columns": nx,
    "rows": ny,
    "temperatureUnit": "°C",
    "pixelFormat": "温度,R,G,B",
    "range_C": (P["T"], round(Tmax, 3)),
    "paletteRGB": palette,
    "fluidZ_mm": zc,
    "wallZ_mm": Z,
    "fluid": fluid_grid,
    "wall": wall_grid,
    "note": "液温按流路弧长线性升高；壁温为湿周集总热阻与距离衰减插值"
}

# 额外保存沿流路的离散热状态，供纵向温升曲线使用。
FLOW_PROFILE = [
    {
        "station_mm": round(station, 3),
        "fluidTemperature_C": round(P["T"] + delta_T * station / S, 3),
        "wallTemperature_C": round(
            P["T"] + delta_T * station / S + wall_rise, 3
        )
    }
    for station in [S * i / 100.0 for i in range(101)]
]

MODEL_SCOPE = {
    "method": "稳态一维能量守恒、等效热阻、光滑流道摩擦及经验局部损失",
    "assumptions": "恒定物性、均匀热输入、无环境散热、串联流量恒定",
    "surfaceHeatFlux_W_m2": round(surface_flux, 3),
    "effectiveWettedFlux_W_m2": round(effective_flux, 3),
    "wettedArea_m2": round(wetted_area, 6),
    "frictionFactor": round(friction, 6),
    "channelPressureDrop_kPa": round(dp_channel, 3),
    "limitations": "未解析弯道二次流、速度场、热入口效应、板内横向导热及局部热点",
    "applicability": "适合流量、工质和流道方案初筛，不替代三维共轭传热仿真及实测验证"
}
