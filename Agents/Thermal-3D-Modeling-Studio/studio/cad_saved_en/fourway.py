import cadquery as cq
import math

P = {
    "scheme": 1,
    "D": 34.0, "L": 110.0,
    "t1": 3.0, "t2": 2.2, "t3": 2.0,
    "d": 12.7, "w": 1.0, "h": 32.0, "p": 22.0,
    "portInsert": 5.0,
    "c": 3.0, "k": 0.5, "n": 80.0,
    "v": 14.0, "u": 45.0, "y": 16.0, "z": -22.0, "e": 12.0,
    "capillaryInsert": 3.0,
    "a": 39.0, "j": 3.0, "rod": 2.0, "piston": 7.0,
    "pistonClearance": 0.2,
    "seatLength": 62.0, "seatWidth": 16.0, "seatThickness": 3.0,
    "blockLength": 38.0, "blockWidth": 16.0, "blockHeight": 12.5,
    "slidePosition": -1,
    "passageWidth": 11.8, "passageDepth": 5.3,
    "coil": 25.0, "post": 16.0,
    "earX": 7.0, "earY": 8.0, "earZ": 8.0,
    "earOffset": 16.0, "earEngagement": 1.5,
    "mountHole": 4.5,
    "plugX": 14.0, "plugY": 6.0, "plugZ": 10.0,
    "ringLip": 0.25, "ringRadius": 0.85,
    "bevel": 0.45, "gap": 12.0,
    "cornerRadius": 2.0, "slideRadius": 2.5,
    "pilotChamfer": 0.6,
    "saddleLength": 30.0, "saddleWidth": 11.0,
    "saddleInset": 2.0, "saddleOverlap": 3.0,
    "pilotChamberLength": 26.0, "pilotChamberRadius": 2.0,
    "pilotBoreRadius": 3.5, "pilotBoreFloor": 5.0,
    "postRadius": 5.4, "postShoulder": 7.3,
    "postCapHeight": 1.6, "postBaseGap": 1.0,
    "coilFlange": 1.5, "coilCoreRadius": 6.5,
    "coilOuterInset": 0.5,
    "armatureClearance": 0.05,
    "bridgeWidth": 5.0, "bridgeInset": 0.35,
    "bridgeExtension": 1.5,
    "labelDepth": 0.3, "socketDiameter": 2.4,
    "socketDepth": 4.0, "socketPitch": 6.0,
    "cu": 8.96, "ss": 7.90, "brass": 8.50,
    "polymer": 1.40, "rubber": 1.15,
    "pc": 75000, "ps": 20000,
}

# Option 1: baseline copper shell; Option 2: thin-wall copper shell; Option 3: thin-wall stainless steel shell.
scheme = int(P["scheme"])
thicknesses = (P["t1"], P["t2"], P["t3"])
assert scheme in (1, 2, 3)
t = thicknesses[scheme - 1]
DENSITY = P["ss"] if scheme == 3 else P["cu"]

R = P["D"] / 2
B = P["L"] / 2
Ri = R - t
pr = P["d"] / 2
pi_r = pr - P["w"]
cr = P["c"] / 2
ci = cr - P["k"]
pitch = P["p"]
port_x = (-pitch, 0.0, pitch)
port_z = R - P["portInsert"]
bevel = P["bevel"]
lip = P["ringLip"]
seal_r = P["ringRadius"]
py = -P["z"]
pz = P["y"]
pv = P["v"] / 2
pu = P["u"] / 2
span = math.hypot(py, pz)
tilt = math.degrees(math.atan2(pz, py))
origin = (0, 0, 0)
axis_x = (1, 0, 0)
axis_y = (0, 1, 0)
axis_z = (0, 0, 1)

assert Ri > pr and pi_r > 0 and ci > 0
assert P["portInsert"] > t
assert P["p"] > P["d"]
assert P["slidePosition"] in (-1, 1)


def cylinder_x(x0, length, radius, y=0.0, z=0.0):
    return (cq.Workplane("YZ", origin=(x0, y, z))
            .circle(radius).extrude(length))


