#include "/lib/common.glsl"
#include "/lib/wind.glsl"
attribute vec4 mc_Entity;
attribute vec4 mc_midTexCoord;
out vec2 stageTex;
out vec4 stageShadowColor;
out float stageShadowFacing;
out vec3 stagePlayer;
// Material IDs are categorical; perspective interpolation can cross emission boundaries.
flat out float stageId;
void main() {
    vec4 shadowView=gl_ModelViewMatrix*gl_Vertex;
    vec3 player=(shadowModelViewInverse*shadowView).xyz;
    float upper=gl_MultiTexCoord0.t<mc_midTexCoord.t ? 1.0 : 0.0;
    if(mc_Entity.x==10004.0) upper=1.0;
    player+=vegetationWind(player+cameraPosition,mc_Entity.x,upper);
    gl_Position=gl_ProjectionMatrix*shadowModelView*vec4(player,1.0);
    stageTex=(gl_TextureMatrix[0]*gl_MultiTexCoord0).xy;
    stageId=mc_Entity.x;
    stageShadowColor=gl_Color;
    stagePlayer=player;
    vec3 worldNormal=safeNormalize(mat3(shadowModelViewInverse)*gl_NormalMatrix*gl_Normal);
    stageShadowFacing=max(dot(worldNormal,lightDirection()),0.0);
}
