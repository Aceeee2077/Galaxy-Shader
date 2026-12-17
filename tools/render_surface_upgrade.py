"""Compare the released surface pipeline to 1.17.0; synthetic images, not gameplay FPS."""
import json
import zipfile
import numpy as np
from PIL import Image, ImageDraw
import render_smoke
from compare_performance import archive_source, TimedRenderer
from build import ROOT, VERSION, shader_digest


def main():
    baseline='Galaxy Shader-1.16.24.zip'
    with zipfile.ZipFile(ROOT/baseline) as archive:
        before=archive_source(archive)
    current=render_smoke.source_for
    renderer=TimedRenderer(960,540)
    caches={'before':{},'after':{}}
    rows=[]
    report={'type':'Synthetic 960x540 GPU comparison; not gameplay or Minecraft FPS',
            'baseline':baseline,'version':VERSION,'shader_sha256':shader_digest(),
            'gpu':renderer.gl.info,'scenarios':{}}
    try:
        for kind in ['day','rain']:
            frames={}; measurements={}
            for variant,source in [('before',before),('after',current)]:
                render_smoke.source_for=source
                renderer.programs=caches[variant]
                renderer.measure=False
                for i in range(4):
                    image,_=renderer.render(kind,time=25.0,preserve_history=i>0)
                frames[variant]=image
                renderer.measure=True; renderer.samples={}
                for i in range(4):
                    renderer.render(kind,time=25.0,preserve_history=True)
                measurements[variant]={stage:float(np.median(values))
                                       for stage,values in renderer.samples.items()}
                renderer.measure=False
            delta=np.abs(np.asarray(frames['after'],float)-np.asarray(frames['before'],float))
            report['scenarios'][kind]={'mean_abs_8bit_difference':float(delta.mean()),
                'max_abs_8bit_difference':float(delta.max()),
                'gpu_ms_by_measured_stage':measurements}
            rows.append((kind,frames))
            print(kind+': '+json.dumps(report['scenarios'][kind]),flush=True)
    finally:
        render_smoke.source_for=current
        renderer.programs={(variant,*key):p for variant,cache in caches.items() for key,p in cache.items()}
        renderer.close()
    sheet=Image.new('RGB',(1280,780),(16,19,24)); draw=ImageDraw.Draw(sheet)
    for row,(kind,frames) in enumerate(rows):
        for col,variant in enumerate(['before','after']):
            sheet.paste(frames[variant].resize((640,360)),(640*col,390*row+30))
            draw.text((640*col+12,390*row+8),
                      'SYNTHETIC GPU / '+kind.upper()+' / '+
                      ('1.16.24' if variant=='before' else VERSION),fill=(235,235,235))
    sheet.save(ROOT/'validation/surface-upgrade-comparison.png')
    (ROOT/'validation/surface-upgrade-report.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')


if __name__=='__main__':main()