def cylinder_z(z0, length, radius, x=0.0, y=0.0):
    return (cq.Workplane("XY", origin=(x, y, z0))
            .circle(radius).extrude(length))


def turn_x(profile):
    return (cq.Workplane("XZ").polyline(profile).close()
            .revolve(360, (0, 0), (1, 0)))


def turn_z(profile):
    return (cq.Workplane("XZ").polyline(profile).close()
            .revolve(360, (0, 0), (0, 1)))


def rounded(wp, selector, radius):
    for f in (1.0, 0.5):
        try:
            return wp.edges(selector).fillet(radius * f)
        except Exception:
            continue
    return wp.edges(selector).fillet(radius * 0.25)


def edge_chamfer(wp, face, size, circular=False):
    sel = "%CIRCLE" if circular else "not %CIRCLE"
    for f in (1.0, 0.5, 0.25):
        try:
            return wp.faces(face).edges(sel).chamfer(size * f)
        except Exception:
            continue
    return wp


# The main valve shell has a horizontal axis along X, a true bore and four radial port tube holes.
barrel_envelope = cylinder_x(-B, 2 * B, R)
barrel_outer = edge_chamfer(barrel_envelope, "<X", bevel, True)
barrel_outer = edge_chamfer(barrel_outer, ">X", bevel, True)
inner_tool = cylinder_x(-B - 1.0, 2 * B + 2.0, Ri)
unported_shell = barrel_outer.cut(inner_tool)

radial_tools = [
    cq.Solid.makeCylinder(
        pr, R + 1.0 - pr,
        cq.Vector(0, 0, pr), cq.Vector(0, 0, 1)
    )
]
for x in port_x:
    radial_tools.append(
        cq.Solid.makeCylinder(
            pr, R + 1.0 - pr,
            cq.Vector(x, 0, -pr), cq.Vector(0, 0, -1)
        )
    )
barrel = unported_shell.cut(cq.Compound.makeCompound(radial_tools))

# The end caps fit into the shell and have central through-holes for the capillaries.
cap_right = cylinder_x(B - P["j"], P["j"], Ri)
cap_right = edge_chamfer(cap_right, ">X", bevel, True)
cap_right = cap_right.cut(
    cylinder_x(B - P["j"] - 1.0, P["j"] + 2.0, cr)
)
cap_left = cap_right.rotate(origin, axis_y, 180)
caps = cq.Compound.makeCompound([cap_left.val(), cap_right.val()])

# The D, E, S, C port tubes have equal cut lengths, true through-bores and chamfered ends.
# The underside of each raised braze ring follows the outer cylindrical surface of the main valve without penetrating the shell.
port_outer = cylinder_z(port_z, P["h"], pr)
port_outer = edge_chamfer(port_outer, ">Z", bevel, True)
port_bore = cylinder_z(port_z - 1.0, P["h"] + 2.0, pi_r)
port_tube = port_outer.cut(port_bore)

collar = turn_z([
    (pr - lip, port_z),
    (pr + seal_r, port_z),
    (pr + seal_r, R + lip),
    (pr + lip, R + seal_r),
    (pr - lip, R + seal_r),
])
collar = collar.cut(barrel_envelope)
port_d = port_tube.union(collar)
down_port = port_d.rotate(origin, axis_x, 180)
lower_ports = [down_port.translate((x, 0, 0)) for x in port_x]
ports = cq.Compound.makeCompound(
    [port_d.val()] + [obj.val() for obj in lower_ports]
)

# The three holes in the fixed valve seat align with the bores of the E, S, C port tubes, respectively.
# The bottom face is flush with the port tube ends. The outer edge follows the valve body ID for each option.
seat_t = P["seatThickness"]
seat_top = -port_z + seat_t
seat = (cq.Workplane("XY")
        .box(P["seatLength"], P["seatWidth"], seat_t)
        .translate((0, 0, -port_z + seat_t / 2)))
