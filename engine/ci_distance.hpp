#pragma once
#include <cmath>

namespace chl::entry {

// Binary32, round-to-nearest. Express the measured precision with ordinary
// arithmetic rather than a table or type-punned floats. See NATIVE-LEVEL.md.
inline float ci_planar_distance(float dx,float dz) {
    // Keep both products rounded separately on targets which support FMA.
    const volatile float x2=dx*dx,z2=dz*dz;
    const float squared=x2+z2;
    if (squared<.0625f) return 0.f; // Below the cutoff even after quantization.
    int scale=0;
    const float bucket=std::floor(std::frexp(squared,&scale)*1024.f);
    const float rounded=std::ldexp(bucket,scale-10);
    const float inverse=1.f/std::sqrt(rounded);
    const float mantissa=std::frexp(inverse,&scale);
    // At a power of two the previous bin still owns the endpoint.
    const bool boundary=mantissa==.5f;
    const float count=boundary ? 2047.f : std::floor(mantissa*2048.f);
    const float distance=1.f/std::ldexp(count,scale-11-int(boundary));
    return distance<.5f ? 0.f : distance;
}

} // namespace chl::entry
