import cadquery as cq
import math

# 几何尺寸单位 mm；热流计算采用国际单位制
P = {
    "L": 320.0,
    "W": 180.0,
    "H": 12.0,
    "n": 6,
    "w": 10.0,
    "d": 6.0,
    "t": 1.5,
    "p": 28.0,
    "e": 24.0,
    "D": 12.0,
    "cr": 4.0,
    "hole": 3.2,
    "holeAllowance": 0.1,
    "inset": 10.0,
    "counterD": 11.0,
    "counterDepth": 2.5,
    "baseChamfer": 0.6,
    "lidChamfer": 0.25,
    "tagL": 42.0,
    "tagW": 7.0,
    "tagR": 0.6,
    "tagDepth": 0.2,
    "flangeR": 10.0,
    "flangeLength": 4.0,
    "shoulderR": 9.0,
    "shoulderEnd": 5.0,
    "neckR": 8.0,
    "neckEnd": 10.0,
    "landR": 8.6,
    "tipR": 7.6,
    "portLength": 20.0,
    "portInsert": 4.0,
    "transitionLength": 3.0,
    "boreChamfer": 0.5,
    "seal": 8.2,
    "wire": 0.85,
    "sealPosition": 13.0,
    "sealGrooveWidth": 2.1,
    "decay": 20.0,
    "T": 25.0,
    "Q": 8.0,
    "F": 2000.0,
    "k": 200.0,
    "K": 1.5,
    "fluidDensity": 1069.0,
    "fluidCp": 3280.0,
    "fluidViscosity": 0.0034,
    "fluidConductivity": 0.38,
    "fluidPr": 29.0,
    "aluminumDensity": 2.70,
    "rubberDensity": 1.20,
    "mapStep": 1.0,
    "toolOverlap": 0.1
}

NAME = "六道串联电池水冷板"
DENSITY = P["aluminumDensity"]

L, W, H = P["L"], P["W"], P["H"]
n = int(P["n"])
w, d, t = P["w"], P["d"], P["t"]
pitch = P["p"]
rb = pitch / 2.0
tx = L / 2.0 - P["e"]
eps = P["toolOverlap"]

# 板底为 Z=0，受热上表面为 Z=H
# 上盖厚 1.5，流道深 6，底部剩余厚度 4.5
base_h = H - t
floor_z = base_h - d
flow_z = floor_z + d / 2.0
left_x = -L / 2.0
ys = [(i - (n - 1) / 2.0) * pitch for i in range(n)]

assert n >= 2 and n % 2 == 0
assert floor_z >= t
assert pitch - w >= t
assert P["e"] - rb - w / 2.0 >= t
assert W / 2.0 - abs(ys[0]) - w / 2.0 >= t
assert P["D"] >= math.hypot(w, d)
assert P["seal"] - P["wire"] > P["D"] / 2.0
assert P["counterDepth"] < floor_z

# --------------------------------------------------
# 共用流道中心线定义：实体与热流估算使用同一组路径
# 每条记录包括起止位置、方向及累计中心线长度
# --------------------------------------------------
runs = []
turns = []
path_length = 0.0

for i, yy in enumerate(ys):
    direction = 1 if i % 2 == 0 else -1
    xmin = left_x if i in (0, n - 1) else -tx
    runs.append((xmin, tx, yy, direction, path_length))
    path_length += tx - xmin

    if i < n - 1:
        xc = direction * tx
        yc = (ys[i] + ys[i + 1]) / 2.0
        turns.append((xc, yc, direction, path_length))
        path_length += math.pi * rb


def soft_chamfer(part, face_selector, edge_selector, size):
    for c in (size, size * 0.5, size * 0.25):
        try:
            return part.faces(face_selector).edges(edge_selector).chamfer(c)
        except Exception:
            continue
    return part


def rounded_plate(z0, height, face_selector, chamfer):
    plate = (
        cq.Workplane("XY")
        .box(L, W, height)
        .edges("|Z")
        .fillet(P["cr"])
        .translate((0, 0, z0 + height / 2.0))
    )
    return soft_chamfer(plate, face_selector, "not %CIRCLE", chamfer)