seat = rounded(seat, "|Z", P["cornerRadius"])
seat = (seat.faces(">Z").workplane()
        .pushPoints([(x, 0) for x in port_x])
        .hole(2 * pi_r))
seat = seat.cut(unported_shell)

# The lower obround flow chamber of the valve slide connects two adjacent ports. The upper through-hole fits the piston rod.
slide_x = P["slidePosition"] * pitch / 2
slide_h = P["blockHeight"]
slide = cq.Workplane("XY").box(
    P["blockLength"], P["blockWidth"], slide_h
)
slide = rounded(slide, "|Z", P["slideRadius"])
slide = edge_chamfer(slide, ">Z", bevel)
slide = (slide.faces("<Z").workplane()
         .slot2D(pitch + P["passageWidth"], P["passageWidth"])
         .cutBlind(-P["passageDepth"]))
slide = slide.translate((slide_x, 0, seat_top + slide_h / 2))
slide = slide.cut(cylinder_x(-B, 2 * B, P["rod"]))

assert seat_top + P["passageDepth"] < -P["rod"]
assert seat_top + slide_h > P["rod"]

# The two pistons, connecting rod and radial seal grooves are modeled using a single revolved profile.
a = P["a"]
pw = P["piston"]
shaft_r = P["rod"]
piston_r = Ri - P["pistonClearance"]
groove_root = Ri - 2 * seal_r
groove_w = 2 * seal_r + lip
near = a - pw / 2
far = a + pw / 2

assert far < B - P["j"]
assert near > P["seatLength"] / 2
assert groove_root > shaft_r

piston_half = [
    (near, shaft_r),
    (near, piston_r - bevel),
    (near + bevel, piston_r),
    (a - groove_w / 2, piston_r),
    (a - groove_w / 2, groove_root),
    (a + groove_w / 2, groove_root),
    (a + groove_w / 2, piston_r),
    (far - bevel, piston_r),
    (far, piston_r - bevel),
    (far, 0),
]
piston_profile = [
    (-x, radius) for x, radius in reversed(piston_half)
] + piston_half
pistons = turn_x(piston_profile)

seals = cq.Compound.makeCompound([
    cq.Solid.makeTorus(
        Ri - seal_r, seal_r,
        cq.Vector(s * a, 0, 0), cq.Vector(1, 0, 0)
    )
    for s in (-1, 1)
])

# Each capillary consists of two straight axial sections, two 90-degree arcs and a straight middle section.
# The bend radius is derived from the specified developed length of 80 mm. Both ends are modeled with actual insertion depths.
x_main = B - P["j"]
x_pilot = pu - P["capillaryInsert"]
x_peak = B + P["e"]
bend_r = (
    2 * x_peak - x_main - x_pilot + span - P["n"]
) / (4 - math.pi)
x_tangent = x_peak - bend_r
cross_length = span - 2 * bend_r

assert bend_r > cr
assert cross_length > 0
assert x_tangent >= B
assert x_tangent > x_main and x_tangent > x_pilot

cap_run_main = (
    cq.Workplane("YZ", origin=(x_main, 0, 0))
    .circle(cr).circle(ci).extrude(x_tangent - x_main)
)
cap_run_pilot = (
    cq.Workplane("YZ", origin=(x_pilot, span, 0))
    .circle(cr).circle(ci).extrude(x_tangent - x_pilot)
)

quarter_bend = (
    cq.Workplane("XZ")
    .pushPoints([(bend_r, 0)]).circle(cr)
    .pushPoints([(bend_r, 0)]).circle(ci)
    .revolve(90, (0, 0), (0, 1))
)
bend_low = (quarter_bend.rotate(origin, axis_z, -90)
            .translate((x_tangent, bend_r, 0)))
bend_high = quarter_bend.translate(
    (x_tangent, span - bend_r, 0)
)
cap_cross = (
    cq.Workplane("XZ", origin=(x_peak, span - bend_r, 0))
    .circle(cr).circle(ci).extrude(cross_length)
)

