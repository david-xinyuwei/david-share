import cadquery as cq
import math

P = {
    "l": 260, "w": 160, "h": 60,
    "d": 16, "s": 36, "end": 10, "x": 56,
    "vD": 60, "vH": 70, "vCoreKg": 0.22,
    "pD": 70, "pH": 90, "pCoreKg": 0.42,
    "t": 3, "out": 40,
    "chL": 120, "chW": 80, "chH": 60,
    "chN": 20, "chF": 0.5, "chE": 3,
    "chWall": 0.45, "chInset": 3,
    "chHeaderOffset": 18, "chHeaderWall": 0.6,
    "chBoltOffset": 9, "chBoltD": 4,
    "chBoltHole": 4.5, "chBoltHead": 8,
    "chBoltSeat": 9.2, "chBoltDepth": 0.9,
    "chPortH": 15, "chInsert": 3,
    "qSeatR": 15, "qSeatL": 16,
    "qTipR": 12, "qTipL": 22,
    "qInsert": 4, "qInsertR": 11,
    "qClipOffset": 7, "qClipW": 4,
    "earR": 12, "earH": 14, "earOffset": 6,
    "earHoleR": 4, "earClearance": 0.5,
    "earInset": 24, "earLipR": 5.8,
    "tagL": 52, "tagH": 18, "tagT": 1,
    "tagRecess": 0.3,
    "plugL": 30, "plugH": 14, "plugW": 18,
    "plugDepth": 10, "pinBeyond": 2.5,
    "port": 24, "stem": 13,
    "stemR": 7, "stemBoreR": 5,
    "stemInsert": 5, "stemWellDepth": 18,
    "inletR": 11, "inletInsert": 4,
    "corner": 7, "bodyCorner": 6,
    "bodyEdge": 3.5, "edgeChamfer": 0.6,
    "cord": 1.2, "sealDepth": 1.8,
    "sealWidth": 2.4, "fit": 0.05,
    "branchLead": 2.0, "branchRelief": 0.6,
    "branchChamfer": 0.4, "valveChamfer": 0.1,
    "finN": 16, "finWidth": 3,
    "finDepth": 4, "vFinStart": 14,
    "pFinStart": 38,
    "flangeH": 9, "flangeBand": 2,
    "motorBoltD": 3, "motorBoltHead": 5,
    "motorBoltSeat": 5.3, "motorBoltDepth": 1,
    "rhoPlastic": 1.40, "rhoAluminum": 2.70,
    "rhoSteel": 7.90,
    "explodeQX": 65, "explodeQY": 22,
    "explodeMotorX": 20, "explodeMotorY": 65,
    "explodePumpZ": 90, "explodeValveZ": 65,
    "explodeChX": -65, "explodeChZ": 65
}

DENSITY = P["rhoPlastic"]
NAME = "NEV Thermal Management Module"

L, W, H = P["l"], P["w"], P["h"]
Z0 = H / 2
X0, S = P["x"], P["s"]
f = P["d"] / 2
u, a = P["qSeatR"], P["qSeatL"]
b, k = P["qTipR"], P["qTipL"]
t = P["t"]
fit = P["fit"]
edge = P["edgeChamfer"]
signs = (-1, 1)


def as_shape(item):
    return item.val() if isinstance(item, cq.Workplane) else item


def compound(items):
    return cq.Compound.makeCompound([
        as_shape(item) for item in items
    ])


def cylinder(r, z1, z2, x=0, y=0):
    return cq.Solid.makeCylinder(
        r, z2-z1, cq.Vector(x, y, z1), cq.Vector(0, 0, 1)
    )


def rounded_block(dx, dy, z1, z2, radius):
    return (cq.Workplane("XY")
            .box(dx, dy, z2-z1)
            .edges("|Z").fillet(radius)
            .translate((0, 0, (z1+z2)/2)))


def soft_chamfer(obj, face, distance):
    for size in (distance, distance/2, distance/4):
        try:
            return obj.faces(face).edges("not %CIRCLE").chamfer(size)
        except Exception:
            continue
    return obj


def turned(profile):
    return (cq.Workplane("XZ")
            .polyline([(r, z) for z, r in profile])
            .close()
            .revolve(360, (0, 0), (0, 1)))


def turned_x(profile):
    return turned(profile).rotate((0, 0, 0), (0, 1, 0), 90)


