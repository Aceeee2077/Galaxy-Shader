#ifndef SE_SSAO
#define SE_SSAO
#include "/lib/noise.glsl"
uniform sampler2D colortex0, colortex1, colortex2, colortex3;
#include "/lib/gtao.glsl"
#if INDIRECT_QUALITY >= 2
// Test the open segment joining two visible surfaces. A nearer depth at any
// interior point blocks the exchange; sky and screen exits contribute no light.
// Normal offsets prevent a surface from rejecting its own outgoing segment.
float diffuseBounceVisibility(vec3 start, vec3 finish) {
    for(int j=1;j<=3;++j) {
        vec3 p=mix(start,finish,float(j)*0.25);
        if(p.z>=-near) return 0.0;
        vec2 uv=projectView(p);
        if(screenInside(uv)<0.5) return 0.0;
        float d=texture2D(depthtex1,uv).r;
        if(skyDepth(d)>0.5) continue;
        float sceneZ=viewPosition(uv,d).z;
        float bias=0.035+min(-p.z,40.0)*0.001;
        if(sceneZ-p.z>bias) return 0.0;
    }
    return 1.0;
}

vec3 cinematicDiffuseBounce(vec2 uv, vec3 view, vec3 worldNormal) {
    vec4 receiver=texture2D(colortex2,uv);
    // Conductors have no diffuse lobe; high-F0 dielectric mirrors retain only
    // their diffuse energy. Deferred applies the receiver albedo exactly once.
    float receiverDiffuse=receiver.a<0.0 ? 0.0 : 1.0-sat(receiver.a);
    if(receiverDiffuse<=0.001) return vec3(0.0);
    vec3 n=safeNormalize(mat3(gbufferModelView)*worldNormal);
    const float radius=2.5;
    const int count=12;
    vec2 radiusUV=vec2(gbufferProjection[0][0],gbufferProjection[1][1])*
                  radius/max(-view.z,1.0)*0.5;
    radiusUV=min(radiusUV,vec2(0.18));
    vec3 bounce=vec3(0.0);
    for(int i=0;i<count;++i) {
        vec2 suv=uv+diskSample(i,count)*radiusUV;
        if(screenInside(suv)<0.5) continue;
        float depth=texture2D(depthtex1,suv).r;
        if(skyDepth(depth)>0.5) continue;
        vec4 meta=texture2D(colortex3,suv);
        if(meta.a<0.5 || meta.b>0.5) continue;
        vec3 source=viewPosition(suv,depth);
        vec3 delta=source-view;
        float dist=length(delta);
        if(dist<0.05 || dist>=radius) continue;
        vec3 dir=delta/dist;
        float receiverCos=max(dot(n,dir)-0.035,0.0);
        if(receiverCos<=0.0) continue;
        vec3 sourceNormal=safeNormalize(mat3(gbufferModelView)*
            (texture2D(colortex1,suv).xyz*2.0-1.0));
        float sourceCos=max(dot(sourceNormal,-dir)-0.035,0.0);
        if(sourceCos<=0.0) continue;
        vec4 sourceMaterial=texture2D(colortex2,suv);
        float sourceDiffuse=sourceMaterial.a<0.0 ? 0.0 : 1.0-sat(sourceMaterial.a);
        if(sourceDiffuse<=0.001) continue;
        float visibility=diffuseBounceVisibility(view+n*0.04,source+sourceNormal*0.04);
        if(visibility<=0.0) continue;
        float range=1.0-smoothstep(radius*0.2,radius,dist);
        // Bounded form-factor approximation: both cosine lobes, finite-distance
        // attenuation, and a fixed candidate count. Rejected samples cannot
        // boost the remaining sources as they leave the screen.
        float exchange=receiverCos*sourceCos*range/(1.0+dist*dist*0.5);
        vec3 radiance=max(texture2D(colortex0,suv).rgb,vec3(0.0));
        float peak=max(radiance.r,max(radiance.g,radiance.b));
        // Preserve hue at HDR emitters instead of independently clipping RGB.
        radiance*=min(1.0,3.0/max(peak,0.001));
        bounce+=radiance*exchange*sourceDiffuse;
    }
    return bounce*(0.24/float(count))*receiverDiffuse;
}
#endif

vec4 screenIndirect(vec2 uv, vec3 view, vec3 worldNormal) {
#if INDIRECT_QUALITY >= 2
    return vec4(cinematicDiffuseBounce(uv,view,worldNormal),
                gtaoVisibility(uv,view,worldNormal));
#else
    vec3 bounce=vec3(0.0);
    float weight=0.0;
#if INDIRECT_QUALITY > 0
    vec3 n=safeNormalize(mat3(gbufferModelView)*worldNormal);
    int count=INDIRECT_QUALITY*4;
    float radius=1.25;
    vec2 radiusUV=vec2(gbufferProjection[0][0],gbufferProjection[1][1])*radius/max(-view.z,1.0)*0.5;
    radiusUV=min(radiusUV,vec2(0.12));
    for(int i=0;i<16;++i) {
        if(i>=count) break;
        vec2 suv=uv+diskSample(i,count)*radiusUV;
        if(screenInside(suv)<0.5) continue;
        float depth=texture2D(depthtex1,suv).r;
        if(skyDepth(depth)>0.5) continue;
        vec4 meta=texture2D(colortex3,suv);
        if(meta.a<0.5 || meta.b>0.5) continue;
        vec3 delta=viewPosition(suv,depth)-view;
        float dist=length(delta);
        vec3 dir=delta/max(dist,0.001);
        float range=1.0-smoothstep(radius*0.25,radius,dist);
        float facing=max(dot(n,dir)-0.08,0.0);
        weight+=1.0;
        if(facing*range<=0.0) continue;
        vec3 otherNormal=safeNormalize(mat3(gbufferModelView)*(texture2D(colortex1,suv).xyz*2.0-1.0));
        float exchange=max(dot(otherNormal,-dir),0.0)*facing*range;
        bounce+=min(texture2D(colortex0,suv).rgb,vec3(3.0))*exchange;
    }
    bounce/=max(weight,1.0);
#endif
    float visibility=gtaoVisibility(uv,view,worldNormal);
    return vec4(bounce*(0.12*float(INDIRECT_QUALITY)),visibility);
#endif
}
#endif
