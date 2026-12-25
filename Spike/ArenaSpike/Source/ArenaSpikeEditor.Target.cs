using UnrealBuildTool;
using System.Collections.Generic;

public class ArenaSpikeEditorTarget : TargetRules
{
	public ArenaSpikeEditorTarget(TargetInfo Target) : base(Target)
	{
		Type = TargetType.Editor;
		DefaultBuildSettings = BuildSettingsVersion.Latest;
		IncludeOrderVersion = EngineIncludeOrderVersion.Latest;
		ExtraModuleNames.Add("ArenaSpike");
	}
}
