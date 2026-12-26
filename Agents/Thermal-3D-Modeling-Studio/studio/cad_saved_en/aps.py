import cadquery as cq
import math
import itertools
import functools

P = {
    "lines": "ABC,ABC,C",
    "day": 24,
    "start": 8,
    "shifts": "0,4;4.5,12;12.5,16",
    "sameSetup": 0.5,
    "crossSetup": 2.0,
    "orders": "O01,A,8,56;O02,B,7,60;O03,C,9,64;O04,A,6,48;O05,B,5,52;O06,C,6,44;O07,B,4,22;O08,A,5,26;O09,C,6,30;O10,A,4,12;O11,B,3,14;O12,A,5,20",
    "x": 10.0,
    "z": 70.0,
    "w": 40.0,
    "h": 14.0,
    "setup": 6.0,
    "cap": 3.0,
    "pin": 24.0,
    "tick": 8.0,
    "colorA": "#2563eb",
    "colorB": "#15803d",
    "colorC": "#d97706",
    "colorSetup": "#9aa3ab",
    "colorStop": "#333333",
    "colorLate": "#dc2626",
    "colorDue": "#b11f4b",
    "floor": "#708194",
    "grid": "#c4ced9",
    "opacity": 0.18,
    "plateThickness": 10.0,
    "plateCorner": 6.0,
    "plateChamfer": 0.8,
    "leftMargin": 70.0,
    "rightMargin": 40.0,
    "edgeMargin": 32.0,
    "groupOffset": 165.0,
    "barRadius": 2.5,
    "barChamfer": 0.55,
    "setupRadius": 1.15,
    "stopHeight": 1.8,
    "guideHeight": 0.65,
    "guideWidth": 1.0,
    "letterHeight": 0.85,
    "panelThickness": 5.0,
    "panelInset": 1.5,
    "panelClearance": 0.15,
    "panelGap": 30.0,
    "panelRadius": 5.0,
    "panelMinWidth": 420.0,
    "holeDia": 6.6,
    "cboreDia": 11.0,
    "cboreDepth": 5.5,
    "holeInset": 16.0,
    "slotLength": 72.0,
    "slotWidth": 10.0,
    "slotInset": 16.0,
    "pinDia": 4.5,
    "pinFootDia": 9.0,
    "pinHeadDia": 7.0,
    "pinBoreDia": 2.2,
    "pinInsert": 3.5,
    "pinFit": 0.05,
    "pinY": -10.0,
    "axisY": 3.0,
    "densityAluminum": 2.70,
    "densitySteel": 7.90,
    "densityCopper": 8.96,
    "densityBrass": 8.50,
    "densityPolymer": 1.40,
    "densityGreenBoard": 1.85
}

DENSITY = P["densityAluminum"]
NAME = "EEV assembly schedule comparison"

# ============================================================
# 1. Resources, work calendar and order data
# Scheduling uses continuous working hours. The geometry uses calendar hours including breaks and overnight stoppages.
# Breaks suspend processing and changeovers. Changeover time is not charged again when work continues the next day.
# ============================================================

capacity = P["lines"].split(",")
nlines = len(capacity)
shifts = [
    tuple(float(v) for v in item.split(","))
    for item in P["shifts"].split(";")
]

orders = {}
for item in P["orders"].split(";"):
    oid, family, hours, due = item.split(",")
    orders[oid] = (family, float(hours), float(due))

order_ids = list(orders.keys())
daily_hours = sum(b - a for a, b in shifts)
total_processing = sum(v[1] for v in orders.values())
max_due = max(v[2] for v in orders.values())

max_work = max(
    max_due,
    total_processing + len(orders) * P["crossSetup"]
)
calendar_days = int(math.ceil(max_work / daily_hours)) + 2

windows = []
cursor = 0.0
for day_index in range(calendar_days):
    for a, b in shifts:
        ca = day_index * P["day"] + a
        cb = day_index * P["day"] + b
        windows.append((cursor, cursor + b - a, ca, cb))
        cursor += b - a


def elapsed(work_hour):
    # If a work segment ends exactly when a break starts, the subsequent break is not added.
    for a, b, ca, cb in windows:
        if work_hour <= b + 1e-9:
            return ca + max(0.0, work_hour - a)
    raise ValueError("Work calendar too short")


