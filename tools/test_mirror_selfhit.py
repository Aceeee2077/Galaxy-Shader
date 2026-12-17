"""Archived 1.18.0 GPU reproduction of false mirror hits at depth discontinuities.

The depth atlas describes two disconnected flat patches. A test reflection ray
travels between them and never touches either patch, so any alpha is a false
intersection. The old single-layer tracer nevertheless bisects the depth jump
as if it were a continuous surface. Archive contents provide an immutable old
control even when the live pack retires this tracer.
"""
import re
import unittest
import zipfile
import numpy as np
from build import ROOT
from render_smoke import Renderer, U, I, perspective


ARCHIVE = ROOT/'Galaxy Shader-1.18.0.zip'


def archived_expand(archive, path):
    source=archive.read('shaders/'+path).decode('utf-8')
    def include(match):
        return archived_expand(archive, match[1].lstrip('/'))
    return re.sub(r'^\s*#include\s+"([^"]+)"\s*$',include,source,flags=re.M)


def archived_mirror_source():
    with zipfile.ZipFile(ARCHIVE) as archive:
        core=''.join(archived_expand(archive,path) for path in [
            'lib/common.glsl','lib/atmosphere.glsl','lib/shadows.glsl',
            'lib/mirror.glsl','lib/reflections.glsl'])
    core=re.sub(r'(#define MIRROR_REFLECTIONS )\d+',r'\g<1>2',core)
    return '#version 330 compatibility\n#define DIMENSION 0\n'+core+'''
uniform vec3 testPlayer,testNormal;
uniform int traceMode;
uniform sampler2D testScene;
void main() {
    gl_FragColor=traceMode==0 ? traceShadowReflection(testPlayer,testNormal) :
        traceReflection(testScene,testPlayer,testNormal,0.025);
}'''


