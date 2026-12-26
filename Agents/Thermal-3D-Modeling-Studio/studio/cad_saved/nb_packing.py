import cadquery as cq
import math
import itertools

P = {
    # scheme：1 标准托盘，2 地板装载，3 紧凑托盘
    # level：1 单箱剖视，2 单托盘或单垛，3 整柜
    # cutaway：0 封闭，1 单箱剖视，2 同时剖开装载场景中的示例箱
    "scheme": 1,
    "level": 3,
    "cutaway": 1,
    "openBin": 1,

    "packL": 355,
    "packW": 245,
    "packH": 62,
    "packGross": 2.40,
    "pulpMass": 180,
    "retailMass": 260,

    "compactL": 335,
    "compactW": 235,
    "compactH": 58,
    "compactGross": 2.25,
    "compactPulpMass": 120,
    "compactRetailMass": 230,

    "n": 5,
    "g": 10,
    "t": 5,
    "rho": 0.75,
    "skin": 2,
    "caseChamfer": 0.8,
    "caseJoint": 1.0,
    "sectionRim": 32,
    "sectionSill": 8,

    "palL": 1200,
    "palW": 1000,
    "palH": 150,
    "palMaxH": 1800,
    "palLimit": 1000,
    "palTare": 22,
    "palJoint": 2.0,
    "deck": 20,
    "bar": 90,
    "boardW": 120,
    "boardCount": 7,
    "boardRadius": 4,
    "boltDia": 6.6,
    "counterDia": 11,
    "counterDepth": 5.5,
    "strapLength": 76,
    "strapWidth": 14,
    "stampL": 80,
    "stampW": 24,
    "stampDepth": 0.3,

    "binL": 12032,
    "binW": 2352,
    "binH": 2698,
    "max": 2600,
    "co": 1200,
    "binSheet": 2.0,
    "floorT": 28,
    "frameSize": 80,
    "frameWall": 4,
    "postRadius": 5,
    "cornerSlotL": 58,
    "cornerSlotW": 30,
    "corrugationPitch": 280,
    "corrugationDepth": 25,
    "doorT": 32,
    "doorGap": 4,
    "rail": 18,
    "railOffset": 22,
    "guideWidth": 56,
    "guideHeight": 42,
    "doorLabelL": 300,
    "doorLabelH": 140,

    "pcL": 301,
    "pcW": 220,
    "pcH": 14.5,
    "pcRadius": 4,
    "adapterL": 68,
    "adapterW": 45,
    "adapterH": 17,
    "adapterRadius": 3,
    "deviceChamfer": 0.6,
    "deviceLabelL": 36,
    "deviceLabelW": 14,
    "deviceLabelDepth": 0.3,

    "retailRadius": 4,
    "retailLabelL": 96,
    "retailLabelW": 40,
    "retailLabelDepth": 0.3,
    "thumbRadius": 10,
    "bottomLift": 5,
    "trayFit": 0.5,
    "trayRadius": 5,
    "deviceFit": 0.8,
    "windowL": 186,
    "windowW": 180,
    "windowX": -45,
    "windowRadius": 6,
    "adapterX": 99,
    "adapterY": 46,
    "adapterHeadGap": 1,
    "cableSlotL": 86,
    "cableSlotW": 26,
    "cableSlotDepth": 19,
    "cableSlotX1": 80,
    "cableSlotX2": 119,
    "cableSlotY": -40,

    "steelDensity": 7.90,
    "floorDensity": 0.65
}

DENSITY = P["rho"] / P["t"]
PARTS = {}
MATERIALS = {}
DENSITIES = {}

scheme = int(P["scheme"])
level = int(P["level"])
assert scheme in (1, 2, 3)
assert level in (1, 2, 3)

N = int(P["n"])
G = P["g"]
T = P["t"]
SK = P["skin"]
PL, PW, PH = P["palL"], P["palW"], P["palH"]
BL, BW, BH = P["binL"], P["binW"], P["binH"]
ORIGIN = (0, 0, 0)


def add_part(name, shape, material, density):
    PARTS[name] = shape
    MATERIALS[name] = material
    DENSITIES[name] = density


def compound(shapes):
    return cq.Compound.makeCompound(shapes)


def block(l, w, h):
    return cq.Solid.makeBox(
        l, w, h, cq.Vector(-l / 2, -w / 2, -h / 2)
    )


