#!/usr/bin/env python3
"""Labs production project validator, prompt exporter and offline video assembler."""
import argparse, json, re, subprocess, tempfile, sys, shutil
from pathlib import Path

ID = re.compile(r'^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$')

def load(path):
    p = json.loads(Path(path).read_text(encoding='utf-8'))
    if not isinstance(p, dict) or p.get('schema_version') != 1: raise ValueError('schema_version must be 1')
    if not ID.fullmatch(p.get('project_id','')): raise ValueError('Invalid project_id')
    if not str(p.get('topic','')).strip() or not str(p.get('style','')).strip(): raise ValueError('Missing topic/style')
    if p.get('aspect') not in ('9:16','16:9'): raise ValueError('aspect must be 9:16 or 16:9')
    scenes = p.get('scenes')
    if not isinstance(scenes,list) or not scenes: raise ValueError('No scenes')
    seen = set(); count = 0
    for s in scenes:
        sid = s.get('id','')
        if not ID.fullmatch(sid) or sid in seen: raise ValueError('Invalid/duplicate scene ID: '+str(sid))
        seen.add(sid)
        n = s.get('frames')
        if type(n) is not int or not 1 <= n <= 1800: raise ValueError('frames must be 1–1800 at 30 fps')
        count += n
        for key in ('shot','camera','lighting','motion','prompt'):
            if not isinstance(s.get(key),str) or not s[key].strip(): raise ValueError(f'{sid}: missing {key}')
        if not isinstance(s.get('narration'),str): raise ValueError(f'{sid}: narration must be text (may be empty)')
    if count != p.get('total_frames'): raise ValueError(f'Target total_frames differs from scene sum: {count}')
    return p

def run(args):
    try: return subprocess.run(args, check=True, capture_output=True, text=True)
    except subprocess.CalledProcessError as e: raise RuntimeError(e.stderr[-3000:]) from e

def probe(path):
    return json.loads(run(['ffprobe','-v','error','-show_streams','-show_format','-of','json',str(path)]).stdout)

def clipinfo(path):
    d=probe(path); v=next((s for s in d['streams'] if s['codec_type']=='video'), None)
    if not v: raise ValueError(f'No video: {path}')
    return v, float(v.get('duration') or d['format']['duration'])

def status(p, directory):
    results=[]
    for s in p['scenes']:
        path=directory/(s['id']+'.mp4')
        if not path.is_file(): results.append({'id':s['id'],'status':'missing'}); continue
        try:
            v, duration=clipinfo(path)
            ok=duration+0.05 >= s['frames']/30
            results.append({'id':s['id'],'status':'available' if ok else 'too_short','duration':round(duration,3),'size':f"{v['width']}x{v['height']}"})
        except (ValueError,RuntimeError,KeyError) as e: results.append({'id':s['id'],'status':'invalid','error':str(e)[:150]})
    return results

def export(p, dest):
    dest.mkdir(parents=True,exist_ok=True)
    paths=[dest/'prompts.md',dest/'narration.txt',dest/'edit-list.json']
    if any(x.exists() for x in paths): raise ValueError('Exports already exist; choose a new directory')
    md=[f"# {p['topic']} — {p['style']}",f"{p['aspect']} · 30 fps · {p['total_frames']/30:g} seconds",f"Continuity: {p.get('continuity','')}\n"]
    pos=0; edit=[]; narration=[]
    for s in p['scenes']:
        end=pos+s['frames']; md += [f"## {s['id']} | {pos/30:.2f}–{end/30:.2f}s",f"Shot: {s['shot']} | Camera: {s['camera']} | Lighting: {s['lighting']} | Motion: {s['motion']}",s['prompt'],f"Narration: {s['narration']}\n"]
        edit.append({'id':s['id'],'file':s['id']+'.mp4','start_frame':pos,'end_frame':end,'frames':s['frames']}); pos=end
        if s['narration']: narration.append(s['narration'])
    paths[0].write_text('\n\n'.join(md),encoding='utf-8'); paths[1].write_text('\n'.join(narration),encoding='utf-8'); paths[2].write_text(json.dumps(edit,indent=2),encoding='utf-8')