cap_flat = (cap_run_main.union(bend_low)
            .union(cap_cross).union(bend_high)
            .union(cap_run_pilot))
capillary_right = cap_flat.rotate(origin, axis_x, tilt)
capillary_left = (cap_flat.rotate(origin, axis_y, 180)
                  .rotate(origin, axis_x, tilt))
capillaries = cq.Compound.makeCompound([
    capillary_left.val(), capillary_right.val()
])

# The pilot valve body has an axial valve chamber, stepped sockets at both ends and a vertical blind armature cavity.
pilot = cylinder_x(-pu, 2 * pu, pv, py, pz)
pilot = edge_chamfer(pilot, "<X", P["pilotChamfer"], True)
pilot = edge_chamfer(pilot, ">X", P["pilotChamfer"], True)

# The curved support seat conforms to the outer surface of the main valve.
saddle_start = R - P["saddleInset"]
saddle_end = span - pv + P["saddleOverlap"]
saddle = cq.Workplane("XY").box(
    P["saddleLength"],
    saddle_end - saddle_start,
    P["saddleWidth"]
)
saddle = rounded(saddle, "|Y", P["cornerRadius"])
saddle = (saddle.translate((0, (saddle_start + saddle_end) / 2, 0))
          .rotate(origin, axis_x, tilt))
saddle = saddle.cut(barrel_envelope)
pilot = pilot.union(saddle)

# The pilot valve has two mounting lugs with standard M4 clearance holes.
ear = cq.Workplane("XY").box(P["earX"], P["earY"], P["earZ"])
ear = rounded(ear, "|Z", P["cornerRadius"])
ear = ear.faces(">Z").workplane().hole(P["mountHole"])
ear_y = py + pv + P["earY"] / 2 - P["earEngagement"]
ears = cq.Compound.makeCompound([
    ear.translate((s * P["earOffset"], ear_y, pz)).val()
    for s in (-1, 1)
])
pilot = pilot.union(ears)

# The coil mounting post has a support shoulder.
coil_bottom = pz + pv + P["postBaseGap"]
coil_top = coil_bottom + P["post"]
post_r = P["postRadius"]
shoulder_r = P["postShoulder"]
post_top = coil_top + P["postCapHeight"]

post = turn_z([
    (0, pz),
    (post_r, pz),
    (post_r, coil_bottom - 2.3),
    (shoulder_r, coil_bottom - 2.3),
    (shoulder_r, coil_bottom - bevel),
    (shoulder_r - bevel, coil_bottom),
    (post_r, coil_bottom),
    (post_r, post_top - bevel),
    (post_r - bevel, post_top),
    (0, post_top),
]).translate((0, py, 0))
pilot = pilot.union(post)

chamber_half = P["pilotChamberLength"] / 2
chamber_r = P["pilotChamberRadius"]
pilot_tool_half = [
    (chamber_half, chamber_r),
    (chamber_half, ci),
    (x_pilot, ci),
    (x_pilot, cr),
    (pu + 1.0, cr),
    (pu + 1.0, 0),
]
pilot_axial_tool = turn_x(
    [(-x, radius) for x, radius in reversed(pilot_tool_half)]
    + pilot_tool_half
).translate((0, py, pz))

pilot_floor = pz - P["pilotBoreFloor"]
pilot_vertical_tool = cylinder_z(
    pilot_floor, coil_top - pilot_floor,
    P["pilotBoreRadius"], 0, py
)
pilot_tool = pilot_axial_tool.union(pilot_vertical_tool)
pilot = pilot.cut(pilot_tool)

# The moving pilot armature retains axial travel clearances at both ends and a reduced-diameter middle section.
arm_r = P["pilotBoreRadius"] - P["armatureClearance"]
arm_low = pilot_floor + 0.7
arm_high = coil_top - 1.0
armature = turn_z([
    (0, arm_low),
    (arm_r - bevel, arm_low),
    (arm_r, arm_low + bevel),
    (arm_r, pz + 2.3),
    (shaft_r, pz + 2.3),
    (shaft_r, pz + 5.8),
    (arm_r, pz + 5.8),
    (arm_r, arm_high - bevel),
    (arm_r - bevel, arm_high),
    (0, arm_high),
]).translate((0, py, 0))

