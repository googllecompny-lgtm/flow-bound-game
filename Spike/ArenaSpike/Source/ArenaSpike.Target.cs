using UnrealBuildTool;
using System.Collections.Generic;

public class ArenaSpikeTarget : TargetRules
{
	public ArenaSpikeTarget(TargetInfo Target) : base(Target)
	{
		Type = TargetType.Game;
		// "Latest" keeps this file valid on both engine versions the plan allows (5.8.4 and 5.9.x).
		DefaultBuildSettings = BuildSettingsVersion.Latest;
		IncludeOrderVersion = EngineIncludeOrderVersion.Latest;
		ExtraModuleNames.Add("ArenaSpike");
	}
}