def annulus(ri, ro, height):
    return (cq.Workplane("XY")
            .circle(ro).circle(ri)
            .extrude(height))


def fastener(shaft_r, head_d, shank_length, head_height):
    head = cq.Workplane("XY").polygon(6, head_d).extrude(head_height)
    head = soft_chamfer(head, ">Z", 0.2)
    shaft = cylinder(shaft_r, -shank_length, 0.15)
    return head.union(shaft)


# Manifold body.
base = rounded_block(
    L, W, -Z0, Z0, min(P["corner"], P["bodyCorner"])
)

base = base.edges("not |Z").fillet(P["bodyEdge"])

ear_r = P["earR"]
ear_h = P["earH"]
ear_lip = P["earLipR"]
ear_hole = P["earHoleR"] + P["earClearance"]

# The mounting lugs use fully closed annular profiles to form the through holes and entry chamfers directly.
ear_blank = turned([
    (0, ear_r-edge),
    (edge, ear_r),
    (ear_h-edge, ear_r),
    (ear_h, ear_r-edge),
    (ear_h, ear_lip),
    (ear_h+0.7, ear_lip),
    (ear_h+1, ear_lip-0.3),
    (ear_h+1, ear_hole+0.4),
    (ear_h+0.6, ear_hole),
    (0.4, ear_hole),
    (0, ear_hole+0.4)
])

ear_points = [
    (sx*(L/2-P["earInset"]), sy*(W/2+P["earOffset"]))
    for sx in signs for sy in signs
]

ear_members = [
    ear_blank.translate((px, py, -Z0))
    for px, py in ear_points
]

base = base.union(compound(ear_members))

# The horizontal main coolant passages use separate closed stepped drilling tools.
main_drill = turned_x([
    (-L/2+P["end"], 0),
    (-L/2+P["end"], f),
    (L/2-P["qInsert"], f),
    (L/2-P["qInsert"], P["qInsertR"]+fit),
    (L/2+3, P["qInsertR"]+fit),
    (L/2+3, 0)
])

rail_tools = [
    main_drill.translate((0, sy*S, 0))
    for sy in signs
]

base = base.cut(compound(rail_tools))

# The quick-connect locating bosses use revolved annular profiles with inner diameters matching the fitting seats.
boss = turned_x([
    (-1, u+2),
    (2-edge, u+2),
    (2, u+2-edge),
    (2, u+fit),
    (-1, u+fit)
])

boss_members = [
    boss.translate((L/2, sy*S, 0))
    for sy in signs
]

base = base.union(compound(boss_members))


# Each branch bore ends in a short tapered lead to ensure a transverse intersection with the horizontal main bore.
def branch_drill(socket_r, insertion, mouth):
    return turned([
        (0, 0),
        (0, f-P["branchRelief"]),
        (P["branchLead"], f),
        (Z0-insertion, f),
        (Z0-insertion, socket_r+fit),
        (Z0-mouth, socket_r+fit),
        (Z0, socket_r+fit+mouth),
        (Z0+1, socket_r+fit+mouth),
        (Z0+1, 0)
    ])


branch_ch = branch_drill(
    b, P["chInsert"], P["branchChamfer"]
)

branch_pump = branch_drill(
    P["inletR"], P["inletInsert"], P["branchChamfer"]
)

branch_valve = branch_drill(
    P["inletR"], P["inletInsert"], P["valveChamfer"]
)

branch_tools = [
    branch_ch.translate((-X0, S, 0)),
    branch_ch.translate((-X0, -S, 0)),
    branch_pump.translate((X0, S, 0)),
    branch_valve.translate((X0, -S, 0))
]

base = base.cut(compound(branch_tools))

# Four separate valve wells surround the five-way valve.
stem_r = P["stemR"]
stem_bore = P["stemBoreR"]
stem_depth = P["stemInsert"]

valve_web = (
    math.sqrt(2)*P["stem"]
    - P["inletR"] - stem_r
    - 2*fit - P["valveChamfer"]
)

assert valve_web > 0

stem_well = turned([
    (Z0-P["stemWellDepth"], 0),
    (Z0-P["stemWellDepth"], stem_bore),
    (Z0-stem_depth, stem_bore),
    (Z0-stem_depth, stem_r+fit),
    (Z0+1, stem_r+fit),
    (Z0+1, 0)
])

stem_tools = [
    stem_well.translate((
        X0+sx*P["stem"], -S+sy*P["stem"], 0
    ))
    for sx in signs for sy in signs
]

