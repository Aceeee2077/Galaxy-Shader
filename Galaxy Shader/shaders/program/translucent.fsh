varying float vCloudShadow;
#include "/lib/common.glsl"
#include "/lib/lighting.glsl"
#include "/lib/reflections.glsl"
#include "/lib/water.glsl"
uniform sampler2D texture, colortex4;
uniform float alphaTestRef;
varying vec2 vTex, vLight;
varying vec4 vColor;
varying vec3 vPlayer, vNormal, vTangent, vBitangent;
// Material IDs are categorical; perspective interpolation can cross emission boundaries.
flat in float vId;
/* DRAWBUFFERS:0 */
void main() {
    vec4 tex=texture2D(texture,vTex)*vColor;
    if(tex.a<0.001) discard;
    vec3 n=safeNormalize(vNormal);
    if(abs(vId-10000.0)<0.5) {
        vec2 uv=gl_FragCoord.xy*pixelSize();
        vec3 view=(gbufferModelView*vec4(vPlayer,1.0)).xyz;
        float viewDistance=length(view);
        float d=texture2D(depthtex1,uv).r;
        float thickness=skyDepth(d)>0.5 ? 32.0 : max(length(viewPosition(uv,d))-viewDistance,0.0);
        vec3 geometric=n;
        n=waterNormal(vPlayer+cameraPosition,n,viewDistance);
        if(dot(n,-vPlayer)<0.0) { n=-n; geometric=-geometric; }
        float rain=weatherRainAmount();
        float storm=weatherStormAmount();
        // Only wave slope displaces the background; flat water stays sharp.
        // Water's IOR controls both refraction and the Fresnel reflection.
        vec2 slope=(mat3(gbufferModelView)*(n-geometric)).xy;
        float refractStrength=(1.0-1.0/WATER_REFRACT_IOR)*
                              (0.15+rain*(0.12+storm*0.06));
        vec2 refrUV=clamp(uv+slope*refractStrength*min(thickness,4.0)/
                         (1.0+viewDistance*0.012),pixelSize(),1.0-pixelSize());
        float rd=texture2D(depthtex1,refrUV).r;
        if(skyDepth(rd)<0.5 && length(viewPosition(refrUV,rd))<viewDistance+0.05) refrUV=uv;
#if WATER_QUALITY >= 3
        // Dispersion is a fraction of the physical refraction offset: red and
        // blue separate while green stays on the geometric ray.
        vec2 chroma=slope*refractStrength*min(thickness,4.0)*0.18/
                    (1.0+viewDistance*0.012);
        vec3 behind=chromaticRefraction(colortex4,refrUV,chroma);
#else
        vec3 behind=texture2D(colortex4,refrUV).rgb;
#endif
#if WATER_QUALITY > 1
        // Clear weather uses one sharp lookup; rain adds a little blur.
        if(rain>0.05) {
            vec2 blurRadius=(rain*2.0+storm*0.9)*pixelSize()*
                            (0.5+thickness*0.18);
            int taps=min(WATER_QUALITY,3);
            float behindWeight=1.0;
            for(int i=1;i<3;++i) {
                if(i>=taps) break;
                vec2 suv=clamp(refrUV+diskSample(i,taps)*blurRadius,pixelSize(),1.0-pixelSize());
                float sd=texture2D(depthtex1,suv).r;
                if(skyDepth(sd)<0.5 && length(viewPosition(suv,sd))<viewDistance+max(thickness,2.0)) {
                    behind+=texture2D(colortex4,suv).rgb;
                    behindWeight+=1.0;
                }
            }
            behind/=behindWeight;
        }
#endif
        float turbidity=rain*(0.35+storm*0.35);
        vec3 absorb=exp(-WATER_ABSORPTION*(thickness*(1.0+turbidity))*FOG_DENSITY/WATER_CLARITY);
        vec3 biome=mix(vec3(0.010,0.065,0.075),toLinear(vColor.rgb)*0.16,0.25);
        // Water reuses one radiance for the body fill, the solar glint and the
        // shore foam, so a water fragment evaluates the atmospheric
        // transmittance once instead of up to three times.
        vec3 sunRadiance=directionalRadiance();
        vec3 waterLight=ambientRadiance(vec3(0,1,0),vLight.y)+sunRadiance*0.12;
        vec3 transmission=behind*absorb+biome*waterLight*(1.0-absorb);
        transmission=mix(transmission,biome*0.85,turbidity*0.16);
        float f0=pow((WATER_REFRACT_IOR-1.0)/(WATER_REFRACT_IOR+1.0),2.0);
        float fresnel=f0+(1.0-f0)*pow(1.0-sat(dot(n,safeNormalize(-vPlayer))),5.0);
        fresnel=sat(fresnel+rain*0.06+storm*rain*0.04);
        // Reflected sky is analytic and cheap; traced hits stay opt-in because
        // the screen-space march is the most expensive thing a water pixel can
        // do. The ambient scale matches the shared environment probe.
        vec3 reflected=skyReflection(reflect(safeNormalize(vPlayer),n),cameraPosition+vPlayer)*
                       mix(0.04,1.0,vLight.y*vLight.y);
#if WATER_REFLECTIONS == 1 && SSR_QUALITY > 0
        vec4 ssr=traceReflection(colortex4,view,n,mix(0.10,0.06,storm));
        reflected=mix(reflected,ssr.rgb,ssr.a);
#endif
        Material m=defaultMaterial(toLinear(tex.rgb),n);
        m.f0=vec3(f0); m.roughness=mix(0.075,0.055,storm);
#if DIMENSION == 0
        // The resolved wave slopes carry the broadening at sunrise; a tighter
        // microfacet lobe keeps the reflected solar path bright and segmented.
        m.roughness=mix(m.roughness,0.045,goldenHourAmount()*(1.0-rain));
#endif
        m.roughness=specularFilteredRoughness(n,m.roughness);
        vec3 spec=vec3(0.0);
#if DIMENSION == 0
        // A single shadow tap keeps the sun glint without a PCSS blocker search.
        spec=specularBRDF(m,safeNormalize(-vPlayer),lightDirection())*sunRadiance*
             shadowVisibility(vPlayer,n,false)*vCloudShadow*smoothstep(0.05,0.4,vLight.y);
#endif
        vec3 stormHighlight=lightningBoltPosition.w*vec3(0.42,0.56,0.82)*
                            (0.25+0.75*fresnel)*rain;
        vec3 color=mix(transmission,reflected,fresnel)+spec+stormHighlight;
        color=mix(behind,color,smoothstep(0.0,0.18,thickness));
        float shore=1.0-smoothstep(0.0,1.8,thickness);
        if(shore>0.0) {
            vec2 foamPos=(vPlayer.xz+cameraPosition.xz)*1.7+weatherWindDirection()*frameTimeCounter*0.6;
            float foamNoise=valueNoise(foamPos)*0.62+valueNoise(foamPos*2.17+vec2(9.3,4.1))*0.38;
            float foamBand=shore*smoothstep(0.42,0.78,foamNoise)*
                           (0.55+0.45*sin(thickness*9.0-frameTimeCounter*2.2));
            vec3 foamLight=ambientRadiance(vec3(0.0,1.0,0.0),vLight.y);
#if DIMENSION == 0
            foamLight+=sunRadiance*max(lightDirection().y,0.0)*
                       shadowVisibility(vPlayer,geometric,false)*vCloudShadow;
#endif
            color=mix(color,vec3(0.72,0.80,0.82)*foamLight,sat(foamBand*0.45));
        }
#if WATER_QUALITY >= 3
        // Whitecaps on steep wind waves, independent of the shore band. The
        // crest noise drifts with the same wind direction as the surface.
        float crestNoise=valueNoise((vPlayer.xz+cameraPosition.xz)*0.9+
                                    weatherWindDirection()*frameTimeCounter*0.8);
        float crest=crestFoamAmount(slope,crestNoise,storm);
        if(crest>0.0) {
            vec3 crestLight=ambientRadiance(vec3(0.0,1.0,0.0),vLight.y);
#if DIMENSION == 0
            crestLight+=sunRadiance*max(lightDirection().y,0.0)*
                        shadowVisibility(vPlayer,geometric,false)*vCloudShadow;
#endif
            color=mix(color,vec3(0.72,0.80,0.82)*crestLight,crest*0.14);
        }
#endif
        // The opaque background has already been transmitted exactly once.
        gl_FragData[0]=vec4(max(color,vec3(0)),1.0);
        return;
    }
    Material m=defaultMaterial(toLinear(tex.rgb),n);
    vec3 color=shadeSurface(m,vPlayer,vLight,vId);
    gl_FragData[0]=vec4(max(color,vec3(0)),tex.a);
}
