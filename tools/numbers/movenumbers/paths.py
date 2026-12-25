"""Where the tool looks for its inputs.

If the project is renamed or its folders move, this is the only file to edit.
All paths are relative to the repository root and use forward slashes.
"""

from __future__ import annotations

from pathlib import Path

SPIKE_DIR = "Spike/ArenaSpike"
SOURCE_DIR = SPIKE_DIR + "/Source/ArenaSpike"

#: Short key -> path of every file the tool reads.
INPUT_FILES = {
    "csv": SPIKE_DIR + "/Content/Data/SpikeMoves.csv",
    "move_struct": SOURCE_DIR + "/Combat/SpikeMoveData.h",
    "move_fallback": SOURCE_DIR + "/Combat/SpikeMoveData.cpp",
    "effects": SOURCE_DIR + "/Abilities/SpikeGameplayEffects.cpp",
    "attributes": SOURCE_DIR + "/Abilities/SpikeAttributeSet.cpp",
    "character": SOURCE_DIR + "/Character/SpikeCharacter.cpp",
    "projectile": SOURCE_DIR + "/Combat/SpikeProjectile.cpp",
    "attack": SOURCE_DIR + "/Abilities/SpikeAbility_ProjectileAttack.cpp",
    "attack_header": SOURCE_DIR + "/Abilities/SpikeAbility_ProjectileAttack.h",
    "ability_base": SOURCE_DIR + "/Abilities/SpikeGameplayAbility.cpp",
    "dash": SOURCE_DIR + "/Abilities/SpikeAbility_Dash.cpp",
    "hit_react": SOURCE_DIR + "/Abilities/SpikeAbility_HitReact.cpp",
    "engine_config": SPIKE_DIR + "/Config/DefaultEngine.ini",
    "plan": "docs/build-plan/01-plan.md",
    "engineering_notes": "docs/build-plan/02-engineering-notes.md",
}

#: The files without which nothing can be checked.
REQUIRED_FILES = ("csv", "move_struct")

#: Folder searched for the row names the code asks for (MoveRowName = TEXT("...")).
SOURCE_TREE = SOURCE_DIR

#: The C++ struct whose fields are the table's columns.
ROW_STRUCT_NAME = "FSpikeMoveRow"

#: The C++ function that holds the built-in copy of the table.
FALLBACK_FUNCTION = "AddBuiltInDefaults"

#: The class whose constructor holds the movement numbers.
CHARACTER_CLASS = "ASpikeCharacter"

#: The class whose constructor holds the starting attributes.
ATTRIBUTE_CLASS = "USpikeAttributeSet"

#: Where the report command writes.
DEFAULT_REPORT = "docs/design/numbers-report.md"


def default_root() -> Path:
    """The repository root, worked out from where this file sits (tools/numbers/movenumbers/)."""
    return Path(__file__).resolve().parents[3]