def fragments(begin, end):
    # Split each order into solids covering continuous calendar intervals. Stoppage intervals contain no processing solids.
    pieces = []
    for a, b, ca, cb in windows:
        if a >= end - 1e-9:
            break
        lo = max(a, begin)
        hi = min(b, end)
        if hi - lo > 1e-9:
            pieces.append((ca + lo - a, ca + hi - a))
    return pieces


def change_time(previous, current):
    if previous is None:
        return 0.0
    if orders[previous][0] == orders[current][0]:
        return P["sameSetup"]
    return P["crossSetup"]


def clock_stamp(calendar_hour):
    minutes = int(round((P["start"] + calendar_hour) * 60))
    minutes_per_day = int(P["day"] * 60)
    day_index = (minutes - 1) // minutes_per_day if minutes else 0
    local_minutes = minutes - day_index * minutes_per_day
    return day_index + 1, "{:02d}:{:02d}".format(
        local_minutes // 60, local_minutes % 60
    )


# ============================================================
# 2. Build the veteran and initial due-date-first schedules
# The veteran schedule considers only the earliest line availability, without anticipating changeover losses.
# The initial optimised schedule sorts orders by due date and compares actual finish times across eligible lines.
# The first order requires no changeover. If conditions are equal, prefer the lower-numbered line.
# ============================================================

def seed_schedule(edd):
    queues = [[] for _ in capacity]
    free = [0.0] * nlines
    sequence = (
        sorted(order_ids, key=lambda k: (orders[k][2], k))
        if edd else order_ids
    )

    for oid in sequence:
        family, hours, due = orders[oid]
        eligible = [
            i for i in range(nlines) if family in capacity[i]
        ]

        def dispatch_key(i):
            previous = queues[i][-1] if queues[i] else None
            change = change_time(previous, oid)
            if edd:
                return (
                    elapsed(free[i] + change + hours),
                    change,
                    i
                )
            return (free[i], i)

        line = min(eligible, key=dispatch_key)
        previous = queues[line][-1] if queues[line] else None
        free[line] += change_time(previous, oid) + hours
        queues[line].append(oid)

    return queues


def evaluate(queues):
    records = []
    load = [0.0] * nlines
    finish = [0.0] * nlines
    changes = [0.0] * nlines
    late_count = 0
    lateness = 0.0
    cross_count = 0

    for line, sequence in enumerate(queues):
        ready = 0.0
        previous = None

        for oid in sequence:
            family, hours, due = orders[oid]
            assert family in capacity[line]

            change = change_time(previous, oid)
            start = ready + change
            end = start + hours
            tardiness = max(0.0, end - due)

            if tardiness > 1e-9:
                late_count += 1
                lateness += tardiness

            if previous is not None and orders[previous][0] != family:
                cross_count += 1

            records.append({
                "line": line,
                "id": oid,
                "family": family,
                "ready": ready,
                "start": start,
                "end": end,
                "due": due,
                "late": tardiness,
                "change": change
            })

            load[line] += hours
            changes[line] += change
            ready = end
            previous = oid

        finish[line] = ready

    makespan = max(finish)
    setup_sum = sum(changes)
    calendar_span = elapsed(makespan)
    rate = 100.0 * (len(orders) - late_count) / len(orders)
    utilization = 100.0 * sum(load) / (nlines * makespan)
    busy_rate = 100.0 * (sum(load) + setup_sum) / (nlines * makespan)

    return {
        "records": records,
        "load": load,
        "finish": finish,
        "changes": changes,
        "makespan": makespan,
        "calendar": calendar_span,
        "setup": setup_sum,
        "rate": rate,
        "late": late_count,
        "lateness": lateness,
        "cross": cross_count,
        "util": utilization,
        "busy": busy_rate,
        "lineUtil": [100.0 * v / makespan for v in load],
        "score": (
            late_count,
            lateness,
            calendar_span,
            setup_sum,
            cross_count
        )
    }


# ============================================================
# 3. Local search
# First try insertions within each line to reduce interruptions by other product families.
# Then try swaps across lines to balance the combined production and changeover load.
# Recalculate all orders for each candidate schedule, prioritising the number of late orders and total hours late.
# Do not sacrifice due dates to shorten the makespan.
# ============================================================

def reinsertion_candidates(queues):
    for line, seq in enumerate(queues):
        for source in range(len(seq)):
            for target in range(len(seq)):
                if source == target:
                    continue
                candidate = [q[:] for q in queues]
                moved = candidate[line].pop(source)
                candidate[line].insert(target, moved)
                yield candidate


