using UnrealBuildTool;

public class ArenaSpike : ModuleRules
{
	public ArenaSpike(ReadOnlyTargetRules Target) : base(Target)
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

		// Lets every file include headers by their path from the module root,
		// for example "Abilities/SpikeGameplayAbility.h".
		PublicIncludePaths.AddRange(new string[] {
			"ArenaSpike"
		});
	}
}
