"""The list of materials and meshes of the World track: what manifest.json is made from."""

from __future__ import annotations

import pieces
import textures as tx
import yard_far as yf
import yard_ground as yg
import yard_props as yp


def tint(target, texture_mean):
    """Colour multiplier (linear) that turns the average of a texture into the wanted colour."""
    from texkit import hexlin
    return [round(t / m, 4) for t, m in zip(hexlin(target), texture_mean)] + [1.0]


CANVAS_MEAN = (0.348, 0.280, 0.174)        # measured on T_Canvas_D
WOOD_MEAN = (0.185, 0.155, 0.116)          # measured on T_Wood_D


def surface(name, base, tiling, master="Surface", normal=1.0, rough=1.0, colour=None, extra=None, scalars=None):
    t = {"BaseColor": base + "_D", "Normal": base + "_N", "ORM": base + "_ORM"}
    t.update(extra or {})
    s = {"Tiling": round(tiling, 6), "NormalStrength": normal, "RoughnessScale": rough}
    s.update(scalars or {})
    return {"name": name, "master": master, "textures": t, "scalars": s, "vectors": {"Tint": colour or [1.0, 1.0, 1.0, 1.0]}}


def materials():
    m = tx.METRES
    macro = {"Macro": "T_ClayMacro_M"}
    return [
        surface("MI_Clay", "T_Clay", 1 / m["Clay"], "Ground", normal=1.25, extra={**macro, "Height": "T_Clay_H"}, scalars={"MacroTiling": round(1 / m["ClayMacro"], 6), "MacroStrength": 1.0, "HeightCm": 3.6}),
        surface("MI_ClayFar", "T_ClayFar", 1 / m["ClayFar"], "Ground", extra=macro, scalars={"MacroTiling": 0.0031, "MacroStrength": 1.2}),
        surface("MI_Dust", "T_Dust", 1 / m["Dust"]),
        surface("MI_DustSkin", "T_Dust", 1 / 2.3, normal=0.30, colour=[0.90, 0.88, 0.86, 1.0]),
        surface("MI_DustFar", "T_Dust", 1 / 11.0, "Ground", extra=macro, scalars={"MacroTiling": 0.0071, "MacroStrength": 1.0}),
        surface("MI_Stone", "T_Stone", 1 / m["Stone"]),
        surface("MI_Wood", "T_Wood", 1 / m["Wood"]),
        surface("MI_Canvas", "T_Canvas", 1 / m["Canvas"], "Cloth"),
        surface("MI_CanvasPatch", "T_Canvas", 1 / m["Canvas"], "Cloth", colour=[0.70, 0.62, 0.54, 1.0]),
        surface("MI_ClothOrange", "T_Canvas", 1 / m["Canvas"], "Cloth", colour=tint("#CC6428", CANVAS_MEAN)),
        surface("MI_ClothBlue", "T_Canvas", 1 / m["Canvas"], "Cloth", colour=tint("#2B4A80", CANVAS_MEAN)),
        surface("MI_Rope", "T_Rope", 1.0),
        surface("MI_Iron", "T_Iron", 1 / m["Iron"]),
        surface("MI_Rock", "T_Rock", 1 / 3.0),
        surface("MI_RockFar", "T_Rock", 1 / 34.0, normal=0.9),
        surface("MI_Talus", "T_Stone", 1 / 17.0, colour=[0.98, 0.80, 0.70, 1.0]),
        surface("MI_Brush", "T_Wood", 1 / m["Wood"], colour=tint("#8A7355", WOOD_MEAN)),
        surface("MI_Grass", "T_Wood", 1 / m["Wood"], colour=tint("#B9A06F", WOOD_MEAN)),
        surface("MI_CoalDead", "T_Coal", 1.0),
        surface("MI_BurrDead", "T_Burr", 1.0),
        surface("MI_Burr", "T_Burr", 1.0, "Piece", extra={"Emissive": "T_Burr_E"}),
        surface("MI_Coal", "T_Coal", 1.0, "Piece", extra={"Emissive": "T_Coal_E"}),
        surface("MI_CoalLit", "T_CoalLit", 1.0, "Piece", extra={"Emissive": "T_CoalLit_E"}),
    ]


def meshes():
    """Name of every mesh and the function that builds it, in the order they are made."""
    out = dict(pieces.MESHES)

    def each(prefix, kinds, fn):
        for k in kinds:
            out[prefix + k] = (lambda k=k: fn(k))
    out["SM_Yard_Ground"] = yg.plates
    out["SM_Yard_Flats"] = yg.flats_near
    out["SM_Yard_Block"] = yg.block
    each("SM_Yard_Kerb", "ABCDS", yg.kerb)
    out["SM_Yard_KerbCorner"] = yg.kerb_corner
    each("SM_Yard_Strip", "ABC", yg.range_strip)
    each("SM_Dust_", "ABP", yg.dust_drift)
    each("SM_Windbreak", "ABC", yp.windbreak)
    out["SM_Hurdle"] = yp.hurdle
    each("SM_Crate", "AB", yp.crate)
    each("SM_Basket", "AB", yp.basket)
    each("SM_RopeCoil", "AB", yp.rope_coil)
    out["SM_Barrel"] = yp.barrel
    out["SM_Sledge"] = yp.sledge
    out["SM_Hoist"] = yp.hoist
    out["SM_Shelter"] = yp.shelter
    out["SM_StoneStack"] = yp.stone_stack
    each("SM_Marker", "AB", yp.marker)
    each("SM_Stake", "AB", lambda k: yp.marker(k, False))
    each("SM_Stones", "ABC", yp.stones)
    each("SM_Boulder", "ABC", yp.big_boulder)
    each("SM_Brush", "ABC", yp.brush)
    each("SM_Scrub", "AB", yp.scrub)
    out["SM_Far_Flats"] = yg.flats_far
    for name, spec in yf.ROCKS.items():
        out[name] = (lambda spec=spec: yf.butte(**spec))
    each("SM_Far_Dune", "AB", yf.dune)
    return out