def exchange_candidates(queues):
    for i, j in itertools.combinations(range(nlines), 2):
        for a, first in enumerate(queues[i]):
            for b, second in enumerate(queues[j]):
                if orders[first][0] not in capacity[j]:
                    continue
                if orders[second][0] not in capacity[i]:
                    continue
                candidate = [q[:] for q in queues]
                candidate[i][a], candidate[j][b] = second, first
                yield candidate


def best_candidate(original, candidates):
    best = original
    best_key = evaluate(original)["score"]
    for candidate in candidates:
        key = evaluate(candidate)["score"]
        if key < best_key:
            best = candidate
            best_key = key
    return best


experience_queues = seed_schedule(False)
edd_queues = seed_schedule(True)

inserted_queues = best_candidate(
    edd_queues,
    reinsertion_candidates(edd_queues)
)

optimized_queues = best_candidate(
    inserted_queues,
    exchange_candidates(inserted_queues)
)

experience = evaluate(experience_queues)
optimized = evaluate(optimized_queues)
initial = evaluate(edd_queues)

for queues in (experience_queues, optimized_queues):
    assigned = [k for q in queues for k in q]
    assert sorted(assigned) == sorted(order_ids)
    for i, q in enumerate(queues):
        assert all(orders[k][0] in capacity[i] for k in q)

# Optimisation results for this dataset:
# L1: O08 → O12 → O04 → O01
# L2: O10 → O11 → O07 → O05 → O02
# L3: O09 → O06 → O03
# Within-line insertion moves O08 to the head of L2, followed by a swap with O10 on L1.
# O11 starts at working hour 6 and finishes at 9, still ahead of its due date at 14.
#
# Veteran schedule:
# L1: O01 → O05 → O07 → O10 → O12
# L2: O02 → O04 → O08 → O11
# L3: O03 → O06 → O09
# O10, O11 and O12 are all late in the veteran schedule.

# ============================================================
# 4. Solid Gantt chart layout
# X: calendar time; Y: line arrangement; Z: solid heights of orders, changeovers and marker pins.
# The optimised schedule is above the veteran schedule. Both share the central calendar and due date scale.
# ============================================================

X = P["x"]
pitch = P["z"]
W = P["w"]
H = P["h"]
T = P["plateThickness"]
group_offset = P["groupOffset"]

chart_hours = 4.0 * math.ceil(
    max(optimized["calendar"], experience["calendar"]) / 4.0
)
chart_length = chart_hours * X

axis_hours = max(elapsed(max_due), chart_hours)
axis_length = axis_hours * X

panel_left = chart_length + P["panelGap"]
panel_right = max(axis_length, panel_left + P["panelMinWidth"])
panel_width = panel_right - panel_left
panel_center = (panel_left + panel_right) / 2.0
panel_height = 2.0 * pitch + W + 2.0 * P["tick"]

xmin = -P["leftMargin"]
xmax = panel_right + P["rightMargin"]
plate_length = xmax - xmin
plate_center = (xmin + xmax) / 2.0
half_width = group_offset + panel_height / 2.0 + P["edgeMargin"]
plate_width = 2.0 * half_width

groups = [
    (group_offset, optimized, "APS"),
    (-group_offset, experience, "FIFO")
]


def block(dx, dy, dz, cx, cy, bottom):
    return cq.Solid.makeBox(
        dx, dy, dz,
        cq.Vector(cx - dx / 2.0, cy - dy / 2.0, bottom)
    )


def safe_chamfer(wp, face_selector, size):
    for factor in (1.0, 0.5, 0.25):
        try:
            return (
                wp.faces(face_selector)
                .edges("not %CIRCLE")
                .chamfer(size * factor)
            )
        except Exception:
            continue
    return wp


def safe_fillet(wp, radius):
    for factor in (1.0, 0.6, 0.3):
        try:
            return wp.edges("|Z").fillet(radius * factor)
        except Exception:
            continue
    return wp


