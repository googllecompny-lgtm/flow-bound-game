#include "Arena/SpikeArenaPiece.h"
#include "ArenaSpike.h"
#include "ComponentReregisterContext.h"
#include "Components/BoxComponent.h"
#include "Components/SceneComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Misc/PackageName.h"
#include "Net/UnrealNetwork.h"
#include "PhysicsEngine/BodySetup.h"
#include "SpikeTypes.h"
#include "UObject/ConstructorHelpers.h"

namespace SpikeArenaPiecePrivate
{
	/** Engine basic shapes are 100 cm across, so a scale of 1 is a size of 100 cm. */
	constexpr double BasicShapeSize = 100.0;

	/** Makes a component behave like level geometry: everything stops at it. */
	void MakeSolid(UPrimitiveComponent* Component)
	{
		Component->SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics);
		// WorldStatic is one of the object types the aim trace looks for (ASpikeCharacter::ComputeAim).
		Component->SetCollisionObjectType(ECC_WorldStatic);
		// Blocks characters, the camera boom, visibility traces and physics debris ...
		Component->SetCollisionResponseToAllChannels(ECR_Block);
		// ... and shots. "All channels" already includes this one; it is written out because it is
		// the one that matters most here. A shot stops only if both sides block each other, and the
		// shot blocks WorldStatic (ASpikeProjectile's constructor).
		Component->SetCollisionResponseToChannel(SPIKE_ECC_Projectile, ECR_Block);
		// Nothing needs to know when something touches a piece, so do not pay for overlap tracking.
		Component->SetGenerateOverlapEvents(false);
	}

	void MakeGhost(UPrimitiveComponent* Component)
	{
		Component->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Component->SetGenerateOverlapEvents(false);
	}
}

ASpikeArenaPiece::ASpikeArenaPiece()
{
	PrimaryActorTick.bCanEverTick = false;
	SetCanBeDamaged(false);

	// --- Networking. The class comment says why; the README gives the engine source for each. ----
	bReplicates = true;
	bAlwaysRelevant = true;
	NetDormancy = DORM_DormantAll;
	SetReplicatingMovement(false); // a piece never moves; its place comes with the spawn message

	// The update frequency is left at the engine's default on purpose. It looks like a saving to
	// lower it for something that never changes, but it is also how soon the server looks at the
	// piece again for the NEXT player who joins: at 1 per second, a second player joining within a
	// second of the first would wait that long for the floor. A dormant piece costs nothing at any
	// frequency, because the server takes it off its list of actors to look at.

	// Send the arena before the characters. The server sends actors in order of priority, and a
	// player's own character counts as NetPriority 3 times 4. A piece behind the camera counts as
	// its NetPriority times 0.2, so this has to be above 60 for every piece to go first. Otherwise
	// a joining player's character can arrive before the floor under it, and fall for a moment on
	// that player's screen. This number plays no part once a piece is dormant.
	NetPriority = 64.f;

	// --- Components. All three are created here, in the constructor: that is what lets a client
	// find "the Collision component of piece 57" when a character says it is standing on it. -----
	Pivot = CreateDefaultSubobject<USceneComponent>(TEXT("Pivot"));
	Pivot->Mobility = EComponentMobility::Static;
	SetRootComponent(Pivot);

	Collision = CreateDefaultSubobject<UBoxComponent>(TEXT("Collision"));
	Collision->SetupAttachment(Pivot);
	Collision->Mobility = EComponentMobility::Static;
	Collision->InitBoxExtent(FVector(50.f));
	Collision->SetCanEverAffectNavigation(false); // the spike has no navigation mesh
	SpikeArenaPiecePrivate::MakeSolid(Collision);

	Visual = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Visual"));
	Visual->SetupAttachment(Pivot);
	Visual->Mobility = EComponentMobility::Static;
	Visual->SetCanEverAffectNavigation(false);
	SpikeArenaPiecePrivate::MakeGhost(Visual);

	// The same engine shapes the character and the shot already use, plus the cone.
	static ConstructorHelpers::FObjectFinder<UStaticMesh> CubeFinder(TEXT("/Engine/BasicShapes/Cube.Cube"));
	if (CubeFinder.Succeeded())
	{
		CubeMesh = CubeFinder.Object;
	}

	static ConstructorHelpers::FObjectFinder<UStaticMesh> ConeFinder(TEXT("/Engine/BasicShapes/Cone.Cone"));
	if (ConeFinder.Succeeded())
	{
		ConeMesh = ConeFinder.Object;
	}

	static ConstructorHelpers::FObjectFinder<UStaticMesh> SphereFinder(TEXT("/Engine/BasicShapes/Sphere.Sphere"));
	if (SphereFinder.Succeeded())
	{
		SphereMesh = SphereFinder.Object;
	}
}

