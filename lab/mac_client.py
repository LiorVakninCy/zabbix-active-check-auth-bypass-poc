#!/usr/bin/env python3
"""Run the actual unauthenticated PoC client on the authorized Mac over Tailscale.

The server controls the disposable fixture and records its real terminal.
This Mac sends all four plaintext test requests and saves their actual replies.
Uses only Python's standard library; no Zabbix PSK is supplied to this program.
"""
import argparse,os,datetime,getpass,hashlib,http.client,ipaddress,json,pathlib,socket,struct,sys,time,urllib.parse,zipfile

class Lab:
 def __init__(self,host,port,code):
  self.host=host;self.port=port;self.cookie=None;self.origin=f'http://{host}:{port}'
  status,headers,_=self.request('POST','/login',urllib.parse.urlencode({'code':code}).encode(),'application/x-www-form-urlencoded')
  if status!=303:raise RuntimeError('Lab login failed. Check the access code and tailnet connection.')
  self.cookie=headers['set-cookie'].split(';')[0]
 def request(self,method,path,body=None,content_type='application/json'):
  headers={'Origin':self.origin,'Content-Type':content_type}
  if self.cookie:headers['Cookie']=self.cookie
  conn=http.client.HTTPConnection(self.host,self.port,timeout=30)
  conn.request(method,path,body=body,headers=headers)
  r=conn.getresponse();data=r.read();result=(r.status,{k.lower():v for k,v in r.getheaders()},data);conn.close();return result
 def json(self,method,path,body=None):
  status,_,data=self.request(method,path,json.dumps(body).encode() if body is not None else None)
  if status not in (200,202):raise RuntimeError(f'{path}: HTTP {status}: '+data.decode(errors='replace')[:300])
  return json.loads(data)
 def download(self,path,target):
  status,_,data=self.request('GET',path)
  if status!=200:raise RuntimeError(f'Download failed: HTTP {status} {path}')
  target.write_bytes(data);return target

def download_result(lab,run_id,destination):
 destination=destination.expanduser().resolve()/run_id;destination.mkdir(parents=True,exist_ok=True)
 video=lab.download(f'/runs/{run_id}/live-poc.mp4',destination/'live-poc.mp4')
 bundle=lab.download(f'/runs/{run_id}.zip',destination/'evidence.zip')
 with zipfile.ZipFile(bundle) as z:
  manifest=json.loads(z.read(run_id+'/SHA256SUMS.json'))
  for name,expected in manifest['files'].items():
   assert hashlib.sha256(z.read(run_id+'/'+name)).hexdigest()==expected,'Evidence hash mismatch: '+name
  assert hashlib.sha256(video.read_bytes()).hexdigest()==manifest['files']['live-poc.mp4'],'Video hash mismatch'
  for local in destination.glob('mac-*-*.bin'):
   server_name=local.name.removeprefix('mac-')
   assert local.read_bytes()==z.read(run_id+'/'+server_name),'Mac/server bytes differ: '+server_name
 print('\nVerified recording:',video)
 print('Verified evidence: ',bundle)
 print('The MP4 continuously captures the actual lab terminal during this run.')

