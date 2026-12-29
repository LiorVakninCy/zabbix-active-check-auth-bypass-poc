#!/usr/bin/env python3
"""Manage a local-only Zabbix PoC and its private Tailscale screen viewer."""
import argparse,datetime,fcntl,hashlib,hmac,http.cookies,http.server,ipaddress,json,os,pathlib,re,secrets,shutil,signal,socket,subprocess,sys,tarfile,threading,time,urllib.parse,urllib.request,zipfile
ROOT=pathlib.Path(__file__).resolve().parent
sys.dont_write_bytecode=True
PIN='92bf0459aab62b51b964283f7e80a752a1c48398'
SOURCE_SHA='3e0133acecc2c3777d06a3b1857f8a2c5f515f0f1a718b919decbe863ebf2e86'
IMAGE='golang@sha256:6359592445455f2dbe2412bed411336035bc019a50017720d77454ffdd6d0f82'
def now():return datetime.datetime.now(datetime.timezone.utc).isoformat()
def write(path,data):
 temp=path.with_suffix(path.suffix+'.tmp');temp.write_text(json.dumps(data,indent=2)+'\n');temp.replace(path)
def read(path,default=None):
 try:return json.loads(path.read_text())
 except FileNotFoundError:return default
def inventory():
 return {k:sorted(set(subprocess.check_output(['docker']+v,text=True).splitlines())) for k,v in {'containers':['ps','-aq','--no-trunc'],'images':['image','ls','--no-trunc','-q'],'networks':['network','ls','--no-trunc','-q'],'volumes':['volume','ls','-q']}.items()}
def context(work):
 ledger=read(work/'resource-ledger.json');assert ledger,'Run setup first'
 cid=(work/'container-id').read_text().strip()
 data=json.loads(subprocess.check_output(['docker','inspect',cid],text=True))[0]
 assert data['Id']==cid and data['Config']['Labels'].get('reproduction.run')==ledger['run_id'],'Container ownership mismatch'
 return ledger,cid,data
def verify_run(folder):
 manifest=read(folder/'SHA256SUMS.json')
 assert manifest,'Missing completed evidence manifest'
 for name,digest in manifest['files'].items():
  p=(folder/name).resolve();assert p.is_relative_to(folder.resolve()) and not p.is_symlink()
  assert hashlib.sha256(p.read_bytes()).hexdigest()==digest,name
 return manifest
def archive_run(folder):
 manifest=verify_run(folder);target=folder.with_suffix('.zip')
 with zipfile.ZipFile(target,'w',zipfile.ZIP_DEFLATED) as z:
  for name in sorted(manifest['files']):z.write(folder/name,folder.name+'/'+name)
  z.write(folder/'SHA256SUMS.json',folder.name+'/SHA256SUMS.json')
 with zipfile.ZipFile(target) as z:
  assert z.testzip() is None
  for name,digest in manifest['files'].items():assert hashlib.sha256(z.read(folder.name+'/'+name)).hexdigest()==digest
 return target
