"""Actual planar mirror audit with world translation, camera pitch/yaw and walls.

Synthetic geometry exercises the shipped capture and deferred programs; these
fixtures are not Minecraft screenshots or in-game player acceptance.
"""
import ctypes as C
import unittest
import numpy as np
from render_smoke import U,I,F,look_at
from build import SHADERS
from validate import source_for
from test_planar_capture import program_source
from test_planar_deferred import PlanarDeferredFixture


class OffaxisPlanarFixture(PlanarDeferredFixture):
    def __init__(self,width=256,height=256):
        self.world_camera=np.array([12.25,70.20,-8.40],dtype=np.float32)
        self.view_rotation=np.eye(4,dtype=np.float32)
        self.actor_y=0.0;self.vertex_y_offset=0.0
        self.wall_centers=[-1.0,0.0,1.0]
        self.active_mode=3
        super().__init__(width,height)

    def uniforms(self,p,mode=3):
        r=self.r
        super().uniforms(p,mode)
        shadow_view=look_at(np.array([6.0,8.0,5.0]),np.zeros(3))
        shadow_projection=np.eye(4,dtype=np.float32)
        shadow_projection[0,0]=shadow_projection[1,1]=0.08
        shadow_projection[2,2]=-0.025
        for name,value in [('gbufferModelView',self.view_rotation),
                           ('gbufferModelViewInverse',np.linalg.inv(self.view_rotation)),
                           ('shadowModelView',shadow_view),('shadowModelViewInverse',np.linalg.inv(shadow_view)),
                           ('shadowProjection',shadow_projection),('cameraPosition',self.world_camera),
                           ('sunPosition',self.view_rotation[:3,:3]@np.array([0.0,80.0,-60.0])),
                           ('moonPosition',self.view_rotation[:3,:3]@np.array([0.0,-80.0,60.0])),
                           ('shadowLightPosition',self.view_rotation[:3,:3]@np.array([0.0,0.0,-100.0]))]:
            r.uniform(p,name,value)
        return shadow_projection

    def modelview(self,shadow=False):
        translation=np.eye(4,dtype=np.float32)
        translation[:3,3]=-self.world_camera
        rotation=look_at(np.array([6.0,8.0,5.0]),np.zeros(3)) if shadow else self.view_rotation
        return rotation@translation

    def quad(self,p,vertices,normal,color=(1.0,1.0,1.0),block=0):
        positions=np.asarray(vertices)+self.world_camera+[0.0,self.vertex_y_offset,0.0]
        return super().quad(p,positions,normal,color,block)

    def capture(self,x=0.0,z=1.0,phase=0.0,occluder=False,mode=None,
                selected_id=10200,selected=None,include_wall=True):
        r=self.r;mode=self.active_mode if mode is None else mode
        self.active_mode=mode
        self.selected_id=selected_id;self.selected=tuple(selected or (0.0,0.0,-3.0))
        if mode not in self.capture_programs:
            opts=self.options(mode)
            self.capture_programs[mode]=r.gl.compile(program_source('vsh',opts),
                program_source('fsh',opts),geometry=program_source('gsh',opts))
        p=self.capture_programs[mode]
        r.bind_fbo([self.atlas],self.depth,self.resolution,self.resolution)
        r.call('glEnable',None,[U],0x0B71);r.call('glEnable',None,[U],0x0B44)
        r.call('glCullFace',None,[U],0x0405);r.call('glDepthMask',None,[C.c_ubyte],1)
        r.call('glClearColor',None,[F,F,F,F],0,0,0,0)
        r.call('glClearDepth',None,[C.c_double],1);r.call('glClear',None,[U],0x4100)
        r.call('glUseProgram',None,[U],p)
        shadow_projection=self.uniforms(p,mode)
        r.matrix(0x1700,self.modelview(shadow=True));r.matrix(0x1701,shadow_projection)
        r.call('glActiveTexture',None,[U],0x84C0)
        r.call('glBindTexture',None,[U,U],0x0DE1,self.skin);r.uniform(p,'texture',0)
        self.vertex_y_offset=self.actor_y
        self.actor(p,x,z,phase)
        self.vertex_y_offset=0.0
        if include_wall:
            r.call('glBindTexture',None,[U,U],0x0DE1,r.white)
            for y in self.wall_centers:self.box(p,(0.0,y,-3.0),(1.0,1.0,1.0),(0.04,0.85,0.95))
        r.check('off-axis real shadow capture')
        self.raw_capture=r.read(self.resolution,self.resolution)
        r.call('glDisable',None,[U],0x0B44);r.call('glDisable',None,[U],0x0B71)
        return self.raw_capture

    def diamond_gbuffer(self,block=10200):
        r=self.r;p=self.terrain_program
        r.bind_fbo([r.buffers[i] for i in range(4)],r.depth)
        r.call('glClearColor',None,[F,F,F,F],0,0,0,0)
        r.call('glClearDepth',None,[C.c_double],1.0);r.call('glClear',None,[U],0x4100)
        r.call('glEnable',None,[U],0x0B71);r.call('glUseProgram',None,[U],p)
        self.uniforms(p);r.uniform(p,'alphaTestRef',0.1)
        r.matrix(0x1700,self.modelview());r.matrix(0x1701,self.projection)
        r.call('glActiveTexture',None,[U],0x84C0)
        r.call('glBindTexture',None,[U,U],0x0DE1,r.white);r.uniform(p,'texture',0)
        r.call('glMultiTexCoord2f',None,[U,F,F],0x84C1,8/256,8/256)
        for y in self.wall_centers:
            self.quad(p,[(-0.5,y-0.5,-2.5),(0.5,y-0.5,-2.5),
                         (0.5,y+0.5,-2.5),(-0.5,y+0.5,-2.5)],(0,0,1),block=block)
        r.call('glBindTexture',None,[U,U],0x0DE1,r.opaque_depth)
        r.call('glCopyTexSubImage2D',None,[U,I,I,I,I,I,I,I],0x0DE1,0,0,0,0,0,self.width,self.height)
        r.call('glDisable',None,[U],0x0B71);r.check('off-axis wall G-buffer')
        result={}
        for i in range(4):
            r.bind_fbo([r.buffers[i]]);result[i]=r.read(self.width,self.height)
        return result

    def relative_positions(self):
        yy,xx=np.mgrid[:self.height,:self.width]
        uv=np.stack(((xx+0.5)/self.width,(yy+0.5)/self.height),axis=-1)
        clip=np.concatenate([uv*2.0-1.0,np.zeros((*uv.shape[:2],1)),np.ones((*uv.shape[:2],1))],axis=-1)
        inverse_projection=np.linalg.inv(self.projection)
        view=clip@inverse_projection.T
        view=view[:,:,:3]/view[:,:,3:]
        inv=np.linalg.inv(self.view_rotation)
        rays=view@inv[:3,:3].T
        return rays*(-2.5/rays[:,:,2:])


