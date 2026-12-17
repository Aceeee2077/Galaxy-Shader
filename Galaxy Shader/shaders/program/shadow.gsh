#include "/lib/common.glsl"
#if MIRROR_REFLECTIONS >= 2
#include "/lib/planar_mirror.glsl"
#endif
layout(triangles) in;
layout(triangle_strip, max_vertices=6) out;
in vec2 stageTex[];
in vec4 stageShadowColor[];
in float stageShadowFacing[];
in vec3 stagePlayer[];
flat in float stageId[];
out vec2 vTex;
out vec4 vShadowColor;
out float vShadowFacing;
out vec3 vShadowPlayer;
flat out float vId;
flat out int vMirrorCapture;

void emitShadowVertex(int source, vec4 clip, int mirrorCapture) {
    vTex=stageTex[source];
    vShadowColor=stageShadowColor[source];
    vShadowFacing=stageShadowFacing[source];
    vShadowPlayer=stagePlayer[source];
    vId=stageId[source];
    vMirrorCapture=mirrorCapture;
    gl_Position=clip;
    EmitVertex();
}

void main() {
    for(int i=0;i<3;++i) {
        vec4 clip=gl_in[i].gl_Position;
#if MIRROR_REFLECTIONS >= 2
        // Light depth and albedo occupy the left half of the shared atlas.
        clip.x=0.5*clip.x-0.5*clip.w;
#endif
        emitShadowVertex(i,clip,0);
    }
    EndPrimitive();
#if MIRROR_REFLECTIONS >= 2
    if(activePlanarMirror()) {
        for(int i=0;i<3;++i) {
            // Reflecting reverses handedness. Reverse vertex order as well so
            // the normal shadow pass's back-face culling remains correct.
            int source=2-i;
            vec3 reflected=reflectMirrorPosition(stagePlayer[source]);
            vec4 clip=gbufferProjection*gbufferModelView*vec4(reflected,1.0);
            clip.x=0.5*clip.x+0.5*clip.w;
            emitShadowVertex(source,clip,1);
        }
        EndPrimitive();
    }
#endif
}
