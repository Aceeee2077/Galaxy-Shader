"""GPU checks for depth-aware rough reflection filtering at silhouettes."""
import unittest
import numpy as np
from build import SHADERS
from validate import expand
from render_smoke import Renderer, U


class SsrDepthFilter(unittest.TestCase):
    def test_depth_edges_and_uniform_radiance(self):
        r = Renderer(16,16)
        vertex = '#version 330 compatibility\nvoid main(){gl_Position=gl_Vertex;}'
        source = expand(SHADERS/'lib/common.glsl') + expand(SHADERS/'lib/reflections.glsl')
        domain = '''
uniform sampler2D scene;
uniform vec2 testUV;
void main() {
    vec3 center = texture2D(scene,testUV).rgb;
    float z = viewPosition(testUV,texture2D(depthtex1,testUV).r).z;
    gl_FragColor=vec4(blurRoughReflection(scene,testUV,vec2(0.25),center,z),1.0);
}'''
        color=np.zeros((16,16,4),np.float32); color[:,:,1]=8; color[:,:,3]=1
        color[5:11,5:11,:3]=[2,0,0]
        same=np.full((16,16,4),0.2,np.float32)
        edge=np.full((16,16,4),0.8,np.float32); edge[5:11,5:11,:]=0.2
        constant=np.full((16,16,4),0.5,np.float32)
        textures={name:r.texture(16,16,data=data) for name,data in
                  [('scene',color),('same',same),('edge',edge),('constant',constant)]}
        programs=[]
        try:
            for quality in [1,2,3,4]:
                core=source.replace('#define SSR_QUALITY 2',f'#define SSR_QUALITY {quality}')
                p=r.gl.compile(vertex,'#version 330 compatibility\n#define DIMENSION 0\n'+core+domain)
                programs.append(p)
                r.bind_fbo([r.final]); r.call('glUseProgram',None,[U],p)
                r.uniform(p,'scene',0); r.uniform(p,'depthtex1',1)
                r.uniform(p,'viewWidth',16.0); r.uniform(p,'viewHeight',16.0)
                r.uniform(p,'testUV',[0.5,0.5])
                r.uniform(p,'gbufferProjectionInverse',np.eye(4,dtype=np.float32))
                def sample(scene,depth):
                    for unit,name in [(0,scene),(1,depth)]:
                        r.call('glActiveTexture',None,[U],0x84C0+unit)
                        r.call('glBindTexture',None,[U,U],0x0DE1,textures[name])
                    r.full_screen(); r.check('depth-aware SSR')
                    return r.read(16,16)[0,0,:3]
                uniform=sample('scene','same'); filtered=sample('scene','edge')
                self.assertTrue(np.isfinite(filtered).all())
                if quality >= 2:
                    self.assertGreater(float(uniform[1]),1.0)
                    self.assertLess(float(filtered[1]),0.01)
                    self.assertAlmostEqual(float(filtered[0]),2.0,places=2)
                else:
                    np.testing.assert_array_equal(uniform,filtered)
                np.testing.assert_allclose(sample('constant','edge'),0.5,atol=0.002)
                r.uniform(p,'testUV',[0.02,0.02])
                np.testing.assert_allclose(sample('constant','same'),0.5,atol=0.002)
        finally:
            for p in programs:r.gl.delete_program(p)
            r.close()


if __name__=='__main__':unittest.main()
