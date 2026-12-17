"""GPU checks for normal-footprint filtering on water and LabPBR highlights."""
import unittest
import numpy as np
from build import SHADERS
from validate import expand
from render_smoke import Renderer, U

VERTEX='#version 330 compatibility\nvoid main(){gl_Position=gl_Vertex;}'
DOMAIN='''
uniform float amplitude, testRoughness, phase;
void main() {
    vec3 n=normalize(vec3(sin(gl_FragCoord.x*1.7+phase)*amplitude,0.0,1.0));
    Material m=defaultMaterial(vec3(0.5),n);
    m.roughness=testRoughness;
    float filtered=specularFilteredRoughness(n,m.roughness);
    float before=specularBRDF(m,vec3(0,0,1),vec3(0,0,1)).r;
    m.roughness=filtered;
    float after=specularBRDF(m,vec3(0,0,1),vec3(0,0,1)).r;
    gl_FragColor=vec4(filtered,before,after,1.0);
}'''


class SpecularFilter(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.r=Renderer(128,16)
        source=expand(SHADERS/'lib/common.glsl')+expand(SHADERS/'lib/pbr.glsl')
        cls.programs={q:cls.r.gl.compile(VERTEX,'#version 330 compatibility\n#define DIMENSION 0\n'+
            source.replace('#define TAA_QUALITY 3',f'#define TAA_QUALITY {q}')+DOMAIN) for q in [1,3]}

    @classmethod
    def tearDownClass(cls):
        for p in cls.programs.values(): cls.r.gl.delete_program(p)
        cls.r.close()

    def image(self,amplitude=0.16,roughness=0.045,quality=3,phase=0.0):
        r=self.r; p=self.programs[quality]
        r.bind_fbo([r.final]); r.call('glUseProgram',None,[U],p)
        for key,value in [('amplitude',amplitude),('testRoughness',roughness),('phase',phase)]:
            r.uniform(p,key,float(value))
        r.full_screen(); r.check('specular footprint')
        data=r.read(128,16)
        self.assertTrue(np.isfinite(data).all())
        return data

    def test_flat_normal_preserves_material(self):
        data=self.image(amplitude=0.0)
        np.testing.assert_allclose(data[:,:,0],0.045,atol=1e-4)
        np.testing.assert_allclose(data[:,:,1],data[:,:,2],atol=1e-4)

    def test_subpixel_normal_broadens_highlight(self):
        data=self.image()
        self.assertGreater(float(data[:,:,0].mean()),0.08)
        self.assertLess(float(data[:,:,2].max()),float(data[:,:,1].max())*0.9)

    def test_low_profile_unchanged(self):
        data=self.image(quality=1)
        np.testing.assert_allclose(data[:,:,0],0.045,atol=1e-4)
        np.testing.assert_array_equal(data[:,:,1],data[:,:,2])

    def test_filter_stays_bounded(self):
        for roughness in [0.02,0.4,0.95]:
            data=self.image(amplitude=2.0,roughness=roughness)
            self.assertGreaterEqual(float(data[:,:,0].min()),roughness-0.001)
            self.assertLessEqual(float(data[:,:,0].max()),1.0)

    def test_deterministic(self):
        np.testing.assert_array_equal(self.image(),self.image())


if __name__=='__main__': unittest.main()
