"""GPU regression: mirror images must not inherit stationary-surface history."""
import unittest
import numpy as np
from build import SHADERS
from validate import expand
from render_smoke import Renderer,U,perspective


class MirrorTemporal(unittest.TestCase):
    def test_mirror_rejects_history_but_normal_surface_accumulates(self):
        r=Renderer(8,8)
        vertex='#version 330 compatibility\nvoid main(){gl_Position=gl_Vertex;}'
        source=('#version 330 compatibility\n#define DIMENSION 0\n'+
            'uniform sampler2D colortex0,colortex3,colortex7,depthtex0;\n'+
            expand(SHADERS/'lib/common.glsl')+expand(SHADERS/'lib/taa.glsl')+
            '\nvoid main(){gl_FragColor=resolveTemporal(vec2(0.5));}')
        p=r.gl.compile(vertex,source)
        projection=perspective(1.0)
        position=np.array([0,0,-3,1],np.float32);clip=projection@position
        depth=float(clip[2]/clip[3]*0.5+0.5)
        image=np.ones((8,8,4),np.float32)
        image[:,:,:3]=[1.0,0.0,0.0];image[3:5,3:5,:3]=[0.0,0.30,0.0]
        history=np.ones((8,8,4),np.float32);history[:,:,:3]=[1.0,0.0,0.0];history[:,:,3]=3.0/128.0
        meta=np.ones((8,8,4),np.float32);meta[:,:,2]=0
        mirror=meta.copy();mirror[:,:,3]=0.75
        textures=[r.texture(8,8,data=image),r.texture(8,8,data=history),
            r.texture(8,8,data=np.full((8,8,4),depth,np.float32)),
            r.texture(8,8,data=meta),r.texture(8,8,data=mirror)]
        try:
            r.bind_fbo([r.final]);r.call('glUseProgram',None,[U],p)
            for name,value in [('gbufferProjection',projection),('gbufferProjectionInverse',np.linalg.inv(projection)),
                ('gbufferPreviousProjection',projection),('gbufferModelViewInverse',np.eye(4,dtype=np.float32)),
                ('gbufferPreviousModelView',np.eye(4,dtype=np.float32)),('far',128.0),('viewWidth',8.0),('viewHeight',8.0)]:
                r.uniform(p,name,value)
            for unit,(name,tex) in enumerate(zip(['colortex0','colortex7','depthtex0','colortex3'],textures)):
                r.call('glActiveTexture',None,[U],0x84C0+unit);r.call('glBindTexture',None,[U,U],0x0DE1,tex);r.uniform(p,name,unit)
            def sample(meta_tex):
                r.call('glActiveTexture',None,[U],0x84C3);r.call('glBindTexture',None,[U,U],0x0DE1,meta_tex)
                r.full_screen();r.check('mirror temporal history')
                return r.read(8,8)[0,0,:3]
            # Leave one bright texel within the clamp neighborhood so history
            # has a legitimate color envelope; the mirror must still bypass it.
            # Center-only history is otherwise clipped away even on old code.
            self.assertGreater(float(sample(textures[3])[0]),0.03,
                'Ordinary surfaces must still accumulate this valid history')
            np.testing.assert_allclose(sample(textures[4]),[0.0,0.30,0.0],atol=0.001)
        finally:
            r.gl.delete_program(p);r.close()


if __name__=='__main__':unittest.main()