base = base.cut(compound(stem_tools))

# The top face has seal grooves. The five-way valve uses a continuous perimeter seal groove.
seal_positions = [
    (-X0, S, b+1.5),
    (-X0, -S, b+1.5),
    (X0, S, P["inletR"]+1.5),
    (X0, -S, P["vD"]/2-3.7)
]

seal_tools = []

for px, py, ri in seal_positions:
    groove = annulus(
        ri, ri+P["sealWidth"], P["sealDepth"]+0.5
    )
    seal_tools.append(
        groove.translate((px, py, Z0-P["sealDepth"]))
    )

base = base.cut(compound(seal_tools))

# The front face has a recess for the inset nameplate.
tag_pocket = (cq.Workplane("XY")
              .box(P["tagL"]+0.2, P["tagRecess"]+1,
                   P["tagH"]+0.2)
              .edges("|Y").fillet(1.1)
              .translate((0, -W/2+(P["tagRecess"]-1)/2, 0)))

base = base.cut(tag_pocket)

# The back of the nameplate is set slightly into the manifold without changing the exposed dimensions.
tag_embed = fit
tag_front = -W/2+P["tagRecess"]-P["tagT"]
tag_y = tag_front+(P["tagT"]+tag_embed)/2

tag = (cq.Workplane("XY")
       .box(P["tagL"], P["tagT"]+tag_embed, P["tagH"])
       .edges("|Y").fillet(1)
       .translate((0, tag_y, 0)))

tag = soft_chamfer(tag, "<Y", 0.15)

tag_marks = []

for index in range(4):
    mark = (cq.Workplane("XZ")
            .slot2D(30-4*index, 0.9)
            .extrude(0.45)
            .translate((-4, tag_front+0.22, 5-3*index)))
    tag_marks.append(mark)

tag = tag.cut(compound(tag_marks))

manifold = as_shape(base.union(tag))

# Quick-connect fitting: insertion section, seat ring, retaining ring, seal groove and chamfered tip.
q_end = a+k
q_seal_center = q_end-7
q_seal_half = P["cord"]+0.15
q_seal_root = b-P["sealDepth"]
q_clip_start = P["qClipOffset"]
q_clip_end = q_clip_start+P["qClipW"]

quick_profile = [
    (-P["qInsert"], P["qInsertR"]-edge),
    (-P["qInsert"]+edge, P["qInsertR"]),
    (0, P["qInsertR"]),
    (0, u-0.4),
    (0.4, u),
    (q_clip_start, u),
    (q_clip_start, u+0.7),
    (q_clip_start+0.3, u+1),
    (q_clip_end-0.3, u+1),
    (q_clip_end, u+0.7),
    (q_clip_end, u),
    (a-edge, u),
    (a, u-edge),
    (a, b),
    (q_seal_center-q_seal_half, b),
    (q_seal_center-q_seal_half, q_seal_root),
    (q_seal_center+q_seal_half, q_seal_root),
    (q_seal_center+q_seal_half, b),
    (q_end-3, b),
    (q_end-3, b+0.6),
    (q_end-2.6, b+1),
    (q_end-edge, b+1),
    (q_end, b+1-edge),
    (q_end, f+edge),
    (q_end-edge, f),
    (-P["qInsert"]+0.4, f),
    (-P["qInsert"], f+0.4)
]

quick = turned_x(quick_profile)
supply = as_shape(quick.translate((L/2, S, 0)))
return_port = as_shape(quick.translate((L/2, -S, 0)))

# The plate heat exchanger has its long side along Y and its center at X=-56.
CL, CW, CH = P["chL"], P["chW"], P["chH"]
N = int(P["chN"])
F, E = P["chF"], P["chE"]
pitch = (CH-2*E)/N
gap = pitch-F
half_gap = gap/2
web = P["chWall"]
header_dx = P["chHeaderOffset"]
header_web = P["chHeaderWall"]
tie_r = P["chBoltHole"]/2
bolt_r = P["chBoltD"]/2

tie_pts = [
    (sx*(CW/2-P["chBoltOffset"]), sy*(CL/2-P["chBoltOffset"]))
    for sx in signs for sy in signs
]

assert gap > 0
assert 2*(f+header_web) < header_dx

# Each plate has two sets of header holes for hot and cold fluids and four tie rod holes.
sheet = rounded_block(CW, CL, 0, F, P["corner"])

