"""Generate Iris entrypoints/settings and a deterministic, directly installable ZIP."""
from pathlib import Path
import hashlib
import json
import zipfile

ROOT = Path(__file__).resolve().parents[1]
PACK = ROOT / 'Galaxy Shader'
SHADERS = PACK / 'shaders'
VERSION = '1.18.1'

PROGRAMS = {
    'gbuffers_basic': ('geometry', 'effect', ['BASIC']),
    'gbuffers_line': ('geometry', 'effect', ['BASIC']),
    'gbuffers_textured': ('geometry', 'geometry', []),
    'gbuffers_textured_lit': ('geometry', 'geometry', []),
    'gbuffers_terrain': ('geometry', 'geometry', ['TERRAIN']),
    'gbuffers_damagedblock': ('geometry', 'effect', ['TERRAIN']),
    'gbuffers_entities': ('geometry', 'geometry', ['ENTITY']),
    'gbuffers_entities_translucent': ('geometry', 'translucent', ['ENTITY']),
    'gbuffers_entities_glowing': ('geometry', 'geometry', ['ENTITY']),
    'gbuffers_spidereyes': ('geometry', 'effect', ['ENTITY']),
    'gbuffers_block': ('geometry', 'geometry', ['BLOCK_ENTITY']),
    'gbuffers_block_translucent': ('geometry', 'translucent', ['BLOCK_ENTITY']),
    'gbuffers_hand': ('geometry', 'geometry', ['HAND']),
    'gbuffers_hand_water': ('geometry', 'geometry', ['HAND']),
    'gbuffers_water': ('geometry', 'translucent', ['TERRAIN']),
    'gbuffers_weather': ('geometry', 'weather', []),
    'gbuffers_particles': ('geometry', 'translucent', []),
    'gbuffers_particles_translucent': ('geometry', 'translucent', []),
    'gbuffers_armor_glint': ('geometry', 'effect', []),
    'gbuffers_beaconbeam': ('geometry', 'effect', []),
    'gbuffers_lightning': ('geometry', 'effect', ['BASIC']),
    'gbuffers_skybasic': ('fullscreen', 'sky', []),
    'gbuffers_skytextured': ('fullscreen', 'sky', []),
    'gbuffers_clouds': ('fullscreen', 'sky', []),
    'shadow': ('shadow', 'shadow', []),
    **{name: ('fullscreen', name, []) for name in
       ['deferred', 'composite', 'composite1', 'composite2', 'composite3', 'composite4', 'final']},
}

PROFILE_KEYS = ['shadowMapResolution','shadowDistance','SHADOW_QUALITY','TAA_QUALITY','CLOUD_QUALITY',
                'WATER_QUALITY','WATER_REFLECTIONS','SSR_QUALITY','AO_QUALITY','INDIRECT_QUALITY',
                'VOLUMETRIC_QUALITY','WEATHER_QUALITY','TERRAIN_FOG_QUALITY',
                'BLOOM_QUALITY','DOF_QUALITY','MOTION_BLUR','COLORED_LIGHT_QUALITY',
                'COSMIC_SKY_QUALITY','CINEMATIC_MATERIALS','MIRROR_REFLECTIONS']
PROFILES = {
    'POTATO': [1024,'64.0',1,0,1,1,0,0,0,0,0,0,0,1,0,0,0,0,0,0],
    'LOW': [1024,'96.0',1,1,1,1,0,0,1,0,0,1,1,1,0,0,0,1,1,0],
    'MEDIUM': [2048,'96.0',2,2,2,2,0,1,1,0,1,2,1,2,0,0,1,1,1,1],
    'HIGH': [2048,'128.0',3,3,3,2,0,2,2,1,2,3,2,2,0,0,2,2,1,2],
    'ULTRA': [4096,'192.0',4,3,4,3,1,3,3,2,3,4,3,3,0,0,2,3,1,2],
    'CINEMATIC': [4096,'128.0',5,3,4,3,1,4,4,2,4,4,3,3,0,0,3,3,1,3],
    'MIRROR': [4096,'64.0',4,3,3,3,1,4,3,2,3,3,2,2,0,0,2,2,1,3],
}
PROFILE_KEYS += ['TONEMAP_MODE','AUTO_EXPOSURE','SATURATION','EXPOSURE']
for profile,values in PROFILES.items():
    values += [3,1,'1.0','1.5'] if profile=='CINEMATIC' else [2,0,'1.1','1.25']