@functools.lru_cache(maxsize=None)
def tile_template(dx, dy, dz, radius, bevel):
    wp = cq.Workplane("XY").box(
        dx, dy, dz, centered=(True, True, False)
    )
    radius = min(radius, dx / 4.0, dy / 4.0)
    if radius > 0.01:
        wp = safe_fillet(wp, radius)
    if bevel > 0.01:
        wp = safe_chamfer(
            wp, ">Z",
            min(bevel, dz / 4.0, dx / 10.0, dy / 10.0)
        )
    return wp.val()


def tile(dx, dy, dz, cx, cy, bottom, radius, bevel=0.0):
    source = tile_template(
        round(dx, 6), round(dy, 6), round(dz, 6),
        round(radius, 6), round(bevel, 6)
    )
    return source.translate((cx, cy, bottom))


# ============================================================
# 5. Support baseplate: true fillets, chamfers, counterbores at all four corners, oblong handle slots,
# two mounting recesses for metrics panels and twelve mounting holes for due date marker pins.
# ============================================================

base = cq.Workplane("XY").box(plate_length, plate_width, T)
base = safe_fillet(base, P["plateCorner"])
base = safe_chamfer(base, ">Z", P["plateChamfer"])
base = safe_chamfer(base, "<Z", P["plateChamfer"])

mount_points = [
    (
        sx * (plate_length / 2.0 - P["holeInset"]),
        sy * (plate_width / 2.0 - P["holeInset"])
    )
    for sx in (-1, 1)
    for sy in (-1, 1)
]

base = (
    base.faces(">Z").workplane()
    .pushPoints(mount_points)
    .cboreHole(P["holeDia"], P["cboreDia"], P["cboreDepth"])
)

base = base.translate((plate_center, 0, -T / 2.0))
cutters = []

slot_template = (
    cq.Workplane("XY")
    .slot2D(P["slotLength"], P["slotWidth"])
    .extrude(T + 2.0)
    .val()
)

for sx in (0.16, 0.84):
    for sy in (-1, 1):
        cutters.append(
            slot_template.translate((
                xmin + sx * plate_length,
                sy * (half_width - P["slotInset"]),
                -T - 1.0
            ))
        )

panels = []
panel_top = P["panelThickness"] - P["panelInset"]
clearance = P["panelClearance"]

for gy, report, title in groups:
    cutters.append(tile(
        panel_width + 2.0 * clearance,
        panel_height + 2.0 * clearance,
        P["panelInset"] + 0.5,
        panel_center, gy, -P["panelInset"],
        P["panelRadius"] + clearance
    ))
    panels.append(tile(
        panel_width, panel_height, P["panelThickness"],
        panel_center, gy, -P["panelInset"],
        P["panelRadius"], 0.6
    ))

due_positions = {
    oid: elapsed(orders[oid][2]) * X for oid in order_ids
}

for oid in order_ids:
    cutters.append(cq.Solid.makeCylinder(
        P["pinDia"] / 2.0 + P["pinFit"],
        P["pinInsert"] + 0.75,
        cq.Vector(
            due_positions[oid],
            P["pinY"],
            -P["pinInsert"] - 0.25
        )
    ))

base = base.cut(cq.Compound.makeCompound(cutters))

# ============================================================
# 6. Hollow due date pins: the locating section inserted into the baseplate, the support flange,
# the slender shaft and the enlarged marker head are all true surfaces of revolution with a central through-hole.
# ============================================================

pr = P["pinDia"] / 2.0
fr = P["pinFootDia"] / 2.0
hr = P["pinHeadDia"] / 2.0
ph = P["pin"]
ins = P["pinInsert"]

pin_profile = [
    (0, -ins),
    (pr - 0.35, -ins),
    (pr, -ins + 0.35),
    (pr, 0),
    (fr - 0.35, 0),
    (fr, 0.35),
    (fr, 1.8),
    (fr - 0.45, 2.25),
    (pr, 2.25),
    (pr, ph - 3.5),
    (hr - 0.4, ph - 3.5),
    (hr, ph - 3.1),
    (hr, ph - 0.6),
    (hr - 0.6, ph),
    (0, ph)
]

pin_wp = (
    cq.Workplane("XZ")
    .polyline(pin_profile)
    .close()
    .revolve(360, (0, 0), (0, 1))
)

pin_wp = pin_wp.cut(cq.Solid.makeCylinder(
    P["pinBoreDia"] / 2.0,
    ph + ins + 2.0,
    cq.Vector(0, 0, -ins - 1.0)
))

pin_shape = pin_wp.val()
due_pins = [
    pin_shape.translate((due_positions[k], P["pinY"], 0))
    for k in order_ids
]

