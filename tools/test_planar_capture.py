"""Actual shadow VS/GS/FS planar capture of a synthetic animated textured actor.

The block figure is a pipeline fixture, not a Minecraft player/skin acceptance
test. It stands behind the primary camera and is rasterized from the reflected
camera, then queried through the shipped planar mirror material function.
"""
import ctypes as C
import unittest
import numpy as np
from build import SHADERS
from validate import expand, source_for
from render_smoke import Renderer, U, I, F, perspective


def program_source(stage, options):
    return ('#version 330 compatibility\n#define DIMENSION 0\n'+
            source_for(SHADERS/'program'/f'shadow.{stage}',options))


class PlanarCaptureFixture:
    def __init__(self,width=256,height=256):
        self.r=Renderer(width,height)
        self.width=width; self.height=height; self.resolution=1024
        self.projection=perspective(width/height)
        self.atlas=self.r.texture(self.resolution,self.resolution)
        self.depth=self.r.texture(self.resolution,self.resolution,depth=True)
        texture=np.ones((16,16,4),np.float32)
        texture[:,:8,:3]=[0.90,0.08,0.035]
        texture[:,8:,:3]=[0.035,0.20,0.95]
        texture[::4,:,:3]*=0.45
        texture[:,::4,:3]*=0.75
        self.skin=self.r.texture(16,16,texture)
        self.capture_programs={}; self.query_programs={}
        self.primary_program=None
        self.selected=(0.0,0.0,-3.0); self.selected_id=10200

    def close(self):
        for p in [*self.capture_programs.values(),*self.query_programs.values()]:self.r.gl.delete_program(p)
        if self.primary_program is not None:self.r.gl.delete_program(self.primary_program)
        self.r.close()

    def options(self,mode):
        return {'MIRROR_REFLECTIONS':mode,'shadowMapResolution':self.resolution}

    def uniforms(self,p,mode=3):
        r=self.r
        identity=np.eye(4,dtype=np.float32)
        shadow_projection=identity.copy()
        shadow_projection[0,0]=shadow_projection[1,1]=0.15
        shadow_projection[2,2]=-0.05
        values={'gbufferModelView':identity,'gbufferModelViewInverse':identity,
                'gbufferProjection':self.projection,'gbufferProjectionInverse':np.linalg.inv(self.projection),
                'shadowModelView':identity,'shadowModelViewInverse':identity,'shadowProjection':shadow_projection,
                'currentSelectedBlockId':self.selected_id,'currentSelectedBlockPos':self.selected,
                'sunPosition':[0.0,80.0,-60.0],'moonPosition':[0.0,-80.0,60.0],
                'shadowLightPosition':[0.0,0.0,-100.0],
                'near':0.05,'far':128.0,'viewWidth':float(self.width),'viewHeight':float(self.height),
                'cameraPosition':[0.0,0.0,0.0],'frameTimeCounter':3.0,
                'rainStrength':0.0,'thunderStrength':0.0,'nightVision':0.0}
        for name,value in values.items():r.uniform(p,name,value)
        return shadow_projection

    def quad(self,p,vertices,normal,color=(1.0,1.0,1.0),block=0):
        r=self.r
        for name,value in [('mc_Entity',[block,0,0,0]),('mc_midTexCoord',[0.5,0.5,0,0])]:
            loc=r.call('glGetAttribLocation',I,[U,C.c_char_p],p,name.encode())
            if loc>=0:r.call('glVertexAttrib4f',None,[U,F,F,F,F],loc,*value)
        r.call('glColor4f',None,[F,F,F,F],*color,1.0)
        r.call('glNormal3f',None,[F,F,F],*normal)
        uvs=[(0,0),(1,0),(1,1),(0,1)]
        r.call('glBegin',None,[U],0x0004)
        for index in [0,1,2,0,2,3]:
            r.call('glMultiTexCoord2f',None,[U,F,F],0x84C0,*uvs[index])
            r.call('glVertex3f',None,[F,F,F],*vertices[index])
        r.call('glEnd',None,[])

    def box(self,p,center,size,color=(1.0,1.0,1.0),angle=0.0):
        x,y,z=center; a,b,c=np.asarray(size)/2
        faces=[([(-a,-b,c),(a,-b,c),(a,b,c),(-a,b,c)],(0,0,1)),
               ([(a,-b,-c),(-a,-b,-c),(-a,b,-c),(a,b,-c)],(0,0,-1)),
               ([(a,-b,c),(a,-b,-c),(a,b,-c),(a,b,c)],(1,0,0)),
               ([(-a,-b,-c),(-a,-b,c),(-a,b,c),(-a,b,-c)],(-1,0,0)),
               ([(-a,b,c),(a,b,c),(a,b,-c),(-a,b,-c)],(0,1,0)),
               ([(-a,-b,-c),(a,-b,-c),(a,-b,c),(-a,-b,c)],(0,-1,0))]
        rotation=np.array([[np.cos(angle),-np.sin(angle),0.0],
                           [np.sin(angle),np.cos(angle),0.0],[0.0,0.0,1.0]])
        for vertices,normal in faces:
            points=[tuple(rotation@np.array(v)+[x,y,z]) for v in vertices]
            self.quad(p,points,rotation@np.array(normal),color)

    def actor(self,p,x=0.0,z=1.0,phase=0.0):
        self.box(p,(x,0.38,z),(0.34,0.34,0.30))
        self.box(p,(x,-0.02,z),(0.42,0.48,0.24))
        self.box(p,(x-0.12,-0.50,z),(0.17,0.48,0.22))
        self.box(p,(x+0.12,-0.50,z),(0.17,0.48,0.22))
        self.box(p,(x-0.34,0.02,z),(0.16,0.50,0.20),angle=phase)
        self.box(p,(x+0.34,0.02,z),(0.16,0.50,0.20),angle=-phase)

    def capture(self,x=0.0,z=1.0,phase=0.0,occluder=False,mode=3,selected_id=10200,selected=None):
        r=self.r; self.selected_id=selected_id; self.selected=tuple(selected or (0.0,0.0,-3.0))
        if mode not in self.capture_programs:
            options=self.options(mode)
            self.capture_programs[mode]=r.gl.compile(program_source('vsh',options),
                program_source('fsh',options),geometry=program_source('gsh',options))
        p=self.capture_programs[mode]
        r.bind_fbo([self.atlas],self.depth,self.resolution,self.resolution)
        r.call('glEnable',None,[U],0x0B71)
        r.call('glEnable',None,[U],0x0B44)
        r.call('glCullFace',None,[U],0x0405)
        r.call('glDepthMask',None,[C.c_ubyte],1)
        r.call('glClearColor',None,[F,F,F,F],0,0,0,0)
        r.call('glClearDepth',None,[C.c_double],1)
        r.call('glClear',None,[U],0x4100)
        r.call('glUseProgram',None,[U],p)
        shadow_projection=self.uniforms(p,mode)
        r.matrix(0x1700,np.eye(4,dtype=np.float32)); r.matrix(0x1701,shadow_projection)
        r.call('glActiveTexture',None,[U],0x84C0)
        r.call('glBindTexture',None,[U,U],0x0DE1,self.skin); r.uniform(p,'texture',0)
        self.actor(p,x,z,phase)
        if occluder:
            r.call('glBindTexture',None,[U,U],0x0DE1,r.white)
            self.box(p,(x,0.0,0.0),(1.3,1.8,0.08),(0.06,0.95,0.05))
        r.check('actual shadow VS/GS/FS reflected actor capture')
        self.raw_capture=r.read(self.resolution,self.resolution)
        r.call('glDisable',None,[U],0x0B44)
        r.call('glDisable',None,[U],0x0B71)
        return self.raw_capture

    def mirror_image(self,mode=3):
        r=self.r
        if mode not in self.query_programs:
            source=(expand(SHADERS/'lib/common.glsl')+
                    expand(SHADERS/'lib/atmosphere.glsl')+expand(SHADERS/'lib/shadows.glsl')+
                    expand(SHADERS/'lib/mirror.glsl'))
            for key,value in self.options(mode).items():
                import re
                source=re.sub(r'(#define\s+'+key+r'\s+)\S+',lambda m:m[1]+str(value),source)
            fragment=('#version 330 compatibility\n#define DIMENSION 0\n'+source+'''
void main(){
    vec2 uv=gl_FragCoord.xy/vec2(viewWidth,viewHeight);
    vec3 ray=viewPosition(uv,0.5);
    vec3 surface=ray*(-2.5/ray.z);
    gl_FragColor=tracePlanarMirror(surface,vec3(0.0,0.0,1.0));
}''')
            self.query_programs[mode]=r.gl.compile('#version 330 compatibility\nvoid main(){gl_Position=gl_Vertex;}',fragment)
        p=self.query_programs[mode]
        r.bind_fbo([r.final]); r.call('glUseProgram',None,[U],p)
        self.uniforms(p,mode)
        r.call('glActiveTexture',None,[U],0x84C0)
        r.call('glBindTexture',None,[U,U],0x0DE1,self.atlas); r.uniform(p,'shadowcolor0',0)
        r.full_screen(); r.check('shipped tracePlanarMirror image')
        result=r.read(self.width,self.height)
        assert np.isfinite(result).all()
        return result

    def primary_image(self,x=0.0,z=1.0,phase=0.0):
        """Rasterize the same actor through the shipped primary entity pass."""
        r=self.r
        if self.primary_program is None:
            opts=self.options(3)
            self.primary_program=r.gl.compile(source_for(SHADERS/'gbuffers_entities.vsh',opts),
                                               source_for(SHADERS/'gbuffers_entities.fsh',opts))
        p=self.primary_program
        r.bind_fbo([r.buffers[i] for i in range(4)],r.depth)
        r.call('glClearColor',None,[F,F,F,F],0,0,0,0);r.call('glClear',None,[U],0x4100)
        r.call('glEnable',None,[U],0x0B71);r.call('glUseProgram',None,[U],p)
        self.uniforms(p)
        r.matrix(0x1700,np.eye(4,dtype=np.float32));r.matrix(0x1701,self.projection)
        r.call('glActiveTexture',None,[U],0x84C0);r.call('glBindTexture',None,[U,U],0x0DE1,self.skin)
        r.uniform(p,'texture',0);self.actor(p,x,z,phase)
        r.check('shipped primary-camera actor pass')
        result=r.read(self.width,self.height)
        r.call('glDisable',None,[U],0x0B71)
        return result