void ASpikeArenaPiece::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);

	// Sent with the message that creates the piece on a client, and never again.
	DOREPLIFETIME_CONDITION(ASpikeArenaPiece, Setup, COND_InitialOnly);
}

void ASpikeArenaPiece::InitPiece(const FSpikeArenaKitPiece& KitPiece)
{
	Setup.Piece = KitPiece.Piece;
	Setup.Shape = KitPiece.Shape;
	Setup.bCollides = KitPiece.bCollides;
	Setup.Tint = KitPiece.Tint;

	// Round the size exactly as the network will (to a tenth of a centimetre), so that the server
	// builds its box from the very numbers the clients receive.
	Setup.Size = FVector(
		FMath::RoundToDouble(KitPiece.Size.X * 10.0) / 10.0,
		FMath::RoundToDouble(KitPiece.Size.Y * 10.0) / 10.0,
		FMath::RoundToDouble(KitPiece.Size.Z * 10.0) / 10.0);

	ApplySetup();
}

void ASpikeArenaPiece::OnRep_Setup()
{
	// This runs while the creating message is being read, before BeginPlay. That matters: on a
	// client BeginPlay can be held back until the game state has arrived, and the floor must not
	// wait for that.
	ApplySetup();
}

void ASpikeArenaPiece::ApplySetup()
{
	using namespace SpikeArenaPiecePrivate;

	if (Setup.Piece.IsNone())
	{
		return; // nothing to build from yet
	}

	// A Static component may not be moved, resized or given another mesh while it is registered
	// with the world; the engine refuses and logs a warning. So both components are taken out of
	// the world here and put back, with their new shape, when these two objects go out of scope at
	// the end of the function. This happens once in a piece's life, before anything can touch it.
	FComponentReregisterContext ReregisterCollision(Collision);
	FComponentReregisterContext ReregisterVisual(Visual);

	const FVector Size = Setup.Size;
	const FSpikeArenaBox Box = FSpikeArenaLayout::MakeStandInBox(Setup.Shape, Size);

	// The box is always set up, even when it does not collide: the debug drawing shows it.
	Collision->SetRelativeLocationAndRotation(Box.Centre, Box.Rotation);
	Collision->SetBoxExtent(Box.Extent, false);

	UStaticMesh* KitMesh = FindKitMesh();
	bUsingKitMesh = (KitMesh != nullptr);

	if (KitMesh)
	{
		// The real piece: true size, pivot at the bottom centre, so it sits on the placement as it is.
		Visual->SetStaticMesh(KitMesh);
		Visual->SetRelativeTransform(FTransform::Identity);

		const UBodySetup* KitBody = KitMesh->GetBodySetup();
		const bool bKitHasHull = KitBody && KitBody->AggGeom.GetElementCount() > 0;

		if (!Setup.bCollides)
		{
			MakeGhost(Collision);
			MakeGhost(Visual);
		}
		else if (bKitHasHull)
		{
			// The mesh's own hull is better than the box: a real wedge, a round pillar.
			MakeGhost(Collision);
			MakeSolid(Visual);
		}
		else
		{
			// Imported without its collision hull. Keep the box so nobody falls through, and say so.
			static TSet<FName> AlreadyWarned;
			if (!AlreadyWarned.Contains(Setup.Piece))
			{
				AlreadyWarned.Add(Setup.Piece);
				UE_LOG(LogArenaSpike, Warning, TEXT("Arena: the mesh %s has no simple collision. The piece collides as a box instead. Re-import it with its UCX hull."), *KitMesh->GetPathName());
			}
			MakeSolid(Collision);
			MakeGhost(Visual);
		}
		return;
	}

	// --- Basic shape ---------------------------------------------------------------------------
	if (Setup.bCollides)
	{
		MakeSolid(Collision);
	}
	else
	{
		MakeGhost(Collision);
	}
	MakeGhost(Visual);

	// A server with no screen needs the collision only.
	if (GetNetMode() == NM_DedicatedServer)
	{
		return;
	}

	UStaticMesh* ShapeMesh = GetBasicShapeMesh();
	if (!ShapeMesh)
	{
		return; // engine shapes missing: the piece still collides, it just cannot be seen
	}

	// Drawn exactly where the box is, so what you see is what you hit.
	Visual->SetStaticMesh(ShapeMesh);
	Visual->SetRelativeTransform(FTransform(Box.Rotation, Box.Centre, Box.Extent * 2.0 / BasicShapeSize));
	Visual->SetCastShadow(Setup.bCollides);

	// Grey by height, one colour per side. The engine's basic-shape material is expected to have a
	// colour input called "Color"; if it does not, this does nothing and every piece keeps the
	// material's own look.
	if (Visual->GetMaterial(0))
	{
		if (UMaterialInstanceDynamic* Material = Visual->CreateDynamicMaterialInstance(0))
		{
			Material->SetVectorParameterValue(TEXT("Color"), FLinearColor(Setup.Tint));
		}
	}
}