sheet_tools = [
    cylinder(f, -0.5, F+0.5, sx*header_dx, sy*S)
    for sx in signs for sy in signs
]

sheet_tools.extend([
    cylinder(tie_r, -0.5, F+0.5, px, py)
    for px, py in tie_pts
])

sheet = sheet.cut(compound(sheet_tools))

# The top and bottom end plates have separate inlet and outlet holes and screw counterbores.
lower_cap = rounded_block(CW, CL, 0, E, P["corner"])
lower_cap = soft_chamfer(lower_cap, "<Z", 0.3)

lower_tools = [
    cylinder(f, -1, E+1, 0, sy*S)
    for sy in signs
]

lower_tools.extend([
    cylinder(bolt_r, 0.5, E+0.5, px, py)
    for px, py in tie_pts
])

lower_cap = lower_cap.cut(compound(lower_tools))

upper_cap = rounded_block(CW, CL, 0, E, P["corner"])
upper_cap = soft_chamfer(upper_cap, ">Z", 0.3)

upper_tools = [
    cylinder(f, -1, E+1, 0, sy*S)
    for sy in signs
]

upper_tools.extend([
    cylinder(tie_r, -0.5, E+0.5, px, py)
    for px, py in tie_pts
])

upper_cap = upper_cap.cut(compound(upper_tools))

upper_seats = [
    cylinder(P["chBoltSeat"]/2, E-P["chBoltDepth"], E+0.5, px, py)
    for px, py in tie_pts
]

upper_cap = upper_cap.cut(compound(upper_seats))
upper_cap = upper_cap.translate((0, 0, CH-E))

# A thin-walled perimeter sealing frame preserves actual fluid cavities between plates.
frame_w = CW-2*P["chInset"]
frame_l = CL-2*P["chInset"]
frame_r = 5


def gap_frame(height):
    outer = rounded_block(frame_w, frame_l, 0, height, frame_r)
    inner = rounded_block(
        frame_w-2*web, frame_l-2*web,
        -0.2, height+0.2, frame_r-web
    )
    return outer.cut(inner)


full_frame = gap_frame(gap)
end_frame = gap_frame(half_gap)

header_seal = annulus(f, f+header_web, gap)
header_end_seal = annulus(f, f+header_web, half_gap)
tie_sleeve = annulus(tie_r, tie_r+0.5, gap)
tie_end_sleeve = annulus(tie_r, tie_r+0.5, half_gap)

# Oblong distribution chambers at the ends route the central external ports to the corresponding header holes.
dist_outer = (cq.Workplane("XY")
              .slot2D(header_dx+2*(f+header_web), 2*(f+header_web))
              .extrude(half_gap))

dist_inner = (cq.Workplane("XY")
              .slot2D(header_dx+2*f, 2*f)
              .extrude(half_gap+0.4)
              .translate((0, 0, -0.2)))

distributor = dist_outer.cut(dist_inner)

ch_members = [lower_cap, upper_cap]

for n in range(N):
    sheet_z = E+half_gap+n*pitch
    ch_members.append(sheet.translate((0, 0, sheet_z)))

# Adjacent flow gaps alternate which header holes are sealed.
for n in range(N-1):
    z = E+half_gap+n*pitch+F
    ch_members.append(full_frame.translate((0, 0, z)))
    sealed_x = header_dx if n % 2 == 0 else -header_dx

    for sy in signs:
        ch_members.append(
            header_seal.translate((sealed_x, sy*S, z))
        )

    for px, py in tie_pts:
        ch_members.append(
            tie_sleeve.translate((px, py, z))
        )

for side in signs:
    z = E if side < 0 else CH-E-half_gap
    active_x = side*header_dx
    ch_members.append(end_frame.translate((0, 0, z)))

    for sy in signs:
        ch_members.append(
            distributor.translate((active_x/2, sy*S, z))
        )
        ch_members.append(
            header_end_seal.translate((-active_x, sy*S, z))
        )

    for px, py in tie_pts:
        ch_members.append(
            tie_end_sleeve.translate((px, py, z))
        )

# The plate heat exchanger has two stepped through-bore fittings on top.
cp_h = P["chPortH"]