SCREENS = {
    'LIGHTING': 'SUN_INTENSITY SUN_ANGULAR_RADIUS SKYLIGHT_STRENGTH NIGHT_BRIGHTNESS INDIRECT_QUALITY VOLUMETRIC_QUALITY COLORED_LIGHT_QUALITY',
    'TEMPORAL': 'TAA_QUALITY AA_QUALITY',
    'SHADOWS': 'shadowMapResolution shadowDistance SHADOW_QUALITY SHADOW_SOFTNESS',
    'AO': 'AO_QUALITY',
    'ATMOSPHERE': 'TERRAIN_FOG_QUALITY FOG_DENSITY DAWN_HAZE WIND_STRENGTH NIGHT_BRIGHTNESS BIOME_BLEND PARTICLE_LAYER TWILIGHT_OPTICS ZODIACAL_BAND ICE_HALOS ICE_HALO_COMPANIONS BISHOPS_RING LUNAR_CORONA STAR_SCINTILLATION STAR_COLOR AIRGLOW_RIPPLES GREEN_FLASH ATMOSPHERIC_REFRACTION ANTISOLAR_RAYS',
    'CLOUDS': 'CLOUD_QUALITY CLOUD_COVERAGE CLOUD_SHADOW_STRENGTH CLOUD_SPEED CLOUD_TYPES CLOUD_IRIDESCENCE NOCTILUCENT_CLOUDS NLC_WAVES NACREOUS_CLOUDS',
    'WEATHER': 'WEATHER_QUALITY RAIN_INTENSITY RIPPLE_STRENGTH GODRAY_STRENGTH WEATHER_EFFECTS MOONBOW FOGBOW',
    'END_SKY': 'END_PLANETS END_ORBIT_SPEED',
    'WATER': 'WATER_QUALITY WATER_WAVES WATER_REFLECTIONS WATER_CLARITY RIPPLE_STRENGTH SSR_QUALITY',
    'REFLECTIONS': 'SSR_QUALITY MIRROR_REFLECTIONS WET_SURFACES',
    'MATERIALS': 'PBR_MODE CINEMATIC_MATERIALS WET_SURFACES SURFACE_SEASONS',
    'POST_PROCESS': 'BLOOM_QUALITY BLOOM_STRENGTH TONEMAP_MODE EXPOSURE AUTO_EXPOSURE SATURATION CONTRAST DOF_QUALITY MOTION_BLUR',
    'PERFORMANCE': 'shadowMapResolution shadowDistance TAA_QUALITY CLOUD_QUALITY WEATHER_QUALITY TERRAIN_FOG_QUALITY SSR_QUALITY AO_QUALITY INDIRECT_QUALITY VOLUMETRIC_QUALITY',
    'COSMIC_SKY': 'COSMIC_SKY_QUALITY COSMIC_SKY_STRENGTH AURORA_FOLDS CELESTIAL_EVENTS',
    'SEASONS': 'SEASON_MODE SEASON_STRENGTH',
}

def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(data, encoding='utf-8', newline='\n')

def shader_digest():
    digest=hashlib.sha256()
    for path in sorted(p for p in SHADERS.rglob('*') if p.is_file()):
        digest.update(path.relative_to(SHADERS).as_posix().encode())
        digest.update(b'\0'); digest.update(path.read_bytes()); digest.update(b'\0')
    return digest.hexdigest()