UStaticMesh* ASpikeArenaPiece::GetBasicShapeMesh() const
{
	UStaticMesh* Wanted = CubeMesh;
	if (Setup.Shape == ESpikeArenaShape::Pyramid)
	{
		Wanted = ConeMesh;
	}
	else if (Setup.Shape == ESpikeArenaShape::Sphere)
	{
		Wanted = SphereMesh;
	}
	// A round pillar is drawn as its square box on purpose: it collides as that box, and a round
	// picture over square collision would mislead whoever tests shots against it.
	return Wanted ? Wanted : CubeMesh.Get();
}

UStaticMesh* ASpikeArenaPiece::FindKitMesh() const
{
	if (!bUseKitMeshes || KitMeshFolder.IsEmpty())
	{
		return nullptr;
	}

	const FString PieceName = Setup.Piece.ToString();
	const FString PackageName = KitMeshFolder / PieceName;
	const FString ObjectPath = PackageName + TEXT(".") + PieceName;

	// Already in memory, for example because an earlier piece of the same type loaded it.
	if (UStaticMesh* Loaded = FindObject<UStaticMesh>(nullptr, *ObjectPath))
	{
		return Loaded;
	}

	// Ask whether the asset exists before trying to load it. Loading something that is not there
	// logs warnings, and until the kit is imported "not there" is the normal case for every piece.
	if (!FPackageName::IsValidLongPackageName(PackageName, true) || !FPackageName::DoesPackageExist(PackageName))
	{
		return nullptr;
	}

	return LoadObject<UStaticMesh>(nullptr, *ObjectPath, {}, LOAD_NoWarn | LOAD_Quiet);
}

void ASpikeArenaPiece::GetStandInBox(FVector& OutCentre, FQuat& OutRotation, FVector& OutExtent) const
{
	OutCentre = Collision->GetComponentLocation();
	OutRotation = Collision->GetComponentQuat();
	OutExtent = Collision->GetUnscaledBoxExtent();
}
