#ifndef SE_PLANAR_MIRROR
#define SE_PLANAR_MIRROR
#include "/lib/common.glsl"
uniform int currentSelectedBlockId;
uniform vec3 currentSelectedBlockPos;

// Iris supplies the selected cube centre in camera-relative world space:
// (blockPos + 0.5) - mainCamera.position. There is no selected-face uniform.
// Recover its frontmost face by intersecting the camera's forward ray with
// the unit cube. A zero plane means inactive; its normal is never normalized.
vec4 selectedMirrorPlane() {
#if MIRROR_REFLECTIONS >= 2
    if(currentSelectedBlockId!=10200) return vec4(0.0);
    vec3 center=currentSelectedBlockPos;
    if(all(lessThanEqual(abs(center),vec3(0.5001)))) return vec4(0.0);
    // Invalid selection is (-256,-256,-256). A generous bound also prevents
    // accidental activation on uninitialized data beyond normal block reach.
    if(dot(center,center)>4096.0) return vec4(0.0);
    vec3 ray=worldDirection(vec3(0.0,0.0,-1.0));
    if(dot(ray,ray)<0.5) return vec4(0.0);
    vec3 lo=center-0.5, hi=center+0.5;
    float entry=-1e20, exitDistance=1e20;
    vec3 normal=vec3(0.0);
    for(int axis=0;axis<3;++axis) {
        if(abs(ray[axis])<1e-6) {
            if(lo[axis]>0.0 || hi[axis]<0.0) return vec4(0.0);
        } else {
            float a=lo[axis]/ray[axis], b=hi[axis]/ray[axis];
            float nearDistance=min(a,b), farDistance=max(a,b);
            if(nearDistance>entry) {
                entry=nearDistance;
                normal=vec3(0.0);
                normal[axis]=-sign(ray[axis]);
            }
            exitDistance=min(exitDistance,farDistance);
        }
    }
    if(entry<=0.001 || exitDistance<entry) return vec4(0.0);
    vec3 facePoint=center+normal*0.5;
    return vec4(normal,-dot(normal,facePoint));
#else
    return vec4(0.0);
#endif
}

bool activePlanarMirror() {
    vec4 plane=selectedMirrorPlane();
    return dot(plane.xyz,plane.xyz)>0.5;
}

vec3 reflectMirrorPosition(vec3 player) {
    vec4 plane=selectedMirrorPlane();
    return player-2.0*(dot(plane.xyz,player)+plane.w)*plane.xyz;
}

// Match the reflected raster projection exactly. Mirror surface points lie
// on the plane and stay fixed, so this is also the surface's projective UV.
vec2 planarMirrorUV(vec3 player) {
    if(!activePlanarMirror()) return vec2(-1.0);
    vec4 clip=gbufferProjection*gbufferModelView*vec4(reflectMirrorPosition(player),1.0);
    if(clip.w<=1e-6) return vec2(-1.0);
    return clip.xy/clip.w*0.5+0.5;
}

bool planarMirrorSurface(vec3 player,vec3 normal) {
    vec4 plane=selectedMirrorPlane();
    if(dot(plane.xyz,plane.xyz)<0.5) return false;
    bool onFace=abs(dot(plane.xyz,player)+plane.w)<0.003;
    // Material metadata is checked by the caller. Every coplanar diamond face
    // shares this projection, including adjacent blocks in a mirror wall.
    return onFace && dot(safeNormalize(normal),plane.xyz)>0.95;
}
#endif
