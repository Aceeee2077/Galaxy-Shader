#ifndef SE_CONTACT_SHADOWS
#define SE_CONTACT_SHADOWS

// Short deterministic light rays recover contacts smaller than a shadow texel.
// Screen exits and sky are unoccluded; no per-frame dither is introduced.
float contactShadowVisibility(vec3 view, vec3 worldNormal) {
#if DIMENSION != 0 || SHADOW_QUALITY < 3
    return 1.0;
#else
    vec3 n = safeNormalize(mat3(gbufferModelView) * worldNormal);
    vec3 light = safeNormalize(shadowLightPosition);
    if (dot(n, light) <= 0.05 || -view.z > 40.0) return 1.0;
#if SHADOW_QUALITY >= 4
    const int steps = 8;
#else
    const int steps = 6;
#endif
    const float reach = 0.55;
    vec3 start = view + n * 0.025;
    for (int i = 1; i <= steps; ++i) {
        float t = reach * float(i) / float(steps);
        vec3 p = start + light * t;
        if (p.z >= -near) break;
        vec2 uv = projectView(p);
        vec2 margin = pixelSize();
        if (any(lessThan(uv, margin)) || any(greaterThan(uv, 1.0-margin))) break;
        float d = texture2D(depthtex1, uv).r;
        if (skyDepth(d) > 0.5) continue;
        float separation = viewPosition(uv, d).z - p.z;
        // A bounded thickness rejects unrelated foreground silhouettes.
        float thickness = 0.035 + t * 0.035;
        if (separation > 0.008 && separation < thickness) {
            float edge = smoothstep(0.0, 0.06, min(min(uv.x, uv.y), min(1.0-uv.x, 1.0-uv.y)));
            float fade = 1.0-smoothstep(24.0, 40.0, -view.z);
            return 1.0 - 0.75 * edge * fade * (1.0-smoothstep(reach*0.65, reach, t));
        }
    }
    return 1.0;
#endif
}
#endif
