#ifndef SE_MIRROR
#define SE_MIRROR
#include "/lib/planar_mirror.glsl"
uniform sampler2D shadowcolor0;

vec3 mirrorCapturedRadiance(vec4 source) {
    float facing=sat((source.a-0.1)/0.9);
    return source.rgb*(vec3(0.10,0.12,0.15)+directionalRadiance()*facing);
}
vec4 tracePlanarMirror(vec3 player,vec3 normal) {
#if MIRROR_REFLECTIONS >= 2
    if(!activePlanarMirror() || !planarMirrorSurface(player,normal)) return vec4(0.0);
    vec2 uv=planarMirrorUV(player);
    uv.x=0.5+uv.x*0.5;
    if(uv.x<=0.501 || uv.x>=0.999 || uv.y<=0.001 || uv.y>=0.999) return vec4(0.0);
    vec4 source=texture2D(shadowcolor0,uv);
    return source.a>0.05 ? vec4(mirrorCapturedRadiance(source),1.0) : vec4(0.0);
#else
    return vec4(0.0);
#endif
}

#endif