ch_top_port = turned([
    (0, u-0.4),
    (0.4, u),
    (3.6, u),
    (4, u-0.4),
    (4, b),
    (cp_h-4, b),
    (cp_h-4, b+0.6),
    (cp_h-3.6, b+1),
    (cp_h-1.4, b+1),
    (cp_h-1, b+0.6),
    (cp_h-1, b),
    (cp_h-edge, b),
    (cp_h, b-edge),
    (cp_h, f+edge),
    (cp_h-edge, f),
    (0, f)
])

ch_bottom_port = turned([
    (-P["chInsert"], b-0.5),
    (-P["chInsert"]+0.5, b),
    (0, b),
    (0, f),
    (-P["chInsert"]+0.4, f),
    (-P["chInsert"], f+0.4)
])

for sy in signs:
    ch_members.append(ch_top_port.translate((0, sy*S, CH)))
    ch_members.append(ch_bottom_port.translate((0, sy*S, 0)))

ch_bolt = fastener(
    bolt_r, P["chBoltHead"],
    CH-P["chBoltDepth"]-0.5,
    4+P["chBoltDepth"]
)

for px, py in tie_pts:
    ch_members.append(
        ch_bolt.translate((px, py, CH-P["chBoltDepth"]))
    )

chiller = compound(ch_members).translate((-X0, 0, Z0))


# The mass-equivalent core is represented by a three-stage revolved solid.
def equivalent_core(radius, height, target_kg, is_pump):
    upper_r = radius-10.6
    middle_r = radius-2-t-0.6
    nose_r = radius-12
    upper_z = height-t
    shoulder_z = height-17
    middle_bottom = P["port"]+f+1 if is_pump else 22

    target_volume = target_kg*1000000/P["rhoAluminum"]
    upper_volume = math.pi*upper_r**2*(upper_z-shoulder_z)
    middle_volume = math.pi*middle_r**2*(shoulder_z-middle_bottom)

    nose_length = (
        (target_volume-upper_volume-middle_volume)
        / (math.pi*nose_r**2)
    )

    nose_bottom = middle_bottom-nose_length

    assert nose_length > 0 and nose_bottom > t+1

    return turned([
        (nose_bottom, 0),
        (nose_bottom, nose_r),
        (middle_bottom, nose_r),
        (middle_bottom, middle_r),
        (shoulder_z, middle_r),
        (shoulder_z, upper_r),
        (upper_z, upper_r),
        (upper_z, 0)
    ])


# The valve and pump share the same aluminum housing manufacturing profile.
def motor_shell(radius, height):
    R = radius
    h = height
    zi = P["inletInsert"]
    ri = P["inletR"]
    fh = P["flangeH"]
    band = P["flangeBand"]

    return turned([
        (-zi, ri-0.5),
        (-zi+0.5, ri),
        (0, ri),
        (0, R-edge),
        (edge, R),
        (fh-edge, R),
        (fh, R-edge),
        (fh, R-1),
        (fh+band, R-1),
        (fh+band, R-2),
        (h-18, R-2),
        (h-18, R-0.4),
        (h-17.6, R),
        (h-12.4, R),
        (h-12, R-0.4),
        (h-12, R-7),
        (h-10, R-7),
        (h-10, R-6.5),
        (h-9.5, R-6),
        (h-0.8, R-6),
        (h, R-6.8),
        (h, 0),
        (h-t, 0),
        (h-t, R-6-t),
        (h-15, R-6-t),
        (h-15, R-2-t),
        (t, R-2-t),
        (t, f),
        (-zi+0.4, f),
        (-zi, f+0.4)
    ])


def cooling_fin(radius, height, start_z):
    fw = P["finWidth"]
    rinner = radius-P["finDepth"]
    top_z = height-18.25

    return (cq.Workplane("XZ")
            .polyline([
                (rinner, start_z),
                (radius-0.65, start_z),
                (radius, start_z+0.65),
                (radius, top_z-0.65),
                (radius-0.65, top_z),
                (rinner, top_z)
            ])
            .close().extrude(fw)
            .translate((0, fw/2, 0)))