# The upper and lower flanges and insulating sleeve of the coil bobbin are revolved as one piece.
coil_r = P["coil"] / 2
core_r = P["coilCoreRadius"]
flange = P["coilFlange"]
winding_r = coil_r - P["coilOuterInset"]
coil_mid = (coil_bottom + coil_top) / 2

assert post_r < core_r < winding_r
assert 2 * flange < P["post"]

bobbin = turn_z([
    (post_r, coil_bottom),
    (coil_r - bevel, coil_bottom),
    (coil_r, coil_bottom + bevel),
    (coil_r, coil_bottom + flange),
    (core_r, coil_bottom + flange),
    (core_r, coil_top - flange),
    (coil_r, coil_top - flange),
    (coil_r, coil_top - bevel),
    (coil_r - bevel, coil_top),
    (post_r, coil_top),
]).translate((0, py, 0))

# The winding is modeled as an equivalent annular envelope rather than individual turns of enameled wire.
winding = (
    cq.Workplane("XY", origin=(0, py, coil_bottom + flange))
    .circle(winding_r).circle(core_r)
    .extrude(P["post"] - 2 * flange)
)

# The electrical connector has a rounded housing, a shallow marking recess and two blind pin holes.
plug = cq.Workplane("XY").box(P["plugX"], P["plugY"], P["plugZ"])
plug = rounded(plug, "|Y", P["cornerRadius"])
plug = (plug.faces(">Y").workplane(centerOption="CenterOfMass")
        .rect(P["plugX"] - 4.0, P["plugZ"] - 4.0)
        .cutBlind(-P["labelDepth"]))

socket_tools = cq.Compound.makeCompound([
    cq.Solid.makeCylinder(
        P["socketDiameter"] / 2,
        P["socketDepth"] + 0.5,
        cq.Vector(s * P["socketPitch"] / 2, P["plugY"] / 2 + 0.5, 0),
        cq.Vector(0, -1, 0)
    )
    for s in (-1, 1)
])
plug = plug.cut(socket_tools)
plug = plug.translate((0, py + coil_r + P["plugY"] / 2, coil_mid))

bridge_start = coil_r - P["bridgeInset"]
bridge_end = coil_r + P["bridgeExtension"]
bridge = (cq.Workplane("XY")
          .box(P["bridgeWidth"], bridge_end - bridge_start,
               P["post"] - 1.6)
          .translate((0, py + (bridge_start + bridge_end) / 2, coil_mid)))
bobbin = bobbin.union(bridge).union(plug)

# The compound retains separate parts and material boundaries for sectioning and individual hiding.
PARTS = {
    "Main Valve Shell": barrel.val(),
    "End Caps": caps,
    "Four Copper Port Tubes": ports,
    "Twin Capillaries": capillaries,
    "Three-Port Valve Seat": seat.val(),
    "Valve Slide": slide.val(),
    "Twin-Piston Connecting Rod": pistons.val(),
    "Piston Seal Ring": seals,
    "Pilot Valve Body": pilot.val(),
    "Pilot Armature": armature.val(),
    "Solenoid Winding": winding.val(),
    "Coil Bobbin and Plug": bobbin.val(),
}

MATERIALS = {
    "Main Valve Shell": "steel" if scheme == 3 else "copper",
    "End Caps": "copper",
    "Four Copper Port Tubes": "copper",
    "Twin Capillaries": "copper",
    "Three-Port Valve Seat": "brass",
    "Valve Slide": "polymerLight",
    "Twin-Piston Connecting Rod": "steel",
    "Piston Seal Ring": "rubber",
    "Pilot Valve Body": "brass",
    "Pilot Armature": "steelDark",
    "Solenoid Winding": "copperWire",
    "Coil Bobbin and Plug": "polymer",
}

