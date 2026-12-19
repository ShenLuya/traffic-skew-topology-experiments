import org.apache.spark.*;
import org.apache.spark.api.java.*;
import scala.Tuple2;
import java.util.*;
import java.nio.file.*;
import java.io.*;

public class ShuffleProbe {
 public static void main(String[] args) throws Exception {
  SparkConf c=new SparkConf().setAppName("TLC repartition audit").setMaster("local[3]")
   .set("spark.driver.host","127.0.0.1").set("spark.driver.bindAddress","127.0.0.1")
   .set("spark.ui.enabled","false").set("spark.local.dir",Paths.get("runtime/work").toAbsolutePath().toString())
   .set("spark.shuffle.compress","true").set("spark.io.compression.codec","lz4")
   .set("spark.serializer","org.apache.spark.serializer.JavaSerializer")
   .set("spark.eventLog.enabled","true").set("spark.eventLog.dir",Paths.get("runtime/events").toAbsolutePath().toUri().toString());
  List<Integer> ids=new ArrayList<>();
  for(int i=0;i<64;i++) ids.add(i);
  try(JavaSparkContext sc=new JavaSparkContext(c)){
   sc.setLogLevel("WARN");
   for(String which:List.of("pickup","dropoff","pair")){
    var src=sc.parallelize(ids,64).flatMapToPair(i->{
      long id=TaskContext.get().taskAttemptId();
      if(TaskContext.getPartitionId()!=i)throw new IllegalStateException();
      Files.writeString(Path.of("runtime/maps",which+"_"+i),""+id);
      var rows=new ArrayList<Tuple2<Integer,Long>>();
      try(DataInputStream in=new DataInputStream(new BufferedInputStream(Files.newInputStream(Path.of("runtime/input",i+".bin"))))){
       while(in.available()>0){
        int p=in.readInt(),d=in.readInt();
        int key=which.equals("pickup")?p:which.equals("dropoff")?d:p*1000+d;
        rows.add(new Tuple2<>(key, ((long)i<<32) + p*1000+d));
       }
      }
      return rows.iterator();
    });
    var counts=src.partitionBy(new HashPartitioner(64)).mapPartitionsWithIndex((j,it)->{
     long[] a=new long[65];a[64]=j;
     while(it.hasNext()){
      var e=it.next();
      if(e._1()%64!=j)throw new IllegalStateException();
      a[(int)(e._2()>>>32)]++;
     }
     return List.of(a).iterator();
    },true).collect();
    if(counts.size()!=64)throw new IllegalStateException();
    try(PrintWriter out=new PrintWriter("inputs/"+which+"_received.csv")){
     for(int i=0;i<64;i++){
      for(int j=0;j<64;j++){
       if(counts.get(j)[64]!=j)throw new IllegalStateException();
       if(j>0)out.print(",");
       out.print(counts.get(j)[i]);
      }
      out.println();
     }
    }
    Map<String,Path> files=new HashMap<>();
    try(var walk=Files.walk(Path.of("runtime/work"))){
     for(Path q:walk.filter(Files::isRegularFile).toList()){
      String filename=q.getFileName().toString();
      if(filename.startsWith("shuffle_") && files.put(filename,q)!=null) throw new IllegalStateException("duplicate "+filename);
     }
    }
    try(PrintWriter out=new PrintWriter("inputs/"+which+"_bytes.csv")){
     for(int i=0;i<64;i++){
      String id=Files.readString(Path.of("runtime/maps",which+"_"+i));
      var matches=files.values().stream().filter(p->p.getFileName().toString().matches("shuffle_[0-9]+_"+id+"_0\\.index")).toList();
      if(matches.size()!=1)throw new IllegalStateException(id+" "+matches);
      Path ix=matches.get(0);
      Path data=Objects.requireNonNull(files.get(ix.getFileName().toString().replace(".index",".data")));
      try(DataInputStream in=new DataInputStream(Files.newInputStream(ix))){
       if(in.readLong()!=0)throw new IllegalStateException();
       long prev=0;
       for(int j=0;j<64;j++){
        long next=in.readLong();
        if(next<prev)throw new IllegalStateException();
        if(j>0)out.print(",");
        out.print(next-prev);prev=next;
       }
       if(in.read()!=-1 || Files.size(data)!=prev)throw new IllegalStateException();
       out.println();
      }
     }
    }
    System.out.println(which+" completed "+counts.size());
   }
  }
 }
}