# The electrical socket is modeled as a solid with a thin-walled receptacle cavity and three locating pins.
def electric_socket(radius, height):
    end_x = radius+20
    center_z = height-9

    housing = (cq.Workplane("XY")
               .box(P["plugL"], P["plugW"], P["plugH"])
               .edges("|X").fillet(2)
               .translate((end_x-P["plugL"]/2, 0, center_z)))

    housing = soft_chamfer(housing, ">X", 0.45)
    socket_depth = P["plugDepth"]

    socket = (cq.Workplane("XY")
              .box(socket_depth+1, P["plugW"]-4, P["plugH"]-4)
              .edges("|X").fillet(1)
              .translate((end_x-(socket_depth-1)/2, 0, center_z)))

    housing = housing.cut(socket)
    pin_length = socket_depth+P["pinBeyond"]

    pin = (cq.Workplane("XY")
           .box(pin_length, 2, 1)
           .faces(">X").chamfer(0.2)
           .translate((end_x-socket_depth+pin_length/2, 0, center_z)))

    pins = [pin.translate((0, j*4, 0)) for j in (-1, 0, 1)]

    return housing, pins


# The pump outlet extends 40 along positive X at a center height of 24.
def pump_discharge(radius):
    xe = radius+P["out"]
    groove_center = xe-8
    groove_half = P["cord"]+0.15
    collar_r = u-0.2

    profile = [
        (radius-4.8, 0),
        (radius-4.8, b),
        (radius-4.4, b),
        (radius-4.4, collar_r-0.5),
        (radius-3.9, collar_r),
        (radius+0.4, collar_r),
        (radius+1, collar_r-edge),
        (radius+1, b),
        (groove_center-groove_half, b),
        (groove_center-groove_half, b-P["sealDepth"]),
        (groove_center+groove_half, b-P["sealDepth"]),
        (groove_center+groove_half, b),
        (xe-4, b),
        (xe-4, b+1.4),
        (xe-3.4, b+2),
        (xe-edge, b+2),
        (xe, b+2-edge),
        (xe, 0)
    ]

    outer = turned_x(profile).translate((0, 0, P["port"]))

    drill = turned_x([
        (radius-10, 0),
        (radius-10, f),
        (xe-edge, f),
        (xe+0.5, f+edge+0.5),
        (xe+0.5, 0)
    ]).translate((0, 0, P["port"]))

    return outer, drill


def build_motor(is_pump):
    if is_pump:
        R = P["pD"]/2
        h = P["pH"]
        core_mass = P["pCoreKg"]
        fin_start = P["pFinStart"]
    else:
        R = P["vD"]/2
        h = P["vH"]
        core_mass = P["vCoreKg"]
        fin_start = P["vFinStart"]

    housing = motor_shell(R, h)
    socket, pins = electric_socket(R, h)
    additions = [socket]

    # Sixteen axial cooling fins are merged into the housing as a single tool group.
    regular_fin = cooling_fin(R, h, fin_start)

    for index in range(int(P["finN"])):
        angle = index*360/P["finN"]

        if is_pump and index == 0:
            fin = cooling_fin(R, h, fin_start+1.5)
        else:
            fin = regular_fin

        additions.append(
            fin.rotate((0, 0, 0), (0, 0, 1), angle)
        )

    port_drills = []

    if not is_pump:
        # A revolved profile forms the central inlet, supplemented by four peripheral valve ports.
        stem = turned([
            (-stem_depth, 0),
            (-stem_depth, stem_r-0.5),
            (-stem_depth+0.5, stem_r),
            (0.5, stem_r),
            (0.5, 0)
        ])

        for sx in signs:
            for sy in signs:
                px = sx*P["stem"]
                py = sy*P["stem"]

                additions.append(stem.translate((px, py, 0)))

                port_drills.append(
                    cylinder(stem_bore, -stem_depth-0.5, t+1, px, py)
                )

    housing = housing.union(compound(additions))

    if is_pump:
        nozzle, discharge_drill = pump_discharge(R)
        housing = housing.union(nozzle)
        housing = housing.cut(discharge_drill)

    # The drive cover has four counterbores and hex fasteners.
    bolt_offset = (R-3.2)/math.sqrt(2)

    bolt_points = [
        (sx*bolt_offset, sy*bolt_offset)
        for sx in signs for sy in signs
    ]

    bolt_seat_z = h-12-P["motorBoltDepth"]
    drill_bottom = h-16.5

    bolt_drill = turned([
        (drill_bottom, 0),
        (drill_bottom, P["motorBoltD"]/2+0.05),
        (bolt_seat_z, P["motorBoltD"]/2+0.05),
        (bolt_seat_z, P["motorBoltSeat"]/2),
        (h-11.5, P["motorBoltSeat"]/2),
        (h-11.5, 0)
    ])

    for px, py in bolt_points:
        port_drills.append(bolt_drill.translate((px, py, 0)))

    housing = housing.cut(compound(port_drills))

    bolt = fastener(
        P["motorBoltD"]/2, P["motorBoltHead"],
        bolt_seat_z-drill_bottom-0.15,
        4+P["motorBoltDepth"]
    )

    core = equivalent_core(R, h, core_mass, is_pump)
    members = [housing, core]
    members.extend(pins)

    for px, py in bolt_points:
        members.append(bolt.translate((px, py, bolt_seat_z)))

    return compound(members)


