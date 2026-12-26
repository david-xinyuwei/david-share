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
    "fluid": "50% aqueous ethylene glycol",
    "T": 25.0, "Q": 8.0, "F": 2000.0,
    "k": 200.0, "K": 1.5,
    "rho": 1069.0, "cp": 3280.0,
    "mu": 0.0034, "kf": 0.38, "Pr": 29.0,
    "decay": 20.0, "mapStep": 1.0,
    "ramp": "1d4ed8 06b6d4 22c55e facc15 dc2626",
    "epsilon": 0.1
}

NAME = "6-pass battery cold plate"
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

# Coordinate conversion: Original display coordinates (x,y,z) map to engineering coordinates (x,-z,y).
# The inlet is at the +Y end on the right, and the outlet is at the -Y end on the right.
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


# The layers are the base plate, through-machined channel layer and brazed top cover.
# The three layers have joint interfaces at Z=-1.5 and Z=4.5.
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

# Create an exact centerline shared by the channel Boolean tool, flow resistance model and temperature field.
# Record the start and end points, direction and cumulative arc length of each straight segment; use exact semicircles for return bends.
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

# Use annular return bends with rectangular cross sections and no polygonal approximation of arcs.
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

# Fitting sockets: Add 3 mm deep sockets at both ends of the flow path.
# The insertion section is U-shaped, and the effective flow cross section remains 10×6 mm after assembly.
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

# The nameplate recess is on the front face, where +Z in the original display model corresponds to -Y here.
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

# Generate the fitting profile by exact revolution of an axial section.
# Retain the flange, neck, seal groove, thread envelope and internal and external end chamfers of the original model.
# At the port base, transition from a rectangular opening to a 12 mm diameter bore,
# to prevent leakage from the bore breaking through the upper wall of the thin plate.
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

# Four mounting fastener sets comprise hex bolts with locating shoulders and washers chamfered on both sides.
# The locating shoulder seats in the top cover counterbore, and the bolt shank passes through all three layers with its end flush with the bottom face.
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

# The nameplate has a visible thickness of 0.6 mm, with its back embedded another 0.3 mm into the plate.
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

# The engineering solid model includes only physical solid components.
# Coolant, temperature color layers and legends are excluded from dry mass and solid volume.
PARTS = {
    "Aluminum alloy base plate": bottom.val(),
    "Serpentine channel layer": core.val(),
    "Brazed top cover": cover.val(),
    "Inlet pipe fitting": inlet.val(),
    "Outlet pipe fitting": outlet.val(),
    "Inlet seal ring": inlet_seal,
    "Outlet seal ring": outlet_seal,
    "Mounting washer set": washers,
    "Hex bolt set": bolts,
    "Side nameplate": tag.val()
}

MATERIALS = {
    "Aluminum alloy base plate": "aluminum",
    "Serpentine channel layer": "aluminum",
    "Brazed top cover": "aluminum",
    "Inlet pipe fitting": "steel",
    "Outlet pipe fitting": "steel",
    "Inlet seal ring": "rubber",
    "Outlet seal ring": "rubber",
    "Mounting washer set": "steelDark",
    "Hex bolt set": "steel",
    "Side nameplate": "steelDark"
}

DENSITIES = {
    "Aluminum alloy base plate": P["aluminumDensity"],
    "Serpentine channel layer": P["aluminumDensity"],
    "Brazed top cover": P["aluminumDensity"],
    "Inlet pipe fitting": P["steelDensity"],
    "Outlet pipe fitting": P["steelDensity"],
    "Inlet seal ring": P["rubberDensity"],
    "Outlet seal ring": P["rubberDensity"],
    "Mounting washer set": P["steelDensity"],
    "Hex bolt set": P["steelDensity"],
    "Side nameplate": P["steelDensity"]
}

result = cq.Compound.makeCompound(list(PARTS.values()))

# ------------------------------------------------------------
# Steady-state 1D heat flow
# ------------------------------------------------------------
# Convert dimensions from millimeters to meters and flow rate from liters per minute to cubic meters per second.
# The six passes are connected in series, so each carries the full flow rate without division by the number of passes.
# Assume constant fluid properties, incompressible flow and transfer of all input heat to the coolant.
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

# Use the same empirical correlations as the display model.
# The current Reynolds number is below the usual lower limit of the fully developed turbulent heat transfer correlation,
# so the heat transfer coefficient is an extrapolated estimate, not a guaranteed thermal design value.
if Re < 2300:
    Nu = 4.0
    friction = 64.0 / Re
    correlation_note = "The laminar flow approximation omits corrections for the rectangular cross section and thermal entrance region."
elif Re < 10000:
    Nu = 0.023 * Re ** 0.8 * Pr ** 0.4
    friction = 0.316 * Re ** (-0.25)
    correlation_note = "Extrapolating the turbulent correlation to low Reynolds numbers introduces considerable uncertainty in the heat transfer coefficient."
