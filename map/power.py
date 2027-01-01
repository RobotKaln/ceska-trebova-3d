"""The power lines: where their poles stand, how high they are and how many wires lead from one to the next; and the masts of the transmitters.
  .venv/bin/python map/power.py
Poles, lines, voltage and number of wires: OpenStreetMap contributors, ODbL. The height of a lattice tower was read from the length of its shadow on the
aerial photo (ČÚZK, CC BY 4.0): all shadows of one neighbourhood lie the same way, the sun stood 90 to 96 degrees from the north, which on 23 June says the
time and how high it stood (31 to 36 degrees); the slope of the ground under the shadow is counted in. The surface of June 2024 (DMP OK, ČÚZK) agrees: it is never
higher, and about 3 m lower, for it loses the tip. The places and heights of two transmitters are from the national map (ZABAGED, ČÚZK, CC BY 4.0).
Writes map/power.json {poles: [{id, at: [x, y], kind: pole | tower | portal | mast, h, how: shadow | map | guess, arm: where its arms point, colour, volt}],
spans: [[pole, pole, wires, 1 where the map does not say how many]], yards: [the outline of a substation under the open sky]}. How the towers look, how the wires hang and how high the poles with `guess` are nobody measured."""
import json, math, os, subprocess, sys, urllib.parse
import numpy as np
from pyproj import Transformer
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, "../bake"))
from frame import E, LAT0, LON0, N, O, SQUARES, TILE  # noqa: E402
RAW = os.path.join(HERE, "../cache/map/osm_power.json"); HALF = 4500
# number of the tower on the map: (height by its shadow, height in the surface where no shadow is to be seen, or that of its neighbour of the same make less 3 m,
# colour: white paint or zinc, green, brown)
READ = {
    1308865452: (0, 26, 'w'), 1308926643: (0, 20, 'w'), 3392316088: (0, 14, 'w'), 3392316089: (29, 0, 'w'), 9901517135: (0, 17, 'w'), 3392319204: (17, 0, 'w'), 1308912458: (32, 0, 'g'),
    1308926666: (0, 20, 'w'), 3392319206: (0, 18, 'g'), 3392319207: (21, 0, 'g'), 4611775210: (0, 22, 'w'), 1308912319: (0, 30, 'g'), 1308926686: (28, 0, 'w'), 1308912190: (0, 30, 'g'),
    1308912273: (0, 30, 'g'), 1308912134: (35, 0, 'g'), 1308926640: (0, 22, 'w'), 1308912216: (33, 0, 'g'), 1308912371: (17, 0, 'w'), 1308912189: (16, 0, 'w'), 1308912398: (18, 0, 'w'),
    9901517131: (21, 0, 'b'), 9901517121: (14.5, 0, 'b'), 9901517130: (15.8, 0, 'b'), 9901517129: (16, 0, 'w'), 3392319195: (15.3, 0, 'w'), 3392319196: (12.3, 0, 'b'), 9901517128: (0, 0, 'b'),
    3392319202: (16, 0, 'b'), 9901510416: (11.5, 0, 'b'), 9901517127: (0, 0, 'b'), 9901510408: (13.5, 0, 'b'), 9901517136: (0, 0, 'b'), 9901517177: (0, 0, 'b'), 9901517182: (0, 0, 'b'),
    4611775211: (15, 0, 'b'), 9901510413: (16.3, 0, 'b'), 9901510412: (20.7, 0, 'b'), 9901510410: (0, 0, 'b'), 12766028067: (20, 0, 'w'), 12766028068: (17.2, 0, 'w'), 9901510403: (0, 0, 'b'),
    9901510382: (15, 0, 'w'), 9901510383: (17.5, 0, 'w'), 11002277399: (16.7, 0, 'w'), 11002277398: (0, 0, 'b'), 9901510391: (0, 0, 'b'), 11002277385: (14, 0, 'w'), 11002277384: (27, 0, 'w'),
    11002277389: (6.5, 0, 'w'), 11002277383: (0, 0, 'b'), 11002277390: (0, 0, 'b'), 11002277392: (16.5, 0, 'b'), 12874997360: (0, 0, 'b'), 11002277393: (17.3, 0, 'b'), 9974139930: (0, 0, 'b'),
    11002277394: (17.3, 0, 'b'), 11002277395: (16, 0, 'w'), 6477300804: (14.5, 0, 'w'), 6477300803: (0, 0, 'b'), 12874997364: (18.5, 0, 'b'), 12873835861: (0, 0, 'b'), 11002277418: (13.5, 0, 'w'),
}
COLOUR = {"w": "#b4b8b2", "g": "#79a593", "b": "#7d6052"}
# what its shadow does not show: the usual height. 9 m is the middle of 30 poles whose shadow was measured, 16 and 28 m of the towers of that voltage
USUAL = {"pole": 9, "tower": 16, "high": 28}
MASTS = [("z4531451", (-10.4, 1093.4), 40, "map", "#b9736a"), ("z4531450", (-1188.3, 320.3), 35, "map", "#c9cbc8"), ("z40932759069261824", (-962.8, 2113.9), 26, "shadow", "#c9cbc8")]