# The water pump is at the rear and the five-way valve is at the front.
pump = build_motor(True).translate((X0, S, Z0))
valve = build_motor(False).translate((X0, -S, Z0))

# All six separate assembly components are modeled as solids or composite solids.
PARTS = {
    "Engineering Plastic Manifold": as_shape(manifold),
    "Five-Way Electronic Water Valve": as_shape(valve),
    "Electronic Water Pump": as_shape(pump),
    "Plate Heat Exchanger": as_shape(chiller),
    "Supply Quick-Connect Fitting": as_shape(supply),
    "Return Quick-Connect Fitting": as_shape(return_port)
}

MATERIALS = {
    "Engineering Plastic Manifold": "polymer",
    "Five-Way Electronic Water Valve": "aluminumCast",
    "Electronic Water Pump": "aluminumCast",
    "Plate Heat Exchanger": "steel",
    "Supply Quick-Connect Fitting": "polymer",
    "Return Quick-Connect Fitting": "polymer"
}

# The equivalent mass of each assembly is based on its primary material. The core solid includes the assumed drive mass.
DENSITIES = {
    "Engineering Plastic Manifold": P["rhoPlastic"],
    "Five-Way Electronic Water Valve": P["rhoAluminum"],
    "Electronic Water Pump": P["rhoAluminum"],
    "Plate Heat Exchanger": P["rhoSteel"],
    "Supply Quick-Connect Fitting": P["rhoPlastic"],
    "Return Quick-Connect Fitting": P["rhoPlastic"]
}

result = compound(list(PARTS.values()))

# Component offsets for the exploded view are in millimeters; exported solids remain in their normal assembled positions.
EXPLODE = {
    "Engineering Plastic Manifold": (0, 0, 0),
    "Five-Way Electronic Water Valve": (
        P["explodeMotorX"], -P["explodeMotorY"], P["explodeValveZ"]
    ),
    "Electronic Water Pump": (
        P["explodeMotorX"], P["explodeMotorY"], P["explodePumpZ"]
    ),
    "Plate Heat Exchanger": (
        P["explodeChX"], 0, P["explodeChZ"]
    ),
    "Supply Quick-Connect Fitting": (
        P["explodeQX"], P["explodeQY"], 0
    ),
    "Return Quick-Connect Fitting": (
        P["explodeQX"], -P["explodeQY"], 0
    )
}

# Additional engineering quantities include volume, component masses and total mass, calculated from the solids and component densities.
inner_frame_w = frame_w-2*web
inner_frame_l = frame_l-2*web
inner_frame_r = frame_r-web

projected_area = (
    inner_frame_w*inner_frame_l
    - (4-math.pi)*inner_frame_r**2
    - 4*math.pi*(f+header_web)**2
    - 4*math.pi*(tie_r+0.5)**2
)

exchange_area = (N-2)*projected_area/100

METRICS = [
    {
        "label": "Separate Component Count",
        "value": round(float(len(PARTS)), 2),
        "unit": "pcs",
        "note": "Manifold, valve, pump, plate heat exchanger and two quick-connect fittings"
    },
    {
        "label": "Total Main Passage Drill Depth",
        "value": round(2*(L-P["end"]), 2),
        "unit": "mm",
        "note": "Two horizontal main bores 16 mm in diameter, excluding vertical branch bores"
    },
    {
        "label": "Heat Exchanger Plate Count",
        "value": round(float(N), 2),
        "unit": "plates",
        "note": "Excludes the two end plates at the top and bottom"
    },
    {
        "label": "Clear Flow Gap Between Plates",
        "value": round(gap, 3),
        "unit": "mm",
        "note": "Plate pitch minus single plate thickness"
    },
    {
        "label": "Effective Projected Thermal Area",
        "value": round(exchange_area, 2),
        "unit": "cm²",
        "note": "Includes only plates with full flow gaps on both sides, excluding the annular areas around holes and any area gain from embossing"
    }
]