def setup(args):
 work=args.work;work.mkdir(parents=True,exist_ok=True);(ROOT/'build').mkdir(exist_ok=True)
 if not (work/'baseline.json').exists():
  base=inventory();base.update(created_utc=now(),run_id='zbx-live-'+datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%SZ'))
  write(work/'baseline.json',base)
  write(work/'resource-ledger.json',{'run_id':base['run_id'],'scratch_root':str(work),'retained_root':str(ROOT),'resources':[],'retained_for_user_access':True})
 ledger=read(work/'resource-ledger.json')
 archive=work/'source.tar.gz'
 if not archive.exists():
  print('Downloading pinned Zabbix source...',flush=True)
  urllib.request.urlretrieve('https://codeload.github.com/zabbix/zabbix/tar.gz/'+PIN,archive)
 assert hashlib.sha256(archive.read_bytes()).hexdigest()==SOURCE_SHA,'Source digest mismatch'
 if not (work/'src/configure.ac').exists():
  (work/'src').mkdir(exist_ok=True)
  with tarfile.open(archive) as t:
   prefix=t.getmembers()[0].name+'/'
   for m in t.getmembers():
    if m.name.startswith(prefix):m.name=m.name[len(prefix):];t.extract(m,work/'src',filter='data')
 (work/'state').mkdir(exist_ok=True)
 if not (work/'container-id').exists():
  with (ROOT/'build/pull.log').open('w') as log:subprocess.run(['docker','pull',IMAGE],stdout=log,stderr=subprocess.STDOUT,check=True)
  argv=['docker','create','--name',ledger['run_id'],'--label','reproduction.run='+ledger['run_id'],'--memory','4g','--memory-swap','4g','--cpus','4','--pids-limit','768','--shm-size','256m','--mount',f'type=bind,src={work}/state,dst=/work','--mount',f'type=bind,src={work}/src,dst=/src','--mount',f'type=bind,src={ROOT},dst=/lab,readonly','--mount',f'type=bind,src={ROOT},dst=/evidence',IMAGE,'sleep','infinity']
  cid=subprocess.check_output(argv,text=True).strip();(work/'container-id').write_text(cid+'\n')
  ledger['resources']=[{'type':'container','id':cid,'name':ledger['run_id']},{'type':'image-reference','reference':IMAGE}];write(work/'resource-ledger.json',ledger)
  subprocess.run(['docker','start',cid],check=True)
 ledger,cid,data=context(work)
 if not (work/'state/build-complete').exists():
  print('Building server, real agent and screen recorder; see build/build.log.',flush=True)
  with (ROOT/'build/build.log').open('w') as log:subprocess.run(['docker','exec',cid,'bash','/lab/build.sh'],stdout=log,stderr=subprocess.STDOUT,check=True)
 for network in data['NetworkSettings']['Networks']:
  subprocess.run(['docker','network','disconnect',network,cid],check=True)
 _,_,data=context(work);assert not data['NetworkSettings']['Networks']
 if not (work/'access.json').exists():
  write(work/'access.json',{'code':secrets.token_urlsafe(18),'session':secrets.token_urlsafe(32)});os.chmod(work/'access.json',0o600)
 write(work/'status.json',{'running':False,'phase':'Ready','updated_utc':now()})
 print('Lab ready. Application container has no external network attachments.')
def record(work,mode='local'):
 assert mode in ['local','mac']
 ledger,cid,data=context(work);assert not data['NetworkSettings']['Networks'],'Disconnect build network before running'
 (ROOT/'runs').mkdir(exist_ok=True)
 with (work/'record.lock').open('w') as lock:
  fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
  name='live-'+datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%SZ')+'-'+secrets.token_hex(3)
  state={'running':True,'phase':'Preparing a fresh database and recording','run_id':name,'client_mode':mode,'started_utc':now()};write(work/'status.json',state)
  try:
   with (ROOT/'runs'/f'{name}.controller.log').open('w') as log:
    exec_env=['-e','ATTACK_IP='+os.environ['ATTACK_IP'],'-e','TARGET_IP='+os.environ['TARGET_IP']] if mode=='mac' else []
    p=subprocess.run(['docker','exec']+exec_env+[cid,'python3','/lab/record_run.py',name,mode],stdout=log,stderr=subprocess.STDOUT,timeout=1000 if mode=='mac' else 420)
   folder=ROOT/'runs'/name
   state.update(running=False,phase='Complete' if p.returncode==0 else 'Run failed; diagnostic evidence retained',exit_code=p.returncode,result=read(folder/'result.json',{}),finished_utc=now())
   if (folder/'SHA256SUMS.json').exists():archive_run(folder);state['download_ready']=True
   write(work/'status.json',state)
   print(json.dumps(state),flush=True);return p.returncode
  except Exception as e:
   state.update(running=False,phase='Run interrupted',error=str(e),finished_utc=now());write(work/'status.json',state);raise
def serve(args):
 work=args.work;_,cid,_=context(work)
 ip=ipaddress.ip_address(args.bind)
 assert ip.is_loopback or (ip.version==4 and ip in ipaddress.ip_network('100.64.0.0/10')),'Bind only to loopback or a Tailscale address'
 access=read(work/'access.json');assert access,'Run setup first'
 os.environ['TARGET_IP']=args.bind
 expected_host=f'{args.bind}:{args.port}'
 from mac_relay import start_relay,MAC_IP,PORT
 relay=start_relay(args.bind,work,ROOT,cid)
 frame_lock=threading.Lock();run_lock=threading.Lock();frame_cache={'time':0,'data':b'','run_id':None}
 def live_state():
  state=read(work/'status.json',{'running':False,'phase':'Ready'})
  folder=ROOT/'runs'/state['run_id'] if state.get('run_id') else None
  state['capture_complete']=bool(folder and (folder/'recording.json').exists())
  state['capture_active']=bool(state.get('running') and folder and (folder/'recording-started').exists() and not state['capture_complete'])
  return state
 def worker(mode):
  try:record(work,mode)
  except Exception as e:print('Recording error:',str(e),flush=True)
  finally:run_lock.release()
 class Handler(http.server.BaseHTTPRequestHandler):
  server_version='PrivateLab'
  def log_message(self,*a):pass
  def auth(self):
   try:
    c=http.cookies.SimpleCookie(self.headers.get('Cookie',''));v=c.get('lab_session')
    return bool(v and hmac.compare_digest(v.value,access['session']))
   except Exception:return False
  def send(self,data,ctype='text/html; charset=utf-8',code=200,extra=None):
   if isinstance(data,str):data=data.encode()
   self.send_response(code);self.send_header('Content-Type',ctype);self.send_header('Content-Length',str(len(data)))
   for k,v in {'Cache-Control':'no-store','X-Content-Type-Options':'nosniff','X-Frame-Options':'DENY','Referrer-Policy':'same-origin','Content-Security-Policy':"default-src 'self'; style-src 'self' 'unsafe-inline'; script-src 'self' 'unsafe-inline'; img-src 'self' data:"}.items():self.send_header(k,v)
   for k,v in (extra or {}).items():self.send_header(k,v)
   self.end_headers()
   try:self.wfile.write(data)
   except (BrokenPipeError,ConnectionResetError):pass
  def host_ok(self):return self.headers.get('Host')==expected_host
  def do_GET(self):
   if not self.host_ok():return self.send('Host not allowed',code=403)
   path=urllib.parse.urlsplit(self.path).path
   if not self.auth():
    if path in ['/', '/login']:return self.send((ROOT/'login.html').read_text())
    return self.send('Login required',code=401)
   if path=='/':return self.send((ROOT/'viewer.html').read_text())
   if path=='/login':return self.send('',code=303,extra={'Location':'/'})
   if path=='/mac-client.py':return self.send((ROOT/'mac_client.py').read_bytes(),'text/plain; charset=utf-8',extra={'Content-Disposition':'attachment; filename="mac_client.py"'})
   if path=='/status':
    state=live_state()
    state['runs']=[{'id':p.name,'ready':(p/'SHA256SUMS.json').exists(),'result':read(p/'result.json',{})} for p in sorted((ROOT/'runs').glob('live-*'),reverse=True) if p.is_dir()][:12]
    state['await_client']=read(ROOT/'runs'/state['run_id']/'await-client.json') if state.get('running') and state.get('client_mode')=='mac' else None
    if state['capture_active']:state['phase']='Live test recording'
    elif state.get('running') and state['capture_complete']:state['phase']='Saving recording'
    if state.get('await_client'):state['phase']='Waiting for Mac: '+state['await_client']['label']
    return self.send(json.dumps(state),'application/json')
   if path=='/frame.jpg':
    with frame_lock:
     state=live_state();requested_run=urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query).get('run',[''])[0]
     if not state['capture_active'] or requested_run!=state.get('run_id'):
      frame_cache.update(time=0,data=b'',run_id=None)
      return self.send(b'','image/jpeg',204)
     if frame_cache['run_id']!=requested_run:frame_cache.update(time=0,data=b'',run_id=requested_run)
     if time.monotonic()-frame_cache['time']>1:
      try:
       p=subprocess.run(['docker','exec',cid,'python3','/lab/frame.py'],capture_output=True,timeout=8)
       if p.returncode==0:frame_cache.update(time=time.monotonic(),data=p.stdout)
      except subprocess.TimeoutExpired:pass
     if frame_cache['data']:return self.send(frame_cache['data'],'image/jpeg')
     return self.send('The screen will appear when a recording starts.',code=503)
   match=re.fullmatch(r'/runs/(live-\d{8}T\d{6}Z-[a-f0-9]{6})/(live-poc\.mp4|proof-frame\.png|result\.json|events\.jsonl|recording\.json|terminal\.ansi|SHA256SUMS\.json)',path)
   zipmatch=re.fullmatch(r'/runs/(live-\d{8}T\d{6}Z-[a-f0-9]{6})\.zip',path)
   if match:p=ROOT/'runs'/match[1]/match[2]
   elif zipmatch:p=ROOT/'runs'/(zipmatch[1]+'.zip')
   else:return self.send('Not found',code=404)
   if not p.is_file():return self.send('Not ready',code=404)
   data=p.read_bytes();typ={'.mp4':'video/mp4','.png':'image/png','.zip':'application/zip','.json':'application/json'}.get(p.suffix,'text/plain; charset=utf-8')
   extra={}
   if p.suffix=='.zip':extra['Content-Disposition']='attachment; filename="'+p.name+'"'
   if self.headers.get('Range'):
    r=re.fullmatch(r'bytes=(\d+)-(\d*)',self.headers['Range'])
    if not r:return self.send('Invalid range',code=416)
    start=int(r[1]);end=min(int(r[2]) if r[2] else len(data)-1,len(data)-1)
    if start>end:return self.send('Invalid range',code=416)
    extra['Content-Range']=f'bytes {start}-{end}/{len(data)}';return self.send(data[start:end+1],typ,206,extra)
   return self.send(data,typ,extra=extra)
  def do_POST(self):
   if not self.host_ok() or self.headers.get('Origin')!='http://'+expected_host:return self.send('Origin not allowed',code=403)
   try:n=int(self.headers.get('Content-Length','0'))
   except ValueError:return self.send('Invalid length',code=400)
   if n>2048 or n<0:return self.send('Too large',code=413)
   body=self.rfile.read(n)
   if self.path=='/login':
    submitted=urllib.parse.parse_qs(body.decode()).get('code',[''])[0]
    if hmac.compare_digest(submitted,access['code']):return self.send('',code=303,extra={'Location':'/','Set-Cookie':'lab_session='+access['session']+'; HttpOnly; SameSite=Strict; Path=/'})
    time.sleep(.5);return self.send('Incorrect access code',code=403)
   if not self.auth():return self.send('Login required',code=401)
   if self.path=='/run':
    try:mode=json.loads(body or b'{}').get('mode','local')
    except (ValueError,AttributeError):return self.send('Invalid request',code=400)
    if mode not in ['local','mac']:return self.send('Invalid mode',code=400)
    if read(work/'status.json',{}).get('running') or not run_lock.acquire(False):return self.send('A recording is already running',code=409)
    threading.Thread(target=worker,args=(mode,),daemon=True).start();return self.send('{"started":true}','application/json',202)
   return self.send('Not found',code=404)
 server=http.server.ThreadingHTTPServer((args.bind,args.port),Handler);server.daemon_threads=True
 write(work/'server.json',{'pid':os.getpid(),'bind':args.bind,'port':args.port,'url':'http://'+expected_host,'mac_client_ip':MAC_IP,'tcp_relay_port':PORT,'started_utc':now(),'script':str(pathlib.Path(__file__).resolve())})
 print('Private viewer: http://'+expected_host,flush=True)
 server.serve_forever()
