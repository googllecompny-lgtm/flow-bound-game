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
			"RenderCore", // how long drawing takes, for the log of a test run
			"RHI"         // and the graphics card
		});

		// Lets every file include headers by their path from the module root,
		// for example "Combat/LarchRules.h".
		PublicIncludePaths.Add("Larch");
	}
}
