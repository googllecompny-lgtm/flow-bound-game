using UnrealBuildTool;
using System.Collections.Generic;

public class LarchEditorTarget : TargetRules
{
	public LarchEditorTarget(TargetInfo Target) : base(Target)
	{
		Type = TargetType.Editor;
		DefaultBuildSettings = BuildSettingsVersion.Latest;
		IncludeOrderVersion = EngineIncludeOrderVersion.Latest;
		ExtraModuleNames.Add("Larch");
	}
}
