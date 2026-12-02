import java.lang.reflect.*;
import java.nio.file.*;
import java.security.Permission;
import java.util.Arrays;
import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicInteger;

public final class WorkerHarness {
    static final String CRI="com.criware.filesystem.CriFsWebInstaller";
    static final byte[] BYTES = "known-local-fixture-bytes".getBytes(java.nio.charset.StandardCharsets.US_ASCII);
    static Class<?> cls(String suffix) throws Exception { return Class.forName(CRI+suffix); }
    static Object construct(Class<?> c, Class<?>[] types,Object... args) throws Exception {
        Constructor<?> f=c.getDeclaredConstructor(types); f.setAccessible(true); return f.newInstance(args);
    }
    static Field field(Class<?> c, String n) throws Exception {Field f=c.getDeclaredField(n); f.setAccessible(true); return f;}
    static Method method(Class<?> c, String n, Class<?>... types) throws Exception {
        Method m=c.getDeclaredMethod(n,types); m.setAccessible(true); return m;
    }
    static Object invoke(Method m, Object target,Object... args) throws Exception {
        try{return m.invoke(target,args);}
        catch(InvocationTargetException e) {
            Throwable t=e.getCause(); if(t instanceof Exception) throw (Exception)t; if(t instanceof Error) throw (Error)t; throw e;
        }
    }
    static void require(boolean pass,String message) { if (!pass) throw new AssertionError(message); }
    record Result(boolean returned, String status,String error, int http,long total,long received) {}
    static Result run(String url,Path dst,long total,long received) throws Exception {
        Class<?> owner=cls(""), w=cls("$d"), p=cls("$AsyncTaskParam");
        Object o=construct(owner,new Class<?>[]{}), worker=construct(w,new Class<?>[]{owner},o);
        Object param=construct(p,new Class<?>[]{owner,String.class,String.class,long.class,long.class},o,url,dst.toString(),total,received);
        Object params=Array.newInstance(p,1); Array.set(params,0,param);
        boolean returned=(Boolean)invoke(method(w,"doInBackground",Object[].class),worker,params);
        invoke(method(w,"onPostExecute",Object.class),worker,returned);
        Object info=invoke(method(w,"GetTaskStatusInfo"),worker);
        Class<?> type=info.getClass();
        return new Result(returned,field(type,"status").get(info).toString(),field(type,"error").get(info).toString(),
            field(type,"http_status_code").getInt(info),field(type,"contents_size").getLong(info),field(type,"received_size").getLong(info));
    }
    static void publicCopy(String url,Path dst,String expectedStatus) throws Exception {
        Class<?> type=cls(""); Object owner=construct(type,new Class<?>[]{});
        invoke(method(type,"Copy",String.class,String.class),owner,url,dst.toString());
        invoke(method(type,"Update"),owner);
        int value=(Integer)invoke(method(type,"GetStatusInfo_status"),owner);
        Class<?> status=cls("$Status");
        Object wanted=field(status,"CRIFSWEBINSTALLER_STATUS_"+expectedStatus).get(null);
        require(value==(Integer)invoke(method(status,"getValue"),wanted),"public Copy/Update status "+value);
    }
    public static void main(String[] args) throws Exception {
        Path root=Path.of(args[1]), out=Files.createDirectories(root.resolve("en/sd/static_banner/out"));
        System.setProperty("worker.test.root", root.toString());
        Files.write(out.getParent().resolve("fixture.bin"),BYTES);
        System.load(Path.of(System.getProperty("worker.test.callback","libcallback.so")).toAbsolutePath().toString());
        Class<?> config=cls("$Config");
        Object c=construct(config,new Class<?>[]{});
        field(config,"num_installers").setInt(c,8);
        field(config,"max_request_fields").setInt(c,4);
        field(config,"inactive_timeout_sec").setInt(c,30);
        field(config,"proxy_host").set(c,"");
        field(config,"user_agent").set(c,"fixture");
        invoke(method(cls(""),"Initialize",config),null,c);
        AtomicInteger connections=new AtomicInteger();
        System.setSecurityManager(new SecurityManager(){
            public void checkPermission(Permission p){}
            public void checkConnect(String host,int port){connections.incrementAndGet(); throw new SecurityException("fixture denies socket/DNS");}
        });
        String url="https://offline.invalid/banner/en/sd/static_banner/fixture.bin";
        if(args[0].equals("baseline")){
            try{run(url,out.resolve("baseline"),-1,0); throw new AssertionError("unpatched worker did not propagate network denial");}
            catch(SecurityException expected){require(connections.get()>0,"no network probe");}
            System.out.println("PASS original translated worker propagates denied network access on the JVM");
            return;
        }
        String apk=System.getProperty("worker.test.apk");
        if(apk!=null) {
            Class<?> bridge=Class.forName("com.exvius.local.LocalGameBridge");
            field(bridge,"context").set(null,Class.forName("android.content.Context").getConstructor().newInstance());
        }
        Path success=out.resolve("success");
        Result s=run(url,success,-1,0);
        require(s.returned && s.error.endsWith("_NONE") && s.http==200 && s.total==BYTES.length && s.received==BYTES.length
                && Arrays.equals(Files.readAllBytes(success), BYTES),"success "+s);
        System.out.println("PASS local HTTPS source, 200, transfer counts and exact destination bytes");
        Path inPlace=out.getParent().resolve("fixture.bin");
        Result already=run(url,inPlace,-1,0);
        require(already.returned && Arrays.equals(Files.readAllBytes(inPlace),BYTES),"installed destination "+already);
        System.out.println("PASS installed source equals destination and survives duplicate request");
        Path rawTarget=root.resolve("en/sd/static_banner/new-folder/raw.bin");
        Path overlay=root.resolve("exvius/data/static/overlay").resolve(root.relativize(rawTarget));
        Files.createDirectories(overlay.getParent()); Files.write(overlay,BYTES);
        require(!Files.exists(rawTarget.getParent()),"fresh setup");
        Result raw=run(rawTarget.toString(),rawTarget,-1,0);
        require(raw.returned && Arrays.equals(Files.readAllBytes(rawTarget),BYTES),"installed raw fallback "+raw);
        System.out.println("PASS original native absolute fallback from independent overlay into newly created parent");
        Path privateDir=Files.createDirectories(root.resolve("exvius/state")), privateTarget=privateDir.resolve("slot");
        Path privateTmp=Path.of(privateTarget+".tmp");
        Files.writeString(privateTmp,"existing");
        Result rejected=run(privateTarget.toString(),privateTarget,-1,0);
        require(!rejected.returned && Files.readString(privateTmp).equals("existing"),"private fallback "+rejected);
        System.out.println("PASS rejected non-resource destination preserves existing private temporary file");
        Path invalidPng=root.resolve("en/sd/static_banner/gacha/main/unbundled.png");
        Files.createDirectories(invalidPng.getParent()); Files.write(invalidPng,new byte[]{1,2,3,4});
        Path imageTarget=out.resolve("unbundled");
        Result broken=run("https://offline.invalid/banner/en/sd/static_banner/gacha/main/unbundled.png",imageTarget,-1,0);
        require(!broken.returned && !Files.exists(imageTarget) && Boolean.getBoolean("worker.test.imageVisited"),"invalid gacha image "+broken);
        System.out.println("PASS corrupt nonbundled summon image refused");
        if(apk!=null) {
            String name="09a8d4596cce2277ec836f2beee70588";
            try(java.util.zip.ZipFile z=new java.util.zip.ZipFile(apk)) {
                for(int i=0;i<=6;i++){
                    String file=name+(i==0?"":String.format(java.util.Locale.ROOT,"_%02d",i))+".png";
                    String resource="/banner/en/sd/static_banner/gacha/"+(i==0?"main/":"sub/")+file;
                    Path target=out.resolve("asset"+i);
                    Result image=run("https://offline.invalid"+resource,target,-1,0);
                    byte[] original=z.getInputStream(z.getEntry("assets/ffbe-local-summon/"+file)).readAllBytes();
                    require(image.returned && Arrays.equals(original,Files.readAllBytes(target)),"bundled image "+i);
                }
            }
            System.out.println("PASS all seven exact packaged image bytes through original bundle hash reader and translated worker");
            System.setProperty("worker.test.corruptAsset","true");
            Path bad=out.resolve("bad-bundle");
            Result refused=run("https://offline.invalid/banner/en/sd/static_banner/gacha/main/"+name+".png",bad,-1,0);
            require(!refused.returned && !Files.exists(bad),"corrupt bundle "+refused);
            System.clearProperty("worker.test.corruptAsset");
            System.out.println("PASS same-length corrupted bundle fails closed");
            System.setProperty("worker.test.gateClosed","true");
            Path gate=out.resolve("closed");
            Result closed=run(url,gate,-1,0);
            require(!closed.returned && !Files.exists(gate),"closed gate "+closed);
            System.clearProperty("worker.test.gateClosed");
            System.out.println("PASS closed gameplay-admission gate reports worker error");
        }
        Path missing=out.resolve("missing");
        Result m=run("https://offline.invalid/banner/en/sd/static_banner/missing.bin",missing,-1,0);
        require(!m.returned && !m.error.endsWith("_NONE") && !Files.exists(missing),"missing "+m);
        System.out.println("PASS unavailable source returns "+m.error+" ("+m.http+"), no published file");
        Path resume=out.resolve("resume");
        Files.write(Path.of(resume+".tmp"),Arrays.copyOf(BYTES,7));
        Result r=run(url,resume,BYTES.length,7);
        require(r.returned && r.http==206 && r.total==BYTES.length && r.received==BYTES.length
                && Arrays.equals(Files.readAllBytes(resume),BYTES),"resume "+r);
        System.out.println("PASS 206 resume appends only remaining bytes");
        Path linkedTarget=out.resolve("linked-temp");
        Path linkedSource=out.resolve("retained-data");
        Files.writeString(linkedSource,"retain-existing-data");
        Path linkedTmp=Path.of(linkedTarget+".tmp");
        Files.createLink(linkedTmp,linkedSource);
        Result linked=run(url,linkedTarget,-1,0);
        require(!linked.returned && !Files.exists(linkedTarget) && Files.isSameFile(linkedSource,linkedTmp)
                && Files.readString(linkedSource).equals("retain-existing-data"),"hard-link refusal "+linked);
        System.out.println("PASS previous hard-linked temporary file survives job refusal");
        Path wrongPrefix=out.resolve("wrong-prefix");
        Files.writeString(Path.of(wrongPrefix+".tmp"),"invalid");
        Result mismatch=run(url,wrongPrefix,BYTES.length,7);
        require(!mismatch.returned && !mismatch.error.endsWith("_NONE") && !Files.exists(wrongPrefix),"corrupt resumed bytes "+mismatch);
        System.out.println("PASS incompatible resume prefix fails before publication");
        Path directory=Files.createDirectory(out.resolve("occupied"));
        Files.writeString(directory.resolve("keep"),"preserve");
        Result failed=run(url,directory,-1,0);
        require(!failed.returned && !failed.error.endsWith("_NONE") && Files.readString(directory.resolve("keep")).equals("preserve"),"publish "+failed);
        System.out.println("PASS refused publish preserves occupied destination, reports "+failed.error);
        Path previous=out.resolve("previous");
        Files.writeString(previous,"existing-valid-different-data");
        Result conflict=run(url,previous,-1,0);
        require(!conflict.returned && !conflict.error.endsWith("_NONE") && Files.readString(previous).equals("existing-valid-different-data"),"existing destination "+conflict);
        System.out.println("PASS existing nonidentical destination preserved with explicit error");
        publicCopy(url,out.resolve("fresh-copy"),"COMPLETE");
        publicCopy("https://offline.invalid/banner/en/sd/static_banner/missing.bin",out.resolve("missing-copy"),"ERROR");
        System.out.println("PASS public installer Copy/Update exposes complete and error after worker lifecycle");
        ExecutorService es=Executors.newFixedThreadPool(2);
        try {
            CountDownLatch ready=new CountDownLatch(2);
            java.util.List<Future<Boolean>> tasks=new java.util.ArrayList<>();
            for(int i=0;i<2;i++){
                Path dst=out.resolve("concurrent"+i);
                tasks.add(es.submit(()->{ready.countDown();require(ready.await(5,TimeUnit.SECONDS),"worker rendezvous");
                    Result z=run(url,dst,-1,0);return z.returned && Arrays.equals(Files.readAllBytes(dst),BYTES);}));
            }
            for(Future<Boolean> f:tasks)require(f.get(10,TimeUnit.SECONDS),"parallel transfer");
            Path shared=out.resolve("same-target");
            CountDownLatch together=new CountDownLatch(2);
            tasks.clear();
            for(int i=0;i<2;i++) {
                tasks.add(es.submit(()->{together.countDown();require(together.await(5,TimeUnit.SECONDS),"same-target rendezvous");
                    return run(url,shared,-1,0).returned;}));
            }
            int successes=0;
            for(Future<Boolean> f:tasks)if(f.get(10,TimeUnit.SECONDS))successes++;
            require(successes==2 && Arrays.equals(Files.readAllBytes(shared),BYTES),"same-target race");
            System.out.println("PASS same-target concurrent workers, verified bytes, successful transfers "+successes+"/2");
        } finally {es.shutdownNow();}
        require(connections.get()==0,"unexpected socket/DNS access");
        System.out.println("PASS concurrent jobs on distinct destinations with zero socket or DNS attempts");
    }
}