class PlanarOffaxisRegression(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.f=OffaxisPlanarFixture()
    @classmethod
    def tearDownClass(cls):cls.f.close()

    def setUp(self):
        self.f.world_camera=np.array([12.25,70.20,-8.40],dtype=np.float32)
        self.f.view_rotation=np.eye(4,dtype=np.float32);self.f.actor_y=0.0
        self.f.active_mode=3

    def test_camera_translation_does_not_change_mirror_geometry(self):
        f=self.f
        a,g=f.render(x=0.13)
        f.world_camera=np.zeros(3,dtype=np.float32)
        b,_=f.render(x=0.13)
        mask=np.abs(g[3][:,:,3]-0.75)<0.02
        delta=np.abs(a[:,:,:3]-b[:,:,:3])[mask]
        self.assertLess(float(delta.mean()),0.0005)
        self.assertTrue(np.isfinite(a).all())

    def test_camera_yaw_pitch_preserves_capture_and_opaque_metadata(self):
        f=self.f
        f.view_rotation=look_at(np.zeros(3),np.array([0.25,0.21,-3.0]))
        a,g=f.render(x=-0.2,phase=-0.35)
        b,h=f.render(x=0.2,phase=0.35)
        mask=np.abs(g[3][:,:,3]-0.75)<0.02
        delta=np.abs(a[:,:,:3]-b[:,:,:3]).sum(axis=2)
        self.assertGreater(int((delta[mask]>0.02).sum()),50)
        np.testing.assert_array_equal(g[3],h[3])
        self.assertTrue(np.all(a[:,:,3]==1.0))
        np.testing.assert_array_equal(a[:,:,:3][~mask],b[:,:,:3][~mask])

    def test_coplanar_stack_has_one_continuous_reflection(self):
        f=self.f;f.actor_y=1.3
        active,g=f.render(x=-0.2)
        shifted,_=f.render(x=0.2)
        positions=f.relative_positions()
        delta=np.abs(active[:,:,:3]-shifted[:,:,:3]).sum(axis=2)
        diamond=np.abs(g[3][:,:,3]-0.75)<0.02
        selected=diamond&(np.abs(positions[:,:,1])<0.45)
        adjacent=diamond&(positions[:,:,1]>0.55)&(positions[:,:,1]<1.4)
        self.assertGreater(int((delta[selected]>0.02).sum()),20)
        self.assertGreater(int((delta[adjacent]>0.02).sum()),20,
                           'Adjacent coplanar diamond block must share the selected plane reflection')

    def test_wall_cannot_capture_its_own_coplanar_front_faces(self):
        f=self.f;f.actor_y=0.0
        with_wall=f.capture(x=0.15,include_wall=True)[:,f.resolution//2:,:].copy()
        no_wall=f.capture(x=0.15,include_wall=False)[:,f.resolution//2:,:].copy()
        np.testing.assert_array_equal(with_wall,no_wall)

    def test_saved_high_mode_two_uses_the_same_planar_camera(self):
        f=self.f
        original_terrain,original_deferred=f.terrain_program,f.deferred_program
        try:
            f.view_rotation=look_at(np.zeros(3),np.array([0.25,0.21,-3.0]))
            reference,g=f.render(x=0.13)
            # Recompile both actual material/composition programs using the
            # legacy HIGH value 2; the shared atlas capture also receives 2.
            f.compose_options['MIRROR_REFLECTIONS']=2
            f.terrain_program=f.r.gl.compile(source_for(SHADERS/'gbuffers_terrain.vsh',f.compose_options),
                                            source_for(SHADERS/'gbuffers_terrain.fsh',f.compose_options))
            f.deferred_program=f.r.gl.compile(source_for(SHADERS/'deferred.vsh',f.compose_options),
                                             source_for(SHADERS/'deferred.fsh',f.compose_options))
            f.active_mode=2
            high,_=f.render(x=0.13)
            moved,_=f.render(x=-0.13)
            mask=np.abs(g[3][:,:,3]-0.75)<0.02
            np.testing.assert_array_equal(reference[:,:,:3][mask],high[:,:,:3][mask])
            delta=np.abs(high[:,:,:3]-moved[:,:,:3]).sum(axis=2)
            self.assertGreater(int((delta[mask]>0.02).sum()),50)
        finally:
            if f.terrain_program!=original_terrain:f.r.gl.delete_program(f.terrain_program)
            if f.deferred_program!=original_deferred:f.r.gl.delete_program(f.deferred_program)
            f.terrain_program=original_terrain;f.deferred_program=original_deferred
            f.compose_options['MIRROR_REFLECTIONS']=3;f.active_mode=3

    def test_nonselected_plane_keeps_opaque_textured_diamond_fallback(self):
        f=self.f
        for selection in [dict(selected_id=0),dict(selected=(0.0,0.0,-4.0))]:
            f.capture(**selection)
            g=f.diamond_gbuffer()
            occupied=g[3][:,:,3]>0.5
            self.assertGreater(int(occupied.sum()),500)
            self.assertTrue(np.all(g[0][:,:,3][occupied]==1.0),'Fallback material remains opaque')
            # The diamond class remains marked so deferred cannot mistakenly
            # re-enable ordinary screen-space reflections on an uncaptured face.
            self.assertTrue(np.all(np.abs(g[3][:,:,3][occupied]-0.75)<0.005))
            self.assertTrue(np.all(g[1][:,:,3][occupied]>=0.119))
            self.assertTrue(np.all(g[2][:,:,3][occupied]<0.18))
            self.assertTrue(np.all(g[2][:,:,3][occupied]>0.16))


if __name__=='__main__':unittest.main()