def generate():
    for folder, dim in [('',0),('world0',0),('world-1',-1),('world1',1)]:
        for name, (vert, frag, flags) in PROGRAMS.items():
            stages=[('vsh',vert),('fsh',frag)]
            if name=='shadow': stages.append(('gsh','shadow'))
            for ext, source in stages:
                content = '#version 330 compatibility\n'
                content += f'#define DIMENSION {dim}\n'
                content += ''.join(f'#define {flag}\n' for flag in flags)
                content += f'#include "/program/{source}.{ext}"\n'
                write(SHADERS / folder / f'{name}.{ext}', content)
    props = [
        f'# Galaxy Shader {VERSION} - Community Project',
        'clouds=off', 'sun=false', 'moon=false', 'stars=false',
        'oldLighting=false', 'oldHandLight=false', 'underwaterOverlay=false',
        'vignette=false', 'separateAo=true', 'frustum.culling=true',
        '#if MIRROR_REFLECTIONS >= 2', 'shadow.culling=false', '#else', 'shadow.culling=true', '#endif',
        'shadowEntities=true', 'shadowPlayer=true', 'rain.depth=false', 'beacon.beam.depth=false',
        'particles.ordering=after',
        'size.buffer.colortex5=0.25 0.25', 'size.buffer.colortex6=0.25 0.25',
        'screen=<profile> [LIGHTING] [TEMPORAL] [SHADOWS] [AO] [ATMOSPHERE] [CLOUDS] [WEATHER] [COSMIC_SKY] [END_SKY] [WATER] [REFLECTIONS] [MATERIALS] [POST_PROCESS] [SEASONS] [PERFORMANCE]',
        'screen.columns=2',
        'sliders=CLOUD_COVERAGE CLOUD_SHADOW_STRENGTH CLOUD_SPEED WATER_WAVES WATER_CLARITY SHADOW_SOFTNESS SKYLIGHT_STRENGTH COSMIC_SKY_STRENGTH BLOOM_STRENGTH RAIN_INTENSITY RIPPLE_STRENGTH GODRAY_STRENGTH EXPOSURE SATURATION CONTRAST FOG_DENSITY DAWN_HAZE WIND_STRENGTH SUN_INTENSITY SUN_ANGULAR_RADIUS NIGHT_BRIGHTNESS SEASON_STRENGTH TWILIGHT_OPTICS STAR_SCINTILLATION',
    ]
    for name, values in PROFILES.items():
        props.append(f'profile.{name}='+' '.join(f'{k}:{v}' for k,v in zip(PROFILE_KEYS,values)))
    for name, options in SCREENS.items():
        props.append(f'screen.{name}={options}')
    for folder in ['', 'world0/', 'world-1/', 'world1/']:
        for name, (_,frag,_) in PROGRAMS.items():
            if frag == 'geometry':
                for attachment in [1,2,3]:
                    props.append(f'blend.{folder}{name}.colortex{attachment}=off')
            if frag in ['translucent','effect','weather']:
                props.append(f'alphaTest.{folder}{name}=off')
        props.append(f'blend.{folder}gbuffers_water=SRC_ALPHA ONE_MINUS_SRC_ALPHA ONE ONE_MINUS_SRC_ALPHA')
        props.append(f'blend.{folder}shadow=off')
        # Iris must not alpha-test the encoded capture validity/facing channel.
        # shadow.fsh already tests the source atlas alpha explicitly.
        props.append(f'alphaTest.{folder}shadow=off')
    write(SHADERS/'shaders.properties','\n'.join(props)+'\n')
    labels = {
        'CINEMATIC_MATERIALS':('Vanilla physical materials','原版物理材质'),
        'MIRROR_REFLECTIONS':('Diamond mirror reflections','钻石镜面反射'),
        'shadowMapResolution':('Shadow resolution','阴影分辨率'),
        'shadowDistance':('Shadow distance','阴影距离'),
        'SHADOW_QUALITY':('PCSS shadows','PCSS 柔和阴影'),
        'SHADOW_SOFTNESS':('Shadow softness','阴影柔和度'),
        'SKYLIGHT_STRENGTH':('Sky fill strength','天空补光强度'),
        'SUN_ANGULAR_RADIUS':('Sun angular radius','太阳角半径'),
        'CLOUD_SHADOW_STRENGTH':('Cloud shadow strength','云影强度'),
        'TAA_QUALITY':('Temporal anti-aliasing','时域抗锯齿'),
        'CLOUD_QUALITY':('Cloud quality','云层质量'),
        'CLOUD_COVERAGE':('Cloud coverage','云量'), 'CLOUD_SPEED':('Cloud speed','云速'),
        'WATER_QUALITY':('Water quality','水体质量'), 'WATER_WAVES':('Water waves','水波强度'),
        'WATER_REFLECTIONS':('Water reflections','水面反射'),
        'WATER_CLARITY':('Water clarity','水体清澈度'),
        'SSR_QUALITY':('Screen-space reflections','屏幕空间反射'),
        'AO_QUALITY':('Ambient occlusion','环境光遮蔽'),
        'INDIRECT_QUALITY':('Indirect lighting','间接光照'),
        'COLORED_LIGHT_QUALITY':('Colored light','彩色光源'),
        'COSMIC_SKY_QUALITY':('Cosmic sky','宇宙天空'),
        'COSMIC_SKY_STRENGTH':('Galaxy / aurora strength','银河 / 极光强度'),
        'CELESTIAL_EVENTS':('Celestial events','天象事件'),
        'BIOME_BLEND':('Biome atmosphere','群系氛围'),
        'PARTICLE_LAYER':('Particle layer','世界粒子'),
        'CLOUD_TYPES':('Cloud types','云型系统'),
        'NOCTILUCENT_CLOUDS':('Noctilucent clouds','夜光云'),
        'NLC_WAVES':('NLC wave trains','夜光云波纹'),
        'CLOUD_IRIDESCENCE':('Cloud iridescence','云彩虹彩'),
        'NACREOUS_CLOUDS':('Nacreous clouds','珠母云'),
        'WEATHER_EFFECTS':('Extended weather','扩展天气'),
        'MOONBOW':('Moonbow','月虹'),
        'FOGBOW':('Fog bow','白虹'),
        'SURFACE_SEASONS':('Surface seasons','地表季节响应'),
        'VOLUMETRIC_QUALITY':('Volumetric light','体积光'),
        'WEATHER_QUALITY':('Weather quality','天气质量'),
        'TERRAIN_FOG_QUALITY':('Terrain fog quality','地形雾质量'),
        'RAIN_INTENSITY':('Rain intensity','雨线强度'),
        'RIPPLE_STRENGTH':('Rain ripple strength','雨滴涟漪强度'),
        'GODRAY_STRENGTH':('God ray strength','丁达尔光强度'),
        'BLOOM_QUALITY':('Bloom','泛光'), 'EXPOSURE':('Exposure','曝光'),
        'BLOOM_STRENGTH':('Bloom strength','泛光强度'),
        'AUTO_EXPOSURE':('Eye adaptation','自动曝光'),
        'SATURATION':('Saturation','饱和度'), 'CONTRAST':('Contrast','对比度'),
        'FOG_DENSITY':('Fog density','雾浓度'), 'DAWN_HAZE':('Dawn/dusk haze','晨昏雾霾'),
        'TWILIGHT_OPTICS':('Twilight optics','晨昏光学现象'),
        'ICE_HALOS':('Ice crystal halos','冰晶晕'),
        'ZODIACAL_BAND':('Zodiacal band / gegenschein','黄道带 / 对日照'),
        'AURORA_FOLDS':('Aurora curtain folds','极光帘幕褶皱'),
        'GREEN_FLASH':('Green flash','绿闪'),
        'ATMOSPHERIC_REFRACTION':('Atmospheric refraction','大气折射'),
        'ICE_HALO_COMPANIONS':('46° halo & arc','46° 晕与环地平弧'),
        'BISHOPS_RING':("Bishop's ring",'毕晓普环'),
        'LUNAR_CORONA':('Lunar corona','月华'),
        'STAR_SCINTILLATION':('Star twinkle','星光闪烁'),
        'STAR_COLOR':('Star colour','恒星颜色'),
        'AIRGLOW_RIPPLES':('Airglow ripples','气辉波纹'),
        'ANTISOLAR_RAYS':('Anti-solar rays','反日点光辐条'),
        'DOF_QUALITY':('Depth of field','景深'),
        'MOTION_BLUR':('Motion blur','动态模糊'), 'AA_QUALITY':('FXAA fallback','FXAA 后备抗锯齿'),
        'TONEMAP_MODE':('Tone mapping','色调映射'),
        'PBR_MODE':('LabPBR materials','LabPBR 材质'), 'WIND_STRENGTH':('Vegetation wind','植被风力'),
        'WET_SURFACES':('Wet surfaces','潮湿表面'), 'SUN_INTENSITY':('Sun intensity','阳光强度'),
        'NIGHT_BRIGHTNESS':('Night brightness','夜间亮度'),
        'END_PLANETS':('End planetary sky','末地行星天空'),
        'END_ORBIT_SPEED':('Orbital speed','行星公转速度'),
        'SEASON_MODE':('Season','季节'),
        'SEASON_STRENGTH':('Season strength','季节强度'),
    }
    en_screens=['Lighting','Temporal','Shadows','Ambient Occlusion','Atmosphere','Clouds','Weather','End Sky','Water','Reflections','Materials','Post Processing','Performance','Cosmic Sky','Seasons']
    zh_screens=['光照','时域渲染','阴影','环境光遮蔽','大气','云层','天气','末地星空','水体','反射','材质','后期处理','性能','宇宙天空','四季']
    for lang,index in [('en_us',0),('zh_cn',1)]:
        lines=[f'option.{key}={values[index]}' for key,values in labels.items()]
        lines += [f'value.CINEMATIC_MATERIALS.0={"Off" if index==0 else "关闭"}',
                  f'value.CINEMATIC_MATERIALS.1={"On" if index==0 else "开启"}']
        for v,label in enumerate(['Off','Screen-space','Planar mirror','Planar mirror (cinematic)'] if index==0 else ['关闭','屏幕空间','平面镜','平面镜（电影）']):
            lines.append(f'value.MIRROR_REFLECTIONS.{v}={label}')
        for i,key in enumerate(SCREENS):
            lines.append(f'screen.{key}={en_screens[i] if index==0 else zh_screens[i]}')
        quality=['Off','Low','Medium','High','Ultra'] if index==0 else ['关闭','低','中','高','极高']
        for option in ['CLOUD_QUALITY','WEATHER_QUALITY','SSR_QUALITY','AO_QUALITY','VOLUMETRIC_QUALITY','BLOOM_QUALITY','DOF_QUALITY','MOTION_BLUR']:
            for v in range(5): lines.append(f'value.{option}.{v}={quality[v]}')
        for v in range(4): lines.append(f'value.TERRAIN_FOG_QUALITY.{v}={quality[v]}')
        for v in range(4): lines.append(f'value.COLORED_LIGHT_QUALITY.{v}={quality[v]}')
        for v in range(4): lines.append(f'value.COSMIC_SKY_QUALITY.{v}={quality[v]}')
        for v in range(1,5): lines.append(f'value.SHADOW_QUALITY.{v}={quality[v]}')
        lines.append(f'value.SHADOW_QUALITY.5={"Cinematic" if index==0 else "电影级"}')
        for option in ['AUTO_EXPOSURE','WET_SURFACES','END_PLANETS']:
            lines += [f'value.{option}.0={quality[0]}',f'value.{option}.1={"On" if index==0 else "开启"}']
        for v,label in enumerate(['Off','Auto (declared LabPBR)','Force LabPBR'] if index==0 else ['关闭','自动识别 LabPBR','强制 LabPBR']):
            lines.append(f'value.PBR_MODE.{v}={label}')
        season_mode=['Auto','Spring','Summer','Autumn','Winter'] if index==0 else ['自动','春','夏','秋','冬']
        for v,label in enumerate(season_mode):
            lines.append(f'value.SEASON_MODE.{v}={label}')
        for v,label in enumerate(['Off','Normal','Frequent'] if index==0 else ['关闭','正常','频繁']):
            lines.append(f'value.CELESTIAL_EVENTS.{v}={label}')
        lines += [f'value.BIOME_BLEND.0={quality[0]}',f'value.BIOME_BLEND.1={"On" if index==0 else "开启"}']
        for option in ['CLOUD_TYPES','CLOUD_IRIDESCENCE','NOCTILUCENT_CLOUDS','NLC_WAVES','NACREOUS_CLOUDS','ICE_HALOS','ICE_HALO_COMPANIONS','BISHOPS_RING','LUNAR_CORONA','STAR_COLOR','AIRGLOW_RIPPLES','ZODIACAL_BAND','GREEN_FLASH','ATMOSPHERIC_REFRACTION','ANTISOLAR_RAYS','WEATHER_EFFECTS','MOONBOW','FOGBOW','SURFACE_SEASONS','AURORA_FOLDS']:
            lines += [f'value.{option}.0={quality[0]}',f'value.{option}.1={"On" if index==0 else "开启"}']
        lines += ['value.PARTICLE_LAYER.0='+quality[0], 'value.PARTICLE_LAYER.1='+quality[1], 'value.PARTICLE_LAYER.2='+quality[3]]
        lines += ['value.AA_QUALITY.0='+quality[0], 'value.AA_QUALITY.1=FXAA']
        lines += ['value.WATER_REFLECTIONS.0='+('Sky only' if index==0 else '仅天空反射'),
                  'value.WATER_REFLECTIONS.1='+('Sky + screen space' if index==0 else '天空 + 屏幕空间')]
        for v,label in enumerate(['Off','Low','Medium','High'] if index==0 else ['关闭','低','中','高']):
            lines.append(f'value.TAA_QUALITY.{v}={label}')
        for v,label in enumerate(['Legacy Filmic','ACES-like','Natural Filmic','Cinematic HDR'] if index==0 else ['传统 Filmic','类 ACES','自然电影曲线','电影 HDR']):
            lines.append(f'value.TONEMAP_MODE.{v}={label}')
        lines += ['value.INDIRECT_QUALITY.0='+quality[0], 'value.INDIRECT_QUALITY.1='+quality[1], 'value.INDIRECT_QUALITY.2='+quality[3]]
        lines += [f'profile.{p}='+('Mirror close-up' if index==0 else '镜面特写')
                  if p=='MIRROR' else f'profile.{p}={p.title()}' for p in PROFILES]
        tips = {
            'CINEMATIC_MATERIALS':('Polished diamond mirrors and physical metal block defaults. Keeps the original pixel textures; LabPBR maps take priority.','钻石镜面与金属方块材质，保留原版像素贴图；LabPBR 材质包优先。'),
            'MIRROR_REFLECTIONS':('Modes 2 and 3 capture the reflected camera for coplanar diamond faces. Keep the crosshair/outline on a diamond block to select the plane. Captured geometry is bounded by shadow submission.','模式 2/3 为同平面的钻石块绘制连续镜像相机。准星指向钻石块以选择平面，保持选框开启；捕获范围受阴影提交限制。'),
            'SUN_INTENSITY':('Scales direct sunlight and the compact solar glow. Default 1 gives bright clear-day light; use 0.75 for a softer look.','缩放直射阳光与太阳周围的局部柔光。默认 1 为明媚晴天，0.75 为柔和观感。'),
            'SKYLIGHT_STRENGTH':('Scales directional sky fill and ground bounce. Closed caves keep their dark floor.','缩放随天空方向变化的补光与地面反弹光，封闭洞穴仍保留暗部。'),
            'SHADOW_SOFTNESS':('Scales contact-hardening penumbra in world units without adding filter samples.','以世界单位缩放接触硬化半影，不增加阴影采样次数。'),
            'WATER_CLARITY':('Higher values reduce water absorption above and below the surface. 1 is the balanced default.','数值越高，水面与水下的吸收越弱，默认 1 平衡浅水通透与深水颜色。'),
            'COSMIC_SKY_STRENGTH':('Scales the Overworld galaxy and aurora, independently of stars and End planets. Default 0.25 keeps a subtle night sky.','控制主世界银河与极光，独立于星星和末地行星。默认 0.25 为克制夜空，1 恢复完整强度。'),
            'BLOOM_STRENGTH':('Scales soft-knee HDR bloom independently of its quality. 0 disables the contribution.','独立于质量缩放柔和阈值 HDR 泛光，0 关闭泛光贡献。'),
            'END_PLANETS':('One ringed giant, a faceted rift core with shard belts and a fixed starfield. End only.','仅末地：一颗带环巨行星、带碎片的裂隙核心与固定星空。'),
            'END_ORBIT_SPEED':('0 freezes the planets; 0.5 / 1 / 2 changes orbital and axial speed.','0 为静止；0.5 / 1 / 2 倍速度同时控制公转与自转。'),
            'PBR_MODE':('Auto reads packs declaring LabPBR. Use Force only with an undeclared LabPBR pack.','自动读取声明 LabPBR 的资源包；仅对未声明格式的 LabPBR 包使用强制模式。'),
            'DOF_QUALITY':('For screenshots. Off by default.','推荐仅用于截图，默认关闭。'),
            'MOTION_BLUR':('Camera motion only. Excludes hand pixels. Off by default.','仅相机运动模糊，排除手持物区域，默认关闭。'),
            'AUTO_EXPOSURE':('Off by default for stable brightness. Fixed exposure defaults to 1.25 for a brighter warm look.','默认关闭以保持稳定亮度；固定曝光默认 1.25，画面更明亮温暖。'),
            'EXPOSURE':('HDR exposure before tone mapping. Default 1.25 opens midtones while the filmic shoulder protects highlights.','色调映射前的 HDR 曝光，默认 1.25 提亮中间调，电影曲线保留高光层次。'),
            'SATURATION':('Default 1.1 gives vivid foliage, wood and sky while keeping their colors distinct.','默认 1.1，让植被、木材与天空更鲜明，同时保留各自颜色。'),
            'SUN_ANGULAR_RADIUS':('Radius in degrees. Default 2 matches Photon 1.3; controls the solar disk and PCSS penumbra together.','单位为度，默认 2 参考 Photon 1.3；同时控制太阳盘大小与 PCSS 半影宽度。'),
            'CLOUD_SHADOW_STRENGTH':('Extinction under dense clouds. Default 0.8 follows Photon 1.3; sky fill remains in cloud shade.','浓云下直射光的遮挡强度，默认 0.8 参考 Photon 1.3；云下仍有天空补光。'),
            'SSR_QUALITY':('Off-screen rays fall back to sky or dim indoor environment.','屏幕外反射回退为天空或室内环境近似。'),
            'WATER_REFLECTIONS':('Sky reflection keeps water cheap; screen space adds traced hits on top for Ultra and Cinematic.','天空反射最省性能；屏幕空间会在其基础上叠加命中反射，供极高与电影级使用。'),
            'shadowMapResolution':('8192 consumes substantially more GPU memory.','8192 档会显著增加显存占用。'),
            'TAA_QUALITY':('Reprojects HDR history with depth rejection and neighborhood clamping; FXAA remains optional.','重投影 HDR 历史，并使用深度拒绝和邻域裁剪；FXAA 仍可选。'),
            'SHADOW_QUALITY':('Medium and above use contact-hardening PCSS; Low uses a four-tap PCF fallback.','中档及以上使用接触硬化 PCSS；低档使用四采样 PCF 后备。'),
            'AO_QUALITY':('Directional horizon AO uses a world-space radius and edge-aware samples.','方向性地平线 AO 使用世界空间半径与边缘感知采样。'),
            'TONEMAP_MODE':('Natural Filmic preserves black levels, hue and soft highlights; ACES-like and the legacy curve remain available.','默认自然电影曲线保留黑位、色相与柔和高光；也可选择类 ACES 与传统曲线。'),
            'WEATHER_QUALITY':('Controls procedural rain layers, surface splashes and water ripples. Off restores the lightweight fallback.','控制程序化雨线层次、地表飞溅和水面涟漪；关闭时使用轻量后备效果。'),
            'TERRAIN_FOG_QUALITY':('Adds height, valley and distance fog with terrain depth occlusion.','加入高度雾、山谷雾与远景霾，并由地形深度遮挡。'),
            'DAWN_HAZE':('Scales the sunrise/sunset haze band and its volume light. 0 keeps a crisp clear sky, 2 restores a heavy morning fog bank.','缩放日出日落的霾带与对应体积光。0 为通透晴天，2 恢复浓厚晨雾。'),
            'TWILIGHT_OPTICS':('Scales the anti-solar Earth shadow and Belt of Venus, the zodiacal-light cone and night airglow. Clear weather only; clouds suppress all three.','缩放反日点地影与金星带、黄道光锥与夜间气辉；仅在晴朗天气出现，云层会压制这三项现象。'),
            'ICE_HALOS':('A 22-degree cirrus-crystal ring around the sun or moon, with sun dogs, an upper tangent arc and a low-sun pillar. Clear weather only.','日/月周围的 22 度卷云冰晶晕，并含幻日、上切弧与低角度日柱；仅晴天可见。'),
            'ZODIACAL_BAND':('The zodiacal cloud after twilight: a faint ecliptic band with the brighter anti-solar gegenschein. Clear weather only.','暮光结束后的黄道尘埃带：沿黄道的淡光带与反日点更亮的对日照；仅晴天可见。'),
            'GREEN_FLASH':('A brief green rim on the top limb of the sun during the last degree before sunset or after sunrise. Clear weather only.','日落最后一度或日出最初一度，太阳上缘短暂出现的绿色边缘；仅晴天可见。'),
            'ATMOSPHERIC_REFRACTION':('Lifts and vertically flattens the sun and moon in the last few degrees above the horizon, because the lower limb is refracted more than the upper one. Turn off for the previous round disks.','太阳与月亮贴近地平线时整体上抬、竖直方向被压扁，因为下缘比上缘折射得更多；关闭后恢复原先的正圆日面与月面。'),
            'ICE_HALO_COMPANIONS':('A faint broad 46-degree ice-crystal ring around the sun, and the bright horizontal circumhorizontal arc about 46 degrees below it when the sun climbs above roughly 58 degrees. Clear weather only.','太阳周围一圈宽而淡的 46° 冰晶晕；太阳升高到约 58° 以上时，其下方约 46° 处出现明亮的水平环地平弧。仅晴天可见。'),
            'ANTISOLAR_RAYS':('Faint cloud-shadow spokes converging on the anti-solar point while the sun is low. They only appear in the half of the sky opposite the sun.','太阳低垂时，云影形成的光辐条汇聚于反日点；只出现在背向太阳的半边天空。'),
            'LUNAR_CORONA':('A compact set of pastel diffraction rings around a bright moon in thin cloud. The rings lean blue-white near the disk and warm outside; clear or lightly cloudy nights only.','薄云中的明月周围会出现一组紧凑的柔和衍射环：靠近月面偏蓝白，外圈偏暖。仅在晴朗或少云的夜晚可见。'),
            'BISHOPS_RING':('A broad, faint dust aureole around the sun with a warm brown-pink inner edge and a pale blue outer skirt. Daylight, clear or lightly hazy skies only.','太阳周围宽阔而极淡的尘埃光环，内缘偏暖棕粉，外缘渐冷蓝白。仅在白昼、晴朗或轻霾天空可见。'),
            'STAR_SCINTILLATION':('Fast, irregular twinkling of stars caused by atmospheric turbulence. It is strongest near the horizon, where the line of sight crosses the most air; set to 0 to hold every star steady.','大气湍流造成的星光快速不规则闪烁；视线穿过更多低层大气的近地平方向最明显。设为 0 可让所有星星保持稳定。'),
            'STAR_COLOR':('Gives each star a stable surface-temperature tint from warm orange to cool blue-white, with an independent brightness spread. Turn off for the previous uniform white field.','为每颗星分配稳定的表面温度色，从暖橙到冷蓝白，并叠加独立的亮度差异；关闭后恢复原先统一的白色星点。'),
            'AIRGLOW_RIPPLES':('Adds faint horizontal gravity-wave bands to the night airglow layer, slowly bending across the sky. Turn off for the previous smooth glow.','在夜间气辉层中加入淡淡的水平重力波条纹，并让条纹沿天空缓慢弯曲；关闭后恢复原有的平滑光晕。'),
            'RAIN_INTENSITY':('Scales procedural rain visibility without changing Minecraft weather state.','缩放程序化雨线可见度，不改变 Minecraft 天气状态。'),
            'RIPPLE_STRENGTH':('Scales expanding rain rings on water and small impacts on exposed surfaces.','缩放水面扩散雨纹与暴露表面的细小落雨冲击。'),
            'GODRAY_STRENGTH':('Scales shadow-mapped dawn and dusk shafts; midday is reduced automatically.','缩放带阴影遮挡的晨昏光柱；正午会自动减弱。'),
            'COLORED_LIGHT_QUALITY':('Screen-space colored light from emissive blocks. Voxel flood-fill is reserved for a later Iris compute pass.','来自发光方块的屏幕空间彩色光源；体素 flood-fill 留待后续 Iris 计算着色器版本。'),
            'COSMIC_SKY_QUALITY':('Galaxy band, nebulas, aurora and shooting stars in the Overworld night sky.','主世界夜空中的银河带、星云、极光与流星。'),
            'SEASON_MODE':('Auto follows the calendar year; manual modes force a season for screenshots or themed worlds.','自动跟随日历年份；手动模式可固定季节，便于截图或主题世界。'),
            'SEASON_STRENGTH':('Blends seasonal sky, light, fog, cloud and foliage changes toward the vanilla look at zero.','控制季节对天空、光照、雾、云量和植被颜色的影响强度；为 0 时接近原版观感。'),
            'CELESTIAL_EVENTS':('Calendar-driven meteor showers, comets, aurora storms, a solar eclipse and a rare supernova. Frequent compresses the schedule.','按日历出现流星雨、彗星、极光风暴、日食与稀有超新星；频繁模式会压缩周期。'),
            'BIOME_BLEND':('Lets temperature and rainfall shift fog, haze and ambient colour: dry desert haze, humid jungle/swamp fog, cold blue tundra light.','让温度与降雨改变雾、霾与环境色：沙漠热霾、丛林/沼泽湿雾、寒冷苔原偏蓝。'),
            'PARTICLE_LAYER':('Procedural airborne particles: pollen and dust by day, fireflies at night, storm snow and hail, Nether embers and End motes.','程序化空气粒子：白天花粉/尘埃、夜晚萤火、暴风雪与冰雹、下界余烬、末地尘埃。'),
            'CLOUD_TYPES':('Chooses cumulus, stratus, cirrus and storm anvil shapes from weather and season instead of one cloud field.','按天气与季节在积云、层云、卷云和雷暴砧状云之间切换，而不是单一云场。'),
            'NOCTILUCENT_CLOUDS':('Thin blue-white high cloud bands after sunset, strongest in summer. Analytic and drawn in the sky pass; clear weather only.','日落后出现的蓝白色高空云带，夏季最强；解析计算并绘制在天空阶段，仅晴天可见。'),
            'NLC_WAVES':('Adds two crossing gravity-wave trains to the noctilucent sheet, with bent crests that drift slowly. Turn off for a smoother cloud veil.','在夜光云层中加入两组交叉的重力波列，波峰弯曲并缓慢漂移；关闭后恢复较平滑的云幕。'),
            'CLOUD_IRIDESCENCE':('Pastel diffraction fringes in thin high cloud near the sun. Fades within roughly 5-30 degrees and disappears under thick cloud.','太阳附近薄高云中的柔和衍射彩边，约在 5-30 度范围内出现，厚云下淡出。'),
            'NACREOUS_CLOUDS':('Pastel iridescent lenticular sheets in the winter twilight stratosphere, around 2-13 degrees of solar depression. Analytic and clear-weather only.','冬季暮光高层大气中的珠母云：柔和虹彩的透镜状云片，出现在太阳低于地平线约 2-13° 时；解析计算，仅晴天可见。'),
            'WEATHER_EFFECTS':('Adds desert sandstorms, cold-biome blizzards and low fog banks on top of the shared weather state.','在共享天气状态上增加沙漠沙尘暴、寒冷地区暴雪和低空雾团。'),
            'MOONBOW':('A faint silver anti-lunar arc during rain, scaled by the illuminated moon fraction. Requires WEATHER_QUALITY above zero.','雨夜月亮较亮时，反月点方向出现淡淡的银白色虹弧，强度随月相受照比例变化；需要天气质量高于 0。'),
            'FOGBOW':('A broad, almost white 42-degree bow in fog after rain has stopped but the air is still wet and cloudy. Small fog droplets smear the spectrum, leaving only a faint cool inner rim and warm outer rim.','雨停后空气仍潮湿、阴云未散时，雾中出现的宽而近乎白色的 42° 虹弧；细小雾滴把光谱抹开，只留下很淡的冷色内缘与暖色外缘。'),
            'SURFACE_SEASONS':('Winter frost/snow on top faces, patchier autumn leaves, rain puddles and summer heat shimmer.','冬季顶面霜雪、更斑驳的秋叶、雨后水洼与夏季热浪扭曲。'),
        }
        lines += [f'option.{k}.comment={v[index]}' for k,v in tips.items()]
        write(SHADERS/'lang'/f'{lang}.lang','\n'.join(lines)+'\n')

