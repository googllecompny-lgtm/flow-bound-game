#pragma once

#include "CoreMinimal.h"
#include "Arena/SpikeArenaLayout.h"
#include "Engine/NetSerialization.h"
#include "GameFramework/Actor.h"
#include "SpikeArenaPiece.generated.h"

class UBoxComponent;
class USceneComponent;
class UStaticMesh;
class UStaticMeshComponent;

/**
 * Everything a machine needs to build one piece, sent once when the piece is created there.
 * Position and yaw are not in here: they travel as the actor's own spawn position and rotation.
 */
USTRUCT()
struct FSpikeArenaPieceSetup
{
	GENERATED_BODY()

	/** Kit name, for example SM_Arena_WallHalf. Also the name of the imported mesh to look for. */
	UPROPERTY()
	FName Piece;

	/** Bounding box in cm, sent with a precision of a tenth of a centimetre. */
	UPROPERTY()
	FVector_NetQuantize10 Size = FVector::ZeroVector;

	UPROPERTY()
	ESpikeArenaShape Shape = ESpikeArenaShape::Box;

	/** False for decoration: players and shots pass through. */
	UPROPERTY()
	bool bCollides = true;

	/** Grey-box colour, used only while the piece is drawn as a basic shape. */
	UPROPERTY()
	FColor Tint = FColor(128, 128, 128);
};

/**
 * One piece of the arena: a floor tile, a wall, a platform, a ramp, a marker.
 *
 * The server spawns one of these for every placement in the layout file. What it looks like:
 *  - If the art team's kit mesh has been imported (see KitMeshFolder), the piece is that mesh and
 *    collides with the mesh's own collision hull.
 *  - Otherwise it is an engine basic shape scaled to the kit's size, and collides as a box.
 *
 * Network model, and why. Each choice was checked in the Unreal Engine 5.9.0 source; the file and
 * line for each is in Spike/README.md under "How the arena is networked".
 *
 *  - Replicated, so that the server's pieces exist on every client under an identity both sides
 *    know. A character tells other machines WHAT it stands on (a pointer to the component under its
 *    feet). A client that cannot work out that pointer stops animating that character between
 *    updates. The components here are created in the constructor, which is what makes them
 *    addressable by name inside a replicated actor.
 *  - Static mobility. On a Movable component a character's position travels relative to that
 *    component, and a correction from the server is thrown away on a client that cannot find the
 *    component at that moment. On a Static component positions stay in world space, the client
 *    does not send the component at all, and corrections are always used.
 *  - Always relevant. A piece that is missing on a client is a hole in the floor there.
 *  - Dormant after the first replication (DORM_DormantAll): the server sends each piece once to
 *    each player, closes the channel and never looks at the piece again for that player. A player
 *    who joins later has no such record, so they are sent every piece once as well.
 *  - Nothing is sent after that. The actor does not replicate movement, and its one replicated
 *    property is sent with the first message only.
 *  - Size travels in that property, not as actor scale. The actor's scale stays 1. Every machine
 *    works out the box from the same numbers with the same function, so server and clients agree
 *    on the collision exactly.
 */
UCLASS(Config = Game)
class ARENASPIKE_API ASpikeArenaPiece : public AActor
{
	GENERATED_BODY()

public:
	ASpikeArenaPiece();

	/** Server only. Call between SpawnActorDeferred and FinishSpawning. */
	void InitPiece(const FSpikeArenaKitPiece& KitPiece);

	const FSpikeArenaPieceSetup& GetSetup() const { return Setup; }

	/** True when the imported kit mesh was found and is in use. */
	bool IsUsingKitMesh() const { return bUsingKitMesh; }

	/** True when players and shots are stopped by this piece. */
	bool IsSolid() const { return Setup.bCollides; }

	/** The stand-in box of this piece in the world: where it is, how it is turned, half its size. */
	void GetStandInBox(FVector& OutCentre, FQuat& OutRotation, FVector& OutExtent) const;

	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

protected:
	/** Runs on clients when the setup arrives, which is with the message that creates the piece. */
	UFUNCTION()
	void OnRep_Setup();

	/** The placement's pivot: the bottom centre of the piece. Never moves. */
	UPROPERTY(VisibleAnywhere, Category = "Components")
	TObjectPtr<USceneComponent> Pivot;

	/** The box that characters stand on and shots stop at, while the piece is a basic shape. */
	UPROPERTY(VisibleAnywhere, Category = "Components")
	TObjectPtr<UBoxComponent> Collision;

	/** What the player sees. Carries the collision only when it shows an imported kit mesh. */
	UPROPERTY(VisibleAnywhere, Category = "Components")
	TObjectPtr<UStaticMeshComponent> Visual;

	/**
	 * Set to false to keep the basic shapes even after the kit has been imported.
	 * Must be the same on the server and on every client, or they build different collision.
	 * Can be set in Config/DefaultGame.ini under [/Script/ArenaSpike.SpikeArenaPiece].
	 */
	UPROPERTY(Config, EditDefaultsOnly, Category = "Arena")
	bool bUseKitMeshes = true;

	/**
	 * Content folder where the imported kit meshes are looked for. A piece called SM_Arena_WallHalf
	 * is looked for at <KitMeshFolder>/SM_Arena_WallHalf. A mesh that is not there is not an error.
	 */
	UPROPERTY(Config, EditDefaultsOnly, Category = "Arena")
	FString KitMeshFolder = TEXT("/Game/Arena/Kit");

	// Engine basic shapes, each 100 cm across and centred on its middle.
	UPROPERTY()
	TObjectPtr<UStaticMesh> CubeMesh;

	UPROPERTY()
	TObjectPtr<UStaticMesh> ConeMesh;

	UPROPERTY()
	TObjectPtr<UStaticMesh> SphereMesh;

private:
	/** Builds the piece from Setup. Runs once on every machine. */
	void ApplySetup();

	/** The imported mesh for this piece, or nullptr. Quiet when there is none. */
	UStaticMesh* FindKitMesh() const;

	/** The engine shape that stands in for this piece's shape. */
	UStaticMesh* GetBasicShapeMesh() const;

	UPROPERTY(ReplicatedUsing = OnRep_Setup)
	FSpikeArenaPieceSetup Setup;

	bool bUsingKitMesh = false;
};
