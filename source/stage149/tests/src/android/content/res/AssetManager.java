package android.content.res;
import java.io.*;
import java.util.zip.*;
public class AssetManager {
    public InputStream open(String name) throws IOException {
        try (ZipFile zip=new ZipFile(System.getProperty("worker.test.apk"))) {
            ZipEntry e=zip.getEntry("assets/"+name);
            if(e==null) throw new FileNotFoundException();
            try(InputStream in=zip.getInputStream(e)) {
                byte[] data=in.readAllBytes();
                if(Boolean.getBoolean("worker.test.corruptAsset")) data[0]^=1;
                return new ByteArrayInputStream(data);
            }
        }
    }
}
