#!/usr/bin/env python3
"""Unprivileged client for the fixed, local synthetic fixture. No PSK input."""
import base64,json,os,socket,struct,sys
metadata=sys.argv[1]
assert len(metadata)<80
assert os.geteuid()==65534,'This test client must run as nobody'
assert not os.access('/work/agent.psk',os.R_OK),'Unprivileged actor can read the PSK file'
body={'request':'active checks','host':'live-victim','version':'8.2.0','host_metadata':metadata,'ip':'127.0.0.1'}
payload=json.dumps(body).encode();wire=b'ZBXD\x01'+struct.pack('<Q',len(payload))+payload
with socket.create_connection(('127.0.0.1',10051),timeout=10) as s:
 s.sendall(wire);reply=b''
 while True:
  b=s.recv(65536)
  if not b:break
  reply+=b
  assert len(reply)<4*1024*1024
assert reply.startswith(b'ZBXD\x01'),repr(reply[:100])
print(json.dumps({'actor_uid':os.geteuid(),'psk_file_readable':False,'request':body,'response':json.loads(reply[13:]),'request_bytes_b64':base64.b64encode(wire).decode(),'response_bytes_b64':base64.b64encode(reply).decode()}))