def send_plaintext(server,port,phase,source_ip,destination):
 body={'request':'active checks','host':phase['host'],'version':'8.2.0','host_metadata':phase['metadata'],'ip':source_ip}
 payload=json.dumps(body).encode();wire=b'ZBXD\x01'+struct.pack('<Q',len(payload))+payload
 with socket.create_connection((server,port),timeout=15) as s:
  assert s.getsockname()[0]==source_ip,'Unexpected source IP; use the authorized Mac and its Tailscale route.'
  s.sendall(wire);reply=b''
  while True:
   chunk=s.recv(65536)
   if not chunk:break
   reply+=chunk
   assert len(reply)<4*1024*1024
 if not reply.startswith(b'ZBXD\x01'):raise RuntimeError('No valid Zabbix reply. Check the Mac IP, TCP port 19051 and the live viewer.')
 result=json.loads(reply[13:]);label=phase['label']
 destination.mkdir(parents=True,exist_ok=True)
 (destination/f'mac-{label}-request.bin').write_bytes(wire)
 (destination/f'mac-{label}-response.bin').write_bytes(reply)
 with (destination/'mac-events.jsonl').open('a') as f:f.write(json.dumps({'utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'label':label,'source_ip':source_ip,'target':f'{server}:{port}','credentials_supplied':False,'request':body,'response':result})+'\n')
 print('\n'+label+' — real request sent from ATTACK_IP; no Zabbix credentials')
 print(json.dumps(result,indent=2),flush=True)
 if label=='02-disclosure':
  assert result.get('response')=='success' and any('LIVE_ONLY_SECRET_' in x.get('key','') for x in result.get('data',[])),'Disclosure was not observed'
  print('OBSERVED: this Mac received the synthetic secret.\n',flush=True)
 else:assert result.get('response')=='failed','Expected rejection control did not reject'

def main():
 parser=argparse.ArgumentParser(description=__doc__)
 parser.add_argument('--server',default=os.environ.get('TARGET_IP'),help='Target Tailscale IP; defaults to TARGET_IP')
 parser.add_argument('--attack-ip',default=os.environ.get('ATTACK_IP'),help='Authorized Mac Tailscale IP; defaults to ATTACK_IP')
 parser.add_argument('--port',type=int,default=18765)
 parser.add_argument('--test-port',type=int,default=19051)
 parser.add_argument('--server-only',action='store_true',help='Use the server-local client instead of sending the requests from this Mac')
 parser.add_argument('--output',type=pathlib.Path,default=pathlib.Path('zabbix-live-recordings'))
 parser.add_argument('--download-last',action='store_true',help='Download a completed recording without starting a new run')
 args=parser.parse_args()
 if not args.server:parser.error('Set TARGET_IP or pass --server.')
 if not args.attack_ip and not (args.server_only or args.download_last):parser.error('Set ATTACK_IP or pass --attack-ip.')
 addr=ipaddress.ip_address(args.server)
 if args.attack_ip:
  attack=ipaddress.ip_address(args.attack_ip)
  if attack.version!=4 or attack not in ipaddress.ip_network('100.64.0.0/10'):parser.error('ATTACK_IP must be the authorized Mac Tailscale IPv4.')
 if addr.version!=4 or addr not in ipaddress.ip_network('100.64.0.0/10'):parser.error('Use the private Tailscale IPv4 address of the prepared lab.')
 with socket.create_connection((args.server,args.port),timeout=10) as s:source_ip=s.getsockname()[0];print('Connected from ATTACK_IP to TARGET_IP')
 if not args.server_only and not args.download_last and source_ip!=args.attack_ip:parser.error('Run this script on the authorized Mac (Tailscale IP ATTACK_IP).')
 print(f'Live viewer: http://TARGET_IP:{args.port}')
 lab=Lab(args.server,args.port,getpass.getpass('Lab access code: '))
 state=lab.json('GET','/status')
 if args.download_last:
  run=next((x for x in state.get('runs',[]) if x.get('ready') and x.get('result',{}).get('disposition')=='confirmed'),None)
  if not run:raise RuntimeError('No confirmed completed run is available yet.')
  return download_result(lab,run['id'],args.output)
 if state.get('running'):raise RuntimeError('A run is already active. Watch it in the viewer or wait until it completes.')
 previous=state.get('run_id');lab.json('POST','/run',{'mode':'local' if args.server_only else 'mac'})
 print('Starting a fresh recording. '+('The test client runs inside the server lab.' if args.server_only else 'This Mac will send the real unauthenticated requests.'))
 deadline=time.monotonic()+1000;last=None;sent=set()
 while time.monotonic()<deadline:
  time.sleep(2);state=lab.json('GET','/status')
  phase=state.get('phase','Waiting')
  if phase!=last:print(phase,flush=True);last=phase
  gate=state.get('await_client')
  if not args.server_only and gate and gate['label'] not in sent:
   destination=args.output.expanduser().resolve()/state['run_id']
   send_plaintext(args.server,args.test_port,gate,source_ip,destination);sent.add(gate['label'])
  if state.get('run_id')!=previous and not state.get('running'):
   if state.get('exit_code')!=0:raise RuntimeError('The run did not confirm the finding; inspect the retained diagnostic evidence in the viewer.')
   return download_result(lab,state['run_id'],args.output)
 raise TimeoutError('Timed out waiting. Check the live viewer; the server may still be recording.')

if __name__=='__main__':
 try:main()
 except (OSError,ValueError,RuntimeError,AssertionError) as e:print('Error:',e,file=sys.stderr);sys.exit(1)
