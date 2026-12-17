#include "/lib/common.glsl"
#include "/lib/buffers.glsl"
#include "/lib/pbr.glsl"
#include "/lib/reflections.glsl"
#include "/lib/ssao.glsl"
#include "/lib/colored_light.glsl"
#include "/lib/shadows.glsl"
#include "/lib/contact_shadows.glsl"
#include "/lib/mirror.glsl"
varying vec2 texcoord;
/* DRAWBUFFERS:04 */
void main() {
    vec2 uv=texcoord;
    float d=texture2D(depthtex1,uv).r;
    vec3 view=viewPosition(uv,d);
    vec3 player=playerPosition(view);
    vec3 color=texture2D(colortex0,uv).rgb;
    if(skyDepth(d)>0.5) {
        color=skyWithClouds(worldDirection(view),cameraPosition,true);
    } else {
        vec4 meta=texture2D(colortex3,uv);
        if(meta.a>0.5 && meta.b<0.5) {
            vec4 nr=texture2D(colortex1,uv);
            vec3 n=safeNormalize(nr.xyz*2.0-1.0);
#if DIMENSION == 0 && SHADOW_QUALITY >= 3
            float contact=meta.r>0.02 ? contactShadowVisibility(view,n) : 1.0;
            if(contact<0.999 && meta.r>0.02) {
                vec4 base=texture2D(colortex2,uv);
                Material surface=defaultMaterial(base.rgb,n);
                surface.roughness=nr.a;
                surface.metal=base.a<0.0 ? 1.0 : 0.0;
                surface.f0=base.a<0.0 ? base.rgb : vec3(base.a);
                float nl=max(dot(n,lightDirection()),0.0);
                float diffuse=1.0-surface.metal;
#if CINEMATIC_MATERIALS == 1
                diffuse*=1.0-max(surface.f0.r,max(surface.f0.g,surface.f0.b));
#endif
                vec3 direct=(base.rgb*diffuse*nl+
                    specularBRDF(surface,safeNormalize(-player),lightDirection()))*
                    directionalRadiance()*smoothstep(0.02,0.40,meta.r);
                // Match the original PCSS receiver, including its penumbra,
                // before removing light. Only estimated direct light is
                // removed; incandescent emission is explicitly reserved.
                direct*=shadowVisibility(player,n,true)*cloudShadow(player+cameraPosition);
                vec3 available=max(color-base.rgb*meta.g*5.0,vec3(0.0));
                color-=min(available,direct)*(1.0-contact);
            }
#endif
            vec4 indirect=screenIndirect(uv,view,n);
            color=color*indirect.a+indirect.rgb*texture2D(colortex2,uv).rgb;
            color+=screenColoredLight(uv,view,n)*texture2D(colortex2,uv).rgb;
            if(nr.a<0.65) {
                vec4 albedo=texture2D(colortex2,uv);
                vec3 f0=albedo.a<0.0 ? albedo.rgb : vec3(albedo.a);
                vec3 f=fresnelSchlick(f0,dot(n,safeNormalize(-player)));
                bool diamondMirror=abs(meta.a-0.75)<0.02;
                vec4 planar=vec4(0.0);
                if(diamondMirror && nr.a<0.06) planar=tracePlanarMirror(player,n);
                vec3 reflected=planar.rgb;
                if(planar.a<0.5) {
                    reflected=environmentReflection(player,n,nr.a,meta.r);
                    // A mirror must not sample its own visible image or a
                    // single light-depth sheet as a stand-in for another view.
                    // Keep SSR for ordinary materials and the explicit low-cost
                    // screen-space-only mirror option.
                    bool allowSSR=!diamondMirror;
#if MIRROR_REFLECTIONS == 1
                    allowSSR=true;
#endif
                    if(allowSSR) {
                        vec4 ssr=traceReflection(colortex0,view,n,nr.a);
                        reflected=mix(reflected,ssr.rgb,ssr.a);
                    }
                }
                color+=reflected*f*(1.0-nr.a*0.7);
            }
        }
    }
    gl_FragData[0]=vec4(max(color,vec3(0)),1.0);
    gl_FragData[1]=vec4(max(color,vec3(0)),1.0);
}