def rounded_block(l, w, h, radius):
    return (
        cq.Workplane("XY")
        .box(l, w, h)
        .edges("|Z")
        .fillet(radius)
    )


def top_chamfer(wp, size):
    for c in (size, size / 2, size / 4):
        try:
            return wp.faces(">Z").edges("not %CIRCLE").chamfer(c), c
        except Exception:
            continue
    return wp, 0.0


def round_area(l, w, r):
    return l * w - (4 - math.pi) * r * r


def round_perimeter(l, w, r):
    return 2 * (l + w - 4 * r) + 2 * math.pi * r


def slot_area(l, w):
    return (l - w) * w + math.pi * w * w / 4


def kg_density(kg, volume_mm3):
    return kg * 1000000 / volume_mm3


def g_density(grams, volume_mm3):
    return grams * 1000 / volume_mm3


def axis_locations(n, size, available, preferred_gap):
    if n == 1:
        return [0.0]
    free = max(0.0, available - n * size)
    gap = min(preferred_gap, free / (n - 1))
    step = size + gap
    return [(i - (n - 1) / 2) * step for i in range(n)]


def orient(shape, order):
    # 局部彩盒长、宽、高依次为0、1、2。
    # 仅使用正交旋转，不对实体作非均匀缩放。
    base_order = (0, 1, 2)
    obj = shape
    if order[2] == 1:
        obj = obj.rotate(ORIGIN, (1, 0, 0), 90)
        base_order = (0, 2, 1)
    elif order[2] == 0:
        obj = obj.rotate(ORIGIN, (0, 1, 0), 90)
        base_order = (2, 1, 0)
    if order[0] != base_order[0]:
        obj = obj.rotate(ORIGIN, (0, 0, 1), 90)
    return obj