def package():
    from validate import static_checks
    static_checks()
    digest=shader_digest()
    compile_report=json.loads((ROOT/'validation/compile-report.json').read_text(encoding='utf-8'))
    render_report=json.loads((ROOT/'validation/render-report.json').read_text(encoding='utf-8'))
    directive_report=json.loads((ROOT/'validation/iris-directive-report.json').read_text(encoding='utf-8'))
    assert compile_report.get('driver_compile')=='passed','Run full GPU compile validation first'
    assert compile_report.get('full_matrix') is True,'Quick validation is insufficient for release'
    assert directive_report.get('status')=='passed','Run the Iris directive parser check first'
    for report in [compile_report,render_report,directive_report]:
        assert report.get('shader_sha256')==digest,'Validation is stale; rerun after source changes'
    output=ROOT/f'Galaxy Shader-{VERSION}.zip'
    files=sorted(p for p in PACK.rglob('*') if p.is_file())
    with zipfile.ZipFile(output,'w',zipfile.ZIP_DEFLATED,compresslevel=9) as z:
        for path in files:
            info=zipfile.ZipInfo(path.relative_to(PACK).as_posix(), (2026,9,6,0,0,0))
            info.compress_type=zipfile.ZIP_DEFLATED
            info.external_attr=0o644<<16
            z.writestr(info,path.read_bytes())
    with zipfile.ZipFile(output) as z:
        assert 'shaders/shaders.properties' in z.namelist()
        assert z.testzip() is None
        assert not any(name.startswith('Galaxy Shader/') for name in z.namelist())
        for path in files: assert z.read(path.relative_to(PACK).as_posix())==path.read_bytes()
    sha=hashlib.sha256(output.read_bytes()).hexdigest()
    write(ROOT/(output.name+'.sha256'),f'{sha}  {output.name}\n')
    write(ROOT/'validation/release-manifest.json',json.dumps({'archive_sha256':sha,'shader_sha256':digest,
          'files':len(files),'zip_root':'shaders/','archive_verified':True,'game_acceptance':'pending'},indent=2)+'\n')
    print(json.dumps({'zip':str(output),'files':len(files),'bytes':output.stat().st_size,'sha256':sha}))

if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument('--package',action='store_true')
    args=parser.parse_args()
    generate()
    if args.package: package()
