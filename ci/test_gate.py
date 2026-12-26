import os,json,subprocess,tempfile,pathlib
script=os.path.abspath('ci/gate.py')
with tempfile.TemporaryDirectory() as d:
 scans=pathlib.Path(d)/'scans'
 scans.mkdir()
 for sev,expected in [('HIGH',0),('CRITICAL',1),('empty',1)]:
  for name in ('backend','frontend','config'):
   key='Misconfigurations' if name=='config' else 'Vulnerabilities'
   (scans / f'{name}.json').write_text(json.dumps({'Results':[{key:[{'Severity':sev}]}] if sev!='empty' else []}))
  assert subprocess.run(['python',script],capture_output=True,cwd=d).returncode==expected
  print('Trivy fixture',sev,'PASS')