def solve_plan(index):
    compact = index == 3
    palletized = index != 2

    if compact:
        pack = (P["compactL"], P["compactW"], P["compactH"])
        gross = P["compactGross"]
        pulp_g = P["compactPulpMass"]
        retail_g = P["compactRetailMass"]
    else:
        pack = (P["packL"], P["packW"], P["packH"])
        gross = P["packGross"]
        pulp_g = P["pulpMass"]
        retail_g = P["retailMass"]

    l, w, h = pack
    case = (
        l + 2 * (G + T),
        w + 2 * (G + T),
        N * h + 2 * (G + T)
    )

    a, b, c = case
    board_area = 2 * (a * b + a * c + b * c) / 1000000
    board_kg = board_area * P["rho"]
    case_kg = N * gross + board_kg

    if palletized:
        # 托盘运输保持外箱正立，只允许水平旋转。
        orders = [(0, 1, 2), (1, 0, 2)]
        limits = (PL, PW, P["palMaxH"] - PH)
    else:
        # 地板装载允许六种正交朝向。
        orders = list(itertools.permutations(range(3)))
        limits = (BL, BW, min(BH, P["max"]))

    best = None
    for order in orders:
        dims = tuple(case[i] for i in order)
        nx = int(limits[0] // dims[0])
        ny = int(limits[1] // dims[1])
        nz = int(limits[2] // dims[2])

        if palletized and nx * ny > 0:
            mass_layers = int(
                (P["palLimit"] - P["palTare"]) //
                (nx * ny * case_kg)
            )
            nz = min(nz, mass_layers)

        count = nx * ny * nz
        if best is None or count > best["count"]:
            best = {
                "count": count,
                "order": order,
                "dims": dims,
                "grid": (nx, ny, nz)
            }

    assert best["count"] > 0

    if palletized:
        candidates = []
        for turn in (False, True):
            px, py = (PW, PL) if turn else (PL, PW)
            gx, gy = int(BL // px), int(BW // py)
            candidates.append((gx * gy, turn, gx, gy))
        number_pal, turn, gx, gy = max(candidates, key=lambda v: v[0])

        cases_pal = best["count"]
        units_pal = cases_pal * N
        gross_pal = cases_pal * case_kg + P["palTare"]
        cases_bin = cases_pal * number_pal
        loaded_h = PH + best["grid"][2] * best["dims"][2]
        cargo_kg = gross_pal * number_pal
        assert gross_pal <= P["palLimit"] + 1e-7
        assert loaded_h <= P["palMaxH"] + 1e-7
    else:
        number_pal = 0
        cases_pal = 0
        units_pal = 0
        gross_pal = 0
        cases_bin = best["count"]
        loaded_h = best["grid"][2] * best["dims"][2]
        cargo_kg = cases_bin * case_kg
        turn = False
        gx, gy = 0, 0
        assert loaded_h <= P["max"] + 1e-7

    units_bin = cases_bin * N
    case_volume = a * b * c
    utilization = 100 * cases_bin * case_volume / (BL * BW * BH)
    pack_utilization = 100 * units_bin * l * w * h / (BL * BW * BH)
    packaging_g = retail_g + pulp_g + board_kg * 1000 / N
    with_pallet_g = packaging_g
    if palletized:
        with_pallet_g += P["palTare"] * 1000 / units_pal

    return {
        "index": index,
        "pack": pack,
        "gross": gross,
        "pulp_g": pulp_g,
        "retail_g": retail_g,
        "case": case,
        "board_area": board_area,
        "board_kg": board_kg,
        "case_kg": case_kg,
        "palletized": palletized,
        "order": best["order"],
        "dims": best["dims"],
        "grid": best["grid"],
        "pal_turn": turn,
        "pal_grid": (gx, gy),
        "pallets": number_pal,
        "cases_pal": cases_pal,
        "units_pal": units_pal,
        "gross_pal": gross_pal,
        "cases_bin": cases_bin,
        "units_bin": units_bin,
        "height": loaded_h,
        "cargo_kg": cargo_kg,
        "utilization": utilization,
        "pack_utilization": pack_utilization,
        "packaging_g": packaging_g,
        "with_pallet_g": with_pallet_g,
        "carbon": P["co"] / units_bin
    }


plans = [solve_plan(i) for i in (1, 2, 3)]
plan = plans[scheme - 1]

names = ["标准托盘", "地板侧放", "紧凑托盘"]
views = ["单箱剖视", "单托盘或单垛", "整柜装载"]
NAME = "笔记本包装与装载-" + names[scheme - 1] + "-" + views[level - 1]

# 三方案统一采用外箱外廓体积除以柜内容积。
# 包材分摊以彩盒、缓冲及外箱六面纸板为基础，不另计搭接和胶带。
# 托盘按一次运输全额分摊的结果另列，便于与可循环使用情形比较。
METRICS = [
    {
        "label": "每箱装量",
        "value": round(float(N), 2),
        "unit": "台/箱",
        "note": "纸板按六面展开计，包材含彩盒、缓冲及分摊外箱；利用率按外箱外廓计算。"
    }
]

for idx, data in enumerate(plans):
    nx, ny, nz = data["grid"]
    if data["palletized"]:
        loading_note = (
            f"{nx}×{ny}×{nz}箱/托，"
            f"{data['units_pal']}台/托，"
            f"{data['pallets']}托/柜，"
            f"单托毛重{data['gross_pal']:.2f}kg；"
        )
        pallet_note = f"（含托盘{data['with_pallet_g']:.2f}g/台）"
    else:
        loading_note = (
            f"不使用托盘，{nx}×{ny}×{nz}箱，"
            f"每垛{nz * N}台，侧放抗压待验证；"
        )
        pallet_note = ""

    METRICS.append({
        "label": names[idx] + "每柜台数",
        "value": round(float(data["units_bin"]), 2),
        "unit": "台/柜",
        "note": (
            loading_note +
            f"容积利用率{data['utilization']:.2f}%；"
            f"包材{data['packaging_g']:.2f}g/台" +
            pallet_note +
            f"；海运{data['carbon']:.3f}kg CO₂e/台。"
        )
    })

METRICS.append({
    "label": "当前方案柜顶净空",
    "value": round(BH - plan["height"], 2),
    "unit": "mm",
    "note": (
        f"装载高度{plan['height']:.0f}mm，"
        f"共{plan['cases_bin']}箱，"
        f"彩盒体积占柜{plan['pack_utilization']:.2f}%；"
        f"海运按每柜{P['co']:.0f}kg CO₂e均摊，未计绑扎与偏载。"
    )
})

# 所有坐标以柜底内表面为Z=0，柜长为X，柜宽为Y。
# 单箱视图恢复外箱正立状态，以展示彩盒内部结构。
pack_l, pack_w, pack_h = plan["pack"]
order = plan["order"]
nx, ny, nz = plan["grid"]
palletized = plan["palletized"]
pallet_turn = False
pallet_positions = []

if level == 1:
    order = (0, 1, 2)
    nx, ny, nz = 1, 1, 1
    zone_l, zone_w = plan["case"][0], plan["case"][1]
    group_origins = [(0.0, 0.0)]
    loading_base = 0.0
elif palletized:
    loading_base = PH
    if level == 3:
        pallet_turn = plan["pal_turn"]
        gx, gy = plan["pal_grid"]
        zone_l, zone_w = (PW, PL) if pallet_turn else (PL, PW)
        if pallet_turn:
            order = (order[1], order[0], order[2])
            nx, ny = ny, nx
        pxs = axis_locations(gx, zone_l, BL, P["palJoint"])
        pys = axis_locations(gy, zone_w, BW, P["palJoint"])
        pallet_positions = [(x, y) for x in pxs for y in pys]
    else:
        zone_l, zone_w = PL, PW
        pallet_positions = [(0.0, 0.0)]
    group_origins = pallet_positions
else:
    loading_base = 0.0
    group_origins = [(0.0, 0.0)]
    if level == 2:
        nx, ny = 1, 1
        zone_l, zone_w = plan["dims"][0], plan["dims"][1]
    else:
        zone_l, zone_w = BL, BW

A, B, C = tuple(plan["case"][i] for i in order)
xs = axis_locations(nx, A, zone_l, P["caseJoint"])
ys = axis_locations(ny, B, zone_w, P["caseJoint"])

case_positions = [
    (ox + x, oy + y, loading_base + (k + 0.5) * C)
    for ox, oy in group_origins
    for k in range(nz)
    for x in xs
    for y in ys
]

if level == 3:
    assert len(case_positions) == plan["cases_bin"]

sample_index = max(
    range(len(case_positions)),
    key=lambda i: (
        case_positions[i][2],
        case_positions[i][0],
        -case_positions[i][1]
    )
)
sample_pos = case_positions[sample_index]

show_cut = (
    (level == 1 and int(P["cutaway"]) >= 1) or
    (int(P["cutaway"]) == 2 and order[2] == 2)
)

# 外箱母体：五毫米真实纸板壁厚、封闭空腔及顶部折边倒角。
# 以底部10毫米间隙内的折垫等效支承彩盒，折垫随外箱纸耗标定密度。
case_outer = cq.Workplane("XY").box(A, B, C)
case_outer, case_chamfer = top_chamfer(case_outer, P["caseChamfer"])

case_inner = block(A - 2 * T, B - 2 * T, C - 2 * T)
case_wall = case_outer.cut(case_inner)

payload_a = A - 2 * (T + G)
payload_b = B - 2 * (T + G)
payload_c = C - 2 * (T + G)

support_pad = block(payload_a, payload_b, G).translate(
    (0, 0, -C / 2 + T + G / 2)
)

case_shell_volume = (
    A * B * C
    - (A - 2 * T) * (B - 2 * T) * (C - 2 * T)
    - (A + B) * case_chamfer ** 2
    + 4 * case_chamfer ** 3 / 3
)
support_volume = payload_a * payload_b * G
case_density = kg_density(
    plan["board_kg"], case_shell_volume + support_volume
)

closed_case = compound([case_wall.val(), support_pad])

if show_cut:
    # 剖去箱顶和正面中段，保留两端立柱和底部折边。
    rim = P["sectionRim"]
    front_bottom = -C / 2 + T + G + P["sectionSill"]
    upper_tool = (
        cq.Workplane("XY")
        .box(A + 2, B + 2, T + 2)
        .translate((0, 0, C / 2 - T / 2 + 1))
    )
    front_tool = (
        cq.Workplane("XY")
        .box(A - 2 * rim, T + 2, C / 2 - front_bottom + 1)
        .translate((
            0,
            -B / 2 + T / 2,
            (front_bottom + C / 2 + 1) / 2
        ))
    )
    reveal_tool = upper_tool.union(front_tool)
    sample_shell = case_wall.cut(reveal_tool).val()
    sample_case = compound([sample_shell, support_pad])
else:
    sample_case = closed_case

add_part(
    "示例外箱",
    sample_case.translate(sample_pos),
    "polymerLight",
    case_density
)

# 批量货物仅复制一次构造好的纸板空腔和等质量内装包络。
# 不对数百个箱体逐一执行布尔运算。
if len(case_positions) > 1:
    bulk_cases = []
    bulk_contents = []
    contents_seed = block(payload_a, payload_b, payload_c)

    for i, position in enumerate(case_positions):
        if i != sample_index:
            bulk_cases.append(closed_case.translate(position))
            bulk_contents.append(contents_seed.translate(position))

    add_part(
        "批量外箱",
        compound(bulk_cases),
        "polymerLight",
        case_density
    )
    add_part(
        "成组彩盒内装",
        compound(bulk_contents),
        "polymer",
        kg_density(
            N * plan["gross"],
            payload_a * payload_b * payload_c
        )
    )

# 示例箱的五套独立彩盒。
# 采用折叠增厚底板承托整机，上方模塑托盘同时定位整机与适配器。
retail_r = P["retailRadius"]
inner_l = pack_l - 2 * SK
inner_w = pack_w - 2 * SK
bottom_t = SK + P["bottomLift"]
tray_h = pack_h - SK - bottom_t
retail_body_h = pack_h - SK
inner_r = retail_r - SK

retail_body = rounded_block(
    pack_l, pack_w, retail_body_h, retail_r
).translate((0, 0, retail_body_h / 2))

retail_cavity = rounded_block(
    inner_l, inner_w, tray_h + 1, inner_r
).translate((0, 0, bottom_t + (tray_h + 1) / 2))

retail_body = retail_body.cut(retail_cavity)

thumb_tool = cq.Solid.makeCylinder(
    P["thumbRadius"],
    SK + 2,
    cq.Vector(0, -pack_w / 2 - 1, retail_body_h),
    cq.Vector(0, 1, 0)
)
retail_body = retail_body.cut(thumb_tool)

retail_lid = rounded_block(
    pack_l, pack_w, SK, retail_r
)
retail_lid = (
    retail_lid.faces(">Z")
    .workplane()
    .rect(P["retailLabelL"], P["retailLabelW"])
    .cutBlind(-P["retailLabelDepth"])
    .translate((0, 0, pack_h - SK / 2))
)

retail_volume = (
    round_area(pack_l, pack_w, retail_r) * pack_h
    - round_area(inner_l, inner_w, inner_r) * tray_h
    - math.pi * P["thumbRadius"] ** 2 * SK / 2
    - P["retailLabelL"] * P["retailLabelW"] * P["retailLabelDepth"]
)

# 一体模塑内托：下部整机定位腔、顶部观察减重窗、
# 适配器定位穴和两条独立的线缆收纳腰形槽。
fit = P["deviceFit"]
tray_l = inner_l - 2 * P["trayFit"]
tray_w = inner_w - 2 * P["trayFit"]
tray_z = bottom_t + tray_h / 2
tray_top = bottom_t + tray_h

tray = rounded_block(
    tray_l, tray_w, tray_h, P["trayRadius"]
).translate((0, 0, tray_z))

pc_l, pc_w, pc_h = P["pcL"], P["pcW"], P["pcH"]
ad_l, ad_w, ad_h = P["adapterL"], P["adapterW"], P["adapterH"]

pc_pocket_l = pc_l + 2 * fit
pc_pocket_w = pc_w + 2 * fit
pc_pocket_r = P["pcRadius"] + fit

assert pc_pocket_l < tray_l
assert pc_pocket_w < tray_w

pc_cavity = rounded_block(
    pc_pocket_l,
    pc_pocket_w,
    pc_h + 1,
    pc_pocket_r
).translate((0, 0, bottom_t + (pc_h - 1) / 2))

window = rounded_block(
    P["windowL"],
    P["windowW"],
    tray_h + 2,
    P["windowRadius"]
).translate((P["windowX"], 0, tray_z))

tray = tray.cut(pc_cavity.union(window))

ad_depth = ad_h + P["adapterHeadGap"]
ad_pocket_l = ad_l + 2 * fit
ad_pocket_w = ad_w + 2 * fit
ad_pocket_r = P["adapterRadius"] + fit

assert tray_h - ad_depth > pc_h
assert tray_h - P["cableSlotDepth"] > pc_h

ad_cavity = rounded_block(
    ad_pocket_l,
    ad_pocket_w,
    ad_depth + 1,
    ad_pocket_r
).translate((
    P["adapterX"],
    P["adapterY"],
    tray_top - ad_depth + (ad_depth + 1) / 2
))

tray = tray.cut(ad_cavity)

cable_points = [
    (P["cableSlotX1"], P["cableSlotY"]),
    (P["cableSlotX2"], P["cableSlotY"])
]

tray = (
    tray.faces(">Z")
    .workplane()
    .pushPoints(cable_points)
    .slot2D(P["cableSlotL"], P["cableSlotW"], 90)
    .cutBlind(-P["cableSlotDepth"])
)

tray_volume = (
    round_area(tray_l, tray_w, P["trayRadius"]) * tray_h
    - round_area(pc_pocket_l, pc_pocket_w, pc_pocket_r) * pc_h
    - round_area(
        P["windowL"], P["windowW"], P["windowRadius"]
    ) * (tray_h - pc_h)
    - round_area(ad_pocket_l, ad_pocket_w, ad_pocket_r) * ad_depth
    - len(cable_points) * slot_area(
        P["cableSlotL"], P["cableSlotW"]
    ) * P["cableSlotDepth"]
)

assert tray_volume > 0

# 整机与适配器占位保留真实圆角、加工倒角及铭牌浅凹区。
def device_model(l, w, h, radius):
    obj = rounded_block(l, w, h, radius)
    obj, cham = top_chamfer(obj, P["deviceChamfer"])
    obj = (
        obj.faces(">Z")
        .workplane()
        .rect(P["deviceLabelL"], P["deviceLabelW"])
        .cutBlind(-P["deviceLabelDepth"])
    )
    volume = (
        round_area(l, w, radius) * h
        - round_perimeter(l, w, radius) * cham ** 2 / 2
        + math.pi * cham ** 3 / 3
        - P["deviceLabelL"] * P["deviceLabelW"] * P["deviceLabelDepth"]
    )
    return obj.val(), volume


pc_seed, pc_volume = device_model(
    pc_l, pc_w, pc_h, P["pcRadius"]
)
adapter_seed, adapter_volume = device_model(
    ad_l, ad_w, ad_h, P["adapterRadius"]
)

pc_seed = pc_seed.translate((0, 0, bottom_t + pc_h / 2))
adapter_seed = adapter_seed.translate((
    P["adapterX"],
    P["adapterY"],
    tray_top - ad_depth + ad_h / 2
))

# 设备内部未展开电子元件，按给定彩盒毛重扣除纸盒和模托
# 后的余量为设备等效质量，不把占位体误算为实心金属。
equipment_g = (
    plan["gross"] * 1000 - plan["pulp_g"] - plan["retail_g"]
)
equipment_density = g_density(
    equipment_g, pc_volume + adapter_volume
)

retail_items = []
tray_items = []
pc_items = []
adapter_items = []

for i in range(N):
    dz = -N * pack_h / 2 + i * pack_h
    shift = (0, 0, dz)
    retail_items.append(retail_body.val().translate(shift))
    if not (show_cut and i == N - 1):
        retail_items.append(retail_lid.val().translate(shift))
    tray_items.append(tray.val().translate(shift))
    pc_items.append(pc_seed.translate(shift))
    adapter_items.append(adapter_seed.translate(shift))


def place_sample(items):
    return orient(compound(items), order).translate(sample_pos)


add_part(
    "彩盒与盒盖",
    place_sample(retail_items),
    "polymerLight",
    g_density(plan["retail_g"], retail_volume)
)
add_part(
    "竹浆模塑内托" if scheme == 3 else "纸浆模塑内托",
    place_sample(tray_items),
    "polymer",
    g_density(plan["pulp_g"], tray_volume)
)
add_part(
    "笔记本整机",
    place_sample(pc_items),
    "aluminum",
    equipment_density
)
add_part(
    "电源适配器",
    place_sample(adapter_items),
    "polymer",
    equipment_density
)

# 九墩式托盘：三根底梁、九个垫木、三根横担和七根铺板。
# 上下板间保留真实叉车通道，外侧铺板设沉孔及穿带腰形槽。
def make_pallet():
    d = P["deck"]
    board_w = P["boardW"]
    bar = P["bar"]
    r = P["boardRadius"]
    count = int(P["boardCount"])
    block_h = PH - 3 * d

    assert block_h > 0
    assert count >= 3
    assert count * board_w < PW

    block_x = [-PL / 2 + board_w / 2, 0, PL / 2 - board_w / 2]
    block_y = [-PW / 2 + board_w / 2, 0, PW / 2 - board_w / 2]

    pieces = []
    long_board = rounded_block(PL, board_w, d, r)
    long_seed = long_board.val()
    cross_seed = rounded_block(board_w, PW, d, r).val()
    foot_seed = rounded_block(bar, bar, block_h, r).val()

    for y in block_y:
        pieces.append(long_seed.translate((0, y, d / 2)))

    for x in block_x:
        for y in block_y:
            pieces.append(
                foot_seed.translate((x, y, d + block_h / 2))
            )
        pieces.append(
            cross_seed.translate((x, 0, d + block_h + d / 2))
        )

    edge_board = (
        long_board.faces(">Z")
        .workplane()
        .pushPoints([(x, 0) for x in block_x])
        .cboreHole(
            P["boltDia"], P["counterDia"], P["counterDepth"]
        )
    )

    edge_board = (
        edge_board.faces(">Z")
        .workplane()
        .pushPoints([(-PL / 4, 0), (PL / 4, 0)])
        .slot2D(P["strapLength"], P["strapWidth"])
        .cutBlind(-d)
    )

    edge_board = (
        edge_board.faces(">Z")
        .workplane()
        .pushPoints([(PL / 8, 0)])
        .rect(P["stampL"], P["stampW"])
        .cutBlind(-P["stampDepth"])
    )

    edge_seed = edge_board.val()
    board_pitch = (PW - board_w) / (count - 1)

    for i in range(count):
        y = -PW / 2 + board_w / 2 + i * board_pitch
        seed = edge_seed if i in (0, count - 1) else long_seed
        pieces.append(seed.translate((0, y, PH - d / 2)))

    countersink_v = (
        math.pi * P["boltDia"] ** 2 / 4 * d
        + math.pi * (
            P["counterDia"] ** 2 - P["boltDia"] ** 2
        ) / 4 * P["counterDepth"]
    )
    edge_cut_v = (
        3 * countersink_v
        + 2 * slot_area(P["strapLength"], P["strapWidth"]) * d
        + P["stampL"] * P["stampW"] * P["stampDepth"]
    )
    pallet_v = (
        (count + 3) * round_area(PL, board_w, r) * d
        + 3 * round_area(board_w, PW, r) * d
        + 9 * round_area(bar, bar, r) * block_h
        - 2 * edge_cut_v
    )

    return compound(pieces), pallet_v


if palletized and level >= 2:
    pallet_seed, pallet_volume = make_pallet()
    if pallet_turn:
        pallet_seed = pallet_seed.rotate(ORIGIN, (0, 0, 1), 90)

    pallets = [
        pallet_seed.translate((x, y, 0))
        for x, y in pallet_positions
    ]
    add_part(
        "九墩承载托盘",
        compound(pallets),
        "polymer",
        kg_density(P["palTare"], pallet_volume)
    )

# 柜体内净尺寸严格保持不变，围板、角柱、横梁均位于净空之外。
# 默认移除观察侧围板及顶板，保留承载框架以展示柜内排布。
if level == 3:
    beam = P["frameSize"]
    wall = P["frameWall"]
    sheet = P["binSheet"]
    post_r = P["postRadius"]
    frame_items = []

    floor = block(BL, BW, P["floorT"]).translate(
        (0, 0, -P["floorT"] / 2)
    )

    add_part(
        "集装箱底板",
        floor,
        "polymerLight",
        P["floorDensity"]
    )

    x_beam = (
        cq.Workplane("XY")
        .box(BL, beam, beam)
        .cut(block(BL + 2, beam - 2 * wall, beam - 2 * wall))
        .val()
    )

    y_beam = (
        cq.Workplane("XY")
        .box(beam, BW, beam)
        .cut(block(beam - 2 * wall, BW + 2, beam - 2 * wall))
        .val()
    )

    post = (
        rounded_block(beam, beam, BH, post_r)
        .cut(block(beam - 2 * wall, beam - 2 * wall, BH + 2))
        .val()
    )

    corner = rounded_block(beam, beam, beam, post_r)
    corner = (
        corner.faces(">Z")
        .workplane()
        .slot2D(P["cornerSlotL"], P["cornerSlotW"])
        .cutBlind(-beam)
        .val()
    )

    for sy in (-1, 1):
        y = sy * (BW + beam) / 2
        for z in (-beam / 2, BH + beam / 2):
            frame_items.append(x_beam.translate((0, y, z)))

    for sx in (-1, 1):
        x = sx * (BL + beam) / 2
        for z in (-beam / 2, BH + beam / 2):
            frame_items.append(y_beam.translate((x, 0, z)))

    for sx in (-1, 1):
        for sy in (-1, 1):
            x = sx * (BL + beam) / 2
            y = sy * (BW + beam) / 2
            frame_items.append(post.translate((x, y, BH / 2)))
            frame_items.append(corner.translate((x, y, -beam / 2)))
            frame_items.append(corner.translate((x, y, BH + beam / 2)))

    # 梯形压筋薄壁板，用闭合截面一次挤出形成真实波纹。
    def corrugated_panel(span):
        count = max(2, int(span / P["corrugationPitch"]))
        pitch = span / count
        depth = P["corrugationDepth"]

        profile = [(-span / 2, 0)]
        for j in range(count):
            x0 = -span / 2 + j * pitch
            profile.extend([
                (x0 + pitch * 0.20, 0),
                (x0 + pitch * 0.32, depth),
                (x0 + pitch * 0.68, depth),
                (x0 + pitch * 0.80, 0)
            ])
        profile.append((span / 2, 0))
        outline = profile + [
            (x, y + sheet) for x, y in reversed(profile)
        ]
        return (
            cq.Workplane("XY")
            .polyline(outline)
            .close()
            .extrude(BH)
            .val()
        )

    back_wall = corrugated_panel(BL).translate((0, BW / 2, 0))
    end_wall = (
        corrugated_panel(BW)
        .rotate(ORIGIN, (0, 0, 1), 90)
        .translate((-BL / 2, 0, 0))
    )
    frame_items.extend([back_wall, end_wall])

    if not int(P["openBin"]):
        frame_items.append(
            back_wall.rotate(ORIGIN, (0, 0, 1), 180)
        )
        frame_items.append(
            block(BL, BW, sheet).translate((0, 0, BH + sheet / 2))
        )

    add_part(
        "柜体与承载框架",
        compound(frame_items),
        "powderCoat",
        P["steelDensity"]
    )

    # 双扇空心门板，外表面设浅铭牌槽。
    door_t = P["doorT"]
    door_w = (BW - P["doorGap"]) / 2

    leaf = rounded_block(door_t, door_w, BH, 4)
    door_void = block(
        door_t - 2 * sheet,
        door_w - 2 * sheet,
        BH - 2 * sheet
    )
    leaf = leaf.cut(door_void)

    label_depth = P["stampDepth"]
    door_label = block(
        label_depth + 1,
        P["doorLabelL"],
        P["doorLabelH"]
    ).translate((
        door_t / 2 + (1 - label_depth) / 2,
        0,
        BH / 4
    ))
    leaf = leaf.cut(door_label).val()

    door_items = []
    door_x = BL / 2 + door_t / 2
    for sign in (-1, 1):
        door_y = sign * (door_w + P["doorGap"]) / 2
        door_items.append(
            leaf.translate((door_x, door_y, BH / 2))
        )

    add_part(
        "双扇箱门",
        compound(door_items),
        "powderCoat",
        P["steelDensity"]
    )

    # 四根圆柱门锁杆及带贯穿导向孔的固定座。
    rod_radius = P["rail"] / 2
    rod = cq.Workplane("XY").circle(rod_radius).extrude(BH)

    for selector in (">Z", "<Z"):
        for size in (0.8, 0.4, 0.2):
            try:
                rod = rod.faces(selector).edges().chamfer(size)
                break
            except Exception:
                continue

    rod_seed = rod.val()
    guide = rounded_block(
        2 * P["railOffset"],
        P["guideWidth"],
        P["guideHeight"],
        4
    )
    guide = (
        guide.faces(">Z")
        .workplane()
        .hole(P["rail"])
        .val()
    )

    rod_x = BL / 2 + door_t + P["railOffset"]
    lock_items = []

    for fraction in (-0.375, -0.125, 0.125, 0.375):
        rod_y = BW * fraction
        lock_items.append(rod_seed.translate((rod_x, rod_y, 0)))
        for z in (BH * 0.08, BH * 0.50, BH * 0.92):
            lock_items.append(guide.translate((rod_x, rod_y, z)))

    add_part(
        "门锁杆与导座",
        compound(lock_items),
        "steel",
        P["steelDensity"]
    )

# 部件直接复用已生成实体；不对相互接触的包装件实施融合。
# 封闭视图按给定毛重标定等效密度，剖视模式保留实际移除材料后的几何。
# 柜体结构质量仅对应当前显示的实体，并非运输货物净载荷。
assert 2 <= len(PARTS) <= 12
assert set(PARTS) == set(MATERIALS) == set(DENSITIES)

result = cq.Compound.makeCompound(list(PARTS.values()))