def assemble(p, clips, output, narration=None, allow_pad=False):
    if output.exists(): raise ValueError('Output exists; choose a new filename')
    report=status(p,clips)
    if any(r['status']!='available' for r in report): raise ValueError('Missing/invalid/short clips: '+json.dumps(report))
    w,h=(720,1280) if p['aspect']=='9:16' else (1280,720)
    duration=p['total_frames']/30
    if narration:
        data=probe(narration); a=next((s for s in data['streams'] if s['codec_type']=='audio'),None)
        if not a: raise ValueError('Narration has no audio stream')
        ad=float(a.get('duration') or data['format']['duration'])
        if ad>duration+0.04: raise ValueError('Narration longer than video; retime project first, do not cut words')
    output.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='labs-', dir=output.parent) as tmp:
        tmp=Path(tmp); files=[]
        for i,s in enumerate(p['scenes']):
            src=clips/(s['id']+'.mp4'); v,_=clipinfo(src)
            ratio=v['width']/v['height']
            if abs(ratio/(w/h)-1)>0.035 and not allow_pad: raise ValueError(f"{s['id']}: aspect mismatch; re-render or use --allow-pad explicitly")
            dst=tmp/f'{i:04d}.mp4'; files.append(dst)
            vf=f'scale={w}:{h}:force_original_aspect_ratio=decrease:force_divisible_by=2,pad={w}:{h}:(ow-iw)/2:(oh-ih)/2,setsar=1,fps=30,format=yuv420p'
            run(['ffmpeg','-v','error','-i',str(src),'-an','-vf',vf,'-frames:v',str(s['frames']),'-c:v','libx264','-preset','veryfast','-crf','20','-threads','2','-y',str(dst)])
        listing=tmp/'concat.txt'; listing.write_text(''.join(f"file '{x.name}'\n" for x in files))
        base=tmp/'base.mp4'; run(['ffmpeg','-v','error','-f','concat','-safe','1','-i',str(listing),'-c','copy','-y',str(base)])
        final=tmp/'final.mp4'
        if narration: run(['ffmpeg','-v','error','-i',str(base),'-i',str(narration),'-map','0:v:0','-map','1:a:0','-c:v','copy','-af','apad','-t',f'{duration:.6f}','-c:a','aac','-b:a','160k','-movflags','+faststart','-y',str(final)])
        else: run(['ffmpeg','-v','error','-i',str(base),'-c','copy','-movflags','+faststart','-y',str(final)])
        v,actual=clipinfo(final); audio=any(s['codec_type']=='audio' for s in probe(final)['streams'])
        if (v['width'],v['height'])!=(w,h) or v.get('avg_frame_rate')!='30/1' or abs(actual-duration)>0.10 or audio!=bool(narration): raise ValueError('Output verification failed')
        run(['ffmpeg','-v','error','-i',str(final),'-f','null','-'])
        shutil.move(str(final),str(output))
    return {'output':str(output),'seconds':round(actual,3),'resolution':f'{w}x{h}','fps':30,'audio':audio,'status':'verified'}

def main():
    ap=argparse.ArgumentParser(description=__doc__); sp=ap.add_subparsers(dest='cmd',required=True)
    v=sp.add_parser('validate'); v.add_argument('project')
    e=sp.add_parser('export'); e.add_argument('project'); e.add_argument('directory',type=Path)
    s=sp.add_parser('status'); s.add_argument('project'); s.add_argument('clips',type=Path)
    a=sp.add_parser('assemble'); a.add_argument('project'); a.add_argument('clips',type=Path); a.add_argument('output',type=Path); a.add_argument('--narration',type=Path); a.add_argument('--allow-pad',action='store_true')
    args=ap.parse_args()
    try:
        p=load(args.project)
        if args.cmd=='validate': print(json.dumps({'status':'valid','scenes':len(p['scenes']),'seconds':p['total_frames']/30}))
        elif args.cmd=='export': export(p,args.directory); print('Exported prompts, narration text and edit list')
        elif args.cmd=='status': print(json.dumps(status(p,args.clips),indent=2))
        elif args.cmd=='assemble': print(json.dumps(assemble(p,args.clips,args.output,args.narration,args.allow_pad),indent=2))
    except (ValueError,RuntimeError,OSError,KeyError,TypeError) as exc: print(f'ERROR: {exc}',file=sys.stderr); return 1
    return 0
if __name__=='__main__': raise SystemExit(main())