class PlanarCaptureRegression(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.fixture=PlanarCaptureFixture()
    @classmethod
    def tearDownClass(cls):cls.fixture.close()

    def test_actor_behind_main_camera_appears_in_planar_capture(self):
        f=self.fixture; f.capture(); image=f.mirror_image()
        clip=f.projection@np.array([0.0,0.0,1.0,1.0])
        self.assertLess(float(clip[3]),0.0,'Actor is behind the primary camera')
        self.assertEqual(float(f.primary_image().max()),0.0,
                         'Actual primary camera rasterization must contain no actor pixels')
        self.assertGreater(int((image[:,:,3]>0.5).sum()),40)
        self.assertGreater(float(image[:,:,:3].max()),0.1)

    def test_moving_current_actor_updates_reflected_pixels(self):
        f=self.fixture; f.capture(x=-0.2,phase=-0.4); first=f.mirror_image()
        f.capture(x=0.2,phase=0.4); second=f.mirror_image()
        def centroid(image):return float(np.where(image[:,:,3]>0.5)[1].mean())
        self.assertGreater(centroid(second)-centroid(first),8.0)
        self.assertGreater(float(np.abs(first-second).sum()),30.0)

    def test_asymmetric_texture_has_physical_mirror_parity(self):
        f=self.fixture; f.capture(); image=f.mirror_image()
        red=(image[:,:,0]>image[:,:,2]*2.0)&(image[:,:,3]>0.5)
        blue=(image[:,:,2]>image[:,:,0]*2.0)&(image[:,:,3]>0.5)
        self.assertGreater(int(red.sum()),20); self.assertGreater(int(blue.sum()),20)
        # The front-face UV mapping puts red at world +X. The reflected view
        # keeps that marker at screen +X; a look-back camera would reverse it.
        self.assertGreater(float(np.where(red)[1].mean()),float(np.where(blue)[1].mean()))

    def test_nearer_geometry_occludes_reflected_actor(self):
        f=self.fixture; f.capture(occluder=True); image=f.mirror_image()
        valid=image[:,:,3]>0.5
        self.assertGreater(int(valid.sum()),40)
        self.assertGreater(float(image[:,:,1][valid].mean()),float(image[:,:,0][valid].mean())*3.0)
        self.assertGreater(float(image[:,:,1][valid].mean()),float(image[:,:,2][valid].mean())*3.0)

    def test_back_of_mirror_does_not_leak_geometry(self):
        f=self.fixture; atlas=f.capture(z=-4.0)
        self.assertEqual(float(atlas[:,f.resolution//2:,:].max()),0.0)
        self.assertEqual(float(f.mirror_image().max()),0.0)

    def test_no_selected_plane_and_disabled_mode_bypass_capture(self):
        f=self.fixture
        for args in [dict(selected_id=0),dict(selected=(5.0,0.0,-3.0))]:
            atlas=f.capture(**args)
            self.assertEqual(float(atlas[:,f.resolution//2:,:].max()),0.0)
            self.assertEqual(float(f.mirror_image().max()),0.0)
        for mode in [0,1]:
            f.capture(mode=mode)
            self.assertEqual(float(f.mirror_image(mode=mode).max()),0.0)

    def test_saved_mode_two_captures_the_same_mirror_image(self):
        f=self.fixture;f.capture(mode=3);expected=f.mirror_image().copy()
        f.capture(mode=2)
        np.testing.assert_allclose(f.mirror_image(mode=2),expected,atol=0.001)

    def test_atlas_halves_cannot_receive_out_of_frustum_primitive_spill(self):
        f=self.fixture
        # The light-space x remap alone would move x>w into the mirror half.
        outside=f.capture(x=10.0)
        self.assertEqual(float(outside[:,f.resolution//2:,:].max()),0.0)
        # Likewise an offscreen reflected triangle maps back into the light
        # half. Activating the mirror must leave the light half bit-identical.
        active=f.capture(x=-5.0)[:,:f.resolution//2,:].copy()
        inactive=f.capture(x=-5.0,selected_id=0)[:,:f.resolution//2,:].copy()
        self.assertGreater(float(inactive.max()),0.1)
        np.testing.assert_array_equal(active,inactive)


if __name__=='__main__':unittest.main()
