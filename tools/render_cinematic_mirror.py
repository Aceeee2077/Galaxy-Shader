"""Labeled synthetic engineering preview of real planar mirror rasterization."""
import json
import numpy as np
from PIL import Image,ImageDraw
from build import ROOT,shader_digest
from test_planar_deferred import PlanarDeferredFixture


def main():
    f=PlanarDeferredFixture(640,480)
    frames=[]; metrics={}
    try:
        f.capture()
        primary=f.primary_image()
        metrics['primary_actor_pixels']=int((primary[:,:,3]>0.5).sum())
        frames.append(('PRIMARY CAMERA','Actor behind camera: no visible actor',primary))
        for title,subtitle,args in [
            ('REFLECTED CAMERA / A','Actual textured geometry, current pose',dict(x=-0.16,phase=-0.35)),
            ('REFLECTED CAMERA / B','Actor moved; arms changed pose',dict(x=0.16,phase=0.35)),
            ('DEPTH OCCLUSION','Nearer green wall hides the actor',dict(occluder=True))]:
            f.capture(**args)
            gbuffer=f.diamond_gbuffer()
            frame=f.compose()
            frame[:,:,3]=(gbuffer[3][:,:,3]>0.5).astype(np.float32)
            frames.append((title,subtitle,frame))
            metrics[title.lower().replace(' / ','_').replace(' ','_')+'_pixels']=int((frame[:,:,3]>0.5).sum())
    finally:f.close()
    sheet=Image.new('RGB',(1280,426),(12,16,23));draw=ImageDraw.Draw(sheet)
    draw.text((20,12),'SYNTHETIC GPU FIXTURE - actual shadow VS / GS / FS -> diamond terrain G-buffer -> deferred mirror',fill=(230,235,242))
    draw.text((20,30),'Block actor is a pipeline stand-in. This is not a Minecraft screenshot or in-game player-skin acceptance.',fill=(157,174,190))
    for i,(title,subtitle,frame) in enumerate(frames):
        rgb=np.maximum(frame[:,:,:3],0.0)
        # Display conversion only. Tests operate on untouched linear HDR data.
        rgb=np.power(rgb/(1.0+rgb),1.0/2.2)
        rgb=np.where((frame[:,:,3]>0.05)[:,:,None],rgb,np.array([0.035,0.045,0.06]))
        image=Image.fromarray(np.uint8(np.clip(rgb[::-1],0,1)*255))
        image=image.crop((210,130,430,350)).resize((300,300),Image.Resampling.NEAREST)
        x=i*320+10;sheet.paste(image,(x,74))
        draw.rectangle((x+45,74+45,x+255,74+255),outline=(66,173,190),width=2)
        draw.text((x+4,54),title,fill=(226,238,246))
        draw.text((x+4,386),subtitle,fill=(160,180,195))
    output=ROOT/'validation';output.mkdir(exist_ok=True)
    path=output/'cinematic-planar-mirror.png';sheet.save(path)
    report={'type':'Synthetic engineering fixture; not Minecraft gameplay',
            'pipeline':'Actual shipped shadow vertex/geometry/fragment stages -> diamond terrain G-buffer -> deferred composition',
            'shader_sha256':shader_digest(),'metrics':metrics,'image':str(path)}
    (output/'cinematic-planar-mirror-report.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(report),flush=True)


if __name__=='__main__':main()
