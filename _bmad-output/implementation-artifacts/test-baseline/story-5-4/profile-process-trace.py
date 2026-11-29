from pathlib import Path
import re,json,hashlib,statistics,gzip,shutil,sys
from collections import Counter
trace=Path(sys.argv[1]) if len(sys.argv)>1 else Path('/tmp/story-5-4-before-process.trace')
out=Path(sys.argv[2]) if len(sys.argv)>2 else trace.parent
out.mkdir(parents=True,exist_ok=True)
events={}; exits={}; waits={}; durations=[]; wait_call_times=[]
for line in trace.open():
    m=re.match(r'(\d+)\s+([\d.]+)\s+(.*)',line)
    if not m: continue
    pid,when,body=int(m[1]),float(m[2]),m[3]
    if '+++ exited with ' in body or '+++ killed by ' in body: exits[pid]=when
    if body.startswith('wait4(') or body.startswith('waitid('):
        wait_call_times.append(when)
        if '<unfinished ...>' in body: waits[pid]=when
    elif ('<... wait4 resumed>' in body or '<... waitid resumed>' in body) and pid in waits:
        started=waits.pop(pid)
        durations.append((started,when,when-started))
    if not body.startswith('execve(') or '= -1' in body: continue
    category=None
    if re.search(r'execve\("[^" ]*/\.cache/reference-release-[^"]*/backend/mvnw"',body): category='reference_clean_build'
    elif re.search(r'execve\("[^" ]*/java"',body):
        if '"--class-path"' in body: category='jdbc_source_jvm'
        elif '"-jar"' in body and 'migrate-only' in body: category='migration_jvm'
        elif '"-jar"' in body and '--spring.datasource' in body: category='api_jvm'
        elif '"-jar"' in body: category='test_runner_jvm'
        elif '"-version"' in body: category='java_version_probe'
        else: category='other_java'
    elif re.search(r'execve\("[^" ]*/python3"',body) and '"--state-dir"' in body and '"--release"' in body:
        category='guard_or_driver_process'
    if category:
        # Retain outer Maven wrapper start; its exec into Java is the same build.
        if pid in events and events[pid]['category']=='reference_clean_build': continue
        events[pid]={'category':category,'start':when,**({'source_mode':'guard_session' if '"session"' in body else 'direct_sql_probe'} if category=='jdbc_source_jvm' else {})}
records=[]
for pid,event in events.items():
    if pid in exits: records.append({'pid':pid,**event,'end':exits[pid],'inclusive_seconds':exits[pid]-event['start']})
runners=sorted((event for event in records if event['category']=='test_runner_jvm'),key=lambda event:event['start'])
window=runners[-1]
all_records=records
all_events=events
records=[event for event in records if event['start']>=window['start'] and event['end']<=window['end']]
events={pid:event for pid,event in events.items() if event['start']>=window['start'] and exits.get(pid,0)<=window['end']}
durations=[item[2] for item in durations if item[0]>=window['start'] and item[1]<=window['end']]
wait_count=sum(window['start']<=when<=window['end'] for when in wait_call_times)
summary={}
for category in sorted({event['category'] for event in events.values()}):
    values=[event['inclusive_seconds'] for event in records if event['category']==category]
    summary[category]={'starts':sum(event['category']==category for event in events.values()),'completed':len(values),'sum_inclusive_seconds':sum(values),'median_inclusive_seconds':statistics.median(values) if values else None,'max_inclusive_seconds':max(values) if values else None}
result={'command':['./backend/mvnw','-B','-f','backend/pom.xml','verify','-Dtest=ReleaseTransitionIT','-Dsurefire.failIfNoSpecifiedTests=false','-Dit.test=ReleaseTransitionIT,AdministrativeSerializationIT'],'extraSurefireInvocations':59,'failsafeInvocations':79,'instrumented':True,'performance_baseline':False,'trace_sha256':hashlib.file_digest(trace.open('rb'),'sha256').hexdigest(),'trace_bytes':trace.stat().st_size,'categories':summary,'jdbc_source_modes':dict(Counter(event['source_mode'] for event in events.values() if event['category']=='jdbc_source_jvm')),'profile_scope': 'Failsafe process pair only, bounded by final test-runner JVM lifetime','failsafe_runner_interval':window,'extra_surefire_runner_intervals':runners[:-1],'wait_syscalls':{'calls':wait_count,'completed_blocking_intervals':len(durations),'sum_inclusive_seconds':sum(durations),'warning':'Overlapping waits, child lifetimes and setup are inclusive; never add these to derive total time.'},'limitations':['The profiling command also selected ReleaseTransitionIT in Surefire; its separate runner window is excluded from category costs/counts.','JDBC JVM lifetime includes connection/lock holding and SQL, not isolated compilation cost.','strace overhead makes this run unsuitable as a performance baseline.','exec arguments are truncated by strace default string limit; JVM type classified by stable --class-path/-jar/migrate-only options.']}
(out/'process-profile-summary.json').write_text(json.dumps(result,indent=2)+'\n')
with trace.open('rb') as source,gzip.open(out/'process-trace.txt.gz','wb',compresslevel=9) as destination: shutil.copyfileobj(source,destination)
(out/'process-intervals.json').write_text(json.dumps(records,indent=2)+'\n')
print(json.dumps(result,indent=2))
