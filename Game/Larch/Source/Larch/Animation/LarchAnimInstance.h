#pragma once

#include "CoreMinimal.h"
#include "Animation/AnimInstance.h"
#include "Animation/AnimInstanceProxy.h"
#include "LarchTypes.h"
#include "LarchAnimInstance.generated.h"

class UAnimSequence;

/** One clip at one moment, with its share of the picture. */
struct FLarchClipShare
{
	const UAnimSequence* Clip = nullptr;
	float Time = 0.f;
	float Weight = 0.f;
	bool bLoop = false;
	/** Only from the lowest spine bone up; the legs keep walking. */
	bool bUpperBody = false;
};

/** Everything the evaluation needs. Made on the game thread, read on a worker thread. */
struct FLarchAnimFrame
{
	/** Standing, running, falling. The weights add up to one. */
	TArray<FLarchClipShare, TInlineAllocator<8>> Base;
	/** What the body does on top of that, in order. */
	TArray<FLarchClipShare, TInlineAllocator<4>> Acts;
	float AimPitch = 0.f;
};

USTRUCT()
struct FLarchAnimInstanceProxy : public FAnimInstanceProxy
{
	GENERATED_BODY()

	FLarchAnimInstanceProxy() = default;
	explicit FLarchAnimInstanceProxy(UAnimInstance* Instance) : FAnimInstanceProxy(Instance) {}

	virtual void PreUpdate(UAnimInstance* InAnimInstance, float DeltaSeconds) override;
	virtual bool Evaluate(FPoseContext& Output) override;

private:
	static void Extract(const FLarchClipShare& Share, FPoseContext& Output);
	static void MakeUpperBodyMask(const FCompactPose& Pose, float Weight, TArray<float>& OutWeights);
	static void BendSpine(FCompactPose& Pose, float Pitch);

	FLarchAnimFrame Frame;
};

/**
 * Animates a fighter without an Animation Blueprint, so that the project has no asset somebody has
 * to build by hand. It blends the clips named in docs/game/ASSET-CONTRACT.md:
 *  - eight running directions and standing, by the direction and speed of the walk;
 *  - falling and landing;
 *  - one act at a time (Play), over the whole body or from the spine up while walking;
 *  - the spine bends with the camera's pitch.
 */
UCLASS(Transient)
class LARCH_API ULarchAnimInstance : public UAnimInstance
{
	GENERATED_BODY()

public:
	void Play(ELarchAct Act, uint8 Variant);
	/** Hit-stop: this body holds still for a moment. Nothing but the picture is affected. */
	void Stop(float Seconds) { StopLeft = FMath::Max(StopLeft, Seconds); }
	/** Stands relaxed, for the menu. */
	void SetRelaxed(bool bNewRelaxed) { bRelaxed = bNewRelaxed; }

	virtual void NativeInitializeAnimation() override;
	virtual void NativeUpdateAnimation(float DeltaSeconds) override;

	const FLarchAnimFrame& GetFrame() const { return Frame; }

protected:
	virtual FAnimInstanceProxy* CreateAnimInstanceProxy() override { return new FLarchAnimInstanceProxy(this); }

private:
	/** A clip that is playing or fading out on top of the walk. */
	struct FPlaying
	{
		const UAnimSequence* Clip = nullptr;
		const UAnimSequence* Next = nullptr;
		float Time = 0.f;
		float Weight = 0.f;
		float BlendIn = 0.06f;
		float BlendOut = 0.15f;
		bool bLoop = false;
		bool bNextLoops = false;
		bool bHold = false;
		bool bMayWalk = false;
		bool bEnding = false;
	};

	const UAnimSequence* Clip(const TCHAR* Name) const;
	void Start(const TCHAR* Name, float BlendIn, float BlendOut, bool bMayWalk, const TCHAR* NextLoop = nullptr, bool bHold = false);
	void EndCurrent(float BlendOut);
	void UpdateWalk(float DeltaSeconds, const class ACharacter* Fighter);

	UPROPERTY(Transient)
	TMap<FName, TObjectPtr<UAnimSequence>> Clips;

	FLarchAnimFrame Frame;
	TArray<FPlaying> Playing;
	ELarchAct Current = ELarchAct::None;
	float StopLeft = 0.f;
	float Phase = 0.f;
	float IdleTime = 0.f;
	float AirTime = 0.f;
	float AirWeight = 0.f;
	FVector2D Walk = FVector2D::ZeroVector;
	bool bWasFalling = false;
	bool bRelaxed = false;
};