class MirrorFalseHitRegression(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not ARCHIVE.exists():raise unittest.SkipTest('Archived 1.18.0 old-control fixture unavailable')
        cls.r=Renderer(8,8)
        cls.p=cls.r.gl.compile('#version 330 compatibility\nvoid main(){gl_Position=gl_Vertex;}',
                              archived_mirror_source())
        cls.projection=np.eye(4,dtype=np.float32)
        cls.projection[0,0]=cls.projection[1,1]=cls.projection[2,2]=0.1
        cls.identity=np.eye(4,dtype=np.float32)
        cls.color=cls.r.texture(128,128,np.full((128,128,4),[0.1,0.7,0.9,1],np.float32))

    @classmethod
    def tearDownClass(cls):
        cls.r.gl.delete_program(cls.p);cls.r.close()

    def sample(self,depth,player=(0,0,-0.5),normal=None,rotation=None,trace_mode=0):
        r=self.r;p=self.p
        if normal is None:normal=np.array([1,0,1],np.float32)/np.sqrt(2)
        r.bind_fbo([r.final]);r.call('glUseProgram',None,[U],p)
        values={'shadowProjection':self.projection,'shadowModelView':self.identity,
                'gbufferModelView':self.identity,'gbufferModelViewInverse':self.identity,
                'gbufferProjection':perspective(1.0),'gbufferProjectionInverse':np.linalg.inv(perspective(1.0)),
                'sunPosition':[0.0,80.0,-60.0],'shadowLightPosition':[0.0,0.0,-100.0],
                'testPlayer':player,'testNormal':normal,'traceMode':trace_mode,
                'near':0.05,'far':128.0,'viewWidth':128.0,'viewHeight':128.0}
        if rotation is not None:
            values['shadowModelView']=rotation
            values['gbufferModelView']=rotation
            values['gbufferModelViewInverse']=np.linalg.inv(rotation)
        for name,value in values.items():r.uniform(p,name,value)
        texture=r.texture(128,128,depth,internal_format=0x8814)
        for unit,(name,tex) in enumerate([('shadowtex0',texture),('shadowcolor0',self.color),
                                        ('depthtex1',texture),('testScene',self.color)]):
            r.call('glActiveTexture',None,[U],0x84C0+unit)
            r.call('glBindTexture',None,[U,U],0x0DE1,tex)
            if unit in [0,2]:
                r.call('glTexParameteri',None,[U,U,I],0x0DE1,0x2801,0x2600)
                r.call('glTexParameteri',None,[U,U,I],0x0DE1,0x2800,0x2600)
            r.uniform(p,name,unit)
        r.full_screen();r.check('archived mirror false intersection')
        result=r.read(8,8)[0,0]
        self.assertTrue(np.isfinite(result).all())
        return result

    def gap_depth(self,half_gap=0.03,step_column=77):
        # Reflection starts at z=-.5+.035/sqrt(2) and runs along +X.
        # Both surfaces are parallel to the ray, at +/- half_gap in Z.
        ray_z=-0.5+0.035/np.sqrt(2)
        depth=np.full((128,128,4),0.5+0.05*(ray_z-half_gap),np.float32)
        depth[:,step_column:,:]=0.5+0.05*(ray_z+half_gap)
        return depth

    def test_old_shadow_trace_accepts_nonintersecting_depth_jump(self):
        false_hit=self.sample(self.gap_depth())
        self.assertGreater(float(false_hit[3]),0.95,
            'Old control must reproduce the false hit between disconnected patches')
        self.assertGreater(float(false_hit[2]),float(false_hit[0]),
            'Wrong cyan atlas texel is transported into the diamond reflection')

    def test_old_constant_parallel_plane_does_not_hit(self):
        # The same low patch without the depth discontinuity has no sign jump.
        plane=self.gap_depth(step_column=128)
        self.assertEqual(float(self.sample(plane)[3]),0.0)

    def test_old_depth_staircase_creates_repeated_false_reflections(self):
        alphas=[]
        for step in [70,74,78,82,86]:
            alphas.append(float(self.sample(self.gap_depth(step_column=step))[3]))
        self.assertTrue(all(alpha>0.95 for alpha in alphas),alphas)

    def test_old_shadow_false_hit_survives_nonidentity_transforms(self):
        rotation=self.identity.copy()
        angle=np.radians(35.0);c=np.cos(angle);s=np.sin(angle)
        rotation[:2,:2]=[[c,-s],[s,c]]
        self.assertGreater(float(self.sample(self.gap_depth(),rotation=rotation)[3]),0.95)

    def test_old_ssr_accepts_disconnected_screen_depth_jump(self):
        projection=perspective(1.0)
        def projected_depth(z):
            clip=projection@np.array([0.0,0.0,z,1.0],np.float32)
            return float(clip[2]/clip[3]*0.5+0.5)
        depth=np.full((128,128,4),projected_depth(-5.15),np.float32)
        depth[:,51:,:]=projected_depth(-4.95)
        # The ray starts on x=-1 with +X normal, reflects away from that plane,
        # and passes the z=-4.95 crossing before entering that patch's screen
        # domain. It passes z=-5.15 only after leaving the other patch's domain.
        # Check the analytical non-intersection instead of relying only on the
        # texture's appearance: +X reflected ray must miss both patch domains.
        player=np.array([-1.0,0.0,-4.0]);normal=np.array([1.0,0.0,0.0])
        incident=player/np.linalg.norm(player)
        direction=incident-2*np.dot(incident,normal)*normal
        start=player+normal*0.12
        for z,near_patch in [(-4.95,True),(-5.15,False)]:
            distance=(z-start[2])/direction[2]
            point=start+direction*distance
            clip=projection@np.append(point,1.0)
            uv_x=clip[0]/clip[3]*0.5+0.5
            if near_patch:self.assertLess(uv_x,51/128)
            else:self.assertGreater(uv_x,51/128)
        false_hit=self.sample(depth,player=player,normal=normal,trace_mode=1)
        self.assertGreater(float(false_hit[3]),0.25,false_hit)

    def test_old_ssr_reflects_receiver_coplanar_wall_at_grazing_angle(self):
        projection=perspective(1.0)
        uv=(np.arange(128)+0.5)/128
        view_x=(uv-0.5)*2.0/projection[0,0]
        # Exact pixel-centre depths of the receiver's own wall, x=-6. The
        # reflected ray starts at x=-5.88 and travels toward +X, so it can never
        # intersect any part of that wall or a coplanar adjacent diamond block.
        distance=-6.0/np.minimum(view_x,-1e-8)
        valid=(uv<0.5)&(distance>0.05)&(distance<512.0)
        raw=0.5+0.5*(-projection[2,2]+projection[2,3]/distance)
        depth=np.ones((128,128,4),np.float32)
        depth[:,valid,:]=raw[valid][None,:,None]
        false_hit=self.sample(depth,player=(-6.0,0.0,-64.0),normal=(1.0,0.0,0.0),trace_mode=1)
        self.assertGreater(float(false_hit[3]),0.10,false_hit)


if __name__=='__main__':unittest.main()
