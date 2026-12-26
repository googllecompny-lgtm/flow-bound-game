using UnrealBuildTool;

public class Larch : ModuleRules
{
	public Larch(ReadOnlyTargetRules Target) : base(Target)
	{
		PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;

		PublicDependencyModuleNames.AddRange(new string[] {
			"Core",
			"CoreUObject",
			"Engine",
			"NetCore",
			"InputCore",
			"EnhancedInput",
			"GameplayAbilities",
			"GameplayTags",
			"GameplayTasks",
			"AIModule"
		});

		PrivateDependencyModuleNames.AddRange(new string[] {
			"Json",       // reads the yard's layout file
			"Slate",      // the interface is written in code
			"SlateCore",
			"ApplicationCore",
			"RHI"         // how long the graphics card takes, for the log of a test run
		});

		// Lets every file include headers by their path from the module root,
		// for example "Combat/LarchRules.h".
		PublicIncludePaths.Add("Larch");
	}
}
