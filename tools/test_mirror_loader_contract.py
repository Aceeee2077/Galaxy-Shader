"""Iris loader contracts for capture alpha payload and profile culling gates."""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from build import ROOT,SHADERS,PROFILES,PROFILE_KEYS


JAVA_SOURCE='''
import java.io.StringReader;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import java.util.Properties;
import net.irisshaders.iris.helpers.StringPair;
import net.irisshaders.iris.shaderpack.preprocessor.PropertiesPreprocessor;

public class MirrorLoaderContract {
    public static void main(String[] args) throws Exception {
        String source=Files.readString(Path.of(args[0]));
        for(int mode=0;mode<=3;mode++) {
            String processed=PropertiesPreprocessor.preprocessSource(source,
                List.of(new StringPair("MIRROR_REFLECTIONS",Integer.toString(mode))));
            Properties props=new Properties();
            props.load(new StringReader(processed));
            String expected=mode>=2 ? "false" : "true";
            if(!expected.equals(props.getProperty("shadow.culling")))
                throw new AssertionError("Culling mode "+mode+": "+processed);
            for(String folder:new String[]{"","world0/","world-1/","world1/"}) {
                if(!"off".equals(props.getProperty("alphaTest."+folder+"shadow")))
                    throw new AssertionError("Capture alpha test is not off: "+folder+mode);
            }
            System.out.println("PASS mode="+mode+" culling="+expected+" shadowAlpha=off");
        }
    }
}
'''


class MirrorLoaderContract(unittest.TestCase):
    def test_actual_iris_properties_preprocessor(self):
        java=shutil.which('java')
        direct_java=Path('C:/Program Files/Java/jdk-26.0.2/bin/java.exe')
        if direct_java.is_file():java=str(direct_java)
        iris=ROOT/'tools/.cache/iris-fabric-1.11.2+mc26.2.jar'
        deps=ROOT/'tools/.cache/java-deps'
        if not java or not iris.is_file():
            self.skipTest('Installed Iris JAR and Java are required for loader execution')
        libraries=[iris]
        for pattern in ['jcpp-*.jar','joml-*.jar','fastutil-*.jar','guava-*.jar','slf4j-api-*.jar']:
            matches=sorted(deps.glob(pattern))
            self.assertTrue(matches,f'Missing parser dependency {pattern}')
            libraries.append(matches[-1])
        classpath=os.pathsep.join(map(str,libraries))
        with tempfile.TemporaryDirectory(prefix='mirror-loader-',dir=ROOT/'tools/.cache') as directory:
            source=Path(directory)/'MirrorLoaderContract.java'
            source.write_text(JAVA_SOURCE,encoding='utf-8')
            result=subprocess.run([java,'-cp',classpath,str(source),str(SHADERS/'shaders.properties')],
                cwd=ROOT,capture_output=True,text=True,encoding='utf-8',errors='replace',timeout=40)
            self.assertEqual(result.returncode,0,result.stdout+result.stderr)
            for mode in range(4):self.assertIn(f'PASS mode={mode}',result.stdout)

    def test_every_profile_requests_intended_culling_mode(self):
        mirror_index=PROFILE_KEYS.index('MIRROR_REFLECTIONS')
        for profile,values in PROFILES.items():
            mode=int(values[mirror_index])
            with self.subTest(profile=profile):
                self.assertIn(mode,[0,1,2,3])
                if profile in ['POTATO','LOW','MEDIUM']:self.assertLess(mode,2)
                if profile in ['CINEMATIC','MIRROR']:self.assertEqual(mode,3)

    def test_raw_texture_silhouette_is_still_rejected(self):
        # Once Iris's output-alpha test is disabled, the shader must perform
        # the cutout itself: output alpha now stores validity plus sun-facing.
        source=(SHADERS/'program/shadow.fsh').read_text(encoding='utf-8')
        self.assertIn('if(tex.a<0.1) discard;',source)
        self.assertIn('0.1+0.9*vShadowFacing',source)


if __name__=='__main__':unittest.main()