else:
    Nu = 0.023 * Re ** 0.8 * Pr ** 0.4
    friction = 0.316 * Re ** (-0.25)
    correlation_note = "Assume fully developed turbulent flow in a smooth channel."

h_conv = Nu * kf / Dh
heated_area = L * W / 1.0e6
surface_flux = P["F"] / heated_area
wetted_area = perimeter * length_m
effective_flux = P["F"] / wetted_area

# Heat input is uniform over the top surface, and the lumped model distributes it over the entire wetted perimeter.
# Convective thermal resistance and through-thickness conduction resistance of the upper wall act in series.
# The model does not solve for 2D in-plane heat diffusion in the aluminum plate.
film_rise = effective_flux / h_conv
metal_rise = effective_flux * (P["t"] / 1000.0) / P["k"]
wall_rise = film_rise + metal_rise
Tmax = Tout + wall_rise

# Distributed friction includes the centerline arc lengths, with additional local losses calculated separately for return bends.
# Use K=1.5 for each return bend and K=1.5 for both ports combined.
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
        "label": "Outlet coolant temperature",
        "value": round(Tout, 2),
        "unit": "°C",
        "note": (
            f"{P['fluid']}, {P['Q']:g}L/min, inlet{P['T']:g} °C, "
            f"Heat absorbed{P['F'] / 1000:g}kW, temperature rise{delta_T:.2f} K"
        )
    },
    {
        "label": "Maximum upper wall temperature",
        "value": round(Tmax, 2),
        "unit": "°C",
        "note": (
            f"1D outlet estimate; convective temperature difference{film_rise:.2f} K, "
            f"Through-wall temperature drop{metal_rise:.2f}K, not the actual local peak"
        )
    },
    {
        "label": "Total pressure drop",
        "value": round(dp_total, 2),
        "unit": "kPa",
        "note": (
            f"Distributed friction{dp_friction:.2f}+{n - 1}return bends{dp_bends:.2f}"
            f"={dp_channel:.2f}kPa; plus port losses{dp_ports:.2f} kPa"
        )
    },
    {
        "label": "Reynolds number",
        "value": round(Re, 2),
        "unit": "",
        "note": (
            f"Six passes in series, velocity{velocity:.3f} m/s, "
            f"Hydraulic diameter{Dh * 1000:.2f}mm, flow path length{length_m:.3f} m"
        )
    },
    {
        "label": "Convective heat transfer coeff.",
        "value": round(h_conv, 2),
        "unit": "W/(m²·K)",
        "note": (
            f"Cross-sectional mean estimate, Nu={Nu:.2f}; {correlation_note}, "
            "Use only for preliminary screening. Verify by testing or CFD."
        )
    }
]

# ------------------------------------------------------------
# Separate false-color grids for coolant and upper wall temperatures
# ------------------------------------------------------------
# Both plots use the same blue, cyan, green, yellow and red color scale.
# Grid cells run rightward and downward from the upper left corner (-X,+Y) in engineering coordinates.
# Each valid pixel stores (temperature in Celsius,R,G,B), with None where neither solid nor fluid is present.
# Temperature grids are postprocessing data only. No additional solids cover the top cover or fill the channels.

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
    # Find the minimum distance from the point to the six straight segments and five exact semicircles, and the corresponding cumulative flow path position.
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
    # Coolant in each fitting is assumed to remain near the corresponding inlet or outlet temperature.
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

    # Use the same empirical decay as the visualization track solely to interpolate the upper wall temperature map.
    # This decay is not a numerical solution of the 2D heat conduction equation.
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
    "pixelFormat": "Temperature,R,G,B",
    "range_C": (P["T"], round(Tmax, 3)),
    "paletteRGB": palette,
    "fluidZ_mm": zc,
    "wallZ_mm": Z,
    "fluid": fluid_grid,
    "wall": wall_grid,
    "note": "Coolant temperature rises linearly with flow path arc length; wall temperature is interpolated using lumped thermal resistance over the wetted perimeter and distance decay."
}

# Also store discrete thermal states along the flow path for the longitudinal temperature rise curve.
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
    "method": "The model uses steady-state 1D energy conservation, equivalent thermal resistance, smooth-channel friction and empirical local losses.",
    "assumptions": "Assume constant fluid properties, uniform heat input, no heat loss to the surroundings and constant flow rate through all passes in series.",
    "surfaceHeatFlux_W_m2": round(surface_flux, 3),
    "effectiveWettedFlux_W_m2": round(effective_flux, 3),
    "wettedArea_m2": round(wetted_area, 6),
    "frictionFactor": round(friction, 6),
    "channelPressureDrop_kPa": round(dp_channel, 3),
    "limitations": "The model does not resolve secondary flow in bends, the velocity field, thermal entrance effects, lateral conduction in the plate or local hot spots.",
    "applicability": "The model is suitable for preliminary screening of flow rates, working fluids and channel designs. It does not replace 3D conjugate heat transfer simulation or experimental validation."
}