DENSITIES = {
    "Main Valve Shell": DENSITY,
    "End Caps": P["cu"],
    "Four Copper Port Tubes": P["cu"],
    "Twin Capillaries": P["cu"],
    "Three-Port Valve Seat": P["brass"],
    "Valve Slide": P["polymer"],
    "Twin-Piston Connecting Rod": P["ss"],
    "Piston Seal Ring": P["rubber"],
    "Pilot Valve Body": P["brass"],
    "Pilot Armature": P["ss"],
    "Solenoid Winding": P["cu"],
    "Coil Bobbin and Plug": P["polymer"],
}

result = cq.Compound.makeCompound(list(PARTS.values()))
scheme_names = ("Baseline Copper Shell", "Reduced-Wall Copper Shell", "Stainless Steel Shell")
NAME = "4-way Reversing Valve ·" + scheme_names[scheme - 1]

# All three options use tube blanks before hole cutting to calculate material purchase quantities.
# This calculation is independent of the net solid volume and mass of the complete assembly.
# End caps, filler metal, valve internals, the pilot valve and solenoid accessories are excluded.
def tube_stock_volume(outer_diameter, wall, length):
    return math.pi * wall * (outer_diameter - wall) * length


port_stock = 4 * tube_stock_volume(P["d"], P["w"], P["h"])
capillary_stock = 2 * tube_stock_volume(P["c"], P["k"], P["n"])
common_copper_g = (port_stock + capillary_stock) * P["cu"] / 1000.0

comparison = []
for idx, wall in enumerate(thicknesses):
    barrel_stock = tube_stock_volume(P["D"], wall, P["L"])
    copper_g = common_copper_g
    stainless_g = 0.0
    if idx == 2:
        stainless_g = barrel_stock * P["ss"] / 1000.0
    else:
        copper_g += barrel_stock * P["cu"] / 1000.0
    copper_cost = copper_g * P["pc"] / 1000000.0
    stainless_cost = stainless_g * P["ps"] / 1000000.0
    total_cost = copper_cost + stainless_cost
    comparison.append((
        copper_g, stainless_g, copper_cost, stainless_cost, total_cost
    ))

base_cost = comparison[0][4]
base_copper = comparison[0][0]
metric_labels = (
    "① Copper Tube Cost, 3.0 Wall",
    "② Copper Tube Cost, 2.2 Wall",
    "③ Steel Tube Cost, 2.0 Wall",
)

METRICS = []
for idx, row in enumerate(comparison):
    copper_g, stainless_g, copper_cost, stainless_cost, total_cost = row
    saved = base_cost - total_cost
    copper_reduction = base_copper - copper_g
    note = (
        f"Copper{copper_g:.2f}g ({copper_cost:.2f}CNY),"
        f"Stainless Steel{stainless_g:.2f}g ({stainless_cost:.2f}CNY)"
    )
    if idx == 0:
        note += "; based on tube blanks before hole cutting as the comparison baseline"
    else:
        note += (
            f"; copper reduction{copper_reduction:.2f}g,"
            f"Savings{saved:.2f}CNY ({100 * saved / base_cost:.2f}%) "
        )
    METRICS.append({
        "label": metric_labels[idx],
        "value": round(total_cost, 2),
        "unit": "CNY/unit",
        "note": note,
    })

METRICS.append({
    "label": "Shared Copper Tube Usage",
    "value": round(common_copper_g, 2),
    "unit": "g",
    "note": (
        f"Four port tubes and two capillaries common to all three options,"
        f"Total{common_copper_g * P['pc'] / 1000000.0:.2f}CNY"
    ),
})

developed_length = (
    x_tangent - x_main + x_tangent - x_pilot
    + cross_length + math.pi * bend_r
)
METRICS.append({
    "label": "Developed Length per Capillary",
    "value": round(developed_length, 2),
    "unit": "mm",
    "note": (
        f"Centerline Bend Radius{bend_r:.2f}mm,"
        f"two 90-degree arcs, tube ID{2 * ci:.2f}mm"
    ),
})
