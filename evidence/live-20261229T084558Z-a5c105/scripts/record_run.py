#!/usr/bin/env python3
"""Run and record a fresh PoC using Xvfb, xterm and FFmpeg x11grab."""
import datetime,fcntl,hashlib,json,os,pathlib,re,shlex,shutil,signal,subprocess,sys,time

name=sys.argv[1]
mode=sys.argv[2] if len(sys.argv)>2 else 'local'
assert mode in ['local','mac']
assert re.fullmatch(r'live-\d{8}T\d{6}Z-[a-f0-9]{6}',name)
execution_lock=pathlib.Path('/work/record.lock').open('w')
fcntl.flock(execution_lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
out=pathlib.Path('/evidence/runs')/name
out.mkdir(parents=True,exist_ok=False)
(out/'scripts').mkdir()
for filename in ['live_poc.py','plaintext_client.py','tcp_relay.py','mac_relay.py','mac_client.py','lab.py','record_run.py','reset.sh','frame.py']:
 shutil.copyfile(pathlib.Path('/lab')/filename,out/'scripts'/filename)
shutil.copyfile('/lab/provenance.json',out/'provenance.json')
def now():return datetime.datetime.now(datetime.timezone.utc).isoformat()
def run(argv,log):
 with (out/log).open('w') as f:r=subprocess.run(argv,stdout=f,stderr=subprocess.STDOUT)
 if r.returncode:raise RuntimeError(f'{argv[0]} failed with {r.returncode}; see {log}')
 return r
meta={'run_id':name,'client_mode':mode,'started_utc':now(),'source_commit':'92bf0459aab62b51b964283f7e80a752a1c48398','capture':'Continuous live X11 framebuffer capture; no saved-output playback, cuts, or regenerated frames.','synthetic_data':True}
rec=None;term=None
try:
 run(['sha256sum','/src/src/zabbix_server/zabbix_server','/src/src/zabbix_agent/zabbix_agentd'],'runtime-binaries.sha256')
 run(['bash',str(out/'scripts/reset.sh')],'reset.log')
 if not pathlib.Path('/tmp/.X11-unix/X99').exists():
  xvfb=subprocess.Popen(['Xvfb',':99','-screen','0','1920x1080x24','-nolisten','tcp','-ac'],stdout=pathlib.Path('/work/xvfb.log').open('a'),stderr=subprocess.STDOUT,start_new_session=True)
  pathlib.Path('/work/xvfb.pid').write_text(str(xvfb.pid)+'\n')
  for _ in range(50):
   if pathlib.Path('/tmp/.X11-unix/X99').exists():break
   if xvfb.poll() is not None:raise RuntimeError('Xvfb failed')
   time.sleep(.1)
 pathlib.Path('/work/zabbix_agentd.log').write_text('')
 env={**os.environ,'DISPLAY':':99','LANG':'C.UTF-8','TERM':'xterm-256color'}
 command=shlex.join(['python3','-u',str(out/'scripts/live_poc.py'),str(out),mode])
 command+='; status=$?; printf \'%s\\n\' "$status" > '+shlex.quote(str(out/'test-exit-code'))+'; exit "$status"'
 term_argv=['xterm','-title','Zabbix live PoC - actual execution','-fa','DejaVu Sans Mono','-fs','18','-geometry','118x34+22+22','-bg','#09121e','-fg','#edf4fc','-b','15','+sb','-e','script','-q','-e','-f','--log-out',str(out/'terminal.ansi'),'--log-timing',str(out/'terminal.timing'),'-c',command]
 meta['terminal_argv']=term_argv
 term=subprocess.Popen(term_argv,env=env,stdout=(out/'xterm.log').open('w'),stderr=subprocess.STDOUT,start_new_session=True)
 time.sleep(1)
 assert term.poll() is None,'xterm exited before recording'
 record_argv=['ffmpeg','-hide_banner','-y','-f','x11grab','-framerate','15','-video_size','1920x1080','-draw_mouse','0','-i',':99.0','-c:v','libx264','-preset','veryfast','-crf','20','-threads','2','-pix_fmt','yuv420p','-movflags','+faststart','-an',str(out/'live-poc.mp4')]
 meta['recorder_argv']=record_argv;meta['capture_started_utc']=now()
 rec=subprocess.Popen(record_argv,stdout=(out/'recorder.log').open('w'),stderr=subprocess.STDOUT,start_new_session=True)
 time.sleep(1)
 assert rec.poll() is None,'FFmpeg exited before execution'
 (out/'recording-started').write_text(now()+'\n')
 meta['test_released_utc']=now()
 meta['xterm_exit_code']=term.wait(timeout=720 if mode=='mac' else 240)
finally:
 if term and term.poll() is None:
  os.killpg(term.pid,signal.SIGTERM)
  try:term.wait(5)
  except subprocess.TimeoutExpired:os.killpg(term.pid,signal.SIGKILL);term.wait()
 if rec and rec.poll() is None:
  rec.send_signal(signal.SIGINT)
  try:rec.wait(30)
  except subprocess.TimeoutExpired:rec.kill();rec.wait()
 meta['capture_ended_utc']=now()
 meta['recorder_exit_code']=rec.returncode if rec else None
 for src in ['zabbix_server.log','zabbix_agentd.log','php-server.log','zabbix_server.conf','zabbix_agentd.conf']:
  p=pathlib.Path('/work')/src
  if p.exists():shutil.copyfile(p,out/src)
 (out/'recording.json').write_text(json.dumps(meta,indent=2)+'\n')

transcript=(out/'terminal.ansi').read_text(errors='replace')
codes=re.findall(r'COMMAND_EXIT_CODE="(\d+)"',transcript)
meta['test_exit_code']=int((out/'test-exit-code').read_text()) if (out/'test-exit-code').exists() else (int(codes[-1]) if codes else None)
probe=subprocess.run(['ffprobe','-v','error','-show_entries','format=duration,size:stream=codec_name,width,height,avg_frame_rate','-of','json',str(out/'live-poc.mp4')],capture_output=True,text=True,check=True)
(out/'media.json').write_text(probe.stdout)
run(['ffmpeg','-v','error','-i',str(out/'live-poc.mp4'),'-f','null','-'],'decode-check.log')
meta['full_video_decode_exit_code']=0
records=[json.loads(line) for line in (out/'events.jsonl').read_text().splitlines()]
begin=next((x['elapsed_seconds'] for x in records if x['kind']=='begin'),0)
leak=next((x['elapsed_seconds'] for x in records if x.get('label')=='02-disclosure'),begin+10)
run(['ffmpeg','-v','error','-ss',str(max(0,leak-begin+3)),'-i',str(out/'live-poc.mp4'),'-frames:v','1',str(out/'proof-frame.png')],'frame-check.log')
meta['completed_utc']=now()
(out/'recording.json').write_text(json.dumps(meta,indent=2)+'\n')
manifest={str(p.relative_to(out)):hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(out.rglob('*')) if p.is_file() and p.name!='SHA256SUMS.json'}
(out/'SHA256SUMS.json').write_text(json.dumps({'algorithm':'SHA-256','files':manifest},indent=2)+'\n')
assert all(hashlib.sha256((out/p).read_bytes()).hexdigest()==h for p,h in manifest.items())
result=json.loads((out/'result.json').read_text())
print(json.dumps({'run_id':name,'result':result,'recording':meta}),flush=True)
sys.exit(0 if result.get('disposition')=='confirmed' and meta['test_exit_code']==0 else 1)