# --------------------------------------------------
# 基板与薄盖：真实圆角、边缘倒角、四角安装孔
# 安装通孔采用 M6 常规装配间隙，沉台位于背面
# --------------------------------------------------
mount_points = [
    (sx * (L / 2.0 - P["inset"]), sy * (W / 2.0 - P["inset"]))
    for sx in (-1, 1)
    for sy in (-1, 1)
]
mount_d = 2.0 * (P["hole"] + P["holeAllowance"])

base = rounded_plate(0.0, base_h, "<Z", P["baseChamfer"])
lid = rounded_plate(base_h, t, ">Z", P["lidChamfer"])

base = (
    base.faces("<Z")
    .workplane()
    .pushPoints(mount_points)
    .cboreHole(mount_d, P["counterD"], P["counterDepth"])
)

lid = (
    lid.faces(">Z")
    .workplane()
    .pushPoints(mount_points)
    .hole(mount_d)
)

# 背面圆角铭牌凹区，不破坏受热面
tag_tool = (
    cq.Workplane("XY")
    .rect(P["tagL"], P["tagW"])
    .extrude(P["tagDepth"] + eps)
    .edges("|Z")
    .fillet(P["tagR"])
    .translate((0, 0, -eps))
)
base = base.cut(tag_tool)

# --------------------------------------------------
# 流道工具体：六条矩形直道与五个真实半圆回弯
# 回弯采用矩形截面旋转成形，内外半径分别为 9、19
# --------------------------------------------------
def straight_tool(run):
    xmin, xmax, yy, direction, s0 = run
    x0 = xmin - eps if xmin == left_x else xmin
    return (
        cq.Workplane("XY")
        .box(xmax - x0, w, d + eps)
        .translate((
            (x0 + xmax) / 2.0,
            yy,
            floor_z + (d + eps) / 2.0
        ))
    )


half_turn = (
    cq.Workplane("XZ")
    .polyline([
        (rb - w / 2.0, floor_z),
        (rb + w / 2.0, floor_z),
        (rb + w / 2.0, base_h + eps),
        (rb - w / 2.0, base_h + eps)
    ])
    .close()
    .revolve(180.0, (0, 0), (0, 1))
)

channel_tool = straight_tool(runs[0])

for i, turn in enumerate(turns):
    xc, yc, direction, s0 = turn
    bend = (
        half_turn
        .rotate((0, 0, 0), (0, 0, 1), -90.0 * direction)
        .translate((xc, yc, 0))
    )
    channel_tool = channel_tool.union(bend)
    channel_tool = channel_tool.union(straight_tool(runs[i + 1]))

# 接头采用开顶式插舌，与上盖共同封闭矩形过渡通道。
# 插舌进入基板 4 mm，避免直径 12 的圆孔切穿薄盖。
insert = P["portInsert"]
socket_w = w + 2.0 * t
socket_h = d + t

for yy in (ys[0], ys[-1]):
    socket_tool = cq.Solid.makeBox(
        insert + eps,
        socket_w,
        socket_h + eps,
        cq.Vector(
            left_x - eps,
            yy - socket_w / 2.0,
            floor_z - t
        )
    )
    channel_tool = channel_tool.union(socket_tool)

base = base.cut(channel_tool)