# ============================================================
# 7. Solid glyph templates
# Extruded profiles and inner loops directly form glyphs with holes, without external font files.
# Generate each glyph template only once per size and reuse translated copies elsewhere.
# ============================================================

FONT = {
    "0": "00 50 57 07/11 16 46 41",
    "1": "00 50 51 31 37 27 05 15 26 21 01",
    "2": "00 50 51 11 13 53 57 07 06 46 44 04",
    "3": "00 50 57 07 06 46 44 14 13 43 41 01",
    "4": "30 40 42 52 53 43 47 37 33 13 17 07 02 32",
    "5": "00 50 54 14 16 56 57 07 03 43 41 01",
    "6": "00 50 54 14 16 56 57 07/11 13 43 41",
    "7": "10 20 56 57 07 06 46",
    "8": "00 50 57 07/11 13 43 41/14 16 46 44",
    "9": "00 50 57 07 03 43 41 01/14 16 46 44",
    "A": "00 10 13 43 40 50 57 07/14 16 46 44",
    "B": "00 40 51 53 44 55 56 47 07/11 13 43 41/14 16 36 34",
    "C": "00 50 51 11 16 56 57 07",
    "D": "00 40 51 56 47 07/11 16 46 41",
    "E": "00 50 51 11 13 43 44 14 16 56 57 07",
    "F": "00 10 13 43 44 14 16 56 57 07",
    "H": "00 10 13 43 40 50 57 47 44 14 17 07",
    "I": "00 50 51 31 36 56 57 07 06 26 21 01",
    "L": "00 50 51 11 17 07",
    "O": "00 50 57 07/11 16 46 41",
    "P": "00 10 13 53 57 07/14 16 46 44",
    "S": "00 50 54 14 16 56 57 07 03 43 41 01",
    "T": "20 30 36 56 57 07 06 26",
    "U": "00 50 57 47 41 11 17 07",
    ".": "20 30 31 21",
    ":": "21 31 32 22|25 35 36 26",
    "%": "00 10 57 47|05 25 27 07|30 50 52 32"
}


@functools.lru_cache(maxsize=None)
def glyph_template(char, height):
    scale = height / 7.0
    result_glyphs = []

    for island in FONT[char].split("|"):
        wp = cq.Workplane("XY")
        for loop in island.split("/"):
            points = [
                (
                    (int(pair[0]) - 2.5) * scale,
                    (int(pair[1]) - 3.5) * scale
                )
                for pair in loop.split()
            ]
            wp = wp.polyline(points).close()

        result_glyphs.append(
            wp.extrude(P["letterHeight"], combine=False).val()
        )

    return tuple(result_glyphs)


def label(target, text, cx, cy, bottom, height, max_width=0.0):
    if not text:
        return
    if max_width > 0:
        height = min(
            height,
            max_width * 7.0 / (6.0 * len(text) - 1.0)
        )
    height = round(height, 5)
    spacing = 6.0 * height / 7.0

    for index, char in enumerate(text):
        if char == " ":
            continue
        px = cx + (index - (len(text) - 1) / 2.0) * spacing
        for glyph in glyph_template(char, height):
            target.append(glyph.translate((px, cy, bottom)))


family_bars = {"A": [], "B": [], "C": []}
setup_bars = []
stop_bands = []
late_markers = []
scale_parts = []
dark_letters = []
light_letters = []

# ============================================================
# 8. Model both schedules as solids
# Same-family changeovers are 5 mm wide and cross-family changeovers are 20 mm wide;
# order solids are 14 mm high and changeover solids are 6 mm high.
# Label the longest continuous work order segment with the family and order ID. Repeat the order ID on other long segments.
# ============================================================

