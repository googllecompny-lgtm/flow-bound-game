# Brief for an independent review of the spike's C++

An independent review of `Spike/ArenaSpike/Source` was started on 25 December 2026 and did not finish (the account ran out of usage). Its findings were not saved. Since then the code passed a compiler front end against the real engine source (see `tools/compile-check/`), so a new review should spend its time on what a compiler cannot see.

Give a fresh agent the code, not conclusions, and ask it to check, against the Unreal Engine 5.9 source:

1. **Run-time and network logic in the ability system.** Target-data delegates and prediction keys; anything that would make the server reject a predicted activation or leave an ability active on one machine only; the `bRetriggerInstancedAbility` setting together with each machine ending its own copy; the server's rate limit in `CanActivateAbility`; the hit-reaction trigger (ability triggers, `HandleGameplayEvent`, the payload reaching the owning client).
2. **Gameplay effects made in C++ constructors.** Modifiers, the set-by-caller tags, the period of the energy regeneration effect, native gameplay tags used in class default objects.
3. **The projectile.** Overlap and blocking set-up on both sides, calling the movement component's tick by hand in `BeginPlay`, whether initial-only replicated values are there in `BeginPlay` on clients, hiding the real shot for the shooter, the catch-up by server time.
4. **Character and input.** `InitAbilityActorInfo` call sites on server and clients, input mappings built at run time, the order of modifiers for W A S D, `PawnClientRestart`.
5. **Reflection details a compiler accepts but the editor does not.** A handler bound with `AddDynamic` without `UFUNCTION`, replicated properties missing from `GetLifetimeReplicatedProps`, config keys in the wrong section.
6. **Windows and the editor target.** The compile check here was Linux, game target only. Look for anything specific to MSVC or to the editor build.

Ask for a numbered list, most severe first, each with file and line, what is wrong, the engine source that proves it, the exact fix, and whether it is confirmed or only plausible.