def load():
    if not os.path.exists(RAW):
        a, b = HALF / 111200, HALF / (111320 * math.cos(math.radians(LAT0))); box = f"({LAT0 - a:.4f},{LON0 - b:.4f},{LAT0 + a:.4f},{LON0 + b:.4f})"
        q = f"[out:json][timeout:50];(way[power~'^(line|minor_line|substation)$']{box};node[power~'^(tower|pole|portal)$']{box};);out geom;"
        for host in ("overpass-api.de", "overpass.kumi.systems"):
            if subprocess.run(["curl", "-s", "-f", "-m", "60", "-o", RAW + ".part", f"https://{host}/api/interpreter", "--data-urlencode", f"data={q}"]).returncode == 0: os.replace(RAW + ".part", RAW); break
    return json.load(open(RAW))["elements"]

def main():
    to, all_ = Transformer.from_crs(4326, 5514, always_xy=True), load(); poles, index = [], {}
    for e in sorted((e for e in all_ if e["type"] == "node" and e["tags"]["power"] in ("tower", "pole", "portal")), key=lambda e: e["id"]):
        d = np.array(to.transform(e["lon"], e["lat"])) - O; x, y = round(float(d @ E), 1), round(float(d @ N), 1)
        if (int(x // TILE), int(y // TILE)) in SQUARES: index[e["id"]] = len(poles); poles.append({"id": f"n{e['id']}", "at": [x, y], "kind": e["tags"]["power"], "steel": e["tags"].get("material") in ("steel", "metal")})
    beyond = {e["id"] for e in all_ if e["type"] == "node"} - set(index); out, volts = [[] for _ in poles], [0] * len(poles); spans, unsaid = {}, set()
    for w in sorted((e for e in all_ if e["type"] == "way" and e["tags"]["power"] in ("line", "minor_line")), key=lambda e: e["id"]):
        last = None
        for i in w["nodes"]:
            # a bend without a pole is passed over; a pole outside the town ends the line here
            if i not in index:
                if i in beyond: last = None
                continue
            k = index[i]; volts[k] = max(volts[k], int((w["tags"].get("voltage") or "0").split(";")[0]))
            if last is not None and last != k and not (poles[k]["kind"] == poles[last]["kind"] == "portal"): key = (min(k, last), max(k, last)); spans[key] = spans.get(key, 0) + int(w["tags"].get("cables") or 3); unsaid |= set() if "cables" in w["tags"] else {key}
            last = k
    for a, b in spans: u = np.subtract(poles[b]["at"], poles[a]["at"]); u = u / np.hypot(*u); out[a].append(u); out[b].append(-u)
    gates = [p for p in poles if p["kind"] == "portal"]
    for n, p in enumerate(poles):
        h, low, c = READ.get(int(p["id"][1:]), (0, 0, "w")); high = volts[n] >= 110000
        if p["kind"] == "portal": h = 9.6                       # read from the shadow of the whole row
        p["h"], p["how"] = (h, "shadow") if h else (low + 3 if low else USUAL["high" if high and p["kind"] == "tower" else p["kind"]], "guess")
        # its arms stand across the line, those of a gantry along their row
        if p["kind"] == "portal": u = min((np.subtract(q["at"], p["at"]) for q in gates if q is not p), key=lambda v: float(v @ v)); u = np.array([u[1], -u[0]])
        elif len(out[n]) > 1: a, b = min(((a, b) for i, a in enumerate(out[n]) for b in out[n][:i]), key=lambda q: float(q[0] @ q[1])); u = a - b
        else: u = out[n][0] if out[n] else np.array([1.0, 0.0])
        u = u / np.hypot(*u); p["arm"] = [round(float(-u[1]), 3), round(float(u[0]), 3)]; p["volt"] = volts[n]; p["colour"] = COLOUR[c] if p["kind"] != "pole" or p.pop("steel") else "#a7a39b"; p.pop("steel", None)
    used = {k for s in spans for k in s}; print(len(poles), "poles,", sum(n not in used for n in range(len(poles))), "without wires,", len(spans), "spans,", sum(p["how"] == "shadow" for p in poles), "measured"); print({k: sum(p["kind"] == k for p in poles) for k in ("pole", "tower", "portal")})
    poles += [{"id": i, "at": list(at), "kind": "mast", "h": h, "how": how, "arm": [1, 0], "volt": 0, "colour": c} for i, at, h, how, c in MASTS]
    # the yard of a substation under the open sky
    yards = [[[round(float(v), 1) for v in (np.array(to.transform(g["lon"], g["lat"])) - O) @ np.array([E, N]).T] for g in e["geometry"][:-1]] for e in all_ if e["type"] == "way" and e["tags"]["power"] == "substation" and e["tags"].get("location") == "outdoor"]
    json.dump({"poles": poles, "spans": [[*k, n, *([1] if k in unsaid else [])] for k, n in sorted(spans.items())], "yards": [y for y in yards if (int(np.mean(y, 0)[0] // TILE), int(np.mean(y, 0)[1] // TILE)) in SQUARES]}, open(os.path.join(HERE, "power.json"), "w"), separators=(",", ":"))

if __name__ == "__main__": main()
