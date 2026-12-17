#include "/lib/common.glsl"
#if MIRROR_REFLECTIONS >= 2
#include "/lib/planar_mirror.glsl"
#endif
uniform sampler2D texture;
varying vec2 vTex;
varying vec4 vShadowColor;
varying float vShadowFacing;
in vec3 vShadowPlayer;
flat in int vMirrorCapture;
const vec4 shadowcolor0ClearColor=vec4(0.0,0.0,0.0,0.0);
// Material IDs are categorical; perspective interpolation can cross emission boundaries.
flat in float vId;
/* DRAWBUFFERS:0 */
void main() {
#if MIRROR_REFLECTIONS >= 2
    // Clip each primitive to its atlas half even when its original clip x was
    // outside the view frustum. The remap alone would allow cross-half spills.
    bool rightHalf=gl_FragCoord.x>=float(shadowMapResolution)*0.5;
    if(rightHalf!=(vMirrorCapture==1)) discard;
    if(vMirrorCapture==1) {
        vec4 plane=selectedMirrorPlane();
        // Keep objects on the observer side, including partially clipped
        // triangles; do not reflect through the back of the diamond wall.
        if(dot(plane.xyz,vShadowPlayer)+plane.w<0.001) discard;
    }
#endif
    if(vId==10000.0 || vId==10010.0) discard;
    vec4 tex=texture2D(texture,vTex);
    if(tex.a<0.1) discard;
#if MIRROR_REFLECTIONS >= 2
    // Real current-frame textured geometry, including player entities supplied
    // by Iris. Alpha stores a validity bit and the sun-facing cosine.
    gl_FragData[0]=vec4(toLinear(tex.rgb*vShadowColor.rgb),0.1+0.9*vShadowFacing);
#else
    gl_FragData[0]=vec4(1.0);
#endif
}
