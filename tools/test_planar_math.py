"""Actual GPU tests for selected-cube planar mirror geometry and projection."""
import unittest
import numpy as np
from build import SHADERS
from validate import expand
from render_smoke import Renderer,U,perspective,look_at

VERTEX='#version 330 compatibility\nvoid main(){gl_Position=gl_Vertex;}'
DOMAIN='''
uniform vec3 testPoint,testNormal;
uniform int testMode;
void main() {
    if(testMode==0) gl_FragColor=selectedMirrorPlane();
    else if(testMode==1) gl_FragColor=vec4(reflectMirrorPosition(testPoint),float(activePlanarMirror()));
    else if(testMode==2) gl_FragColor=vec4(planarMirrorUV(testPoint),0.0,float(activePlanarMirror()));
    else gl_FragColor=vec4(float(planarMirrorSurface(testPoint,testNormal)));
}'''


class PlanarMirrorMath(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.r=Renderer(8,8)
        common=expand(SHADERS/'lib/common.glsl')
        mirror=expand(SHADERS/'lib/planar_mirror.glsl')
        cls.programs={}
        for mode in [0,1,2,3]:
            core=common+mirror
            import re
            core=re.sub(r'#define MIRROR_REFLECTIONS \d+',f'#define MIRROR_REFLECTIONS {mode}',core)
            cls.programs[mode]=cls.r.gl.compile(VERTEX,'#version 330 compatibility\n#define DIMENSION 0\n'+core+DOMAIN)

    @classmethod
    def tearDownClass(cls):
        for p in cls.programs.values():cls.r.gl.delete_program(p)
        cls.r.close()

    def sample(self,mode=0,selection=(0,0,-3),ident=10200,point=(0,0,0),normal=(0,0,1),
               direction=(0,0,-1),option=3):
        r=self.r;p=self.programs[option]
        r.bind_fbo([r.final]);r.call('glUseProgram',None,[U],p)
        rotation=look_at(np.zeros(3),np.asarray(direction,dtype=np.float32))
        for key,value in [('gbufferModelView',rotation),('gbufferModelViewInverse',np.linalg.inv(rotation)),
            ('gbufferProjection',perspective(1.0)),('currentSelectedBlockId',ident),
            ('currentSelectedBlockPos',selection),('testPoint',point),('testNormal',normal),('testMode',mode)]:
            r.uniform(p,key,value)
        r.full_screen();r.check('planar mirror math')
        data=r.read(8,8)[0,0]
        self.assertTrue(np.isfinite(data).all())
        return data

    def test_selected_front_face_plane(self):
        np.testing.assert_allclose(self.sample(),[0,0,1,2.5],atol=0.001)

    def test_all_six_cube_faces(self):
        for axis in range(3):
            for sign in [-1,1]:
                center=np.zeros(3);center[axis]=sign*3
                direction=np.zeros(3);direction[axis]=sign
                # look_at needs a nonparallel up vector. Y-facing views use a
                # slight tilt; they still hit the centre of the nearest Y face.
                if axis==1:direction[2]=-0.02
                expected=np.zeros(4);expected[axis]=-sign;expected[3]=2.5
                np.testing.assert_allclose(self.sample(selection=center,direction=direction),expected,atol=0.002)

    def test_off_axis_cube_uses_entry_face(self):
        np.testing.assert_allclose(self.sample(selection=(2,0,-3),direction=(2,0,-3)),
                                   [0,0,1,2.5],atol=0.002)

    def test_camera_reflects_behind_mirror(self):
        np.testing.assert_allclose(self.sample(mode=1),[0,0,-5,1],atol=0.002)
        np.testing.assert_allclose(self.sample(mode=1,point=(0.25,-1,-1)),
                                   [0.25,-1,-4,1],atol=0.002)

    def test_surface_and_reflection_projection_match(self):
        point=np.array([0.2,0.1,-2.5])
        uv=self.sample(mode=2,point=point)
        clip=perspective(1.0)@np.array([*point,1.0])
        np.testing.assert_allclose(uv[:2],clip[:2]/clip[3]*0.5+0.5,atol=0.001)
        # A reflection behind the viewer is explicitly outside the capture.
        np.testing.assert_array_equal(self.sample(mode=2,point=(0,0,-8))[:2],[-1,-1])

    def test_coplanar_faces_share_surface_gate(self):
        self.assertEqual(float(self.sample(mode=3,point=(0.2,0.1,-2.5))[0]),1.0)
        self.assertEqual(float(self.sample(mode=3,point=(0.2,0.1,-3.5),normal=(0,0,-1))[0]),0.0)
        self.assertEqual(float(self.sample(mode=3,point=(1.1,0.1,-2.5))[0]),1.0)
        self.assertEqual(float(self.sample(mode=3,point=(0.1,1.1,-2.5))[0]),1.0)
        self.assertEqual(float(self.sample(mode=3,point=(0.2,0.1,-2.5),normal=(1,0,0))[0]),0.0)

    def test_invalid_and_camera_inside_are_inactive(self):
        for center in [(0,0,0),(0.2,0.4,-0.1),(-256,-256,-256),(4,0,-3),(0,0,3)]:
            np.testing.assert_array_equal(self.sample(selection=center),np.zeros(4))
            np.testing.assert_allclose(self.sample(mode=1,selection=center,point=(1,2,3)),[1,2,3,0])
        np.testing.assert_array_equal(self.sample(ident=0),np.zeros(4))
        np.testing.assert_array_equal(self.sample(ident=10201),np.zeros(4))

    def test_saved_mode_two_uses_same_planar_camera(self):
        np.testing.assert_array_equal(self.sample(option=2),self.sample(option=3))
    def test_non_planar_modes_do_not_activate(self):
        for option in [0,1]:
            np.testing.assert_array_equal(self.sample(option=option),np.zeros(4))
            np.testing.assert_array_equal(self.sample(mode=2,option=option)[:2],[-1,-1])


if __name__=='__main__':unittest.main()
