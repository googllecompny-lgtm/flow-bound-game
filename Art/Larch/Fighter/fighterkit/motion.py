"""All clips as sampled poses: control curves, solver, cloth springs."""

import numpy as np

from . import clips as library, control
from .springs import Springs


def air_of(clip):
    """How fast the body moves through the air, in metres per second in Blender's axes, per frame. The code moves the
    character, so the clips have to know it only for the cloth."""
    frames = clip.frames + 1
    out = np.zeros((frames, 3))
    t = np.arange(frames) / 30.0
    if hasattr(clip, "travel"):
        f, r = clip.travel
        out[:] = np.array([-r, -f, 0.0]) * library.RUN_SPEED / 100
    elif clip.name.startswith("Dash"):
        f, r = {"DashF": (1, 0), "DashB": (-1, 0), "DashL": (0, -1), "DashR": (0, 1)}[clip.name]
        speed = 14.0 * np.clip(1 - np.abs(t - 0.11) / 0.13, 0, 1) ** 0.7
        out[:] = np.array([-r, -f, 0.0])[None] * speed[:, None]
    elif clip.name == "Go":
        out[:, 1] = -11.0 * np.clip(1 - np.abs(t - 0.22) / 0.20, 0, 1) ** 0.7
    elif clip.name == "JumpStart":
        out[:, 2] = 5.0 * np.clip((t - 0.08) / 0.08, 0, 1)
    elif clip.name == "JumpDouble":
        out[:, 2] = 4.0 * np.clip((t - 0.10) / 0.08, 0, 1) - 1.0
    elif clip.name == "JumpAir":
        out[:, 2] = -2.6
        out[:, 1] = -0.8
    elif clip.name in ("HitHeavy", "GuardBreak"):
        out[:, 1] = 3.0 * np.clip(1 - np.abs(t - 0.15) / 0.15, 0, 1)
    return out


def sample(rig, cloth=True, only=None, log=print):
    """[(clip, poses (frames+1, bones, 4, 4))]"""
    solver = control.Solver(rig)
    springs = Springs(rig) if cloth else None
    out = []
    for clip in library.all_clips():
        if only and clip.name not in only:
            continue
        solver.problems = []
        poses = np.array([solver.solve(clip.channels(t), clip.name) for t in clip.times()])
        if clip.loop:
            poses[-1] = poses[0]
        clip.problems = list(solver.problems)
        if springs is not None:
            poses = springs.run(poses, clip.loop, air_of(clip))
        out.append((clip, poses))
    return out
