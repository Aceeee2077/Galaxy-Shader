#ifndef SE_MATERIALS
#define SE_MATERIALS
#include "/lib/pbr.glsl"

bool cinematicDiamond(float id) {
#if CINEMATIC_MATERIALS == 1
    return id==10200.0;
#else
    return false;
#endif
}

// Vanilla atlas colors remain untouched. These are surface-response defaults
// for packs without LabPBR maps; the caller decodes resource-pack maps afterward.
void applyCinematicMaterial(inout Material m, float id) {
#if CINEMATIC_MATERIALS == 1
    if(cinematicDiamond(id)) {
        // Art-directed polished diamond: a strong neutral/cyan dielectric
        // reflection over the original pixel pattern, rather than an emitter.
        m.roughness=0.025;
        m.f0=vec3(0.72,0.78,0.80);
        m.metal=0.0;
    } else if(id==10201.0) {
        m.roughness=0.18;
        m.f0=metalF0(230,m.albedo);
        m.metal=1.0;
    } else if(id==10202.0) {
        m.roughness=0.12;
        m.f0=metalF0(231,m.albedo);
        m.metal=1.0;
    } else if(id==10203.0) {
        m.roughness=0.22;
        m.f0=metalF0(234,m.albedo);
        m.metal=1.0;
    } else if(id==10204.0) {
        // The dark alloy stays visibly rougher than polished iron or gold.
        m.roughness=0.32;
        m.f0=vec3(0.36,0.33,0.31);
        m.metal=1.0;
    }
#endif
}
#endif
