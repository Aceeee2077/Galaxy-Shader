"""Real GPU contact rays: occlusion, self rejection, bounds and low bypass."""
import unittest
import numpy as np
from build import SHADERS
from validate import expand
from render_smoke import Renderer, U

VERTEX='#version 330 compatibility\nvoid main(){gl_Position=gl_Vertex;}'

class ContactShadows(unittest.TestCase):
    def test_depth_ray_behavior(self):
        r=Renderer(32,32)
        programs=[]
        try:
            for quality in [2,3,4]:
                core=expand(SHADERS/'lib/common.glsl').replace('#define SHADOW_QUALITY 3',f'#define SHADOW_QUALITY {quality}')
                source=('#version 330 compatibility\n#define DIMENSION 0\nuniform sampler2D depthtex1;\n'+core+
                    expand(SHADERS/'lib/contact_shadows.glsl')+'''
uniform vec3 testView;
void main(){gl_FragColor=vec4(vec3(contactShadowVisibility(testView,vec3(0,0,1))),1);}
''')
                p=r.gl.compile(VERTEX,source); programs.append(p)
                r.bind_fbo([r.final]); r.call('glUseProgram',None,[U],p)
                for name in ['gbufferProjection','gbufferProjectionInverse','gbufferModelView']:
                    r.uniform(p,name,np.eye(4,dtype=np.float32))
                r.uniform(p,'shadowLightPosition',[0.6,0.0,0.8]); r.uniform(p,'near',0.01)
                r.uniform(p,'viewWidth',32.0); r.uniform(p,'viewHeight',32.0)
                def sample(depth,view=[0.0,0.0,-0.5]):
                    tex=r.texture(32,32,np.full((32,32),depth,dtype=np.float32),depth=True)
                    r.call('glActiveTexture',None,[U],0x84C0); r.call('glBindTexture',None,[U,U],0x0DE1,tex)
                    r.uniform(p,'depthtex1',0); r.uniform(p,'testView',view)
                    r.full_screen(); r.check('contact shadows')
                    return float(r.read(32,32)[0,0,0])
                self.assertEqual(sample(1.0),1.0,'Sky cannot cast contact shadows')
                self.assertEqual(sample(0.25),1.0,'Flat receiver cannot shadow itself')
                self.assertEqual(sample(0.35,[3.0,0.0,-0.5]),1.0,'Screen exit must be lit')
                occluded=sample(0.35)
                if quality==2: self.assertEqual(occluded,1.0)
                else: self.assertLess(occluded,0.8)
                self.assertGreaterEqual(occluded,0.25)
        finally:
            for p in programs:r.gl.delete_program(p)
            r.close()

if __name__=='__main__':unittest.main()