for gy, report, title in groups:
    for line in range(nlines):
        lane_y = gy + ((nlines - 1) / 2.0 - line) * pitch

        label(
            dark_letters,
            "L" + str(line + 1),
            -35.0, lane_y, 0,
            20.0, 45.0
        )

        # Separate reference rails for working periods prevent volumetric overlap with stoppage bars.
        for wa, wb, ca, cb in windows:
            if ca >= chart_hours:
                break
            right = min(cb, chart_hours)
            length = (right - ca) * X
            if length > 0.01:
                scale_parts.append(block(
                    length,
                    P["guideWidth"],
                    P["guideHeight"],
                    (ca + right) * X / 2.0,
                    lane_y - W / 2.0 - 4.0,
                    0
                ))

    for rec in report["records"]:
        line = rec["line"]
        oid = rec["id"]
        family = rec["family"]
        lane_y = gy + ((nlines - 1) / 2.0 - line) * pitch

        if rec["change"] > 0:
            for ca, cb in fragments(rec["ready"], rec["start"]):
                length = (cb - ca) * X
                setup_bars.append(tile(
                    length, W - 4.0, P["setup"],
                    (ca + cb) * X / 2.0,
                    lane_y, 0,
                    P["setupRadius"], 0.35
                ))

        pieces = fragments(rec["start"], rec["end"])
        longest = max(
            range(len(pieces)),
            key=lambda i: pieces[i][1] - pieces[i][0]
        )

        for index, (ca, cb) in enumerate(pieces):
            length = (cb - ca) * X
            bx = (ca + cb) * X / 2.0

            family_bars[family].append(tile(
                length, W, H,
                bx, lane_y, 0,
                P["barRadius"], P["barChamfer"]
            ))

            if index == longest:
                label(
                    light_letters, family,
                    bx, lane_y + 8.0, H,
                    10.0, length - 3.0
                )
                label(
                    light_letters, oid,
                    bx, lane_y - 5.5, H,
                    9.5, length - 3.0
                )
            elif length >= 15.0:
                label(
                    light_letters, oid,
                    bx, lane_y + 1.0, H,
                    7.5, length - 3.0
                )
            elif length >= 9.0:
                label(
                    light_letters, oid[1:],
                    bx, lane_y + 1.0, H,
                    5.0, length - 2.5
                )

            # Separate raised strips mark late portions while retaining the primary product family colour.
            if rec["late"] > 1e-9:
                late_begin = max(rec["start"], rec["due"])
                for la, lb in fragments(late_begin, rec["end"]):
                    left = max(ca, la)
                    right = min(cb, lb)

                    if right - left > 1e-9:
                        marker_length = (right - left) * X
                        inset = min(2.0, marker_length * 0.18)
                        late_markers.append(tile(
                            marker_length - 2.0 * inset,
                            4.0, P["cap"],
                            (left + right) * X / 2.0,
                            lane_y - W / 2.0 + 5.0,
                            H,
                            0.8, 0.2
                        ))

    # Separate dark horizontal bands indicate lunch breaks, evening breaks and overnight stoppages.
    for first, second in zip(windows, windows[1:]):
        ca = first[3]
        cb = min(second[2], chart_hours)
        if ca >= chart_hours:
            break
        if cb <= ca:
            continue

        length = (cb - ca) * X
        bx = (ca + cb) * X / 2.0

        stop_bands.append(tile(
            length,
            2.0 * pitch + W + 12.0,
            P["stopHeight"],
            bx, gy, 0,
            min(2.5, length / 5.0),
            0.2
        ))

        if cb - ca >= 4.0:
            for sx in (-1, 1):
                light_letters.append(block(
                    5.0, 22.0, P["letterHeight"],
                    bx + sx * 6.0, gy,
                    P["stopHeight"]
                ))

# ============================================================
# 9. Shared calendar and due date scale
# D1 is Monday. The upper side shows clock times and the lower side shows order IDs and due dates in working hours.
# Position due date pins by calendar time. Overnight gaps do not count towards working hours for due dates.
# ============================================================

axis_y = P["axisY"]
axis_thickness = 1.2
axis_height = 1.1

scale_parts.append(block(
    axis_length + 1.4, axis_thickness, axis_height,
    axis_length / 2.0, axis_y, 0
))

for hour in range(int(math.floor(axis_hours)) + 1):
    local = hour % int(P["day"])
    major = hour % 4 == 0
    tick_length = P["tick"] if major else P["tick"] * 0.48
    tick_width = 1.4 if major else 0.65

    scale_parts.append(block(
        tick_width, tick_length, axis_height,
        hour * X,
        axis_y + axis_thickness / 2.0 + tick_length / 2.0,
        0
    ))

    if major and local <= 16:
        clock_hour = int(P["start"] + local)
        label(
            dark_letters,
            "{:02d}".format(clock_hour),
            hour * X, 22.0, 0,
            10.5, 26.0
        )