# --------------------------------------------------
# 中空接头：旋转阶梯外形、密封槽、端部倒角、真实通孔
# 局部坐标原点为板端面中心，外伸方向为负 X
# --------------------------------------------------
def make_port():
    length = P["portLength"]
    flange_r = P["flangeR"]
    flange_l = P["flangeLength"]
    shoulder_r = P["shoulderR"]
    shoulder_end = P["shoulderEnd"]
    neck_r = P["neckR"]
    neck_end = P["neckEnd"]
    land_r = P["landR"]

    groove_a = P["sealPosition"] - P["sealGrooveWidth"] / 2.0
    groove_b = P["sealPosition"] + P["sealGrooveWidth"] / 2.0
    groove_r = P["seal"] - P["wire"]

    assert neck_end < groove_a < groove_b < length - 1.0

    outer_profile = [
        (0.0, 0.0),
        (0.0, flange_r),
        (-flange_l, flange_r),
        (-shoulder_end, shoulder_r),
        (-shoulder_end, neck_r),
        (-neck_end, neck_r),
        (-neck_end, land_r),
        (-groove_a, land_r),
        (-groove_a, groove_r),
        (-groove_b, groove_r),
        (-groove_b, land_r),
        (-length, land_r),
        (-length, 0.0)
    ]

    outer = (
        cq.Workplane("XY")
        .polyline(outer_profile)
        .close()
        .revolve(360.0, (0, 0), (1, 0))
    )

    outer = soft_chamfer(
        outer,
        "<X",
        "%CIRCLE",
        land_r - P["tipR"]
    )

    tongue = cq.Solid.makeBox(
        insert + eps,
        socket_w,
        socket_h,
        cq.Vector(-eps, -socket_w / 2.0, -d / 2.0 - t)
    )
    outer = outer.union(tongue)

    bore_r = P["D"] / 2.0
    c = P["boreChamfer"]
    transition = P["transitionLength"]

    # 圆孔入口带内倒角，靠近基板处转成 10×6 矩形截面
    bore_profile = [
        (-length - eps, 0.0),
        (-length - eps, bore_r + c),
        (-length, bore_r + c),
        (-length + c, bore_r),
        (-transition, bore_r),
        (-transition, 0.0)
    ]

    round_bore = (
        cq.Workplane("XY")
        .polyline(bore_profile)
        .close()
        .revolve(360.0, (0, 0), (1, 0))
    )

    rectangular_bore = cq.Solid.makeBox(
        transition + insert + 2.0 * eps,
        w,
        d,
        cq.Vector(-transition - eps, -w / 2.0, -d / 2.0)
    )

    port_core = round_bore.union(rectangular_bore)
    return outer.cut(port_core)


port_template = make_port()

inlet = port_template.translate((left_x, ys[0], flow_z))
outlet = port_template.translate((left_x, ys[-1], flow_z))

# 密封圈独立成件，环内径与接头槽底相切
seal_template = cq.Solid.makeTorus(
    P["seal"],
    P["wire"],
    cq.Vector(-P["sealPosition"], 0, 0),
    cq.Vector(1, 0, 0)
)

inlet_seal = seal_template.translate((left_x, ys[0], flow_z))
outlet_seal = seal_template.translate((left_x, ys[-1], flow_z))

# --------------------------------------------------
# 装配实体：不将冷却液、温度采样层计入零件体积和质量
# --------------------------------------------------
PARTS = {
    "流道基板": base.val(),
    "受热上盖板": lid.val(),
    "进口接头": inlet.val(),
    "出口接头": outlet.val(),
    "进口密封圈": inlet_seal,
    "出口密封圈": outlet_seal
}

MATERIALS = {
    "流道基板": "aluminum",
    "受热上盖板": "aluminum",
    "进口接头": "anodized",
    "出口接头": "anodized",
    "进口密封圈": "rubber",
    "出口密封圈": "rubber"
}

DENSITIES = {
    "流道基板": P["aluminumDensity"],
    "受热上盖板": P["aluminumDensity"],
    "进口接头": P["aluminumDensity"],
    "出口接头": P["aluminumDensity"],
    "进口密封圈": P["rubberDensity"],
    "出口密封圈": P["rubberDensity"]
}

result = cq.Compound.makeCompound(list(PARTS.values()))

# --------------------------------------------------
# 一维稳态热流估算
# 假设：50%乙二醇水溶液，物性恒定，热负荷全部进入液体。
# 六道串联而非并联，每道流量均为 8 L/min。
# --------------------------------------------------
rho = P["fluidDensity"]
cp = P["fluidCp"]
mu = P["fluidViscosity"]
kf = P["fluidConductivity"]
Pr = P["fluidPr"]

volume_flow = P["Q"] / 60000.0
mass_flow = rho * volume_flow
flow_area = w * d * 1.0e-6
wetted_perimeter = 2.0 * (w + d) * 1.0e-3
hydraulic_d = 4.0 * flow_area / wetted_perimeter
velocity = volume_flow / flow_area
length_m = path_length * 1.0e-3

Re = rho * velocity * hydraulic_d / mu

# 光滑流道达西摩阻系数与 Gnielinski 换热关联式
# 当前工况位于低雷诺数湍流区，接近过渡区，关联式存在较大不确定性。
assert 3000.0 <= Re <= 5.0e6
assert 0.5 <= Pr <= 2000.0

friction_factor = (0.79 * math.log(Re) - 1.64) ** -2.0

