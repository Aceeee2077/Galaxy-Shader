"""GPU scene-texture tests for bounded, visibility-tested diffuse bounce."""
import unittest
import numpy as np
from build import SHADERS
from validate import expand
from render_smoke import Renderer, U


SIZE=128
VERTEX='#version 330 compatibility\nvoid main(){gl_Position=gl_Vertex;}'


class CinematicDiffuseGI(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.r=Renderer(SIZE,SIZE)
        cls.programs={}
        for quality in [0,1,2]:
            source=expand(SHADERS/'lib/common.glsl')+expand(SHADERS/'lib/ssao.glsl')
            source=source.replace('#define INDIRECT_QUALITY 1',f'#define INDIRECT_QUALITY {quality}')
            source=source.replace('#define AO_QUALITY 2','#define AO_QUALITY 0')
            fragment=('#version 330 compatibility\n#define DIMENSION 0\n'
                      'uniform sampler2D depthtex1;\n'+source+'''
uniform vec3 testNormal;
void main(){gl_FragColor=screenIndirect(vec2(0.5),vec3(0.0,0.0,-4.0),testNormal);}
''')
            cls.programs[quality]=cls.r.gl.compile(VERTEX,fragment)

    @classmethod
    def tearDownClass(cls):
        for p in cls.programs.values():cls.r.gl.delete_program(p)
        cls.r.close()

    def sample(self,quality=2,color=(1.0,0.12,0.03),wall=False,source_z=-3.5,
               source_normal=(0.0,0.0,-1.0),receiver_normal=(0.0,0.0,1.0),
               source_f0=0.04,receiver_f0=0.04,valid=True,hand=False):
        r=self.r; p=self.programs[quality]
        radiance=np.zeros((SIZE,SIZE,4),np.float32)
        normals=np.full((SIZE,SIZE,4),[0.5,0.5,1.0,0.8],np.float32)
        materials=np.full((SIZE,SIZE,4),[0.5,0.5,0.5,0.04],np.float32)
        meta=np.zeros((SIZE,SIZE,4),np.float32)
        def depth(z):
            clip=r.projection@np.array([0.0,0.0,z,1.0],np.float32)
            return clip[2]/clip[3]*0.5+0.5
        depths=np.full((SIZE,SIZE),depth(-3.0 if wall else -5.0),np.float32)
        radius_uv=min(float(r.projection[0,0])*2.5/4.0*0.5,0.18)
        for i in range(12):
            angle=i*2.39996323
            radius=np.sqrt((i+0.5)/12)*radius_uv
            x=int((0.5+np.cos(angle)*radius)*SIZE)
            y=int((0.5+np.sin(angle)*radius)*SIZE)
            patch=np.s_[max(y-1,0):y+2,max(x-1,0):x+2]
            radiance[patch]=[*color,1.0]
            normals[patch]=[*(np.array(source_normal)*0.5+0.5),0.8]
            materials[patch]=[0.5,0.5,0.5,source_f0]
            meta[patch]=[1.0,0.0,float(hand),float(valid)]
            depths[patch]=depth(source_z)
        materials[SIZE//2-1:SIZE//2+1,SIZE//2-1:SIZE//2+1,3]=receiver_f0
        r.bind_fbo([r.final]); r.call('glUseProgram',None,[U],p)
        for name,value in [('gbufferProjection',r.projection),
                           ('gbufferProjectionInverse',np.linalg.inv(r.projection)),
                           ('gbufferModelView',np.eye(4,dtype=np.float32)),
                           ('near',0.05),('testNormal',receiver_normal)]:
            r.uniform(p,name,value)
        inputs=[(name,r.texture(SIZE,SIZE,data,depth=name=='depthtex1'))
                for name,data in [('colortex0',radiance),('colortex1',normals),
                                  ('colortex2',materials),('colortex3',meta),('depthtex1',depths)]]
        for unit,(name,tex) in enumerate(inputs):
            r.call('glActiveTexture',None,[U],0x84C0+unit)
            r.call('glBindTexture',None,[U,U],0x0DE1,tex)
            r.uniform(p,name,unit)
        r.full_screen(); r.check('cinematic diffuse GI')
        result=r.read(SIZE,SIZE)[0,0]
        self.assertTrue(np.isfinite(result).all())
        self.assertTrue((result>=0.0).all())
        self.assertEqual(float(result[3]),1.0)
        return result[:3]

    def test_colored_nearby_surface_bounces_light(self):
        rgb=self.sample()
        self.assertGreater(float(rgb[0]),0.01)
        self.assertGreater(float(rgb[0]),float(rgb[1])*7.0)
        self.assertGreater(float(rgb[1]),float(rgb[2])*3.0)

    def test_intervening_foreground_blocks_exchange(self):
        clear=self.sample()
        blocked=self.sample(wall=True)
        self.assertGreater(float(clear.sum()),0.01)
        self.assertLess(float(blocked.sum()),float(clear.sum())*0.1)

    def test_source_and_receiver_backfaces_do_not_exchange(self):
        np.testing.assert_array_equal(self.sample(source_normal=(0,0,1)),[0,0,0])
        np.testing.assert_array_equal(self.sample(receiver_normal=(0,0,-1)),[0,0,0])

    def test_unrelated_depth_is_rejected(self):
        np.testing.assert_array_equal(self.sample(source_z=-10.0),[0,0,0])

    def test_black_and_disabled_gi_are_exact_zero(self):
        np.testing.assert_array_equal(self.sample(color=(0,0,0)),[0,0,0])
        np.testing.assert_array_equal(self.sample(quality=0),[0,0,0])

    def test_metals_and_perfect_mirrors_have_no_diffuse_bounce(self):
        for args in [dict(source_f0=-1.0),dict(receiver_f0=-1.0),
                     dict(source_f0=1.0),dict(receiver_f0=1.0)]:
            np.testing.assert_array_equal(self.sample(**args),[0,0,0])

    def test_invalid_and_hand_sources_do_not_bounce(self):
        np.testing.assert_array_equal(self.sample(valid=False),[0,0,0])
        np.testing.assert_array_equal(self.sample(hand=True),[0,0,0])

    def test_hdr_bound_preserves_hue_and_constant_replay(self):
        a=self.sample(color=(30.0,3.6,0.9))
        b=self.sample(color=(30000.0,3600.0,900.0))
        np.testing.assert_allclose(a,b,atol=2e-5,rtol=0.001)
        self.assertLessEqual(float(b.max()),0.72)
        np.testing.assert_array_equal(self.sample(),self.sample())


if __name__=='__main__':unittest.main()
