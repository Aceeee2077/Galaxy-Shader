"""GPU behavior of the long-shoulder cinematic HDR display transform."""
import unittest
import numpy as np
from build import SHADERS
from validate import expand
from render_smoke import Renderer,U


class CinematicHDR(unittest.TestCase):
    def test_black_highlight_order_and_color(self):
        r=Renderer(8,8)
        vertex='#version 330 compatibility\nvoid main(){gl_Position=gl_Vertex;}'
        fragment=('#version 330 compatibility\n'+expand(SHADERS/'lib/common.glsl')+
                  expand(SHADERS/'lib/tonemap.glsl')+'''
uniform vec3 inputColor;
void main(){gl_FragColor=vec4(cinematicFilmic(inputColor),1.0);}
''')
        p=r.gl.compile(vertex,fragment)
        try:
            r.bind_fbo([r.final]);r.call('glUseProgram',None,[U],p)
            def sample(rgb):
                r.uniform(p,'inputColor',rgb);r.full_screen()
                data=r.read(8,8)[0,0,:3]
                self.assertTrue(np.isfinite(data).all())
                self.assertTrue(np.all((data>=0)&(data<=1)))
                return data
            np.testing.assert_array_equal(sample([0.0]*3),np.zeros(3))
            ramp=np.array([sample([y]*3) for y in [0.001,0.01,0.18,1.0,4.0,16.0,128.0]])
            self.assertTrue(np.all(np.diff(ramp,axis=0)>0.0))
            self.assertLess(float(ramp[-2].max()),0.98)
            blue=sample([0.1,0.3,0.8]); self.assertGreater(blue[2],blue[1])
            warm=sample([2.0,0.7,0.1]); self.assertGreater(warm[0],warm[1])
            np.testing.assert_array_equal(sample([4.0]*3),sample([4.0]*3))
            r.check('cinematic HDR')
        finally:
            r.gl.delete_program(p);r.close()


if __name__=='__main__':unittest.main()