Nu = (
    (friction_factor / 8.0) * (Re - 1000.0) * Pr
    / (
        1.0
        + 12.7 * math.sqrt(friction_factor / 8.0)
        * (Pr ** (2.0 / 3.0) - 1.0)
    )
)

h_conv = Nu * kf / hydraulic_d

# 直道及回弯弧长均计入沿程摩擦，回弯另计局部损失
dynamic_pressure = 0.5 * rho * velocity ** 2
dp_friction = (
    friction_factor * length_m / hydraulic_d * dynamic_pressure
)
dp_bends = len(turns) * P["K"] * dynamic_pressure
dp_total = dp_friction + dp_bends

# 质量流量能量平衡
Tin = P["T"]
heat_load = P["F"]
delta_T = heat_load / (mass_flow * cp)
Tout = Tin + delta_T

# 等效全湿周换热面积及顶壁一维导热热阻
# 假定铝板具有足够的横向均温能力，使全湿周参与换热。
# 该假定不等于求解板内三维导热，最高壁温不是保守安全上限。
wet_area = wetted_perimeter * length_m
heated_area = L * W * 1.0e-6
surface_flux = heat_load / heated_area
delta_conv = heat_load / (h_conv * wet_area)
delta_wall = surface_flux * (t * 1.0e-3) / P["k"]
wall_offset = delta_conv + delta_wall
Twall_min = Tin + wall_offset
Twall_max = Tout + wall_offset

METRICS = [
    {
        "label": "冷却液出口温度",
        "value": round(Tout, 2),
        "unit": "°C",
        "note": (
            f"进口{Tin:.1f}°C，温升{delta_T:.2f} K；"
            "按定物性、全部热量进入冷却液计算"
        )
    },
    {
        "label": "最高壁面温度",
        "value": round(Twall_max, 2),
        "unit": "°C",
        "note": (
            f"全湿周等效对流温差{delta_conv:.2f} K，"
            f"顶壁导热温差{delta_wall:.2f} K；非局部热点上限"
        )
    },
    {
        "label": "流道总压降",
        "value": round(dp_total / 1000.0, 2),
        "unit": "kPa",
        "note": (
            f"沿程{dp_friction / 1000.0:.2f}，"
            f"五个回弯{dp_bends / 1000.0:.2f} kPa；"
            "不含接头收扩及外部管路损失"
        )
    },
    {
        "label": "流道雷诺数",
        "value": round(Re, 2),
        "unit": "",
        "note": (
            f"水力直径{hydraulic_d * 1000.0:.2f} mm，"
            f"平均流速{velocity:.2f} m/s；低雷诺数湍流"
        )
    },
    {
        "label": "对流换热系数",
        "value": round(h_conv, 2),
        "unit": "W/(m²·K)",
        "note": (
            f"努塞尔数{Nu:.2f}，光滑流道经验关联；"
            "忽略弯道二次流，适合方案初筛"
        )
    }
]

# --------------------------------------------------
# 蓝红伪彩色双温度场
# 内存中生成独立矢量图字符串，不进行文件操作。
# 流体温度按累计中心线长度作能量平衡。
# 上表面温度在流道投影内采用局部流体温度加等效热阻温差，
# 流道之间按距离平滑插值，仅作工程可视化，不是三维数值求解。
# --------------------------------------------------
def sample_temperature_fraction(x, y):
    candidates = []
    half_w = w / 2.0

    for xmin, xmax, yy, direction, s0 in runs:
        xf = max(xmin, min(xmax, x))
        distance = math.hypot(x - xf, y - yy)

        if direction > 0:
            local_s = s0 + xf - xmin
        else:
            local_s = s0 + xmax - xf

        fraction = local_s / path_length

        if distance <= half_w:
            return fraction, fraction

        candidates.append((distance, fraction))

    for xc, yc, direction, s0 in turns:
        u = (x - xc) * direction
        v = y - yc

        if u >= 0.0:
            angle = math.atan2(v, u) + math.pi / 2.0
            distance = abs(math.hypot(u, v) - rb)
            local_s = s0 + rb * angle
            fraction = local_s / path_length

            if distance <= half_w:
                return fraction, fraction

            candidates.append((distance, fraction))

    weighted_sum = 0.0
    weight_sum = 0.0

    for distance, fraction in candidates:
        gap = max(distance - half_w, 0.001)
        weight = math.exp(-gap / P["decay"]) / (gap * gap)
        weighted_sum += weight * fraction
        weight_sum += weight

    wall_fraction = weighted_sum / weight_sum
    return None, max(0.0, min(1.0, wall_fraction))


