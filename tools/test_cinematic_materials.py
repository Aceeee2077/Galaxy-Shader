"""GPU checks for vanilla-pixel cinematic materials and LabPBR precedence."""
import unittest
import numpy as np
from build import SHADERS
from validate import expand
from render_smoke import Renderer, U


VERTEX = '#version 330 compatibility\nvoid main(){gl_Position=gl_Vertex;}'
DOMAIN = '''
uniform float testId;
uniform int outputMode, decodeMap;
void main() {
    // Two original pixel colors; material selection must preserve both.
    vec3 albedo = mod(floor(gl_FragCoord.x),2.0) < 0.5 ?
                  vec3(0.12,0.55,0.42) : vec3(0.30,0.88,0.72);
    Material m=defaultMaterial(albedo,vec3(0.0,1.0,0.0));
    applyCinematicMaterial(m,testId);
    if(decodeMap==1) decodeLabPBR(m,vec4(0.5,0.5,0.75,1.0),
                                 vec4(0.3,0.06,0.0,1.0),mat3(1.0));
    if(outputMode==0) gl_FragColor=vec4(m.albedo,1.0);
    else if(outputMode==1) gl_FragColor=vec4(m.roughness,m.metal,m.emission,m.ao);
    else gl_FragColor=vec4(m.f0,1.0);
}'''


class CinematicMaterials(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.r=Renderer(8,8)
        common=expand(SHADERS/'lib/common.glsl')
        material=expand(SHADERS/'lib/materials.glsl')
        cls.programs={}
        for enabled in [0,1]:
            # Override after settings to exercise either branch regardless of
            # the user's configured/default quality profile.
            source=('#version 330 compatibility\n#define DIMENSION 0\n'+common+
                    f'\n#undef CINEMATIC_MATERIALS\n#define CINEMATIC_MATERIALS {enabled}\n'+
                    material+DOMAIN)
            cls.programs[enabled]=cls.r.gl.compile(VERTEX,source)

    @classmethod
    def tearDownClass(cls):
        for p in cls.programs.values():cls.r.gl.delete_program(p)
        cls.r.close()

    def image(self,material,mode=1,enabled=1,decode=0):
        r=self.r; p=self.programs[enabled]
        r.bind_fbo([r.final]); r.call('glUseProgram',None,[U],p)
        for name,value in [('testId',float(material)),('outputMode',mode),('decodeMap',decode)]:
            r.uniform(p,name,value)
        r.full_screen(); r.check('cinematic materials')
        data=r.read(8,8)
        self.assertTrue(np.isfinite(data).all())
        return data

    def test_diamond_is_polished_and_not_emissive(self):
        response=self.image(10200)[0,0]
        np.testing.assert_allclose(response,[0.025,0.0,0.0,1.0],atol=0.001)
        f0=self.image(10200,mode=2)[0,0,:3]
        self.assertGreater(float(f0.min()),0.70)
        self.assertLess(float(f0.max()),0.85)
        self.assertGreaterEqual(float(f0[2]),float(f0[0]))

    def test_original_pixel_albedo_is_preserved(self):
        original=self.image(0,mode=0)
        for material in range(10200,10205):
            np.testing.assert_array_equal(self.image(material,mode=0),original)
        self.assertGreater(float(original[:,:,1].max()-original[:,:,1].min()),0.25)

    def test_metals_have_distinct_bounded_surface_response(self):
        for material,roughness in [(10201,0.18),(10202,0.12),(10203,0.22),(10204,0.32)]:
            response=self.image(material)[0,0]
            np.testing.assert_allclose(response,[roughness,1.0,0.0,1.0],atol=0.001)
            f0=self.image(material,mode=2)[0,0,:3]
            self.assertTrue(np.all((f0>0)&(f0<=1)))
        gold=self.image(10202,mode=2)[0,0,:3]
        self.assertGreater(float(gold[0]),float(gold[2])*2)

    def test_ores_and_unmapped_blocks_keep_defaults(self):
        default=self.image(0)
        for material in [10112,10114,10115,10116,10101,10002]:
            np.testing.assert_array_equal(self.image(material),default)

    def test_disabled_option_has_no_surface_effect(self):
        default=self.image(0,enabled=0)
        for material in range(10200,10205):
            np.testing.assert_array_equal(self.image(material,enabled=0),default)

    def test_labpbr_maps_override_hardcoded_defaults(self):
        for material in range(10200,10205):
            response=self.image(material,decode=1)[0,0]
            np.testing.assert_allclose(response,[0.49,0.0,0.0,0.75],atol=0.001)
            np.testing.assert_allclose(self.image(material,mode=2,decode=1)[0,0,:3],0.06,atol=0.001)

    def test_diamond_block_and_ore_have_separate_categories(self):
        properties=(SHADERS/'block.properties').read_text(encoding='utf-8')
        mappings={line.split('=',1)[0]:line.split('=',1)[1].split()
                  for line in properties.splitlines() if line.startswith('block.')}
        self.assertEqual(mappings['block.10200'],['minecraft:diamond_block'])
        self.assertIn('minecraft:diamond_ore',mappings['block.10112'])
        all_blocks=[block for blocks in mappings.values() for block in blocks]
        self.assertEqual(len(all_blocks),len(set(all_blocks)))


if __name__=='__main__':unittest.main()
