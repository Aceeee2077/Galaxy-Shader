"""Actual diamond terrain G-buffer -> deferred planar mirror integration.

The captured figure is synthetic geometry behind the primary camera, not a
Minecraft player acceptance capture. No shader logic is replaced or mocked.
"""
import ctypes as C
import unittest
import numpy as np
from build import SHADERS
from validate import source_for
from render_smoke import U,I,F
from test_planar_capture import PlanarCaptureFixture


class PlanarDeferredFixture(PlanarCaptureFixture):
    def __init__(self,width=192,height=192):
        super().__init__(width,height)
        self.compose_options={**self.options(3),'CINEMATIC_MATERIALS':1,'PBR_MODE':0,
            'SSR_QUALITY':0,'AO_QUALITY':0,'INDIRECT_QUALITY':0,'COLORED_LIGHT_QUALITY':0,
            'SHADOW_QUALITY':1,'CLOUD_QUALITY':0,'COSMIC_SKY_QUALITY':0,
            'WET_SURFACES':0,'WEATHER_QUALITY':0,'SURFACE_SEASONS':0}
        self.terrain_program=self.r.gl.compile(
            source_for(SHADERS/'gbuffers_terrain.vsh',self.compose_options),
            source_for(SHADERS/'gbuffers_terrain.fsh',self.compose_options))
        self.deferred_program=self.r.gl.compile(
            source_for(SHADERS/'deferred.vsh',self.compose_options),
            source_for(SHADERS/'deferred.fsh',self.compose_options))

    def close(self):
        self.r.gl.delete_program(self.terrain_program)
        self.r.gl.delete_program(self.deferred_program)
        super().close()

    def diamond_gbuffer(self,block=10200):
        r=self.r;p=self.terrain_program
        r.bind_fbo([r.buffers[i] for i in range(4)],r.depth)
        r.call('glClearColor',None,[F,F,F,F],0,0,0,0)
        r.call('glClearDepth',None,[C.c_double],1.0)
        r.call('glClear',None,[U],0x4100)
        r.call('glEnable',None,[U],0x0B71);r.call('glUseProgram',None,[U],p)
        self.uniforms(p)
        r.uniform(p,'alphaTestRef',0.1)
        r.matrix(0x1700,np.eye(4,dtype=np.float32));r.matrix(0x1701,self.projection)
        r.call('glActiveTexture',None,[U],0x84C0)
        r.call('glBindTexture',None,[U,U],0x0DE1,r.white);r.uniform(p,'texture',0)
        r.call('glMultiTexCoord2f',None,[U,F,F],0x84C1,8/256,8/256)
        self.quad(p,[(-0.5,-0.5,-2.5),(0.5,-0.5,-2.5),
                     (0.5,0.5,-2.5),(-0.5,0.5,-2.5)],(0,0,1),block=block)
        r.call('glBindTexture',None,[U,U],0x0DE1,r.opaque_depth)
        r.call('glCopyTexSubImage2D',None,[U,I,I,I,I,I,I,I],0x0DE1,0,0,0,0,0,self.width,self.height)
        r.call('glDisable',None,[U],0x0B71)
        r.check('actual diamond terrain G-buffer/depth copy')
        images={}
        for i in range(4):
            r.bind_fbo([r.buffers[i]])
            images[i]=r.read(self.width,self.height)
        return images

    def compose(self):
        r=self.r;p=self.deferred_program
        r.bind_fbo([r.spare[0],r.spare[4]])
        r.call('glUseProgram',None,[U],p);self.uniforms(p)
        samplers={'colortex0':r.buffers[0],'colortex1':r.buffers[1],
                  'colortex2':r.buffers[2],'colortex3':r.buffers[3],
                  'shadowcolor0':self.atlas,'shadowtex0':self.depth,
                  'depthtex0':r.opaque_depth,'depthtex1':r.opaque_depth}
        for unit,(name,texture) in enumerate(samplers.items()):
            r.call('glActiveTexture',None,[U],0x84C0+unit)
            r.call('glBindTexture',None,[U,U],0x0DE1,texture);r.uniform(p,name,unit)
        r.full_screen();r.check('actual deferred planar mirror composition')
        image=r.read(self.width,self.height)
        assert np.isfinite(image).all()
        return image

    def render(self,x=0.0,phase=0.0,selected_id=10200,block=10200):
        self.capture(x=x,phase=phase,selected_id=selected_id)
        gbuffer=self.diamond_gbuffer(block)
        return self.compose(),gbuffer


class PlanarDeferredRegression(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.fixture=PlanarDeferredFixture()
    @classmethod
    def tearDownClass(cls):cls.fixture.close()

    def test_actual_diamond_metadata_opens_planar_material_path(self):
        image,g=self.fixture.render()
        center=(self.fixture.height//2,self.fixture.width//2)
        self.assertAlmostEqual(float(g[3][center][3]),0.75,delta=0.005)
        self.assertLess(float(g[1][center][3]),0.06)
        self.assertGreater(float(g[2][center][3]),0.5)
        self.assertTrue(np.isfinite(image).all())
        self.assertGreater(float(image[:,:,:3].max()),0.1)

    def test_actual_deferred_mirror_updates_with_behind_camera_actor(self):
        f=self.fixture
        first,g=f.render(x=-0.2,phase=-0.35)
        second,_=f.render(x=0.2,phase=0.35)
        diamond=np.abs(g[3][:,:,3]-0.75)<0.02
        delta=np.abs(first[:,:,:3]-second[:,:,:3]).sum(axis=2)
        self.assertGreater(int((delta[diamond]>0.02).sum()),30)
        self.assertGreater(float(delta[diamond].sum()),10.0)
        np.testing.assert_array_equal(first[:,:,:3][~diamond],second[:,:,:3][~diamond])

    def test_actual_deferred_selected_plane_controls_reflected_actor(self):
        f=self.fixture;active,g=f.render()
        inactive,_=f.render(selected_id=0)
        diamond=np.abs(g[3][:,:,3]-0.75)<0.02
        self.assertGreater(float(np.abs(active[:,:,:3]-inactive[:,:,:3])[diamond].sum()),10.0)

    def test_nonmirror_block_cannot_show_selected_diamond_capture(self):
        f=self.fixture
        first,g=f.render(x=-0.2,block=0)
        second,_=f.render(x=0.2,block=0)
        occupied=g[3][:,:,3]>0.5
        self.assertTrue(np.all(g[3][:,:,3][occupied]>0.99))
        np.testing.assert_array_equal(first,second)


if __name__=='__main__':unittest.main()