# 温度采样接口：输入板面坐标 mm，返回流体与壁面温度 °C
def temperature_at(x, y):
    if abs(x) > L / 2.0 or abs(y) > W / 2.0:
        return None, None

    for hx, hy in mount_points:
        if math.hypot(x - hx, y - hy) < mount_d / 2.0:
            return None, None

    fluid_fraction, wall_fraction = sample_temperature_fraction(x, y)
    fluid_temperature = (
        None if fluid_fraction is None
        else Tin + delta_T * fluid_fraction
    )
    wall_temperature = Twall_min + delta_T * wall_fraction
    return fluid_temperature, wall_temperature


# 两幅云图采用各自的温度标尺，以显示流向温升及壁面温差。
def build_thermal_svg():
    stops = [
        (26, 61, 182),
        (20, 164, 237),
        (45, 209, 170),
        (255, 211, 45),
        (210, 34, 31)
    ]

    levels = 128
    palette = []

    for i in range(levels + 1):
        u = 4.0 * i / levels
        j = min(3, int(u))
        a = u - j
        color = tuple(
            int(round(stops[j][k] * (1.0 - a) + stops[j + 1][k] * a))
            for k in range(3)
        )
        palette.append("#%02x%02x%02x" % color)

    nx = int(round(L / P["mapStep"]))
    ny = int(round(W / P["mapStep"]))
    dx = L / nx
    dy = W / ny

    fluid_paths = [[] for i in range(levels + 1)]
    wall_paths = [[] for i in range(levels + 1)]

    def pack_row(row, row_index, bins):
        i = 0
        while i < nx:
            color_index = row[i]
            j = i + 1

            while j < nx and row[j] == color_index:
                j += 1

            if color_index >= 0:
                bins[color_index].append(
                    f"M{i} {row_index + 0.5}H{j}"
                )
            i = j

    for iy in range(ny):
        y = W / 2.0 - (iy + 0.5) * dy
        fluid_row = []
        wall_row = []

        for ix in range(nx):
            x = -L / 2.0 + (ix + 0.5) * dx
            ff, wf = sample_temperature_fraction(x, y)

            if ff is None:
                fluid_row.append(-1)
            else:
                fluid_row.append(
                    max(0, min(levels, int(round(ff * levels))))
                )

            wall_row.append(
                max(0, min(levels, int(round(wf * levels))))
            )

        pack_row(fluid_row, iy, fluid_paths)
        pack_row(wall_row, iy, wall_paths)

    panel_h = W + 43.0
    svg_w = L + 48.0
    svg_h = 2.0 * panel_h + 12.0

    svg = [
        (
            '<svg xmlns="http://www.w3.org/2000/svg" '
            f'width="{svg_w * 3:.0f}" height="{svg_h * 3:.0f}" '
            f'viewBox="0 0 {svg_w} {svg_h}">'
        ),
        '<title>电池水冷板稳态温度估算</title>',
        '<defs>',
        (
            '<clipPath id="plateOutline">'
            f'<rect width="{L}" height="{W}" rx="{P["cr"]}"/>'
            '</clipPath>'
        ),
        '<linearGradient id="temperatureScale" x1="0%" x2="100%">'
    ]

    for j, color in enumerate(stops):
        rgb = "#%02x%02x%02x" % color
        svg.append(
            f'<stop offset="{j * 25}%" stop-color="{rgb}"/>'
        )

    svg.extend([
        '</linearGradient>',
        '</defs>',
        (
            f'<rect width="{svg_w}" height="{svg_h}" '
            'fill="#ffffff"/>'
        ),
        '<g font-family="sans-serif" fill="#17283c">'
    ])

    panels = [
        (
            "流道冷却液温度 / °C",
            fluid_paths,
            Tin,
            Tout
        ),
        (
            "上表面估算壁温 / °C",
            wall_paths,
            Twall_min,
            Twall_max
        )
    ]

    for panel_index, panel in enumerate(panels):
        title, bins, Tmin, Tmax = panel
        y_offset = 17.0 + panel_index * panel_h

        svg.append(
            f'<g transform="translate(24 {y_offset})">'
        )
        svg.append(
            f'<text y="-6" font-size="6" font-weight="bold">{title}</text>'
        )
        svg.append(
            f'<text x="{L}" y="-6" font-size="4.5" text-anchor="end">'
            f'{Tmin:.2f} — {Tmax:.2f} °C</text>'
        )
        svg.append(
            f'<rect width="{L}" height="{W}" rx="{P["cr"]}" '
            'fill="#e6ecf3"/>'
        )
        svg.append('<g clip-path="url(#plateOutline)">')
        svg.append(
            f'<g transform="scale({dx} {dy})" fill="none" '
            'stroke-width="1" shape-rendering="crispEdges">'
        )

        for color_index, commands in enumerate(bins):
            if commands:
                path_data = "".join(commands)
                svg.append(
                    f'<path stroke="{palette[color_index]}" d="{path_data}"/>'
                )

        svg.extend(['</g>', '</g>'])

        svg.append(
            f'<rect width="{L}" height="{W}" rx="{P["cr"]}" '
            'fill="none" stroke="#64748b" stroke-width="0.45"/>'
        )

        for hx, hy in mount_points:
            px = hx + L / 2.0
            py = W / 2.0 - hy
            svg.append(
                f'<circle cx="{px}" cy="{py}" r="{mount_d / 2.0}" '
                'fill="#ffffff" stroke="#64748b" stroke-width="0.4"/>'
            )

        inlet_y = W / 2.0 - ys[0]
        outlet_y = W / 2.0 - ys[-1]

        svg.append(
            f'<text x="-3" y="{inlet_y + 1.6}" text-anchor="end" '
            'font-size="4.5">进 →</text>'
        )
        svg.append(
            f'<text x="-3" y="{outlet_y + 1.6}" text-anchor="end" '
            'font-size="4.5">← 出</text>'
        )

        svg.append(
            f'<rect y="{W + 5}" width="{L}" height="4.5" '
            'fill="url(#temperatureScale)"/>'
        )

        for k in range(5):
            position = L * k / 4.0
            temperature = Tmin + (Tmax - Tmin) * k / 4.0
            anchor = "start" if k == 0 else ("end" if k == 4 else "middle")
            svg.append(
                f'<text x="{position}" y="{W + 16}" '
                f'text-anchor="{anchor}" font-size="4.5">'
                f'{temperature:.2f}</text>'
            )

        svg.append('</g>')

    svg.append(
        f'<text x="{svg_w / 2.0}" y="{svg_h - 5}" '
        'text-anchor="middle" font-size="4.3">'
        '一维稳态估算 · 两图独立色标 · 局部热点与压降需三维仿真或试验确认'
        '</text>'
    )
    svg.extend(['</g>', '</svg>'])
    return "".join(svg)