def cleanup(work):
 with (work/'record.lock').open('a') as lock:
  try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
  except BlockingIOError:raise SystemExit('A recording is running. Let it finish before cleanup.')
  ledger,cid,_=context(work)
  for folder in (ROOT/'runs').glob('live-*'):
   if folder.is_dir() and (folder/'SHA256SUMS.json').exists():archive_run(folder)
  server=read(work/'server.json')
  if server:
   try:
    cmd=pathlib.Path(f"/proc/{server['pid']}/cmdline").read_bytes()
    if str(ROOT/'lab.py').encode() in cmd and b'serve' in cmd:os.kill(server['pid'],signal.SIGTERM)
   except (FileNotFoundError,ProcessLookupError):pass
  subprocess.run(['docker','rm','-f',cid],check=True)
  base=read(work/'baseline.json');image_removed=False
  try:
   iid=subprocess.check_output(['docker','image','inspect',IMAGE,'--format','{{.Id}}'],text=True).strip()
   users=subprocess.check_output(['docker','ps','-aq','--filter','ancestor='+iid],text=True).strip()
   if iid not in base['images'] and not users:subprocess.run(['docker','image','rm',IMAGE],check=True);image_removed=True
  except subprocess.CalledProcessError:pass
  final=inventory();assert cid not in final['containers']
  assert set(base['containers']).issubset(final['containers']),'A baseline container changed; inspect separately'
  assert work.resolve()==pathlib.Path(ledger['scratch_root']).resolve() and not work.is_symlink() and not ROOT.is_relative_to(work)
  receipt={'completed_utc':now(),'container_removed':cid,'image_reference_removed':image_removed,'recordings_preserved':str(ROOT/'runs'),'scratch_removed':str(work),'baseline_containers_preserved':True}
  shutil.rmtree(work);write(ROOT/'cleanup-receipt.json',receipt);print(json.dumps(receipt))
def main():
 parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('command',choices=['setup','record','serve','status','access','cleanup'])
 parser.add_argument('--work',type=pathlib.Path,default=ROOT.parent.parent/'work/zabbix-live-lab');parser.add_argument('--bind',default=os.environ.get('TARGET_IP','127.0.0.1'));parser.add_argument('--port',type=int,default=18765)
 parser.add_argument('--mode',choices=['local','mac'],default='local')
 args=parser.parse_args();args.work=args.work.resolve()
 if args.command=='setup':setup(args)
 elif args.command=='record':sys.exit(record(args.work,args.mode))
 elif args.command=='serve':serve(args)
 elif args.command=='cleanup':cleanup(args.work)
 elif args.command=='access':print(json.dumps({'server':read(args.work/'server.json'),'code':read(args.work/'access.json')['code']},indent=2))
 else:print(json.dumps({'status':read(args.work/'status.json'),'server':read(args.work/'server.json')},indent=2))
if __name__=='__main__':main()