for first, second in zip(windows, windows[1:]):
    ca = first[3]
    cb = min(second[2], axis_hours)
    if ca >= axis_hours:
        break
    if cb <= ca:
        continue

    scale_parts.append(block(
        (cb - ca) * X,
        3.0, axis_height,
        (ca + cb) * X / 2.0,
        axis_y - axis_thickness / 2.0 - 1.5,
        0
    ))

for d in range(int(axis_hours // P["day"]) + 1):
    left = d * P["day"]
    right = min(left + shifts[-1][1], axis_hours)
    if right - left < 1.0:
        continue

    day_center = (left + right) * X / 2.0
    label(
        dark_letters,
        "D" + str(d + 1),
        day_center, 46.0, 0,
        13.0, (right - left) * X - 5.0
    )

    half_strip = (right - left) * X / 2.0 - 17.0
    if half_strip > 3.0:
        for sx in (-1, 1):
            scale_parts.append(block(
                half_strip,
                1.1, P["guideHeight"],
                day_center + sx * (17.0 + half_strip / 2.0),
                46.0, 0
            ))

label(dark_letters, "H", -35.0, 22.0, 0, 12.0)
label(dark_letters, "DUE", -35.0, P["pinY"], 0, 11.5, 44.0)
label(dark_letters, "ID", -35.0, -27.0, 0, 10.5)
label(dark_letters, "H", -35.0, -46.0, 0, 10.5)

for oid in order_ids:
    due_x = due_positions[oid]
    due_hour = orders[oid][2]
    label(
        dark_letters, oid,
        due_x, -27.0, 0,
        7.5, 17.0
    )
    label(
        dark_letters, "{:g}".format(due_hour),
        due_x, -46.0, 0,
        10.0, 17.5
    )

# ============================================================
# 10. Recessed metrics panels
# First row: schedule, makespan in working hours, actual finish day and clock time.
# Second row: on-time rate, changeover hours and net production utilisation.
# All figures are calculated from the schedules. No comparison results are hard-coded.
# ============================================================

for gy, report, title in groups:
    centers = [
        panel_left + panel_width * (i + 0.5) / 3.0
        for i in range(3)
    ]
    max_cell = panel_width / 3.0 - 18.0
    day_no, time_code = clock_stamp(report["calendar"])

    header = [
        title,
        "{:.1f}H".format(report["makespan"]),
        "D{} {}".format(day_no, time_code)
    ]

    for i, text in enumerate(header):
        label(
            light_letters, text,
            centers[i], gy + 57.0, panel_top,
            (25.0, 23.0, 18.0)[i],
            max_cell
        )

    light_letters.append(block(
        panel_width - 30.0, 1.2, P["letterHeight"],
        panel_center, gy + 24.0, panel_top
    ))

    for fraction in (1.0 / 3.0, 2.0 / 3.0):
        light_letters.append(block(
            1.0, 86.0, P["letterHeight"],
            panel_left + panel_width * fraction,
            gy - 33.0, panel_top
        ))

    keys = ["OTD", "SETUP", "UTIL"]
    values = [
        "{:.0f}%".format(report["rate"]),
        "{:.1f}H".format(report["setup"]),
        "{:.2f}%".format(report["util"])
    ]

    for i in range(3):
        label(
            light_letters, keys[i],
            centers[i], gy - 2.0, panel_top,
            13.5, max_cell
        )
        label(
            light_letters, values[i],
            centers[i], gy - 51.0, panel_top,
            22.0, max_cell
        )

# ============================================================
# 11. Compound assembly by part
# Group repeated parts of the same type into compounds to avoid numerous sequential Boolean unions.
# The baseplate top face is at Z=0. Panels fit into the recesses and marker pins extend into the locating holes.
# ============================================================

PARTS = {
    "Schedule baseplate": base.val(),
    "Metrics panel": cq.Compound.makeCompound(panels),
    "Family A work orders": cq.Compound.makeCompound(family_bars["A"]),
    "Family B work orders": cq.Compound.makeCompound(family_bars["B"]),
    "Family C work orders": cq.Compound.makeCompound(family_bars["C"]),
    "Changeover segments": cq.Compound.makeCompound(setup_bars),
    "Line stoppage periods": cq.Compound.makeCompound(stop_bands),
    "Due date marker pins": cq.Compound.makeCompound(due_pins),
    "Calendar graduations": cq.Compound.makeCompound(scale_parts),
    "Dark lettering": cq.Compound.makeCompound(dark_letters),
    "Light lettering": cq.Compound.makeCompound(light_letters)
}

MATERIALS = {
    "Schedule baseplate": "aluminum",
    "Metrics panel": "steelDark",
    "Family A work orders": "anodized",
    "Family B work orders": "pcb",
    "Family C work orders": "brass",
    "Changeover segments": "steel",
    "Line stoppage periods": "polymer",
    "Due date marker pins": "copperWire",
    "Calendar graduations": "steelDark",
    "Dark lettering": "polymer",
    "Light lettering": "polymerLight"
}

DENSITIES = {
    "Schedule baseplate": P["densityAluminum"],
    "Metrics panel": P["densitySteel"],
    "Family A work orders": P["densityAluminum"],
    "Family B work orders": P["densityGreenBoard"],
    "Family C work orders": P["densityBrass"],
    "Changeover segments": P["densitySteel"],
    "Line stoppage periods": P["densityPolymer"],
    "Due date marker pins": P["densityCopper"],
    "Calendar graduations": P["densitySteel"],
    "Dark lettering": P["densityPolymer"],
    "Light lettering": P["densityPolymer"]
}

if late_markers:
    PARTS["Raised late markers"] = cq.Compound.makeCompound(late_markers)
    MATERIALS["Raised late markers"] = "copperWire"
    DENSITIES["Raised late markers"] = P["densityCopper"]

result = cq.Compound.makeCompound(list(PARTS.values()))

# ============================================================
# 12. Schedule engineering metrics
# Net production utilisation = total order processing hours / (number of lines × makespan in working hours).
# Both schedules exclude lunch breaks, evening breaks and overnight stoppages. Changeovers do not count as net production.
# ============================================================

weekday_names = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]


def finish_description(report):
    day_no, time_code = clock_stamp(report["calendar"])
    return weekday_names[(day_no - 1) % 7] + " " + time_code


def line_util_description(report):
    return ", ".join(
        "L{} {:.2f}%".format(i + 1, v)
        for i, v in enumerate(report["lineUtil"])
    )


METRICS = [
    {
        "label": "Makespan",
        "value": round(optimized["makespan"], 2),
        "unit": "Working hours",
        "note": (
            "Optimised schedule; veteran schedule %.2f h, saving %.2f h"
            "(%.2f%). The initial due-date schedule took %.2f h."
        ).format(
            experience["makespan"],
            experience["makespan"] - optimized["makespan"],
            100.0 * (
                1.0 - optimized["makespan"] / experience["makespan"]
            ),
            initial["makespan"]
        )
    },
    {
        "label": "Actual calendar span",
        "value": round(optimized["calendar"], 2),
        "unit": "h",
        "note": (
            "Work starts Monday 08:00. The optimised schedule ends at %s; the veteran schedule ends at %s,"
            "taking %.2f h. Breaks and overnight shutdowns are included."
        ).format(
            finish_description(optimized),
            finish_description(experience),
            experience["calendar"]
        )
    },
    {
        "label": "Order on-time rate",
        "value": round(optimized["rate"], 2),
        "unit": "%",
        "note": (
            "Optimised schedule: %s/%s orders on time; veteran schedule: %.2f%,"
            "with %s late orders. Due-date priority protects urgent orders."
        ).format(
            len(orders) - optimized["late"],
            len(orders),
            experience["rate"],
            ", ".join(
                r["id"] for r in experience["records"]
                if r["late"] > 1e-9
            )
        )
    },
    {
        "label": "Total changeover time",
        "value": round(optimized["setup"], 2),
        "unit": "h",
        "note": (
            "Veteran schedule: %.2f h. Grouping orders by family reduces cross-family changeovers"
            "from %s to %s. The first order on each line requires no changeover."
        ).format(
            experience["setup"],
            experience["cross"],
            optimized["cross"]
        )
    },
    {
        "label": "Net production utilisation",
        "value": round(optimized["util"], 2),
        "unit": "%",
        "note": (
            "Veteran schedule: %.2f%. Net processing time: %.2f h,"
            "and the denominator is the total available working hours across all three lines for each schedule."
            "Optimised: %s; veteran: %s."
        ).format(
            experience["util"],
            total_processing,
            line_util_description(optimized),
            line_util_description(experience)
        )
    }
]
