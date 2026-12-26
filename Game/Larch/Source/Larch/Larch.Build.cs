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
			"AIModule",
			"Json" // reads the arena layout file (Arena/LarchArenaLayout.cpp). An engine module, not a plugin.
		});

		// Lets every file include headers by their path from the module root,
		// for example "Abilities/LarchGameplayAbility.h".
		PublicIncludePaths.AddRange(new string[] {
			"Larch"
		});
	}
}
