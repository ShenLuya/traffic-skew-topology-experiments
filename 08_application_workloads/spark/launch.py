from pathlib import Path
import subprocess as sp
for p in ['work','maps','events','classes','tmp']:
 Path('runtime',p).mkdir(exist_ok=True)
def run(cmd):
 sp.run(['wsl','-d','Ubuntu','--exec','env','SPARK_LOCAL_IP=127.0.0.1','LANG=C.UTF-8']+cmd,check=True)
run(['runtime/jdk/bin/javac','-cp','runtime/jars/*','-d','runtime/classes','spark/ShuffleProbe.java'])
run(['runtime/jdk/bin/java','-Xmx1800m','-XX:ActiveProcessorCount=4','-Djava.io.tmpdir=runtime/tmp']+['--add-opens=java.base/'+p+'=ALL-UNNAMED' for p in ['sun.nio.ch','java.lang','java.lang.invoke','java.util','java.nio','java.io','java.util.concurrent','sun.security.action','sun.nio.cs','java.net','java.lang.reflect']]+['-cp','runtime/classes:runtime/jars/*','ShuffleProbe'])