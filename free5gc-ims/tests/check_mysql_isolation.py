#!/usr/bin/env python3
"""Run explicitly on the local Docker host: python tests/check_mysql_isolation.py."""
import subprocess as sp,pathlib,yaml
r=pathlib.Path(__file__).resolve().parents[1]
def run(*a,check=True):return sp.run(list(a),text=True,capture_output=True,check=check,timeout=300)
def docker(*a,check=True):return run('docker',*a,check=check)
import os,time,tempfile
network='ims-check-'+str(os.getpid())
database=network+'-mysql'
# This test uses only isolated local Docker networks; it publishes no host ports.
docker('network','create',network)
socket_volume=network+'-socket'
docker('volume','create',socket_volume)
try:
 docker('run','-d','--name',database,'--network',network,'--tmpfs','/var/lib/mysql:rw,size=1g','--mount','source='+socket_volume+',target=/var/run/mysqld','-e','MYSQL_ROOT_PASSWORD=local-test-root','mysql:8.0.40','--mysqlx=OFF')
 deadline=time.monotonic()+240
 while docker('exec','-e','MYSQL_PWD=local-test-root',database,'mysql','-u','root','-e','SELECT 1',check=False).returncode:
  if time.monotonic()>deadline:raise TimeoutError('Isolated MySQL startup')
  time.sleep(2)
 command=yaml.safe_load((r/'core/21-mysql-bootstrap.yaml').read_text())['spec']['template']['spec']['containers'][0]['command'][2]
 command=command.replace('@{hss-password}','hss-test').replace('@{kamailio-password}','kam-test')
 with tempfile.TemporaryDirectory(prefix=network) as directory:
  script=pathlib.Path(directory)/'bootstrap.sh';script.write_text(command)
  for attempt in range(2):
   docker('run','--rm','--network',network,'--mount','source='+socket_volume+',target=/var/run/mysqld','-v',str(script)+':/bootstrap.sh:ro','-e','MYSQL_PWD=local-test-root','mysql:8.0.40','bash','/bootstrap.sh')
 print('Local socket bootstrap applied twice PASS',flush=True)
 # Actual network clients: app accounts can use their own schema but cannot drop another one.
 for user,db,pw in [('pyhss','ims_hss_db','hss-test'),('icscf','icscf','kam-test'),('scscf','scscf','kam-test'),('pcscf','pcscf','kam-test')]:
  args=['run','--rm','--network',network,'-e','MYSQL_PWD='+pw,'mysql:8.0.40','mysql','-h',database,'-u',user]
  docker(*args,db,'-e','CREATE TABLE IF NOT EXISTS package_check(id INT PRIMARY KEY);')
  denied=docker(*args,'-e','DROP DATABASE mysql',check=False)
  assert denied.returncode and 'denied' in denied.stderr.lower(),(user,denied)
 root=docker('run','--rm','--network',network,'-e','MYSQL_PWD=local-test-root','mysql:8.0.40','mysql','-h',database,'-u','root','-e','SELECT 1',check=False)
 assert root.returncode and ('not allowed' in root.stderr or 'denied' in root.stderr),root
 print('4 service accounts: own-schema access PASS; cross-schema DROP denied PASS; remote root denied PASS',flush=True)

finally:
 docker('rm','-f',database,check=False)
 docker('volume','rm',socket_volume,check=False)
 docker('network','rm',network,check=False)