THERMAL_SVG = build_thermal_svg()

# 补充计算数据，不改变工程实体
THERMAL_DATA = {
    "channelLength_mm": round(path_length, 3),
    "hydraulicDiameter_mm": round(hydraulic_d * 1000.0, 3),
    "velocity_m_s": round(velocity, 3),
    "massFlow_kg_s": round(mass_flow, 6),
    "wettedArea_m2": round(wet_area, 6),
    "surfaceHeatFlux_W_m2": round(surface_flux, 2),
    "frictionFactor": round(friction_factor, 6),
    "Re": round(Re, 2),
    "Nu": round(Nu, 3),
    "h_W_m2K": round(h_conv, 2),
    "inlet_C": round(Tin, 2),
    "outlet_C": round(Tout, 2),
    "wallMin_C": round(Twall_min, 2),
    "wallMax_C": round(Twall_max, 2),
    "frictionLoss_kPa": round(dp_friction / 1000.0, 3),
    "bendLoss_kPa": round(dp_bends / 1000.0, 3),
    "totalLoss_kPa": round(dp_total / 1000.0, 3),
    "modelScope": "定物性、一维稳态、均匀热负荷，适用于相近工况方案对比",
    "modelLimit": "不解析局部流动分离、弯道二次流、三维导热与接触热阻，不能替代三维流热耦合仿真或试验"
}
