#include "Combat/SpikeTargetData.h"

bool FSpikeTargetData_Aim::NetSerialize(FArchive& Ar, UPackageMap* Map, bool& bOutSuccess)
{
	bool bOriginOk = true;
	bool bDirectionOk = true;
	Origin.NetSerialize(Ar, Map, bOriginOk);
	Direction.NetSerialize(Ar, Map, bDirectionOk);

	bOutSuccess = bOriginOk && bDirectionOk;
	return true;
}

bool FSpikeTargetData_Pushback::NetSerialize(FArchive& Ar, UPackageMap* Map, bool& bOutSuccess)
{
	bool bDirectionOk = true;
	Direction.NetSerialize(Ar, Map, bDirectionOk);
	Ar << Distance;
	Ar << Duration;
	Ar << StunTime;

	bOutSuccess = bDirectionOk;
	return true;
}
