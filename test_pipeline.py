import json, tempfile, unittest
from pathlib import Path
import pipeline

def fixture():
    return {'schema_version':1,'project_id':'test-only','topic':'Synthetic test only','style':'Test color plates','aspect':'9:16','total_frames':60,'continuity':'Test source only','scenes':[{'id':f'{i:02d}','frames':30,'shot':'wide','camera':'static','lighting':'flat','motion':'none','prompt':'Test color plate only','narration':''} for i in (1,2)]}

class PipelineTests(unittest.TestCase):
    def test_validation_rejects_duplicate(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)/'plan.json'; f=fixture(); f['scenes'][1]['id']='01'; p.write_text(json.dumps(f))
            with self.assertRaises(ValueError): pipeline.load(p)
    def test_export_and_missing(self):
        with tempfile.TemporaryDirectory() as t:
            d=Path(t); p=d/'plan.json'; p.write_text(json.dumps(fixture())); f=pipeline.load(p)
            pipeline.export(f,d/'export'); self.assertTrue((d/'export/prompts.md').is_file()); self.assertEqual(len(pipeline.status(f,d)),2)
            with self.assertRaises(ValueError): pipeline.assemble(f,d,d/'missing.mp4')
    def test_assemble_two_silent_clips(self):
        with tempfile.TemporaryDirectory() as t:
            d=Path(t); p=fixture()
            for i,col in enumerate(('red','blue'),1):
                pipeline.run(['ffmpeg','-v','error','-f','lavfi','-i',f'color=c={col}:s=360x640:r=30:d=1','-c:v','libx264','-threads','2','-pix_fmt','yuv420p',str(d/f'{i:02d}.mp4')])
            result=pipeline.assemble(p,d,d/'output.mp4'); self.assertEqual(result['status'],'verified'); self.assertEqual(result['seconds'],2); self.assertEqual(result['resolution'],'720x1280'); self.assertFalse(result['audio'])
            with self.assertRaises(ValueError): pipeline.assemble(p,d,d/'output.mp4')
if __name__=='__main__': unittest.main()
